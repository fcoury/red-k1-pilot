-- One suspended symbol or reference picker owns its callbacks. The host
-- supplies fresh query text, clock ticks and validated replies in order.
local request, current, tick, array, null = ...
local search = {}

local function timer_id(d, batch)
    if batch then return "b-" .. d.handle .. "-" .. d.seq .. "-" .. batch end
    return "w-" .. d.handle .. "-" .. d.seq
end

function search.timer(d, cancel, delay)
    if cancel ~= nil then
        if cancel ~= d.timer then return false end
        d.timer = nil
        return true
    end
    assert(not d.timer, "workspace timer already pending")
    if delay == 100 then
        assert(d.stage == "query")
        d.timer = timer_id(d)
    else
        assert(delay == 0 and d.stage == "result" and d.remaining > 0)
        d.batch_number = d.batch_number + 1
        d.timer = timer_id(d, d.batch_number)
    end
    return d.timer
end

function search.register(query, callback)
    local work = assert(current(), "workspace search requires a command")
    local d = work.dialog
    assert(d and d.query_handler and type(callback) == "function"
        and query == (d.query or "") and not d.callback, "invalid workspace request")
    d.request_id = (d.request_id or 0) + 1
    d.callback = callback
    return d.request_id
end

function search.references(callback, include_declaration)
    local work = assert(current(), "references require a command")
    local d = work.dialog
    assert(d and d.method == "OpenPicker" and d.params.busy and not d.query_handler
        and not d.callback and not d.batch and type(callback) == "function"
        and (include_declaration == nil or include_declaration == true), "invalid reference request")
    d.references, d.callback, d.request_id = true, callback, 1
    return d.request_id
end

local function changed(d, event)
    assert(math.type(event.seq) == "integer" and event.seq > d.seq and type(event.query) == "string")
    -- The previous result might have crossed a keystroke and been
    -- discarded before paint. Retain the rows the host actually showed.
    if event.displayed_id == 0 then
        d.rows, d.rows_id = array(), nil
    elseif event.displayed_id ~= nil and event.displayed_id ~= d.rows_id then
        assert(event.displayed_id == d.previous_id and d.previous, "unknown workspace view")
        d.rows, d.rows_id = d.previous, d.previous_id
    end
    d.previous, d.previous_id = nil, nil
    d.seq, d.query, d.stage = event.seq, event.query, "query"
    d.callback = nil
    d.query_handler(event.query)
    assert(d.timer == timer_id(d), "missing query timer")
    return "WorkspaceQuery", { handle=d.handle, seq=d.seq, query=d.query, delay_ms=100, timer_id=d.timer }
end

local function fetched(work, d, event)
    assert(event.request_id == d.request_id and d.callback and type(event.result) == "table")
    local result = event.result
    local callback = d.callback
    d.callback = nil
    local key = d.references and "references" or "symbols"
    d.remaining = result.ok and #result[key] or 0
    assert(d.remaining <= 4096 and (not result.ok or (math.type(result.total) == "integer"
        and result.total >= d.remaining)), "invalid workspace total")
    d.stage, d.batch_number = "result", 0
    d.rows = array()
    d.chunk = nil
    if d.references then work.reference_reply = d end
    callback(result, d.request_id)
    work.reference_reply = nil
    if not d.references and result.ok and result.total > d.remaining and d.remaining > 64 then
        d.params.status = "Loading 0/" .. result.total .. " symbols"
    end
    if d.remaining > 64 or (d.references and result.ok and result.total > d.remaining) then
        assert(d.timer and not d.chunk, "invalid workspace loading state")
    else
        d.remaining = 0
    end
end

local function advance(d, event)
    assert(d.timer and d.timer == event.timer_id, "stale workspace timer")
    d.timer = nil
    if d.stage == "query" then
        d.stage = "request"
        tick(event.timer_id)
        assert(d.callback and d.params.busy, "missing workspace request")
        return "WorkspaceSymbols", { handle=d.handle, seq=d.seq, query=d.query,
            request_id=d.request_id, status=d.params.status, busy=true }
    end
    assert(d.stage == "result" and d.remaining > 0)
    d.remaining = math.max(0, d.remaining - 64)
    d.chunk = nil
    tick(event.timer_id)
    assert(d.chunk and (d.timer ~= nil) == (d.remaining > 0), "missing workspace update")
end

local function update(work, d, event)
    if event.kind == "query" and d.query_handler then return changed(d, event) end
    assert(math.type(event.seq) == "integer" and event.seq == d.seq, "stale workspace sequence")
    local offset = #d.rows
    if event.kind == "result" then
        offset = 0
        fetched(work, d, event)
        if d.references and work.dialog == nil then
            assert(not d.timer and not d.chunk, "closed reference picker has updates")
            return "ReferenceDone", {handle=d.handle, seq=d.seq, request_id=d.request_id,
                jump=d.location ~= nil}
        end
    else
        assert(event.kind == "timer")
        local method, params = advance(d, event)
        if method then return method, params end
    end
    assert(d.chunk or d.timer, "missing workspace rows")
    return "UpdatePickerItems", { handle=d.handle, seq=d.seq, request_id=d.request_id,
        offset=offset, items=d.chunk or array(), status=d.params.status, busy=d.params.busy,
        timer_id=event.timer_id, next_timer_id=d.timer }
end

function search.answer(work, d)
    assert(d.callback and d.request_id == 1 and #d.rows == 0)
    d.seq = 0
    d.params[d.references and "references" or "workspace"] = { handle=d.handle, request_id=d.request_id }
    local method, params = "OpenPicker", d.params
    while true do
        local response = request(method, params)
        assert(response.ok, response.error)
        local event = response.value
        work.cancel_tick = d.timer
        if event == null then return end
        if method == "ReferenceDone" then
            assert(event == true, "unconfirmed reference outcome")
            if d.location then
                local reply = request("OpenLocation", {location=d.location})
                assert(reply.ok, reply.error)
            end
            return nil, true
        end
        assert(type(event) == "table" and math.type(event.handle) == "integer"
               and event.handle == d.handle, "foreign workspace handle")
        if event.kind == "select" then
            assert(math.type(event.request_id) == "integer" and event.request_id > 0)
            if event.request_id == d.previous_id then
                d.rows = d.previous
            else
                assert(event.request_id == d.rows_id, "obsolete workspace choice")
            end
            assert(math.type(event.index) == "integer" and d.rows and d.rows[event.index])
            return event.index
        end
        -- Retain one older projection for a selection racing a replacement.
        if event.kind == "result" and d.rows_id then
            d.previous, d.previous_id = d.rows, d.rows_id
        end
        work.dialog = d
        method, params = update(work, d, event)
        assert(work.dialog == d or method == "ReferenceDone", "symbol picker replaced")
        work.dialog = nil
        if method == "UpdatePickerItems" then d.rows_id = d.request_id end
    end
end

return search
