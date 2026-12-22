-- Give each command a separate --grant-workspace workspace/COMMAND.
local red = require("red")

local function other(ctx)
    local buffers, err = ctx.buffers.list()
    if not buffers then
        return nil, err
    end
    for _, buffer in ipairs(buffers) do
        if not buffer.active and buffer.path and type(buffer.path) == "string" then
            return buffer
        end
    end
    return nil, { message = "Open a second file to try this command" }
end

red.command {
    name = "PeekBuffer",
    title = "Check the most recent other buffer without switching",
    run = function(ctx)
        local buffer, err = other(ctx)
        if not buffer then
            return nil, err
        end
        local snapshot, problem = ctx.documents.snapshot(buffer.path)
        if not snapshot then
            return nil, problem
        end
        local doc = snapshot.document
        local status = buffer.dirty and "modified" or "clean"
        ctx.ui.message(buffer.display_path .. " | " .. status .. " | " .. #doc.text .. " bytes | rev " .. doc.revision)
    end,
}

red.command {
    name = "OtherBuffer",
    title = "Switch to the most recent other file",
    run = function(ctx)
        local buffer, err = other(ctx)
        if not buffer then
            return nil, err
        end
        local _, problem = ctx.buffers.open(buffer.id)
        if problem then
            return nil, problem
        end
        ctx.ui.message("Switched to " .. buffer.display_path)
    end,
}

red.command {
    name = "WorkspaceSummary",
    title = "Count buffers and workspace edits",
    run = function(ctx)
        local buffers, err = ctx.buffers.list()
        if not buffers then
            return nil, err
        end
        local history, problem = ctx.documents.history("workspace")
        if not history then
            return nil, problem
        end
        local modified = 0
        for _, buffer in ipairs(buffers) do
            if buffer.dirty then
                modified = modified + 1
            end
        end
        local unit = history.total == 1 and " edit" or " edits"
        ctx.ui.message(#buffers .. " open | " .. modified .. " modified | " .. history.total .. unit)
    end,
}
