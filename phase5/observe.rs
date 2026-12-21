// Compiled only inside the disposable Red host. Read register values where
// each model stores them and only observe committed history on the live buffer.
impl Editor {
    pub fn key_trial(&self) -> serde_json::Value {
        use serde_json::json;
        let buffer = self.test_current_buffer();
        let helix = self.config.editing_model == crate::config::EditingModel::Helix;
        let mut ranges = Vec::new();
        if helix {
            if let Some((doc, view, _, _)) = self.felix_owner() {
                if let Some(s) = self.felix.selections.get(&(doc, view)) {
                    ranges = s.ranges().iter().map(|r| [r.anchor, r.head]).collect();
                }
            }
        }
        let register = |name| {
            if helix {
                self.felix
                    .registers
                    .stored(name)
                    .map(|items| json!([3, items]))
            } else {
                self.registers.get(&name).map(|item| {
                    json!([
                        match format!("{:?}", item.kind).as_str() {
                            "Charwise" => 1,
                            "Linewise" => 2,
                            _ => 4,
                        },
                        [&item.text]
                    ])
                })
            }
        };
        let mode = if helix {
            format!("{:?}", self.felix.session.mode)
        } else {
            format!("{:?}", self.test_mode())
        };
        let pending = if helix {
            self.felix.session.count().is_some() || !self.felix.session.pending_keys().is_empty()
        } else {
            self.test_is_waiting_for_key_sequence()
        };
        json!({
            "mode": mode,
            "cursor": [self.test_cx(),self.test_buffer_line()],
            "text": buffer.contents(), "dirty":buffer.is_dirty(),
            "revision": buffer.revision(),
            "nodes": buffer.undo_history.node_count(),
            "current":buffer.undo_history.current_index().map_or(0, |x| x+1),
            "active":buffer.undo_history.is_transaction_active(),
            "register":register('"'), "a":register('a'), "ranges":ranges,
            "pending":pending,
            "error":self.test_last_error()
        })
    }
}
