//! Lua scripts and packages. The agent path prepares a fresh instance from
//! the active generation's in-memory source and cannot emit editor effects.
use super::*;
#[path = "breadcrumbs.rs"]
mod breadcrumbs;
#[path = "inlay.rs"]
mod inlay;
#[path = "progress.rs"]
mod progress;
#[path = "viewport.rs"]
mod viewport;
use mlua::{
    Function, HookTriggers, Lua, LuaOptions, LuaSerdeExt, StdLib, Table, VmState, chunk::ChunkMode,
};
use std::collections::BTreeMap;
use std::sync::{
    Arc, Mutex,
    atomic::{AtomicUsize, Ordering},
};

pub(super) const HEAP_LIMIT: usize = 64 * 1024 * 1024;

// Decode the full table, not just Lua's sequence prefix. A table with
// integer keys must be a dense sequence. Charge repeated references too.
pub(super) fn decode(lua: &Lua, value: mlua::Value) -> Reply {
    decode_bounded(lua, value, LIMIT)
}

fn decode_bounded(lua: &Lua, value: mlua::Value, budget: usize) -> Reply {
    Decode {
        remaining: budget,
        local_json: false,
        path: Vec::new(),
    }
    .read(lua, value)
    .ok_or("Invalid result")
}

pub(super) fn decode_for_json(lua: &Lua, value: mlua::Value) -> Reply {
    Decode {
        remaining: HEAP_LIMIT,
        local_json: true,
        path: Vec::new(),
    }
    .read(lua, value)
    .ok_or("Invalid result")
}

struct Decode {
    remaining: usize,
    local_json: bool,
    path: Vec<*const std::ffi::c_void>,
}

impl Decode {
    fn read(&mut self, lua: &Lua, value: mlua::Value) -> Option<Value> {
        use mlua::Value as V;
        // Local JSON counts tables for depth and charges each expanded host
        // value. Other callers count all levels and charge one byte per node.
        let bytes = if self.local_json {
            size_of::<husk::HostValue>()
        } else if self.path.len() >= 64 {
            return None;
        } else {
            1
        };
        self.remaining = self.remaining.checked_sub(bytes)?;
        match value {
            V::Nil => Some(Value::Null),
            V::LightUserData(p) if p.0.is_null() => Some(Value::Null),
            V::Boolean(b) => Some(Value::Bool(b)),
            V::Number(v) => serde_json::Number::from_f64(v).map(Value::Number),
            V::Integer(v) => Some(v.into()),
            V::String(s) => {
                self.remaining = self.remaining.checked_sub(s.as_bytes().len())?;
                Some(Value::String(s.to_str().ok()?.to_string()))
            }
            V::Table(table) => {
                let ptr = table.to_pointer();
                if self.path.len() >= 64 || self.path.contains(&ptr) {
                    return None;
                }
                self.path.push(ptr);
                let len = table.raw_len();
                let data = if len != 0 || table.metatable() == Some(lua.array_metatable()) {
                    if len > self.remaining / bytes {
                        return None;
                    }
                    let mut data = Vec::new();
                    for i in 1..=len {
                        let item = table.raw_get::<V>(i).ok()?;
                        if item.is_nil() {
                            return None;
                        }
                        data.push(self.read(lua, item)?);
                    }
                    for pair in table.pairs::<V, V>() {
                        if !matches!(pair.ok()?.0,V::Integer(i) if i>0 && i as usize<=len) {
                            return None;
                        }
                    }
                    Value::Array(data)
                } else {
                    let mut data = serde_json::Map::new();
                    for pair in table.pairs::<V, V>() {
                        let (V::String(k), v) = pair.ok()? else {
                            return None;
                        };
                        self.remaining = self.remaining.checked_sub(k.as_bytes().len())?;
                        data.insert(k.to_str().ok()?.to_string(), self.read(lua, v)?);
                    }
                    Value::Object(data)
                };
                self.path.pop();
                Some(data)
            }
            _ => None,
        }
    }
}

struct Command {
    run: Function,
    agent: bool,
    raw_args: bool,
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
    fn validate_result(&self, value: &Value) -> Result<(), &'static str> {
        if let Some(ty) = &self.result
            && !((value.is_null() && ty.ends_with('?')) || matches(ty, value))
        {
            return Err("Invalid result");
        }
        Ok(())
    }

    fn read(lua: &Lua, spec: Table) -> Result<(String, Self)> {
        let name: String = spec.raw_get("name")?;
        ensure!(valid_name(&name), "invalid name");
        // Red requires a literal Boolean opt-in. Lua truthiness would also accept "false".
        let agent = matches!(spec.raw_get("agent")?, mlua::Value::Boolean(true));
        let raw_args = matches!(spec.raw_get("arguments")?, mlua::Value::Boolean(true));
        let result: Option<String> = spec.raw_get("result")?;
        ensure!(!agent || result.is_some(), "missing result");
        ensure!(result.as_deref().is_none_or(valid_type), "unknown result");
        let args: BTreeMap<String, String> = match spec.raw_get("args")? {
            mlua::Value::Nil => BTreeMap::new(),
            value => serde_json::from_value(decode(lua, value).map_err(anyhow::Error::msg)?)?,
        };
        ensure!(
            args.len() <= 32
                && args.iter().all(|(k, v)| !k.is_empty()
                    && k.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'_')
                    && valid_type(v)),
            "invalid argument"
        );
        Ok((
            name,
            Self {
                run: spec.raw_get("run")?,
                agent,
                raw_args,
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
    bar: Option<breadcrumbs::Bar>,
    jump: Option<breadcrumbs::Jump>,
    hints: Option<inlay::Hints>,
    retiring: bool,
    initial_info: Option<Value>,
    overlay: Option<progress::Overlay>,
    layers: Option<viewport::Layers>,
    effects: Effects,
    snapshot: Option<Value>,
    violation: bool,
    command_id: Option<u64>,
    event_id: Option<u64>,
    ready: bool,
    latest: Option<Value>,
    calls: u32,
    picker_tick: bool,
    picker_ticks: u32,
    live_picker: bool,
    project_picker: bool,
    exporting_panel: bool,
    filtering_project: bool,
    project_selection: bool,
    project_open: Option<Value>,
    has_symbols: bool,
    windows: Option<Value>,
    viewport: Option<Value>,
    theme: Option<Value>,
    capture: Option<Capture>,
}

// A before_exit hook is not a command. Keep its single proposed write
// in this VM until the hook has returned successfully. Only an
// acknowledgement, never a guest-selected value, goes back to K1.
struct Capture {
    clean: Value,
    accepted: bool,
}

impl Capture {
    fn new(snapshot: &Value) -> Option<Self> {
        let mut clean = snapshot.clone();
        let buffers = clean.get_mut("buffers")?.as_array_mut()?;
        buffers.retain(|b| b["path"].is_string() && b["dirty"] == false);
        Some(Self {
            clean,
            accepted: false,
        })
    }

    fn submit(&mut self, method: &str, params: &Value) -> mlua::Result<()> {
        if self.accepted
            || method != "SetStorage"
            || params.as_object().is_none_or(|fields| fields.len() != 2)
            || params["key"] != "latest"
            || params["value"] != self.clean
        {
            return Err(mlua::Error::runtime("invalid session capture"));
        }
        self.accepted = true;
        Ok(())
    }
}

type State = Arc<Mutex<Turn>>;

// Only this worker waits for the response. Editor input and the request
// deadline belong to K1. Never hold a Turn lock across I/O or Lua calls.
fn host_request(
    lua: &Lua,
    state: State,
    readonly: bool,
    view_query: Option<&'static str>,
    meter: Arc<AtomicUsize>,
) -> mlua::Result<Function> {
    lua.create_function(move |lua, (method, params): (String, mlua::Value)| {
        if match view_query {
            Some(query) => method != query && method != "UpdateWorkspace",
            None => method == "UpdateWorkspace",
        } {
            return Err(mlua::Error::runtime(INVALID));
        }
        // A selection finishes the command. Capture the one proposal until
        // every guest callback succeeds. No nested host I/O is allowed here.
        if state.lock().unwrap().project_selection {
            let mut turn = state.lock().unwrap();
            if method != "ProjectOpen" || turn.project_open.is_some() || readonly {
                return Err(mlua::Error::runtime("unexpected project selection call"));
            }
            turn.project_open = Some(decode_bounded(lua, params, LIMIT).map_err(mlua::Error::runtime)?);
            return Ok(mlua::Value::Nil);
        }
        if !readonly && state.lock().unwrap().jump.is_some() {
            let decoded = decode_bounded(lua, params, 512 * 1024);
            {
                let mut turn = state.lock().unwrap();
                let jump = turn.jump.as_mut().unwrap();
                let value = decoded.map_err(|reason| {
                    jump.invalid = true;
                    mlua::Error::runtime(reason)
                })?;
                jump.submit(&method, value)?;
            }
            return lua.to_value(&json!({"ok":true,"value":null}));
        }
        // The file bar has only a snapshot of its window. Never issue
        // workspace reads or server requests on behalf of that listener.
        if !readonly && matches!(method.as_str(), "GetWindows" | "DocumentSymbols") {
            let local = {
                let turn = state.lock().unwrap();
                turn.bar.as_ref().and_then(|bar| if method == "GetWindows" {
                    bar.windows()
                } else {
                    Some(json!({"ok":false,"error":"no language server is available for this file"}))
                })
            };
            if let Some(value) = local {
                return lua.to_value(&json!({"ok":true,"value":value}));
            }
        }
        // Activation callbacks only see the display metadata supplied by
        // the host. Command reads still take the normal workspace path.
        if method == "GetEditorInfo" && !readonly {
            let initial = state.lock().unwrap().initial_info.clone();
            if let Some(info) = initial {
                return lua.to_value(&json!({"ok":true,"value":info}));
            }
        }
        if state.lock().unwrap().capture.is_some() {
            let value = decode_bounded(lua, params, 512 * 1024).map_err(mlua::Error::runtime)?;
            state
                .lock()
                .unwrap()
                .capture
                .as_mut()
                .unwrap()
                .submit(&method, &value)?;
            return lua.to_value(&json!({"ok":true,"value":null}));
        }
        let (id, call) = {
            let mut turn = state.lock().unwrap();
            // The host retires the generation's timers before shutdown.
            // A deactivate hook cannot start another host exchange.
            if turn.retiring && method == "CancelTimeout" {
                return lua.to_value(&json!({"ok":true,"value":null}));
            }
            if readonly {
                turn.violation = true;
                return Err(mlua::Error::runtime(READONLY));
            }
            // Listeners may schedule work or suppress the current search.
            // They never inherit the document grants of a command.
            let chain = method == "SymbolChain";
            if chain && (turn.event_id.is_none() || !turn.bar.as_ref().is_some_and(|bar|bar.has_symbols())) {
                return Err(mlua::Error::runtime("symbol chain requires a bar listener"));
            }
            let from_listener = chain || matches!(
                method.as_str(),
                "SetTimeout"
                    | "CancelTimeout"
                    | "MonotonicTime"
                    | "KillProcess"
                    | "ClearSearchHighlight"
            );
            let ready_read =
                turn.ready && matches!(method.as_str(), "GetStorage" | "RestoreEditorState");
            let Some(id) = turn
                .command_id
                .or(turn.event_id.filter(|_| from_listener || ready_read))
            else {
                return Err(mlua::Error::runtime("request requires a command"));
            };
            let update = matches!(
                method.as_str(),
                "UpdatePickerItems" | "WorkspaceQuery" | "WorkspaceSymbols" | "ReferenceDone"
                    | "ProjectQuery" | "ProjectSearch" | "ProjectUpdate" | "ProjectToggle" | "ProjectPreview" | "ProjectPanel"
            );
            if turn.exporting_panel != (method == "ProjectPanel")
                || turn.exporting_panel && !turn.effects.messages.is_empty()
            {
                return Err(mlua::Error::runtime("unexpected panel continuation"));
            }
            turn.exporting_panel = false;
            if turn.filtering_project {
                if method != "ProjectToggle" || !turn.effects.messages.is_empty() {
                    return Err(mlua::Error::runtime("unexpected project filter effect"));
                }
                turn.filtering_project = false;
            }
            if update != turn.picker_tick {
                return Err(mlua::Error::runtime("unexpected picker continuation"));
            }
            // A history turn exchanges one read and one view per user action.
            let limit = if view_query == Some("EditHistory") { 4096 } else { 32 };
            if !update && turn.calls >= limit {
                return Err(mlua::Error::runtime("too many requests"));
            }
            turn.picker_tick = false;
            (id, if update { turn.calls } else { turn.calls + 1 })
        };
        let mut params = decode_bounded(lua, params, 512 * 1024).map_err(mlua::Error::runtime)?;
        if !params.is_object()
            || !matches!(
                method.as_str(),
                "DocumentSnapshot"
                    | "ClearSearchHighlight"
                    | "SymbolChain"
                    | "SetTimeout"
                    | "CancelTimeout"
                    | "MonotonicTime"
                    | "SpawnProcess"
                    | "KillProcess"
                    | "ListDirectory"
                    | "SearchWorkspaceContent"
                    | "AgentSubmit"
                    | "AgentPrompt"
                    | "AgentStop"
                    | "AgentCancel"
                    | "AgentReset"
                    | "AgentCloseSession"
                    | "OpenPicker"
                    | "UpdatePickerItems"
                    | "WorkspaceQuery"
                    | "WorkspaceSymbols"
                    | "ReferenceDone"
                    | "ProjectQuery"
                    | "ProjectSearch"
                    | "ProjectUpdate"
                    | "ProjectToggle"
                    | "ProjectPreview"
                    | "ProjectPanel"
                    | "OpenThemeBrowser"
                    | "OpenLocation"
                    | "DocumentSymbols"
                    | "OpenInput"
                    | "OpenConfirm"
                    | "OpenComposer"
                    | "GetStorage"
                    | "RestoreEditorState"
                    | "SetStorage"
                    | "DocumentApply"
                    | "DocumentUndo"
                    | "EditHistory"
                    | "UpdateWorkspace"
                    | "UpdateTreePanel"
                    | "GetEditorInfo"
                    | "GetWindows"
                    | "GetViewportLayout"
                    | "GetEditorState"
                    | "GetBufferText"
                    | "OpenBufferById"
                    | "GetCursorPosition"
                    | "SetCursorPosition"
                    | "GetCursorDisplayColumn"
                    | "GetSelection"
                    | "GetTextDisplayWidth"
                    | "CharIndexToDisplayColumn"
                    | "DisplayColumnToCharIndex"
            )
        {
            return Err(mlua::Error::runtime(INVALID));
        }
        // Restore is a reference to a previously read, host-owned entry.
        // No guest-supplied path or substituted snapshot reaches the host.
        if method == "RestoreEditorState" {
            let mut turn = state.lock().unwrap();
            if !turn.ready {
                return Err(mlua::Error::runtime("restore requires editor:ready"));
            }
            let Some(mut expected) = turn.latest.take().filter(Value::is_object) else {
                return Err(mlua::Error::runtime("missing saved session"));
            };
            if expected["version"] == 1 && params["snapshot"] != expected {
                expected["panels"] = json!({"panels":[],"focused":null});
            }
            if params["snapshot"] != expected {
                return Err(mlua::Error::runtime("saved session changed"));
            }
            params = json!({"key":"latest"});
        }
        let remember = method == "GetStorage" && params["key"] == "latest";
        let incremental = {
            let mut turn = state.lock().unwrap();
            if method == "OpenPicker" {
                turn.project_picker = params.get("project_search").is_some();
                turn.live_picker = params.get("workspace").is_some()
                    || params.get("references").is_some()
                    || params.get("project_search").is_some();
                turn.live_picker || params.get("batch").is_some()
            } else {
                matches!(
                    method.as_str(),
                    "UpdatePickerItems" | "WorkspaceQuery" | "WorkspaceSymbols"
                        | "ProjectQuery" | "ProjectSearch" | "ProjectUpdate" | "ProjectToggle" | "ProjectPreview" | "ProjectPanel"
                )
            }
        };
        let request = json!({"id":id,"call":call,"method":method,"params":params});
        send(&mut io::stdout().lock(), &request).map_err(mlua::Error::external)?;
        state.lock().unwrap().calls = call;
        let reply = receive(&mut io::stdin().lock())
            .map_err(mlua::Error::external)?
            .ok_or_else(|| mlua::Error::runtime("document channel closed"))?;
        let response = document_response(&reply, id, call).map_err(mlua::Error::external)?;
        if method == "DocumentSymbols" {
            state.lock().unwrap().has_symbols = response["ok"] == true
                && response["value"]["ok"] == true
                && response["value"]["symbols"].is_array();
        }
        if method == "ReferenceDone" && response["value"].is_null() {
            // Escape crossed the callback. Suppress its pending warning.
            state.lock().unwrap().effects = Effects::default();
        }
        if incremental && response["ok"] == true && response["value"].is_object() {
            // A document picker has at most 64 chunks. Workspace queries
            // replace one another inside a single long-lived dialog.
            let mut turn = state.lock().unwrap();
            let value = &response["value"];
            if turn.live_picker && value["kind"] == "select" {
                turn.live_picker = false;
                turn.project_selection = turn.project_picker;
            } else {
                let limit = if turn.live_picker { 4096 } else { 64 };
                if turn.picker_ticks >= limit {
                    return Err(mlua::Error::runtime("too many picker updates"));
                }
                turn.picker_ticks += 1;
                turn.picker_tick = true;
                turn.exporting_panel = turn.project_picker && value["kind"] == "panel";
                turn.filtering_project = turn.project_picker && value["kind"] == "filter";
                if turn.live_picker && value["kind"] == "result" {
                    turn.has_symbols = value["result"]["symbols"].is_array()
                        || value["result"]["references"].is_array();
                }
            }
            meter.store(0, Ordering::Relaxed);
        }
        if remember {
            let mut turn = state.lock().unwrap();
            if turn.ready {
                turn.latest = (response["ok"] == true).then(|| response["value"]["value"].clone());
            }
        }
        let result = lua.to_value(response)?;
        if method == "UpdateWorkspace" && response["ok"] == true {
            meter.store(0, Ordering::Relaxed);
        }
        if method == "OpenPicker" || method == "UpdateWorkspace" {
            // Correlate a later re-presentation with this checked action
            // reply. Only the private dialog adapter sees the call number.
            result
                .as_table()
                .ok_or_else(|| mlua::Error::runtime(INVALID))?
                .raw_set("call", call)?;
        }
        Ok(result)
    })
}

pub(super) fn document_response(reply: &Value, id: u64, call: u32) -> Result<&Value> {
    let response = &reply["response"];
    ensure!(
        reply.as_object().is_some_and(|obj| obj.len() == 3)
            && reply["id"] == id
            && reply["call"] == call
            && (response["ok"] == true || response["ok"] == false && response["error"].is_string()),
        "unexpected document response"
    );
    Ok(response)
}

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
    bar: Option<breadcrumbs::Bar>,
    initial_bar: Option<Value>,
    hints: Option<inlay::Hints>,
    initial_info: Option<Value>,
    overlay: Option<progress::Overlay>,
    initial_view: Option<Value>,
    layers: Option<viewport::Layers>,
    lua: Lua,
    ctx: Table,
    source: String,
    commands: BTreeMap<String, Command>,
    events: BTreeMap<String, Vec<Function>>,
    modules: package::Sources,
    hooks: BTreeMap<String, Function>,
    configure: Function,
    service_handlers: Function,
    panel_event: Option<Function>,
    directory_panel: Option<String>,
    active: bool,
    triggers: Option<package::Activation>,
    meter: Arc<AtomicUsize>,
    state: State,
}

impl Plugin {
    pub(super) fn prepare(
        source: &str,
        readonly: bool,
        fetch: Option<u64>,
        frozen: package::Sources,
        config: &Value,
    ) -> Result<Self> {
        let lua = Lua::new_with(
            StdLib::TABLE | StdLib::STRING | StdLib::MATH | StdLib::UTF8 | StdLib::COROUTINE,
            LuaOptions::default(),
        )?;
        lua.set_memory_limit(HEAP_LIMIT)?;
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
        let captured = lua.create_function(move |lua, key: String| {
            let value = {
                let mut turn = snapshot.lock().unwrap();
                match key.as_str() {
                    "info" => turn.snapshot.clone(),
                    _ if readonly => {
                        turn.violation = true;
                        return Err(mlua::Error::runtime(READONLY));
                    }
                    "windows" => turn.windows.clone(),
                    "viewport" => turn.viewport.clone(),
                    _ => None,
                }
            };
            value.map(|v| lua.to_value(&v)).transpose()
        })?;
        // Only the intersection of Red's public settings and K1's safe snapshot.
        let mut options = json!({
            "theme": config["theme"],
            "scrolloff": config["scrolloff"],
            "relative_line_numbers": config["relative_line_numbers"],
        });
        if let Some(icons) = config.get("symbol_icons") {
            let enabled = icons["enabled"]
                .as_bool()
                .ok_or_else(|| anyhow::anyhow!("invalid symbol icon setting"))?;
            let overrides = icons["overrides"]
                .as_object()
                .ok_or_else(|| anyhow::anyhow!("invalid symbol icon overrides"))?;
            ensure!(
                overrides.len() <= 27
                    && overrides.iter().all(|(kind, icon)| !kind.is_empty()
                        && kind.len() <= 32
                        && kind.bytes().all(|c| c.is_ascii_lowercase())
                        && icon
                            .as_str()
                            .is_some_and(|s| s.len() <= 4096 && !s.chars().any(char::is_control))),
                "invalid symbol icon override"
            );
            options["plugin_config"] =
                json!({"lsp_symbols":{"icons":{"enabled":enabled,"overrides":overrides}}});
        }
        if let Some(settings) = config.get("inlay") {
            if settings.get("parameter_hints").is_some() {
                options["plugin_config"]["inlay_hints"] = settings.clone();
            } else if options.get("plugin_config").is_none() {
                options["plugin_config"] = json!({});
            }
        }
        let breadcrumbs = config.get("breadcrumbs").filter(|_| !readonly);
        if let Some(snapshot) = breadcrumbs {
            options["plugin_config"]["barbecue"] = breadcrumbs::options(snapshot)?;
        }
        // Preserve the shape of old load messages. Only K1 can supply
        // startup metadata and opt a particular owner into receiving cwd.
        if let Some(count) = config["startup_file_count"].as_u64() {
            options["startup_file_count"] = count.into();
        }
        if let Some(resumed) = config["startup_session_resumed"].as_bool() {
            options["startup_session_resumed"] = resumed.into();
        }
        let cwd = config["cwd"].as_str().map(str::to_owned);
        let project_root = config["project_root"]
            .as_str()
            .filter(|_| !readonly && config["project_search"] == true);
        let project_access = if config["project_search"] == true && !readonly {
            let access = lua.create_table()?;
            // Match the original picker's normalization before resolving
            // competing keys. The guest can replace its public text helpers.
            access.set(
                "normalize_chord",
                lua.create_function(|_, key: String| {
                    Ok(key.trim().to_ascii_lowercase().replace("ctrl-", "c-"))
                })?,
            )?;
            access.set("toggle", config["project_toggle"] == true)?;
            access.set("hidden", config["project_hidden"] == true)?;
            access.set("ignored", config["project_ignored"] == true)?;
            access.set("preview", config["project_preview"] == true)?;
            if config["project_panel"] == true {
                access.set("panel_open", config["project_panel_open"] == true)?;
                access.set("panel_restore", config["project_panel_restore"] == true)?;
                access.set(
                    "install_panel",
                    lua.load(include_str!("project_panel.lua"))
                        .into_function()?,
                )?;
            }
            if let Some(root) = project_root {
                access.set("root", root)?;
                access.set("split", config["project_split"] == true)?;
            }
            Some(access)
        } else {
            None
        };
        if let Some(root) = project_root {
            options["cwd"] = json!(root);
        }
        let config_state = state.clone();
        let setting = lua.create_function(move |lua, key: Option<String>| {
            if readonly {
                config_state.lock().unwrap().violation = true;
                return Err(mlua::Error::runtime(READONLY));
            }
            let mut current = options.clone();
            let (theme, ready) = {
                let turn = config_state.lock().unwrap();
                (turn.theme.clone(), turn.ready)
            };
            if let Some(theme) = theme {
                current["theme"] = theme;
            }
            if ready && let Some(dir) = &cwd {
                current["cwd"] = json!(dir);
            }
            lua.to_value(key.as_deref().map_or(&current, |k| &current[k]))
        })?;
        let dialog_state = state.clone();
        // Freeze callback data before control returns to the script. No
        // handles, plugin data or callbacks ever need to cross into K1.
        let freeze_dialog =
            lua.create_function(move |lua, (input, items): (mlua::Value, Option<bool>)| {
                let budget = {
                    let mut turn = dialog_state.lock().unwrap();
                    if readonly {
                        turn.violation = true;
                        return Err(mlua::Error::runtime(READONLY));
                    }
                    if turn.command_id.is_none() {
                        return Err(mlua::Error::runtime("dialog requires a command"));
                    }
                    // Project results match K1's 2 MiB file query budget.
                    // Normalized symbol batches can also exceed the 512 KiB
                    // limit for an ordinary dialog before projection.
                    if items == Some(true)
                        && input.as_table().is_some_and(|rows| {
                            (turn.project_picker && turn.live_picker && rows.raw_len() <= 500)
                                || (turn.has_symbols && rows.raw_len() <= 64)
                        })
                    {
                        2 * 1024 * 1024
                    } else {
                        512 * 1024
                    }
                };
                let data = decode_bounded(lua, input, budget).map_err(mlua::Error::runtime)?;
                lua.to_value(&data)
            })?;
        let symbol_access = breadcrumbs.is_some_and(|b| b["symbols"] == true);
        let project_search = if config["project_search"] == true && !readonly {
            Some(
                lua.load(include_str!("project_search.lua"))
                    .into_function()?,
            )
        } else {
            None
        };
        let view_query = if !readonly && config["history"] == true {
            Some("EditHistory")
        } else if !readonly && config["git_status"] == true {
            Some("SpawnProcess")
        } else {
            None
        };
        let install_workspace = view_query
            .is_some()
            .then(|| lua.load(include_str!("history.lua")).into_function())
            .transpose()?;
        let git_clock = (view_query == Some("SpawnProcess"))
            .then(|| {
                let start = std::time::Instant::now();
                lua.create_function(move |_, ()| Ok(start.elapsed().as_millis() as u64))
            })
            .transpose()?;
        let directory = config["directory_command"].as_str().filter(|_| !readonly);
        let install_tree = directory
            .map(|_| lua.load(include_str!("tree.lua")).into_function())
            .transpose()?;
        let (env, ctx, finish): (Table, Table, Function) =
            lua.load(include_str!("bindings.lua")).call((
                emit(&lua, state.clone(), "Print", readonly)?,
                emit(&lua, state.clone(), "PrintWarning", readonly)?,
                captured,
                host_request(&lua, state.clone(), readonly, view_query, meter.clone())?,
                lua.create_function(|lua, table: Option<Table>| {
                    let array = match table {
                        Some(t) => t,
                        None => lua.create_table()?,
                    };
                    array.set_metatable(Some(lua.array_metatable()))?;
                    Ok(array)
                })?,
                setting,
                lua.null(),
                lua.load(include_str!("dialogs.lua")).into_function()?,
                freeze_dialog,
                lua.load(include_str!("services.lua")).into_function()?,
                lua.load(include_str!("workspace_symbols.lua"))
                    .into_function()?,
                breadcrumbs.is_some(),
                if symbol_access {
                    Some(breadcrumbs::deferred_symbols(&lua, state.clone())?)
                } else {
                    None
                },
                if symbol_access {
                    Some(lua.load(include_str!("symbol_chain.lua")).into_function()?)
                } else {
                    None
                },
                project_search,
                (
                    project_access,
                    install_workspace,
                    git_clock,
                    directory,
                    install_tree,
                ),
            ))?;
        sdk::install(&lua, &ctx)?;
        viewport::install(&lua, &ctx, state.clone(), readonly)?;
        progress::install(&lua, &ctx, state.clone(), readonly)?;
        if breadcrumbs.is_some() {
            breadcrumbs::install(&lua, &ctx, state.clone())?;
        }
        let loader = modules::install(&lua, &env, &ctx, source.len(), fetch, frozen)?;
        lua.load(source)
            .set_mode(ChunkMode::Text)
            .set_environment(env)
            .exec()?;
        let modules = modules::seal(&loader);
        let (
            specs,
            subscriptions,
            declarations,
            configure,
            configured,
            service_handlers,
            panel_event,
            directory_panel,
        ): (
            Table,
            Table,
            Table,
            Function,
            bool,
            Function,
            Option<Function>,
            Option<String>,
        ) = finish.call(())?;
        let mut hooks = BTreeMap::new();
        for pair in declarations.pairs::<String, Function>() {
            let (key, func) = pair?;
            ensure!(
                matches!(
                    key.as_str(),
                    "activate" | "deactivate" | "before_exit" | "state_import" | "state_export"
                ),
                "unsupported lifecycle hook"
            );
            hooks.insert(key, func);
        }
        let mut commands = BTreeMap::new();
        for spec in specs.sequence_values::<Table>() {
            let (name, cmd) = Command::read(&lua, spec?)?;
            ensure!(commands.insert(name, cmd).is_none(), "duplicate command");
        }
        let mut events = BTreeMap::<String, Vec<Function>>::new();
        for registration in subscriptions.sequence_values::<Table>() {
            let pair = registration?;
            let event: String = pair.raw_get(1)?;
            if event != breadcrumbs::ACTION || breadcrumbs.is_none() {
                ensure!(supported_event(&event), "unknown event");
            }
            events.entry(event).or_default().push(pair.raw_get(2)?);
        }
        ensure!(
            !commands.is_empty() || !events.is_empty() || !hooks.is_empty() || configured,
            "no declarations"
        );
        Ok(Self {
            bar: breadcrumbs.map(breadcrumbs::Bar::new),
            initial_bar: breadcrumbs.cloned(),
            hints: None,
            initial_view: None,
            initial_info: None,
            overlay: None,
            layers: None,
            lua,
            ctx,
            commands,
            events,
            modules,
            hooks,
            configure,
            service_handlers,
            panel_event,
            directory_panel,
            active: false,
            triggers: None,
            source: source.to_owned(),
            meter,
            state,
        })
    }

    pub(super) fn catalog(&self) -> Value {
        let commands = self.commands.iter().map(|(name,cmd)| {
            json!({"name":name,"arguments":cmd.raw_args || !cmd.args.is_empty(),"agent":cmd.agent})
        }).collect::<Vec<_>>();
        let mut result =
            json!({"commands":commands,"events":self.events.keys().collect::<Vec<_>>()});
        if let Some(id) = &self.directory_panel {
            result["directory_panel"] = json!(id);
        }
        if self.hooks.contains_key("state_export") {
            result["exports"] = json!(true);
        }
        if self.hooks.contains_key("before_exit") {
            result["before_exit"] = json!(true);
        }
        result
    }

    pub(super) fn grant_progress(&mut self, surface: &Value) -> Result<()> {
        self.initial_info = Some(progress::info(surface)?);
        self.overlay = Some(progress::Overlay::default());
        self.events.entry("editor:ready".into()).or_default();
        Ok(())
    }

    pub(super) fn grant_inlay(&mut self, view: &Value) -> Result<()> {
        ensure!(
            view["viewport"]["buffer_index"].is_u64()
                && view["viewport"]["rows"].is_array()
                && view["info"].is_object(),
            "invalid inlay view"
        );
        self.hints = Some(inlay::Hints::install(
            &self.lua,
            &self.ctx,
            self.state.clone(),
        )?);
        self.initial_view = Some(view.clone());
        self.events.entry("editor:ready".into()).or_default();
        Ok(())
    }

    pub(super) fn grant_view(&mut self, view: &Value) -> Result<()> {
        ensure!(
            view["viewport"]["buffer_index"].is_u64() && view["info"].is_object(),
            "invalid initial view"
        );
        self.initial_view = Some(view.clone());
        self.layers = Some(viewport::Layers::default());
        // A successful load publishes its staged effects on the first
        // correlated ready event, never during evaluation or registration.
        self.events.entry("editor:ready".into()).or_default();
        Ok(())
    }

    fn attach_view(&self, view: &Value) {
        let mut turn = self.state.lock().unwrap();
        turn.snapshot = Some(view["info"].clone());
        turn.viewport = Some(view["viewport"].clone());
        turn.layers = self.layers.clone();
    }

    fn begin(&self, info: &Value) {
        self.meter.store(0, Ordering::Relaxed);
        *self.state.lock().unwrap() = Turn {
            snapshot: Some(info.clone()),
            ..Turn::default()
        };
    }

    fn hook(&self, name: &str, data: Option<&Value>) -> Result<Value> {
        let Some(func) = self.hooks.get(name) else {
            return Ok(Value::Null);
        };
        self.meter.store(0, Ordering::Relaxed);
        let (value, error): (mlua::Value, mlua::Value) = if let Some(value) = data {
            func.call((self.ctx.clone(), self.lua.to_value(value)?))?
        } else {
            func.call(self.ctx.clone())?
        };
        ensure!(
            !(value.is_nil() && error.is_table()),
            "hook returned an error"
        );
        decode(&self.lua, value).map_err(anyhow::Error::msg)
    }

    fn attach_bar(&mut self, snapshot: &Value) -> Result<(), &'static str> {
        if let Some(mut bar) = self.bar.take() {
            let info = bar.attach(snapshot)?;
            let mut turn = self.state.lock().unwrap();
            turn.snapshot = Some(info);
            turn.bar = Some(bar);
        }
        Ok(())
    }

    fn activate(&mut self, state: Option<&Value>) -> Result<Vec<(String, String)>> {
        self.begin(&Value::Null);
        if let Some(snapshot) = self.initial_bar.take() {
            self.attach_bar(&snapshot).map_err(anyhow::Error::msg)?;
            self.events.entry("editor:ready".into()).or_default();
            // Reload invalidates the view epoch even if the path stays
            // put. Republish the cached trail with a fresh host binding.
            self.events.entry("file:reloaded".into()).or_default();
        }
        {
            let mut turn = self.state.lock().unwrap();
            turn.initial_info = self.initial_info.take();
            turn.overlay = self.overlay.take();
            turn.hints = self.hints.take();
        }
        if let Some(view) = self.initial_view.take() {
            self.attach_view(&view);
        }
        self.configure.call::<()>(true)?;
        self.hook("activate", None)?;
        if let Some(value) = state {
            self.hook("state_import", Some(value))?;
        }
        self.configure.call::<()>(false)?;
        self.active = true;
        self.triggers = None;
        let turn = std::mem::take(&mut *self.state.lock().unwrap());
        self.layers = turn.layers;
        self.bar = turn.bar;
        self.hints = turn.hints;
        self.overlay = turn.overlay;
        Ok(turn.effects.messages)
    }

    pub(super) fn awaiting_state(&self) -> bool {
        !self.active && self.triggers.is_none()
    }

    pub(super) fn stage(
        &mut self,
        msg: &Value,
        manifest: Option<&package::Manifest>,
    ) -> Result<Value> {
        ensure!(self.awaiting_state(), "already staged");
        if msg["discovered"] == true
            && msg.get("state").is_none()
            && let Some(m) = manifest
            && (!m.activation.commands.is_empty() || !m.activation.events.is_empty())
        {
            let mut triggers = m.activation.clone();
            for event in &mut triggers.events {
                if let Some(name) = event.strip_prefix("onEvent:") {
                    *event = name.to_owned();
                }
                // A manifest trigger can wake a package without a Lua listener.
                if supported_event(event) {
                    self.events.entry(event.clone()).or_default();
                }
            }
            self.triggers = Some(triggers);
            return Ok(self.catalog());
        }
        let effects = self.activate(msg.get("state"))?;
        let mut catalog = self.catalog();
        if !effects.is_empty() {
            catalog["effects"] = json!(effects);
        }
        Ok(catalog)
    }

    pub(super) fn export(&self) -> Result<Value> {
        if !self.active {
            // A dormant package has never produced state. An active one
            // can deliberately export null, which must reach state_import.
            return Ok(json!({"inactive":true}));
        }
        self.begin(&Value::Null);
        let result = self.hook("state_export", None);
        *self.state.lock().unwrap() = Turn::default();
        let data = result?;
        ensure!(serde_json::to_vec(&data)?.len() <= LIMIT, "state too large");
        Ok(json!({"state":data}))
    }

    pub(super) fn before_exit(&self) {
        if self.active {
            self.begin(&Value::Null);
            let _ = self.hook("before_exit", None);
        }
    }

    pub(super) fn capture(&self, snapshot: &Value) -> bool {
        if !self.active || !self.hooks.contains_key("before_exit") {
            return false;
        }
        let Some(capture) = Capture::new(snapshot) else {
            return false;
        };
        self.begin(&Value::Null);
        self.state.lock().unwrap().capture = Some(capture);
        let outcome = self.hook("before_exit", Some(snapshot));
        let turn = std::mem::take(&mut *self.state.lock().unwrap());
        outcome.is_ok()
            && turn.effects.messages.is_empty()
            && turn.capture.is_some_and(|capture| capture.accepted)
    }

    pub(super) fn project_panel_event(&self, msg: &Value) -> Reply {
        let callback = self.panel_event.as_ref().ok_or(FAILED)?;
        let restore = msg["op"] == "project_panel_restore";
        let activate = msg["op"] == "project_panel_activate";
        if !self.active
            || msg["id"].as_u64().is_none()
            || msg.get("theme").is_some_and(|v| !v.is_string())
            || !msg.as_object().is_some_and(|fields| {
                fields.keys().all(|key| {
                    matches!(key.as_str(), "id" | "op" | "theme")
                        || restore && key == "row"
                        || !restore && matches!(key.as_str(), "handle" | "turn")
                        || activate && matches!(key.as_str(), "index" | "row_id")
                })
            })
        {
            return Err(FAILED);
        }
        let (handle, turn, seed) = if restore {
            let row = &msg["row"];
            if !row.is_object() {
                return Err(FAILED);
            }
            (0, 1, Some(self.lua.to_value(row).map_err(|_| FAILED)?))
        } else {
            (
                msg["handle"].as_u64().ok_or(FAILED)?,
                msg["turn"].as_u64().ok_or(FAILED)?,
                None,
            )
        };
        let row = if activate {
            Some((
                msg["index"].as_u64().ok_or(FAILED)?,
                msg["row_id"].as_str().ok_or(FAILED)?,
            ))
        } else {
            None
        };
        // Panel callbacks inherit no command, document or storage grant.
        self.begin(&Value::Null);
        let outcome =
            callback.call::<mlua::Value>((handle, turn, row.map(|r| r.0), row.map(|r| r.1), seed));
        let state = std::mem::take(&mut *self.state.lock().unwrap());
        if state.violation || !state.effects.messages.is_empty() {
            return Err(FAILED);
        }
        let returned = outcome.map_err(|_| FAILED)?;
        if restore {
            return Ok(json!({"effects":[], "restored_panel":true}));
        }
        if let Some((index, row_id)) = row {
            let location = decode(&self.lua, returned)?;
            return Ok(json!({"effects":[], "project_panel_open":{
                "handle":handle,"turn":turn,"index":index,"row_id":row_id,
                "direction":"current","location":location
            }}));
        }
        Ok(json!({"effects":[]}))
    }

    pub(super) fn invoke(&mut self, name: &str, event: bool, raw: &str, msg: &Value) -> Reply {
        let mut initial = Vec::new();
        if let Some(t) = &self.triggers {
            let names = if event { &t.events } else { &t.commands };
            if !names.iter().any(|v| v == name) {
                return if event {
                    Ok(json!({"effects":[]}))
                } else {
                    Err("Unknown plugin command")
                };
            }
            initial = self.activate(None).map_err(|_| FAILED)?;
        }
        let mut reply = self.run(name, event, raw, msg)?;
        if !initial.is_empty()
            && let Some(effects) = reply["effects"].as_array_mut()
        {
            effects.splice(0..0, initial.into_iter().map(|m| json!(m)));
        }
        Ok(reply)
    }

    fn command(&self, name: &str, raw: &str, cmd: &Command) -> Result<(), &'static str> {
        type Returns = (mlua::Value, mlua::Value);
        let returned = if cmd.args.is_empty() && !cmd.raw_args {
            cmd.run.call::<Returns>(self.ctx.clone())
        } else {
            let data = if cmd.args.is_empty() {
                json!({"name":name,"args":raw.split_whitespace().collect::<Vec<_>>(),"raw_args":raw})
            } else {
                match cmd.arguments(name, raw) {
                    Ok(v) => v,
                    Err(warning) => {
                        return self
                            .state
                            .lock()
                            .unwrap()
                            .effects
                            .push("PrintWarning", &warning)
                            .map_err(|_| FAILED);
                    }
                }
            };
            let args = self.lua.to_value(&data).map_err(|_| INVALID)?;
            cmd.run.call::<Returns>((self.ctx.clone(), args))
        };
        let (value, err) = returned.map_err(|_| FAILED)?;
        let result = decode(&self.lua, value)?;
        if let mlua::Value::Table(error) = err {
            let warning = error.get::<String>("message").map_err(|_| FAILED)?;
            return self
                .state
                .lock()
                .unwrap()
                .effects
                .push("PrintWarning", &format!("{name}: {warning}"))
                .map_err(|_| FAILED);
        }
        cmd.validate_result(&result)
    }

    fn bar_action(&self, msg: &Value) -> Reply {
        let payload = self
            .bar
            .as_ref()
            .ok_or(INVALID)?
            .action(&msg["breadcrumbs"], &msg["payload"])?;
        let Some([callback]) = self.events.get(breadcrumbs::ACTION).map(Vec::as_slice) else {
            return Err(INVALID);
        };
        let args = self.lua.to_value(&payload).map_err(|_| INVALID)?;
        self.state.lock().unwrap().jump = Some(breadcrumbs::Jump::default());
        let result = callback.call::<(mlua::Value, mlua::Value)>((self.ctx.clone(), args));
        let turn = std::mem::take(&mut *self.state.lock().unwrap());
        let (value, err) = result.map_err(|_| FAILED)?;
        let jump = turn.jump.ok_or(INVALID)?;
        if jump.invalid
            || !turn.effects.messages.is_empty()
            || err.is_table()
            || decode(&self.lua, value).is_err()
        {
            return Err(FAILED);
        }
        Ok(json!({"effects":[], "breadcrumb_jump":jump.target}))
    }

    pub(super) fn run(&mut self, name: &str, event: bool, raw: &str, msg: &Value) -> Reply {
        // A theme preview is private to the painter. Only the next queued
        // invocation receives a new, committed configuration snapshot.
        let theme = msg.get("theme").filter(|v| v.is_string()).cloned();
        if event {
            self.begin(&Value::Null);
            if name == breadcrumbs::ACTION {
                return self.bar_action(msg);
            }
            let saved = if matches!(name, "file:saved" | "file:reloaded") {
                self.bar
                    .as_mut()
                    .filter(|b| b.has_symbols())
                    .map(|b| {
                        b.refresh(
                            &msg["payload"],
                            name == "file:reloaded" || msg["breadcrumbs"]["renamed"] == true,
                        )
                    })
                    .transpose()?
            } else {
                None
            };
            let label = if saved.is_some() { "file:saved" } else { name };
            self.attach_bar(&msg["breadcrumbs"])?;
            let mut outline = None;
            if name == breadcrumbs::RESULT {
                let mut turn = self.state.lock().unwrap();
                match turn
                    .bar
                    .as_mut()
                    .ok_or(INVALID)?
                    .take_callback(&msg["payload"])
                {
                    Ok(next) => outline = Some(next),
                    Err(reason) => {
                        self.bar = turn.bar.take();
                        return Err(reason);
                    }
                }
            }
            if name == "window:closed"
                && let Some(id) = msg["payload"]["window_id"].as_u64()
                && let Some(bar) = self.state.lock().unwrap().bar.as_mut()
            {
                bar.close_window(id);
            }
            if (self.layers.is_some() || self.hints.is_some())
                && let Some(view) = msg.get("view")
            {
                self.attach_view(view);
            }
            let hint_callback = if let Some(hints) = &mut self.hints {
                hints.begin(name, &msg["payload"])?
            } else if name == inlay::RESULT {
                return Err(INVALID);
            } else {
                None
            };
            {
                let mut turn = self.state.lock().unwrap();
                turn.event_id = msg["id"].as_u64();
                turn.hints = self.hints.take();
                turn.overlay = self.overlay.clone();
                turn.ready = name == "editor:ready";
                turn.theme = theme;
            }
            let mut callbacks = self.events.get(label).cloned().unwrap_or_default();
            if name == "timeout:callback" || name.starts_with("process:") {
                let payload = self.lua.to_value(&msg["payload"]).map_err(|_| INVALID)?;
                self.meter.store(0, Ordering::Relaxed);
                let dynamic = self
                    .service_handlers
                    .call::<Vec<Function>>((name, payload))
                    .map_err(|_| FAILED)?;
                callbacks.extend(dynamic);
            }
            let mut failed = false;
            if let Some((callback, result)) = outline {
                let data = self.lua.to_value(&result).map_err(|_| INVALID)?;
                self.meter.store(0, Ordering::Relaxed);
                callback.call::<()>(data).map_err(|_| FAILED)?;
            }
            if let Some(callback) = hint_callback {
                let result = self
                    .lua
                    .to_value(&msg["payload"]["result"])
                    .map_err(|_| INVALID)?;
                let id = msg["payload"]["request_id"].as_u64().ok_or(INVALID)?;
                self.meter.store(0, Ordering::Relaxed);
                callback.call::<()>((result, id)).map_err(|_| FAILED)?;
            }
            for callback in callbacks {
                self.meter.store(0, Ordering::Relaxed);
                let args = self
                    .lua
                    .to_value(saved.as_ref().unwrap_or(&msg["payload"]))
                    .map_err(|_| INVALID)?;
                let result = callback.call::<(mlua::Value, mlua::Value)>((self.ctx.clone(), args));
                let ok = result.is_ok_and(|(value, err)| {
                    !(value.is_nil() && err.is_table()) && decode(&self.lua, value).is_ok()
                });
                if !ok {
                    failed = true;
                    self.state.lock().unwrap().effects.failed_listener();
                }
            }
            let turn = std::mem::take(&mut *self.state.lock().unwrap());
            let mut reply = json!({"effects":turn.effects.messages});
            if let Some(mut bar) = turn.bar {
                if failed {
                    return Err(FAILED);
                }
                bar.publish(&mut reply);
                bar.publish_requests(&mut reply);
                self.bar = Some(bar);
            }
            if let Some(mut hints) = turn.hints {
                if failed {
                    return Err(FAILED);
                }
                hints.publish(name, &mut reply)?;
                self.hints = Some(hints);
            }
            if !failed {
                self.overlay = turn.overlay;
            }
            if let Some(drawing) = &mut self.overlay {
                drawing.publish(&mut reply);
            }
            if let Some(layers) = turn.layers {
                let viewport = turn.viewport.as_ref().ok_or(INVALID)?;
                let buffer = viewport["buffer_index"].as_u64().ok_or(INVALID)?;
                if !failed {
                    self.layers = Some(layers);
                }
                if let Some(current) = &self.layers {
                    reply["decorations"] = current.visible(buffer, viewport);
                }
            }
            return Ok(reply);
        }
        let cmd = self.commands.get(name).ok_or("Unknown plugin command")?;
        self.begin(&msg["info"]);
        {
            let mut turn = self.state.lock().unwrap();
            turn.command_id = msg["id"].as_u64();
            turn.theme = theme;
            turn.windows = msg.get("windows").cloned();
            turn.viewport = msg.get("viewport").cloned();
        }
        let outcome = self.command(name, raw, cmd);
        let turn = std::mem::take(&mut *self.state.lock().unwrap());
        // A failed guest may have emitted messages before its export
        // was validated. Never attach those effects to an error reply.
        if turn.exporting_panel || turn.filtering_project {
            return Err(FAILED);
        }
        let mut result = json!({"effects":turn.effects.messages});
        if let Err(reason) = outcome {
            result["error"] = json!(reason);
        } else if turn.project_selection {
            if !turn.effects.messages.is_empty() {
                return Err(FAILED);
            }
            result["project_open"] = turn.project_open.ok_or(FAILED)?;
        }
        Ok(result)
    }

    pub(super) fn agent(&self, name: &str, raw: &str, info: &Value) -> Reply {
        let current = self
            .commands
            .get(name)
            .filter(|c| c.agent)
            .ok_or(UNDECLARED)?;
        current.arguments(name, raw).map_err(|_| INVALID)?;
        let fresh = Self::prepare(&self.source, true, None, self.modules.clone(), &Value::Null)
            .map_err(|_| FAILED)?;
        let cmd = fresh
            .commands
            .get(name)
            .filter(|c| c.agent)
            .ok_or(UNDECLARED)?;
        let args = cmd.arguments(name, raw).map_err(|_| INVALID)?;
        fresh.begin(info);
        let args = fresh.lua.to_value(&args).map_err(|_| INVALID)?;
        let returned = cmd
            .run
            .call::<(mlua::Value, mlua::Value)>((fresh.ctx.clone(), args));
        if fresh.state.lock().unwrap().violation {
            return Err(READONLY);
        }
        let (value, error) = returned.map_err(|_| FAILED)?;
        if value.is_nil() && error.is_table() {
            return Err(FAILED);
        }
        let result = decode(&fresh.lua, value)?;
        cmd.validate_result(&result)?;
        if result.to_string().len() > LIMIT {
            return Err("Invalid result");
        }
        Ok(json!({"result":result}))
    }
}

impl Drop for Plugin {
    fn drop(&mut self) {
        if self.active {
            self.begin(&Value::Null);
            self.state.lock().unwrap().layers = self.layers.take();
            self.state.lock().unwrap().overlay = self.overlay.take();
            if let Some(bar) = self.bar.take() {
                let mut turn = self.state.lock().unwrap();
                turn.bar = Some(bar);
                turn.retiring = true;
            }
            if let Some(hints) = self.hints.take() {
                let mut turn = self.state.lock().unwrap();
                turn.hints = Some(hints);
                turn.retiring = true;
            }
            let _ = self.hook("deactivate", None);
        }
    }
}

#[cfg(test)]
mod codec_tests {
    use super::*;
    use mlua::Value as V;

    fn plugin() -> Plugin {
        let source = r#"require("red").command{name="Probe", run=function() end}"#;
        Plugin::prepare(source, false, None, BTreeMap::new(), &Value::Null).unwrap()
    }

    #[test]
    fn empty_arrays_have_the_vm_tag_and_keep_table_identity() -> Result<()> {
        let vm = plugin();
        let array: Function = vm.ctx.get("array")?;
        let tag = vm.lua.array_metatable();
        let fresh: Table = array.call(())?;
        let input = vm.lua.create_table()?;
        let alias: Table = array.call(input.clone())?;
        assert_eq!(alias, input);
        assert_ne!(fresh, input);
        assert_eq!(fresh.metatable().as_ref(), Some(&tag));
        assert_eq!(input.metatable().as_ref(), Some(&tag));

        let codec: Table = vm.ctx.get("json")?;
        let decode: Function = codec.get("decode")?;
        let nested: Table = decode.call("[[],{}]")?;
        assert_eq!(nested.metatable().as_ref(), Some(&tag));
        assert_eq!(nested.get::<Table>(1)?.metatable(), Some(tag));
        assert_eq!(nested.get::<Table>(2)?.metatable(), None);
        Ok(())
    }

    #[test]
    fn local_json_limits_do_not_change_outbound_payloads() -> Result<()> {
        let vm = plugin();
        let codec: Table = vm.ctx.get("json")?;
        let encode: Function = codec.get("encode")?;
        let parse: Function = codec.get("decode")?;
        for len in [LIMIT - 1, LIMIT, 512 * 1024] {
            let text = "x".repeat(len);
            let quoted = format!(r#""{text}""#);
            assert_eq!(encode.call::<String>(text.as_str())?, quoted);
            let parsed = parse.call::<V>(quoted)?;
            assert_eq!(decode(&vm.lua, parsed.clone()).is_ok(), len < LIMIT);
            assert_eq!(parsed, V::String(vm.lua.create_string(text)?));
        }

        let nested = |n| format!("{}0{}", "[".repeat(n), "]".repeat(n));
        let data = parse.call::<V>(nested(64))?;
        assert!(decode(&vm.lua, data.clone()).is_err());
        assert_eq!(encode.call::<String>(data)?, nested(64));
        assert!(encode.call::<V>(parse.call::<V>(nested(65))?).is_err());
        assert!(parse.call::<V>(nested(127)).is_ok());
        assert!(parse.call::<V>(nested(128)).is_err());
        Ok(())
    }

    #[test]
    fn json_charges_shared_objects_per_occurrence_and_rejects_cycles() -> Result<()> {
        let lua = Lua::new();
        let pair: V = lua.load("local t = {x='abc'}; return {t,t}").eval()?;
        let read = |remaining| {
            Decode {
                remaining,
                local_json: true,
                path: Vec::new(),
            }
            .read(&lua, pair.clone())
        };
        let cost = 5 * size_of::<husk::HostValue>() + 2 * ("x".len() + "abc".len());
        assert!(read(cost).is_some());
        assert!(read(cost - 1).is_none());
        for src in [
            "local t = {}; t.x={t}; return t",
            "return {1,x=2}",
            "return {[2]=1}",
        ] {
            assert!(decode_for_json(&lua, lua.load(src).eval()?).is_err());
        }
        Ok(())
    }

    #[test]
    fn json_parser_preserves_numeric_types_and_last_duplicate() -> Result<()> {
        let vm = plugin();
        let codec: Table = vm.ctx.get("json")?;
        let parse: Function = codec.get("decode")?;
        let values: Table =
            parse.call(r#"[{"x":0,"x":null},9223372036854775807,9223372036854775808,-0]"#)?;
        assert_eq!(values.get::<Table>(1)?.get::<V>("x")?, vm.lua.null());
        assert!(matches!(values.get::<V>(2)?, V::Integer(i64::MAX)));
        assert!(matches!(values.get::<V>(3)?, V::Number(_)));
        assert!(matches!(values.get::<V>(4)?, V::Number(n) if n.is_sign_negative()));
        assert!(parse.call::<V>("[0] true").is_err());
        Ok(())
    }
}
