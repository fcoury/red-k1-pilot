-- An optional frontend for the local provider. File decisions stay in K1.
local red = require("red")
local state = "No turns"
local reply = ""

red.command {
    name = "AskLocal",
    title = "Ask the local provider",
    run = function(ctx)
        local text = ctx.ui.input { title = "Local prompt", initial = "hello" }
        if not text then return end
        return ctx.agent.submit(text, "")
    end,
}

red.command {
    name = "ShowTurn",
    title = "Show the last plugin turn",
    run = function(ctx)
        ctx.ui.message(state .. " | " .. reply)
    end,
}

red.on("agent:turn_started", function(_, event)
    state = "Turn " .. event.turn_id
    reply = ""
end)

red.on("agent:update", function(_, event)
    reply = reply .. event.text
end)

red.on("agent:completed", function(_, event)
    state = event.stop_reason
end)

red.on("agent:error", function(_, event)
    state = "Failed"
    reply = event.message
end)
