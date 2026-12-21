//! The original Red buffer, with test-only visibility for its snapshot,
//! coordinate and transaction methods. No editor, filesystem save or service.
use red::buffer::Buffer;
use red::undo::{CursorSnapshot, TextPosition, TextRange, UndoHistory};
use ropey::Rope;
use std::io::{self, Read, Write};
use std::time::Instant;

const LIMIT: usize = 2 * 1024 * 1024;
type Snapshot = (Rope, [u32; 4]);

fn read(r: &mut impl Read) -> io::Result<usize> {
    let mut b = [0; 4];
    r.read_exact(&mut b)?;
    Ok(u32::from_le_bytes(b) as usize)
}

fn require(test: bool) -> io::Result<()> {
    if test {
        Ok(())
    } else {
        Err(io::ErrorKind::InvalidData.into())
    }
}

fn state(b: &Buffer) -> [u32; 4] {
    [
        b.revision() as u32,
        (b.revision() >> 32) as u32,
        b.is_dirty() as u32,
        b.save_generation() as u32,
    ]
}

fn edit(b: &mut Buffer, start: usize, end: usize, replacement: &str) -> u32 {
    let before = b.contents_snapshot();
    if start > end || end > before.len_chars() {
        return 2;
    }
    if before.len_bytes() - before.slice(start..end).len_bytes() + replacement.len() > LIMIT {
        return 4;
    }
    drop(before);
    // Reuse the editor's expansion for absolute offsets inside CRLF.
    let (range, expanded) = b.scalar_replacement(start, end, replacement);
    b.undo_history
        .begin_transaction("pilot", CursorSnapshot::default());
    let changed = b
        .apply_transactional_replacement(range, &expanded)
        .is_some();
    let committed = b.undo_history.commit_transaction(CursorSnapshot::default());
    assert_eq!(changed, committed);
    b.refresh_dirty();
    u32::from(!changed)
}

fn main() -> io::Result<()> {
    let mut input = io::BufReader::new(io::stdin().lock());
    let mut out = io::BufWriter::new(io::stdout().lock());
    let mode = read(&mut input)?;
    let count = read(&mut input)?;
    require(mode <= 1 && (1..=4096).contains(&count))?;
    out.write_all(&(count as u32).to_le_bytes())?;
    let mut buffer = Buffer::new(None, String::new());
    let mut slots: [Option<Snapshot>; 8] = Default::default();
    for index in 0..count {
        let op = read(&mut input)?;
        let a = read(&mut input)?;
        let b = read(&mut input)?;
        let c = read(&mut input)?;
        let d = read(&mut input)?;
        let size = read(&mut input)?;
        require(op <= 9 && (index > 0 || op == 0) && size <= LIMIT && (op <= 2 || size == 0))?;
        require(!(4..=6).contains(&op) || a < slots.len())?;
        let mut bytes = vec![0; size];
        input.read_exact(&mut bytes)?;
        let text = String::from_utf8(bytes).map_err(|_| io::ErrorKind::InvalidData)?;
        if index + 1 == count {
            require(input.read(&mut [0])? == 0)?;
        }
        let mut status = 0;
        let mut q = [0u32; 4];
        let mut saved = None;
        let start = Instant::now();
        match op {
            0 => {
                require(a <= 2)?;
                let initial = if a == 2 {
                    Buffer::new(None, text).contents()
                } else {
                    text
                };
                let baseline = (a != 1).then(|| initial.clone());
                buffer = Buffer::from_session_snapshot(
                    None,
                    initial,
                    baseline,
                    a == 1,
                    b as u64 | ((c as u64) << 32),
                    UndoHistory::default(),
                );
                slots = Default::default();
            }
            1 => status = edit(&mut buffer, a, b, &text),
            2 => {
                let range = TextRange::new(TextPosition::new(a, b), TextPosition::new(c, d));
                let lo = buffer.position_to_char_idx(range.start);
                let hi = buffer.position_to_char_idx(range.end);
                status = edit(&mut buffer, lo, hi, &text);
            }
            3 => buffer.mark_saved(),
            4 => slots[a] = Some((buffer.contents_snapshot(), state(&buffer))),
            5 => {
                if let Some((content, meta)) = &slots[a] {
                    q = *meta;
                    saved = Some(content);
                } else {
                    status = 3;
                }
            }
            6 => {
                if slots[a].take().is_none() {
                    status = 3;
                }
            }
            7 => {
                let pos = TextPosition::new(a, b);
                let (line, units) = buffer.position_to_utf16(pos);
                q = [
                    buffer.position_to_char_idx(pos) as u32,
                    buffer.position_to_byte_idx(pos) as u32,
                    line as u32,
                    units as u32,
                ];
            }
            8 => {
                if let Some(pos) = buffer.byte_idx_to_position(a) {
                    let rope = buffer.contents_snapshot();
                    let scalar = rope.byte_to_char(a);
                    q = [
                        pos.line as u32,
                        pos.character as u32,
                        scalar as u32,
                        rope.char_to_byte(scalar) as u32,
                    ];
                } else {
                    status = 5;
                }
            }
            9 => {}
            _ => unreachable!(),
        }
        let elapsed = start.elapsed().as_nanos() as u64;
        let cur = buffer.contents_snapshot();
        let live = mode == 0 || op == 9;
        let mut header = [0u32; 19];
        header[0] = status;
        header[1..5].copy_from_slice(&state(&buffer));
        header[5..8].copy_from_slice(&[
            cur.len_bytes() as u32,
            cur.len_chars() as u32,
            cur.len_lines() as u32,
        ]);
        header[8..12].copy_from_slice(&q);
        header[12] = elapsed as u32;
        header[13] = (elapsed >> 32) as u32;
        header[17] = if live { cur.len_bytes() as u32 } else { 0 };
        header[18] = saved.map_or(0, |s| s.len_bytes() as u32);
        for word in header {
            out.write_all(&word.to_le_bytes())?;
        }
        if live {
            cur.write_to(&mut out)?;
        }
        if let Some(text) = saved {
            text.write_to(&mut out)?;
        }
    }
    out.flush()
}
