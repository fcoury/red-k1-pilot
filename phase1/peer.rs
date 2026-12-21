//! Local pilot adapter only. Each editor owns its own persistent assembler.
//! Sender and normalizer calls use independent one-shot peers.
use anyhow::{ensure, Result};
use std::io::{Read, Write};
use std::process::{Child, Command, Stdio};

const MAX: usize = 16 * 1024 * 1024 + 1;

pub struct Peer {
    child: Child,
    pending: usize,
    reserved: usize,
}

impl Peer {
    pub fn start() -> Result<Self> {
        let path = std::env::current_exe()?.with_file_name("paste-k1");
        let child = Command::new(path)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()?;
        Ok(Self {
            child,
            pending: 0,
            reserved: 0,
        })
    }

    pub fn len(&self) -> usize {
        self.pending
    }
    pub fn is_empty(&self) -> bool {
        self.pending == 0
    }
    pub fn capacity(&self) -> usize {
        self.reserved
    }

    fn exchange(&mut self, opcode: u8, text: &str) -> Result<(u8, Vec<u8>)> {
        ensure!(text.len() <= MAX, "outside test adapter bound");
        let writer = self.child.stdin.as_mut().unwrap();
        writer.write_all(&[opcode])?;
        writer.write_all(&(text.len() as u32).to_le_bytes())?;
        writer.write_all(text.as_bytes())?;
        let reader = self.child.stdout.as_mut().unwrap();
        let mut header = [0u8; 13];
        reader.read_exact(&mut header)?;
        let word = |at| u32::from_le_bytes(header[at..at + 4].try_into().unwrap()) as usize;
        self.pending = word(1);
        self.reserved = word(5);
        let count = word(9);
        ensure!(count <= MAX, "oversized K1 reply");
        let mut bytes = vec![0; count];
        reader.read_exact(&mut bytes)?;
        Ok((header[0], bytes))
    }

    pub fn input(&mut self, opcode: u8, text: &str) -> Result<Option<String>> {
        let previous = self.pending;
        let (tag, bytes) = self.exchange(opcode, text)?;
        ensure!(self.reserved >= self.pending, "inconsistent K1 storage");
        match (opcode, tag) {
            (b'C', b'W') if bytes.is_empty() && self.pending == previous + text.len() => Ok(None),
            (b'A', b'W') if bytes.is_empty() && self.pending == previous => Ok(None),
            (b'R', b'W') if bytes.is_empty() && self.pending == 0 => Ok(None),
            (b'P' | b'F', b'P') if self.pending == 0 => Ok(Some(String::from_utf8(bytes)?)),
            (b'C' | b'F', b'E') if self.pending == 0 => {
                anyhow::bail!("{}", String::from_utf8(bytes)?)
            }
            _ => anyhow::bail!("invalid assembler reply {tag} for {opcode}"),
        }
    }

    pub fn interrupt(&mut self, opcode: u8) -> Result<()> {
        ensure!(
            self.input(opcode, "")?.is_none(),
            "unexpected output on interruption"
        );
        Ok(())
    }

    pub fn clear(&mut self) {
        self.interrupt(b'R').expect("K1 attachment cleanup");
    }

    pub fn normalize(text: &str) -> Result<String> {
        let (tag, bytes) = Self::start()?.exchange(b'N', text)?;
        ensure!(tag == b'N', "invalid normalization reply");
        Ok(String::from_utf8(bytes)?)
    }

    pub fn split(text: &str) -> Result<Vec<crate::headless::InputEvent>> {
        use crate::headless::InputEvent;
        let (tag, records) = Self::start()?.exchange(b'S', text)?;
        ensure!(
            tag == b'S' && records.len() % 5 == 0,
            "invalid splitter reply"
        );
        let mut rest = text;
        let mut events = Vec::new();
        let count = records.len() / 5;
        for (i, record) in records.chunks_exact(5).enumerate() {
            let len = u32::from_le_bytes(record[1..].try_into().unwrap()) as usize;
            let expected = if count == 1 {
                b'P'
            } else if i + 1 == count {
                b'F'
            } else {
                b'C'
            };
            ensure!(
                record[0] == expected && (len > 0 || count == 1),
                "invalid K1 split sequence"
            );
            let Some((piece, tail)) = rest.split_at_checked(len) else {
                anyhow::bail!("invalid byte boundary {len}");
            };
            rest = tail;
            let text = piece.to_string();
            events.push(match record[0] {
                b'P' => InputEvent::Paste { text },
                b'C' | b'F' => InputEvent::PasteChunk {
                    text,
                    final_chunk: record[0] == b'F',
                },
                other => anyhow::bail!("invalid split kind {other}"),
            });
        }
        ensure!(rest.is_empty() && !events.is_empty(), "incomplete K1 split");
        Ok(events)
    }
}

impl Drop for Peer {
    fn drop(&mut self) {
        drop(self.child.stdin.take());
        drop(self.child.stdout.take());
        let status = self.child.wait();
        if !std::thread::panicking() {
            assert!(
                status.expect("wait for K1 peer").success(),
                "K1 peer failed"
            );
        }
    }
}
