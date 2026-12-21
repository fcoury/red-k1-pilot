//! Normalized keypresses enter Red above key resolution. No translated
//! action or precomputed edit is ever passed to the editor.
use crossterm::event::{Event, KeyCode, KeyEvent, KeyModifiers};
use red::buffer::Buffer;
use red::color::Color;
use red::config::Config;
use red::editor::Editor;
use red::lsp::LspManager;
use red::theme::Style;
use red::ui::RenderBuffer;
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

fn color(c: Option<Color>) -> u32 {
    match c {
        None => u32::MAX,
        Some(Color::Rgb { r, g, b }) => u32::from_be_bytes([0, r, g, b]),
        Some(Color::Rgba { .. }) => panic!("unresolved alpha in frame"),
    }
}

fn words(data: &mut Vec<u8>, values: &[u32]) {
    for v in values {
        data.extend(v.to_le_bytes());
    }
}

fn frame(
    editor: &mut Editor,
    w: usize,
    h: usize,
    out: &mut impl Write,
    start: Instant,
) -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    let mut grid = RenderBuffer::new(w, h, &Style::default());
    editor.render(&mut grid)?;
    let (pos, size) = editor.test_active_window_bounds().unwrap();
    let (cx, cy) = editor.test_render_cursor_position().unwrap();
    let mut data = Vec::with_capacity(56 + w * h * 18);
    let ns = start.elapsed().as_nanos() as u64;
    words(
        &mut data,
        &[
            w as u32,
            h as u32,
            editor.test_window_count() as u32,
            editor.test_active_window_id() as u32,
            pos.x as u32,
            pos.y as u32,
            size.0 as u32,
            size.1 as u32,
            editor.test_vtop() as u32,
            editor.test_vleft() as u32,
            cx as u32,
            cy as u32,
            ns as u32,
            (ns >> 32) as u32,
        ],
    );
    for c in &grid.cells {
        let s = &c.style;
        let bits = s.bold as u32 + 2 * s.italic as u32 + 4 * s.underline as u32;
        words(
            &mut data,
            &[color(s.fg), color(s.bg), bits, c.text.len() as u32],
        );
        data.extend(c.text.as_bytes());
    }
    out.write_all(&(data.len() as u32).to_le_bytes())?;
    out.write_all(&data)?;
    out.flush()?;
    Ok(())
}

fn dimensions(w: usize, h: usize) -> io::Result<()> {
    if (48..=240).contains(&w) && (10..=100).contains(&h) {
        Ok(())
    } else {
        Err(io::ErrorKind::InvalidData.into())
    }
}

async fn run() -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    let mut r = io::BufReader::new(io::stdin().lock());
    let mut out = io::BufWriter::new(io::stdout().lock());
    let count = word(&mut r)?;
    if !(1..=128).contains(&count) {
        return Err("bad count".into());
    }
    let settings = std::fs::read_to_string("red/config.toml")?;
    let theme = red::theme::load("red.json", std::path::Path::new("red"))?;
    for _ in 0..count {
        let mut w = word(&mut r)? as usize;
        let mut h = word(&mut r)? as usize;
        dimensions(w, h)?;
        let model = word(&mut r)?;
        let size = word(&mut r)?;
        if model > 3 || size > 65536 {
            return Err("bad scenario".into());
        }
        let mut bytes = vec![0; size as usize];
        r.read_exact(&mut bytes)?;
        let text = String::from_utf8(bytes)?;
        let mut config = Config::from_user_toml_with_overrides(&settings, &[])?;
        config.plugins.clear();
        config.clipboard.enabled = false;
        config.lsp.enabled = false;
        config.wrap = Some(model & 2 != 0);
        if model & 1 != 0 {
            config.editing_model = red::config::EditingModel::Helix;
        }
        let mut editor = Editor::test_with_size(
            Box::new(LspManager::new(config.lsp.clone())),
            w,
            h,
            config,
            theme.clone(),
            vec![Buffer::new(Some("notes.txt".into()), text)],
        )?;
        editor.test_disable_terminal_output();
        frame(&mut editor, w, h, &mut out, Instant::now())?;
        let mut n = 0;
        loop {
            let k = word(&mut r)?;
            if k == 0 {
                break;
            }
            n += 1;
            if n > 4096 {
                return Err("too many events".into());
            }
            let start = Instant::now();
            match k {
                0x110000..=0x110002 => {
                    editor
                        .test_execute_event(Event::Key(KeyEvent::new(
                            KeyCode::Char('w'),
                            KeyModifiers::CONTROL,
                        )))
                        .await?;
                    editor
                        .test_execute_event(key(['v', 's', 'w'][(k - 0x110000) as usize] as u32)?)
                        .await?;
                }
                0x200000..=0x20ffff => {
                    w = ((k >> 8) & 255) as usize;
                    h = (k & 255) as usize;
                    dimensions(w, h)?;
                    editor.test_set_size(w as u16, h as u16);
                }
                _ => editor.test_execute_event(key(k)?).await?,
            }
            frame(&mut editor, w, h, &mut out, start)?;
        }
    }
    if r.read(&mut [0u8])? != 0 {
        return Err("trailing data".into());
    }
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
