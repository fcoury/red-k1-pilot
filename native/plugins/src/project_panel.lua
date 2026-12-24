-- K1 owns the saved matches. On activation, return only the frozen
-- location after validating the original guest's current-pane proposal.
local red, project, freeze, null, can_open = ...
local panel = {}
local array_mt = getmetatable(red.array())
local ID, TITLE = "project-search-results", "Project Search Results"
local pending, active, closing, activation

local function fields(t, keys)
    assert(type(t) == "table")
    for k in next, t do assert(keys[k], "unknown panel field") end
end

local function sequence(t, count)
    assert(type(t) == "table" and rawlen(t) == count)
    for k in next, t do
        assert(math.type(k) == "integer" and k >= 1 and k <= count, "extra panel element")
    end
end

function panel.binding(bindings)
    assert(type(bindings) == "table" and getmetatable(bindings) == array_mt)
    local found
    for _, entry in ipairs(bindings) do
        local export = entry.action == "export"
        if export then
            fields(entry, {key=true,action=true,label=true})
            assert(not found and entry.key == "Ctrl-q" and entry.label == "Export results")
            found = {key=entry.key,action=entry.action,label=entry.label}
        end
    end
    assert(found and project.panel_listener(), "missing project panel registration")
    return found
end

function red.ui.create_panel(id, config)
    assert(pending and pending.stage == "create" and id == ID)
    fields(config, {side=true,width=true,title=true})
    assert(config.side == "right" and math.type(config.width) == "integer"
        and config.width == 64 and config.title == TITLE, "wrong panel layout")
    pending.stage = "update"
end

local row_keys = {id=true,path=true,expanded=true,kind=true,segments=true,right_segments=true}
local segment_keys = {text=true}

function red.ui.update_panel(id, rows)
    assert(pending and pending.stage == "update" and id == ID)
    sequence(rows, #pending.rows)
    for i, original in ipairs(pending.rows) do
        local location = original.data.location
        local row = rawget(rows, i)
        fields(row, row_keys)
        assert(row.id == original.id and row.path == location.path and row.expanded == null
            and row.kind == "file", "wrong panel row")
        sequence(row.right_segments, 0)
        sequence(row.segments, 1)
        local segment = rawget(row.segments, 1)
        fields(segment, segment_keys)
        local expected = location.path .. ":" .. (location.line + 1) .. ":"
            .. (location.column + 1) .. ": " .. original.detail
        assert(segment.text == expected, "wrong panel text")
    end
    pending.stage = "focus"
end

function red.ui.focus_panel(id)
    assert(pending and pending.stage == "focus" and id == ID)
    pending.stage = "done"
end

function panel.export(d, event, action, out)
    local rows = d.completed or {}
    assert(not pending and (d.stage == "complete" or
        (d.query == "" and not d.timer and not d.callback)), "search still in progress")
    assert(math.type(event.turn) == "integer" and event.turn == (d.panel_turn or 0) + 1
        and math.type(event.request_id) == "integer" and event.request_id == d.request_id
        and math.type(event.index) == "integer" and ((#rows == 0 and event.index == 0)
            or (event.index > 0 and event.index <= #rows)), "wrong panel turn")
    local item = rows[event.index] and freeze(rows[event.index])
    if item then item.preview = d.shown and item.data.preview or null end
    pending = {stage="create",rows=rows}
    action({action=d.panel.action,query=d.query,item=item})
    assert(pending.stage == "done" and not d.timer and not d.callback, "incomplete panel export")
    pending = nil
    d.panel_turn = event.turn
    active = {handle=d.handle,turn=event.turn}
    if can_open then
        -- Retain only IDs and private locations, independent of the picker
        -- and any guest edits to red.state.items.
        active.targets, active.available = {}, {}
        for i, row in ipairs(rows) do
            active.targets[i] = {id=row.id, location=freeze(row.data.location)}
            active.available[row.id] = true
        end
    end
    out.request_id, out.turn, out.index, out.count = d.request_id, event.turn, event.index, #rows
    out.panel_id, out.title, out.side, out.width, out.focus = ID, TITLE, "right", 64, true
    return "ProjectPanel", out
end

function red.ui.close_panel(id)
    assert(closing and id == ID, "unexpected panel close")
    closing = false
end

-- The shipped listener looks up an exported ID in the latest picker.
-- A later search can remove or restore that ID but cannot retarget it.
function panel.matches(ids)
    if not (can_open and active) then return end
    active.available = {}
    for _, id in ipairs(ids) do active.available[id] = true end
end

function panel.capture(location, direction)
    if not activation then return false end
    project.open(activation, location, direction)
    return true
end

local function restored_item(row)
    local id = row.path .. ":" .. row.line .. ":" .. row.column
    local location = {path=row.path, line=row.line, column=row.column, column_encoding="utf8-byte"}
    return {id=id, detail=row.detail, data={location=location}}
end

-- Build separate tables for the callback and update_panel validation.
function panel.read_seed(key, callback)
    if not (pending and pending.seed) then return false end
    assert(pending.stage == "read" and key == "exported_panel" and type(callback) == "function")
    pending.stage = "create"
    callback({value={items={restored_item(pending.seed)}, query="", regex=true, preview=false,
        hidden=false, ignored=false, follow=false, truncated=false}})
    return true
end

local restored = false
local function restore(row)
    local listener = assert(project.restore_listener(), "panel restore denied")
    assert(not restored and not pending and not active and project.panel_listener())
    restored = true
    fields(row, {path=true, line=true, column=true, detail=true})
    assert(type(row.path) == "string" and row.path:sub(1, 1) == "/" and type(row.detail) == "string"
        and math.type(row.line) == "integer" and row.line >= 0
        and math.type(row.column) == "integer" and row.column >= 0 and row.column < #row.detail)
    pending = {seed=row, stage="read", rows={restored_item(row)}}
    listener(red, {panels={{id=ID, visible=true}}})
    assert(pending.stage == "focus", "restore requires create, update and no focus")
    pending = nil
    active = {handle=0,turn=1}
end

function panel.event(handle, turn, index, row_id, seed)
    if seed then return restore(seed) end
    assert(active and active.handle == handle and active.turn == turn, "obsolete panel")
    if index ~= nil then
        assert(can_open and active.targets and math.type(index) == "integer", "panel activation denied")
        local row = active.targets[index]
        assert(row and row.id == row_id, "wrong panel row")
        local choice = {direction="current",location=row.location,opened=false}
        activation = choice
        local ok, _, err = pcall(project.panel_listener(), red,
            {action="activate",panel_id=ID,row={id=row_id}})
        activation = nil
        assert(ok and err == nil, "failed panel activation")
        assert(choice.opened == (active.available[row_id] == true), "unexpected panel activation")
        return choice.opened and choice.location or null
    end
    active = nil
    closing = true
    project.panel_listener()(red, {action="close",panel_id=ID})
    assert(not closing, "missing close")
end

return panel
