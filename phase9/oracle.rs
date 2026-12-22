use red::{
    pilot_host::{agent, effects},
    plugin::Runtime,
};
use serde_json::{json, Value};
use std::io::{self, BufRead};

#[tokio::main(flavor = "current_thread")]
async fn main() -> anyhow::Result<()> {
    for line in io::stdin().lock().lines() {
        let steps: Vec<Value> = serde_json::from_str(&line?)?;
        let mut vm = Runtime::new();
        let mut rows = vec![];
        for step in steps {
            let field = |key: &str| step[key].as_str().unwrap_or_default();
            let mut out = json!({});
            let result = match field("op") {
                "load" => {
                    vm.load_plugin_at(field("owner"), field("path"), field("source"))
                        .await
                }
                "unload" => vm.unload_plugin(field("owner")),
                "command" => vm.execute_command(field("input")).await,
                "event" => {
                    let failed = vm.notify_isolated(field("name"), step["payload"].clone());
                    out["failed"] = json!(failed.iter().map(|e| &e.0).collect::<Vec<_>>());
                    Ok(())
                }
                "agent" => agent(&vm, &step).map(|v| out["result"] = v["result"].clone()),
                _ => anyhow::bail!("unexpected step"),
            };
            if let Err(e) = result {
                out["error"] = json!(format!("{e:#}"));
            }
            out["effects"] = json!(effects(&vm));
            out["commands"] = json!(vm
                .registered_commands()
                .iter()
                .map(|c| (&c.name, &c.plugin))
                .collect::<Vec<_>>());
            rows.push(out);
        }
        println!("{}", json!(rows));
    }
    Ok(())
}
