// Linked only into a disposable worker test. Failures stay out of editor messages.
#[test]
fn bundled_load_diagnostics() {
    use std::fs;
    use std::path::PathBuf;
    let root = PathBuf::from(std::env::var_os("RED_BUNDLE_FIXTURE").unwrap());
    let mut observations = std::collections::BTreeMap::new();
    for item in fs::read_dir(&root).unwrap() {
        let path = item.unwrap().path();
        if path.extension().and_then(|s| s.to_str()) != Some("lua") {
            continue;
        }
        let mut sources = package::Sources::new();
        for entry in fs::read_dir(path.with_extension("")).unwrap() {
            let module = entry.unwrap().path();
            if module.extension().and_then(|s| s.to_str()) == Some("lua") {
                sources.insert(
                    module.file_stem().unwrap().to_str().unwrap().to_owned(),
                    fs::read_to_string(module).unwrap(),
                );
            }
        }
        let name = path.file_stem().unwrap().to_str().unwrap().to_owned();
        let result = lua::Plugin::prepare(
            &fs::read_to_string(&path).unwrap(),
            false,
            None,
            sources,
            &json!({"theme":"red","scrolloff":0,"relative_line_numbers":false}),
        )
        .and_then(|mut vm| vm.stage(&json!({}), None));
        let reason = match result {
            Ok(_) => "registered".into(),
            Err(error) => error.to_string().lines().next().unwrap().to_owned(),
        };
        observations.insert(name, reason);
    }
    fs::write(
        root.join("observed.json"),
        serde_json::to_vec(&observations).unwrap(),
    )
    .unwrap();
}
