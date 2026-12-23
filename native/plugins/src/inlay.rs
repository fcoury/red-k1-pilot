//! One worker-local callback for the most recent visible range. A worker
//! never waits for LSP. K1 owns the server connection and request lifetime.
use super::*;
use serde::Deserialize;
use std::collections::BTreeSet;

pub(super) const RESULT: &str = "lsp:inlay-result";
const NAMESPACE: &str = "inlay-hints";

#[derive(Default)]
pub(super) struct Hints {
    id: u64,
    callback: Option<Function>,
    // Activation can schedule two calls, one before loading configuration.
    // Their metadata goes out together on the first editor:ready reply.
    requests: Vec<Value>,
    limit: usize,
    result: bool,
    marks: Option<Value>,
}

impl Hints {
    pub(super) fn install(lua: &Lua, ctx: &Table, state: State) -> Result<Self> {
        let lsp: Table = ctx.raw_get("lsp")?;
        lsp.raw_set(
            "inlay_hints",
            lua.create_function(move |lua, (range, callback): (mlua::Value, Function)| {
                let range = decode(lua, range).map_err(mlua::Error::runtime)?;
                let mut turn = state.lock().unwrap();
                let hints = turn
                    .hints
                    .as_mut()
                    .ok_or_else(|| mlua::Error::runtime("inlay grant required"))?;
                if hints.requests.len() >= hints.limit || hints.id >= i32::MAX as u64 {
                    return Err(mlua::Error::runtime("unexpected inlay request"));
                }
                hints.id += 1;
                hints
                    .requests
                    .push(json!({"request_id":hints.id,"range":range}));
                hints.callback = Some(callback);
                Ok(hints.id)
            })?,
        )?;
        Ok(Self {
            limit: 2,
            ..Self::default()
        })
    }

    pub(super) fn begin(
        &mut self,
        event: &str,
        payload: &Value,
    ) -> Result<Option<Function>, &'static str> {
        self.limit = usize::from(event == "timeout:callback");
        self.result = event == RESULT;
        if !self.result {
            return Ok(None);
        }
        if payload["request_id"].as_u64() != Some(self.id) || !payload["result"]["ok"].is_boolean()
        {
            return Err(INVALID);
        }
        self.callback.take().map(Some).ok_or(INVALID)
    }

    pub(super) fn publish(&mut self, name: &str, reply: &mut Value) -> Result<(), &'static str> {
        if matches!(name, "editor:ready" | "timeout:callback") && !self.requests.is_empty() {
            reply["inlay_requests"] = Value::Array(std::mem::take(&mut self.requests));
        }
        if self.result {
            let items = self.marks.take().ok_or(INVALID)?;
            reply["inlay_marks"] = json!({"request_id":self.id,"items":items});
        }
        Ok(())
    }

    pub(super) fn clear(&mut self, name: &str) -> Result<()> {
        ensure!(name == NAMESPACE, "unexpected hint namespace");
        if self.result {
            self.marks = Some(json!([]));
        }
        Ok(())
    }

    pub(super) fn set(&mut self, name: &str, value: Value, buffer: u64) -> Result<()> {
        ensure!(
            self.result && name == NAMESPACE && value.as_array().is_some_and(|v| v.len() <= 64),
            "unexpected hint layer"
        );
        let source: Vec<Source> = serde_json::from_value(value)?;
        let mut seen = BTreeSet::new();
        let mut size = 0;
        let mut rows = Vec::with_capacity(source.len());
        for mark in source {
            size += mark.text.len();
            ensure!(
                mark.anchor == "eol"
                    && mark.column == 0
                    && mark.priority == 1001
                    && u64::from(mark.buffer_index) == buffer
                    && seen.insert(mark.line)
                    && mark.style.italic
                    && !mark.style.bold
                    && mark.style.bg.is_none()
                    && size <= LIMIT
                    && !mark.text.is_empty()
                    && !mark.text.chars().any(char::is_control),
                "invalid inlay decoration"
            );
            let [r, g, b] = viewport::channels(&mark.style.fg)
                .ok_or_else(|| anyhow::anyhow!("missing inlay color"))?;
            let fg = u32::from_be_bytes([0, r, g, b]);
            rows.push(
                json!({"buffer_index":buffer,"line":mark.line,"fg":fg,"bold":false,
                "italic":true,"priority":mark.priority,"text":mark.text}),
            );
        }
        self.marks = Some(Value::Array(rows));
        Ok(())
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Source {
    buffer_index: u32,
    line: u32,
    column: u32,
    anchor: String,
    priority: u32,
    style: viewport::Style,
    text: String,
}
