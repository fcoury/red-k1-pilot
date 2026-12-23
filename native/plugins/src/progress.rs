//! A generation stages one bottom-aligned overlay. Only a successful
//! event can publish changes. The editor owns layout and retirement.
use super::*;
use serde::{Deserialize, Serialize};

pub(super) fn info(surface: &Value) -> Result<Value> {
    let light = surface["light"]
        .as_bool()
        .ok_or_else(|| anyhow::anyhow!("missing theme"))?;
    let width = surface["width"].as_u64().unwrap_or(0);
    let height = surface["height"].as_u64().unwrap_or(0);
    ensure!(width > 0 && height > 0, "invalid progress surface");
    let style = |[r, g, b]: [u8; 3], bold: bool| {
        json!({
            "fg":{"Rgb":{"r":r,"g":g,"b":b}}, "bg":null, "bold":bold, "italic":false
        })
    };
    Ok(json!({
        "size":{"width":width,"height":height},
        "theme":{"ui_style":{
            "popup_title":style(if light {[58,57,64]} else {[200,200,208]},true),
            "muted":style(if light {[161,158,166]} else {[94,94,106]},false)
        }}
    }))
}

#[derive(Default, Clone)]
pub(super) struct Overlay {
    name: Option<String>,
    lines: Vec<Line>,
    changed: bool,
}

#[derive(Clone, Serialize)]
struct Line {
    text: String,
    fg: u32,
    bold: bool,
    italic: bool,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Style {
    fg: Value,
    bg: Option<Value>,
    #[serde(default)]
    bold: bool,
    #[serde(default)]
    italic: bool,
}

impl Overlay {
    fn create(&mut self, name: String, options: Value) -> Result<()> {
        ensure!(
            valid_name(&name) && self.name.is_none(),
            "invalid overlay name"
        );
        // Only expose the layout that K1 knows how to render.
        ensure!(
            options
                == json!({
                    "align":"bottom","relative":"editor","x_padding":1,"y_padding":0,
                    "max_width":60,"overflow":"truncate_left","truncate_marker":"…"
                }),
            "unsupported overlay layout"
        );
        self.name = Some(name);
        Ok(())
    }

    fn replace(&mut self, name: &str, rows: Value) -> Result<()> {
        ensure!(self.name.as_deref() == Some(name), "unknown overlay");
        ensure!(
            rows.as_array().is_some_and(|a| a.len() <= 64),
            "invalid overlay rows"
        );
        let input: Vec<(String, Style)> = serde_json::from_value(rows)?;
        let mut lines = Vec::with_capacity(input.len());
        let mut bytes = 0;
        for (text, style) in input {
            bytes += text.len();
            ensure!(
                bytes <= 32 * 1024 && text.len() <= 4096 && !text.chars().any(char::is_control),
                "invalid overlay text"
            );
            ensure!(style.bg.is_none(), "unsupported background");
            let [r, g, b] = viewport::channels(&style.fg)
                .ok_or_else(|| anyhow::anyhow!("invalid overlay foreground"))?;
            lines.push(Line {
                text,
                fg: u32::from_be_bytes([0, r, g, b]),
                bold: style.bold,
                italic: style.italic,
            });
        }
        self.lines = lines;
        self.changed = true;
        Ok(())
    }

    pub(super) fn publish(&mut self, reply: &mut Value) {
        if std::mem::take(&mut self.changed) {
            reply["overlay"] = json!(self.lines);
        }
    }
}

pub(super) fn install(lua: &Lua, ctx: &Table, state: State, readonly: bool) -> mlua::Result<()> {
    let ui: Table = ctx.raw_get("ui")?;
    for method in ["create_overlay", "update_overlay", "remove_overlay"] {
        let state = state.clone();
        ui.set(
            method,
            lua.create_function(move |lua, (name, raw): (String, mlua::Value)| {
                if readonly {
                    state.lock().unwrap().violation = true;
                    return Err(mlua::Error::runtime(READONLY));
                }
                let value = decode_bounded(lua, raw, 64 * 1024).map_err(mlua::Error::runtime)?;
                let mut turn = state.lock().unwrap();
                let overlay = turn
                    .overlay
                    .as_mut()
                    .ok_or_else(|| mlua::Error::runtime("progress grant required"))?;
                match method {
                    "create_overlay" => overlay.create(name, value),
                    "update_overlay" => overlay.replace(&name, value),
                    _ => {
                        if overlay.name.as_deref() == Some(&name) {
                            *overlay = Overlay {
                                changed: true,
                                ..Default::default()
                            };
                        }
                        Ok(())
                    }
                }
                .map_err(mlua::Error::external)
            })?,
        )?;
    }
    Ok(())
}
