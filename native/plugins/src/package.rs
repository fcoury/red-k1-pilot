//! Parse the manifest bytes provided by K1. There is no filesystem lookup
//! in this adapter. The host opens the entry below its pinned directory.
use super::*;
use semver::{Version, VersionReq};
use serde::Deserialize;
use std::collections::BTreeMap;

pub const API: &str = "0.23.0";
const MINORS: &[u64] = &[
    4, 6, 7, 8, 9, 10, 11, 12, 14, 16, 17, 18, 19, 20, 21, 22, 23,
];

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Manifest {
    schema_version: Option<u32>,
    plugin: Metadata,
    #[serde(default)]
    pub activation: Activation,
}

#[derive(Clone, Default, Deserialize)]
#[serde(deny_unknown_fields, default)]
pub struct Activation {
    pub commands: Vec<String>,
    pub events: Vec<String>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Metadata {
    id: String,
    name: String,
    #[serde(rename = "version")]
    _version: Version,
    red_api: VersionReq,
    entry: String,
    #[serde(rename = "description")]
    _description: Option<String>,
    #[serde(rename = "license")]
    _license: Option<String>,
    #[serde(rename = "repository")]
    _repository: Option<String>,
}

impl Manifest {
    pub fn parse(source: &str) -> Result<Self> {
        ensure!(source.len() <= 64 * 1024, "manifest too large");
        let manifest: Self = toml::from_str(source)?;
        ensure!(
            manifest.schema_version.unwrap_or(1) == 1,
            "unsupported schema"
        );
        let p = &manifest.plugin;
        ensure!(
            !p.name.trim().is_empty()
                && !p.id.is_empty()
                && p.id.len() <= 64
                && p.id.bytes().all(|b| b.is_ascii_lowercase()
                    || b.is_ascii_digit()
                    || matches!(b, b'-' | b'_')),
            "invalid metadata"
        );
        ensure!(
            p.entry.len() < 1024
                && !p.entry.chars().any(char::is_control)
                && p.entry
                    .split('/')
                    .all(|part| !matches!(part, "" | "." | "..")),
            "unsafe entry"
        );
        ensure!(
            p.entry.ends_with(".lua") || p.entry.ends_with(".hk"),
            "unsupported entry"
        );
        let mut supported = false;
        for &minor in MINORS {
            if p.red_api.matches(&Version::new(0, minor, 0)) {
                ensure!(minor >= 23 || manifest.language() != "lua", "old Lua API");
                supported = true;
            }
        }
        ensure!(supported, "no supported API");
        ensure!(
            manifest.activation.commands.len() <= 128 && manifest.activation.events.len() <= 128,
            "activation limit"
        );
        Ok(manifest)
    }

    pub fn language(&self) -> &'static str {
        if self.plugin.entry.ends_with(".lua") {
            "lua"
        } else {
            "hk"
        }
    }
    pub fn describe(&self) -> Value {
        json!({"owner":self.plugin.id,"language":self.language(),"entry":self.plugin.entry})
    }
    pub fn check(&self, msg: &Value, catalog: &Value) -> Result<()> {
        ensure!(
            msg["owner"] == self.plugin.id && msg["language"] == self.language(),
            "wrong package"
        );
        let commands = catalog["commands"]
            .as_array()
            .ok_or_else(|| anyhow::anyhow!("missing catalog"))?;
        for name in &self.activation.commands {
            ensure!(
                commands.iter().any(|cmd| cmd["name"] == *name),
                "activation command is absent"
            );
        }
        for event in &self.activation.events {
            ensure!(supported_event(event), "unsupported activation event");
        }
        Ok(())
    }
}

pub type Sources = BTreeMap<String, String>;

/// One generation resolves only its declared imports. New agent VMs can
/// replay the pinned texts but cannot issue any additional source requests.
pub fn module(id: u64, call: usize, name: &str) -> Result<String> {
    ensure!(id > 0 && (1..=256).contains(&call), "module limit");
    send(
        &mut io::stdout().lock(),
        &json!({"id":id,"call":call,"module":name}),
    )?;
    let reply = receive(&mut io::stdin().lock())?
        .ok_or_else(|| anyhow::anyhow!("closed module channel"))?;
    ensure!(
        reply["id"] == id
            && reply["call"] == call
            && reply.as_object().is_some_and(|m| m.len() == 3),
        "wrong module reply"
    );
    let text = reply["source"]
        .as_str()
        .ok_or_else(|| anyhow::anyhow!("missing module"))?;
    ensure!(text.len() <= 512 * 1024, "module too large");
    Ok(text.to_owned())
}
