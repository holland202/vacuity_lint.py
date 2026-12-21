"""Static reference graph for OBS001 P-OBS001-1 targets (Claude's blind pass).

For each target file: (1) wiring references (CI configs, shell, task runners, packaging) that name
its path, filename or dotted module; (2) Python importers of its module; (3) which importers are tests.
Pure text search with ripgrep at the pinned checkouts. Nothing is executed.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
T = json.load(open(os.path.join(HERE, "targets.json")))["targets"]
WIRING_GLOBS = ["*.yml", "*.yaml", "*.sh", "Makefile", "*.mk", "*.toml", "*.cfg", "*.ini", "package.json",
                "Dockerfile*", "*.Dockerfile", "justfile", "Justfile", "*.bash", "Taskfile*", "*.nix", "*.ps1",
                "noxfile.py", "tox.ini", "conftest.py", "*.bzl", "BUILD*", "*.json"]


def rg(root, pattern, globs, fixed=True):
    cmd = ["rg", "-n", "--no-heading", "-S" if not fixed else "-F", "--hidden", "-g", "!.git"]
    for g in globs:
        cmd += ["-g", g]
    cmd += ["-e", pattern, "."]
    out = subprocess.run(cmd, cwd=root, capture_output=True, text=True).stdout
    return [ln for ln in out.splitlines() if ln.strip()]


def module_names(path):
    p = path[:-3]
    if p.endswith("/__init__"):
        p = p[: -len("/__init__")]
    parts = p.split("/")
    names = set()
    for i in range(len(parts)):  # every suffix, so src/ and package roots are covered
        tail = parts[i:]
        if len(tail) >= 1 and all(re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", x) for x in tail):
            names.add(".".join(tail))
    return sorted(names, key=lambda s: -len(s))


def is_test(p):
    b = os.path.basename(p)
    return "/tests/" in "/" + p or "/test/" in "/" + p or b.startswith("test_") or b.endswith("_test.py") or b == "conftest.py"


res = []
for x in T:
    root = os.path.join(HERE, "src", "r" + x["rank"])
    path = x["path"]
    fname = os.path.basename(path)
    wiring = set()
    for pat in {path, fname}:
        for ln in rg(root, pat, WIRING_GLOBS):
            if not ln.startswith("./" + path + ":"):
                wiring.add(ln[:220])
    mods = [m for m in module_names(path) if "." in m]  # skip bare one-word names (too noisy)
    for m in mods:
        for ln in rg(root, "-m " + m, WIRING_GLOBS):
            wiring.add(ln[:220])
    importers = set()
    for m in mods:
        pat = r"^\s*(from\s+" + re.escape(m) + r"(\s|\.)|import\s+" + re.escape(m) + r"(\s|$|,|\.))"
        for ln in rg(root, pat, ["*.py"], fixed=False):
            f = ln.split(":", 1)[0][2:]
            if f != path:
                importers.add(f)
    # relative import of the stem from a sibling in the same package
    stem = fname[:-3]
    pkg = os.path.dirname(path)
    if stem != "__init__":
        for ln in rg(os.path.join(root, pkg) if pkg else root, r"^\s*from\s+\.\s+import\s+.*\b" + re.escape(stem) + r"\b|^\s*from\s+\." + re.escape(stem) + r"\s+import", ["*.py"], fixed=False):
            f = os.path.normpath(os.path.join(pkg, ln.split(":", 1)[0][2:]))
            importers.add(f)
    tests = sorted(f for f in importers if is_test(f))
    res.append({**x, "modules": mods[:3], "wiring": sorted(wiring), "n_importers": len(importers),
                "test_importers": tests, "nontest_importers": sorted(set(importers) - set(tests))[:15]})
json.dump(res, open(os.path.join(HERE, "refgraph.json"), "w"), indent=1)
for i, r in enumerate(res, 1):
    print(f"{i:3d} r{r['rank']:>2} {r['path'][:70]:70s} wiring={len(r['wiring']):3d} imp={r['n_importers']:3d} test_imp={len(r['test_importers']):3d}")
