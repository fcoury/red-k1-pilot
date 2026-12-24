-- Only the history command installs this adapter. The guest keeps the row
-- data, chooses the diff and handles selection. K1 owns input and lifetime.
local red, request, array, null, current = ...
local history = {}

function history.listen(name, callback)
    if name == "workspace:event:agent-history" then
        assert(not history.event)
        history.event = callback
    end
end

local function text(segments)
    local parts = {}
    for i, part in ipairs(segments) do parts[i] = part.text end
    return table.concat(parts)
end

function red.ui.open_workspace(id, options)
    local work = current()
    assert(id == "agent-history" and not work.view)
    work.view = { id = id, title = options.title }
end

function red.ui.close_workspace(id)
    local work = current()
    assert(work.view.id == id and work.view.closing)
    work.view = nil
end

function red.ui.update_workspace(id, update)
    local work = current()
    local view = work.view
    assert(view.id == id and not view.closing)
    local rows, detail = array(), array()
    local header, selected = text(update.header), 0
    for i, row in ipairs(update.rows) do
        if row.selectable then
            assert(i == #rows + 1)
            rows[i] = { id = row.id, left = text(row.segments), right = text(row.right_segments) }
            if row.data.document == update.detail_document then selected = i end
        else
            header = header .. " · " .. text(row.segments)
        end
    end
    if update.detail_document ~= null then
        for i, line in ipairs(update.detail_document.lines) do
            local number = line.kind == "removed" and line.old_line or line.new_line
            detail[i] = { kind = line.kind, text = line.text, line = number ~= null and number or 0 }
        end
    else
        -- Only the empty-state title applies to a read-only viewer.
        detail[1] = { kind = "text", text = text(update.detail[1]), line = 0 }
    end
    local filter
    for _, action in ipairs(update.actions) do
        if action.hint.id == "a" then filter = action.hint.label end
    end
    local reply = request("UpdateWorkspace", {
        id = id, title = view.title, header = header, rows = rows, selected = selected,
        detail = detail, filter = filter, continuation = view.call,
    })
    assert(reply.ok)
    view.call = reply.call
    local event = reply.value
    if event == null then
        view.closing = true
        history.event(red, { action = "q" })
        assert(not work.view)
    elseif event.action == "select" then
        assert(rows[event.index])
        history.event(red, { action = "select", row = update.rows[event.index] })
    else
        assert(event.action == "a")
        history.event(red, { action = "a" })
    end
end

return history
