-- Loaded once per VM. The script receives only the environment and the
-- red table. Registration closes before callbacks become accessible.
local message, warning, info, request, array = ...
local commands, events, loading = {}, {}, true
local red = { ui = { message = message, warn = warning }, snapshot = { info = info } }
red.array = array
red.documents = {}

local function document(method, params)
    local reply = request(method, params)
    if reply.ok then
        return reply
    end
    return nil, {
        message = reply.error,
        code = reply.code or "host_error",
        result = reply,
    }
end

function red.documents.snapshot(path)
    return document("DocumentSnapshot", { path = path })
end

function red.documents.apply(options)
    return document("DocumentApply", options)
end

function red.documents.undo(options)
    return document("DocumentUndo", options)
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
    return commands, events
end
