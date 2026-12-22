local red = require("red")
local message = require("lib.message")
local session = 0
local theme

red.configure("theme", function(_, config)
    theme = config.value
end)

red.lifecycle("state_export", function()
    return { session = session }
end)

red.lifecycle("state_import", function(_, old)
    if type(old) == "table" then
        session = old.session
    end
end)

local function report(ctx, increment)
    local stored, err = ctx.storage.get("total")
    if err then
        return nil, err
    end
    local total = red.util.integer(stored, 0)
    if increment then
        local _, problem = ctx.storage.set("total", total + 1)
        if problem then
            return nil, problem
        end
        session = session + 1
        total = total + 1
    end
    local text = message.format(session, total, theme)
    ctx.ui.message(text)
    return text
end

red.command {
    name = "Visit",
    title = "Record a visit",
    result = "string",
    run = function(ctx) return report(ctx, true) end,
}

red.command {
    name = "Visits",
    title = "Show the visit count",
    result = "string",
    run = function(ctx) return report(ctx, false) end,
}
