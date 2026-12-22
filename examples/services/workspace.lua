local red = require("red")

red.command {
    name = "FindText",
    title = "Find text in saved files",
    run = function(ctx)
        local query = ctx.ui.input { title = "Find in workspace" }
        if not query then return end
        local result, err = ctx.workspace.search_content {
            pattern = query, regex = false, preview = false,
        }
        if not result then return nil, err end
        if result.error ~= "" then
            ctx.ui.warn(result.error)
            return
        end
        if #result.items == 0 then
            ctx.ui.message("No matches")
            return
        end
        local choices = {}
        for i, item in ipairs(result.items) do
            local loc = item.data.location
            local name = loc.path:sub(#result.root + 2)
            local where = name .. ":" .. (loc.line + 1) .. ":" .. (loc.column + 1)
            choices[i] = { label = where .. "  " .. item.detail, where = where }
        end
        local chosen = ctx.ui.pick(choices, { title = result.truncated and "Matches (limited)" or "Matches" })
        if chosen then ctx.ui.message(chosen.where) end
    end,
}

red.command {
    name = "BrowseFolder",
    title = "Inspect the workspace root",
    run = function(ctx)
        local folder, err = ctx.workspace.list_directory(".")
        if not folder then return nil, err end
        if folder.error ~= red.json.null then
            ctx.ui.warn(folder.error)
            return
        end
        local chosen = ctx.ui.pick(folder.entries, { title = "Workspace", label = "name" })
        if chosen then ctx.ui.message(chosen.kind .. " " .. chosen.path) end
    end,
}
