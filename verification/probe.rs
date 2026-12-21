//! One JSON array of actions on stdin. One JSON array of observations on stdout.
//! The build copies the pinned sender verbatim into sender.rs.inc.
use anyhow::{ensure, Result};
use red::{
    buffer::Buffer,
    config::Config,
    editor::{pilot, DetachedEditorCore, Editor},
    headless::{
        ClientMessage, HeadlessClient, InputEvent as DetachedInput, ServerMessage,
        IPC_PROTOCOL_VERSION,
    },
    theme::Theme,
};
use serde::Deserialize;
use serde_json::{json, Value};
use tokio::io::{AsyncBufReadExt, AsyncWriteExt, BufReader};

#[allow(dead_code)]
#[path = "../../tests/common/mock_lsp.rs"]
mod mock_lsp;
include!("sender.rs.inc");

#[derive(Deserialize)]
#[serde(untagged)]
enum Action {
    Send { send: String },
    Input(DetachedInput),
}

async fn apply(
    core: &mut DetachedEditorCore,
    input: DetachedInput,
    sequence: Option<u64>,
) -> Value {
    let event = serde_json::to_value(&input).unwrap();
    let outcome = match core.input(input).await {
        Ok(delta) => json!({"render": delta}),
        Err(error) => json!({"error": error.to_string()}),
    };
    json!({
        "event": event, "sequence": sequence, "outcome": outcome,
        "state": pilot::state(core), "clipboard": core.take_clipboard_write(),
    })
}

// A duplex peer only handles framing. The real CLI sender chooses boundaries,
// the real HeadlessClient correlates replies, and Red's core applies each input.
async fn send(core: &mut DetachedEditorCore, text: String) -> Result<Vec<Value>> {
    let (stream, peer) = tokio::io::duplex(8192);
    let client = async {
        let mut client = HeadlessClient::connect(stream, None).await?;
        send_detached_paste(&mut client, text).await
    };
    let server = async {
        let mut io = BufReader::new(peer);
        let mut rows = Vec::new();
        let mut line = String::new();
        while io.read_line(&mut line).await? > 0 {
            let reply = match serde_json::from_str::<ClientMessage>(&line)? {
                ClientMessage::Connect { .. } => ServerMessage::Connected {
                    protocol_version: IPC_PROTOCOL_VERSION,
                    render: core.snapshot(None),
                    clipboard: core.clipboard_config(),
                },
                ClientMessage::Input {
                    sequence, event, ..
                } => {
                    let row = apply(core, event, Some(sequence)).await;
                    let delta = serde_json::from_value(row["outcome"]["render"].clone())?;
                    rows.push(row);
                    ServerMessage::Render { sequence, delta }
                }
                _ => anyhow::bail!("unexpected sender frame"),
            };
            let mut bytes = serde_json::to_vec(&reply)?;
            bytes.push(b'\n');
            io.get_mut().write_all(&bytes).await?;
            line.clear();
        }
        ensure!(!rows.is_empty(), "sender emitted no input");
        Ok::<_, anyhow::Error>(rows)
    };
    let (_, rows) = tokio::try_join!(client, server)?;
    Ok(rows)
}

async fn run() -> Result<()> {
    let actions: Vec<Action> = serde_json::from_reader(std::io::stdin().lock())?;
    let mut config =
        Config::from_user_toml_with_overrides(&std::fs::read_to_string("red/config.toml")?, &[])?;
    config.plugins.clear();
    // Only this in-memory LSP fixture receives document changes.
    config.lsp.enabled = true;
    let editor = Editor::test_with_size(
        Box::new(mock_lsp::RecordingLsp::default()),
        80,
        24,
        config,
        Theme::default(),
        vec![Buffer::new(
            Some("fixture.txt".into()),
            std::fs::read_to_string("fixture.txt")?,
        )],
    )?;
    let mut core = DetachedEditorCore::new(editor).await?;
    let initial = json!({"state": pilot::state(&core), "render": core.snapshot(None)});
    let mut observations = Vec::new();
    for action in actions {
        match action {
            Action::Send { send: text } => observations.extend(send(&mut core, text).await?),
            Action::Input(event) => observations.push(apply(&mut core, event, None).await),
        }
    }
    core.shutdown().await;
    println!("{}", json!({"initial": initial, "steps": observations}));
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
        .expect("probe thread panicked")
}
