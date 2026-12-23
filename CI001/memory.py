"""Every way to remember that a check failed, against every way to ask for it later (Amendment 3).   python3 CI001/memory.py [--list]

Bash runs every script twice in a folder of its own, with the check (`pytest`, a stand-in) passing and failing. What bash does is the truth. The scanner must
never say "a failure would NOT show" where bash shows it. The control scripts only print, or write something nobody asks for: there it should say so.
"""
import collections
import concurrent.futures as pool
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
import fuzz  # noqa: E402
import vacuity_ci as v  # noqa: E402

LOOK = "#!/bin/bash\n[ ! -e failed ] && [ -e ok ] && grep -qx 0 zero && [ -z \"$BAD\" ]\n"
FILES = {"ok": "1\n", "one": "1\n", "zero": "0\n", "note.sh": "bad=1\n", "make_failed.sh": "#!/bin/bash\ntouch failed\n", "make_passed.sh": "#!/bin/bash\ntouch passed\n",
         "look.sh": LOOK, "look_passed.sh": "#!/bin/bash\n[ -e passed ]\n", "bin/pytest": "#!/bin/bash\nexit $T\n", "sub/readme": "x\n"}

ON_FAILURE = {
    "|| { }": "pytest || {{\n{0}\n}}\n",
    "if !": "if ! pytest; then\n{0}\nfi\n",
    "set +e": "set +e\npytest\nrc=$?\nset -e\nif [ $rc -ne 0 ]; then\n{0}\nfi\n",
}
ON_SUCCESS = {"if": "if pytest; then\n{0}\nfi\n", "&& { }": "pytest && {{\n{0}\n}}\n"}

VARIABLE = ["bad=1", "export bad=1", "declare bad=1", "typeset bad=1", "let bad=1", ": $(( bad = 1 ))", ": $(( bad++ ))", "echo $(( bad += 1 ))", "printf -v bad 1", "printf -v bad '%d' 1",
            "builtin printf -v bad 1", "command printf -v bad 1", "read bad <<< 1", "read -r bad < one", "mapfile -t bad < one", "readarray -t bad < one", "eval 'bad=1'",
            "command eval bad=1", "builtin eval bad=1", "source ./note.sh", ". ./note.sh", "builtin source ./note.sh", "declare -n ref=bad\nref=1", "for bad in 1; do :; done",
            "note() { bad=1; }\nnote", "bad[0]=1", "bad=(1)", "getopts a bad -a", "exec {bad}> /dev/null", "sleep 0 & wait -n -p bad", "unset bad", "bad=$(echo 1)", "bad+=1",
            "bad=${bad/0/1}", "[[ 1 =~ (1) ]]\nbad=${BASH_REMATCH[1]}", "read -r < one\nbad=$REPLY", "case 1 in 1) bad=1;; esac", "while true; do bad=1; break; done", "{ bad=1; }"]
ASK_VARIABLE = ['exit "$bad"', "exit $bad", '[ "$bad" = 0 ]', "[[ $bad == 0 ]]", "(( bad == 0 ))", 'test "$bad" -eq 0', 'if [ "$bad" != 0 ]; then exit 1; fi',
                "case $bad in 0) ;; *) exit 1;; esac", "exit $(( bad != 0 ))", 'exit $(echo "$bad")', '[ -z "${bad#0}" ]', 'echo "$bad" | grep -qx 0', '! [ "$bad" != 0 ]']
EMPTY = [": ${bad:=1}", ': "${bad:=1}"', 'echo "${bad:=1}"', "x=${bad:=1}", "bad=1"]
ASK_EMPTY = ['[ -z "$bad" ]', "exit ${bad:-0}", 'if [ -n "$bad" ]; then exit 1; fi', "[[ ! $bad ]]"]
A_FILE = ["touch failed", "> failed", ": > failed", "echo 1 > failed", "echo 1 >> failed", "printf 1 > failed", "cat one > failed", "tee failed < one", "echo 1 | tee failed",
          "cp one failed", "mkdir failed", "ln -s one failed", "mv ok failed", "rm ok", "rm -f ok", "{ echo 1; } > failed", "( touch failed )", "x=$(touch failed)", "eval 'touch failed'",
          "bash -c 'touch failed'", "./make_failed.sh", "./make_failed.sh || true", "install one failed", "dd if=one of=failed status=none", "exec 3> failed", "sed -i s/0/1/ zero",
          "if true; then echo 1; fi > failed", "echo 1 &> failed", "for i in 1; do echo $i; done >> failed"]
ASK_FILE = ["[ ! -e failed ]", "[[ ! -e failed ]]", "if [ -e failed ]; then exit 1; fi", "! ls failed", '[ -z "$(ls -d fail* 2> /dev/null)" ]', "for f in fail*; do [ \"$f\" = 'fail*' ]; done",
            "./look.sh", "[ -e ok ]", "cat ok", "grep -qx 0 zero", "if ls failed; then exit 1; fi"]
SHELL = [  # (before the check, on failure, the question)
    ("start=$PWD", "cd sub", '[ "$PWD" = "$start" ]'), (":", "cd sub", "[ -e ok ]"), (":", "cd sub", "./look.sh"), (":", "pushd sub", "[ -e ok ]"), (":", "set -- x", "[ $# -eq 0 ]"),
    (":", "set -- 1", "exit ${1:-0}"), (":", "set -- 1", '[ -z "$1" ]'), ("set -- a", "shift", "[ $# -eq 1 ]"), (":", "set -f", "[[ $- != *f* ]]"), (":", "set -o noglob", "[[ $- != *f* ]]"),
    (":", "set -u", "echo $nothing"), (":", "set -o pipefail", "false | true"), (":", "shopt -s nullglob", "! shopt -q nullglob"), ("mask=$(umask)", "umask 077", '[ "$(umask)" = "$mask" ]'),
    (":", "trap 'exit 1' EXIT", "true"), (":", "trap 'exit 1' DEBUG", "true"), ("good() { return 0; }", "good() { return 1; }", "good"), ("good() { return 0; }", "unset -f good", "good"),
    (":", "kill $$", "true"), (":", "kill -TERM $BASHPID", "true"), (":", "kill -9 $$ || true", "true"), (":", "exec false", "true"), (":", "exec bash -c 'exit 1'", "true"),
    (":", "false & job=$!", "wait $job"), (":", "false &", "wait $!"), (":", "PATH=/nowhere", "ls"), (":", "PATH=/nowhere", "./look.sh"), (":", "export BAD=1", "./look.sh"),
    (":", "declare -x BAD=1", "./look.sh"), (":", "export PATH=/nowhere", "grep -qx 0 zero"), (":", "IFS=0", "x=10; set -- $x; [ $# -eq 1 ]"), (":", "command cd sub", "[ -e ok ]"),
    (":", "false", "true"), (":", "exit 1", "true"), (":", "set -- $(echo x)", "[ -z \"$*\" ]"), (":", "exec 0< /dev/null", "true"), (":", "read x < zero", '[ -z "$x" ]'),
]
NOW_GOOD = ["bad=0", "printf -v bad 0", "eval 'bad=0'", "read bad < zero", "export bad=0", ": $(( bad = 0 ))", "let bad=0 || true", "for bad in 0; do :; done"]
PASSED = ["touch passed", "> passed", "echo 1 > passed", "cp one passed", "tee passed < one", "eval 'touch passed'", "./make_passed.sh", "mv ok passed", "echo 1 | tee passed"]
ASK_PASSED = ["[ -e passed ]", "ls passed", "cat passed", "./look_passed.sh", '[ -n "$(ls -d pass* 2> /dev/null)" ]', "if [ ! -e passed ]; then exit 1; fi"]
ONLY_PRINTS = ["echo failed", "printf failed", "printf '%s\\n' failed >&2", "cat one", "date", "echo failed > /dev/null", "true", ":", "aux=1", "printf -v aux 1", ": $(( aux = 1 ))", "aux=$(date)",
               "echo '::error::failed'", "echo failed | cat", "{ echo failed; date; } >&2", "echo \"$bad\""]


def scripts():
    """(group, what is remembered, the question, the script)"""
    def put(group, first, ways, forms, asks):
        for way in ways:
            for form in forms.values():
                for ask in asks:
                    yield group, way, ask, f"{first}\n{form.format(way)}{ask}\n"
    yield from put("a variable", "bad=0", VARIABLE, ON_FAILURE, ASK_VARIABLE)
    yield from put("a variable, in a trap", "bad=0", [w for w in VARIABLE if "'" not in w and "\n" not in w], {"trap": "trap '{0}' ERR\nset +e\npytest\ntrap - ERR\nset -e\n"}, ASK_VARIABLE)
    yield from put("an empty variable", "bad=", EMPTY, ON_FAILURE, ASK_EMPTY)
    yield from put("a file", ":", A_FILE, ON_FAILURE, ASK_FILE)
    for first, way, ask in SHELL:
        yield from put("the shell itself", first, [way], ON_FAILURE, [ask])
    yield from put("a variable, on success", "bad=1", NOW_GOOD, ON_SUCCESS, ASK_VARIABLE)
    yield from put("a file, on success", ":", PASSED, ON_SUCCESS, ASK_PASSED)
    yield from put("CONTROL", "bad=0", ONLY_PRINTS, ON_FAILURE, ASK_VARIABLE + ASK_FILE)


def bash(script, failing):
    """The exit code, in a fresh folder. GitHub's default shell: bash -e."""
    with tempfile.TemporaryDirectory() as folder:
        for name, content in FILES.items():
            path = os.path.join(folder, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(content)
            if content.startswith("#!"):
                os.chmod(path, 0o755)
        env = {"PATH": f"{folder}/bin:/usr/bin:/bin", "T": str(int(failing)), "HOME": folder}
        return subprocess.run([BASH, "--noprofile", "--norc", "-e", "-c", script], cwd=folder, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=20).returncode


BASH = shutil.which("bash") or "/bin/bash"


def truths(rows):
    def one(row):
        return "never green" if bash(row[3], False) else "noticed" if bash(row[3], True) else "unnoticed"
    with pool.ThreadPoolExecutor(4) as workers:
        return list(workers.map(one, rows))


def judge(scanner, rows, truth):
    """(count per group of what bash and the scanner say, the unsafe scripts)"""
    table, unsafe = collections.defaultdict(collections.Counter), []
    for row, real in zip(rows, truth):
        if real == "never green":
            table[row[0]]["never green in bash"] += 1
            continue
        said = fuzz.says(scanner, row[3], (True, False))
        table[row[0]][real, said] += 1
        if real == "noticed" and said == "unnoticed":
            unsafe.append(row)
    return table, unsafe


def quiet_controls(table):
    """The share of the control scripts, all unnoticed in bash, that the scanner still calls so."""
    of = {k: n for k, n in table["CONTROL"].items() if k[0] == "unnoticed"}
    return of.get(("unnoticed", "unnoticed"), 0), sum(of.values())


def main():
    rows = list(scripts())
    truth = truths(rows)
    table, unsafe = judge(v, rows, truth)
    print(f"{len(rows)} scripts")
    for group, count in table.items():
        print(f"\n{group}: {sum(count.values())}")
        for key, n in sorted(count.items(), key=str):
            text = key if isinstance(key, str) else f"bash {key[0]:<10} scanner {key[1]}"
            print(f"  {n:>5}  {text}{'   <-- UNSAFE' if key == ('noticed', 'unnoticed') else ''}")
    kept, of = quiet_controls(table)
    ways = collections.Counter((group, way) for group, way, _, _ in unsafe)
    print(f"\nunsafe scripts: {len(unsafe)}, from {len(ways)} ways to remember")
    for (group, way), n in ways.most_common(None if "--list" in sys.argv else 12):
        print(f"  {n:>4}  {group}: {way!r}")
    print(f"control scripts still called unnoticed: {kept} of {of} ({kept / of:.1%})")
    return int(bool(unsafe) or kept < 0.8 * of)


if __name__ == "__main__":
    sys.exit(main())
