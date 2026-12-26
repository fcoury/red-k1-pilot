//! Temporary text primitives for the application. Keep the Phase 2 adapter intact.
mod search;
#[path = "../phase2/unicode.rs"]
mod segmentation;

use unicode_segmentation::UnicodeSegmentation;
use unicode_width::UnicodeWidthStr;

// A sequence can have a width different from the sum of its graphemes.
// Match Red's display_width rule, including its handling of controls.
fn display_width(text: &str) -> usize {
    if text.chars().any(char::is_control) {
        text.graphemes(true)
            .filter(|g| !g.chars().all(char::is_control))
            .map(UnicodeWidthStr::width)
            .sum()
    } else {
        text.width()
    }
}

/// Return a whole string's display width, or usize::MAX for invalid input.
///
/// # Safety
/// The caller must keep the input readable for len bytes until this call returns.
#[no_mangle]
pub unsafe extern "C" fn red_text_width(input: *const u8, len: usize) -> usize {
    if len == 0 {
        return 0;
    }
    if len > 1 << 20 || input.is_null() {
        return usize::MAX;
    }
    let bytes = unsafe { std::slice::from_raw_parts(input, len) };
    std::str::from_utf8(bytes).map_or(usize::MAX, display_width)
}

/// Red sorts directory names using whole-string Unicode lowercase.
///
/// # Safety
/// The input and output regions must be valid for len and capacity bytes.
#[no_mangle]
pub unsafe extern "C" fn red_lowercase(
    input: *const u8,
    len: usize,
    out: *mut u8,
    capacity: usize,
) -> usize {
    if len == 0 {
        return 0;
    }
    if input.is_null() || out.is_null() || len > 4096 {
        return usize::MAX;
    }
    let bytes = unsafe { std::slice::from_raw_parts(input, len) };
    let Ok(text) = std::str::from_utf8(bytes) else {
        return usize::MAX;
    };
    let lower = text.to_lowercase();
    if lower.len() > capacity {
        return usize::MAX;
    }
    unsafe { std::ptr::copy_nonoverlapping(lower.as_ptr(), out, lower.len()) };
    lower.len()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn whole_strings_and_controls() {
        assert_eq!(display_width("لا"), 1);
        assert_eq!(display_width("雪👋"), 4);
        assert_eq!(display_width("e\u{301}"), 1);
        assert_eq!(display_width("a\tb\r\n"), 2);
        assert_eq!(display_width("لا\t"), 2);
    }

    #[test]
    fn empty_and_invalid_input() {
        assert_eq!(unsafe { red_text_width(std::ptr::null(), 0) }, 0);
        assert_eq!(unsafe { red_text_width(std::ptr::null(), 1) }, usize::MAX);
        assert_eq!(unsafe { red_text_width([255].as_ptr(), 1) }, usize::MAX);
    }

    #[test]
    fn lowercase_can_expand_and_never_writes_a_partial_name() {
        let name = "İΣ";
        let mut bytes = [0; 8];
        let mut lower =
            |n| unsafe { red_lowercase(name.as_ptr(), name.len(), bytes.as_mut_ptr(), n) };
        assert_eq!(lower(4), usize::MAX);
        let n = lower(8);
        assert_eq!(&bytes[..n], "i\u{307}ς".as_bytes());
    }
}
