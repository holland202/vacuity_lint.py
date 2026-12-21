"""For each target: every failure-word string constant (scanner's FAIL_WORDS, outside data literals) with its
enclosing context (call name / return / compare / assign), plus how the file runs (main guard, module-level calls)."""
import ast, json, os, sys
FAIL_WORDS = ("[fail]", "fail:", "failed", "[error]", "mismatch", "does not match")
T = json.load(open("refgraph.json"))
def cname(f):
    if isinstance(f, ast.Name): return f.id
    if isinstance(f, ast.Attribute): return (cname(f.value) + "." if not isinstance(f.value, ast.Call) else "") + f.attr
    return "?"
out = []
for x in T:
    p = f"src/r{x['rank']}/{x['path']}"
    src = open(p, encoding="utf-8", errors="replace").read()
    tree = ast.parse(src)
    parent = {}
    for n in ast.walk(tree):
        for c in ast.iter_child_nodes(n): parent[c] = n
    hits = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and any(w in n.value.lower() for w in FAIL_WORDS):
            a, ctx, data = n, None, False
            while a in parent:
                a = parent[a]
                if isinstance(a, (ast.Tuple, ast.List, ast.Set, ast.Dict)): data = True
                if isinstance(a, ast.Call): ctx = "call:" + cname(a.func); break
                if isinstance(a, ast.Return): ctx = "return"; break
                if isinstance(a, ast.Compare): ctx = "compare"; break
                if isinstance(a, (ast.Assign, ast.AnnAssign)): ctx = "assign"; break
                if isinstance(a, ast.Expr) and a is parent.get(n): ctx = "docstring?"; break
                if isinstance(a, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)): ctx = "expr"; break
            if data: continue
            hits.append(f"L{n.lineno} {ctx} {n.value.strip()[:70]!r}")
    main = any(isinstance(b, ast.If) and "__main__" in ast.unparse(b.test) for b in tree.body)
    toplevel_calls = [cname(b.value.func) for b in tree.body if isinstance(b, ast.Expr) and isinstance(b.value, ast.Call)][:4]
    out.append({"i": len(out) + 1, "rank": x["rank"], "path": x["path"], "main": main, "toplevel_calls": toplevel_calls, "hits": hits})
json.dump(out, open("failtext.json", "w"), indent=1)
for o in out:
    print(f"{o['i']:3d} r{o['rank']} {o['path']}  main={o['main']} top={o['toplevel_calls']}")
    for h in o["hits"][:6]: print("       ", h)
