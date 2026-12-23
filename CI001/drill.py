"""J2, the fire drill: real steps, real bash, and the check made to fail on purpose.

    sudo python3 -I CI001/drill.py FOLDER OUT.json [--believe pipefail|no-pipefail] [--scanner PATH]

FOLDER holds workflow files (sample.py makes one). Every step with a known check runs in a cage: its own namespaces, no network, a root folder with
nothing in it but bash, an ordinary user without rights, limits on time and size. Every external command is a stand-in. The check returns 0 and then 3.
Round 0: the others all succeed. Rounds 1 to 8: each fails with chance 1 in 3, decided by its text and the round, the same in both runs.
Exit 1 if bash contradicts the scanner. Linux only, because of the namespaces. `--believe` gives the scanner a wrong idea of pipefail: bash must then contradict it.
"""
import argparse
import concurrent.futures as pool
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROUNDS = 9
ENV = r'''
cd() { :; }; pushd() { :; }; popd() { :; }; source() { :; }; ulimit() { :; }
command_not_found_handle() {
  local word mine=0 text hash=$ROUND at code
  for word in "$@"; do if [ "$word" = __TARGET__ ]; then mine=1; fi; done
  if [ -p /dev/stdin ]; then while IFS= read -r -t 2 word; do :; done; fi
  if [ $mine = 1 ]; then : > "$SPOT/reached"; return "$T"; fi
  if [ "$ROUND" = 0 ]; then return 0; fi
  text="$*"; text=${text:0:160}
  for ((at = 0; at < ${#text}; at++)); do printf -v code %d "'${text:at:1}"; hash=$(((hash * 31 + code + 7) % 1000003)); done
  if [ $((hash % 3)) = 0 ]; then return 1; fi
  return 0
}
'''
DRIVER = r'''
ulimit -t 3 -f 2000 -v 400000
for ROUND in 0 1 2 3 4 5 6 7 8; do
  for T in 0 3; do
    SPOT=/work/${ROUND}_$T
    ( cd $SPOT; export T ROUND SPOT BASH_ENV=/work/env PATH=/nowhere HOME=$SPOT GITHUB_ENV=$SPOT/e GITHUB_OUTPUT=$SPOT/o GITHUB_PATH=$SPOT/p
      export GITHUB_STEP_SUMMARY=$SPOT/s RUNNER_TEMP=$SPOT GITHUB_WORKSPACE=$SPOT TMPDIR=$SPOT
      exec /bin/bash --noprofile --norc $FLAGS /work/script < /dev/null > /dev/null 2>&1 )
    code=$?
    if [ -e $SPOT/reached ]; then hit=1; else hit=0; fi
    echo "$ROUND $T $code $hit"
  done
done
'''


def build_root(folder):
    root = os.path.join(folder, "root")
    for name in ("bin", "dev", "proc", "work"):
        os.makedirs(os.path.join(root, name))
    shutil.copy2(os.path.realpath("/bin/bash"), os.path.join(root, "bin", "bash"))
    for path in re.findall(r"(/\S+) \(0x", subprocess.run(["ldd", "/bin/bash"], capture_output=True, text=True, check=True).stdout):
        os.makedirs(root + os.path.dirname(path), exist_ok=True)
        shutil.copy2(os.path.realpath(path), root + path)
    open(os.path.join(root, "dev", "null"), "w").close()
    return root


def rewrite(v, source, tree, target):
    """Name the check, and send every command that bash would look for by path, or by a name made up at run time, to the stand-in."""
    spots = {}
    for node, _ in v.inside(tree):
        if node.kind == "simple" and node.words:
            first = node.words[0].literal()
            if node is target:
                if first == "exec":
                    return None
                spots[node.words[0].at] = "__TARGET__ "
            elif first is None or "/" in first:
                spots[node.words[0].at] = "__OTHER__ "
    for at in sorted(spots, reverse=True):
        source = source[:at] + spots[at] + source[at:]
    return source.replace(v.MARK, "G")


def drill(root, script, flags):
    names = set(re.findall(r"\$\{?([A-Za-z_]\w*)", script)) - set(re.findall(r"(?:^|[\s;(])([A-Za-z_]\w*)\+?=", script)) - {"PIPESTATUS", "PATH", "HOME"}
    with tempfile.TemporaryDirectory(dir=os.path.dirname(root)) as work:
        os.chmod(work, 0o755)
        words = " ".join((["-e"] if flags[0] else []) + (["-o", "pipefail"] if flags[1] else []))
        extra = "".join(f"export {name}=${{{name}-x}}\n" for name in sorted(names) if not re.match(r"GITHUB_|RUNNER_|BASH|T$|SPOT$|ROUND$", name))
        for name, content in (("env", ENV), ("script", script), ("driver", f"FLAGS='{words}'\n{extra}{DRIVER}")):
            with open(os.path.join(work, name), "w", encoding="utf-8", errors="replace") as handle:
                handle.write(content)
        for turn in range(ROUNDS):
            for fails in (0, 3):
                spot = os.path.join(work, f"{turn}_{fails}")
                os.mkdir(spot)
                os.chown(spot, 65534, 65534)
        inside = ("mount --make-rprivate / && mount --bind \"$1\" \"$2/work\" && mount -t proc proc \"$2/proc\" && mount --bind /dev/null \"$2/dev/null\" && "
                  "exec chroot --userspec=65534:65534 --groups= \"$2\" /bin/bash --noprofile --norc /work/driver")
        command = ["unshare", "--mount", "--net", "--pid", "--ipc", "--uts", "--fork", "--kill-child", "/bin/sh", "-c", inside, "sh", work, root]
        try:
            done = subprocess.run(command, capture_output=True, text=True, timeout=90, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return "timed out"
        rows = [tuple(map(int, line.split())) for line in done.stdout.splitlines() if re.fullmatch(r"\d+ \d+ \d+ \d+", line)]
        if len(rows) != 2 * ROUNDS:
            return f"cage failed: {done.stderr.strip()[-200:]}"
        return {(turn, fails): (code, hit) for turn, fails, code, hit in rows}


def verdict(result):
    if isinstance(result, str):
        return result, None
    green = [n for n in range(ROUNDS) if result[n, 0][0] == 0 and (result[n, 0][1] or result[n, 3][1])]
    if not green:
        return "never green with the check reached", None
    red = [n for n in green if result[n, 3][0] != 0]
    return ("noticed" if red else "unnoticed"), (0 in green and 0 not in red)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("out")
    ap.add_argument("--believe", choices=("pipefail", "no-pipefail"))
    ap.add_argument("--scanner", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "vacuity_ci.py"))
    a = ap.parse_args()
    spec = importlib.util.spec_from_file_location("scanner", a.scanner)
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)
    jobs, unread = {}, 0
    for top, _, names in sorted(os.walk(a.folder)):
        for name in sorted(n for n in names if n.endswith((".yml", ".yaml"))):
            path = os.path.join(top, name)
            with open(path, "rb") as handle:
                text = handle.read().decode("utf-8", "replace")
            try:
                flow = v.read_yaml(text)
            except v.Unreadable:
                unread += 1
                continue
            if not isinstance(flow, dict) or not isinstance(flow.get("jobs"), dict):
                continue
            for job_id, job, number, steps in v.every_step(flow):
                step = steps[number]
                flags = v.flags_of(flow, job, step) if isinstance(step, dict) and isinstance(step.get("run"), v.Text) else None
                if flags is None:
                    continue
                source = v.blot(step["run"])
                for row in v.judge(job_id, job, number, steps, flags, text.replace("\r\n", "\n").split("\n"), text):
                    if "script" not in row:
                        continue
                    said = row["script"]
                    if a.believe:
                        tree = v.Shell(source).script()
                        pairs = dict(v.inside(tree))
                        target = [n for n in pairs if n.kind == "simple" and n.words and n.at == row["at"]][0]
                        wrong = (flags[0], a.believe == "pipefail")
                        said = v.follow(source, tree, target, v.left_behind(target, pairs), wrong, ("pipefail",) if a.believe == "pipefail" else ())
                    where = f"{os.path.relpath(path, a.folder)}:{row['line']}"
                    jobs.setdefault((source, row["at"], flags), []).append((where, row["command"], said))
    with tempfile.TemporaryDirectory() as folder:
        os.chmod(folder, 0o755)
        root = build_root(folder)

        def one(key):
            source, at, flags = key
            tree = v.Shell(source).script()
            target = [n for n, _ in v.inside(tree) if n.kind == "simple" and n.words and n.at == at][0]
            script = rewrite(v, source, tree, target)
            return ("not drillable", None) if script is None else verdict(drill(root, script, flags))

        with pool.ThreadPoolExecutor(3) as workers:
            results = dict(zip(jobs, workers.map(one, jobs)))
    rows, table = [], {}
    for key, places in jobs.items():
        for where, command, said in places:
            bash, quiet = results[key]
            rows.append(dict(where=where, command=command, scanner=said, bash=bash, quiet_when_others_succeed=quiet))
            table[f"scanner {said} / bash {bash if len(bash) < 40 else 'cage failed'}"] = table.get(
                f"scanner {said} / bash {bash if len(bash) < 40 else 'cage failed'}", 0) + 1
    against = [r for r in rows if r["scanner"] == "unnoticed" and r["bash"] == "noticed"]
    quiet = [r for r in rows if r["quiet_when_others_succeed"]]
    seen = [r for r in quiet if r["scanner"] == "unnoticed"]
    summary = {"checks": len(rows), "different scripts drilled": len(jobs), "files not read": unread, "table": dict(sorted(table.items())),
               "contradictions (P2)": len(against), "quiet when the others succeed": len(quiet), "of those, the scanner says unnoticed (P3)": len(seen)}
    with open(a.out, "w", encoding="utf-8") as handle:
        json.dump({"summary": summary, "rows": rows}, handle, indent=1)
    print(json.dumps(summary, indent=1))
    for row in against[:10]:
        print("CONTRADICTION", row["where"], row["command"][:120])
    return int(bool(against))  # until vacuity_lint flagged this very file, a contradiction was printed and the script still exited 0


if __name__ == "__main__":
    sys.exit(main())
