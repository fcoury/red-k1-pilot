//! Use Red's public editor test boundary. All files live in a disposable root.
use anyhow::{Result, ensure};
use red::{
    agent_tools::{EditorToolCall, EditorToolRequest},
    buffer::Buffer,
    config::Config,
    editor::Editor,
    theme::Theme,
};
use serde_json::{Value, json};

#[allow(dead_code)]
#[path = "../../tests/common/mock_lsp.rs"]
mod mock_lsp;

async fn run() -> Result<()> {
    let calls: Vec<Value> = serde_json::from_reader(std::io::stdin().lock())?;
    let root = std::env::current_dir()?.canonicalize()?;
    ensure!(
        root.join(".red-agent-fixture").is_file(),
        "missing temporary root marker"
    );
    let path = root.join("doc.md");
    let mut config = Config::from_user_toml_with_overrides("", &[])?;
    config.plugins.clear();
    config.disable_ai = true;
    config.lsp.enabled = false;
    let file = Buffer::load_or_create(Some(path.to_string_lossy().into_owned())).await?;
    let mut editor = Editor::test_with_size(
        Box::new(mock_lsp::RecordingLsp::default()),
        80,
        24,
        config,
        Theme::default(),
        vec![file],
    )?;
    editor.test_disable_terminal_output();
    editor.test_set_agent_root(&root);
    let mut rows = Vec::new();
    for request in calls {
        let name = request["tool"].as_str().unwrap_or_default();
        let args = &request["arguments"];
        ensure!(
            matches!(name, "read_file" | "apply_edits" | "write_file") && args["path"] == "doc.md",
            "unexpected fixture tool or path"
        );
        if let Some(text) = request["external"].as_str() {
            std::fs::write(&path, text)?;
        }
        let outcome = match EditorToolCall::parse(name, args.clone()) {
            Ok(call) => {
                editor
                    .test_run_agent_editor_tool(EditorToolRequest {
                        call,
                        turn: None,
                        session_id: serde_json::from_value(json!("local"))?,
                    })
                    .await
            }
            Err(err) => Err(err),
        };
        let result = outcome.unwrap_or_else(|e| json!({"error":e.to_string()}));
        let buffer = editor.test_current_buffer();
        rows.push(
            json!({"reply":result, "text":buffer.contents(), "revision":buffer.revision(),
                         "dirty":buffer.is_dirty(), "disk":std::fs::read_to_string(&path)?}),
        );
    }
    println!("{}", json!(rows));
    Ok(())
}

fn main() -> Result<()> {
    std::thread::Builder::new()
        .stack_size(32 * 1024 * 1024)
        .spawn(|| {
            tokio::runtime::Builder::new_current_thread()
                .enable_all()
                .build()?
                .block_on(run())
        })?
        .join()
        .expect("observer panicked")
}
