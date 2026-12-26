//! One optional, local VM process per plugin generation. No Red dependency.
//! The editor owns each process and decides which requests and effects are allowed.
mod lua;
mod modules;
mod package;
mod script;
mod sdk;

use anyhow::{Result, ensure};
use serde_json::{Value, json};
use std::io::{self, BufRead, Read, Write};

const LOAD: &str = "Plugin load failed";
const FAILED: &str = "Plugin command failed";
const INVALID: &str = "Invalid arguments";
const READONLY: &str = "Read-only violation";
const UNDECLARED: &str = "No agent declaration";
const LIMIT: usize = 64 * 1024;
type Reply = Result<Value, &'static str>;

#[derive(Default)]
struct Effects {
    messages: Vec<(String, String)>,
    bytes: usize,
}

impl Effects {
    // Only the VM driver can mark a failed listener. Keep its place in
    // the effect stream, including failures after an earlier success.
    fn failed_listener(&mut self) {
        self.messages.push(("ListenerFailed".into(), String::new()));
    }

    fn push(&mut self, op: &str, text: &str) -> Result<()> {
        ensure!(matches!(op, "Print" | "PrintWarning"), "unsupported action");
        ensure!(
            self.messages.len() < 128 && text.len() <= LIMIT - self.bytes,
            "message limit"
        );
        self.messages.push((op.into(), text.into()));
        self.bytes += text.len();
        Ok(())
    }
}

fn valid_name(s: &str) -> bool {
    !s.is_empty() && s.len() < 128 && !s.chars().any(|c| c.is_whitespace() || c.is_control())
}

fn supported_event(name: &str) -> bool {
    matches!(
        name,
        "editor:ready"
            | "editor:state_restored"
            | "viewport:changed"
            | "theme:changed"
            | "editor:resize"
            | "lsp:progress"
            | "file:saved"
            | "file:opened"
            | "file:reloaded"
            | "buffer:changed"
            | "cursor:moved"
            | "search:highlighted"
            | "search:cleared"
            | "mode:changed"
            | "window:buffer_changed"
            | "window:focused"
            | "window:layout_changed"
            | "window:closed"
            | "timeout:callback"
            | "agent:session_created"
            | "agent:turn_started"
            | "agent:update"
            | "agent:message_completed"
            | "agent:completed"
            | "agent:cancelled"
            | "agent:error"
    )
}

enum Guest {
    Lua(Box<lua::Plugin>),
    Husk(Box<script::Plugin>),
}

impl Guest {
    fn load(msg: &Value, manifest: Option<&package::Manifest>) -> Result<(Self, Value)> {
        let source = msg["source"].as_str().unwrap_or_default();
        ensure!(source.len() <= 512 * 1024, "source too large");
        if let Some(restore) = msg.get("project_panel_restore") {
            ensure!(
                restore == true && msg["project_panel"] == true,
                "invalid project panel restore grant"
            );
        }
        if let Some(open) = msg.get("project_panel_open") {
            ensure!(
                open == true && msg["project_panel"] == true && msg["project_open"] == true,
                "invalid project panel open grant"
            );
        }
        if let Some(panel) = msg.get("project_panel") {
            ensure!(
                panel == true && msg["project_search"] == true,
                "invalid project panel grant"
            );
        }
        if let Some(preview) = msg.get("project_preview") {
            ensure!(
                preview == true && msg["project_search"] == true,
                "invalid project preview binding"
            );
        }
        if let Some(hidden) = msg.get("project_hidden") {
            ensure!(
                hidden == true && msg["project_search"] == true,
                "invalid project hidden grant"
            );
        }
        if let Some(ignored) = msg.get("project_ignored") {
            ensure!(
                ignored == true && msg["project_search"] == true,
                "invalid project ignored grant"
            );
        }
        if let Some(toggle) = msg.get("project_toggle") {
            ensure!(
                toggle == true && msg["project_search"] == true,
                "invalid project toggle grant"
            );
        }
        if let Some(split) = msg.get("project_split") {
            ensure!(
                split == true && msg["project_open"] == true,
                "invalid project split grant"
            );
        }
        if msg.get("project_open").is_some() || msg.get("project_root").is_some() {
            ensure!(
                msg["project_search"] == true
                    && msg["project_open"] == true
                    && msg["project_root"].as_str().is_some_and(|path| {
                        path.starts_with('/') && path.len() < 4096 && !path.contains('\0')
                    }),
                "invalid project open grant"
            );
        }
        let modes = [
            "history",
            "git_status",
            "project_search",
            "directory_command",
        ];
        let mut requested = modes.into_iter().filter(|key| msg.get(*key).is_some());
        let mode = requested.next();
        if let Some(key) = mode {
            ensure!(
                (if key == "directory_command" {
                    msg[key].as_str().is_some_and(valid_name)
                } else {
                    msg[key] == true
                }) && requested.next().is_none()
                    && msg["language"] == "lua"
                    && manifest.is_none()
                    && msg["discovered"] != true
                    && ["view", "progress", "symbols", "inlay", "breadcrumbs"]
                        .iter()
                        .all(|key| msg.get(*key).is_none())
                    && (msg["config"].is_object() || msg["config"].is_null()),
                "invalid {} grant",
                key.replace('_', " ")
            );
        }
        let (mut guest, catalog) = match msg["language"].as_str() {
            Some("lua") => {
                let mut config = msg["config"].clone();
                if let Some(fields) = config.as_object_mut() {
                    for key in modes {
                        fields.remove(key);
                    }
                    fields.remove("symbol_icons");
                    fields.remove("inlay");
                    fields.remove("breadcrumbs");
                    fields.remove("project_root");
                    fields.remove("project_split");
                    fields.remove("project_toggle");
                    fields.remove("project_hidden");
                    fields.remove("project_ignored");
                    fields.remove("project_preview");
                    fields.remove("project_panel");
                    fields.remove("project_panel_open");
                    fields.remove("project_panel_restore");
                }
                if let Some(key) = mode {
                    config[key] = msg[key].clone();
                }
                if msg["project_search"] == true {
                    config["project_toggle"] = (msg["project_toggle"] == true).into();
                    config["project_hidden"] = (msg["project_hidden"] == true).into();
                    config["project_ignored"] = (msg["project_ignored"] == true).into();
                    config["project_preview"] = (msg["project_preview"] == true).into();
                    config["project_panel"] = (msg["project_panel"] == true).into();
                    config["project_panel_open"] = (msg["project_panel_open"] == true).into();
                    config["project_panel_restore"] = (msg["project_panel_restore"] == true).into();
                    if msg["project_open"] == true {
                        config["project_root"] = msg["project_root"].clone();
                        config["project_split"] = (msg["project_split"] == true).into();
                    }
                }
                if let Some(snapshot) = msg.get("breadcrumbs") {
                    ensure!(
                        manifest.is_none()
                            && msg["discovered"] != true
                            && msg.get("view").is_none()
                            && msg.get("progress").is_none()
                            && (config.is_object() || config.is_null()),
                        "unexpected breadcrumb grant"
                    );
                    config["breadcrumbs"] = snapshot.clone();
                }
                if let Some(settings) = msg.get("inlay") {
                    ensure!(
                        manifest.is_none()
                            && msg["discovered"] != true
                            && msg.get("view").is_some()
                            && msg.get("progress").is_none()
                            && (config.is_object() || config.is_null())
                            && settings.as_object().is_some_and(|values| {
                                values.iter().all(|(key, value)| {
                                    key == "parameter_hints" && value.is_boolean()
                                })
                            }),
                        "invalid inlay grant"
                    );
                    config["inlay"] = settings.clone();
                }
                if let Some(icons) = msg.get("symbols") {
                    ensure!(
                        manifest.is_none() && msg["discovered"] != true,
                        "unexpected symbol settings"
                    );
                    ensure!(
                        config.is_object() || config.is_null(),
                        "invalid plugin config"
                    );
                    config["symbol_icons"] = icons.clone();
                }
                let mut vm = lua::Plugin::prepare(
                    source,
                    false,
                    msg["id"].as_u64(),
                    package::Sources::new(),
                    &config,
                )?;
                if let Some(view) = msg.get("view") {
                    ensure!(msg["discovered"] != true, "unexpected viewport");
                    if msg.get("inlay").is_some() {
                        vm.grant_inlay(view)?;
                    } else {
                        vm.grant_view(view)?;
                    }
                }
                if let Some(surface) = msg.get("progress") {
                    ensure!(
                        msg["discovered"] != true
                            && manifest.is_none()
                            && msg.get("view").is_none(),
                        "unexpected progress grant"
                    );
                    vm.grant_progress(surface)?;
                }
                let catalog = vm.catalog();
                (Self::Lua(Box::new(vm)), catalog)
            }
            Some("hk") => {
                let vm = script::Plugin::new(source)?;
                let catalog = vm.catalog();
                (Self::Husk(Box::new(vm)), catalog)
            }
            _ => anyhow::bail!("unsupported language"),
        };
        if let Some(m) = manifest {
            m.check(msg, &catalog)?;
        }
        let catalog = match &mut guest {
            Self::Lua(_) if msg["prepare"] == true => {
                ensure!(msg.get("state").is_none(), "unexpected state");
                json!({"prepared":true})
            }
            Self::Lua(vm) => vm.stage(msg, manifest)?,
            Self::Husk(_) => {
                ensure!(msg["prepare"] != true, "unsupported reload");
                catalog
            }
        };
        Ok((guest, catalog))
    }

    fn dispatch(&mut self, msg: &Value) -> Reply {
        let op = msg["op"].as_str().ok_or(FAILED)?;
        if let Self::Lua(vm) = self
            && vm.awaiting_state()
        {
            let has_state = msg.get("state").is_some();
            let inactive = msg.get("inactive");
            if op != "activate"
                || !matches!(
                    (has_state, inactive),
                    (true, None) | (false, Some(Value::Bool(true)))
                )
            {
                return Err(LOAD);
            }
            return vm.stage(msg, None).map_err(|_| LOAD);
        }
        if op == "export" {
            return match self {
                Self::Lua(vm) => vm.export().map_err(|_| LOAD),
                Self::Husk(_) => Err(LOAD),
            };
        }
        if matches!(
            op,
            "project_panel_close" | "project_panel_activate" | "project_panel_restore"
        ) {
            return match self {
                Self::Lua(vm) => vm.project_panel_event(msg),
                Self::Husk(_) => Err(FAILED),
            };
        }
        let name = msg["name"].as_str().ok_or(FAILED)?;
        let args = msg["args"].as_str().unwrap_or_default();
        if op == "agent" {
            return match self {
                Self::Lua(vm) => vm.agent(name, args, &msg["info"]),
                Self::Husk(_) => Err(UNDECLARED),
            };
        }
        if !matches!(op, "command" | "event") {
            return Err(FAILED);
        }
        let event = op == "event";
        match self {
            Self::Lua(vm) => vm.invoke(name, event, args, msg),
            Self::Husk(vm) => vm.run(name, event, args, &msg["payload"]),
        }
    }
}

fn dispatch(
    slot: &mut Option<Guest>,
    manifest: &mut Option<package::Manifest>,
    msg: &Value,
) -> Value {
    let reply = if msg["op"] == "manifest" && slot.is_none() && manifest.is_none() {
        package::Manifest::parse(msg["source"].as_str().unwrap_or_default())
            .map(|m| {
                let out = m.describe();
                *manifest = Some(m);
                out
            })
            .map_err(|_| LOAD)
    } else if msg["op"] == "load" {
        if slot.is_some() {
            Err(LOAD)
        } else {
            Guest::load(msg, manifest.as_ref())
                .map(|(vm, catalog)| {
                    *slot = Some(vm);
                    catalog
                })
                .map_err(|_| LOAD)
        }
    } else {
        slot.as_mut().ok_or(FAILED).and_then(|vm| vm.dispatch(msg))
    };
    let mut body = reply.unwrap_or_else(|error| json!({"error":error}));
    body["id"] = msg["id"].clone();
    body
}

// Keep stdout exclusively for framed replies. A broken stream retires this VM.
fn receive(input: &mut impl BufRead) -> Result<Option<Value>> {
    let mut size = None;
    let mut remaining = 8192;
    loop {
        let mut line = String::new();
        let n = input.by_ref().take(remaining).read_line(&mut line)?;
        if n == 0 && remaining == 8192 {
            return Ok(None);
        }
        ensure!(line.ends_with("\r\n"), "invalid frame");
        remaining -= n as u64;
        if line == "\r\n" {
            break;
        }
        if let Some(value) = line.strip_prefix("Content-Length:") {
            ensure!(size.is_none(), "duplicate length");
            size = Some(value.trim().parse::<usize>()?);
        }
    }
    let size = size.unwrap_or_default();
    ensure!((1..=4 * 1024 * 1024).contains(&size), "invalid length");
    let mut bytes = vec![0; size];
    input.read_exact(&mut bytes)?;
    let msg: Value = serde_json::from_slice(&bytes)?;
    ensure!(msg["id"].is_u64(), "invalid request");
    Ok(Some(msg))
}

fn send(out: &mut impl Write, value: &Value) -> Result<()> {
    let body = serde_json::to_vec(value)?;
    ensure!(body.len() <= 512 * 1024, "reply too large");
    write!(out, "Content-Length: {}\r\n\r\n", body.len())?;
    out.write_all(&body)?;
    out.flush()?;
    Ok(())
}

fn main() -> Result<()> {
    let mut slot = None;
    let mut manifest = None;
    // Release the input lock before invoking the callback. A command can
    // exchange document requests on this same stream before returning.
    loop {
        let Some(msg) = receive(&mut io::stdin().lock())? else {
            break;
        };
        if msg["op"] == "capture" {
            let accepted = matches!(&slot, Some(Guest::Lua(vm))
                if msg.as_object().is_some_and(|fields| fields.len() == 3)
                    && vm.capture(&msg["snapshot"]));
            send(
                &mut io::stdout().lock(),
                &json!({"id":msg["id"],"capture":accepted}),
            )?;
            // Keep the authenticated process alive for the editor's final
            // ownership check. No further command or hook can be dispatched.
            ensure!(
                io::stdin().lock().fill_buf()?.is_empty(),
                "input after capture"
            );
            break;
        }
        if msg["op"] == "exit" {
            if let Some(Guest::Lua(vm)) = &slot {
                vm.before_exit();
            }
            break;
        }
        let response = dispatch(&mut slot, &mut manifest, &msg);
        send(&mut io::stdout().lock(), &response)?;
    }
    Ok(())
}

#[cfg(test)]
mod tests;
