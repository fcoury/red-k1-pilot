-- Only the shipped search panel's three-step export and its close event
-- are available. The worker validates the guest projection locally. K1
-- already owns the saved matches, so no path or row comes back to it.
local red, project, freeze, null = ...
local panel = {}
local array_mt = getmetatable(red.array())
local ID, TITLE = "project-search-results", "Project Search Results"
local pending, active, closing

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
        for key in string.gmatch(entry.key, "[^/]+") do
            local chord = string.lower(string.match(key, "^%s*(.-)%s*$"))
            if chord == "ctrl-q" or chord == "c-q" then assert(export, "duplicate export key") end
        end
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
    out.request_id, out.turn, out.index, out.count = d.request_id, event.turn, event.index, #rows
    out.panel_id, out.title, out.side, out.width, out.focus = ID, TITLE, "right", 64, true
    return "ProjectPanel", out
end

function red.ui.close_panel(id)
    assert(closing and id == ID, "unexpected panel close")
    closing = false
end

function panel.close(handle, turn)
    assert(active and active.handle == handle and active.turn == turn, "obsolete panel")
    active = nil
    closing = true
    project.panel_listener()(red, {action="close",panel_id=ID})
    assert(not closing, "missing close")
end

return panel
