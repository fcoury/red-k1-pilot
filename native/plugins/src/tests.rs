use super::*;

fn loaded(language: &str, source: &str) -> Guest {
    Guest::load(&json!({"source":source,"language":language}))
        .unwrap()
        .0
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
        json!({"error":FAILED,"effects":[["Print","next"]]})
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
