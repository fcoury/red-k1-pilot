-- Loaded once per VM. The script receives only the environment and the
-- red table. Registration closes before callbacks become accessible.
local message, warning, captured, request, array, setting, null, dialogs, freeze, services, workspace,
    breadcrumbs, defer_symbols, install_chain, install_project, project_access, install_workspace,
    git_clock, directory_command, install_tree = ...
local commands, events, loading = {}, {}, true
local hooks, config, tests = {}, {}, {}
local red = {
    ui = { message = message, warn = warning },
    array = array, documents = {}, editor = {}, buffers = {}, snapshot = {},
    state = {}, config = {}, storage = {}, tasks = {},
}

-- Captures reflect command entry. The other accessors query K1 at call time.
for _, key in ipairs({ "info", "windows", "viewport" }) do
    red.snapshot[key] = function()
        local value = captured(key)
        if value == nil then
            return nil, { code = "host_error", message = "Workspace access denied" }
        end
        return value
    end
end

-- Only this private wrapper can suspend tasks. A blocking read captures its
-- answer, then waits behind callbacks that were already due. Each nested
-- read follows that same rule. No coroutine is exposed to plugin code.
local create, resume = coroutine.create, coroutine.resume
local status, yield = coroutine.status, coroutine.yield
local queue, next_id = nil, 0
local wait_dialog = {}
-- Only resume the timeout listeners for this VM. A picker tick is a
-- continuation of its command, never a second concurrent invocation.
local function tick(id)
    for _, listener in ipairs(events) do
        if listener[1] == "timeout:callback" then
            local value, err = listener[2](red, { timer_id = id })
            assert(value ~= nil or type(err) ~= "table", "picker timer failed")
        end
    end
end
local function current() return queue end
local modal
local project = install_project and install_project(red, request, current, tick, null, project_access, freeze)
if project_access and project_access.install_panel then
    project.panel = project_access.install_panel(red, project, freeze, null, project_access.panel_open)
end
local batch_timer, workspace_symbols, references = dialogs(red.ui, request, array, null, freeze,
    current, wait_dialog, tick, workspace, project)
local initializing
local latest, tags = {}, {}
local function wrap(run)
    return function(...)
        local main = create(run)
        local result, err
        local work = { main }
        latest, tags = {}, {}
        queue = work
        local i = 1
        while i <= #work or work.dialog do
            -- Drain runnable callbacks before waiting for user input. Only
            -- the most recently opened dialog still owns a continuation.
            if i > #work then
                work[i] = work.dialog.task
                work.dialog = nil
            end
            local task = work[i]
            local ok, value, problem
            local tag = tags[task]
            if tag and latest[tag.key] ~= tag then
                -- Superseded callback. Its captured values expire with this turn.
                tags[task] = nil
                work[i] = false
                i = i + 1
                goto continue
            elseif i == 1 then
                ok, value, problem = resume(task, ...)
            else
                ok, value, problem = resume(task)
            end
            if not ok then
                queue = nil
                error(value)
            end
            if status(task) == "suspended" then
                if value ~= wait_dialog then work[#work + 1] = task end
            elseif task == main then
                result, err = value, problem
            end
            work[i] = false
            i = i + 1
            ::continue::
        end
        queue = nil
        latest, tags = {}, {}
        return result, err
    end
end

local function call(method, params, callback, document)
    local reply
    if modal and modal.panel and (method == "GetWindows" or method == "GetGitStatus") then
        -- Directory access does not grant window paths or a Git service.
        reply = { ok = false, error = "Access denied", windows = array() }
    elseif method == "GetConfig" then
        assert(queue or (initializing and callback), "blocking configuration read outside a task")
        reply = { ok = true, value = { value = setting(params.key) } }
    else
        reply = request(method, params)
    end
    local execute = method == "OpenBufferById" or method == "OpenLocation"
        or method == "SetCursorPosition" or method == "SetStorage"
    if not execute then
        next_id = next_id + 1
    end
    local id = next_id
    local value, err
    if reply.ok then
        if document then
            value = reply
        else
            value = reply.value
            if method == "DocumentSymbols" and value.ok and #value.symbols > 64 then
                queue.outline = #value.symbols
                queue.total = value.total
            elseif method == "GetEditorInfo" or method == "GetViewportLayout" or method == "EditHistory" then
                value.request_id = id
            end
        end
    else
        err = {
            message = reply.error,
            code = reply.code or "host_error",
            result = reply,
        }
    end
    if modal and modal.panel and method == "ListDirectory" then
        assert(reply.ok, reply.error)
        modal.capture(value)
    end
    if callback then
        local payload = value
        if err then
            payload = reply
        end
        local task = create(function() callback(payload, id) end)
        -- An explicit callback starts an independent task. Only the
        -- suspended caller participates in tasks.latest cancellation.
        local pending = queue or initializing
        pending[#pending + 1] = task
        return id
    end
    if not execute then
        yield()
    end
    -- Lua callers can observe the arity even when the extra value is nil.
    if err then return nil, err end
    return value
end

local function bind(group, field, method, ...)
    local names = { ... }
    group[field] = function(...)
        local n = select("#", ...)
        local callback
        if n > 0 and type(select(n, ...)) == "function" then
            callback = select(n, ...)
            n = n - 1
        end
        assert(n <= #names, "too many arguments for " .. method)
        local params = {}
        for i = 1, n do
            params[names[i]] = select(i, ...)
        end
        if method == "GetStorage" and project and project.panel
                and project.panel.read_seed(params.key, callback) then return end
        return call(method, params, callback, method == "DocumentSnapshot")
    end
end

bind(red.documents, "snapshot", "DocumentSnapshot", "path")
bind(red.documents, "history", "EditHistory", "scope")
bind(red.storage, "read", "GetStorage", "key")
bind(red.editor, "info", "GetEditorInfo")
red.lsp = { workspace_symbols = workspace_symbols, references = references }
function red.lsp.document_symbols(callback, buffer_index)
    if breadcrumbs and type(buffer_index) == "function" then
        callback, buffer_index = buffer_index, callback
    end
    assert(type(callback) == "function", "expected a document symbol callback")
    assert(buffer_index == nil or math.type(buffer_index) == "integer")
    if defer_symbols and buffer_index ~= nil then
        local id = defer_symbols(buffer_index, callback)
        if id then return id end
    end
    return call("DocumentSymbols", { buffer_index = buffer_index }, callback)
end
if install_chain then red.lsp.symbol_chain = install_chain(request, array) end
bind(red.editor, "windows", "GetWindows")
bind(red.editor, "viewport", "GetViewportLayout")
bind(red.editor, "state", "GetEditorState")
bind(red.editor, "restore", "RestoreEditorState", "snapshot")
bind(red.editor, "cursor", "GetCursorPosition")
bind(red.editor, "display_column", "GetCursorDisplayColumn")
bind(red.editor, "selection", "GetSelection")
bind(red.editor, "text_width", "GetTextDisplayWidth", "text")
bind(red.editor, "char_index_to_display_column", "CharIndexToDisplayColumn", "x", "y")
bind(red.editor, "display_column_to_char_index", "DisplayColumnToCharIndex", "column", "y")
bind(red.buffers, "text", "GetBufferText", "start_line", "end_line")

function red.storage.set(key, ...)
    assert(type(key) == "string" and select("#", ...) == 1)
    local value = ...
    if queue and queue.project_selection then
        return project.history(queue.project_selection, key, value)
    end
    if project and project.active() then
        return project.store_filter(project.active(), key, value)
    end
    if value == nil then value = null end
    local _, err = call("SetStorage", { key = key, value = value })
    if err then return nil, err end
    return nil
end

function red.storage.get(key)
    local result, err = red.storage.read(key)
    if result then return result.value end
    return nil, err
end

-- Keep diagnostics on the bounded local warning channel. Never serialize
-- extra data (which may contain private paths) into a terminal message.
function red.log(message)
    warning(message)
end

function red.config.read(key, callback)
    if type(key) == "function" then callback, key = key, nil end
    assert(key == nil or type(key) == "string")
    assert(callback == nil or type(callback) == "function")
    return call("GetConfig", { key = key }, callback)
end

function red.config.get(key)
    assert(key == nil or type(key) == "string")
    return call("GetConfig", { key = key }).value
end

function red.configure(key, fn)
    if modal then return end
    if type(key) == "function" then fn, key = key, nil end
    assert(loading and (key == nil or type(key) == "string") and type(fn) == "function" and #config < 128)
    config[#config + 1] = { key, fn }
end

-- Registered reads are due first. Reads requested by activate or state_import
-- follow them. A blocking read inside a callback yields to both groups.
local function configure(begin)
    if begin then
        initializing = {}
        for _, pair in ipairs(config) do
            local fn = pair[2]
            call("GetConfig", { key = pair[1] }, function(reply) fn(red, reply) end)
        end
    else
        local pending = initializing
        initializing = nil
        wrap(function()
            for _, task in ipairs(pending) do queue[#queue + 1] = task end
        end)()
    end
end

function red.lifecycle(name, fn)
    if modal then return end
    assert(loading and type(name) == "string" and type(fn) == "function" and not hooks[name])
    hooks[name] = breadcrumbs and name == "activate" and wrap(fn) or fn
end

function red.test(name, fn)
    assert(loading and type(name) == "string" and type(fn) == "function" and #tests < 128)
    tests[#tests + 1] = { name, fn }
end

function red.tasks.latest(key, fn)
    assert(queue and type(key) == "string" and type(fn) == "function")
    local task = coroutine.running()
    local tag = { key = key }
    tags[task], latest[key] = tag, tag
    return fn(red)
end

function red.buffers.list()
    local info, err = red.editor.info()
    if info then
        return info.buffers
    end
    return nil, err
end

function red.documents.apply(options, callback)
    return call("DocumentApply", options, callback, true)
end

function red.documents.undo(options, callback)
    return call("DocumentUndo", options, callback, true)
end

function red.buffers.open(id)
    local _, err = call("OpenBufferById", { id = id })
    if err then return nil, err end
    return nil
end

function red.editor.open_location(location, direction)
    if project and project.panel and project.panel.capture(location, direction) then return end
    if queue and queue.project_selection then
        assert(not queue.dialog, "picker still open")
        return project.open(queue.project_selection, location, direction)
    end
    -- A sole reference closes the picker from inside the result callback.
    -- Wait for the host to confirm the close before requesting the jump.
    if queue and queue.reference_reply then
        local pending = queue.reference_reply
        assert(not pending.location and direction == nil, "invalid automatic reference")
        pending.location = freeze(location)
        return
    end
    local _, err = call("OpenLocation", { location = location, direction = direction })
    if err then return nil, err end
    return nil
end

function red.editor.set_cursor_position(x, y, jump)
    local _, err = call("SetCursorPosition", { x = x, y = y, jump = jump })
    if err then return nil, err end
    return nil
end

-- Search suppression is a display action. It has no document payload
-- and must also be usable from a synchronous movement listener.
function red.editor.clear_search_highlight()
    local reply = request("ClearSearchHighlight", {})
    assert(reply.ok, reply.error)
    return nil
end

function red.command(spec)
    assert(loading and #commands < 128 and type(spec) == "table")
    if modal and spec.name ~= modal.command then return end
    commands[#commands + 1] = spec
end

local listen, service_handlers = services(red, request, array, call, batch_timer, project)
if install_workspace then
    modal = install_workspace(red, request, array, null, current, git_clock, wait_dialog)
end

function red.on(name, callback)
    assert(type(callback) == "function")
    if modal then
        return modal.listen(name, callback, loading)
    end
    if not loading then return listen(name, callback) end
    if project and project.listen(name, callback) then return end
    assert(#events < 128)
    -- Snapshot reads inside a bar callback use the same deferred
    -- delivery order as the ready listener's configuration reads.
    events[#events + 1] = {name, (breadcrumbs or name == "editor:ready") and wrap(callback) or callback}
end

-- Guest assignments to library fields must not replace the functions
-- used by the private validators (for example math.type on row IDs).
local function guest_library(source)
    local copy = {}
    for k, v in next, source do copy[k] = v end
    return copy
end

local env = {
    assert = assert, error = error, ipairs = ipairs, pairs = pairs, next = next,
    select = select, tonumber = tonumber, tostring = tostring, type = type,
    rawequal = rawequal, rawget = rawget, math = guest_library(math), table = guest_library(table),
    string = guest_library(string), utf8 = guest_library(utf8), _VERSION = _VERSION,
}

return env, red, function()
    loading = false
    if install_tree then
        modal = install_tree(red, events, directory_command, current, request, call, null)
        if modal then
            local selected = {}
            for _, command in ipairs(commands) do
                if command.name == directory_command then selected[#selected + 1] = command end
            end
            commands, events, hooks, config = selected, {}, {}, {}
        end
    end
    if modal then
        assert(modal.event and #commands == 1 and not commands[1].agent and not commands[1].arguments)
    end
    for _, command in ipairs(commands) do
        command.run = wrap(command.run)
    end
    return commands, events, hooks, configure, #config > 0, service_handlers,
        project and project.panel and project.panel.event, modal and modal.panel
end
