//! The same pure Lua value helpers as the pinned SDK. Adapter functions
//! take data only. Commands requiring host authority go through K1.
use super::*;
use mlua::{Lua, LuaSerdeExt, Table, Value as LuaValue};
use serde::de::{self, DeserializeSeed, MapAccess, SeqAccess, Visitor};

pub fn install(lua: &Lua, red: &Table) -> Result<()> {
    red.set("host_version", package::API)?;
    let codec = lua.create_table()?;
    codec.set("null", lua.null())?;
    codec.set("decode", lua.create_function(decode_json)?)?;
    codec.set("encode", lua.create_function(encode_json)?)?;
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

fn encode_json(lua: &Lua, value: LuaValue) -> mlua::Result<mlua::LuaString> {
    let data = lua::decode_for_json(lua, value).map_err(mlua::Error::runtime)?;
    let mut out = JsonOutput(Vec::new());
    serde_json::to_writer(&mut out, &data).map_err(mlua::Error::external)?;
    lua.create_string(&out.0)
}

// Escapes can expand a byte sixfold. Stop before growing a native buffer
// beyond the largest string the VM could ever accept.
struct JsonOutput(Vec<u8>);

impl io::Write for JsonOutput {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        if bytes.len() > lua::HEAP_LIMIT - self.0.len() {
            return Err(io::Error::other("JSON too large"));
        }
        self.0.extend_from_slice(bytes);
        Ok(bytes.len())
    }

    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

fn decode_json(lua: &Lua, input: mlua::LuaString) -> mlua::Result<LuaValue> {
    let text = input.to_str()?;
    let mut parser = serde_json::Deserializer::from_str(&text);
    let value = LuaJson(lua)
        .deserialize(&mut parser)
        .map_err(mlua::Error::external)?;
    parser.end().map_err(mlua::Error::external)?;
    Ok(value)
}

// Build directly in the metered VM. An input full of tiny values could
// otherwise allocate a much larger intermediate tree on the native heap.
#[derive(Clone, Copy)]
struct LuaJson<'a>(&'a Lua);

impl<'de> DeserializeSeed<'de> for LuaJson<'_> {
    type Value = LuaValue;

    fn deserialize<D: de::Deserializer<'de>>(self, parser: D) -> Result<LuaValue, D::Error> {
        parser.deserialize_any(self)
    }
}

impl<'de> Visitor<'de> for LuaJson<'_> {
    type Value = LuaValue;

    fn expecting(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str("a JSON value")
    }

    fn visit_unit<E>(self) -> Result<LuaValue, E> {
        Ok(self.0.null())
    }

    fn visit_bool<E>(self, value: bool) -> Result<LuaValue, E> {
        Ok(LuaValue::Boolean(value))
    }

    fn visit_i64<E>(self, value: i64) -> Result<LuaValue, E> {
        Ok(LuaValue::Integer(value))
    }

    fn visit_u64<E: de::Error>(self, value: u64) -> Result<LuaValue, E> {
        self.0.to_value(&value).map_err(E::custom)
    }

    fn visit_f64<E>(self, value: f64) -> Result<LuaValue, E> {
        Ok(LuaValue::Number(value))
    }

    fn visit_str<E: de::Error>(self, value: &str) -> Result<LuaValue, E> {
        self.0
            .create_string(value)
            .map(LuaValue::String)
            .map_err(E::custom)
    }

    fn visit_seq<A: SeqAccess<'de>>(self, mut seq: A) -> Result<LuaValue, A::Error> {
        let table = self.0.create_table().map_err(de::Error::custom)?;
        table
            .set_metatable(Some(self.0.array_metatable()))
            .map_err(de::Error::custom)?;
        let mut index = 1;
        while let Some(value) = seq.next_element_seed(self)? {
            table.raw_set(index, value).map_err(de::Error::custom)?;
            index += 1;
        }
        Ok(LuaValue::Table(table))
    }

    fn visit_map<A: MapAccess<'de>>(self, mut map: A) -> Result<LuaValue, A::Error> {
        let table = self.0.create_table().map_err(de::Error::custom)?;
        while let Some((key, value)) = map.next_entry_seed(self, self)? {
            table.raw_set(key, value).map_err(de::Error::custom)?;
        }
        Ok(LuaValue::Table(table))
    }
}
