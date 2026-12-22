//! A package-local, single-generation implementation of require.
use super::*;
use mlua::{Lua, Table, Value as LuaValue, chunk::ChunkMode};
use package::Sources;
use std::collections::BTreeSet;
use std::sync::{Arc, Mutex};

pub struct Loader {
    sources: Sources,
    stack: BTreeSet<String>,
    bytes: usize,
    fetch: Option<u64>,
    closed: bool,
}

impl Loader {
    fn source(&mut self, name: &str) -> Result<String> {
        ensure!(!self.closed, "module was not imported while loading");
        ensure!(
            name.len() <= 128
                && name.split('.').all(|part| !part.is_empty()
                    && part.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'_')),
            "invalid module name"
        );
        ensure!(
            self.stack.len() < 32 && self.stack.insert(name.into()),
            "recursive import"
        );
        if let Some(text) = self.sources.get(name) {
            return Ok(text.clone());
        }
        let id = self
            .fetch
            .ok_or_else(|| anyhow::anyhow!("module absent from loaded generation"))?;
        let text = package::module(id, self.sources.len() + 1, name)?;
        self.bytes += text.len();
        ensure!(self.bytes <= 8 * 1024 * 1024, "too many source bytes");
        self.sources.insert(name.into(), text.clone());
        Ok(text)
    }
}

pub type Handle = Arc<Mutex<Loader>>;

pub fn install(
    lua: &Lua,
    env: &Table,
    ctx: &Table,
    entry_bytes: usize,
    fetch: Option<u64>,
    frozen: Sources,
) -> Result<Handle> {
    let loader = Arc::new(Mutex::new(Loader {
        sources: frozen,
        stack: BTreeSet::new(),
        bytes: entry_bytes,
        fetch,
        closed: false,
    }));
    let state = loader.clone();
    let cache = lua.create_table()?;
    cache.raw_set("red", ctx.clone())?;
    let module_env = env.clone();
    let require = lua.create_function(move |lua, name: String| {
        let loaded: LuaValue = cache.raw_get(name.as_str())?;
        if !loaded.is_nil() {
            return Ok(loaded);
        }
        // Release the lock before evaluating the module. Its own imports
        // share this cache and recursion stack.
        let source = state
            .lock()
            .unwrap()
            .source(&name)
            .map_err(mlua::Error::external)?;
        let value = lua
            .load(source)
            .set_mode(ChunkMode::Text)
            .set_environment(module_env.clone())
            .set_name(format!("@{}.lua", name.replace('.', "/")))
            .eval::<LuaValue>();
        state.lock().unwrap().stack.remove(&name);
        let value = value?;
        if value.is_nil() {
            return Err(mlua::Error::runtime("module must return a value"));
        }
        cache.raw_set(name, value.clone())?;
        Ok(value)
    })?;
    env.set("require", require)?;
    Ok(loader)
}

pub fn seal(loader: &Handle) -> Sources {
    let mut state = loader.lock().unwrap();
    state.closed = true;
    state.fetch = None;
    std::mem::take(&mut state.sources)
}
