-- The editor owns input and focus. Only display fields leave this VM. Each
-- answer names an original row, even after filtering or with duplicate labels.
local ui, request, array, null, freeze, current, wait_dialog, tick, workspace, project = ...
local search = workspace(request, current, tick, array, null)
local create = coroutine.create
local next_handle = 0

local function string_arg(value)
    assert(type(value) == "string", "expected text")
    return value
end

local function fields(value, allowed)
    assert(type(value) == "table")
    for key in pairs(value) do
        assert(allowed[key], "unsupported dialog option")
    end
    return value
end

local function answer(method, params)
    local reply = request(method, params)
    assert(reply.ok, reply.error)
    local value = reply.value
    if value == null then return end
    if method == "OpenPicker" then
        if type(value) == "table" then
            fields(value, {action=true,index=true,query=true})
            assert(value.index == null or (math.type(value.index) == "integer" and params.items[value.index]))
            string_arg(value.query)
            for _, binding in ipairs(params.actions or {}) do
                if binding.action == value.action then return value, reply.call end
            end
            error("unregistered picker action")
        end
        assert(math.type(value) == "integer" and params.items[value])
    elseif method == "OpenConfirm" or method == "OpenThemeBrowser" then
        assert(value == true)
    else
        string_arg(value)
    end
    return value
end

local function prompt(method, params)
    local work = assert(current(), "dialog requires a command")
    -- Replacing a pending dialog releases its continuation silently. The
    -- user can only submit or cancel the last opening in this turn.
    work.dialog = { task = coroutine.running() }
    coroutine.yield(wait_dialog)
    return answer(method, params)
end

local function picker(title, options)
    fields(options, { initial_query=true, initial_selection=true, status=true, placeholder=true,
                      item_layout=true, actions=true, busy=true })
    assert(options.busy == nil or type(options.busy) == "boolean")
    assert(options.item_layout == nil or options.item_layout == "label_first")
    local actions
    if options.actions ~= nil then
        local bindings = freeze(options.actions)
        assert(type(bindings) == "table" and getmetatable(bindings) == getmetatable(array()),
               "expected a sequence of picker actions")
        actions = array()
        for i, binding in ipairs(bindings) do
            fields(binding, { action=true, key=true, label=true })
            actions[i] = {
                action = string_arg(binding.action), key = string_arg(binding.key),
                label = string_arg(binding.label),
            }
        end
    end
    return {
        title = string_arg(title), busy = options.busy,
        actions = actions, item_layout = options.item_layout,
        query = string_arg(options.initial_query or ""),
        selection = string_arg(options.initial_selection or ""),
        selection_set = options.initial_selection == "" or nil,
        placeholder = string_arg(options.placeholder or ""),
        status = string_arg(options.status or ""),
        items = array(),
    }
end

function ui.pick(items, options)
    options = fields(options or {}, { title=true, label=true })
    local params = picker(options.title or "Choose", {})
    for i, value in ipairs(items) do
        local label = value
        if type(value) == "table" then label = value[options.label or "label"] end
        params.items[i] = { id = tostring(i), label = string_arg(label), detail = "" }
    end
    local index = prompt("OpenPicker", params)
    if index then return items[index] end
    return nil, nil
end

function ui.input(options)
    return prompt("OpenInput", {
        title = string_arg(options.title), initial = string_arg(options.initial or ""),
    })
end

local function confirmation(title, message, options)
    fields(options, { accept_label=true, cancel_label=true })
    return {
        title = string_arg(title), message = string_arg(message),
        accept = string_arg(options.accept_label or "Accept"),
        cancel = string_arg(options.cancel_label or "Cancel"),
    }
end

function ui.confirm(options)
    return prompt("OpenConfirm", confirmation(options.title, options.message, {})) == true
end

function ui.theme_browser()
    local work = assert(current(), "theme browser requires a command")
    next_handle = next_handle + 1
    work.dialog = { handle = next_handle, method = "OpenThemeBrowser",
                    task = create(function() answer("OpenThemeBrowser", {}) end) }
    return next_handle
end

-- The host schedules a zero-delay continuation only for a large outline.
-- Every reply either ends this picker or authorizes exactly one more
-- chunk on the same call. Keep earlier private rows for selection.
local function batch_timer(cancel, delay)
    local work = current()
    if work and work.dialog and work.dialog.project then
        return project.timer(work.dialog, cancel, delay)
    end
    if work and work.dialog and (work.dialog.query_handler or work.dialog.references) then
        return search.timer(work.dialog, cancel, delay)
    end
    if cancel ~= nil then
        if work and work.cancel_tick == cancel then
            work.cancel_tick = nil
            return true
        end
        return false
    end
    if delay ~= 0 then return end
    local d = work and work.outline and work.dialog
    if not d or d.method ~= "OpenPicker" or not d.rows then return end
    if not d.batch and #d.rows > 0 then return end
    assert(not d.timer and #d.rows < work.outline, "unexpected picker timer")
    d.batch = (d.batch or 0) + 1
    d.timer = "s-" .. d.handle .. "-" .. d.batch
    return d.timer
end

local function batch_answer(work, d)
    local params = d.params
    -- The host retains only the prefix. Red's initial count describes
    -- the original result before the plugin slices its first 4096 entries.
    if work.total > work.outline and params.status == "Loading 0/" .. work.outline .. " symbols" then
        params.status = "Loading 0/" .. work.total .. " symbols"
    end
    params.batch = { handle = d.handle, timer_id = d.timer }
    local reply = request("OpenPicker", params)
    while reply.ok and type(reply.value) == "table" do
        local grant = fields(reply.value, { handle=true, offset=true, timer_id=true })
        local offset = #d.rows
        assert(d.timer and grant.handle == d.handle and grant.timer_id == d.timer
               and grant.offset == offset and offset < work.outline, "invalid picker tick")
        local timer = d.timer
        d.timer, d.chunk = nil, nil
        work.dialog = d
        tick(timer)
        assert(work.dialog == d and d.chunk, "missing picker update")
        work.dialog = nil
        assert((d.timer ~= nil) == (#d.rows < work.outline), "invalid picker continuation")
        reply = request("UpdatePickerItems", {
            handle = d.handle, offset = offset, timer_id = timer, items = d.chunk,
            status = params.status, next_timer_id = d.timer,
        })
    end
    work.cancel_tick = d.timer
    work.outline, work.total = nil, nil
    assert(reply.ok, reply.error)
    if reply.value == null then return end
    assert(math.type(reply.value) == "integer" and d.rows[reply.value], "invalid picker selection")
    return reply.value
end

-- A callback-style opening returns a handle immediately. Its queued task owns
-- the copied rows and handlers until dismissal. Dropping the command queue
-- also drops all of its staged handles, including on command failure.
local function schedule(dialog, handlers, picker)
    local success = picker and "selected" or "submitted"
    fields(handlers, { [success]=true, cancelled=true, action=dialog.method == "OpenPicker",
                       query=dialog.method == "OpenPicker" })
    if handlers.query ~= nil then
        assert(type(handlers.query) == "function" and (dialog.project or dialog.params.busy == true))
        dialog.query_handler = handlers.query
    end
    local submit, cancel = handlers[success], handlers.cancelled
    local action = handlers.action
    assert(action == nil or type(action) == "function")
    assert(submit == nil or type(submit) == "function")
    assert(cancel == nil or type(cancel) == "function")
    assert(submit or cancel or action, "expected a dialog callback")
    local work = assert(current(), "dialog requires a command")
    next_handle = next_handle + 1
    local handle = next_handle
    dialog.handle = handle
    work.dialog = dialog
    local function deliver()
        local value, call
        if dialog.project then
            return project.answer(work, dialog, cancel, submit, action)
        elseif dialog.query_handler or dialog.references then
            local finished
            value, finished = search.answer(work, dialog)
            if finished then return end
        elseif dialog.batch then
            value = batch_answer(work, dialog)
        else
            value, call = answer(dialog.method, dialog.params)
        end
        if value == nil then
            if cancel then cancel({}) end
        elseif dialog.method == "OpenPicker" and type(value) == "table" then
            -- Red serializes each event independently. Edits to the event
            -- must not alter the stored row or any later selection.
            local item = value.index == null and null or freeze(dialog.rows[value.index])
            dialog.params.continuation = call
            dialog.params.query = value.query
            dialog.params.selection = item ~= null and item.id or ""
            dialog.params.selection_set = item ~= null and item.id == "" or nil
            -- Queue a fresh continuation before invoking Lua. A close or
            -- replacement in the handler cancels it, even across a yield.
            dialog.task = create(deliver)
            work.dialog = dialog
            if action then action({action=value.action, query=value.query, item=item}) end
        elseif submit then
            if dialog.method == "OpenPicker" then
                value = assert(dialog.rows[value])
            elseif dialog.method == "OpenConfirm" then
                value = { id = "accept", label = "Accept", kind = "Proceed", data = null }
            end
            submit(value)
        end
    end
    dialog.task = create(deliver)
    return handle
end

local function set_items(dialog, items)
    local offset
    if dialog.query_handler or dialog.references then
        offset = #dialog.rows
        assert(not dialog.chunk and #items >= offset and #items <= offset + 64, "invalid workspace chunk")
        items = table.move(items, offset + 1, #items, 1, array())
    elseif dialog.batch then
        offset = #dialog.rows
        assert(not dialog.chunk and #items == math.min(offset + 64, current().outline),
               "invalid picker update size")
        items = table.move(items, offset + 1, #items, 1, array())
    end
    local rows = freeze(items, true)
    local display = array()
    for i, row in ipairs(rows) do
        fields(row, { id=true, label=true, detail=true, annotation=true, kind=true, data=true, preview=true, icon=true })
        if row.preview ~= nil then
            local preview = fields(row.preview, { path=true, line=true, column=true })
            string_arg(preview.path)
            assert(math.type(preview.line) == "integer" and math.type(preview.column) == "integer")
        end
        if row.data == nil then row.data = null end
        -- Only tree identity and display hints cross the boundary.
        -- Navigation uses the original selection retained in this VM.
        local symbol
        if dialog.references then
            symbol = { id = string_arg(row.id), kind = string_arg(row.kind) }
        elseif type(row.data) == "table" and (row.data.tree == true or dialog.query_handler)
            and type(row.data.symbol) == "table" then
            local node = row.data.symbol
            symbol = { id = string_arg(node.id), kind = string_arg(row.kind) }
            if node.parent_id ~= nil and node.parent_id ~= null then
                symbol.parent_id = string_arg(node.parent_id)
            end
        end
        if symbol and row.icon ~= nil and row.icon ~= null then symbol.icon = string_arg(row.icon) end
        local path = type(row.data) == "table" and row.data.search_path
        if type(path) ~= "string" then
            path = row.kind == "FilePath" and row.id or nil
        end
        display[i] = {
            id = string_arg(row.id), label = string_arg(row.label),
            detail = string_arg(row.detail or ""),
            annotation = row.annotation ~= null and row.annotation and string_arg(row.annotation) or nil,
            symbol = symbol,
            search_path = path,
            preview = row.preview,
        }
    end
    if offset then
        table.move(rows, 1, #rows, offset + 1, dialog.rows)
        dialog.chunk = display
    else
        dialog.rows, dialog.params.items = rows, display
    end
end

function ui.open_picker(title, items, options, handlers)
    if project and options and options.external_filter then
        fields(options, {external_filter=true, placeholder=true, status=true, actions=true, badges=true})
        assert(options.external_filter == true and #items == 0)
        local params = picker(title, {placeholder=options.placeholder, status=options.status})
        local d = { method="OpenPicker", params=params, project=true, regex=true, shown=true }
        if project.split or project.toggle or project.hidden or project.ignored or project.panel
            or (project.preview and options.actions) then
            local bindings = freeze(options.actions)
            project.validate_keys(bindings)
            if project.split then params.actions = project.split_actions(bindings, array()) end
            if project.toggle then d.toggle = project.toggle_action(bindings) end
            if project.hidden or project.ignored then
                d.visibility, d.ignore, d.reset, d.combined = project.visibility_actions(bindings)
            end
            if project.preview then d.preview = project.preview_action(bindings) end
            if project.panel then d.panel = project.panel.binding(bindings) end
            if project.split or d.toggle or d.reset or d.preview or d.panel then
                assert(type(handlers.action) == "function", "missing project action handler")
            end
        end
        d.regex, d.hidden, d.ignored = project.read_badges(d, options.badges)
        return schedule(d, handlers, true)
    end
    local d = { method = "OpenPicker", params = picker(title, options) }
    set_items(d, items)
    return schedule(d, handlers, true)
end

function ui.open_confirm(title, message, handlers, options)
    local params = freeze(confirmation(title, message, options or {}))
    return schedule({ method = "OpenConfirm", params = params }, handlers, true)
end

function ui.open_input(title, initial, handlers)
    local params = freeze({ title = string_arg(title), initial = string_arg(initial) })
    return schedule({ method = "OpenInput", params = params }, handlers, false)
end

function ui.open_composer(title, initial, history, handlers)
    local entries = array()
    for i, text in ipairs(history) do entries[i] = string_arg(text) end
    local params = freeze({title = string_arg(title), initial = string_arg(initial), history = entries})
    return schedule({ method = "OpenComposer", params = params }, handlers, false)
end

local function pending(id)
    local work = assert(current())
    local dialog = work.dialog
    assert(dialog and dialog.handle == id and dialog.method == "OpenPicker", "inactive picker")
    return dialog
end

function ui.close_picker(id)
    -- Closing a retired handle is harmless. The caller may be cleaning
    -- up after a failed request. Never dismiss a newer picker by mistake.
    local work = assert(current())
    local dialog = work.dialog
    if dialog and dialog.handle == id and dialog.method == "OpenPicker" then
        work.dialog = nil
    end
end

function ui.update_picker_items(id, items)
    local d = pending(id)
    if d.project then return project.items(d, items) end
    set_items(d, items)
end
if project then
    function ui.update_picker_badges(id, badges)
        local d = pending(id)
        local regex, hidden, ignored = project.read_badges(d, badges)
        assert(d.project and regex == d.regex and hidden == d.hidden and ignored == d.ignored
            and (not d.reset or not d.confirmed_badges), "wrong project mode")
        d.confirmed_badges = true
    end
end
function ui.update_picker_query(id, text) pending(id).params.query = string_arg(text) end
function ui.update_picker_status(id, text) pending(id).params.status = string_arg(text) end
function ui.update_picker_busy(id, busy)
    local d = pending(id)
    assert((d.query_handler or d.references) and type(busy) == "boolean")
    d.params.busy = busy
end
function ui.update_picker_selection(id, key)
    local params = pending(id).params
    params.selection = string_arg(key)
    params.selection_set = key == "" or nil
end

function ui.picker(spec)
    fields(spec, { title=true, items=true, options=true, selected=true, cancelled=true, action=true })
    local id = ui.open_picker(spec.title, spec.items, spec.options or {}, {
        selected = spec.selected, cancelled = spec.cancelled, action = spec.action,
    })
    return {
        close = function() ui.close_picker(id) end,
        items = function(_, items) ui.update_picker_items(id, items) end,
        status = function(_, text) ui.update_picker_status(id, text) end,
        select = function(_, key) ui.update_picker_selection(id, key) end,
    }
end

return batch_timer, search.register, search.references
