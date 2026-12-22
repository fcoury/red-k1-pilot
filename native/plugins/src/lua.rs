//! Single-file Lua commands. The agent path prepares a fresh instance from
//! the active generation's in-memory source and cannot emit editor effects.
use super::*;
use mlua::{
    Function, HookTriggers, Lua, LuaOptions, LuaSerdeExt, StdLib, Table, VmState, chunk::ChunkMode,
};
use std::collections::BTreeMap;
use std::sync::{
    Arc, Mutex,
    atomic::{AtomicUsize, Ordering},
};

// Charge every visited value, including repeated references, before asking
// serde to expand a script-owned graph into a JSON tree.
fn within_budget(v: &mlua::Value, depth: usize, remaining: &mut usize) -> bool {
    if depth > 32 || *remaining == 0 {
        return false;
    }
    *remaining -= 1;
    match v {
        mlua::Value::String(s) if s.as_bytes().len() <= *remaining => {
            *remaining -= s.as_bytes().len();
            true
        }
        mlua::Value::Table(t) => t.clone().pairs::<mlua::Value, mlua::Value>().all(|pair| {
            pair.is_ok_and(|(key, value)| {
                within_budget(&key, depth + 1, remaining)
                    && within_budget(&value, depth + 1, remaining)
            })
        }),
        mlua::Value::Number(n) => n.is_finite(),
        mlua::Value::Nil | mlua::Value::Boolean(_) | mlua::Value::Integer(_) => true,
        _ => false,
    }
}

struct Command {
    run: Function,
    agent: bool,
    args: BTreeMap<String, String>,
    result: Option<String>,
}

fn matches(ty: &str, value: &Value) -> bool {
    match ty.trim_end_matches('?') {
        "string" => value.is_string(),
        "integer" => value.is_i64(),
        "boolean" => value.is_boolean(),
        "number" => value.is_number(),
        "object" => value.is_object(),
        "array" => value.is_array(),
        _ => false,
    }
}

fn valid_type(ty: &str) -> bool {
    matches!(
        ty.strip_suffix('?').unwrap_or(ty),
        "string" | "integer" | "boolean" | "number" | "object" | "array"
    )
}

impl Command {
    fn read(lua: &Lua, spec: Table) -> Result<(String, Self)> {
        let name: String = spec.raw_get("name")?;
        ensure!(valid_name(&name), "invalid name");
        let agent = spec.raw_get::<Option<bool>>("agent")?.unwrap_or(false);
        let result: Option<String> = spec.raw_get("result")?;
        ensure!(!agent || result.is_some(), "missing result");
        ensure!(result.as_deref().is_none_or(valid_type), "unknown result");
        let args: BTreeMap<String, String> = match spec.raw_get("args")? {
            mlua::Value::Nil => BTreeMap::new(),
            value => {
                let mut available = LIMIT;
                ensure!(
                    within_budget(&value, 0, &mut available),
                    "argument declaration too large"
                );
                lua.from_value(value)?
            }
        };
        ensure!(
            args.len() <= 32
                && args
                    .iter()
                    .all(|(k, v)| valid_name(k) && !k.contains('-') && valid_type(v)),
            "invalid argument"
        );
        Ok((
            name,
            Self {
                run: spec.raw_get("run")?,
                agent,
                args,
                result,
            },
        ))
    }

    fn arguments(&self, name: &str, raw: &str) -> Result<Value, String> {
        let mut supplied = BTreeMap::new();
        for token in raw.split_whitespace() {
            let (k, v) = token
                .split_once('=')
                .ok_or_else(|| format!("expected NAME=VALUE, got {token}"))?;
            let input = if self.args.get(k).is_some_and(|ty| ty.starts_with("string")) {
                json!(v)
            } else {
                serde_json::from_str(v).unwrap_or_else(|_| json!(v))
            };
            if supplied.insert(k.to_string(), input).is_some() {
                return Err(format!("duplicate argument {k}"));
            }
        }
        for (key, ty) in &self.args {
            match supplied.get(key) {
                Some(v) if !matches(ty, v) => return Err(format!("{name}.{key} requires {ty}")),
                None if !ty.ends_with('?') => return Err(format!("{name} requires {key} ({ty})")),
                _ => {}
            }
        }
        if let Some(k) = supplied.keys().find(|k| !self.args.contains_key(*k)) {
            let keys = self.args.keys().cloned().collect::<Vec<_>>().join(", ");
            return Err(format!(
                "unknown argument {k} for {name}; accepted arguments: {keys}"
            ));
        }
        Ok(json!(supplied))
    }
}

#[derive(Default)]
struct Turn {
    effects: Effects,
    snapshot: Option<Value>,
    violation: bool,
}

type State = Arc<Mutex<Turn>>;

fn emit(lua: &Lua, state: State, op: &'static str, readonly: bool) -> mlua::Result<Function> {
    lua.create_function(move |_, text: String| {
        let mut st = state.lock().unwrap();
        if readonly {
            st.violation = true;
            return Err(mlua::Error::runtime(READONLY));
        }
        if st.snapshot.is_none() {
            return Err(mlua::Error::runtime("not in a callback"));
        }
        st.effects.push(op, &text).map_err(mlua::Error::external)
    })
}

pub(super) struct Plugin {
    lua: Lua,
    ctx: Table,
    source: String,
    commands: BTreeMap<String, Command>,
    events: BTreeMap<String, Vec<Function>>,
    meter: Arc<AtomicUsize>,
    state: State,
}

impl Plugin {
    pub(super) fn new(source: &str, readonly: bool) -> Result<Self> {
        let lua = Lua::new_with(
            StdLib::TABLE | StdLib::STRING | StdLib::MATH | StdLib::UTF8,
            LuaOptions::default(),
        )?;
        lua.set_memory_limit(64 * 1024 * 1024)?;
        let meter = Arc::new(AtomicUsize::new(0));
        let count = meter.clone();
        lua.set_global_hook(
            HookTriggers::new().every_nth_instruction(500),
            move |_, _| {
                if count.fetch_add(500, Ordering::Relaxed) >= 2_000_000 {
                    Err(mlua::Error::runtime("instruction limit"))
                } else {
                    Ok(VmState::Continue)
                }
            },
        )?;
        let state = State::default();
        let snapshot = state.clone();
        let info = lua.create_function(move |lua, ()| {
            let value = snapshot.lock().unwrap().snapshot.clone();
            lua.to_value(&value)
        })?;
        let (env, ctx, finish): (Table, Table, Function) =
            lua.load(include_str!("bindings.lua")).call((
                emit(&lua, state.clone(), "Print", readonly)?,
                emit(&lua, state.clone(), "PrintWarning", readonly)?,
                info,
            ))?;
        lua.load(source)
            .set_mode(ChunkMode::Text)
            .set_environment(env)
            .exec()?;
        let (specs, subscriptions): (Table, Table) = finish.call(())?;
        let mut commands = BTreeMap::new();
        for spec in specs.sequence_values::<Table>() {
            let (name, cmd) = Command::read(&lua, spec?)?;
            ensure!(commands.insert(name, cmd).is_none(), "duplicate command");
        }
        let mut events = BTreeMap::<String, Vec<Function>>::new();
        for registration in subscriptions.sequence_values::<Table>() {
            let pair = registration?;
            let event: String = pair.raw_get(1)?;
            ensure!(
                matches!(event.as_str(), "file:saved" | "buffer:changed"),
                "unknown event"
            );
            events.entry(event).or_default().push(pair.raw_get(2)?);
        }
        ensure!(
            !commands.is_empty() || !events.is_empty(),
            "no declarations"
        );
        Ok(Self {
            lua,
            ctx,
            commands,
            events,
            source: source.to_owned(),
            meter,
            state,
        })
    }

    pub(super) fn catalog(&self) -> Value {
        let commands=self.commands.iter().map(|(name,cmd)|json!({"name":name,"arguments":!cmd.args.is_empty(),"agent":cmd.agent})).collect::<Vec<_>>();
        json!({"commands":commands,"events":self.events.keys().collect::<Vec<_>>()})
    }

    fn begin(&self, info: &Value) {
        self.meter.store(0, Ordering::Relaxed);
        *self.state.lock().unwrap() = Turn {
            snapshot: Some(info.clone()),
            ..Turn::default()
        };
    }

    pub(super) fn run(&self, name: &str, event: bool, raw: &str, value: &Value) -> Reply {
        let mut failed = false;
        if event {
            self.begin(&Value::Null);
            for callback in self.events.get(name).into_iter().flatten() {
                self.meter.store(0, Ordering::Relaxed);
                let args = self.lua.to_value(value).map_err(|_| INVALID)?;
                failed |= callback.call::<()>((self.ctx.clone(), args)).is_err();
            }
        } else {
            let cmd = self.commands.get(name).ok_or("Unknown plugin command")?;
            let args = match cmd.arguments(name, raw) {
                Ok(args) => args,
                Err(warning) => return Ok(json!({"effects":[["PrintWarning",warning]]})),
            };
            self.begin(value);
            let args = self.lua.to_value(&args).map_err(|_| INVALID)?;
            failed = cmd.run.call::<()>((self.ctx.clone(), args)).is_err();
        }
        let turn = std::mem::take(&mut *self.state.lock().unwrap());
        let mut result = json!({"effects":turn.effects.messages});
        if failed {
            result["error"] = json!(FAILED)
        }
        Ok(result)
    }

    pub(super) fn agent(&self, name: &str, raw: &str, info: &Value) -> Reply {
        let current = self
            .commands
            .get(name)
            .filter(|cmd| cmd.agent)
            .ok_or(UNDECLARED)?;
        let args = current.arguments(name, raw).map_err(|_| INVALID)?;
        let fresh = Self::new(&self.source, true).map_err(|_| FAILED)?;
        let cmd = fresh
            .commands
            .get(name)
            .filter(|cmd| cmd.agent)
            .ok_or(UNDECLARED)?;
        let ty = cmd.result.as_deref().ok_or(UNDECLARED)?;
        fresh.begin(info);
        let args = fresh.lua.to_value(&args).map_err(|_| INVALID)?;
        let result = cmd.run.call::<mlua::Value>((fresh.ctx.clone(), args));
        if fresh.state.lock().unwrap().violation {
            return Err(READONLY);
        }
        let raw_value = result.map_err(|_| FAILED)?;
        let mut available = LIMIT;
        if !within_budget(&raw_value, 0, &mut available) {
            return Err("Invalid result");
        }
        let v: Value = fresh
            .lua
            .from_value(raw_value)
            .map_err(|_| "Invalid result")?;
        if !(matches(ty, &v) || (v.is_null() && ty.ends_with('?'))) || v.to_string().len() > LIMIT {
            return Err("Invalid result");
        }
        Ok(json!({"result":v}))
    }
}
