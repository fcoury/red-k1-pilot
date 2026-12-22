-- The editor owns input and focus. Only display fields leave this VM. Each
-- answer names an original row, even after filtering or with duplicate labels.
local ui, request, array, null, freeze, current = ...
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

local function prompt(method, params)
    local reply = request(method, params)
    assert(reply.ok, reply.error)
    local value = reply.value
    if value == null then return nil end
    if method == "OpenPicker" then
        assert(math.type(value) == "integer" and params.items[value])
    elseif method == "OpenConfirm" then
        assert(value == true)
    else
        string_arg(value)
    end
    return value
end

local function picker(title, options)
    fields(options, { initial_query=true, initial_selection=true, status=true, placeholder=true })
    return {
        title = string_arg(title),
        query = string_arg(options.initial_query or ""),
        selection = string_arg(options.initial_selection or ""),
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
    return nil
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

-- A callback-style opening returns a handle immediately. Its queued task owns
-- the copied rows and handlers until dismissal. Dropping the command queue
-- also drops all of its staged handles, including on command failure.
local function schedule(dialog, handlers, picker)
    local success = picker and "selected" or "submitted"
    fields(handlers, { [success]=true, cancelled=true })
    local submit, cancel = handlers[success], handlers.cancelled
    assert(submit == nil or type(submit) == "function")
    assert(cancel == nil or type(cancel) == "function")
    assert(submit or cancel, "expected a dialog callback")
    local work = assert(current(), "dialog requires a command")
    work.dialogs = work.dialogs or {}
    next_handle = next_handle + 1
    local handle = next_handle
    work.dialogs[handle] = dialog
    work[#work + 1] = create(function()
        if not work.dialogs[handle] then return end
        work.dialogs[handle] = nil
        local value = prompt(dialog.method, dialog.params)
        if value == nil then
            if cancel then cancel({}) end
        elseif submit then
            if dialog.method == "OpenPicker" then
                value = assert(dialog.rows[value])
            elseif dialog.method == "OpenConfirm" then
                value = { id = "accept", label = "Accept", kind = "Proceed", data = null }
            end
            submit(value)
        end
    end)
    return handle
end

local function set_items(dialog, items)
    local rows = freeze(items)
    local display = array()
    for i, row in ipairs(rows) do
        fields(row, { id=true, label=true, detail=true, annotation=true, kind=true, data=true })
        if row.data == nil then row.data = null end
        display[i] = {
            id = string_arg(row.id), label = string_arg(row.label),
            detail = string_arg(row.detail or row.annotation or ""),
        }
    end
    dialog.rows, dialog.params.items = rows, display
end

function ui.open_picker(title, items, options, handlers)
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
    local dialog = work.dialogs and work.dialogs[id]
    assert(dialog and dialog.method == "OpenPicker", "inactive picker")
    return dialog
end

function ui.close_picker(id)
    pending(id)
    current().dialogs[id] = nil
end

function ui.update_picker_items(id, items) set_items(pending(id), items) end
function ui.update_picker_query(id, text) pending(id).params.query = string_arg(text) end
function ui.update_picker_status(id, text) pending(id).params.status = string_arg(text) end
function ui.update_picker_selection(id, key) pending(id).params.selection = string_arg(key) end

function ui.picker(spec)
    fields(spec, { title=true, items=true, options=true, selected=true, cancelled=true })
    local id = ui.open_picker(spec.title, spec.items, spec.options or {}, {
        selected = spec.selected, cancelled = spec.cancelled,
    })
    return {
        close = function() ui.close_picker(id) end,
        items = function(_, items) ui.update_picker_items(id, items) end,
        status = function(_, text) ui.update_picker_status(id, text) end,
        select = function(_, key) ui.update_picker_selection(id, key) end,
    }
end
