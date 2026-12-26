"""One keyed matrix for load-time and handler-time calls in real Lua packages."""

import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase95g36"
sys.path.insert(0, str(ROOT / "phase95c"))
from cases_c import package

API = ROOT / "reference/src/plugin/host_api.json"


def helpers():
    schema = json.loads(API.read_bytes())
    keys = [h for h in schema["lua_helpers"] if h["name"].startswith("util.")]
    assert schema["version"] == "0.23.0" and len(keys) == 25
    assert all(h["phase"] == "any" for h in keys)
    return [h["name"] for h in keys]


# f is resolved in the phase being tested. Every output is short enough to
# see untruncated in the package runner. Predicates distinguish nil and null,
# zero results and one nil, shallow copies and in-place changes.
def examples():
    yield "equal", """
return f({x,{k=N}},{x,{k=N}}),f({1},{1,2}),f({1,2},{1}),f({k=x},{k=false}),f(N,nil),f(x,x)
"""
    yield "copy", """
local a={key=x, inner={N}}; local b=f(a)
b.key="other"; b.inner[2]=x
return a.key,b.key,b.inner[1],a.inner[2] or "absent",rawequal(a,b),rawequal(a.inner,b.inner)
"""
    yield "present", "return f(nil),f(N),f(false),f(0),f(''),f({})"
    yield "get", """
local t={key={N,flag=false}}
return f(t,"key",1)==N,f(t,"key","flag"),rawequal(f(t,"key"),t.key),
       f(t,"absent",x)==nil,f(false,x)==nil,select("#",f(t,"key",1,x))
"""
    yield "boolean", "return f(true),f(false,true),f(N,true),f(0),f(x,false),f(nil)"
    yield "text", "return f(x),f('',x),f(N,x),f(false),f(nil),f(1,'one')"
    yield "integer", """
return f(-2.1),f(" 7 "),f("2.5"),f("0xff"),f(x,11),f(false),f(N,17),math.type(f(4.0))
"""
    yield "length", r"""
local n,pos=f("a\xff")
return f(s),f({a=true,b=N}),f({x,N,false}),f({}),f(N),f(false),n==nil,pos
"""
    yield "slice", """
local a={x,{N},3}; local b=f(a,0,2); b[1]=7
return f(s,1,2),f(s,-3,-1),f(s,2),f(s,9),f(s,3,1),a[1],rawequal(a[2],b[2]),#b,f(a,2,2)
"""
    yield "char_at", "return f(s,0),f(s,1),f(s,3),f(s,4),f(s,5),f('',0)"
    yield "starts_with", "return f(x..'.b',x..'.'),f('ab','.'),f(x,''),f(x,x..x)"
    yield "ends_with", "return f('a.'..x,'.'..x),f('ab','.'),f(x,''),f(x,x..x)"
    yield "strip_prefix", "return f(x..'.a',x..'.'),f(x,''),f(x,x),select('#',f(x,'?'))"
    yield "strip_suffix", "return f('a.'..x,'.'..x),f(x,''),f(x,x),select('#',f(x,'?'))"
    for name in ("split_once", "rsplit_once"):
        yield name, "return f(x..'.b.c','.'),f(x,x),f('abc',''),select('#',f(x,'?'))"
    yield "words", r"""return f(" \t"..x.."  ab\ncd\r"),f(""),f(" \t ")"""
    yield "split", """return f("."..x.."..b.","."),f("",x),f("a"..x.."b",x),f("a","?")"""
    yield "replace", """return f("."..x.."..",".","%1"),f("foo",x,""),f(x..x,x,"")"""
    yield "contains", """
local t={x}; local a={false,N,t}
return f(x..".*",".*"),f(x,"."),f(a,N),f(a,false),f(a,t),f(a,{x})
"""
    yield "without", """
local t={x}; local a={N,t,N,false}; local b=f(a,N)
return b,#a,rawequal(b[1],t),f({x},x),f({x},N)
"""
    yield "reversed", """
local t={x}; local a={N,false,t}; local b=f(a)
return b,a[1],rawequal(b[1],t),rawequal(a,b),f({})
"""
    yield "append", """
local t={x}; local a={t,N}; local b=f(a,false)
return b,#a,rawequal(a,b),rawequal(b[1],t),f({},x)
"""
    yield "extend", """
local t={x}; local a={N}; local b={t,false}; local c=f(a,b)
local self={x,1}; f(self,self)
return a,rawequal(a,c),rawequal(a[2],t),#b,self
"""
    yield "kind", """
return f({type=x,session_update=2,kind=3}),f({session_update=2,kind=3}),
       f({kind=3,["$case"]=4}),f({["$case"]=4}),f({type=N})==N,f(false)==nil,f({})==nil
"""


# Total helpers exercise their absence/default branches above. These calls
# instead raise, so each has its own package and an observable failure phase.
ERRORS = {
    "copy": "N",
    "slice": "s,false",
    "char_at": "s,N",
    "starts_with": "s,N",
    "ends_with": "s,N",
    "strip_prefix": "s,N",
    "strip_suffix": "s,N",
    "split_once": "s,false",
    "rsplit_once": "s,false",
    "words": "N",
    "split": "s,''",
    "replace": "s,'',x",
    "contains": "false,x",
    "without": "N,x",
    "reversed": "N",
    "append": "N,x",
    "extend": "{},N",
}


# For the outside-Git cohort vary the arguments and observation, not just
# the case ID. Keep one independent expression per schema entry.
EXTRA = {
    "equal": "f({[x]={n}},{[x]={n}}), f({x},{x,n}), f(N,N)",
    "copy": "f({[x]=n})[x],f({})",
    "present": "f(red.json.decode('null')),f(x),f(n)",
    "get": "f({[x]={n}},x,1),f({[x]=false},x),f({x})[1]",
    "boolean": "f(N,n%2==0),f(x,true),f(false,false)",
    "text": "f({},x),f(nil,x),f(s)",
    "integer": "f(tostring(n)..'.8'),f(-n-0.2),f({},n)",
    "length": "f(x:rep(n)),f({[x]=true,[s]=n}),f({x,n,k=true})",
    "slice": "f(s,-n),f(s,n%5,n%5+1),f({x,n},1),f(s,0,0)",
    "char_at": "f(s,n%5),f(s,-1),f(s,n+10)",
    "starts_with": "f(s,'A'..x),f(s,x)",
    "ends_with": "f(s,x),f(s,'🌙')",
    "strip_prefix": "f(x..s,x),f(s,'A'..x)",
    "strip_suffix": "f(s..x,x),f(x..x,x)",
    "split_once": "f(x..x..x,x..x),f(s,x)",
    "rsplit_once": "f(x..x..x,x..x),f(s,x)",
    "words": "f(x..'　'..x..' '..s)",
    "split": "f(x..x..s..x,x),f(x..x..x,x..x)",
    "replace": "f(x..x..x,x..x,'?'),f(s,x,'%%')",
    "contains": "f({n,x},x),f({n,x},n+1),f(s,x),f(s,'')",
    "without": "f({x,n,x,N},x),f({},n)",
    "reversed": "f({n,x,false,N}),f({x})",
    "append": "f({},N),f({n,x},x)",
    "extend": "f({},{n,x}),f({x,N},{})",
    "kind": "f({type=false,kind=x}),f({kind='',type=x}),f({kind=false,['$case']=x})",
}


def cases(seed=None):
    rng = random.Random(seed)
    items = list(examples())
    assert ["util." + key for key, _ in items] == helpers()
    assert set(ERRORS) <= EXTRA.keys() == dict(items).keys()
    for key, body in items:
        x = "雪" if seed is None else chr(rng.randrange(0x4E00, 0x9FFF))
        if seed is not None:
            body = f"local n={rng.randrange(3,50)}; return " + EXTRA[key]
        for phase, ctx in (("load", "red"), ("handler", "ctx")):
            prefix = f'local f={ctx}.util.{key}; local x="{x}"; local N={ctx}.json.null; local s="A"..x.."é🌙"\n'
            for outcome in (["value", "error"] if seed is None and key in ERRORS else ["value"]):
                action = body if outcome == "value" else f"return f({ERRORS[key]})"
                expr = f"(function() {prefix}local function probe() {action} end; return {ctx}.json.encode({{probe()}}) end)()"
                name = f"util.{key}/{phase}/" + ("reserved" if seed is not None else outcome)
                yield package(
                    name,
                    expr if phase == "handler" else "saved",
                    init="" if phase == "handler" else "local saved=" + expr,
                    invalid=outcome == "error",
                )
