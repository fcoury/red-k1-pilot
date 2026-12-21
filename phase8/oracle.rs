// Only linked into the isolated comparison driver. No Red code enters the K1 build.
use red::config::LanguageFormatterConfig;
use red::highlighter::Highlighter;
use red_workspace_search::{Query, Visibility, WorkspaceSearch};
use serde_json::{json, Value};
use std::io::{self, BufRead};
use std::path::Path;
use std::sync::atomic::AtomicBool;

#[tokio::main(flavor = "current_thread")]
async fn main() -> anyhow::Result<()> {
    let theme = red::theme::load("red.json", Path::new("."))?;
    let mut syntax = Highlighter::new(&theme)?;
    let root = std::env::current_dir()?;
    let mut search = WorkspaceSearch::default();
    for line in io::stdin().lock().lines() {
        let r: Value = serde_json::from_str(&line?)?;
        let text = r["text"].as_str().unwrap_or_default();
        let result = match r["op"].as_str().unwrap() {
            "syntax" => {
                let mut colors = Vec::new();
                for span in syntax.highlight_for_file(r["file"].as_str(), text)? {
                    colors.push(json!([
                        span.start,
                        span.end,
                        span.style.fg.map(|c| c.to_string()),
                        span.style.bold,
                        span.style.italic
                    ]));
                }
                json!(colors)
            }
            "search" => {
                let query = Query {
                    pattern: text.to_owned(),
                    regex: false,
                    visibility: Visibility::default(),
                };
                let stop = AtomicBool::new(r["cancel"].as_bool().unwrap_or(false));
                let mut rows = search.search(&root, &query, &stop)?.matches;
                rows.sort_by(|a, b| (&a.path, a.line).cmp(&(&b.path, b.line)));
                json!(rows
                    .iter()
                    .map(|m| json!([
                        m.path.strip_prefix(&root).unwrap_or(&m.path),
                        m.line,
                        m.spans
                    ]))
                    .collect::<Vec<_>>())
            }
            "edits" => {
                let edits: Vec<red::lsp::TextEdit> = serde_json::from_value(r["edits"].clone())?;
                match red::lsp::apply_text_edits(text, &edits) {
                    Ok(output) => json!({"text":output}),
                    Err(_) => json!({"error":"invalid edit"}),
                }
            }
            "format" => {
                let config = LanguageFormatterConfig {
                    name: "local test formatter".into(),
                    command: std::env::var("PILOT_FORMATTER")?,
                    args: vec![],
                    env: Default::default(),
                    root_markers: vec![],
                };
                match red::formatter::format_document(&config, &root.join("sample.rs"), text).await
                {
                    Ok(Some(doc)) => json!({"text":doc.contents}),
                    Ok(None) => json!({"error":"missing"}),
                    Err(_) => json!({"error":"formatter failed"}),
                }
            }
            _ => anyhow::bail!("unknown request"),
        };
        println!("{}", json!([r["id"], result]));
    }
    Ok(())
}
