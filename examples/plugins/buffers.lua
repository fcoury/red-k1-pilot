local red = require("red")

local function count(ctx, dirty_only)
    local n = 0
    for _, buffer in ipairs(ctx.snapshot.info().buffers) do
        if not dirty_only or buffer.dirty then
            n = n + 1
        end
    end
    return n
end

red.command {
    name = "Buffers",
    title = "Show open and modified buffer counts",
    run = function(ctx)
        ctx.ui.message(count(ctx, false) .. " open, " .. count(ctx, true) .. " modified")
    end,
}

red.command {
    name = "CountBuffers",
    title = "Count all or only modified buffers",
    args = { dirty = "boolean?" },
    agent = true,
    result = "integer",
    run = function(ctx, args)
        return count(ctx, args.dirty)
    end,
}

red.on("file:saved", function(ctx, event)
    ctx.ui.message("Saved buffer " .. event.document_id)
end)
