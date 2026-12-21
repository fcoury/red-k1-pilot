//! Synchronous component timing. Red's pinned sender loop, accumulator checks,
//! limits and normalizer are inserted at build time by benchmark.py.
use std::borrow::Cow;
use std::hint::black_box;
use std::io::{self, Read, Write};
use std::time::Instant;

include!("reference.inc");

#[derive(Default)]
struct Owner {
    pending_paste: String,
    release_on_clear: bool,
}

impl Owner {
    fn clear(&mut self) {
        if self.release_on_clear {
            self.pending_paste = String::new();
        } else {
            self.pending_paste.clear();
        }
    }

    fn append(&mut self, text: String, final_chunk: bool) -> Result<Option<String>, String> {
        include!("append.inc");
        Ok(final_chunk.then(|| std::mem::take(&mut self.pending_paste)))
    }

    // Keep the completed paste alive through the timestamp, matching K1's
    // deferred release. The output itself must own its normalized bytes.
    fn process(&mut self, text: &str) -> (String, Option<String>) {
        if text.len() <= DETACHED_PASTE_CHUNK_BYTES {
            self.clear();
            return (normalize_newlines(text).into_owned(), None);
        }
        let mut start = 0;
        loop {
            let (end, final_chunk) = next(text, start);
            let piece = text[start..end].to_string();
            if let Some(raw) = self.append(piece, final_chunk).unwrap() {
                return (normalize_newlines(&raw).into_owned(), Some(raw));
            }
            start = end;
        }
    }
}

fn main() -> io::Result<()> {
    let mut owner = Owner {
        release_on_clear: std::env::args().nth(1).as_deref() == Some("--release-on-clear"),
        ..Owner::default()
    };
    let mut input = io::stdin().lock();
    let mut output = io::stdout().lock();
    let mut loaded = None;
    let mut op = [0u8; 1];
    while input.read(&mut op)? == 1 {
        let mut size = [0u8; 4];
        input.read_exact(&mut size)?;
        if u32::from_le_bytes(size) > MAX_PENDING_PASTE_BYTES as u32 + 1
            || (matches!(op[0], b'R' | b'B') && size != [0; 4])
            || !matches!(op[0], b'L' | b'B' | b'R' | b'C' | b'F')
        {
            return Err(io::ErrorKind::InvalidInput.into());
        }
        let mut data = vec![0; u32::from_le_bytes(size) as usize];
        input.read_exact(&mut data)?;
        let text = String::from_utf8(data).map_err(|_| io::ErrorKind::InvalidData)?;
        let mut elapsed = None;
        let (tag, body) = match op[0] {
            b'L' => {
                loaded = Some(text);
                (b'W', String::new())
            }
            b'B' => {
                let preload = loaded.as_deref().ok_or(io::ErrorKind::InvalidInput)?;
                // Each sample gets its own receiver. Pending interaction state
                // must neither leak into a sample nor be consumed by it.
                let mut sample = Owner::default();
                let start = Instant::now();
                let (result, backing) = black_box(sample.process(black_box(preload)));
                elapsed = Some(start.elapsed().as_nanos() as u64);
                drop(backing);
                (b'B', result)
            }
            b'R' => {
                owner.clear();
                (b'W', String::new())
            }
            b'C' | b'F' => match owner.append(text, op[0] == b'F') {
                Ok(Some(raw)) => (b'P', raw),
                Ok(None) => (b'W', String::new()),
                Err(error) => (b'E', error),
            },
            _ => unreachable!(),
        };
        let length = body.len() + if elapsed.is_some() { 8 } else { 0 };
        output.write_all(&[tag])?;
        for n in [
            owner.pending_paste.len(),
            owner.pending_paste.capacity(),
            length,
        ] {
            output.write_all(&(n as u32).to_le_bytes())?;
        }
        if let Some(ns) = elapsed {
            output.write_all(&ns.to_le_bytes())?;
        }
        output.write_all(body.as_bytes())?;
        output.flush()?;
    }
    Ok(())
}
