//! The same pure Lua value helpers as the pinned SDK. Adapter functions
//! take data only. Commands requiring host authority go through K1.
use super::*;
use mlua::{Lua, LuaSerdeExt, Table, Value as LuaValue};

pub fn install(lua: &Lua, red: &Table) -> Result<()> {
    red.set("host_version", package::API)?;
    let codec = lua.create_table()?;
    codec.set("null", lua.null())?;
    codec.set(
        "decode",
        lua.create_function(|lua, s: String| {
            if s.len() > 512 * 1024 {
                return Err(mlua::Error::runtime("JSON too large"));
            }
            let data: Value = serde_json::from_str(&s).map_err(mlua::Error::external)?;
            lua.to_value(&data)
        })?,
    )?;
    codec.set(
        "encode",
        lua.create_function(|lua, v: LuaValue| {
            let encoded = crate::lua::decode(lua, v)
                .map_err(mlua::Error::runtime)?
                .to_string();
            if encoded.len() > LIMIT {
                return Err(mlua::Error::runtime("JSON too large"));
            }
            Ok(encoded)
        })?,
    )?;
    red.set("json", codec)?;
    let text = lua.create_table()?;
    text.set(
        "lower",
        lua.create_function(|_, s: String| Ok(s.to_lowercase()))?,
    )?;
    text.set(
        "trim",
        lua.create_function(|_, s: String| Ok(s.trim().to_owned()))?,
    )?;
    text.set(
        "is_whitespace",
        lua.create_function(|_, s: String| Ok(s.chars().all(char::is_whitespace)))?,
    )?;
    text.set(
        "byte_to_char",
        lua.create_function(|_, (s, offset): (String, Option<i64>)| {
            let end = offset.unwrap_or_default().max(0) as usize;
            Ok(s.char_indices().take_while(|(i, _)| *i < end).count())
        })?,
    )?;
    red.set("text", text)?;
    let util: Table = lua
        .load(include_str!("values.lua"))
        .set_name("@red/values.lua")
        .call(red.clone())?;
    red.set("util", util)?;
    Ok(())
}
