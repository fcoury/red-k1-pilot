//! Red's regex engine supplies byte ranges only. The K1 workspace owns
//! the search, cursor, match cache and all plugin-visible state.
use grep_matcher::Matcher;
use grep_regex::{RegexMatcher, RegexMatcherBuilder};
use regex::Regex;
use std::time::{Duration, Instant};

#[repr(C)]
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct ByteRange {
    start: u32,
    end: u32,
}

const MAX_BYTES: usize = 512 * 1024;
const MAX_PATTERN: usize = 4096;
const INVALID: usize = usize::MAX;
const TOO_LARGE: usize = usize::MAX - 1;
const TIME_LIMIT: usize = usize::MAX - 2;
const BUDGET: Duration = Duration::from_millis(250);

// Project searches use Red's line matcher. Parsed literals determine case
// sensitivity, and empty spans still identify a matching line. K1 owns
// traversal, the query lifetime, cancellation and result limits.
/// # Safety
/// The pattern must be readable for len bytes. The caller owns the returned
/// opaque handle until one call to red_project_free.
#[no_mangle]
pub unsafe extern "C" fn red_project_compile(pattern: *const u8, len: usize) -> *mut RegexMatcher {
    unsafe { compile_project(pattern, len, false) }
}

/// Compile a literal query with the same smart-case and line rules as Red.
/// # Safety
/// The input must be readable for len bytes. Release the returned handle
/// with red_project_free, exactly as for red_project_compile.
#[no_mangle]
pub unsafe extern "C" fn red_project_compile_literal(
    pattern: *const u8,
    len: usize,
) -> *mut RegexMatcher {
    unsafe { compile_project(pattern, len, true) }
}

unsafe fn compile_project(pattern: *const u8, len: usize, literal: bool) -> *mut RegexMatcher {
    if pattern.is_null() || len == 0 || len > MAX_PATTERN {
        return std::ptr::null_mut();
    }
    let Ok(text) = std::str::from_utf8(unsafe { std::slice::from_raw_parts(pattern, len) }) else {
        return std::ptr::null_mut();
    };
    RegexMatcherBuilder::new()
        .case_smart(true)
        .multi_line(true)
        .line_terminator(Some(b'\n'))
        .ban_byte(Some(0))
        .fixed_strings(literal)
        .build(text)
        .map_or(std::ptr::null_mut(), |m| Box::into_raw(Box::new(m)))
}

/// # Safety
/// matcher must be null or a live handle returned by red_project_compile.
#[no_mangle]
pub unsafe extern "C" fn red_project_free(matcher: *mut RegexMatcher) {
    if !matcher.is_null() {
        drop(unsafe { Box::from_raw(matcher) });
    }
}

/// # Safety
/// The handle must remain live. Input and output must be disjoint and
/// valid for len bytes and capacity ranges respectively. No view escapes.
/// Returns capacity + 1 if truncated, or INVALID on failure.
#[no_mangle]
pub unsafe extern "C" fn red_project_matches(
    matcher: *const RegexMatcher,
    text: *const u8,
    len: usize,
    output: *mut ByteRange,
    capacity: usize,
) -> usize {
    if matcher.is_null()
        || len > MAX_BYTES
        || capacity > MAX_BYTES
        || (len != 0 && text.is_null())
        || (capacity != 0 && output.is_null())
    {
        return INVALID;
    }
    let bytes = if len == 0 {
        &[]
    } else {
        unsafe { std::slice::from_raw_parts(text, len) }
    };
    let mut count = 0;
    let start = Instant::now();
    let mut expired = false;
    let result = unsafe { &*matcher }.find_iter(bytes, |hit| {
        if start.elapsed() >= BUDGET {
            expired = true;
            return false;
        }
        if count < capacity {
            unsafe {
                output.add(count).write(ByteRange {
                    start: hit.start() as u32,
                    end: hit.end() as u32,
                });
            }
        }
        count += 1;
        count <= capacity
    });
    if result.is_err() || expired {
        INVALID
    } else {
        count
    }
}

/// Return the number of nonempty matches or a sentinel above the maximum
/// capacity. Only a successful result makes that many entries readable.
///
/// # Safety
/// Each nonempty input must be readable for the stated number of bytes.
/// Output must be aligned, writable for capacity ranges and disjoint from
/// both inputs. No input or output pointer is retained.
#[no_mangle]
pub unsafe extern "C" fn red_find_matches(
    text: *const u8,
    len: usize,
    pattern: *const u8,
    pattern_len: usize,
    output: *mut ByteRange,
    capacity: usize,
) -> usize {
    if len > MAX_BYTES || capacity > MAX_BYTES || pattern_len > MAX_PATTERN {
        return TOO_LARGE;
    }
    if (text.is_null() && len > 0)
        || (pattern.is_null() && pattern_len > 0)
        || (output.is_null() && capacity > 0)
    {
        return INVALID;
    }
    if pattern_len == 0 {
        return 0;
    }
    let Ok(pattern) =
        std::str::from_utf8(unsafe { std::slice::from_raw_parts(pattern, pattern_len) })
    else {
        return INVALID;
    };
    let Ok(regex) = Regex::new(pattern) else {
        return INVALID;
    };
    if len == 0 {
        return 0;
    }
    let Ok(text) = std::str::from_utf8(unsafe { std::slice::from_raw_parts(text, len) }) else {
        return INVALID;
    };
    // find_iter can repeatedly scan long suffixes (e.g. a+b|a on
    // all a's). Poll even for empty matches. This is a soft limit
    // between matches, not preemption of the regex engine.
    let started = Instant::now();
    let mut count = 0;
    for (index, hit) in regex.find_iter(text).enumerate() {
        if index % 32 == 0 && started.elapsed() >= BUDGET {
            return TIME_LIMIT;
        }
        if hit.is_empty() {
            continue;
        }
        if count == capacity {
            return TOO_LARGE;
        }
        // The source fits in MAX_BYTES. Non-overlapping matches each
        // consume at least one byte, including on a multibyte line.
        unsafe {
            output.add(count).write(ByteRange {
                start: hit.start() as u32,
                end: hit.end() as u32,
            });
        }
        count += 1;
    }
    count
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn project_regex_uses_parsed_case_and_preserves_empty_spans() {
        for (pattern, line, expected) in [
            (r"\x41mber", "amber", 0),
            (r"\S+mber", "AMBER", 1),
            ("^$", "", 1),
            ("$", "画", 1),
            ("x", "xxx", 2),
        ] {
            let matcher = unsafe { red_project_compile(pattern.as_ptr(), pattern.len()) };
            assert!(!matcher.is_null());
            let mut hit = ByteRange { start: 0, end: 0 };
            let n = unsafe { red_project_matches(matcher, line.as_ptr(), line.len(), &mut hit, 1) };
            unsafe { red_project_free(matcher) };
            assert_eq!(n, expected);
            if pattern == "$" {
                assert_eq!((hit.start, hit.end), (3, 3));
            }
        }
        for pattern in ["[", r"\n", r"\x00"] {
            assert!(unsafe { red_project_compile(pattern.as_ptr(), pattern.len()) }.is_null());
        }
        unsafe { red_project_free(std::ptr::null_mut()) };
    }

    #[test]
    fn literal_project_matches_keep_smart_case_and_utf8_byte_offsets() {
        for (pattern, line, range) in [
            ("foo.bar", "FOOxBAR 画 Foo.Bar", Some((12, 19))),
            ("Foo.Bar", "foo.bar", None),
            ("[", "é[", Some((2, 3))),
            (r"\d+", r"3 \d+", Some((2, 5))),
        ] {
            let matcher = unsafe { red_project_compile_literal(pattern.as_ptr(), pattern.len()) };
            assert!(!matcher.is_null());
            let mut hit = ByteRange { start: 0, end: 0 };
            let count =
                unsafe { red_project_matches(matcher, line.as_ptr(), line.len(), &mut hit, 1) };
            unsafe { red_project_free(matcher) };
            assert_eq!(count, usize::from(range.is_some()));
            assert_eq!((count == 1).then_some((hit.start, hit.end)), range);
        }
        assert!(unsafe { red_project_compile_literal(std::ptr::null(), 1) }.is_null());
    }

    fn find(text: &[u8], pattern: &[u8], output: &mut [ByteRange]) -> usize {
        unsafe {
            red_find_matches(
                text.as_ptr(),
                text.len(),
                pattern.as_ptr(),
                pattern.len(),
                output.as_mut_ptr(),
                output.len(),
            )
        }
    }

    #[test]
    fn offsets_and_empty_matches() {
        let mut rows = [ByteRange { start: 0, end: 0 }; 4];
        assert_eq!(
            find("a雪é\r\nz".as_bytes(), r"\p{L}+".as_bytes(), &mut rows),
            2
        );
        assert_eq!(rows[0], ByteRange { start: 0, end: 6 });
        assert_eq!(rows[1], ByteRange { start: 8, end: 9 });
        assert_eq!(find(b"abc", b"^|$", &mut rows), 0);
        assert_eq!(find(b"aaaa", b"aa", &mut rows), 2);
        assert_eq!(find(b"ab\ncd", br"b\nc", &mut rows), 1);
        assert_eq!(rows[0], ByteRange { start: 1, end: 4 });
    }

    #[test]
    fn rejects_bad_inputs_without_writing_past_the_end() {
        let sentinel = ByteRange {
            start: 123,
            end: 456,
        };
        let mut rows = [sentinel; 2];
        assert_eq!(find(b"aaaa", b"a", &mut rows[..1]), TOO_LARGE);
        assert_eq!(rows[1], sentinel);
        assert_eq!(find(b"", b"[", &mut rows), INVALID);
        assert_eq!(find(&[255], b".", &mut rows), INVALID);
        assert_eq!(find(b"a", &[255], &mut rows), INVALID);
        assert_eq!(find(b"a", &[b'a'; MAX_PATTERN + 1], &mut rows), TOO_LARGE);
        assert_eq!(
            unsafe {
                red_find_matches(std::ptr::null(), 1, b"a".as_ptr(), 1, rows.as_mut_ptr(), 2)
            },
            INVALID
        );
    }
}
