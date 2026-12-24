-- This continuation belongs to one suspended external-filter picker. It
-- keeps callbacks here. K1 owns the scanner, rows and their display lifetime.
local red, request, current, tick, null, access, freeze = ...
local root = access and access.root
local project, listeners = {}, {}
local array_mt = getmetatable(red.array())
local first_match = "workspace_search:first_match"
project.split = access and access.split
project.toggle = access and access.toggle
project.hidden = access and access.hidden
project.ignored = access and access.ignored
project.preview = access and access.preview

local directions = {open_horizontal="horizontal", open_vertical="vertical"}
local split_keys = {open_horizontal="Ctrl-s", open_vertical="Ctrl-v"}

-- A competing binding could intercept a granted shortcut in the original
-- picker. Validate every component before projecting the granted actions.
local reserved = {}
if project.hidden then reserved["alt-h"], reserved["m-h"] = "toggle_hidden", "toggle_hidden" end
if project.ignored then reserved["alt-i"], reserved["m-i"] = "toggle_ignored", "toggle_ignored" end
if project.hidden or project.ignored then reserved.f6 = "reset_filters" end
if project.hidden and project.ignored then
    reserved["c-e"], reserved["control-e"] = "toggle_all", "toggle_all"
end
if project.toggle then reserved["alt-r"] = "toggle_regex" end
if project.preview then reserved["alt-p"], reserved.f4 = "toggle_preview", "toggle_preview" end
if project.split then reserved["c-s"], reserved["c-v"] = "open_horizontal", "open_vertical" end
if access and access.install_panel then reserved["c-q"] = "export" end
local reserved_actions = {}
for _, action in pairs(reserved) do reserved_actions[action] = true end

function project.validate_keys(bindings)
    assert(type(bindings) == "table" and getmetatable(bindings) == array_mt)
    for _, entry in ipairs(bindings) do
        -- Red accepts id as an alias for action. Only projected actions
        -- require the exact canonical entry. Leave unrelated ids alone.
        assert(not reserved_actions[entry.id], "aliased project action")
        for part in string.gmatch(entry.key, "[^/]+") do
            local expected = reserved[access.normalize_chord(part)]
            assert(not expected or entry.action == expected, "conflicting project shortcut")
        end
    end
end

-- Validate before projecting a guest action. Otherwise a malformed
-- binding would look identical to a trusted one on the host.
local function binding(entry, key, label)
    assert(entry.key == key and entry.label == label, "invalid project binding")
    for field in pairs(entry) do
        assert(field == "key" or field == "action" or field == "label", "unknown binding field")
    end
    return {key=key, action=entry.action, label=label}
end

-- Preserve legacy pickers that never registered a preview action. A
-- registered binding must own both aliases, with no competing shortcut.
function project.preview_action(bindings)
    assert(type(bindings) == "table" and getmetatable(bindings) == array_mt)
    local found
    for _, entry in ipairs(bindings) do
        local preview = entry.action == "toggle_preview"
        if preview then
            assert(not found, "duplicate preview binding")
            found = binding(entry, "Alt-p / F4", "Toggle preview")
        end
    end
    return found
end

function project.toggle_action(bindings)
    assert(type(bindings) == "table" and getmetatable(bindings) == array_mt)
    local found
    for _, entry in ipairs(bindings) do
        if entry.action == "toggle_regex" then
            assert(not found, "duplicate regex binding")
            found = binding(entry, "Alt-r", "Toggle regex")
        end
    end
    return assert(found, "missing regex binding")
end

function project.visibility_actions(bindings)
    assert(type(bindings) == "table" and getmetatable(bindings) == array_mt)
    local both = project.hidden and project.ignored
    local visibility, ignore, reset, combined
    for _, entry in ipairs(bindings) do
        if project.hidden and entry.action == "toggle_hidden" then
            assert(not visibility, "duplicate visibility binding")
            visibility = binding(entry, "Alt-h", "Toggle hidden")
        elseif project.ignored and entry.action == "toggle_ignored" then
            assert(not ignore, "duplicate ignored binding")
            ignore = binding(entry, "Alt-i", "Toggle ignored")
        elseif both and entry.action == "toggle_all" then
            assert(not combined, "duplicate combined binding")
            combined = binding(entry, "Ctrl-e", "Toggle hidden and ignored")
        elseif entry.action == "reset_filters" then
            assert(not reset, "duplicate reset binding")
            reset = binding(entry, "F6", "Reset filters")
        end
    end
    assert(reset and (not project.hidden or visibility) and (not project.ignored or ignore),
        "missing project filter binding")
    assert(not both or combined, "missing combined binding")
    return visibility, ignore, reset, combined
end

-- Require the guest's exact badge order and reject sparse or duplicate entries.
function project.read_badges(d, badges)
    assert(type(badges) == "table")
    local literal = rawget(badges, 1) == "literal"
    local count = literal and 1 or 0
    local hidden = rawget(badges, count + 1) == "+hidden"
    assert((not literal or d.toggle) and (not hidden or d.visibility))
    if hidden then count = count + 1 end
    local ignored = rawget(badges, count + 1) == "+ignored"
    if ignored then
        assert(d.ignore, "ignored badge without permission")
        count = count + 1
    end
    for key in next, badges do
        assert(math.type(key) == "integer" and key >= 1 and key <= count, "unsupported project filters")
    end
    return not literal, hidden, ignored
end

-- The action may propose exactly one preference. K1 independently
-- reconstructs the stored value after checking the continuation.
function project.store_filter(d, key, value)
    assert((d.toggle or d.reset) and d.stage == "toggle" and not d.saved and key == "filters")
    local flags = freeze(value)
    assert(type(flags) == "table" and flags.regex == d.regex and flags.hidden == d.hidden
        and flags.ignored == d.ignored and flags.follow == false, "unsupported filter change")
    for k in pairs(flags) do
        assert(k == "regex" or k == "hidden" or k == "ignored" or k == "follow")
    end
    d.saved = true
end

-- ProjectSearch registers other actions too. Only the two authorized
-- shortcuts may be presented, each under its original guest binding.
function project.split_actions(options, actions)
    assert(type(options) == "table" and getmetatable(options) == getmetatable(actions))
    for _, entry in ipairs(options) do
        local name = entry.action
        if directions[name] then
            local expected = #actions == 0 and "open_horizontal" or "open_vertical"
            assert(name == expected, "invalid split order")
            actions[#actions + 1] = binding(entry, split_keys[name], "Open " .. directions[name] .. " split")
        end
    end
    assert(#actions == 2, "missing split bindings")
    return actions
end

function project.listen(name, callback)
    -- Keep panel events private to the generation that owns the panel.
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
    assert((d.stage == "timer" or (d.stage == "toggle" and d.saved))
        and not d.callback and type(callback) == "function")
    assert(spec.pattern == d.query and spec.regex == d.regex and spec.preview == d.shown
        and not spec.follow and spec.generation == nil
        and (d.ignore and spec.ignored == d.ignored or not d.ignore and not spec.ignored)
        and (d.visibility and spec.hidden == d.hidden or not d.visibility and not spec.hidden),
        "unsupported search options")
    d.request_id = d.request_id + 1
    d.request_preview = d.shown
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
    assert(type(items) == "table" and d.expected and not d.count)
    -- Legacy callbacks can attach metadata outside the item sequence.
    -- The preview protocol requires an exact dense projection.
    local count = #d.expected
    if d.preview then
        for index in next, items do
            assert(math.type(index) == "integer" and index >= 1 and index <= count, "extra search item")
        end
    else
        assert(rawlen(items) == count, "wrong item count")
    end
    -- ipairs may stop at a hole even if the reported length looks right.
    for i = 1, count do
        local row = rawget(items, i)
        assert(type(row) == "table" and rawget(row, "id") == d.expected[i], "unexpected search item")
        if d.preview then
            local shown = rawget(row, "preview")
            assert((d.shown and type(shown) == "table") or (not d.shown and shown == null),
                "inconsistent preview visibility")
        end
    end
    d.count = count
end

local function refresh(d, items, callback, ...)
    d.expected, d.count, d.params.status = {}, nil, nil
    d.confirmed_badges = false
    for i, row in ipairs(items) do
        assert(i <= 500 and type(row.id) == "string")
        d.expected[i] = row.id
    end
    callback(...)
    if d.panel then project.panel.matches(d.expected) end
    d.expected = nil
    assert(not (d.toggle or d.preview or d.reset) or d.confirmed_badges, "missing project badges")
    assert(d.count and type(d.params.status) == "string", "missing search update")
end

local event_fields = {
    query={query=true}, timer={timer_id=true},
    panel={request_id=true,turn=true,index=true},
    toggle={query=true,regex=true},
    filter={query=true,action=true,regex=true,hidden=true,ignored=true},
    preview={request_id=true,turn=true,index=true,visible=true},
    first={request_id=true, item=true}, result={request_id=true, result=true},
}

local function validate_result(result, request_preview)
    local fields = {items=true, total=true, generation=true, root=true,
        preview_enabled=true, error=true, truncated=true}
    assert(type(result) == "table" and type(result.items) == "table"
        and getmetatable(result.items) == array_mt
        and math.type(result.total) == "integer" and result.total >= #result.items
        and result.total <= 500 and math.type(result.generation) == "integer"
        and result.generation == 0 and type(result.root) == "string"
        and type(result.error) == "string" and type(result.truncated) == "boolean"
        and type(result.preview_enabled) == "boolean", "invalid search result")
    for k in pairs(result) do assert(fields[k], "unknown result field") end
    if result.error == "" then
        assert(result.preview_enabled == request_preview and (result.truncated or result.total == #result.items))
    else
        assert(result.total == 0 and not result.truncated and not result.preview_enabled)
    end
end

local function change_query(d, event)
    d.stage, d.seq, d.query = "query", event.seq, event.query
    refresh(d, {}, d.query_handler, d.query)
    assert(not d.callback and (d.timer ~= nil) == (#d.query > 0), "search not replaced")
end

local function toggle(d, event, action, out)
    local selected = d.toggle
    local regex, hidden, ignored = d.regex, d.hidden, d.ignored
    if event.kind == "filter" then
        assert(d.reset, "unauthorized project filters")
        if d.visibility and event.action == d.visibility.action then
            selected, hidden = d.visibility, not hidden
        elseif d.ignore and event.action == d.ignore.action then
            selected, ignored = d.ignore, not ignored
        elseif d.combined and event.action == d.combined.action then
            -- The guest derives both flags from the previous hidden state.
            selected, hidden, ignored = d.combined, not hidden, not hidden
        elseif event.action == d.reset.action then
            selected, regex, hidden, ignored = d.reset, true, false, false
        else
            assert(d.toggle and event.action == d.toggle.action)
            regex = not regex
        end
        assert(event.hidden == hidden, "unexpected project visibility")
        if d.ignore then
            assert(event.ignored == ignored, "unexpected ignored filter")
            out.ignored = ignored
        else
            assert(event.ignored == nil, "unauthorized ignored filter")
        end
        out.action, out.hidden = selected.action, hidden
    else
        assert(d.toggle and not d.reset, "unexpected legacy toggle")
        regex = not regex
    end
    assert(action and event.regex == regex, "unexpected project mode")
    -- Input can advance while another response is draining. Bring the
    -- guest up to date before it cancels the old timer or scanner.
    if d.query ~= event.query then change_query(d, event) end
    local previous = d.request_id
    d.stage, d.seq, d.regex, d.hidden, d.saved = "toggle", event.seq, regex, hidden, false
    d.ignored = ignored
    refresh(d, {}, action, {action=selected.action, query=d.query})
    assert(d.saved and not d.timer and d.count == 0, "incomplete filter change")
    if d.query == "" then
        assert(not d.callback and d.request_id == previous)
        d.stage, out.request_id = "query", 0
    else
        assert(d.callback and d.request_id == previous + 1, "missing immediate search")
        d.stage, out.request_id = "started", d.request_id
    end
    out.query, out.regex, out.preview, out.status = d.query, d.regex, d.shown, d.params.status
    return "ProjectToggle", out
end

-- The private item snapshot belongs to this request. Give the guest a
-- copy of the marked item, never the row used later to validate selection.
local function preview(d, event, action, out)
    assert(d.preview and action and event.visible == (not d.shown), "unexpected preview action")
    local rows = d.completed or d.first or {}
    assert(math.type(event.turn) == "integer" and event.turn == d.turn + 1
        and math.type(event.request_id) == "integer" and event.request_id == d.request_id
        and math.type(event.index) == "integer"
        and ((#rows == 0 and event.index == 0) or (event.index >= 1 and event.index <= #rows)),
        "wrong preview turn")
    local timer, callback, status = d.timer, d.callback, d.params.status
    local item = rows[event.index] and freeze(rows[event.index])
    if item then item.preview = d.shown and item.data.preview or null end
    d.turn, d.shown = event.turn, event.visible
    refresh(d, rows, action, {action=d.preview.action, query=d.query, item=item})
    assert(d.params.status == status and d.timer == timer and d.callback == callback
        and d.request_id == event.request_id, "preview changed search")
    out.request_id, out.turn, out.index = d.request_id, d.turn, event.index
    out.visible, out.count, out.status = d.shown, d.count, status
    return "ProjectPreview", out
end

local function update(d, event, action)
    assert(type(event) == "table" and math.type(event.handle) == "integer" and event.handle == d.handle
        and math.type(event.seq) == "integer", "foreign search handle")
    local fields = assert(event_fields[event.kind], "unknown search event")
    for k in pairs(event) do
        assert(k == "kind" or k == "handle" or k == "seq" or fields[k], "unknown search field")
    end
    local out = {handle=d.handle, seq=event.seq}
    if event.kind == "query" or event.kind == "toggle" or event.kind == "filter" then
        assert(event.seq > d.seq and type(event.query) == "string")
        d.completed, d.first = nil, nil
        if event.kind ~= "query" then return toggle(d, event, action, out) end
        change_query(d, event)
        out.query, out.status = d.query, d.params.status
        out.timer_id, out.delay_ms = d.timer, d.timer and 100 or 0
        return "ProjectQuery", out
    end
    assert(event.seq == d.seq, "obsolete search sequence")
    if event.kind == "panel" then
        assert(d.panel and action, "unauthorized panel")
        return project.panel.export(d, event, action, out)
    end
    if event.kind == "preview" then return preview(d, event, action, out) end
    if event.kind == "timer" then
        assert(d.timer and d.timer == event.timer_id and d.stage == "query")
        d.timer, d.stage = nil, "timer"
        tick(event.timer_id)
        assert(d.callback, "missing search request")
        d.stage = "started"
        out.query, out.request_id = d.query, d.request_id
        out.regex, out.preview = d.regex, d.request_preview
        if d.visibility then out.hidden = d.hidden end
        if d.ignore then out.ignored = d.ignored end
        return "ProjectSearch", out
    end
    assert(d.callback and math.type(event.request_id) == "integer"
        and event.request_id == d.request_id, "obsolete search result")
    if event.kind == "first" then
        assert(d.stage == "started" and type(event.item) == "table")
        d.stage = "first"
        if d.preview then d.first = {freeze(event.item)} end
        refresh(d, {event.item}, assert(listeners[first_match]), red,
            {request_id=d.request_id, item=event.item})
    else
        validate_result(event.result, d.request_preview)
        local done = d.callback
        d.stage, d.callback = "complete", nil
        -- The result callback owns its tables and can edit or retain them.
        -- Keep the host's original rows private until the selection callback.
        d.first = nil
        if (root or d.preview or d.panel) and event.result.error == "" then
            d.completed = freeze(event.result.items, true)
        end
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
    assert(not choice.opened and direction == choice.direction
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
    if d.preview then row.preview = d.shown and row.data.preview or null end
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
    if d.panel then project.panel.matches({}) end
    d.seq, d.request_id, d.query, d.turn = 0, 0, "", 0
    d.params.project_search = {handle=d.handle}
    if d.panel then d.params.project_search.panel = d.panel end
    local search = d.params.project_search
    if d.reset then search.reset = d.reset end
    if d.visibility then search.visibility, search.hidden = d.visibility, d.hidden end
    if d.ignore then search.ignore, search.ignored = d.ignore, d.ignored end
    if d.preview then d.params.project_search.preview = d.preview end
    if d.toggle then
        d.params.project_search.toggle = d.toggle
        d.params.project_search.regex = d.regex
    end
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
        method, params = update(d, reply.value, action)
        assert(work.dialog == d, "project picker replaced")
        work.dialog = nil
    end
end

function project.panel_listener()
    return listeners["panel:event:project-search-results"]
end

function project.restore_listener()
    return access.panel_restore and listeners["editor:panes_restore"]
end

return project
