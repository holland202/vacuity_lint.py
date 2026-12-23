"""Fetch the workflow files of the most downloaded PyPI packages, by the rule in PREREG.md. Needs git and the network.

    python3 CI001/sample.py --first 501 --last 600 --out DIR

DIR gets sample.json (one row per package, with commits) and files/OWNER__REPO/NAME.yml. Nothing downloaded is ever run.
"""
import argparse
import concurrent.futures as pool
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.request

LIST = "https://github.com/hugovk/top-pypi-packages"
ORDER = ["source", "source code", "repository", "code", "github", "homepage"]
REPO = re.compile(r"https?://(?:www\.)?github\.com/([A-Za-z0-9-]+)/([A-Za-z0-9._-]+)", re.I)
QUIET = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_LFS_SKIP_SMUDGE="1")


def git(*args, cwd=None, timeout=180):
    return subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args], cwd=cwd, env=QUIET, capture_output=True, text=True, timeout=timeout)


def ranking(work):
    folder = os.path.join(work, "list")
    done = git("clone", "-q", "--depth", "1", LIST, folder, timeout=600)
    if done.returncode:
        raise SystemExit(done.stderr)
    names = [n for n in os.listdir(folder) if re.fullmatch(r"top-pypi-packages(-30-days)?\.json", n)]
    with open(os.path.join(folder, sorted(names)[0]), encoding="utf-8") as handle:
        data = json.load(handle)
    head = git("rev-parse", "HEAD", cwd=folder).stdout.strip()
    return [row["project"] for row in data["rows"]], {"list": LIST, "commit": head, "file": sorted(names)[0], "last_update": data.get("last_update")}


def repo_of(package):
    with urllib.request.urlopen(f"https://pypi.org/pypi/{package}/json", timeout=60) as reply:
        info = json.load(reply)["info"]
    links = [(k.strip().lower(), v) for k, v in (info.get("project_urls") or {}).items()]
    links = sorted(links, key=lambda kv: ORDER.index(kv[0]) if kv[0] in ORDER else len(ORDER))  # stable: the rest stay in PyPI's order
    for _, url in links + [("home_page", info.get("home_page") or "")]:
        found = REPO.match(url or "")
        if found and found.group(1).lower() not in ("sponsors", "orgs"):
            return f"{found.group(1)}/{re.sub(r'[.]git$', '', found.group(2))}"
    return None


def fetch(repo, out):
    with tempfile.TemporaryDirectory() as folder:
        url = f"https://github.com/{repo}"
        done = git("clone", "-q", "--depth", "1", "--filter=blob:none", "--no-checkout", url, folder)
        if done.returncode:
            return {"status": "clone failed", "detail": done.stderr.strip()[-200:]}
        head = git("rev-parse", "HEAD", cwd=folder).stdout.strip()
        listed = git("ls-tree", "--name-only", "HEAD", ".github/workflows/", cwd=folder).stdout.split("\n")
        files = [p for p in listed if p.endswith((".yml", ".yaml"))]
        if not files:
            return {"status": "no workflows", "commit": head, "files": []}
        target = os.path.join(out, "files", repo.replace("/", "__"))
        os.makedirs(target, exist_ok=True)
        for path in files:
            blob = subprocess.run(["git", "show", f"HEAD:{path}"], cwd=folder, env=QUIET, capture_output=True, timeout=180)
            if blob.returncode:
                return {"status": "read failed", "commit": head, "detail": path}
            with open(os.path.join(target, os.path.basename(path)), "wb") as handle:
                handle.write(blob.stdout)
        return {"status": "ok", "commit": head, "files": [os.path.basename(p) for p in files]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--first", type=int, required=True)
    ap.add_argument("--last", type=int, required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if os.path.exists(a.out):
        raise SystemExit(f"{a.out} exists; the sample is drawn once")
    os.makedirs(a.out)
    with tempfile.TemporaryDirectory() as work:
        names, source = ranking(work)
    rows = [{"rank": i, "package": names[i - 1]} for i in range(a.first, a.last + 1)]

    def locate(row):
        for attempt in range(3):
            try:
                row["repo"] = repo_of(row["package"])
                return
            except Exception as problem:  # noqa: BLE001  recorded below, never dropped
                row["error"] = repr(problem)[:200]

    with pool.ThreadPoolExecutor(12) as workers:
        list(workers.map(locate, rows))
    seen = {}
    for row in rows:
        repo = row.get("repo")
        if not repo:
            row["status"] = "no GitHub link" if "error" not in row else "lookup failed"
        elif repo.lower() in seen:
            row["status"] = f"same repository as rank {seen[repo.lower()]}"
        else:
            seen[repo.lower()] = row["rank"]

    def get(row):
        for attempt in range(2):
            try:
                row.update(fetch(row["repo"], a.out))
            except Exception as problem:  # noqa: BLE001  recorded, never dropped
                row.update(status="clone failed", detail=repr(problem)[:200])
            if row["status"] not in ("clone failed", "read failed"):
                return

    with pool.ThreadPoolExecutor(8) as workers:
        list(workers.map(get, [r for r in rows if "status" not in r]))
    with open(os.path.join(a.out, "sample.json"), "w", encoding="utf-8") as handle:
        json.dump({"source": source, "rows": rows}, handle, indent=1)
    count = {}
    for row in rows:
        key = "same repository as another package" if row["status"].startswith("same") else row["status"]
        count[key] = count.get(key, 0) + 1
    print(json.dumps({"source": source, "packages": len(rows), "status": count, "workflow files": sum(len(r.get("files", [])) for r in rows)}, indent=1))


if __name__ == "__main__":
    main()
