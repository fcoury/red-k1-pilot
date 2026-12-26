-- A file command can present the immediate children of its granted root.
-- The host retains the listing. The command only acknowledges its model.
local red, events, command, current, request, call, null = ...
local panel = { command = command }
for _, pair in ipairs(events) do
    local id = pair[1]:match("^panel:event:(.+)$")
    if id then
        assert(not panel.event, "ambiguous panel")
        panel.panel, panel.event = id, pair[2]
    elseif pair[1] ~= "timeout:callback" and pair[1] ~= "editor:panes_restore" then
        return nil
    end
end
if not panel.event then return nil end

local function unavailable()
    return nil, { code = "denied", message = "Directory snapshot only" }
end

-- No watcher or timer survives the snapshot. Git receives an explicit
-- denial through the regular callback queue, never an empty success.
red.workspace.watch, red.workspace.unwatch = unavailable, unavailable
red.time.set_timeout, red.time.cancel_timeout = unavailable, unavailable
red.log = unavailable
function red.workspace.git_status(path, callback)
    return call("GetGitStatus", {path = path}, callback)
end
function panel.listen(name, _, loading)
    assert(not loading and name:match("^filesystem:changed:%d+$"))
    return unavailable()
end

local function view(id)
    local active = current().tree
    assert(id == panel.panel and active and not active.closed)
    return active
end

function red.ui.create_panel(id, options)
    local work = current()
    assert(not work.tree and not work.dialog and id == panel.panel and options.side == "left")
    local active = { width = options.width }
    work.tree = active
    -- The ordinary dialog scheduler drains list and availability callbacks
    -- before publishing the final tree. Never send loading or stale children.
    work.dialog = { task = coroutine.create(function()
        local model = active.model
        assert(active.focused and model.path == "." and model.truncated == active.truncated)
        assert(#model.entries == #active.entries)
        for i, original in ipairs(active.entries) do
            local entry = model.entries[i]
            assert(entry.name == original[1] and entry.path == original[2] and entry.kind == original[3])
        end
        local reply = request("UpdateTreePanel", {
            id = id, width = active.width, count = #active.entries, truncated = active.truncated,
        })
        assert(reply.ok and reply.value == null)
        active.closing = true
        panel.event(red, {action = "close"})
        assert(active.closed and active.returned)
    end) }
end

function red.ui.update_panel(id, rows)
    local active = view(id)
    assert(not active.entries and type(rows) == "table")
end
function red.ui.focus_panel(id) view(id).focused = true end
function red.ui.set_panel_status(id, _) view(id) end
function red.ui.close_panel(id)
    local active = view(id)
    assert(active.closing)
    active.closed = true
end
function red.ui.focus_editor()
    local active = current().tree
    assert(active.closed)
    active.returned = true
end

function panel.capture(listing)
    local active = view(panel.panel)
    assert(not active.entries and listing.path == "." and listing.error == null)
    -- The guest can mutate its own tables before or after update_directory.
    -- Keep just the ordered tuple of immutable strings until publication.
    active.entries, active.truncated = {}, listing.truncated
    for i, entry in ipairs(listing.entries) do
        active.entries[i] = { entry.name, entry.path, entry.kind }
    end
end

red.tree = {}
function red.tree.update_directory(id, _, children, expanded, selected, clipboard, root, statuses, matches)
    local active = view(id)
    assert(#expanded == 1 and expanded[1] == "." and #selected == 0 and #clipboard == 0
        and root == "" and #statuses == 0 and not matches and #children <= 1)
    active.model = children[1]
end

return panel
