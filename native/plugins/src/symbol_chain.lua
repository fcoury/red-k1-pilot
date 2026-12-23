-- Keep the plugin's original symbol tables in the VM. K1 only needs
-- coordinates, depths and parent indices to select the enclosing chain.
local request, array = ...

return function(symbols, position, file)
    local records, ids, candidates = {}, {}, array()
    local result = array()
    if type(position) ~= "table" or math.type(position.line) ~= "integer"
        or math.type(position.character) ~= "integer" then return result end
    for _, node in ipairs(symbols) do
        if node.file == file then
            records[#records + 1] = node
            ids[node.id] = #records
        end
    end
    if #records == 0 then return result end
    assert(#records <= 4096, "too many symbol candidates")
    for i, node in ipairs(records) do
        local first, last = node.range.start, node.range["end"]
        candidates[i] = array({
            ids[node.parent_id] or 0, node.depth, first.line, first.character, last.line, last.character,
        })
    end
    local reply = request("SymbolChain", {
        line = position.line, character = position.character, candidates = candidates,
    })
    assert(reply.ok and type(reply.value) == "table", "invalid symbol chain")
    local seen = {}
    for i, index in ipairs(reply.value) do
        assert(math.type(index) == "integer" and records[index] and not seen[index],
            "invalid symbol index")
        seen[index] = true
        result[i] = records[index]
    end
    return result
end
