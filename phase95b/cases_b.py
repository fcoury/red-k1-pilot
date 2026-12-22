"""Lua programs run without changes in both editors."""

import json
import random

INITIAL = {"a.md": "a👋b\nsecond\n", "sub/b.rs": "hëllo\r\nworld\n"}


def case(name, body, files=None):
    source = (
        """local red=require("red")
local function leaf(s) return s:match("[^/]+$") end
local function inspect(ctx)
"""
        + body
        + """
end
red.command{name="Show",run=function(ctx)
    local text=inspect(ctx)
    ctx.ui.message(text)
    return text
end}
"""
    )
    return dict(name=name, source=source, files=files or INITIAL)


def edit(path="sub/b.rs", text="X", revision="d.revision"):
    return f"""
local d=ctx.documents.snapshot("{path}").document
local p={{line=0,character=0}}
local action,err=ctx.documents.apply{{path=d.path,expected_revision={revision},label="Note",
    edits={{{{range={{start=p,["end"]=p}},expected_text="",text={json.dumps(text,ensure_ascii=False)}}}}}}}
"""


def public():
    yield case(
        "list",
        """local b=ctx.buffers.list()
return #b.."|"..b[1].id.."|"..leaf(b[2].path).."|"..tostring(b[2].dirty)""",
    )
    yield case(
        "size",
        """local info=ctx.editor.info()
return info.size[1].."x"..info.size[2].." "..info.cx.." "..info.cy""",
    )
    yield case(
        "inactive",
        """local d=ctx.documents.snapshot("sub/b.rs").document
return d.buffer_index.." "..d.revision.." "..d.text:sub(1,6).." "..ctx.documents.snapshot().document.buffer_index""",
    )
    yield case("alias", """return leaf(ctx.documents.snapshot("tmp/../sub/b.rs").document.path)""")
    yield case(
        "missing",
        """local _,e=ctx.documents.snapshot("missing.md")
return e.message""",
    )
    yield case(
        "recency",
        """ctx.buffers.open(2)
local b=ctx.editor.info().buffers
return b[1].id.." "..tostring(b[1].active).." "..b[2].id.." "..tostring(b[2].alternate)""",
    )
    yield case(
        "three",
        """ctx.buffers.open(3);ctx.buffers.open(2)
local b=ctx.buffers.list()
return b[1].id.." "..b[2].id.." "..b[3].id""",
        {**INITIAL, "c.txt": "last"},
    )
    yield case(
        "unknown-id",
        """ctx.buffers.open(95); return leaf(ctx.documents.snapshot().document.path)""",
    )
    yield case(
        "retained",
        """ctx.editor.set_cursor_position(2,1)
ctx.buffers.open(2)
local b=ctx.buffers.list()[2]
ctx.buffers.open(1)
local c=ctx.editor.cursor()
return b.column..","..b.line.." "..c.x..","..c.y""",
    )
    yield case(
        "cross-edit",
        edit() + """local a=ctx.documents.snapshot().document
return leaf(a.path).." "..a.text:sub(1,7).." "..action.revision""",
    )
    yield case(
        "cross-undo",
        edit() + """ctx.buffers.open(1)
local r=ctx.documents.undo{path=d.path,transaction_id=action.transaction_id}
return leaf(ctx.documents.snapshot().document.path).." "..r.revision""",
    )
    yield case("cross-stale", edit(revision="d.revision+1") + """return err.message""")
    yield case(
        "dirty",
        edit() + """ctx.buffers.open(1)
local b=ctx.buffers.list()
local before=ctx.documents.snapshot(d.path).document
return tostring(b[1].dirty).." "..tostring(b[2].dirty).." "..before.text:sub(1,1)""",
    )
    yield case(
        "frozen",
        """ctx.buffers.open(2)
return ctx.snapshot.info().buffers[1].id.." "..ctx.buffers.list()[1].id""",
    )
    yield case("text", """return ctx.buffers.text(1,2).text:gsub("\\n","!")""")
    yield case(
        "line-ending",
        """ctx.buffers.open(2);return ctx.buffers.text(0,1).text:gsub("\\r","R"):gsub("\\n","N")""",
    )
    yield case(
        "clamp",
        """return #ctx.buffers.text(3,100).text.." "..#ctx.buffers.text(1,0).text.." "..#ctx.buffers.text(-1,1).text""",
    )
    yield case("null-selection", """return type(ctx.editor.selection())""")
    yield case(
        "cursor",
        """ctx.editor.set_cursor_position(2,0)
local c=ctx.editor.cursor();local v=ctx.editor.display_column()
return c.x..","..c.y.." "..v.column..","..v.y""",
    )
    yield case(
        "wide",
        """return ctx.editor.text_width("雪👋") .width.." "..ctx.editor.text_width("a\\tb").width""",
    )
    yield case(
        "column",
        """return ctx.editor.char_index_to_display_column(2,0).column.." "..ctx.editor.display_column_to_char_index(2,0).index""",
    )
    yield case(
        "combining",
        """return ctx.editor.char_index_to_display_column(2,0).column.." "..ctx.editor.display_column_to_char_index(1,0).index""",
        {"a.md": "e\u0301z", "b": "ab"},
    )
    yield case(
        "beyond",
        """return ctx.editor.char_index_to_display_column(97,0).column.." "..ctx.editor.display_column_to_char_index(70,0).index""",
    )
    yield case(
        "window",
        """ctx.editor.set_cursor_position(2,0)
local w=ctx.editor.windows().windows[1]
return w.window_id.." "..w.document_id.." "..w.cursor.x.." "..w.cursor.lsp_character.." "..w.height""",
    )
    yield case(
        "viewport",
        """local v=ctx.editor.viewport()
return v.buffer_index.." "..v.window_id.." "..v.line_count.." "..v.rows[2].text""",
    )
    yield case(
        "snapshot-window",
        """ctx.editor.set_cursor_position(2,0)
return ctx.snapshot.windows().windows[1].cursor.x.." "..ctx.snapshot.viewport().cursor.x.." "..ctx.editor.cursor().x""",
    )
    yield case(
        "state",
        """ctx.buffers.open(2);local s=ctx.editor.state()
return s.version.." "..s.current_buffer_index.." "..#s.buffers.." "..s.buffers[1].index.." "..leaf(s.buffers[2].path)""",
    )
    yield case(
        "empty-history",
        """local a=ctx.documents.history();local b=ctx.documents.history("workspace")
return a.scope..":"..a.total.." "..b.scope..":"..b.total""",
    )
    yield case(
        "history",
        edit()
        + """local h=ctx.documents.history()
local first=h.entries[1]
return h.total.." "..first.index.." "..first.label.." "..first.origin.kind.." "..tostring(first.transaction_id==action.transaction_id)""",
    )
    yield case(
        "workspace-history",
        edit()
        + """ctx.buffers.open(1)
local h=ctx.documents.history("workspace")
return h.scope.." "..h.total.." "..h.entries[1].buffer_id.." "..leaf(h.entries[1].file).." "..ctx.documents.history().total""",
    )


def variants(seed):
    rng = random.Random(seed)
    for i in range(6):
        name = "n" + str(rng.randrange(10000)) + ".txt"
        word = "".join(rng.choice("xA👋雪β") for _ in range(5))
        files = {"a.md": word + "\nlast\n", name: "other " + str(i) + "\n"}
        prefix = rng.choice(["Y", "☂", "☀"])
        x = rng.randrange(5)
        for kind, body in [
            (
                "read",
                f'local d=ctx.documents.snapshot("{name}").document;return d.buffer_index.." "..leaf(d.path)',
            ),
            ("write", edit(name, prefix) + 'return ctx.buffers.text().text:gsub("\\n","!")'),
            (
                "undo",
                edit(name, prefix)
                + 'ctx.buffers.open(1);ctx.documents.undo{path=d.path,transaction_id=action.transaction_id}; return ctx.buffers.list()[1].id.." "..ctx.documents.snapshot().document.revision',
            ),
            (
                "cursor",
                f'ctx.editor.set_cursor_position({x},0); local w=ctx.editor.windows().windows[1];return w.cursor.x.." "..w.cursor.lsp_character.." "..ctx.editor.display_column().column',
            ),
        ]:
            yield case(f"{kind}-{i}", body, files)
