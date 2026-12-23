//! The breadcrumb window bar. One script owns the staged configuration
//! and cached segments. K1 binds each reply to a live window and document.
use super::*;
use serde::Deserialize;

pub(super) const ACTION: &str = "window_bar:action:barbecue";
pub(super) const RESULT: &str = "lsp:breadcrumb-result";

#[derive(Deserialize, PartialEq)]
#[serde(deny_unknown_fields)]
struct Window {
    window_id: u64,
    document_id: u64,
    buffer_index: u32,
    revision: u64,
    breadcrumb_components: Vec<String>,
    cursor: Cursor,
}

#[derive(Deserialize, PartialEq)]
#[serde(deny_unknown_fields)]
struct Cursor {
    x: u32,
    y: u32,
    lsp_character: u32,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Config {
    edge: String,
    overflow: String,
    priority: i32,
    truncate_marker: String,
    style: Value,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Segment {
    id: String,
    text: String,
    style: Value,
    action: Option<String>,
}

// The callback never owns an LSP handle. Keep only the newest
// continuation, while preserving both requests made during activation.
#[derive(Default)]
struct Outline {
    next: u32,
    pending: Option<Pending>,
    staged: Vec<Value>,
}

struct Pending {
    callback: Function,
    document: u64,
    revision: u64,
    file: String,
}

struct Trail {
    window: u64,
    path: Vec<String>,
    segments: Value,
}

#[derive(Default)]
pub(super) struct Bar {
    outline: Option<Outline>,
    jumps: bool,
    split: bool,
    sibling: Option<Window>,
    hide_directory: bool,
    hide_file: bool,
    marker: Option<String>,
    // Lua suppresses repeated updates by window ID. Remember both
    // possible panes across a split, even while neither bar is painted.
    rendered: Vec<Trail>,
    window: Option<Window>,
    // The pilot reuses its buffer number after Save As. Distinguish
    // path incarnations in the guest's per-document render cache only.
    renamed: BTreeMap<u64, u32>,
}

fn printable(s: &str) -> bool {
    !s.chars()
        .any(|ch| ch.is_control() || matches!(ch, '\u{2028}' | '\u{2029}'))
}

pub(super) fn options(input: &Value) -> Result<Value> {
    ensure!(
        input
            .get("split")
            .is_none_or(|v| v == true && input.get("symbols").is_none()),
        "split breadcrumbs are file-only"
    );
    ensure!(
        input
            .get("jumps")
            .is_none_or(|v| v == true && input["symbols"] == true),
        "breadcrumb navigation requires symbols"
    );
    ensure!(
        input.get("symbols").is_none_or(|v| v == true),
        "invalid symbol grant"
    );
    let options = input["options"]
        .as_object()
        .ok_or_else(|| anyhow::anyhow!("missing bar options"))?;
    for (name, value) in options {
        let valid = match name.as_str() {
            "icons" if input["symbols"] == true => value.as_object().is_some_and(|icons| {
                icons.len() == 1
                    && icons
                        .get("overrides")
                        .and_then(Value::as_object)
                        .is_some_and(|map| {
                            map.len() <= 32
                                && map.iter().all(|(k, v)| {
                                    !k.is_empty()
                                        && k.len() <= 32
                                        && k.bytes().all(|c| c.is_ascii_lowercase())
                                        && v.as_str()
                                            .is_some_and(|v| v.len() <= 4096 && printable(v))
                                })
                        })
            }),
            "enabled" | "show_file" | "show_directory" | "show_folder_icon" | "show_symbols"
            | "nerd_font" => value.is_boolean(),
            "separator" | "truncate_marker" => value
                .as_str()
                .is_some_and(|s| s.len() <= 4096 && printable(s)),
            _ => false,
        };
        ensure!(valid, "invalid breadcrumb option");
    }
    Ok(input["options"].clone())
}

impl Bar {
    pub(super) fn new(snapshot: &Value) -> Self {
        let options = &snapshot["options"];
        Self {
            split: snapshot["split"] == true,
            jumps: snapshot["jumps"] == true,
            outline: (snapshot["symbols"] == true
                && options["show_symbols"] != false
                && options["enabled"] != false)
                .then(Outline::default),
            hide_directory: options["show_directory"] == false,
            hide_file: options["show_file"] == false,
            ..Default::default()
        }
    }

    // A cache hit need not call update_window_bar. Reuse a trail only
    // if every displayed component still belongs to the current window.
    fn visible<'a>(&self, parts: &'a [String]) -> &'a [String] {
        let directories = parts.len().saturating_sub(1);
        let start = if self.hide_directory { directories } else { 0 };
        let end = if self.hide_file {
            directories
        } else {
            parts.len()
        };
        &parts[start..end]
    }

    fn parse_window(raw: &Value) -> Result<Window, &'static str> {
        let window: Window = serde_json::from_value(raw.clone()).map_err(|_| INVALID)?;
        if window.document_id > i32::MAX as u64
            || window
                .breadcrumb_components
                .iter()
                .map(|part| part.len() + 1)
                .sum::<usize>()
                > 4096
            || window
                .breadcrumb_components
                .iter()
                .any(|s| s.is_empty() || s.contains('/') || !printable(s))
        {
            return Err(INVALID);
        }
        Ok(window)
    }

    pub(super) fn attach(&mut self, snapshot: &Value) -> Reply {
        let light = snapshot["light"].as_bool().ok_or(INVALID)?;
        let window = Self::parse_window(&snapshot["window"])?;
        let sibling = snapshot
            .get("sibling")
            .map(Self::parse_window)
            .transpose()?;
        if let Some(other) = &sibling {
            let shared = other.document_id == window.document_id;
            if !self.split
                || other.window_id == window.window_id
                || shared != (other.buffer_index == window.buffer_index)
                || (shared
                    && (other.breadcrumb_components != window.breadcrumb_components
                        || other.revision != window.revision))
            {
                return Err(INVALID);
            }
        }
        // A renamed document can appear in both panes. Give the Lua cache
        // one new identity for it, even if focus changed in the same turn.
        let old = self.window.iter().chain(&self.sibling);
        for next in std::iter::once(&window).chain(
            sibling
                .iter()
                .filter(|s| s.document_id != window.document_id),
        ) {
            if old.clone().any(|prev| {
                prev.document_id == next.document_id
                    && prev.breadcrumb_components != next.breadcrumb_components
            }) {
                let version = self.renamed.entry(next.document_id).or_default();
                *version = version.checked_add(1).ok_or(INVALID)?;
            }
        }
        if self.split {
            self.rendered.retain(|t| {
                t.window == window.window_id
                    || sibling.as_ref().is_some_and(|s| s.window_id == t.window)
            });
        }
        if let Some(index) = self
            .rendered
            .iter()
            .position(|entry| entry.window == window.window_id)
        {
            let latest = self.rendered.remove(index);
            self.rendered.push(latest);
        }
        self.window = Some(window);
        self.sibling = sibling;
        let (r, g, b) = if light { (250, 248, 247) } else { (16, 16, 20) };
        Ok(json!({"theme":{"style":{"bg":{"Rgb":{"r":r,"g":g,"b":b}}}}}))
    }

    fn guest_document(&self, w: &Window) -> u64 {
        let version = self.renamed.get(&w.document_id).copied().unwrap_or(0);
        (u64::from(version) << 31) | w.document_id
    }

    fn guest_window(&self, w: &Window, active: bool) -> Value {
        let file = w.breadcrumb_components.join("/");
        let document = self.guest_document(w);
        json!({
            "id":w.window_id,"window_id":w.window_id,"active":active,
            "buffer_index":w.buffer_index,"document_id":document,
            "buffer_path":file,"breadcrumb_components":w.breadcrumb_components,
            "revision":w.revision,"cursor":{"x":w.cursor.x,"y":w.cursor.y},
            "lsp_position":{"line":w.cursor.y,"character":w.cursor.lsp_character}
        })
    }

    pub(super) fn windows(&self) -> Option<Value> {
        let mut windows = vec![self.guest_window(self.window.as_ref()?, true)];
        if let Some(sibling) = &self.sibling {
            windows.push(self.guest_window(sibling, false));
        }
        Some(json!({"windows":windows}))
    }

    pub(super) fn has_symbols(&self) -> bool {
        self.outline.is_some()
    }

    // Ordinary saves keep the guest's displayed trail while a refresh
    // runs. Reload and Save As replace the source, even when both paths
    // project to the same basename.
    pub(super) fn refresh(&mut self, payload: &Value, replaced: bool) -> Reply {
        let id = payload["document_id"]
            .as_u64()
            .filter(|id| *id <= i32::MAX as u64)
            .ok_or(INVALID)?;
        let version = self.renamed.get(&id).copied().unwrap_or(0);
        let document = (u64::from(version) << 31) | id;
        let mut saved = payload.clone();
        saved["document_id"] = document.into();
        if replaced {
            self.renamed
                .insert(id, version.checked_add(1).ok_or(INVALID)?);
            if self.window.as_ref().is_some_and(|w| w.document_id == id) {
                // attach() must not count this rename twice.
                self.window = None;
            }
        }
        if let Some(outline) = self.outline.as_mut()
            && outline
                .pending
                .as_ref()
                .is_some_and(|p| p.document == document)
        {
            outline.pending = None;
        }
        Ok(saved)
    }

    fn schedule(&mut self, index: u32, callback: Function) -> mlua::Result<u32> {
        let window = self
            .window
            .as_ref()
            .ok_or_else(|| mlua::Error::runtime("no breadcrumb window"))?;
        let doc = self.guest_document(window);
        let outline = self
            .outline
            .as_mut()
            .ok_or_else(|| mlua::Error::runtime("no breadcrumb symbols"))?;
        if window.buffer_index != index
            || window.breadcrumb_components.is_empty()
            || outline.staged.len() >= 2
            || outline.next >= i32::MAX as u32
        {
            return Err(mlua::Error::runtime("invalid outline request"));
        }
        outline.next += 1;
        outline.pending = Some(Pending {
            callback,
            document: doc,
            revision: window.revision,
            file: window.breadcrumb_components.join("/"),
        });
        outline
            .staged
            .push(json!({"request_id":outline.next,"buffer_index":index,
            "document_id":window.document_id,"revision":window.revision}));
        Ok(outline.next)
    }

    pub(super) fn take_callback(
        &mut self,
        payload: &Value,
    ) -> Result<(Function, Value), &'static str> {
        let w = self.window.as_ref().ok_or(INVALID)?;
        let doc = self.guest_document(w);
        let outline = self.outline.as_mut().ok_or(INVALID)?;
        let pending = outline.pending.as_ref().ok_or(INVALID)?;
        if payload["request_id"] != outline.next
            || pending.document != doc
            || pending.revision != w.revision
            || pending.file != w.breadcrumb_components.join("/")
        {
            return Err(INVALID);
        }
        let mut result = payload["result"].clone();
        match result["ok"].as_bool() {
            Some(true)
                if result["document_id"] == w.document_id
                    && result["buffer_index"] == w.buffer_index
                    && result["revision"] == w.revision
                    && result["file"] == pending.file
                    && result["symbols"]
                        .as_array()
                        .is_some_and(|r| r.len() <= 4096) =>
            {
                result["document_id"] = doc.into();
            }
            Some(false) => {
                result = json!({"ok":false,"error":"document symbols unavailable"});
            }
            _ => return Err(INVALID),
        }
        Ok((outline.pending.take().ok_or(INVALID)?.callback, result))
    }

    pub(super) fn publish_requests(&mut self, reply: &mut Value) {
        let (Some(outline), Some(w)) = (&mut self.outline, &self.window) else {
            return;
        };
        let mut current = std::mem::take(&mut outline.staged);
        current.retain(|r| {
            r["document_id"] == w.document_id
                && r["revision"] == w.revision
                && r["buffer_index"] == w.buffer_index
        });
        if !current.is_empty() {
            reply["breadcrumb_requests"] = Value::Array(current);
        }
    }

    fn create(&mut self, name: &str, raw: Value) -> Result<()> {
        let spec: Config = serde_json::from_value(raw)?;
        ensure!(
            name == "barbecue"
                && spec.edge == "top"
                && spec.overflow == "truncate_left"
                && spec.priority == 100
                && spec.style["semantic"].is_object()
                && spec.truncate_marker.len() <= 4096
                && printable(&spec.truncate_marker),
            "unsupported window bar"
        );
        self.marker = Some(spec.truncate_marker);
        Ok(())
    }

    fn update(&mut self, name: &str, id: u64, raw: Value) -> Result<()> {
        let Some(window) = self
            .window
            .iter()
            .chain(&self.sibling)
            .find(|w| w.window_id == id)
        else {
            anyhow::bail!("missing window")
        };
        ensure!(
            name == "barbecue" && raw.as_array().is_some_and(|a| a.len() <= 512),
            "invalid breadcrumb update"
        );
        // A deferred window read may finish after configuration closed
        // the bar. WindowBarManager ignores updates to a closed bar.
        let Some(marker) = &self.marker else {
            return Ok(());
        };
        let source: Vec<Segment> = serde_json::from_value(raw)?;
        let mut size = marker.len();
        let mut ids = std::collections::BTreeSet::new();
        let mut segments = Vec::with_capacity(source.len());
        for row in source {
            size += row.text.len();
            let symbol = row.id.strip_prefix("symbol:");
            let mut part = json!({"id":row.id,"text":row.text});
            if let Some(id) = symbol {
                ensure!(
                    self.has_symbols()
                        && !id.is_empty()
                        && row.action.as_deref()
                            == Some(format!("jump:{}:{id}", self.guest_document(window)).as_str())
                        && row.style.get("style").is_none(),
                    "invalid breadcrumb symbol"
                );
                // Navigation stays private to the VM. The display
                // receives no action string or executable command.
                part["current"] = Value::Bool(row.style["semantic"]["bold"] == true);
            } else {
                ensure!(row.action.is_none(), "unsupported bar action");
            }
            ensure!(
                size <= LIMIT
                    && !row.text.is_empty()
                    && printable(&row.text)
                    && printable(&row.id)
                    && ids.insert(row.id.clone())
                    && (symbol.is_some()
                        || matches!(row.id.as_str(), "file" | "file-icon")
                        || row.id.starts_with("separator:")
                        || row.id.starts_with("directory:"))
                    && row.style["semantic"].is_object(),
                "invalid breadcrumb segment"
            );
            if let Some(style) = row.style.get("style") {
                let [r, g, b] = viewport::channels(&style["fg"])
                    .ok_or_else(|| anyhow::anyhow!("invalid bar color"))?;
                ensure!(
                    row.id == "file-icon"
                        && style["bg"].is_null()
                        && style["bold"] == false
                        && style["italic"] == false,
                    "invalid icon"
                );
                part["fg"] = u32::from_be_bytes([0, r, g, b]).into();
            }
            segments.push(part);
        }
        self.rendered.retain(|entry| entry.window != id);
        if self.rendered.len() == 2 {
            self.rendered.remove(0);
        }
        self.rendered.push(Trail {
            window: id,
            path: self.visible(&window.breadcrumb_components).to_vec(),
            segments: Value::Array(segments),
        });
        Ok(())
    }

    // Resolve only an ID in the most recently published trail. The VM knows
    // the document incarnation used by the Lua cache after a rename. The
    // editor independently owns the hit test and the permitted destination.
    pub(super) fn action(&self, snapshot: &Value, payload: &Value) -> Result<Value, &'static str> {
        let window = self.window.as_ref().ok_or(INVALID)?;
        let seen: Window =
            serde_json::from_value(snapshot["window"].clone()).map_err(|_| INVALID)?;
        let segment = payload["segment_id"].as_str().ok_or(INVALID)?;
        let symbol = segment.strip_prefix("symbol:").ok_or(INVALID)?;
        if !self.jumps
            || !self.has_symbols()
            || window != &seen
            || symbol.is_empty()
            || payload.as_object().is_none_or(|map| map.len() != 2)
            || payload["window_id"] != window.window_id
            || !self.trail(window).is_some_and(|trail| {
                trail
                    .segments
                    .as_array()
                    .is_some_and(|rows| rows.iter().any(|s| s["id"] == segment))
            })
        {
            return Err(INVALID);
        }
        let mut event = payload.clone();
        event["action"] = format!("jump:{}:{symbol}", self.guest_document(window)).into();
        Ok(event)
    }

    pub(super) fn close_window(&mut self, id: u64) {
        self.rendered.retain(|entry| entry.window != id);
    }

    fn trail(&self, window: &Window) -> Option<&Trail> {
        self.rendered.iter().find(|t| {
            window.window_id == t.window && self.visible(&window.breadcrumb_components) == t.path
        })
    }

    fn publication(&self, w: &Window) -> Value {
        let (Some(marker), Some(trail)) = (&self.marker, self.trail(w)) else {
            return Value::Null;
        };
        json!({"window_id":w.window_id,"document_id":w.document_id,"marker":marker,"segments":trail.segments})
    }

    pub(super) fn publish(&self, reply: &mut Value) {
        let mut active = self
            .window
            .as_ref()
            .map_or(Value::Null, |w| self.publication(w));
        if let Some(other) = &self.sibling {
            let sibling = self.publication(other);
            // Never install a partial pair between a split and its refresh.
            if active.is_null() || sibling.is_null() {
                active = Value::Null;
                reply["sibling_bar"] = Value::Null;
            } else {
                reply["sibling_bar"] = sibling;
            }
        }
        reply["breadcrumb_bar"] = active;
    }
}

// A press is a single callback turn. Keep the proposal local until the
// callback succeeds. Even a caught second request invalidates the turn.
#[derive(Default)]
pub(super) struct Jump {
    pub(super) target: Option<Value>,
    pub(super) invalid: bool,
}

#[test]
fn a_jump_can_only_propose_one_location() {
    let params =
        json!({"location":{"path":"src/a.rs","line":0,"column":2,"column_encoding":"utf-16"}});
    let mut click = Jump::default();
    click.submit("OpenLocation", params.clone()).unwrap();
    assert_eq!(click.target.as_ref(), Some(&params["location"]));
    assert!(click.submit("OpenLocation", params.clone()).is_err());
    assert!(click.invalid);
    let mut other = Jump::default();
    assert!(other.submit("DocumentApply", params.clone()).is_err());
    assert!(other.submit("OpenLocation", params.clone()).is_err());
    let mut split = Jump::default();
    assert!(
        split
            .submit(
                "OpenLocation",
                json!({"location":params["location"],"direction":"Right"})
            )
            .is_err()
    );
}

impl Jump {
    pub(super) fn submit(&mut self, method: &str, params: Value) -> mlua::Result<()> {
        if self.invalid
            || self.target.is_some()
            || method != "OpenLocation"
            || params.as_object().is_none_or(|p| p.len() != 1)
            || !params["location"].is_object()
        {
            self.invalid = true;
            return Err(mlua::Error::runtime("invalid breadcrumb action"));
        }
        self.target = Some(params["location"].clone());
        Ok(())
    }
}

pub(super) fn deferred_symbols(lua: &Lua, state: State) -> mlua::Result<Function> {
    lua.create_function(move |_, (index, callback): (u32, Function)| {
        let mut turn = state.lock().unwrap();
        let Some(bar) = turn.bar.as_mut().filter(|b| b.has_symbols()) else {
            return Ok(None);
        };
        bar.schedule(index, callback).map(Some)
    })
}

pub(super) fn install(lua: &Lua, ctx: &Table, state: State) -> Result<()> {
    let ui: Table = ctx.raw_get("ui")?;
    let create = state.clone();
    ui.raw_set(
        "create_window_bar",
        lua.create_function(move |lua, (name, config): (String, mlua::Value)| {
            let raw = decode(lua, config).map_err(mlua::Error::runtime)?;
            let mut turn = create.lock().unwrap();
            let bar = turn
                .bar
                .as_mut()
                .ok_or_else(|| mlua::Error::runtime("bar grant required"))?;
            bar.create(&name, raw).map_err(mlua::Error::external)
        })?,
    )?;
    let update = state.clone();
    ui.raw_set(
        "update_window_bar",
        lua.create_function(
            move |lua, (name, id, segments): (String, u64, mlua::Value)| {
                let raw =
                    decode_bounded(lua, segments, 512 * 1024).map_err(mlua::Error::runtime)?;
                let mut turn = update.lock().unwrap();
                let bar = turn
                    .bar
                    .as_mut()
                    .ok_or_else(|| mlua::Error::runtime("bar grant required"))?;
                bar.update(&name, id, raw).map_err(mlua::Error::external)
            },
        )?,
    )?;
    ui.raw_set(
        "close_window_bar",
        lua.create_function(move |_, name: String| {
            let mut turn = state.lock().unwrap();
            let bar = turn
                .bar
                .as_mut()
                .ok_or_else(|| mlua::Error::runtime("bar grant required"))?;
            if name != "barbecue" {
                return Err(mlua::Error::runtime("unknown window bar"));
            }
            bar.marker = None;
            bar.rendered.clear();
            Ok(())
        })?,
    )?;
    Ok(())
}
