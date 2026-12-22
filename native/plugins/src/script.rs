//! Expose only typed message output. Use Husk's own compiler, annotation
//! metadata, function references and per-call metering.
use super::*;
use husk::{CallContext, Engine, FunctionRef, HostValue, Instance, NativeError, NativeModule};
use husk_ast::AttributeArgumentKind;
use std::collections::BTreeMap;

pub(super) struct Plugin {
    vm: Instance<Effects, ()>,
    commands: BTreeMap<String, FunctionRef>,
    events: BTreeMap<String, Vec<FunctionRef>>,
}

impl Plugin {
    pub(super) fn new(source: &str) -> Result<Self> {
        let module = NativeModule::<Effects>::builder("red")
            .typed_function(
                "execute",
                |ctx: &mut CallContext<'_, Effects>, op: String, text: String| {
                    ctx.data_mut()
                        .push(&op, &text)
                        .map_err(|e| NativeError::new(e.to_string()))
                },
            )
            .build()?;
        let engine = Engine::builder().register_module(module)?.build()?;
        let program = engine.compile_source("plugin", "plugin.hk", source)?;
        let mut vm = engine.prepare("plugin", program)?;
        let calls = vm.calls();
        let mut subscriptions = 0;
        ensure!(
            calls.function("activate").is_none(),
            "unsupported lifecycle hook"
        );
        let mut commands = BTreeMap::new();
        let mut events = BTreeMap::<String, Vec<FunctionRef>>::new();
        for decl in calls.annotations()? {
            let func = calls
                .function(decl.callback().function())
                .ok_or_else(|| anyhow::anyhow!("no function"))?;
            for attr in decl.attributes() {
                if attr.matches_path(&["red", "command"]) {
                    let name = attr
                        .argument("name")
                        .and_then(|v| v.as_str())
                        .unwrap_or_default();
                    ensure!(
                        valid_name(name)
                            && decl.parameter_count() == 0
                            && attr.argument("arguments").is_none(),
                        "bad command"
                    );
                    ensure!(
                        commands.insert(name.to_string(), func.clone()).is_none(),
                        "duplicate command"
                    );
                } else if attr.matches_path(&["red", "on"]) {
                    let Some([arg]) = attr.arguments.as_deref() else {
                        anyhow::bail!("expected event")
                    };
                    let AttributeArgumentKind::Positional(value) = &arg.kind else {
                        anyhow::bail!("expected event")
                    };
                    let event = value.as_str().unwrap_or_default();
                    ensure!(
                        decl.parameter_count() == 1
                            && matches!(event, "buffer:changed" | "file:saved"),
                        "bad subscription"
                    );
                    subscriptions += 1;
                    ensure!(subscriptions <= 128, "too many listeners");
                    events.entry(event.into()).or_default().push(func.clone());
                } else if attr.path.first().is_some_and(|key| key.name == "red") {
                    anyhow::bail!("unsupported Red annotation")
                }
            }
        }
        ensure!(
            !commands.is_empty() || !events.is_empty(),
            "no declarations"
        );
        Ok(Self {
            vm,
            commands,
            events,
        })
    }
    pub(super) fn catalog(&self) -> Value {
        json!({"commands":self.commands.keys().map(|name|json!({"name":name,"agent":false,"arguments":false})).collect::<Vec<_>>(),
            "events":self.events.keys().collect::<Vec<_>>()})
    }
    pub(super) fn run(&mut self, name: &str, event: bool, args: &str, payload: &Value) -> Reply {
        let mut out = Effects::default();
        let mut calls = self.vm.calls();
        if event {
            for callback in self.events.get(name).into_iter().flatten() {
                if calls
                    .invoke(
                        &mut out,
                        callback,
                        vec![HostValue::from_json(payload.clone())],
                    )
                    .is_err()
                {
                    out.failed_listener();
                }
            }
            return Ok(json!({"effects":out.messages}));
        }
        if !args.is_empty() {
            return Err(INVALID);
        }
        let cmd = self.commands.get(name).ok_or("Unknown plugin command")?;
        let failed = calls.invoke(&mut out, cmd, vec![]).is_err();
        let mut result = json!({"effects":out.messages});
        if failed {
            result["error"] = json!(FAILED)
        }
        Ok(result)
    }
}
