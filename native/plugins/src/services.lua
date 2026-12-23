-- A service ID is opaque. Only K1 can start an operation or deliver its
-- events. This generation holds the Lua callbacks, never a native handle.
local red, request, array, call, batch_timer, project = ...
local clock, process, workspace = {}, {}, {}
red.time, red.process, red.workspace = clock, process, workspace

local function execute(method, params)
    local reply = request(method, params)
    if not reply.ok then
        return nil, { code = reply.code or "host_error", message = reply.error, result = reply }
    end
    return reply.value
end

local function text(value)
    assert(type(value) == "string", "expected a string")
    return value
end

-- Only ordinary commands can ask the editor to control a provider.
-- K1 decides which exact command owns a session. No guest can approve
-- a read or write on behalf of the person using the terminal.
local agent = {}
red.agent = agent

local function control(method, params)
    local _, err = execute(method, params)
    if err then return nil, err end
    return nil
end

function agent.submit(prompt, transcript)
    return control("AgentSubmit", { text = text(prompt), transcript = text(transcript or "") })
end

function agent.prompt(id, prompt)
    return control("AgentPrompt", { session_id = text(id), text = text(prompt) })
end

function agent.stop()
    return control("AgentStop", {})
end

function agent.cancel(id)
    return control("AgentCancel", { session_id = text(id) })
end

function agent.reset(start)
    assert(type(start) == "boolean")
    return control("AgentReset", { start = start })
end

function agent.close_session(id)
    return control("AgentCloseSession", { session_id = text(id) })
end

local function options(value, allowed)
    assert(type(value) == "table")
    for name in pairs(value) do assert(allowed[name], "unsupported service option") end
end

local function handlers_for(list, callback)
    assert(type(callback) == "function" and #list < 128, "invalid or excess service callback")
    list[#list + 1] = callback
end

local timers, processes = {}, {}
local function listen(name, callback)
    if name == "timeout:callback" then
        handlers_for(timers, callback)
    else
        local list = processes[name]
        assert(list, "unknown process")
        handlers_for(list, callback)
    end
end

function clock.now()
    return execute("MonotonicTime", {})
end

function clock.set_timeout(delay)
    -- Red's fixture accepts unsigned decimal strings and truncates
    -- nonnegative fractions before scheduling integer milliseconds.
    if type(delay) == "string" and delay:match("^%+?%d+$") then delay = tonumber(delay) end
    if type(delay) == "number" and delay >= 0 then delay = math.floor(delay) end
    if delay == 0 or delay == 100 then
        local id = batch_timer(nil, delay)
        if id then return id end
    end
    return execute("SetTimeout", { delay_ms = delay })
end

function clock.cancel_timeout(id)
    -- Picker timers end when the host answers or retires the dialog.
    if type(id) == "string" and batch_timer(id) then return nil end
    local _, err = execute("CancelTimeout", { timer_id = text(id) })
    if err then return nil, err end
    return nil
end

local deferred, listening = {}, false
function clock.debounce(key, delay, run)
    assert((type(key) == "string" or math.type(key) == "integer") and type(run) == "function")
    if not listening then
        listen("timeout:callback", function(ctx, event)
            for k, entry in pairs(deferred) do
                if entry.id == event.timer_id then
                    deferred[k] = nil
                    return entry.run(ctx)
                end
            end
        end)
        listening = true
    end
    if deferred[key] then
        local _, err = clock.cancel_timeout(deferred[key].id)
        if err then return nil, err end
        deferred[key] = nil
    end
    local id, err = clock.set_timeout(delay)
    if not id then return nil, err end
    deferred[key] = { id = id, run = run }
end

function process.spawn(spec)
    options(spec, { command=true, args=true })
    local args = array()
    if spec.args ~= nil then
        assert(type(spec.args) == "table" and #spec.args <= 64)
        for i, value in pairs(spec.args) do
            assert(math.type(i) == "integer" and i > 0 and i <= #spec.args)
            args[i] = text(value)
        end
    end
    local id, err = execute("SpawnProcess", { command = text(spec.command), args = args })
    if not id then return nil, err end
    processes["process:" .. text(id)] = {}
    return id
end

function process.kill(id)
    local _, err = execute("KillProcess", { process_id = text(id) })
    if err then return nil, err end
    return nil
end

function process.stream(spec, on_event)
    assert(type(on_event) == "function")
    local id, err = process.spawn(spec)
    if not id then return nil, err end
    listen("process:" .. id, on_event)
    return { id = id, stop = function() process.kill(id) end }
end

function workspace.list_directory(path, callback)
    if type(path) == "function" then callback, path = path, nil end
    return call("ListDirectory", { path = text(path or ".") }, callback)
end

function workspace.search_content(spec, callback)
    options(spec, { pattern=true, regex=true, preview=true, generation=true,
                    hidden=true, ignored=true, follow=true })
    if project and project.active() then return project.register(spec, callback) end
    local params = {
        pattern = text(spec.pattern), regex = spec.regex or false,
        preview = spec.preview ~= false, generation = spec.generation or 0,
    }
    for _, key in ipairs({"hidden","ignored","follow"}) do
        if spec[key] then params[key] = spec[key] end
    end
    return call("SearchWorkspaceContent", params, callback)
end

if project then workspace.cancel_search = project.cancel end

-- Capture callbacks once at event entry. A listener installed by a
-- callback starts with the following event. Exit retires the topic.
return listen, function(name, event)
    if name == "timeout:callback" then return timers end
    assert(name == "process:" .. text(event.process_id))
    local list = processes[name] or {}
    if event.type == "exit" then processes[name] = nil end
    return list
end
