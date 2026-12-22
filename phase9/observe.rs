// Library-only additions in a disposable copy of the pinned Red source.
// Observe the dispatch queue and the same scoped invocation used by Red.
use crate::{
    action::Action,
    plugin::{host::PluginRequest, Runtime},
};
use serde_json::{json, Value};

pub fn effects(vm: &Runtime) -> Vec<Value> {
    std::iter::from_fn(|| vm.try_recv_request())
        .map(|request| match request {
            PluginRequest::Action(Action::Print(text)) => json!(["Print", text]),
            PluginRequest::Action(Action::PrintWarning(text)) => json!(["PrintWarning", text]),
            _ => panic!("unexpected request in fixture"),
        })
        .collect()
}

pub fn agent(vm: &Runtime, input: &Value) -> anyhow::Result<Value> {
    let grants: Vec<String> = serde_json::from_value(input["grants"].clone())?;
    let job = vm.agent_invocation(
        &grants,
        input["owner"].as_str().unwrap(),
        input["name"].as_str().unwrap(),
        input["args"].clone(),
        input["info"].clone(),
    )?;
    job.run()
}
