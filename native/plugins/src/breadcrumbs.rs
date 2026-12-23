//! The file-only window bar. One script owns the staged configuration
//! and cached segments. K1 binds each reply to a live window and document.
use super::*;
use serde::Deserialize;

pub(super) const ACTION: &str = "window_bar:action:barbecue";

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Window {
    window_id: u64,
    document_id: u64,
    buffer_index: u32,
    revision: u64,
    breadcrumb_components: Vec<String>,
    cursor: Cursor,
}

#[derive(Deserialize)]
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
}

struct Trail {
    window: u64,
    path: Vec<String>,
    segments: Value,
}

#[derive(Default)]
pub(super) struct Bar {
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
    let options = input["options"]
        .as_object()
        .ok_or_else(|| anyhow::anyhow!("missing bar options"))?;
    for (name, value) in options {
        let valid = match name.as_str() {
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

    pub(super) fn attach(&mut self, snapshot: &Value) -> Reply {
        let light = snapshot["light"].as_bool().ok_or(INVALID)?;
        let window: Window =
            serde_json::from_value(snapshot["window"].clone()).map_err(|_| INVALID)?;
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
        if self.window.as_ref().is_some_and(|w| {
            w.document_id == window.document_id
                && w.breadcrumb_components != window.breadcrumb_components
        }) {
            let version = self.renamed.entry(window.document_id).or_default();
            *version = version.checked_add(1).ok_or(INVALID)?;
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
        let (r, g, b) = if light { (250, 248, 247) } else { (16, 16, 20) };
        Ok(json!({"theme":{"style":{"bg":{"Rgb":{"r":r,"g":g,"b":b}}}}}))
    }

    pub(super) fn windows(&self) -> Option<Value> {
        let w = self.window.as_ref()?;
        let file = w.breadcrumb_components.join("/");
        let version = self.renamed.get(&w.document_id).copied().unwrap_or(0);
        let document = (u64::from(version) << 31) | w.document_id;
        Some(json!({"windows":[{
            "id":w.window_id,"window_id":w.window_id,"active":true,
            "buffer_index":w.buffer_index,"document_id":document,
            "buffer_path":file,"breadcrumb_components":w.breadcrumb_components,
            "revision":w.revision,"cursor":{"x":w.cursor.x,"y":w.cursor.y},
            "lsp_position":{"line":w.cursor.y,"character":w.cursor.lsp_character}
        }]}))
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
        let Some(window) = &self.window else {
            anyhow::bail!("missing window")
        };
        ensure!(
            name == "barbecue"
                && id == window.window_id
                && raw.as_array().is_some_and(|a| a.len() <= 512),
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
            ensure!(
                size <= LIMIT
                    && !row.text.is_empty()
                    && printable(&row.text)
                    && printable(&row.id)
                    && ids.insert(row.id.clone())
                    && (matches!(row.id.as_str(), "file" | "file-icon")
                        || row.id.starts_with("separator:")
                        || row.id.starts_with("directory:"))
                    && row.style["semantic"].is_object(),
                "invalid breadcrumb segment"
            );
            let mut part = json!({"id":row.id,"text":row.text});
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

    pub(super) fn close_window(&mut self, id: u64) {
        self.rendered.retain(|entry| entry.window != id);
    }

    pub(super) fn publish(&self) -> Value {
        let (Some(w), Some(marker), Some(trail)) =
            (&self.window, &self.marker, self.rendered.last())
        else {
            return Value::Null;
        };
        if w.window_id != trail.window || self.visible(&w.breadcrumb_components) != trail.path {
            return Value::Null;
        }
        json!({"window_id":w.window_id,"document_id":w.document_id,"marker":marker,"segments":trail.segments})
    }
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
