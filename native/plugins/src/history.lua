-- One read-only workspace per command. Only K1 can approve a read or
-- return an input action. No other listeners enter the public catalog.
local red, request, array, null, current, git_clock, finished = ...
local id = git_clock and "git-dashboard" or "agent-history"
local modal = { command = git_clock and "GitDashboard" or "AgentHistory" }

function modal.listen(name, callback, loading)
    if loading then
        if name == "workspace:event:" .. id then
            assert(not modal.event)
            modal.event = callback
        end
        return
    end
    local work = current()
    assert(git_clock and work)
    if name == "process:" and work.reported then return end
    local result = assert(work.status)
    assert(name == "process:" .. result.process_id)
    work.status, work.reported = nil, true
    callback(red, { type = "stdout", process_id = result.process_id, line = result.line })
    callback(red, { type = "exit", process_id = result.process_id, code = result.code })
end

if git_clock then
    local function unavailable()
        return nil, { code = "denied", message = "Read-only status" }
    end
    red.time = { now = git_clock, set_timeout = unavailable, cancel_timeout = unavailable }
    red.log = unavailable
    red.process.spawn = function(spec)
        local work = current()
        assert(work.view and not work.status)
        -- Git asks for a diff before publishing the list. An empty handle
        -- leaves this optional job inactive. Never forward its path.
        if work.reported then
            assert(spec.command == "git" and spec.args[1] == "diff")
            return "", "Diff unavailable"
        end
        local reply = request("SpawnProcess", spec)
        assert(reply.ok and reply.value.code == 0)
        work.status = reply.value
        return work.status.process_id
    end
end

local function text(segments)
    local parts = {}
    for i, part in ipairs(segments) do parts[i] = part.text end
    return table.concat(parts)
end

function red.ui.open_workspace(name, options)
    local work = current()
    assert(name == id and not work.view)
    work.view = { id = id, title = options.title }
end

function red.ui.close_workspace(id)
    local work = current()
    assert(work.view.id == id and work.view.closing)
    work.view = nil
end

local function history(update)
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
    return { header = header, rows = rows, selected = selected, detail = detail, filter = filter }
end

local function status(update)
    local rows, selected = array(), 0
    for i, row in ipairs(update.rows) do
        local left = text(row.segments)
        if row.id:sub(1, 8) == "section:" then left = "▾ " .. left end
        if row.selectable and selected == 0 then selected = i end
        rows[i] = { id = row.id, left = left, right = text(row.right_segments or {}),
                    selectable = row.selectable }
    end
    return { header = text(update.header), rows = rows, selected = selected, detail = array(), filter = "" }
end

function red.ui.update_workspace(name, update)
    local work = current()
    local view = work.view
    assert(view.id == name and not view.closing)
    local params = git_clock and status(update) or history(update)
    params.id, params.title, params.continuation = name, view.title, view.call
    local reply = request("UpdateWorkspace", params)
    assert(reply.ok)
    view.call = reply.call
    local event = reply.value
    if event == null then
        view.closing = true
        modal.event(red, { action = "q" })
        assert(not work.view)
        -- Retire this completed one-shot task before the guest can queue
        -- stats, watches or repository-operation probes after the render.
        if git_clock then return coroutine.yield(finished) end
    elseif event.action == "select" then
        assert(not git_clock and params.rows[event.index])
        modal.event(red, { action = "select", row = update.rows[event.index] })
    else
        assert(not git_clock and event.action == "a")
        modal.event(red, { action = "a" })
    end
end

return modal
