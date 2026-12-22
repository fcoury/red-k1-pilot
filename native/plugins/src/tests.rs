use super::*;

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
    Guest::load(&json!({"source":source,"language":language}))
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
    let msg = json!({"id":1,"op":"load","language":"lua","source":"require('other')"});
    assert_eq!(dispatch(&mut slot, &msg), json!({"id":1,"error":LOAD}));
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
