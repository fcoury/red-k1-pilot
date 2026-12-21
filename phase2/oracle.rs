//! Trial adapter for Red's pinned text code. See build.py for the copied methods.
#![allow(dead_code)]
mod tab_stops;
mod text_layout;
mod unicode_utils;

use husk_ast::source::{utf16_boundary, utf16_byte_offset, PositionError};
use ropey::Rope;
use std::io::{Read, Write};
use std::time::Instant;
use text_layout::{LayoutOptions, LineBreak, TextLayout, WrapMode};
use unicode_utils::*;

struct Buffer {
    content: Rope,
}
#[derive(Clone, Copy)]
struct TextPosition {
    line: usize,
    character: usize,
}
impl TextPosition {
    fn new(line: usize, character: usize) -> Self {
        Self { line, character }
    }
}
include!("methods.rs");

const NONE: u32 = u32::MAX;
const SPLIT: u32 = NONE - 4;
fn strict(v: Result<usize, PositionError>) -> u32 {
    match v {
        Ok(n) => n as u32,
        Err(PositionError::MissingLine) => NONE - 1,
        Err(PositionError::OutsideLine) => NONE - 2,
        Err(PositionError::SplitSurrogate) => NONE - 3,
    }
}

fn raw(text: &str, args: &[usize]) -> Vec<u32> {
    let mut out = Vec::with_capacity(args.len() * 3);
    for &n in args {
        let char_idx = if text.is_char_boundary(n.min(text.len())) {
            byte_to_char(text, n) as u32
        } else {
            SPLIT
        };
        out.extend([
            char_to_byte(text, n) as u32,
            char_idx,
            strict(utf16_boundary(text, n)),
        ]);
    }
    out
}

fn query(op: usize, text: &str, args: &[usize]) -> Vec<u32> {
    let mut out = Vec::new();
    match op {
        1 => return raw(text, args),
        2 => {
            let buffer = Buffer {
                content: Rope::from_str(text),
            };
            for q in args.chunks_exact(2) {
                let pos = TextPosition::new(q[0], q[1]);
                let (line, col) = buffer.position_to_utf16(pos);
                let byte = buffer.byte_idx_to_position(q[1]);
                out.extend([
                    buffer.position_to_char_idx(pos) as u32,
                    buffer.position_to_byte_idx(pos) as u32,
                    line as u32,
                    col as u32,
                    strict(utf16_byte_offset(text, q[0], q[1])),
                    byte.map_or(NONE, |p| p.line as u32),
                    byte.map_or(NONE, |p| p.character as u32),
                    buffer
                        .content
                        .try_byte_to_char(q[1])
                        .map_or(NONE, |n| n as u32),
                ]);
            }
        }
        3 => {
            let stops = tab_stops::TabStops::new(args[0], &args[2..2 + args[1]]);
            for &n in &args[2 + args[1]..] {
                let g = if text.is_char_boundary(n.min(text.len())) {
                    byte_to_grapheme(text, n) as u32
                } else {
                    SPLIT
                };
                let column = grapheme_to_column_with_tabs(text, n, &stops);
                let next = stops.next(n);
                out.extend([
                    grapheme_len(text) as u32,
                    grapheme_to_byte(text, n) as u32,
                    grapheme_to_char(text, n) as u32,
                    g,
                    char_to_grapheme(text, n) as u32,
                    next_grapheme_boundary(text, n).map_or(NONE, |x| x as u32),
                    prev_grapheme_boundary(text, n).map_or(NONE, |x| x as u32),
                    column as u32,
                    column_to_grapheme_with_tabs(text, n, &stops) as u32,
                    next as u32,
                    stops.at_or_before(n) as u32,
                    (column >> 32) as u32,
                    (next >> 32) as u32,
                ]);
            }
        }
        4 => {
            let layout = TextLayout::new(
                text,
                LayoutOptions {
                    width: args[1],
                    tab_width: args[2],
                    wrap_mode: if args[0] == 0 {
                        WrapMode::Grapheme
                    } else {
                        WrapMode::Word
                    },
                },
            );
            out.push(layout.rows().len() as u32);
            for row in layout.rows() {
                out.extend([
                    row.source.start as u32,
                    row.source.end as u32,
                    match row.break_after {
                        LineBreak::End => 0,
                        LineBreak::Soft => 1,
                        LineBreak::Hard => 2,
                    },
                    row.text.len() as u32,
                ]);
                out.extend(row.text.bytes().map(u32::from));
            }
            out.push(layout.positions().len() as u32);
            for p in layout.positions() {
                out.extend([p.row as u32, p.column as u32]);
            }
            for q in args[3..].chunks_exact(2) {
                out.push(
                    layout
                        .nearest_offset_on_row(q[0], q[1])
                        .map_or(NONE, |v| v as u32),
                );
            }
        }
        5 => {
            let start = Instant::now();
            let vector = std::hint::black_box(raw(text, args));
            out.push(start.elapsed().as_nanos().try_into().unwrap());
            out.extend(vector);
        }
        _ => panic!("unknown oracle operation"),
    }
    out
}

fn word(r: &mut impl Read) -> usize {
    let mut b = [0; 4];
    r.read_exact(&mut b).unwrap();
    u32::from_le_bytes(b) as usize
}
fn main() {
    let mut reader = std::io::BufReader::new(std::io::stdin().lock());
    let mut writer = std::io::BufWriter::new(std::io::stdout().lock());
    let count = word(&mut reader);
    assert!(count <= 4096);
    writer.write_all(&(count as u32).to_le_bytes()).unwrap();
    for _ in 0..count {
        let op = word(&mut reader);
        let len = word(&mut reader);
        assert!(len <= 65536);
        let mut bytes = vec![0; len];
        reader.read_exact(&mut bytes).unwrap();
        let n = word(&mut reader);
        assert!(n <= 4096);
        let args: Vec<_> = (0..n).map(|_| word(&mut reader)).collect();
        let answer = query(op, std::str::from_utf8(&bytes).unwrap(), &args);
        writer
            .write_all(&(answer.len() as u32).to_le_bytes())
            .unwrap();
        for x in answer {
            writer.write_all(&x.to_le_bytes()).unwrap();
        }
    }
}
