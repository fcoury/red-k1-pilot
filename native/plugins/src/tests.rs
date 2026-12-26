use super::*;

#[test]
fn directory_views_require_a_command_grant_and_its_panel_listener() {
    let mut msg = json!({"id":1,"language":"lua","owner":"browse","config":{"directory_command":"Browse"},
        "source":r#"local r=require("red")
        r.command{name="Browse",run=function() end}
        r.command{name="Write",run=function() end}
        r.on("panel:event:files",function() end)
        r.lifecycle("before_exit",function() error("unexpected call") end)"#});
    assert!(Guest::load(&msg, None).is_err());
    msg["directory_command"] = "Browse".into();
    let (_, catalog) = Guest::load(&msg, None).unwrap();
    assert_eq!(
        catalog,
        json!({"commands":[{"name":"Browse","arguments":false,"agent":false}],
        "directory_panel":"files","events":[]})
    );
    for name in ["discovered", "history", "git_status", "project_search"] {
        let mut other = msg.clone();
        other[name] = true.into();
        assert!(Guest::load(&other, None).is_err());
    }
    msg["directory_command"] = "Missing".into();
    assert!(Guest::load(&msg, None).is_err());
    msg["source"] = "require('red').command{name='List',run=function() end}".into();
    let (_, files) = Guest::load(&msg, None).unwrap();
    assert!(files.get("directory_panel").is_none());
    assert_eq!(files["commands"][0]["name"], "List");
}

#[test]
fn history_only_registers_the_explicit_read_only_command() {
    let mut msg = json!({"id":1,"language":"lua","owner":"agent","config":{"history":true},
        "source":r#"local r=require('red')
        r.on('agent:model_rerouted',function() end)
        r.on('workspace:event:agent-history',function() end)
        r.on('file:opened',function() end)
        r.lifecycle('activate',function() error('unexpected activation') end)
        r.lifecycle('before_exit',function() end)
        r.command{name='Agent',run=function() end}
        r.command{name='AgentHistory',run=function() end}"#});
    assert!(Guest::load(&msg, None).is_err());
    msg["history"] = true.into();
    let (_, catalog) = Guest::load(&msg, None).unwrap();
    assert_eq!(
        catalog,
        json!({"commands":[{"name":"AgentHistory","agent":false,"arguments":false}],"events":[]})
    );
    for key in [
        "git_status",
        "project_search",
        "discovered",
        "symbols",
        "view",
        "inlay",
        "breadcrumbs",
        "progress",
    ] {
        let mut bad = msg.clone();
        bad[key] = true.into();
        assert!(Guest::load(&bad, None).is_err());
    }
    for value in [json!("true"), json!(1), Value::Null, json!(false)] {
        msg["history"] = value;
        assert!(Guest::load(&msg, None).is_err());
    }
}

#[test]
fn git_status_is_explicit_and_never_enables_other_git_actions() {
    let mut msg = json!({"id":1,"language":"lua","owner":"git","config":{"git_status":true},
        "source":r#"local r=require('red')
        r.on('filesystem:changed:1502', function() end)
        r.on('workspace:event:git-dashboard', function() end)
        r.configure(function() error('unexpected configuration') end)
        r.lifecycle('activate',function() error('unexpected activation') end)
        r.command{name='GitRefresh',run=function() end}
        r.command{name='GitDashboard',run=function() end}"#});
    assert!(Guest::load(&msg, None).is_err());
    msg["git_status"] = true.into();
    let (_, catalog) = Guest::load(&msg, None).unwrap();
    assert_eq!(
        catalog,
        json!({"commands":[{"name":"GitDashboard","agent":false,"arguments":false}],"events":[]})
    );
    for key in ["history", "project_search", "discovered", "progress"] {
        let mut other = msg.clone();
        other[key] = true.into();
        assert!(Guest::load(&other, None).is_err());
    }
}

#[test]
fn split_results_require_the_full_explicit_grant_chain() {
    let msg = json!({"id":1,"op":"load","language":"lua","owner":"lookup",
        "source":"local r=require('red'); r.command{name='Go',run=function() end}",
        "project_search":true, "project_open":true, "project_root":"/fixture",
        "project_split":true});
    assert!(Guest::load(&msg, None).is_ok());
    for field in ["project_open", "project_root", "project_search"] {
        let mut missing = msg.clone();
        missing.as_object_mut().unwrap().remove(field);
        assert!(Guest::load(&missing, None).is_err());
    }
    for value in [json!("true"), json!(1), json!(false), Value::Null] {
        let mut invalid = msg.clone();
        invalid["project_split"] = value;
        assert!(Guest::load(&invalid, None).is_err());
    }
}

#[test]
fn project_open_requires_search_and_an_explicit_root() {
    let mut msg = json!({"id":1,"op":"load","language":"lua","owner":"lookup",
        "source":"local r=require('red'); r.command{name='Go',run=function() end}",
        "project_search":true, "project_open":true,"project_root":"/fixture"});
    assert!(Guest::load(&msg, None).is_ok());
    for key in ["project_search", "project_open", "project_root"] {
        let mut missing = msg.clone();
        missing.as_object_mut().unwrap().remove(key);
        assert!(Guest::load(&missing, None).is_err());
    }
    for value in [json!(false), json!(1), json!("true"), Value::Null] {
        let mut bad = msg.clone();
        bad["project_open"] = value;
        assert!(Guest::load(&bad, None).is_err());
    }
    for value in [
        json!(""),
        json!("relative"),
        json!("/bad\u{0}dir"),
        Value::Null,
    ] {
        msg["project_root"] = value;
        assert!(Guest::load(&msg, None).is_err());
    }
}

#[test]
fn panel_activation_requires_explicit_export_and_navigation() {
    let grant = json!({"id":1,"op":"load","owner":"lookup","language":"lua",
        "source":"require('red').command {name='Go',run=function() end}",
        "project_panel":true,"project_panel_open":true,"project_open":true,
        "project_root":"/fixture","project_search":true});
    let (mut worker, _) = Guest::load(&grant, None).unwrap();
    assert!(
        worker
            .dispatch(&json!({"id":2,"op":"project_panel_activate",
        "handle":1,"turn":1,"index":1,"row_id":"first"}))
            .is_err()
    );
    for field in [
        "project_search",
        "project_open",
        "project_panel",
        "project_root",
    ] {
        let mut request = grant.clone();
        request.as_object_mut().unwrap().remove(field);
        assert!(Guest::load(&request, None).is_err());
    }
    for value in [json!(false), json!(1), json!("true"), Value::Null] {
        let mut request = grant.clone();
        request["project_panel_open"] = value;
        assert!(Guest::load(&request, None).is_err());
    }
}

#[test]
fn project_panel_requires_search_and_rejects_an_unsolicited_close() {
    let mut request = json!({"id":1,"op":"load","owner":"lookup","language":"lua",
        "source":"require('red').command {name='Go',run=function() end}",
        "project_panel":true});
    assert!(Guest::load(&request, None).is_err());
    request["project_search"] = true.into();
    let (mut worker, _) = Guest::load(&request, None).unwrap();
    assert!(
        worker
            .dispatch(&json!({"id":2,"op":"project_panel_close","handle":1,"turn":1}))
            .is_err()
    );
    for value in [json!(false), json!(1), json!("true"), Value::Null] {
        request["project_panel"] = value;
        assert!(Guest::load(&request, None).is_err());
    }
}

#[test]
fn preview_callback_is_scoped_to_the_search_worker() {
    let mut request = json!({"id":1,"op":"load","owner":"lookup","language":"lua",
        "source":"require('red').command {name='Go',run=function() end}",
        "project_preview":true});
    assert!(Guest::load(&request, None).is_err());
    request["project_search"] = true.into();
    assert!(Guest::load(&request, None).is_ok());
    for value in [json!(false), json!(1), json!("true"), Value::Null] {
        request["project_preview"] = value;
        assert!(Guest::load(&request, None).is_err());
    }
}

#[test]
fn hidden_results_require_the_explicit_project_search_capability() {
    let mut request = json!({"id":1,"op":"load","owner":"lookup","language":"lua",
        "source":"require('red').command {name='Go',run=function() end}",
        "project_hidden":true});
    assert!(Guest::load(&request, None).is_err());
    request["project_search"] = true.into();
    assert!(Guest::load(&request, None).is_ok());
    request["discovered"] = true.into();
    assert!(Guest::load(&request, None).is_err());
    request["discovered"] = false.into();
    for value in [json!(false), json!(1), json!("true"), Value::Null] {
        request["project_hidden"] = value;
        assert!(Guest::load(&request, None).is_err());
    }
}

#[test]
fn ignored_results_require_a_separate_search_grant() {
    let mut request = json!({"id":1,"op":"load","owner":"lookup","language":"lua",
        "source":"require('red').command {name='Go',run=function() end}",
        "project_ignored":true});
    assert!(Guest::load(&request, None).is_err());
    request["project_search"] = true.into();
    assert!(Guest::load(&request, None).is_ok());
    request["discovered"] = true.into();
    assert!(Guest::load(&request, None).is_err());
    request["discovered"] = false.into();
    for value in [json!(false), json!(1), json!("true"), Value::Null] {
        request["project_ignored"] = value;
        assert!(Guest::load(&request, None).is_err());
    }
}

#[test]
fn project_toggle_requires_a_search_grant_but_no_navigation() {
    let mut request = json!({"id":1,"op":"load","owner":"project_search","language":"lua",
        "source":"require('red').command {name='Go',run=function() end}",
        "project_toggle":true});
    assert!(Guest::load(&request, None).is_err());
    request["project_search"] = true.into();
    assert!(Guest::load(&request, None).is_ok());
    for value in [json!(false), json!(1), json!("true"), Value::Null] {
        request["project_toggle"] = value;
        assert!(Guest::load(&request, None).is_err());
    }
}

#[test]
fn project_search_topics_are_private_to_explicit_lua() {
    let mut msg = json!({"id":1,"op":"load","language":"lua","owner":"lookup",
        "source":r#"local r=require('red')
        r.command {name='Go',run=function() end}
        r.on('workspace_search:first_match', function() end)
        r.on('editor:panes_restore', function() end)
        r.on('panel:event:project-search-results', function() end)"#});
    assert!(Guest::load(&msg, None).is_err());
    msg["config"] = json!({"project_search":true});
    assert!(Guest::load(&msg, None).is_err());
    msg["project_search"] = true.into();
    let (_, info) = Guest::load(&msg, None).unwrap();
    assert_eq!(info["events"], json!([]));
    for key in [
        "discovered",
        "progress",
        "view",
        "inlay",
        "symbols",
        "breadcrumbs",
    ] {
        let mut bad = msg.clone();
        bad[key] = true.into();
        assert!(Guest::load(&bad, None).is_err());
    }
    for value in [json!(1), json!("true"), json!(false), Value::Null] {
        msg["project_search"] = value;
        assert!(Guest::load(&msg, None).is_err());
    }
}

fn bar_load() -> Value {
    json!({"id":1,"op":"load","language":"lua","owner":"crumb",
        "source":r#"local r=require('red')
        r.on('window_bar:action:barbecue',function() error("action") end)
        r.on('editor:ready',function()
            r.editor.windows(function(value)
                local w=value.windows[1]
                assert(w.document_id==2 and w.window_id==7)
                assert(w.buffer_path=="lib/a.rs" and not w.text and not w.path)
                r.lsp.document_symbols(w.buffer_index,function(answer)
                    assert(answer.ok==false and not answer.symbols)
                end)
            end)
        end)"#,
        "breadcrumbs":{"options":{},"light":false,
            "window":{"window_id":7,"document_id":2,"revision":3,"buffer_index":1,
             "breadcrumb_components":["lib","a.rs"],"cursor":{"x":0,"y":0,"lsp_character":0}}}
    })
}

#[test]
fn split_navigation_requires_the_complete_read_only_projection() {
    let mut init = bar_load();
    let bar = &mut init["breadcrumbs"];
    bar["split_jumps"] = true.into();
    assert!(Guest::load(&init, None).is_err());
    init["breadcrumbs"]["symbols"] = true.into();
    assert!(Guest::load(&init, None).is_err());
    init["breadcrumbs"]["split"] = true.into();
    init["breadcrumbs"]["split_symbols"] = true.into();
    init["breadcrumbs"]["symbol_buffers"] = json!([1]);
    assert!(Guest::load(&init, None).is_ok());
    for bad in [json!(false), json!(1), json!("true"), Value::Null] {
        init["breadcrumbs"]["split_jumps"] = bad;
        assert!(Guest::load(&init, None).is_err());
    }
    init["breadcrumbs"]["split_jumps"] = true.into();
    init["breadcrumbs"]["jumps"] = true.into();
    assert!(Guest::load(&init, None).is_err());
}

#[test]
fn split_symbols_require_a_visible_buffer_list_and_no_actions() {
    let mut init = bar_load();
    let s = &mut init["breadcrumbs"];
    s["split"] = true.into();
    s["symbols"] = true.into();
    s["split_symbols"] = true.into();
    s["symbol_buffers"] = json!([1]);
    assert!(Guest::load(&init, None).is_ok());
    for value in [
        json!(null),
        json!(true),
        json!([1, 1]),
        json!([8]),
        json!([1, "1"]),
    ] {
        let mut bad = init.clone();
        bad["breadcrumbs"]["symbol_buffers"] = value;
        assert!(Guest::load(&bad, None).is_err());
    }
    for name in ["split", "symbols", "split_symbols", "symbol_buffers"] {
        let mut bad = init.clone();
        bad["breadcrumbs"].as_object_mut().unwrap().remove(name);
        assert!(Guest::load(&bad, None).is_err());
    }
    init["breadcrumbs"]["jumps"] = true.into();
    assert!(Guest::load(&init, None).is_err());
}

#[test]
fn independent_outlines_survive_focus_and_expire_on_departure() {
    let mut init = bar_load();
    init["source"] = r#"local r=require("red")
        r.on("editor:ready",function()
            r.lsp.document_symbols(1,function() r.ui.message("first") end)
            r.lsp.document_symbols(2,function() r.ui.message("second") end)
        end)"#
        .into();
    let s = &mut init["breadcrumbs"];
    s["split"] = true.into();
    s["symbols"] = true.into();
    s["split_symbols"] = true.into();
    s["symbol_buffers"] = json!([1, 2]);
    let mut other = s["window"].clone();
    other["window_id"] = 8.into();
    other["buffer_index"] = 2.into();
    other["document_id"] = 3.into();
    other["breadcrumb_components"] = json!(["b.rs"]);
    s["sibling"] = other.clone();
    let (mut vm, _) = Guest::load(&init, None).unwrap();
    let mut msg = json!({"id":2,"op":"event","name":"editor:ready","payload":{},"breadcrumbs":init["breadcrumbs"]});
    let ready = vm.dispatch(&msg).unwrap();
    assert_eq!(ready["breadcrumb_requests"].as_array().unwrap().len(), 2);
    msg["breadcrumbs"]["window"] = other;
    msg["breadcrumbs"]["sibling"] = init["breadcrumbs"]["window"].clone();
    msg["id"] = 3.into();
    msg["name"] = "lsp:breadcrumb-result".into();
    msg["payload"] = json!({"request_id":1,"result":{"ok":false}});
    assert_eq!(
        vm.dispatch(&msg).unwrap()["effects"],
        json!([["Print", "first"]])
    );
    msg["id"] = 4.into();
    msg["name"] = "window:closed".into();
    msg["payload"] = json!({"window_id":8});
    msg["breadcrumbs"] = init["breadcrumbs"].clone();
    msg["breadcrumbs"]["symbol_buffers"] = json!([1]);
    msg["breadcrumbs"]
        .as_object_mut()
        .unwrap()
        .remove("sibling");
    vm.dispatch(&msg).unwrap();
    msg["id"] = 5.into();
    msg["name"] = "lsp:breadcrumb-result".into();
    msg["payload"] = json!({"request_id":2,"result":{"ok":false}});
    msg["breadcrumbs"] = init["breadcrumbs"].clone();
    assert!(vm.dispatch(&msg).is_err());
}

#[test]
fn split_symbols_cannot_render_a_symbol_for_an_unlisted_buffer() {
    let mut init = bar_load();
    init["source"] = r#"local r=require("red")
        r.on("editor:ready",function()
            r.ui.create_window_bar("barbecue",{
                edge="top",overflow="truncate_left",priority=100,truncate_marker="...",
                style={semantic={bold=false}}
            })
            r.ui.update_window_bar("barbecue",7,{
                {id="symbol:x",text="X",action="jump:2:x",style={semantic={bold=true}}}
            })
        end)"#
        .into();
    let bar = &mut init["breadcrumbs"];
    bar["split"] = true.into();
    bar["symbols"] = true.into();
    bar["split_symbols"] = true.into();
    for accepted in [true, false] {
        init["breadcrumbs"]["symbol_buffers"] = if accepted { json!([1]) } else { json!([]) };
        let (mut vm, _) = Guest::load(&init, None).unwrap();
        let event = json!({"id":2,"op":"event","name":"editor:ready","payload":{},"breadcrumbs":init["breadcrumbs"]});
        assert_eq!(vm.dispatch(&event).is_ok(), accepted);
    }
}

#[test]
fn a_save_from_the_other_pane_replaces_its_guest_identity_once() {
    let mut init = bar_load();
    let s = &mut init["breadcrumbs"];
    s["split"] = true.into();
    s["symbols"] = true.into();
    s["split_symbols"] = true.into();
    s["symbol_buffers"] = json!([1, 2]);
    let mut other = s["window"].clone();
    other["window_id"] = 8.into();
    other["buffer_index"] = 2.into();
    other["document_id"] = 3.into();
    other["breadcrumb_components"] = json!(["b.rs"]);
    s["sibling"] = other;
    init["source"] = r#"local r=require("red")
        r.on("file:saved",function(_,event)
            r.editor.windows(function(v)
                assert(event.document_id==3)
                assert(v.windows[1].document_id==2)
                assert(v.windows[2].document_id==2147483651)
                assert(v.windows[2].buffer_path=="changed.rs")
                r.ui.message("renamed")
            end)
        end)"#
        .into();
    let (mut vm, _) = Guest::load(&init, None).unwrap();
    let mut msg = json!({"id":2,"op":"event","name":"file:saved","payload":{"document_id":3,"buffer_index":2},
        "breadcrumbs":init["breadcrumbs"]});
    msg["breadcrumbs"]["renamed"] = true.into();
    msg["breadcrumbs"]["sibling"]["breadcrumb_components"] = json!(["changed.rs"]);
    msg["breadcrumbs"]["symbol_buffers"] = json!([1]);
    assert_eq!(
        vm.dispatch(&msg).unwrap()["effects"],
        json!([["Print", "renamed"]])
    );
}

#[test]
fn split_bar_requires_distinct_windows_and_a_file_only_grant() {
    let mut init = bar_load();
    let sibling = init["breadcrumbs"]["window"].clone();
    init["breadcrumbs"]["sibling"] = sibling;
    assert!(Guest::load(&init, None).is_err());
    init["breadcrumbs"]["split"] = true.into();
    assert!(Guest::load(&init, None).is_err());
    init["breadcrumbs"]["sibling"]["window_id"] = 9.into();
    assert!(Guest::load(&init, None).is_ok());
    for (key, value) in [
        ("document_id", json!(3)),
        ("revision", json!(1)),
        ("buffer_index", json!(2)),
        ("breadcrumb_components", json!(["other.rs"])),
    ] {
        let mut bad = init.clone();
        bad["breadcrumbs"]["sibling"][key] = value;
        assert!(Guest::load(&bad, None).is_err());
    }
    init["breadcrumbs"]["symbols"] = true.into();
    assert!(Guest::load(&init, None).is_err());
}

#[test]
fn split_bar_exposes_only_the_two_projected_windows() {
    let mut init = bar_load();
    let mut other = init["breadcrumbs"]["window"].clone();
    other["window_id"] = 0.into();
    other["cursor"]["y"] = 17.into();
    init["breadcrumbs"]["split"] = true.into();
    init["breadcrumbs"]["sibling"] = other;
    init["source"] = r#"local r=require("red")
        r.on("editor:ready",function()
            r.editor.windows(function(v)
                assert(#v.windows==2)
                local a,b=v.windows[1],v.windows[2]
                assert(a.active and not b.active and a.id==7 and b.id==0)
                assert(a.document_id==b.document_id and a.cursor.y==0 and b.cursor.y==17)
                assert(not b.path and not b.text and b.buffer_path=="lib/a.rs")
                r.ui.message("checked")
            end)
        end)"#
        .into();
    let (mut vm, _) = Guest::load(&init, None).unwrap();
    let ready = json!({"id":2,"op":"event","name":"editor:ready","payload":{},"breadcrumbs":init["breadcrumbs"]});
    assert_eq!(
        vm.dispatch(&ready).unwrap(),
        json!({"effects":[["Print","checked"]],"breadcrumb_bar":null,"sibling_bar":null})
    );
}

#[test]
fn navigation_requires_symbols_and_a_published_segment() {
    let mut init = bar_load();
    init["breadcrumbs"]["jumps"] = true.into();
    assert!(Guest::load(&init, None).is_err());
    init["breadcrumbs"]["symbols"] = true.into();
    for bad in [json!(false), json!("true"), json!(1), Value::Null] {
        let mut invalid = init.clone();
        invalid["breadcrumbs"]["jumps"] = bad;
        assert!(Guest::load(&invalid, None).is_err());
    }
    let (mut vm, _) = Guest::load(&init, None).unwrap();
    let click = json!({"op":"event","id":2,"name":"window_bar:action:barbecue",
        "payload":{"window_id":7,"segment_id":"symbol:id:1"},"breadcrumbs":init["breadcrumbs"]});
    assert!(vm.dispatch(&click).is_err());
}

#[test]
fn symbol_breadcrumbs_are_distinct_from_the_file_grant() {
    let init = bar_load();
    let (mut guest, _) = Guest::load(&init, None).unwrap();
    let event = json!({"op":"event","name":"lsp:breadcrumb-result","id":3,"payload":{
        "request_id":1,"result":{"ok":false}},"breadcrumbs":init["breadcrumbs"]});
    assert!(guest.dispatch(&event).is_err());
    for bad in [json!(false), json!("yes"), json!(1), Value::Null] {
        let mut invalid = init.clone();
        invalid["breadcrumbs"]["symbols"] = bad;
        assert!(Guest::load(&invalid, None).is_err());
    }
    let mut invalid = init.clone();
    invalid["breadcrumbs"]["options"]["icons"] = json!({"overrides":{"method":"!"}});
    assert!(Guest::load(&invalid, None).is_err());
    invalid["breadcrumbs"]["symbols"] = true.into();
    assert!(Guest::load(&invalid, None).is_ok());
    invalid["breadcrumbs"]["options"]["icons"]["overrides"]["method"] = "bad\n".into();
    assert!(Guest::load(&invalid, None).is_err());
}

#[test]
fn stale_or_replayed_outlines_cannot_invoke_the_current_callback() {
    let mut init = bar_load();
    init["breadcrumbs"]["symbols"] = true.into();
    init["source"] = r#"local r=require('red')
        r.on('editor:ready',function()
            r.lsp.document_symbols(1,function(result)
                r.ui.message(result.ok and 'received' or result.error)
            end)
        end)"#
        .into();
    let (mut vm, _) = Guest::load(&init, None).unwrap();
    let mut msg = json!({"id":2,"op":"event","name":"editor:ready","payload":{},"breadcrumbs":init["breadcrumbs"]});
    let reply = vm.dispatch(&msg).unwrap();
    assert_eq!(
        reply["breadcrumb_requests"],
        json!([{"request_id":1,"buffer_index":1,"document_id":2,"revision":3}])
    );
    msg["name"] = "lsp:breadcrumb-result".into();
    msg["payload"] = json!({"request_id":1,"result":{"ok":true,"buffer_index":1,
         "document_id":2,"file":"lib/a.rs","revision":3,"symbols":[]}});
    for (k, v) in [
        ("revision", json!(2)),
        ("file", json!("x.rs")),
        ("buffer_index", json!(2)),
        ("document_id", json!(7)),
    ] {
        let mut stale = msg.clone();
        stale["payload"]["result"][k] = v;
        assert!(vm.dispatch(&stale).is_err());
    }
    assert_eq!(
        vm.dispatch(&msg).unwrap()["effects"],
        json!([["Print", "received"]])
    );
    assert!(vm.dispatch(&msg).is_err());
}

#[test]
fn breadcrumbs_need_a_grant_and_only_supply_the_projected_window() {
    let init = bar_load();
    let (mut vm, catalog) = Guest::load(&init, None).unwrap();
    assert!(catalog.get("breadcrumb_bar").is_none());
    let mut snapshot = init["breadcrumbs"].clone();
    snapshot.as_object_mut().unwrap().remove("options");
    let mut event =
        json!({"id":2,"op":"event","name":"editor:ready","payload":{},"breadcrumbs":snapshot});
    assert_eq!(
        vm.dispatch(&event).unwrap(),
        json!({"effects":[], "breadcrumb_bar":null})
    );
    event["name"] = "window_bar:action:barbecue".into();
    assert!(vm.dispatch(&event).is_err());
    let mut ungranted = init.clone();
    let forged = ungranted
        .as_object_mut()
        .unwrap()
        .remove("breadcrumbs")
        .unwrap();
    ungranted["config"] = json!({"breadcrumbs":forged});
    assert!(Guest::load(&ungranted, None).is_err());
    for (k, v) in [
        ("discovered", json!(true)),
        ("view", json!({})),
        ("progress", json!({})),
    ] {
        let mut invalid = init.clone();
        invalid[k] = v;
        assert!(Guest::load(&invalid, None).is_err());
    }
}

#[test]
fn breadcrumbs_reject_malformed_settings_and_window_data() {
    for options in [
        json!({"enabled":"yes"}),
        json!({"separator":"\u{001b}[2J"}),
        json!({"action":"open"}),
    ] {
        let mut init = bar_load();
        init["breadcrumbs"]["options"] = options;
        assert!(Guest::load(&init, None).is_err());
    }
    for (k, v) in [
        ("window_id", json!(-1)),
        ("file", json!("secret")),
        ("breadcrumb_components", json!(["a/b"])),
    ] {
        let mut init = bar_load();
        init["breadcrumbs"]["window"][k] = v;
        assert!(Guest::load(&init, None).is_err());
    }
}

#[test]
fn inlay_access_requires_an_explicit_scoped_view() {
    let msg = json!({
        "op":"load","id":1,"language":"lua","owner":"notes",
        "source":"local r=require('red') r.on('editor:ready',function() end)",
        "inlay":{}, "view":{"viewport":{"buffer_index":0,"rows":[{"line":1}]},"info":{}}
    });
    assert!(Guest::load(&msg, None).is_ok());
    for (key, value) in [
        ("view", Value::Null),
        ("inlay", json!({"parameter_hints":1})),
        ("inlay", json!({"other":true})),
        ("discovered", json!(true)),
        ("progress", json!({})),
    ] {
        let mut invalid = msg.clone();
        invalid[key] = value;
        assert!(Guest::load(&invalid, None).is_err());
    }
}

#[test]
fn inlay_activation_can_only_stage_two_calls_and_never_edit_a_document() {
    for body in [
        "for i=1,3 do r.lsp.inlay_hints({},function()end) end",
        "r.ui.set_decorations('inlay-hints',r.array())",
        "r.documents.snapshot()",
    ] {
        let source =
            format!("local r=require('red') r.lifecycle('activate',function() {body} end)");
        let msg = json!({"op":"load","id":1,"language":"lua","owner":"notes",
            "source":source, "inlay":{}, "view":{"viewport":{"buffer_index":0,"rows":[{"line":1}]},"info":{}}});
        assert!(Guest::load(&msg, None).is_err());
    }
}

#[test]
fn ungranted_plugins_cannot_invoke_private_hint_callbacks() {
    let mut vm = loaded(
        "lua",
        "local r=require('red') r.on('buffer:changed',function()end)",
    );
    let msg = json!({"op":"event","id":2,"name":"lsp:inlay-result","payload":{"request_id":1,"result":{"ok":true,"hints":[]}}});
    assert!(vm.dispatch(&msg).is_err());
}

#[test]
fn references_require_a_single_busy_picker_and_callback() {
    for (open, call) in [
        ("", "ctx.lsp.references(callback)"),
        ("{}", "ctx.lsp.references(callback)"),
        ("{busy=true}", "ctx.lsp.references(false)"),
        ("{busy=true}", "ctx.lsp.references(callback, false)"),
        (
            "{busy=true}",
            "ctx.lsp.references(callback) ctx.lsp.references(callback)",
        ),
    ] {
        let setup = if open.is_empty() {
            String::new()
        } else {
            format!("ctx.ui.open_picker('References', r.array(), {open}, {{selected=callback}})")
        };
        let mut guest = loaded(
            "lua",
            &format!(
                r#"local r=require('red')
                   local function callback() end
                   r.command{{name="Find",run=function(ctx)
                       {setup}
                       {call}
                   end}}"#
            ),
        );
        let result = guest
            .dispatch(&json!({"op":"command","id":2,"name":"Find"}))
            .unwrap();
        assert_eq!(result["error"], FAILED);
        assert!(result.get("call").is_none());
    }
}

#[test]
fn workspace_symbol_callbacks_require_a_live_query_picker() {
    let mut owner = loaded(
        "lua",
        r#"local r=require('red')
        local function call(ctx)
            return ctx.lsp.workspace_symbols("secret",function()end)
        end
        r.command{name="Search",agent=true,result="integer",run=call}
        r.on("cursor:moved",call)"#,
    );
    let result = owner
        .dispatch(&json!({"op":"command","id":2,"name":"Search"}))
        .unwrap();
    assert_eq!(result["error"], FAILED);
    assert!(result.get("call").is_none());
    let event = owner
        .dispatch(&json!({"op":"event","id":3,"name":"cursor:moved","payload":{}}))
        .unwrap();
    assert_ne!(event["effects"], json!([]));
    assert!(event.get("call").is_none());
    assert!(
        owner
            .dispatch(&json!({"op":"agent","id":4,"name":"Search"}))
            .is_err()
    );
}

#[test]
fn workspace_symbol_timer_and_busy_calls_are_handle_bound() {
    for stmt in [
        "ctx.ui.update_picker_busy(1,true)",
        "ctx.lsp.workspace_symbols('', function() end)",
    ] {
        let mut guest = loaded(
            "lua",
            &format!(
                r#"local r=require('red')
          r.command{{name="Show",run=function(ctx)
            ctx.ui.open_picker('Ordinary',r.array(),{{}},{{selected=function()end}})
            {stmt}
          end}}"#
            ),
        );
        let result = guest
            .dispatch(&json!({"op":"command","id":2,"name":"Show"}))
            .unwrap();
        assert_eq!(result["error"], FAILED);
        assert!(result.get("call").is_none());
    }
}

#[test]
fn symbol_configuration_is_limited_to_declared_icon_fields() {
    let source = r#"local r=require("red")
        r.configure("plugin_config",function(_,event)
            local cfg=event.value.lsp_symbols.icons
            assert(cfg.enabled and cfg.overrides.method=="m")
            assert(not cfg.secret and not event.value.secret)
        end)
        r.command{name="Read",run=function() end}"#;
    let mut msg = json!({"id":1,"language":"lua","source":source,
        "symbols":{"enabled":true,"overrides":{"method":"m"},"secret":"private"}});
    assert!(Guest::load(&msg, None).is_ok());
    msg["discovered"] = true.into();
    assert!(Guest::load(&msg, None).is_err());
    msg["discovered"] = false.into();
    msg["symbols"]["overrides"]["method"] = "\u{1b}[2J".into();
    assert!(Guest::load(&msg, None).is_err());
    msg["config"] = json!({"symbol_icons":{"enabled":true,"overrides":{"method":"m"}}});
    msg.as_object_mut().unwrap().remove("symbols");
    assert!(Guest::load(&msg, None).is_err());
}

#[test]
fn document_symbol_requests_cannot_escape_their_command() {
    let mut owner = loaded(
        "lua",
        r#"local r=require("red")
        local function probe(ctx)ctx.lsp.document_symbols(function()end);return 1 end
        r.command{name="Read",agent=true,result="integer",run=probe}
        r.on("cursor:moved",probe)"#,
    );
    assert_eq!(
        owner.dispatch(&json!({"op":"agent","id":2,"name":"Read"})),
        Err(READONLY)
    );
    let event = owner
        .dispatch(&json!({"id":3,"op":"event","name":"cursor:moved","payload":{}}))
        .unwrap();
    assert_ne!(event["effects"], json!([]));
    assert!(event.get("call").is_none());
}

const PROGRESS_SCRIPT: &str = r##"local red=require('red')
local function update(text)
    red.ui.update_overlay("build", {{text, {fg="#AABBCC",bold=true}}})
end
red.lifecycle("activate",function()
    red.editor.info(function(info)
        assert(info.size.width==80 and info.size.height==24)
        assert(info.theme.ui_style.muted.fg.Rgb.r==94 and not info.buffers)
        red.ui.create_overlay("build",{align="bottom",relative="editor",x_padding=1,
           y_padding=0,max_width=60,overflow="truncate_left",truncate_marker="…"})
        update("initial")
    end)
end)
red.on("lsp:progress",function(ctx,e)
    if e.remove then red.ui.remove_overlay("build");return end
    update(e.text)
    if e.fail then error("rollback") end
end)
red.command{name="Draw",agent=true,result="integer",run=function() update("no");return 1 end}
"##;

fn progress_load() -> Value {
    json!({"language":"lua","source":PROGRESS_SCRIPT,"id":1,
        "progress":{"width":80,"height":24,"light":false}})
}

#[test]
fn progress_metadata_and_overlay_are_scoped_to_one_explicit_owner() {
    let mut msg = progress_load();
    msg["discovered"] = true.into();
    assert!(Guest::load(&msg, None).is_err());
    assert!(Guest::load(&json!({"language":"lua","source":PROGRESS_SCRIPT}), None).is_err());
    let (mut vm, catalog) = Guest::load(&progress_load(), None).unwrap();
    assert_eq!(catalog["events"], json!(["editor:ready", "lsp:progress"]));
    assert!(catalog.get("overlay").is_none());
    let ready = vm
        .dispatch(&json!({"op":"event","name":"editor:ready","id":2}))
        .unwrap();
    assert_eq!(
        ready["overlay"],
        json!([{"text":"initial","fg":0xaabbcc,"bold":true,"italic":false}])
    );
    assert_eq!(
        vm.dispatch(&json!({"op":"agent","name":"Draw","id":3})),
        Err(READONLY)
    );
    assert_eq!(
        vm.dispatch(&json!({"op":"command","name":"Draw","id":4}))
            .unwrap()["error"],
        FAILED
    );
}

#[test]
fn overlay_validation_rolls_back_failed_listeners_and_removal_clears() {
    let (mut vm, _) = Guest::load(&progress_load(), None).unwrap();
    vm.dispatch(&json!({"op":"event","name":"editor:ready","id":2}))
        .unwrap();
    let mut event = |id: u32, payload: Value| {
        vm.dispatch(&json!({
            "op":"event","name":"lsp:progress","id":id,"payload":payload
        }))
        .unwrap()
    };
    for (id, data) in [
        json!({"text":"partial","fail":true}),
        json!({"text":"\u{1b}[2J"}),
        json!({"text":"x".repeat(192*1024)}),
    ]
    .into_iter()
    .enumerate()
    {
        let response = event(id as u32 + 3, data);
        assert!(response.get("overlay").is_none());
        assert_ne!(response["effects"], json!([]));
    }
    assert_eq!(
        event(6, json!({"text":"next"}))["overlay"][0]["text"],
        "next"
    );
    assert_eq!(event(7, json!({"remove":true}))["overlay"], json!([]));
}

#[test]
fn oversized_overlay_text_keeps_complete_clusters_and_later_updates() {
    let (mut vm, _) = Guest::load(&progress_load(), None).unwrap();
    let mut draw = |id: u32, text: &str| {
        vm.dispatch(&json!({
            "op":"event","name":"lsp:progress","id":id,"payload":{"text":text}
        }))
        .unwrap()
    };
    let value = draw(2, &"x".repeat(4097));
    assert_eq!(
        value["overlay"][0]["text"],
        format!("…{}", "x".repeat(4093))
    );
    let suffix = "e\u{301}".repeat(1364);
    let value = draw(3, &format!("oversize👩‍💻{suffix}"));
    assert_eq!(value["overlay"][0]["text"], format!("…{suffix}"));
    assert_eq!(draw(4, "done")["overlay"][0]["text"], "done");
}

#[test]
fn viewport_effects_require_owner_and_a_scoped_turn() {
    let script = r#"local red=require('red')
local function paint(ctx)
    ctx.ui.set_decorations("marks",{{buffer_index=1,line=0,column=0,
        anchor="column",text="│",priority=1,style={fg='#1C1C22'},
        repeat_linebreak=true,only_whitespace=true}})
end
red.lifecycle("activate",paint)
red.on("viewport:changed",function(ctx) ctx.ui.clear_decorations("marks") end)
red.command{name="Try",agent=true,result="integer",run=function(ctx)paint(ctx) return 1 end}"#;
    let view = json!({"info":{},"viewport":{"buffer_index":1,"rows":[{"line":0}]}});
    let load = json!({"op":"load","id":1,"source":script,"language":"lua"});
    assert!(Guest::load(&load, None).is_err());
    let mut allowed = load;
    allowed["view"] = view.clone();
    let (mut vm, catalog) = Guest::load(&allowed, None).unwrap();
    assert_eq!(
        catalog["events"],
        json!(["editor:ready", "viewport:changed"])
    );
    let event = |id, name| json!({"op":"event","id":id,"name":name,"view":view,"payload":{}});
    assert_eq!(
        vm.dispatch(&event(2, "editor:ready")).unwrap()["decorations"][0]["fg"],
        0x1c1c22
    );
    assert_eq!(
        vm.dispatch(&json!({"id":3,"name":"Try","op":"agent"})),
        Err(READONLY)
    );
    assert_eq!(
        vm.dispatch(&json!({"id":4,"name":"Try","op":"command"}))
            .unwrap()["error"],
        FAILED
    );
    assert_eq!(
        vm.dispatch(&event(5, "viewport:changed")).unwrap()["decorations"],
        json!([])
    );
}

#[test]
fn malformed_decorations_do_not_partially_replace_a_namespace() {
    let source = r#"local red=require('red')
local function mark(s)
  return {buffer_index=0,line=0,column=1,text=s,anchor="column",priority=2,
    repeat_linebreak=false,only_whitespace=true,style={fg={Rgb={r=1,g=2,b=3}}}}
end
red.on("editor:ready",function(ctx)ctx.ui.set_decorations("test",{mark("│")})end)
red.on("cursor:moved",function(ctx,e)
    ctx.ui.clear_decorations("test")
    ctx.ui.set_decorations("test",{mark("  "),mark(e.text)})
end)"#;
    let view = json!({"info":{},"viewport":{"buffer_index":0,"rows":[{"line":0}]}});
    let (mut vm, _) =
        Guest::load(&json!({"source":source,"language":"lua","view":view}), None).unwrap();
    let first = vm
        .dispatch(&json!({"id":1,"op":"event","name":"editor:ready","view":view}))
        .unwrap();
    for text in ["\x1b[2J", "not whitespace", "", &" ".repeat(65537)] {
        let rejected = vm
            .dispatch(&json!({"id":2,"op":"event","name":"cursor:moved",
                "view":view,"payload":{"text":text}}))
            .unwrap();
        assert_eq!(rejected["effects"], json!([["ListenerFailed", ""]]));
        assert_eq!(rejected["decorations"], first["decorations"]);
    }
}

#[test]
fn session_capture_is_one_exact_write_after_a_successful_hook() {
    let session = json!({
        "version":2,"cwd":"/workspace","current_buffer_index":1,
        "buffers":[{"index":0,"path":"a","dirty":false},{"index":1,"path":"b","dirty":true}],
        "panels":{"panels":[],"focused":null}
    });
    for (body, expected) in [
        ("s.buffers[2]=nil; ctx.storage.set('latest',s)", true),
        ("ctx.storage.set('latest',s)", false),
        ("s.buffers[2]=nil; ctx.storage.set('elsewhere',s)", false),
        (
            "s.buffers[2]=nil; s.buffers[1].path='z'; ctx.storage.set('latest',s)",
            false,
        ),
        (
            "s.buffers[2]=nil; ctx.storage.set('latest',s); ctx.storage.set('latest',s)",
            false,
        ),
        (
            "s.buffers[2]=nil; ctx.storage.set('latest',s); error('stop')",
            false,
        ),
        (
            "s.buffers[2]=nil; ctx.storage.set('latest',s); ctx.documents.snapshot()",
            false,
        ),
        (
            "s.buffers[2]=nil; ctx.storage.set('latest',s); return nil,{message='stop'}",
            false,
        ),
        ("ctx.storage.get('latest')", false),
        ("return nil", false),
    ] {
        let source =
            format!(r#"require("red").lifecycle("before_exit",function(ctx,s) {body} end)"#);
        let Guest::Lua(vm) = loaded("lua", &source) else {
            unreachable!()
        };
        assert_eq!(vm.capture(&session), expected, "{body}");
    }
}

#[test]
fn ready_callbacks_use_startup_config_and_cannot_borrow_document_permissions() {
    let source = r#"local red=require("red")
red.on("editor:ready",function(ctx)
    ctx.config.read("startup_file_count",function(reply) ctx.ui.message(tostring(reply.value)) end)
    ctx.ui.message(tostring(ctx.config.get("startup_session_resumed")))
    ctx.ui.message(ctx.config.get("cwd"))
end)
red.on("editor:ready",function(ctx)ctx.documents.snapshot()end)
red.on("editor:ready",function(ctx)ctx.storage.set("latest",{})end)
red.on("editor:ready",function(ctx)ctx.editor.restore({})end)
red.on("file:saved",function(ctx)ctx.storage.get("latest")end)"#;
    let (mut vm, _) = Guest::load(
        &json!({"id":1,"source":source,"language":"lua",
        "config":{"startup_file_count":2,"startup_session_resumed":true,"cwd":"/project"}}),
        None,
    )
    .unwrap();
    let reply = vm
        .dispatch(&json!({"op":"event","name":"editor:ready","id":2,"payload":{}}))
        .unwrap();
    assert_eq!(
        reply,
        json!({"effects":[["Print","2"],["Print","true"],["Print","/project"],
        ["ListenerFailed",""],["ListenerFailed",""],["ListenerFailed",""]]})
    );
    assert_eq!(
        vm.dispatch(&json!({"op":"event","name":"file:saved","id":3,"payload":{}}))
            .unwrap(),
        json!({"effects":[["ListenerFailed",""]]})
    );
}

#[test]
fn restoration_must_follow_a_read_in_the_same_ready_turn() {
    let mut vm = loaded(
        "lua",
        r#"local red=require("red")
red.command{name="TryRestore",agent=true,result="integer",run=function(ctx)
    ctx.editor.restore({version=2})
    return 1
end}"#,
    );
    assert_eq!(
        vm.dispatch(&json!({"id":2,"op":"agent","name":"TryRestore"})),
        Err(READONLY)
    );
    assert_eq!(
        vm.dispatch(&json!({"id":3,"op":"command","name":"TryRestore"}))
            .unwrap()["error"],
        FAILED
    );
}

#[test]
fn search_events_are_registered_without_elevating_listener_or_agent_access() {
    let source = r#"local red=require("red")
red.command{name="Clear",agent=true,result="integer",run=function(ctx)
    ctx.editor.clear_search_highlight()
    return 1
end}
red.on("search:highlighted",function(ctx, ev)
    ctx.ui.message(ev.source)
    ctx.documents.snapshot()
end)
red.on("search:cleared",function(ctx) ctx.ui.message("cleared") end)"#;
    let mut vm = loaded("lua", source);
    assert_eq!(
        vm.dispatch(&json!({"id":2,"op":"agent","name":"Clear"})),
        Err(READONLY)
    );
    assert_eq!(
        vm.dispatch(&json!({"id":3,"op":"event","name":"search:highlighted",
        "payload":{"source":"RepeatSearch"}}))
            .unwrap(),
        json!({"effects":[["Print","RepeatSearch"],["ListenerFailed",""]]})
    );
    assert_eq!(
        vm.dispatch(&json!({"id":4,"op":"event","name":"search:cleared","payload":{}}))
            .unwrap(),
        json!({"effects":[["Print","cleared"]]})
    );
    let init = r#"local red=require("red")
red.lifecycle("activate",function(ctx)ctx.editor.clear_search_highlight()end)"#;
    assert!(Guest::load(&json!({"id":1,"source":init,"language":"lua"}), None).is_err());
}

#[test]
fn manifest_checks_host_range_identity_and_entry() {
    let source = r#"[plugin]
id="sample-id"
name="Sample"
version="1.2.3"
entry="src/init.lua"
red_api="^0.23.0"
"#;
    let m = package::Manifest::parse(source).unwrap();
    assert_eq!(
        m.describe(),
        json!({"owner":"sample-id","entry":"src/init.lua","language":"lua"})
    );
    for substitute in ["*", ">=0.22.0", "^0.24", "<0.23.0", "0.23.1"] {
        assert!(package::Manifest::parse(&source.replace("^0.23.0", substitute)).is_err());
    }
    for path in ["/init.lua", "../init.lua", "src/../init.lua", "foo.sh"] {
        assert!(package::Manifest::parse(&source.replace("src/init.lua", path)).is_err());
    }
    assert!(package::Manifest::parse(&source.replace("sample-id", "Bad.Name")).is_err());
    assert!(package::Manifest::parse(&format!("{source}\n[rpc]\ncommand='never'")).is_err());
}

#[test]
fn module_dependencies_are_pinned_and_late_imports_fail() {
    let source = r#"local red=require("red")
local data=require("numbers")
red.command{name="Count",agent=true,result="integer",run=function()return data end}
red.command{name="Late",run=function()require("not_loaded")end}"#;
    let modules = package::Sources::from([("numbers".into(), "return 9".into())]);
    let mut plugin = lua::Plugin::prepare(source, false, None, modules, &Value::Null).unwrap();
    plugin.stage(&json!({}), None).unwrap();
    assert_eq!(
        plugin.agent("Count", "", &Value::Null).unwrap(),
        json!({"result":9})
    );
    assert_eq!(
        plugin.invoke("Late", false, "", &json!({"id":4})).unwrap()["error"],
        FAILED
    );
}

#[test]
fn agents_and_listeners_cannot_open_interactive_dialogs() {
    for action in [
        r#"ctx.ui.pick({"a"})"#,
        "ctx.ui.theme_browser()",
        r#"ctx.editor.open_location({path="x",line=0,column=0,column_encoding="utf8-byte"},"vertical")"#,
        r#"ctx.ui.confirm{title="Yes",message="Really?"}"#,
        r#"ctx.ui.input{title="Name"}"#,
        r#"ctx.ui.open_picker("Title",red.array(),{},{selected=function()end})"#,
        r#"ctx.ui.open_composer("Title","draft",red.array(),{submitted=function()end})"#,
    ] {
        let source = format!(
            r#"local red=require("red")
local function run(ctx) {action};return 1 end
red.command{{name="Probe",agent=true,result="integer",run=run}}
red.on("file:saved",run)"#
        );
        let mut vm = loaded("lua", &source);
        assert_eq!(
            vm.dispatch(&json!({"op":"agent","name":"Probe"})),
            Err(READONLY)
        );
        assert_eq!(
            vm.dispatch(&json!({"op":"event","name":"file:saved"}))
                .unwrap(),
            json!({"effects":[["ListenerFailed",""]]})
        );
    }
}

#[test]
fn inactive_picker_handles_cannot_cross_command_boundaries() {
    let mut vm = loaded(
        "lua",
        r#"local red=require("red")
local last
red.command{name="Create",run=function(ctx)
    last=ctx.ui.picker{title="Name",items=red.array(),selected=function()error("late")end}
    last:close()
end}
red.command{name="Stale",run=function(ctx) last:select("A") end}"#,
    );
    for id in [2, 4] {
        assert_eq!(
            vm.dispatch(&json!({"id":id,"op":"command","name":"Create"}))
                .unwrap(),
            json!({"effects":[]})
        );
        assert_eq!(
            vm.dispatch(&json!({"id":id+1,"op":"command","name":"Stale"}))
                .unwrap()["error"],
            FAILED
        );
    }
}

#[test]
fn callback_dialog_rejected_before_registration_never_becomes_visible() {
    for spec in [
        r#"ctx.ui.open_input("Field","",{})"#,
        r#"ctx.ui.open_confirm("Title","Message",{selected=true})"#,
        r#"ctx.ui.open_picker("Title",{{id="bad",label="Row",preview={path="file"}}},{},{selected=function()end})"#,
        r#"ctx.ui.open_picker("Title",{{id="bad",label="Row",preview={path="file",line=0,column=0,raw=true}}},{},{selected=function()end})"#,
        r#"ctx.ui.picker{title="Choose",items={},options={actions={action="new",key="Ctrl-s",label="New"}},selected=function()end}"#,
        r#"ctx.ui.picker{title="Choose",items={},query=function()end}"#,
    ] {
        let source =
            format!(r#"require("red").command{{name="Run",run=function(ctx) {spec} end}}"#);
        let mut vm = loaded("lua", &source);
        assert_eq!(
            vm.dispatch(&json!({"id":2,"op":"command","name":"Run"}))
                .unwrap(),
            json!({"error":FAILED,"effects":[]})
        );
    }
}

#[test]
fn command_theme_reads_follow_the_committed_invocation() {
    let mut vm = loaded(
        "lua",
        r#"require("red").command{name="Read",run=function(ctx)
        ctx.ui.message(ctx.config.get("theme").."/"..ctx.config.get().theme)
    end}"#,
    );
    for (id, theme) in [(2, "red"), (3, "red-light"), (4, "red")] {
        assert_eq!(
            vm.dispatch(&json!({"id":id,"op":"command","name":"Read","theme":theme}))
                .unwrap(),
            json!({"effects":[["Print",format!("{theme}/{theme}")]]})
        );
    }
}

#[test]
fn provider_control_is_unavailable_to_read_only_tools_and_event_listeners() {
    for action in [
        "ctx.agent.submit('private','transcript')",
        "ctx.agent.prompt('1','hello')",
        "ctx.agent.cancel('1')",
        "ctx.agent.stop()",
        "ctx.agent.reset(false)",
        "ctx.agent.close_session('1')",
    ] {
        let source = format!(
            r#"local red=require("red")
local function run(ctx) {action};return 1 end
red.command{{name="Probe",agent=true,result="integer",run=run}}
red.on("agent:update",run)"#
        );
        let mut guest = loaded("lua", &source);
        assert_eq!(
            guest.dispatch(&json!({"op":"agent","name":"Probe"})),
            Err(READONLY)
        );
        assert_eq!(
            guest
                .dispatch(&json!({"id":5,"op":"event","name":"agent:update","payload":{}}))
                .unwrap(),
            json!({"effects":[["ListenerFailed",""]]})
        );
    }
}

#[test]
fn permission_responses_have_no_guest_binding() {
    let mut guest = loaded(
        "lua",
        r#"local red=require("red")
red.command{name="Probe",run=function(ctx)
    assert(ctx.agent.permission_response==nil)
    assert(ctx.agent.prompt_with_context==nil)
    ctx.ui.message("ok")
end}"#,
    );
    assert_eq!(
        guest
            .dispatch(&json!({"id":2,"op":"command","name":"Probe"}))
            .unwrap(),
        json!({"effects":[["Print","ok"]]})
    );
}

#[test]
fn agents_cannot_use_local_services() {
    for call in [
        "ctx.time.now()",
        "ctx.time.set_timeout(12)",
        "ctx.time.cancel_timeout('id')",
        "ctx.process.spawn{command='tool'}",
        "ctx.process.kill('id')",
        "ctx.workspace.list_directory('.')",
        "ctx.workspace.search_content{pattern='local'}",
    ] {
        let body = format!(
            r#"require("red").command{{name="Probe",agent=true,result="integer",run=function(ctx){call};return 1 end}}"#
        );
        let mut vm = loaded("lua", &body);
        assert_eq!(
            vm.dispatch(&json!({"op":"agent","name":"Probe"})),
            Err(READONLY)
        );
    }
}

#[test]
fn event_callbacks_cannot_inherit_grants() {
    for call in [
        "ctx.process.spawn{command='tool'}",
        "ctx.workspace.list_directory('.')",
        "ctx.workspace.search_content{pattern='local'}",
        "ctx.documents.snapshot()",
        "ctx.storage.set('value',2)",
    ] {
        let body = format!(r#"require("red").on("timeout:callback",function(ctx) {call} end)"#);
        let mut vm = loaded("lua", &body);
        assert_eq!(
            vm.dispatch(
                &json!({"id":2,"op":"event","name":"timeout:callback","payload":{"timer_id":"t"}})
            )
            .unwrap(),
            json!({"effects":[["ListenerFailed",""]]})
        );
    }
}

#[test]
fn reject_ungranted_process_options_before_sending() {
    for extra in [
        "env={a='value'}",
        "cwd='/tmp'",
        "stdin='data'",
        "raw_output=true",
        "args={key='extra'}",
        "args={false}",
    ] {
        let body = format!(
            r#"require("red").command{{name="Probe",run=function(ctx)
            ctx.process.spawn{{command="tool",{extra}}} end}}"#
        );
        let mut vm = loaded("lua", &body);
        assert_eq!(
            vm.dispatch(&json!({"id":2,"op":"command","name":"Probe"}))
                .unwrap(),
            json!({"error":FAILED,"effects":[]})
        );
    }
}

#[test]
fn config_and_storage_are_unavailable_to_agent_tools() {
    for action in [
        "ctx.config.get('theme')",
        "ctx.storage.get('x')",
        "ctx.storage.set('x',1)",
    ] {
        let body = format!(
            r#"require("red").command{{name="Bad",agent=true,result="integer",run=function(ctx){action};return 1 end}}"#
        );
        let mut vm = loaded("lua", &body);
        assert_eq!(
            vm.dispatch(&json!({"op":"agent","name":"Bad"})),
            Err(READONLY)
        );
    }
}

#[test]
fn reload_uses_the_old_export_after_activation_and_before_configuration() {
    let source = r#"local red=require("red")
local text=""
red.lifecycle("activate",function(ctx)text=text.."A" end)
red.lifecycle("state_import",function(ctx,earlier)text=text..earlier end)
red.configure("theme",function(ctx,reply)text=text..reply.value end)
red.lifecycle("state_export",function(ctx)return text end)
red.lifecycle("before_exit",function(ctx)text=text.."X" end)"#;
    let (mut guest, decl) = Guest::load(
        &json!({"source":source,"language":"lua","state":"I","config":{"theme":"C"}}),
        None,
    )
    .unwrap();
    assert_eq!(decl["exports"], true);
    assert_eq!(decl["before_exit"], true);
    let export = json!({"op":"export"});
    assert_eq!(guest.dispatch(&export).unwrap()["state"], "AIC");
    if let Guest::Lua(vm) = &guest {
        vm.before_exit()
    }
    assert_eq!(guest.dispatch(&export).unwrap()["state"], "AICX");
}

#[test]
fn prepared_vm_requires_explicit_state_and_activates_only_once() {
    let load = json!({"id":1,"op":"load","language":"lua","prepare":true,"source":r#"
local red=require("red")
red.lifecycle("activate",function(ctx)ctx.ui.message("started")end)
red.lifecycle("state_import",function(ctx,s)ctx.ui.message(red.json.encode(s))end)
red.command{name="Check",run=function()end}"#});
    let mut slot = None;
    let mut request = |msg: Value| dispatch(&mut slot, &mut None, &msg);
    assert_eq!(request(load), json!({"id":1,"prepared":true}));
    for op in ["command", "agent", "event", "export", "activate"] {
        assert_eq!(
            request(json!({"id":2,"op":op,"name":"Check"}))["error"],
            LOAD
        );
    }
    let activate = json!({"id":3,"op":"activate","state":null});
    for invalid in [
        json!({"id":3,"op":"activate","inactive":false}),
        json!({"id":3,"op":"activate","inactive":true,"state":null}),
    ] {
        assert_eq!(request(invalid)["error"], LOAD);
    }
    let reply = request(activate.clone());
    assert!(reply.get("before_exit").is_none());
    assert_eq!(
        reply["effects"],
        json!([["Print", "started"], ["Print", "null"]])
    );
    assert_eq!(reply["commands"][0]["name"], "Check");
    assert_eq!(request(activate)["error"], FAILED);
}

#[test]
fn explicit_config_never_exposes_non_public_options() {
    let source = r#"local red=require("red")
local snapshot
red.configure(function(ctx,reply) snapshot=reply.value end)
red.lifecycle("state_export",function()return snapshot end)"#;
    let options = json!({"relative_line_numbers":false,"theme":"test","scrolloff":1,
                         "wrap":true,"tabstop":8,"token":"secret"});
    let (mut guest, _) = Guest::load(
        &json!({"language":"lua","source":source,"config":options}),
        None,
    )
    .unwrap();
    assert_eq!(
        guest.dispatch(&json!({"op":"export"})).unwrap()["state"],
        json!({"relative_line_numbers":false,"theme":"test","scrolloff":1})
    );
}

#[test]
fn failed_activation_does_not_publish_staged_effects() {
    let mut slot = None;
    let load = json!({"op":"load","id":1,"language":"lua","source":r#"
    local red=require("red")
    red.lifecycle("activate",function(ctx)ctx.ui.message("staged");error("refuse")end)
    "#});
    assert_eq!(
        dispatch(&mut slot, &mut None, &load),
        json!({"id":1,"error":LOAD})
    );
    assert!(slot.is_none());
}

#[test]
fn helper_shapes_and_task_selection_are_generation_local() {
    let mut vm = loaded(
        "lua",
        r#"local r=require("red")
        r.command{name="Helpers",run=function(ctx)
            assert(r.text.byte_to_char("a👋b",5)==2)
            assert(r.text.lower("Ä")=="ä")
            assert(r.text.is_whitespace(" \t"))
            assert(r.util.slice("雪abc",0,2)=="雪a")
            assert(r.json.encode(r.array())=="[]")
            assert(r.json.encode({})=="{}")
            assert(r.json.encode(r.json.decode("[null]"))=="[null]")
            ctx.tasks.latest("tag",function(host) host.ui.message("ok") end)
        end}"#,
    );
    assert_eq!(
        vm.dispatch(&json!({"id":2,"op":"command","name":"Helpers"}))
            .unwrap(),
        json!({"effects":[["Print","ok"]]})
    );
}

#[test]
fn workspace_state_is_unavailable_to_agent_calls_and_event_handlers() {
    for call in [
        "ctx.editor.info()",
        "ctx.documents.history()",
        "ctx.buffers.open(1)",
        "ctx.buffers.text()",
        "ctx.editor.set_cursor_position(0,0)",
    ] {
        let script = format!(
            r#"local r=require("red")
            local function read(ctx) {call}; return 1 end
            r.command{{name="Read",agent=true,result="integer",run=read}}
            r.on("cursor:moved",read)"#
        );
        let mut vm = loaded("lua", &script);
        assert_eq!(
            vm.dispatch(&json!({"id":3,"op":"agent","name":"Read"})),
            Err(READONLY)
        );
        assert_eq!(
            vm.dispatch(&json!({"id":4,"op":"event","name":"cursor:moved"}))
                .unwrap(),
            json!({"effects":[["ListenerFailed",""]]})
        );
    }
}

#[test]
fn captures_are_copied_and_expire_between_commands() {
    let mut vm = loaded(
        "lua",
        r#"local r=require("red")
        r.command{name="Test",run=function(ctx)
            local windows=ctx.snapshot.windows()
            if windows then
                windows.x=23
                ctx.ui.message(tostring(ctx.snapshot.windows().x))
            else
                ctx.ui.message("unavailable")
            end
        end}"#,
    );
    let mut request = json!({"id":3,"op":"command","name":"Test","windows":{"x":9}});
    assert_eq!(
        vm.dispatch(&request).unwrap(),
        json!({"effects":[["Print","9"]]})
    );
    request.as_object_mut().unwrap().remove("windows");
    assert_eq!(
        vm.dispatch(&request).unwrap(),
        json!({"effects":[["Print","unavailable"]]})
    );
}

#[test]
fn agent_cannot_obtain_a_view_even_if_a_request_contains_one() {
    for key in ["windows", "viewport"] {
        let script = format!(
            r#"require("red").command{{name="View",agent=true,result="integer",
            run=function(ctx) ctx.snapshot.{key}();return 2 end}}"#
        );
        let mut vm = loaded("lua", &script);
        assert_eq!(
            vm.dispatch(&json!({"id":1,"op":"agent","name":"View","windows":{},"viewport":{}})),
            Err(READONLY)
        );
    }
}

#[test]
fn nested_responses_match_both_command_and_call() {
    let success = json!({"id":7,"call":1,"response":{"ok":true,"revision":2}});
    let denied = json!({"id":7,"call":1,"response":{"ok":false,"error":"Document access denied"}});
    for message in [success, denied] {
        assert_eq!(
            lua::document_response(&message, 7, 1).unwrap(),
            &message["response"]
        );
        assert!(lua::document_response(&message, 8, 1).is_err());
        assert!(lua::document_response(&message, 7, 2).is_err());
    }
    for body in [json!(null), json!({"ok":"true"}), json!({"ok":false})] {
        assert!(lua::document_response(&json!({"id":7,"call":1,"response":body}), 7, 1).is_err());
    }
}

#[test]
fn document_requests_stay_out_of_agents_and_listeners() {
    for method in ["snapshot", "apply", "undo"] {
        let script = format!(
            r#"local r=require("red")
            local function call(ctx) ctx.documents.{method}(); return 1 end
            r.command{{name="Read",run=call,agent=true,result="integer"}}
            r.on("file:saved",call)"#
        );
        let mut vm = loaded("lua", &script);
        assert_eq!(
            vm.dispatch(&json!({"id":2,"op":"agent","name":"Read"})),
            Err(READONLY)
        );
        assert_eq!(
            vm.dispatch(&json!({"id":3,"op":"event","name":"file:saved"}))
                .unwrap(),
            json!({"effects":[["ListenerFailed",""]]})
        );
    }
}

#[test]
fn empty_red_array_keeps_its_shape() {
    let mut vm = loaded(
        "lua",
        r#"local r=require("red")
        r.command{name="Empty",agent=true,result="array",run=function() return r.array() end}"#,
    );
    assert_eq!(
        vm.dispatch(&json!({"id":2,"op":"agent","name":"Empty"}))
            .unwrap(),
        json!({"result":[]})
    );
}

fn loaded(language: &str, source: &str) -> Guest {
    Guest::load(&json!({"source":source,"language":language}), None)
        .unwrap()
        .0
}

#[test]
fn agent_declaration_requires_explicit_true() {
    for flag in ["false", "'false'", "'true'", "0", "1", "{}", "nil"] {
        let code = format!(
            "require('red').command{{name='A',agent={flag},result='integer',run=function()return 7 end}}"
        );
        let mut vm = loaded("lua", &code);
        assert_eq!(
            vm.dispatch(&json!({"op":"agent","name":"A"})),
            Err(UNDECLARED)
        );
    }
}

#[test]
fn reject_mixed_and_sparse_tables_without_dropping_data() {
    for data in ["{1,extra=2}", "{[1]=1,[3]=3}", "{[0]=2}", "{{1,extra=2}}"] {
        let code = format!(
            "require('red').command{{name='A',agent=true,result='array',run=function() return {data} end}}"
        );
        let mut vm = loaded("lua", &code);
        assert_eq!(
            vm.dispatch(&json!({"op":"agent","name":"A"})),
            Err("Invalid result")
        );
    }
}

#[test]
fn ordinary_callbacks_preserve_errors_after_effects() {
    let mut vm = loaded(
        "lua",
        r#"local r=require("red")
        r.command{name="Show",result="integer",run=function(ctx)ctx.ui.message("value");return "bad" end}
        r.command{name="Fail",run=function()return nil,{message="oops"} end}
        r.on("file:saved",function(ctx)ctx.ui.message("first")end)
        r.on("file:saved",function()return nil,{message="oops"}end)
        r.on("file:saved",function()error("second")end)
        r.on("file:saved",function(ctx)ctx.ui.message("last")end)"#,
    );
    assert_eq!(
        vm.dispatch(&json!({"op":"command","name":"Show"})).unwrap(),
        json!({"effects":[["Print","value"]],"error":"Invalid result"})
    );
    assert_eq!(
        vm.dispatch(&json!({"op":"command","name":"Fail"})).unwrap(),
        json!({"effects":[["PrintWarning","Fail: oops"]]})
    );
    assert_eq!(
        vm.dispatch(&json!({"op":"event","name":"file:saved"}))
            .unwrap(),
        json!({"effects":[["Print","first"],["ListenerFailed",""],["ListenerFailed",""],["Print","last"]]})
    );
}

#[test]
fn messages_are_metered() {
    let mut m = Effects::default();
    assert!(m.push("Unknown", "x").is_err());
    m.push("Print", &"x".repeat(LIMIT)).unwrap();
    assert!(m.push("Print", "x").is_err());
}

#[test]
fn malformed_frames_do_not_dispatch() {
    for bytes in [
        "Content-Length: 5000000\r\n\r\n",
        "Content-Length: 2\r\nContent-Length: 2\r\n\r\n{}",
        "Content-Length: 2\r\n\r\n{}",
        "Content-Length: 8\r\n\r\n{",
    ] {
        assert!(receive(&mut bytes.as_bytes()).is_err());
    }
    let mut both =
        b"Content-Length: 8\r\n\r\n{\"id\":1}Content-Length: 8\r\n\r\n{\"id\":2}".as_slice();
    for id in [1, 2] {
        assert_eq!(receive(&mut both).unwrap().unwrap()["id"], id);
    }
    assert!(receive(&mut both).unwrap().is_none());
}

#[test]
fn unsupported_module_is_rejected() {
    let mut slot = None;
    let msg = json!({"id":1,"op":"load","language":"lua","source":"require('../other')"});
    assert_eq!(
        dispatch(&mut slot, &mut None, &msg),
        json!({"id":1,"error":LOAD})
    );
    assert!(slot.is_none());
}

#[test]
fn agent_never_gets_normal_command_state_or_message_access() {
    let mut vm = loaded(
        "lua",
        r#"local r=require("red")
        local n=0
        r.command{name="Count",agent=true,result="integer",run=function() n=n+1; return n end}
        r.command{name="Fail",agent=true,result="integer",run=function(ctx) ctx.ui.warn("forbidden"); return 42 end}
        r.command{name="Normal",run=function(ctx) ctx.ui.message("ok") end}"#,
    );
    for _ in 0..2 {
        assert_eq!(
            vm.dispatch(&json!({"op":"agent","name":"Count"})).unwrap(),
            json!({"result":1})
        );
    }
    assert_eq!(
        vm.dispatch(&json!({"op":"agent","name":"Fail"})),
        Err(READONLY)
    );
    assert_eq!(
        vm.dispatch(&json!({"op":"agent","name":"Normal"})),
        Err(UNDECLARED)
    );
    assert_eq!(
        vm.dispatch(&json!({"op":"command","name":"Normal"}))
            .unwrap(),
        json!({"effects":[["Print","ok"]]})
    );
}

#[test]
fn argument_type_and_snapshot_are_both_checked() {
    let mut vm = loaded(
        "lua",
        r#"local r=require("red")
        r.command{name="Dirty",agent=true,result="boolean",args={index="integer"},
           run=function(ctx,args) return ctx.snapshot.info().buffers[args.index].dirty end}"#,
    );
    let mut request =
        json!({"op":"agent","name":"Dirty","args":"index=1","info":{"buffers":[{"dirty":true}]}});
    assert_eq!(vm.dispatch(&request).unwrap(), json!({"result":true}));
    for text in ["index=no", "index=1 index=2", "other=1", ""] {
        request["args"] = json!(text);
        assert_eq!(vm.dispatch(&request), Err(INVALID));
    }
}

#[test]
fn return_values_are_bounded() {
    for body in [
        "local t={}; t.self=t; return t",
        "return string.rep('x',70000)",
        "return 0/0",
    ] {
        let code = format!(
            "require('red').command{{name='Run',agent=true,result='object',run=function() {body} end}}"
        );
        let mut vm = loaded("lua", &code);
        assert_eq!(
            vm.dispatch(&json!({"op":"agent","name":"Run"})),
            Err("Invalid result")
        );
    }
}

#[test]
fn lua_event_failure_keeps_later_handlers_and_editor_available() {
    let mut vm = loaded(
        "lua",
        r#"local r=require("red")
       assert(os==nil and io==nil and package==nil and debug==nil and load==nil)
       r.on("file:saved",function() while true do end end)
       r.on("file:saved",function(ctx) ctx.ui.message("next") end)"#,
    );
    assert_eq!(
        vm.dispatch(&json!({"op":"event","name":"file:saved","payload":{}}))
            .unwrap(),
        json!({"effects":[["ListenerFailed",""],["Print","next"]]})
    );
}

#[test]
fn husk_only_dispatches_supported_messages() {
    let mut vm = loaded(
        "hk",
        r#"
        #[red::command(name="Warn")]
        fn warn(){red::execute("PrintWarning","ok");}
        #[red::command(name="Unsupported")]
        fn other(){red::execute("SetTheme","red-light.json");}
        #[red::on("file:saved")]
        fn save(event:Json){red::execute("Print","saved");}"#,
    );
    assert_eq!(
        vm.dispatch(&json!({"op":"command","name":"Unsupported"}))
            .unwrap(),
        json!({"error":FAILED,"effects":[]})
    );
    assert_eq!(
        vm.dispatch(&json!({"op":"agent","name":"Warn"})),
        Err(UNDECLARED)
    );
    assert_eq!(
        vm.dispatch(&json!({"op":"command","name":"Warn"})).unwrap(),
        json!({"effects":[["PrintWarning","ok"]]})
    );
    assert_eq!(
        vm.dispatch(&json!({"op":"event","name":"file:saved","payload":{}}))
            .unwrap(),
        json!({"effects":[["Print","saved"]]})
    );
}
