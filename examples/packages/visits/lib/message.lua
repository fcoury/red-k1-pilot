local function format(session, total, theme)
    return string.format("%d this session | %d total | %s", session, total, theme)
end

return { format = format }
