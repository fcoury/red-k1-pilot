// Included only in the throwaway Red editor module. The probe owns a single
// current-thread Tokio runtime and drains these observations after every input.
pub mod pilot {
    use super::DetachedEditorCore;
    use serde_json::{json, Value};
    use std::cell::RefCell;

    thread_local! {
        static EVENTS: RefCell<Vec<Value>> = const { RefCell::new(Vec::new()) };
    }

    pub(super) fn record(event: Value) {
        EVENTS.with_borrow_mut(|events| events.push(event));
    }

    pub fn state(core: &DetachedEditorCore) -> Value {
        let editor = &core.editor;
        let buffer = editor.test_current_buffer();
        let history = &buffer.undo_history;
        let nodes: Vec<_> = editor
            .test_undo_tree()
            .into_iter()
            .map(|node| {
                json!({
                    "index": node.index, "parent": node.parent, "current": node.current,
                    "label": node.label, "edits": node.edits.len(),
                })
            })
            .collect();
        json!({
            "document": buffer.contents(), "dirty": buffer.is_dirty(),
            "revision": buffer.revision(), "mode": format!("{:?}", editor.test_mode()),
            "grapheme_cursor": [editor.test_cx(), editor.test_buffer_line()],
            "history": nodes, "transaction_open": history.is_transaction_active(),
            "pending_bytes": core.pending_paste.len(),
            "reserved_bytes": core.pending_paste.capacity(),
            "effects": EVENTS.with(|events| events.take()),
        })
    }
}
