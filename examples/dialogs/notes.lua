local red = require("red")

red.command {
    name = "InsertNote",
    title = "Add a note to the current document",
    run = function(ctx)
        local snapshot, err = ctx.documents.snapshot()
        if not snapshot then return nil, err end
        local kind = ctx.ui.pick({ "Note", "Question", "Reminder" }, { title = "Note type" })
        if not kind then return end
        local text = ctx.ui.input { title = "Note text", initial = "" }
        if not text then return end

        local line = kind .. ": " .. text
        if not ctx.ui.confirm { title = "Insert at the top?", message = line } then
            ctx.ui.message("Note cancelled")
            return
        end

        local doc = snapshot.document
        local start = { line = 0, character = 0 }
        local change, problem = ctx.documents.apply {
            path = doc.path,
            expected_revision = doc.revision,
            label = "Insert note",
            edits = {
                { range = { start = start, ["end"] = start }, expected_text = "", text = line .. "\n" },
            },
        }
        if not change then return nil, problem end
        ctx.ui.message("Note inserted")
    end,
}

red.command {
    name = "Compose",
    title = "Try the composer without editing a document",
    run = function(ctx)
        ctx.ui.open_composer("Draft", "", red.array(), {
            submitted = function(text) ctx.ui.message("Submitted " .. text) end,
            cancelled = function() ctx.ui.message("Draft cancelled") end,
        })
    end,
}
