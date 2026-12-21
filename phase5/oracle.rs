//! Normalized keypresses enter Red above key resolution. No translated
//! action or precomputed edit is ever passed to the editor.
use crossterm::event::{Event, KeyCode, KeyEvent, KeyModifiers};
use red::buffer::Buffer;
use red::config::Config;
use red::editor::Editor;
use red::lsp::LspManager;
use red::theme::Theme;
use std::io::{self, Read, Write};
use std::time::Instant;

fn word(r: &mut impl Read) -> io::Result<u32> {
    let mut buf = [0; 4];
    r.read_exact(&mut buf)?;
    Ok(u32::from_le_bytes(buf))
}

fn key(scalar: u32) -> io::Result<Event> {
    use KeyCode::*;
    let (code, mods) = match scalar {
        27 => (Esc, KeyModifiers::NONE),
        8 => (Backspace, KeyModifiers::NONE),
        13 => (Enter, KeyModifiers::NONE),
        18 => (Char('r'), KeyModifiers::CONTROL),
        _ => {
            let ch = char::from_u32(scalar).ok_or(io::ErrorKind::InvalidData)?;
            if ch.is_control() {
                return Err(io::ErrorKind::InvalidInput.into());
            }
            (
                Char(ch),
                if ch.is_uppercase() {
                    KeyModifiers::SHIFT
                } else {
                    KeyModifiers::NONE
                },
            )
        }
    };
    Ok(Event::Key(KeyEvent::new(code, mods)))
}

async fn run() -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    let mut r = io::BufReader::new(io::stdin().lock());
    let mut out = io::BufWriter::new(io::stdout().lock());
    let count = word(&mut r)?;
    if !(1..=1024).contains(&count) {
        return Err("invalid count".into());
    }
    let settings = std::fs::read_to_string("red/config.toml")?;
    for i in 0..count {
        let model = word(&mut r)?;
        let size = word(&mut r)?;
        if model > 1 || size > 65536 {
            return Err("invalid case".into());
        }
        let mut bytes = vec![0; size as usize];
        r.read_exact(&mut bytes)?;
        let text = String::from_utf8(bytes)?;
        let n = word(&mut r)?;
        if n > 4096 {
            return Err("key count".into());
        }
        let events = (0..n)
            .map(|_| key(word(&mut r)?))
            .collect::<io::Result<Vec<_>>>()?;
        if i + 1 == count && r.read(&mut [0u8])? != 0 {
            return Err("trailing bytes".into());
        }
        let mut config = Config::from_user_toml_with_overrides(&settings, &[])?;
        config.plugins.clear();
        config.clipboard.enabled = false;
        config.lsp.enabled = false;
        if model == 1 {
            config.editing_model = red::config::EditingModel::Helix;
        }
        let lsp = Box::new(LspManager::new(config.lsp.clone()));
        let mut editor = Editor::test_with_size(
            lsp,
            80,
            24,
            config,
            Theme::default(),
            vec![Buffer::new(Some("fixture.txt".into()), text)],
        )?;
        editor.test_disable_terminal_output();
        writeln!(out, "{}", serde_json::json!([i, 0, 0, editor.key_trial()]))?;
        for (j, event) in events.into_iter().enumerate() {
            let start = Instant::now();
            editor.test_execute_event(event).await?;
            let ns = start.elapsed().as_nanos() as u64;
            writeln!(
                out,
                "{}",
                serde_json::json!([i, j + 1, ns, editor.key_trial()])
            )?;
        }
    }
    out.flush()?;
    Ok(())
}

fn main() -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    std::thread::Builder::new()
        .stack_size(32 * 1024 * 1024)
        .spawn(|| {
            tokio::runtime::Builder::new_current_thread()
                .enable_all()
                .build()?
                .block_on(run())
        })?
        .join()
        .expect("editor thread")
}
