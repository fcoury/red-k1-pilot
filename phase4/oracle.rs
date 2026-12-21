//! Drive the production buffer, transaction and replay methods from Phase 3.
use red::buffer::Buffer;
use red::undo::{AppliedTextEdit as Edit, CursorSnapshot as Cursor, UndoHistory};
use serde_json::Value;
use std::io::{self, Read, Write};
use std::time::Instant;
include!("anchors.rs");

const LIMIT: usize = 512 * 1024;
type Marks = [Option<(usize, AnchorAffinity)>; 4];

struct Recovery {
    live: String,
    saved: String,
    revision: u64,
    history: Vec<u8>,
    cursor: Cursor,
    marks: Marks,
}

struct Session {
    buffer: Buffer,
    baseline: String,
    marks: Marks,
    cursor: Cursor,
    recovery: Option<Recovery>,
}

fn require(test: bool) -> io::Result<()> {
    if test {
        Ok(())
    } else {
        Err(io::ErrorKind::InvalidInput.into())
    }
}
fn read(input: &mut impl Read) -> io::Result<usize> {
    let mut bytes = [0; 4];
    input.read_exact(&mut bytes)?;
    Ok(u32::from_le_bytes(bytes) as usize)
}
fn words(output: &mut impl Write, fields: &[usize]) -> io::Result<()> {
    for &value in fields {
        output.write_all(&u32::try_from(value).unwrap().to_le_bytes())?;
    }
    Ok(())
}

impl Session {
    fn new(text: String, cap: usize, rev: u64) -> Self {
        let mut history = UndoHistory::default();
        history.set_max_nodes(cap);
        Self {
            buffer: Buffer::from_session_snapshot(
                None,
                text.clone(),
                Some(text.clone()),
                false,
                rev,
                history,
            ),
            baseline: text,
            marks: [None; 4],
            cursor: Cursor::default(),
            recovery: None,
        }
    }

    fn apply(&mut self, op: usize, args: [usize; 4], text: String, edits: &mut Vec<Edit>) -> usize {
        let [a, b, c, d] = args;
        let cursor = Cursor::new(a, b, c);
        let active = self.buffer.undo_history.is_transaction_active();
        match op {
            0 => *self = Self::new(text, a, (b as u64) | ((c as u64) << 32)),
            1 => {
                self.buffer
                    .undo_history
                    .begin_transaction(d.to_string(), cursor);
                if active {
                    return 1;
                }
                self.cursor = cursor;
            }
            2 => {
                if !active {
                    return 3;
                }
                let rope = self.buffer.contents_snapshot();
                if a > b || b > rope.len_chars() {
                    return 2;
                }
                if rope.len_bytes() - rope.slice(a..b).len_bytes() + text.len() > LIMIT {
                    return 5;
                }
                drop(rope);
                let (range, image) = self.buffer.scalar_replacement(a, b, &text);
                let Some(edit) = self.buffer.apply_transactional_replacement(range, &image) else {
                    return 1;
                };
                edits.push(edit);
            }
            3 => {
                if active {
                    self.cursor = cursor;
                }
                if !self.buffer.undo_history.commit_transaction(cursor) {
                    return 1;
                }
            }
            4..=7 | 9 if active => return 3,
            4 | 5 => {
                let mut history = std::mem::take(&mut self.buffer.undo_history);
                let result = if op == 4 {
                    history.undo(&mut self.buffer)
                } else {
                    history.redo(&mut self.buffer)
                };
                self.buffer.undo_history = history;
                self.buffer.refresh_dirty();
                let Some((restored, applied)) = result else {
                    return 1;
                };
                self.cursor = restored;
                *edits = applied;
            }
            6 | 7 => {
                let selection = if op == 6 {
                    self.buffer.undo_history.select_previous_branch()
                } else {
                    self.buffer.undo_history.select_next_branch()
                };
                if selection.is_none() {
                    return 1;
                }
            }
            8 => {
                self.buffer.mark_saved();
                self.baseline = self.buffer.contents();
            }
            9 => self.buffer.undo_history.set_max_nodes(a),
            10 => {
                if b > self.buffer.contents_snapshot().len_chars() {
                    return 2;
                }
                self.marks[a] = Some((
                    b,
                    if c == 0 {
                        AnchorAffinity::Left
                    } else {
                        AnchorAffinity::Right
                    },
                ));
            }
            11 => {
                let mut copy = self.buffer.undo_history.clone();
                copy.commit_transaction(self.cursor);
                self.recovery = Some(Recovery {
                    live: self.buffer.contents(),
                    saved: self.baseline.clone(),
                    revision: self.buffer.revision(),
                    history: serde_json::to_vec(&copy).unwrap(),
                    cursor: self.cursor,
                    marks: self.marks,
                });
            }
            12 => {
                let Some(copy) = &self.recovery else { return 4 };
                self.buffer = Buffer::from_session_snapshot(
                    None,
                    copy.live.clone(),
                    Some(copy.saved.clone()),
                    copy.live != copy.saved,
                    copy.revision,
                    serde_json::from_slice(&copy.history).unwrap(),
                );
                self.baseline = copy.saved.clone();
                self.cursor = copy.cursor;
                self.marks = copy.marks;
            }
            13 => self.cursor = cursor,
            14 => {}
            15 => {
                if self.recovery.take().is_none() {
                    return 4;
                }
            }
            16 => {
                self.buffer.undo_history.cancel_transaction_if_empty();
                if !active || self.buffer.undo_history.is_transaction_active() {
                    return 1;
                }
            }
            _ => unreachable!(),
        }
        for e in edits {
            let edit = AppliedTextEdit {
                start_char: e.start_char,
                end_char: e.end_char,
                new_char_len: e.new_char_len,
            };
            for (at, affinity) in self.marks.iter_mut().flatten() {
                *at = edit.transform(*at, *affinity);
            }
        }
        0
    }

    fn send(
        &self,
        out: &mut impl Write,
        status: usize,
        edits: &[Edit],
        full: bool,
        ns: u64,
    ) -> io::Result<()> {
        let b = &self.buffer;
        let h = &b.undo_history;
        // Only stable logical identifiers cross the wire. Inspect private
        // counters via Red's normal serialization, outside the measured region.
        let v = serde_json::to_value(h).unwrap();
        let nodes = v["nodes"].as_array().unwrap();
        let num = |n: &Value| n.as_u64().unwrap() as usize;
        let branch = |id: Option<usize>| {
            let count = match id {
                None => v["root_children"].as_array().unwrap().len(),
                Some(n) => nodes[n]["children"].as_array().unwrap().len(),
            };
            let key = id.unwrap_or(usize::MAX).to_string();
            let selected = v["branch_selection"][key]
                .as_u64()
                .map_or(count, |n| n as usize + 1);
            (selected, count)
        };
        let current = h.current_index();
        let (selected, children) = branch(current);
        let rev = b.revision();
        let c = self.cursor;
        let open = v["active_transaction"]["edits"]
            .as_array()
            .map_or(0, Vec::len);
        words(
            out,
            &[
                status,
                rev as u32 as usize,
                (rev >> 32) as usize,
                b.is_dirty() as usize,
                h.is_dirty() as usize,
                h.is_transaction_active() as usize,
                c.x,
                c.y,
                c.vtop,
                current.map_or(0, |n| n + 1),
                nodes.len(),
                h.max_nodes(),
                selected,
                children,
                open,
            ],
        )?;
        for mark in self.marks {
            words(out, &[mark.map_or(u32::MAX as usize, |p| p.0)])?;
        }
        words(
            out,
            &[
                num(&v["current_revision"]),
                num(&v["saved_revision"]),
                num(&v["next_revision"]),
                self.recovery.is_some() as usize,
                edits.len(),
                if full { nodes.len() } else { 0 },
                if full { b.byte_len() } else { 0 },
                ns as u32 as usize,
                (ns >> 32) as usize,
                0,
            ],
        )?;
        for e in edits {
            words(out, &[e.start_char, e.end_char, e.new_char_len])?;
        }
        if full {
            for (index, node) in nodes.iter().enumerate() {
                let item = h.node_transaction(index).unwrap();
                let t = &node["transaction"];
                let pre = item.before_cursor;
                let post = item.after_cursor;
                words(
                    out,
                    &[
                        node["parent"].as_u64().map_or(0, |n| n as usize + 1),
                        branch(Some(index)).0,
                        num(&t["before_revision"]),
                        num(&t["after_revision"]),
                        item.label.parse().unwrap(),
                        pre.x,
                        pre.y,
                        pre.vtop,
                        post.x,
                        post.y,
                        post.vtop,
                        item.edits.len(),
                    ],
                )?;
            }
            b.contents_snapshot().write_to(out)?;
        }
        Ok(())
    }
}

fn main() -> io::Result<()> {
    let mut input = io::BufReader::new(io::stdin().lock());
    let mut output = io::BufWriter::new(io::stdout().lock());
    let mode = read(&mut input)?;
    let count = read(&mut input)?;
    require(mode <= 1 && (1..=4096).contains(&count))?;
    words(&mut output, &[count])?;
    let mut session = Session::new(String::new(), 1, 0);
    for index in 0..count {
        let op = read(&mut input)?;
        let args = [
            read(&mut input)?,
            read(&mut input)?,
            read(&mut input)?,
            read(&mut input)?,
        ];
        let len = read(&mut input)?;
        require(
            op <= 16 && (index > 0 || op == 0) && len <= LIMIT && (len == 0 || op == 0 || op == 2),
        )?;
        require((op != 0 && op != 9) || args[0] <= 512)?;
        require(op != 10 || (args[0] < 4 && args[2] < 2))?;
        let mut payload = vec![0; len];
        input.read_exact(&mut payload)?;
        let text = String::from_utf8(payload).map_err(|_| io::ErrorKind::InvalidData)?;
        if index + 1 == count {
            require(input.read(&mut [0])? == 0)?;
        }
        let mut edits = vec![];
        let start = Instant::now();
        let status = session.apply(op, args, text, &mut edits);
        let elapsed = start.elapsed().as_nanos() as u64;
        session.send(&mut output, status, &edits, mode == 0 || op == 14, elapsed)?;
    }
    output.flush()
}
