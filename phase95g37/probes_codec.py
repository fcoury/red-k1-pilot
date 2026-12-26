"""Small, independent observations for Lua's array and JSON helpers."""

import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase95g37"


def examples():
    yield "array", "fresh", "local t=f();return type(t)..'/'..#t..'/'..tostring(t~=f(nil))"
    yield "array", "identity", "local t={N};local b=f(t);b[2]=false;return b==t and f(b)==t and t[1]==N and t[2]==false"
    yield "array", "record", "local t={k='雪'};return f(t)==t and t.k"
    yield "array", "empty-tag", "local t={};f(t);return j.encode(t)..'/'..j.encode({})"
    for name, value in {
        "empty": "{a(),{},N}",
        "nil": "nil",
        "bool": "{false,true}",
        "map": '{z=3,a={b=N},["$case"]=1}',
        "dense": "{[2]=2,[1]=1}",
        "unicode": r'{"雪🌙","é","\0\n\t\"\\","/"}',
        "numbers": "{math.mininteger,math.maxinteger,1.0,-0.0}",
        "float": "{1e-3,1e+20,0.1}",
    }.items():
        yield "json.encode", name, "return f(" + value + ")"
    yield "json.encode", "alias", "local t={x=7};local s=f({t,t});assert(t.x==7);return s"
    yield "json.encode", "depth64", "local t=1;for i=1,64 do t={t} end;return f(t)==string.rep('[',64)..'1'..string.rep(']',64)"
    yield "json.encode", "shared", "local v='z';for i=1,16 do v={v,v} end;return #f(v)"
    for n in (65534, 65535, 65536):
        yield "json.encode", str(
            n
        ), f"""local t=string.rep("a",{n});local s=f(t);assert(s=='"'..t..'"');return #s"""
    for n in (524286, 524287, 524288):
        yield "json.decode", str(
            n
        ), f"""local t=string.rep("b",{n});local s=f('"'..t..'"');assert(s==t);return #s"""
    yield "json.decode", "depth127", "local t=f(string.rep('[',127)..'1'..string.rep(']',127));for i=1,127 do t=t[1] end;return t"
    yield "json.decode", "null", "local t=f('[null,false,{},[]]');return #t==4 and t[1]==N and t[2]==false and f('null')==N and t[3]~=t[4]"
    yield "json.decode", "nested", 'local t=f(\'{"a":[{"k":3},null],"b":true}\');return t.a[1].k==3 and t.a[2]==N and t.b'
    yield "json.decode", "unicode", r"""return f([["\ud83c\udf19\u96ea\u0000\n"]])=="🌙雪\0\n" """
    yield "json.decode", "duplicate", 'return f(\'{"a":4,"a":5}\').a'
    yield "json.decode", "fresh", "local t=f('[{},{}]');t[1].x=1;return t[2].x==nil and f('[{}]')[1].x==nil"
    yield "json.decode", "roundtrip", 'return j.encode(f(\'{"e":[],"n":null,"o":{}}\'))'
    for value in (
        "-0",
        "1.25",
        "-9223372036854775808",
        "9223372036854775807",
        "9223372036854775808",
        "1e100",
    ):
        yield "json.decode", value, f"local n=f('{value}');return math.type(n)..'/'..tostring(n)"


# Never serialize an erroneous return value. The only passing outcome is
# rejection at the phase in which this one operation ran.
ERRORS = {
    "array": {"number": "f(3)", "false": "f(false)", "null": "f(N)"},
    "json.encode": {
        "hole": "f({[1]=1,[3]=3})",
        "mixed": "f({1,x=2})",
        "zero": "f({[0]=7})",
        "tagged-record": "f(a({key=1}))",
        "cycle": "local t={};t.self=t;f(t)",
        "mutual": "local t={};t[1]={t};f(t)",
        "callable": "f(function() end)",
        "nan": "f(0/0)",
        "infinity": "f(math.huge)",
        "bytes": r'f("\xff")',
        "depth65": "local t={};for i=1,64 do t={t} end;f(t)",
        "budget": "local t=string.rep('w',65536);for i=1,11 do t={t,t} end;f(t)",
    },
    "json.decode": {
        "trailing": "f('1 true')",
        "comma": "f('[1,]')",
        "empty": "f('')",
        "incomplete": "f('{')",
        "number": "f('01')",
        "overflow": "f('1e999')",
        "surrogate": r'f([["\ud800"]])',
        "bytes": r'f("\xff")',
        "control": r"""f('"a\0b"')""",
        "type": "f(false)",
        "depth128": "f(string.rep('[',128)..'0'..string.rep(']',128))",
    },
}


def scenarios(seed):
    if seed is None:
        for key, name, body in examples():
            yield key, name, body, False
        for key, errors in ERRORS.items():
            for name, body in errors.items():
                yield key, name, body + ';return "unexpected success"', True
    else:
        rng = random.Random(seed)
        for i in range(4):
            x = chr(rng.randrange(0x4E00, 0x9FFF))
            n = rng.randrange(2, 99999)
            yield "array", i, f"local t={{'{x}'}};local b=f(t);b[2]={n};return t[1]..tostring(t[2])", False
            yield "json.encode", i, f"local t={{'{x}',N,{n}}};return f({{t,t}})", False
            yield "json.decode", i, f"""local t=f('{{"{x}":[null,{n}]}}');assert(t['{x}'][1]==N);return t['{x}'][2]""", False


def cases(seed=None):
    from cases_c import package

    for key, name, body, bad in scenarios(seed):
        for phase in ("load", "handler"):
            # Count returns before Lua adjusts arity. Observe with plain tagged
            # text and byte lengths, never the JSON helpers under test.
            fn = "local f=raw" if bad else "local function f(...) return one(raw(...)) end"
            init = f"""local function test(r)
  local a,j,N,raw=r.array,r.json,r.json.null,r.{key}
  local function one(...) assert(select('#',...)==1);return ... end
  {fn}
  {body}
end
local function report(v)
  local s=tostring(v)
  return type(v)..'/'..#s..'/'..s
end"""
            if phase == "load":
                init += "\nlocal saved=report(test(red))"
            yield package(
                f"{key}/{phase}/{name}",
                "saved" if phase == "load" else "report(test(ctx))",
                init=init,
                invalid=bad,
            )
