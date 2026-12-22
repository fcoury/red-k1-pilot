//! Red's regex engine supplies byte ranges only. The K1 workspace owns
//! the search, cursor, match cache and all plugin-visible state.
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
