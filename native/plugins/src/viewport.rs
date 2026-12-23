//! One generation's viewport effects. Lua sees copied tables, and the
//! terminal receives bounded guide or inlay data under distinct grants.
use super::*;
use serde::{Deserialize, Serialize};

const MAX_ROWS: usize = 512;
const MAX_TEXT: usize = 64 * 1024;
const MAX_NAMESPACES: usize = 32;

#[derive(Clone, Default)]
pub(super) struct Layers(BTreeMap<String, Vec<Mark>>);

#[derive(Clone, Serialize)]
struct Mark {
    buffer_index: u32,
    line: u32,
    column: u32,
    text: String,
    fg: u32,
    bold: bool,
    italic: bool,
    priority: u32,
    repeat_linebreak: bool,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Source {
    buffer_index: u32,
    anchor: String,
    line: u32,
    column: u32,
    text: String,
    style: Style,
    priority: u32,
    repeat_linebreak: bool,
    only_whitespace: bool,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Style {
    pub(super) fg: Value,
    pub(super) bg: Option<Value>,
    #[serde(default)]
    pub(super) bold: bool,
    #[serde(default)]
    pub(super) italic: bool,
}

pub(super) fn channels(value: &Value) -> Option<[u8; 3]> {
    if let Some(text) = value.as_str() {
        let hex = text.strip_prefix('#')?.get(..6)?;
        if !hex.bytes().all(|b| b.is_ascii_hexdigit()) {
            return None;
        }
        return Some([0, 2, 4].map(|i| u8::from_str_radix(&hex[i..i + 2], 16).unwrap()));
    }
    let rgb = value.get("Rgb").or_else(|| value.get("Rgba"))?;
    let channel = |k: &str| u8::try_from(rgb[k].as_u64()?).ok();
    Some([channel("r")?, channel("g")?, channel("b")?])
}

impl Source {
    fn into_mark(self, buffer: u64) -> Result<Mark> {
        ensure!(
            self.anchor == "column"
                && self.only_whitespace
                && self.style.bg.is_none()
                && u64::from(self.buffer_index) == buffer
                && !self.text.is_empty()
                && self.text.chars().all(|c| matches!(c, '│' | ' '))
                && self.line <= i32::MAX as u32
                && self.column < MAX_TEXT as u32
                && self.priority <= i32::MAX as u32,
            "unsupported column decoration"
        );
        let [r, g, b] =
            channels(&self.style.fg).ok_or_else(|| anyhow::anyhow!("invalid foreground"))?;
        Ok(Mark {
            buffer_index: self.buffer_index,
            line: self.line,
            column: self.column,
            text: self.text,
            fg: u32::from_be_bytes([0, r, g, b]),
            bold: self.style.bold,
            italic: self.style.italic,
            priority: self.priority,
            repeat_linebreak: self.repeat_linebreak,
        })
    }
}

impl Layers {
    fn replace(&mut self, name: String, items: Value, buffer: u64) -> Result<()> {
        ensure!(
            valid_name(&name) && items.as_array().is_some_and(|rows| rows.len() <= MAX_ROWS),
            "invalid decoration list"
        );
        let entries: Vec<Source> = serde_json::from_value(items)?;
        let marks = entries
            .into_iter()
            .map(|item| item.into_mark(buffer))
            .collect::<Result<Vec<_>>>()?;
        let mut count = 0;
        let mut bytes = 0;
        for mark in self
            .0
            .iter()
            .filter(|(k, _)| **k != name)
            .flat_map(|(_, v)| v)
            .chain(&marks)
        {
            count += 1;
            bytes += mark.text.len();
            ensure!(
                count <= MAX_ROWS && bytes <= MAX_TEXT,
                "too many decorations"
            );
        }
        if marks.is_empty() {
            self.0.remove(&name);
        } else {
            ensure!(
                self.0.len() < MAX_NAMESPACES || self.0.contains_key(&name),
                "too many namespaces"
            );
            self.0.insert(name, marks);
        }
        Ok(())
    }

    pub(super) fn visible(&self, buffer: u64, viewport: &Value) -> Value {
        // A handler can cache its own work. Retain the namespace but
        // never replay rows belonging to a previous scroll position.
        let lines: std::collections::BTreeSet<_> = viewport["rows"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(|row| row["line"].as_u64())
            .collect();
        let mut rows = self
            .0
            .values()
            .flatten()
            .filter(|m| u64::from(m.buffer_index) == buffer && lines.contains(&u64::from(m.line)))
            .collect::<Vec<_>>();
        rows.sort_by_key(|m| m.priority);
        json!(rows)
    }
}

pub(super) fn install(lua: &Lua, ctx: &Table, state: State, readonly: bool) -> mlua::Result<()> {
    let ui: Table = ctx.raw_get("ui")?;
    let decorate = state.clone();
    ui.set(
        "set_decorations",
        lua.create_function(move |lua, (name, items): (String, mlua::Value)| {
            if readonly {
                decorate.lock().unwrap().violation = true;
                return Err(mlua::Error::runtime(READONLY));
            }
            let value = decode_bounded(lua, items, 512 * 1024).map_err(mlua::Error::runtime)?;
            let mut turn = decorate.lock().unwrap();
            let buffer = turn
                .viewport
                .as_ref()
                .and_then(|v| v["buffer_index"].as_u64())
                .ok_or_else(|| mlua::Error::runtime("no viewport"))?;
            if let Some(hints) = &mut turn.hints {
                return hints
                    .set(&name, value, buffer)
                    .map_err(mlua::Error::external);
            }
            let layers = turn
                .layers
                .as_mut()
                .ok_or_else(|| mlua::Error::runtime("viewport grant required"))?;
            layers
                .replace(name, value, buffer)
                .map_err(mlua::Error::external)
        })?,
    )?;
    ui.set(
        "clear_decorations",
        lua.create_function(move |_, name: String| {
            let mut turn = state.lock().unwrap();
            if readonly {
                turn.violation = true;
                return Err(mlua::Error::runtime(READONLY));
            }
            if let Some(hints) = &mut turn.hints {
                return hints.clear(&name).map_err(mlua::Error::external);
            }
            let layers = turn
                .layers
                .as_mut()
                .ok_or_else(|| mlua::Error::runtime("viewport grant required"))?;
            layers.0.remove(&name);
            Ok(())
        })?,
    )?;
    let colors = lua.create_table()?;
    colors.set(
        "blend",
        lua.create_function(
            |lua, (front, back, amount): (mlua::Value, mlua::Value, Option<f64>)| {
                let rgb = |v: mlua::Value| decode(lua, v).ok().and_then(|v| channels(&v));
                let (Some(f), Some(b)) = (rgb(front.clone()), rgb(back)) else {
                    return Ok(front);
                };
                let mix = amount.unwrap_or(0.42).clamp(0., 1.);
                let [r, g, b] = [0usize, 1, 2]
                    .map(|i| (b[i] as f64 + (f[i] as f64 - b[i] as f64) * mix).round() as u8);
                lua.to_value(&json!({"Rgb":{"r":r,"g":g,"b":b}}))
            },
        )?,
    )?;
    colors.set(
        "is_light",
        lua.create_function(|lua, v: mlua::Value| {
            let Some(rgb) = decode(lua, v).ok().and_then(|v| channels(&v)) else {
                return Ok(false);
            };
            let [r, g, b] = rgb.map(|c| {
                let component = f32::from(c) / 255.;
                if component <= 0.04045 {
                    component / 12.92
                } else {
                    ((component + 0.055) / 1.055).powf(2.4)
                }
            });
            Ok(0.2126 * r + 0.7152 * g + 0.0722 * b > 0.5)
        })?,
    )?;
    ctx.set("color", colors)
}
