-- This continuation belongs to one suspended external-filter picker. It
-- keeps callbacks here. K1 owns the scanner, rows and their display lifetime.
local red, request, current, tick, null, access, freeze = ...
local root = access and access.root
local project, listeners = {}, {}
local first_match = "workspace_search:first_match"
project.split = access and access.split

local directions = {open_horizontal="horizontal", open_vertical="vertical"}
local split_keys = {open_horizontal="Ctrl-s", open_vertical="Ctrl-v"}

-- ProjectSearch registers other actions too. Only the two authorized
-- shortcuts may be presented, each under its original guest binding.
function project.split_actions(options, actions)
    assert(type(options) == "table" and getmetatable(options) == getmetatable(actions))
    for _, entry in ipairs(options) do
        local name = entry.action
        if directions[name] then
            local expected = #actions == 0 and "open_horizontal" or "open_vertical"
            assert(name == expected and entry.key == split_keys[name]
                and entry.label == "Open " .. directions[name] .. " split", "invalid split binding")
            actions[#actions + 1] = {action=name, key=entry.key, label=entry.label}
        else
            assert(entry.key ~= "Ctrl-s" and entry.key ~= "Ctrl-v", "duplicate split key")
        end
    end
    assert(#actions == 2, "missing split bindings")
    return actions
end

function project.listen(name, callback)
    -- The shipped plugin also registers restore and export handlers.
    -- Those topics have no producer in the read-only search grant.
    if name ~= first_match and name ~= "editor:panes_restore"
            and name ~= "panel:event:project-search-results" then return false end
    assert(not listeners[name], "duplicate search listener")
    listeners[name] = callback
    return true
end

function project.active()
    local work = current()
    local d = work and work.dialog
    return d and d.project and d
end

function project.timer(d, cancel, delay)
    if cancel ~= nil then
        assert(d.timer and cancel == d.timer, "obsolete search timer")
        d.timer = nil
        return true
    end
    assert(d.stage == "query" and delay == 100 and not d.timer and #d.query > 0)
    d.timer = "p-" .. d.handle .. "-" .. d.seq
    return d.timer
end

function project.register(spec, callback)
    local d = assert(project.active())
    assert(d.stage == "timer" and not d.callback and type(callback) == "function")
    assert(spec.pattern == d.query and spec.regex == true and spec.preview == true
        and not spec.ignored and not spec.hidden and not spec.follow and spec.generation == nil,
        "unsupported search options")
    d.request_id = d.request_id + 1
    d.callback = callback
    return d.request_id
end

function project.cancel(id)
    local d = assert(project.active())
    assert(d.callback and d.request_id == id, "obsolete search")
    d.callback = nil
end

-- The guest may acknowledge only the host's rows, in the same order.
-- No display text or path supplied by a guest crosses back into the editor.
function project.items(d, items)
    assert(type(items) == "table" and d.expected and #items == #d.expected and not d.count)
    for i, row in ipairs(items) do
        assert(row.id == d.expected[i], "unexpected search item")
    end
    d.count = #items
end

local function refresh(d, items, callback, ...)
    d.expected, d.count, d.params.status = {}, nil, nil
    for i, row in ipairs(items) do
        assert(i <= 500 and type(row.id) == "string")
        d.expected[i] = row.id
    end
    callback(...)
    d.expected = nil
    assert(d.count and type(d.params.status) == "string", "missing search update")
end

local event_fields = {
    query={query=true}, timer={timer_id=true},
    first={request_id=true, item=true}, result={request_id=true, result=true},
}

local function validate_result(result)
    local fields = {items=true, total=true, generation=true, root=true,
        preview_enabled=true, error=true, truncated=true}
    assert(type(result) == "table" and type(result.items) == "table"
        and getmetatable(result.items) == getmetatable(red.array())
        and math.type(result.total) == "integer" and result.total >= #result.items
        and result.total <= 500 and math.type(result.generation) == "integer"
        and result.generation == 0 and type(result.root) == "string"
        and type(result.error) == "string" and type(result.truncated) == "boolean"
        and type(result.preview_enabled) == "boolean", "invalid search result")
    for k in pairs(result) do assert(fields[k], "unknown result field") end
    if result.error == "" then
        assert(result.preview_enabled and (result.truncated or result.total == #result.items))
    else
        assert(result.total == 0 and not result.truncated and not result.preview_enabled)
    end
end

local function update(d, event)
    assert(type(event) == "table" and math.type(event.handle) == "integer" and event.handle == d.handle
        and math.type(event.seq) == "integer", "foreign search handle")
    local fields = assert(event_fields[event.kind], "unknown search event")
    for k in pairs(event) do
        assert(k == "kind" or k == "handle" or k == "seq" or fields[k], "unknown search field")
    end
    local out = {handle=d.handle, seq=event.seq}
    if event.kind == "query" then
        assert(event.seq > d.seq and type(event.query) == "string")
        d.completed = nil
        d.stage, d.seq, d.query = "query", event.seq, event.query
        refresh(d, {}, d.query_handler, d.query)
        assert(not d.callback and (d.timer ~= nil) == (#d.query > 0), "search not replaced")
        out.query, out.status = d.query, d.params.status
        out.timer_id, out.delay_ms = d.timer, d.timer and 100 or 0
        return "ProjectQuery", out
    end
    assert(event.seq == d.seq, "obsolete search sequence")
    if event.kind == "timer" then
        assert(d.timer and d.timer == event.timer_id and d.stage == "query")
        d.timer, d.stage = nil, "timer"
        tick(event.timer_id)
        assert(d.callback, "missing search request")
        d.stage = "started"
        out.query, out.request_id = d.query, d.request_id
        out.regex, out.preview = true, true
        return "ProjectSearch", out
    end
    assert(d.callback and math.type(event.request_id) == "integer"
        and event.request_id == d.request_id, "obsolete search result")
    if event.kind == "first" then
        assert(d.stage == "started" and type(event.item) == "table")
        d.stage = "first"
        refresh(d, {event.item}, assert(listeners[first_match]), red,
            {request_id=d.request_id, item=event.item})
    else
        validate_result(event.result)
        local done = d.callback
        d.stage, d.callback = "complete", nil
        -- The result callback owns its tables and can edit or retain them.
        -- Keep the host's original rows private until the selection callback.
        if root and event.result.error == "" then d.completed = freeze(event.result.items, true) end
        refresh(d, event.result.items, done, event.result, d.request_id)
    end
    out.request_id, out.status, out.count = d.request_id, d.params.status, d.count
    return "ProjectUpdate", out
end

-- Only the submitted query can become history. The host reconstructs
-- the bounded list in its own storage after rechecking the selected file.
function project.history(choice, key, value)
    assert(current().dialog and not choice.opened and choice.query ~= ""
        and not choice.history_query and key == "history_by_cwd"
        and type(value) == "table" and type(value[root]) == "table"
        and value[root][1] == choice.query, "invalid project history")
    choice.history_query = choice.query
end

function project.open(choice, location, direction)
    assert(not current().dialog and not choice.opened and direction == choice.direction
        and type(location) == "table" and math.type(location.line) == "integer"
        and math.type(location.column) == "integer", "invalid project location")
    for key in pairs(location) do assert(choice.location[key] ~= nil) end
    for key, value in pairs(choice.location) do assert(location[key] == value) end
    choice.opened = true
end

local selection_fields = {kind=true, handle=true, seq=true, request_id=true, index=true, row_id=true,
    action=project.split}

local function select_row(work, d, event, selected, action)
    assert(root and d.completed and d.stage == "complete" and selected, "selection unavailable")
    for key in pairs(event) do assert(selection_fields[key], "unexpected selection field") end
    for _, key in ipairs({"handle", "seq", "request_id", "index"}) do
        assert(math.type(event[key]) == "integer")
    end
    assert(event.handle == d.handle and event.seq == d.seq and event.request_id == d.request_id)
    local row = assert(d.completed[event.index])
    assert(row.id == event.row_id and type(row.id) == "string", "wrong project row")
    local loc = row.data.location
    assert(loc.column_encoding == "utf8-byte" and type(loc.path) == "string"
        and math.type(loc.line) == "integer" and math.type(loc.column) == "integer")
    local direction = "current"
    if event.action ~= nil then
        direction = assert(directions[event.action], "unsupported project action")
        assert(project.split and d.params.actions and action, "unauthorized project split")
    end
    local choice = { direction=direction, query=red.text.trim(d.query), location={
        path=loc.path, line=loc.line, column=loc.column, column_encoding=loc.column_encoding,
    }}
    work.project_selection = choice
    if direction == "current" then
        selected(row)
    else
        action({action=event.action, item=row, query=d.query})
    end
    work.project_selection = nil
    assert(choice.opened and not work.dialog and (choice.query == "" or choice.history_query))
    request("ProjectOpen", {
        handle=d.handle, seq=d.seq, request_id=d.request_id, index=event.index, row_id=event.row_id,
        location=choice.location, direction=direction, history_query=choice.history_query or null,
    })
end

function project.answer(work, d, cancelled, selected, action)
    assert(d.query_handler and cancelled)
    d.seq, d.request_id = 0, 0
    d.params.project_search = {handle=d.handle}
    local method, params = d.method, d.params
    while true do
        local reply = request(method, params)
        assert(reply.ok, reply.error)
        work.dialog = d
        if type(reply.value) == "table" and reply.value.kind == "select" then
            return select_row(work, d, reply.value, selected, action)
        end
        if reply.value == null then
            cancelled({})
            assert(not d.callback and not d.timer, "uncancelled project search")
            work.dialog = nil
            return
        end
        method, params = update(d, reply.value)
        assert(work.dialog == d, "project picker replaced")
        work.dialog = nil
    end
end

return project
