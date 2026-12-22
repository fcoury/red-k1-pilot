//! One optional, local VM process per plugin generation. No Red dependency.
//! The editor owns each process and decides which requests and effects are allowed.
mod lua;
mod script;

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
            | "editor:resize"
            | "file:saved"
            | "file:opened"
            | "file:reloaded"
            | "buffer:changed"
            | "cursor:moved"
            | "mode:changed"
            | "window:buffer_changed"
            | "window:focused"
            | "window:layout_changed"
            | "window:closed"
    )
}

enum Guest {
    Lua(lua::Plugin),
    Husk(Box<script::Plugin>),
}

impl Guest {
    fn load(msg: &Value) -> Result<(Self, Value)> {
        let source = msg["source"].as_str().unwrap_or_default();
        ensure!(source.len() <= 512 * 1024, "source too large");
        match msg["language"].as_str() {
            Some("lua") => {
                let vm = lua::Plugin::new(source, false)?;
                let catalog = vm.catalog();
                Ok((Self::Lua(vm), catalog))
            }
            Some("hk") => {
                let vm = script::Plugin::new(source)?;
                let catalog = vm.catalog();
                Ok((Self::Husk(Box::new(vm)), catalog))
            }
            _ => anyhow::bail!("unsupported language"),
        }
    }

    fn dispatch(&mut self, msg: &Value) -> Reply {
        let op = msg["op"].as_str().ok_or(FAILED)?;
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
            Self::Lua(vm) => vm.run(name, event, args, msg),
            Self::Husk(vm) => vm.run(name, event, args, &msg["payload"]),
        }
    }
}

fn dispatch(slot: &mut Option<Guest>, msg: &Value) -> Value {
    let reply = if msg["op"] == "load" {
        if slot.is_some() {
            Err(LOAD)
        } else {
            Guest::load(msg)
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
    // Release the input lock before invoking the callback. A command can
    // exchange document requests on this same stream before returning.
    loop {
        let Some(msg) = receive(&mut io::stdin().lock())? else {
            break;
        };
        let response = dispatch(&mut slot, &msg);
        send(&mut io::stdout().lock(), &response)?;
    }
    Ok(())
}

#[cfg(test)]
mod tests;
