-- Loaded once per VM. The script receives only the environment and the
-- red table. Registration closes before callbacks become accessible.
local message, warning, captured, request, array = ...
local commands, events, loading = {}, {}, true
local red = {
    ui = { message = message, warn = warning },
    array = array, documents = {}, editor = {}, buffers = {}, snapshot = {},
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
local function wrap(run)
    return function(...)
        local main = create(run)
        local result, err
        local work = { main }
        queue = work
        local i = 1
        while i <= #work do
            local task = work[i]
            local ok, value, problem
            if i == 1 then
                ok, value, problem = resume(task, ...)
            else
                ok, value, problem = resume(task)
            end
            if not ok then
                queue = nil
                error(value)
            end
            if status(task) == "suspended" then
                work[#work + 1] = task
            elseif task == main then
                result, err = value, problem
            end
            work[i] = false
            i = i + 1
        end
        queue = nil
        return result, err
    end
end

local function call(method, params, callback, document)
    local reply = request(method, params)
    local execute = method == "OpenBufferById" or method == "SetCursorPosition"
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
            if method == "GetEditorInfo" or method == "GetViewportLayout" or method == "EditHistory" then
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
    if callback then
        local payload = value
        if err then
            payload = reply
        end
        queue[#queue + 1] = create(function() callback(payload, id) end)
        return id
    end
    if not execute then
        yield()
    end
    return value, err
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
        return call(method, params, callback, method == "DocumentSnapshot")
    end
end

bind(red.documents, "snapshot", "DocumentSnapshot", "path")
bind(red.documents, "history", "EditHistory", "scope")
bind(red.editor, "info", "GetEditorInfo")
bind(red.editor, "windows", "GetWindows")
bind(red.editor, "viewport", "GetViewportLayout")
bind(red.editor, "state", "GetEditorState")
bind(red.editor, "cursor", "GetCursorPosition")
bind(red.editor, "display_column", "GetCursorDisplayColumn")
bind(red.editor, "selection", "GetSelection")
bind(red.editor, "text_width", "GetTextDisplayWidth", "text")
bind(red.editor, "char_index_to_display_column", "CharIndexToDisplayColumn", "x", "y")
bind(red.editor, "display_column_to_char_index", "DisplayColumnToCharIndex", "column", "y")
bind(red.buffers, "text", "GetBufferText", "start_line", "end_line")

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
    return nil, err
end

function red.editor.set_cursor_position(x, y, jump)
    local _, err = call("SetCursorPosition", { x = x, y = y, jump = jump })
    return nil, err
end

function red.command(spec)
    assert(loading and #commands < 128 and type(spec) == "table")
    commands[#commands + 1] = spec
end

function red.on(name, callback)
    assert(loading and #events < 128 and type(callback) == "function")
    events[#events + 1] = {name, callback}
end

local env = {
    assert = assert, error = error, ipairs = ipairs, pairs = pairs, next = next,
    select = select, tonumber = tonumber, tostring = tostring, type = type,
    rawequal = rawequal, rawget = rawget, math = math, table = table,
    string = string, utf8 = utf8, _VERSION = _VERSION,
    require = function(name)
        assert(name == "red", "only the red host module is available")
        return red
    end,
}

return env, red, function()
    loading = false
    for _, command in ipairs(commands) do
        command.run = wrap(command.run)
    end
    return commands, events
end
