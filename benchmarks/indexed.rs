// Supplementary Rust control. Replace only raw() in a throwaway copy of the
// reference driver. Rebuild every index for every batch as the K1 code does.
fn raw(text: &str, args: &[usize]) -> Vec<u32> {
    let cap = text.len() + 1;
    let mut boundaries = Vec::with_capacity(cap);
    let mut containing = Vec::with_capacity(cap);
    let mut utf16 = Vec::with_capacity(cap);
    for (scalar, (byte, ch)) in text.char_indices().enumerate() {
        boundaries.push((byte, utf16.len()));
        utf16.push(Some(byte));
        if ch.len_utf16() == 2 {
            utf16.push(None);
        }
        containing.extend(std::iter::repeat_n(scalar, ch.len_utf8()));
    }
    containing.push(boundaries.len());
    boundaries.push((text.len(), utf16.len()));
    utf16.push(Some(text.len()));
    let mut out = Vec::with_capacity(3 * args.len());
    for &n in args {
        let byte = n.min(text.len());
        let scalar = containing[byte];
        out.extend([
            boundaries[n.min(boundaries.len() - 1)].0 as u32,
            if boundaries[scalar].0 == byte {
                scalar as u32
            } else {
                SPLIT
            },
            match utf16.get(n) {
                Some(Some(offset)) => *offset as u32,
                Some(None) => NONE - 3,
                None => NONE - 2,
            },
        ]);
    }
    out
}
