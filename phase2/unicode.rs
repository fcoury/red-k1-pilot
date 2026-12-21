//! Temporary Unicode data boundary. No Red code, layout decisions or cursors.
use unicode_segmentation::UnicodeSegmentation;
use unicode_width::UnicodeWidthStr;

/// The caller owns both regions for the entire call. The input is readable
/// for len bytes. Output is aligned, disjoint and writable for 3*capacity
/// u32s. Neither region escapes. Return usize::MAX on invalid UTF-8 or bounds.
#[no_mangle]
pub unsafe extern "C" fn red_unicode(
    input: *const u8,
    len: usize,
    output: *mut u32,
    capacity: usize,
) -> usize {
    if len == 0 {
        return 0;
    }
    if len > 1 << 20 || input.is_null() || output.is_null() {
        return usize::MAX;
    }
    let Ok(text) = std::str::from_utf8(unsafe { std::slice::from_raw_parts(input, len) }) else {
        return usize::MAX;
    };
    let mut breaks = unicode_linebreak::linebreaks(text).peekable();
    let mut count = 0;
    for (start, g) in text.grapheme_indices(true) {
        if count >= capacity {
            return usize::MAX;
        }
        let end = start + g.len();
        while breaks.peek().is_some_and(|x| x.0 < end) {
            breaks.next();
        }
        let triple = [
            end as u32,
            g.width() as u32,
            breaks.peek().is_some_and(|x| x.0 == end) as u32,
        ];
        unsafe {
            std::ptr::copy_nonoverlapping(triple.as_ptr(), output.add(count * 3), 3);
        }
        count += 1;
    }
    count
}
