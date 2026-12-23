"""Random scripts: does vacuity_ci follow them the way bash does?   python3 CI001/fuzz.py [HOW_MANY] [SEED]

Each script holds one check (`pytest`) and up to three other commands (u1, u2, u3). Bash runs it with every combination of outcomes for those, once with
the check passing and once with it failing. Only bash exists while they run: every command is a stand-in that returns what it is told to.
"""
import concurrent.futures as pool
import itertools
import os
import random
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import vacuity_ci as v  # noqa: E402

# echo prints nothing here: into a pipe that nobody reads, a real echo sometimes dies of SIGPIPE (17 of 300 tries), which has nothing to do with the check
STAND_IN = 'echo() { :; }\ncommand_not_found_handle() { case "$1" in pytest) return "$T";; u1) return "$U1";; u2) return "$U2";; u3) return "$U3";; esac; return 99; }\n'


class Maker:
    def __init__(self, rng):
        self.r, self.spare, self.target = rng, ["u1", "u2", "u3"], True

    def leaf(self):
        r = self.r
        if self.target and r.random() < 0.35:
            self.target = False
            keep = r.choice(["a+=(1)", "n=$((n+1))", "(( n++ ))", "n=1", 's="$s bad"', "x=1", "x=$?"])
            return r.choice(["pytest"] * 4 + [f"pytest || {keep}", f"pytest || {keep}", f"if ! pytest; then\n{keep}\nfi"])
        if self.spare and r.random() < 0.3:
            return self.spare.pop(0)
        return r.choice(["true", "false", "echo x", ":", "x=$?", "x=1", "x=0", '[ "$x" = 0 ]', "[ $? -ne 0 ]", "[[ $x != 0 ]]", "(( x ))", "exit $x", "exit 0",
                         "exit 1", "exit", "set +e", "set -e", "set -o pipefail", "set +o pipefail", '[ -n "$x" ]', "x=${PIPESTATUS[0]}", "test $x -eq 0", "a+=(1)", "[ ${#a[@]} -gt 0 ]", "[ ${#a[@]} -eq 0 ]", "n=$((n+1))",
                         "(( n++ ))", "[ $n -gt 0 ]", "[ $n -eq 0 ]", "exit $n", 's="$s bad"', '[ -z "$s" ]', '[[ -n $s && $n -gt 0 ]]', "(( n == 0 ))"])

    def simple(self, depth):
        if depth and self.r.random() < 0.12:
            return self.r.choice(["x=$( %s)", 'echo "$( %s)"', "export y=$( %s)"]) % self.block(depth - 1, 2)
        return self.leaf()

    def command(self, depth):
        r = self.r
        if not depth or r.random() < 0.55:
            return self.simple(depth)
        kind = r.choice(["if", "if", "ifnot", "for", "sub", "group", "while", "until", "case", "func"])
        inner = lambda n=2: self.block(depth - 1, n)  # noqa: E731
        if kind in ("if", "ifnot"):
            test = ("! " if kind == "ifnot" else "") + self.command(0)
            return f"if {test}; then\n{inner()}\n" + (f"else\n{inner()}\n" if r.random() < 0.6 else "") + "fi"
        if kind == "for":
            return f"for i in a; do\n{inner()}\n" + (r.choice(["break\n", "continue\n"]) if r.random() < 0.2 else "") + "done"
        if kind in ("while", "until"):
            return f"{kind} {self.command(0)}; do\n{inner()}\nbreak\ndone"
        if kind == "case":
            return f'case "$x" in\n0) {inner(1)};;\n1) {inner(1)};;\n*) {inner(1)};;\nesac'
        if kind == "func":
            name = f"f{r.randrange(1000)}"
            return f"{name}() {{\n{inner()}\n" + (r.choice(["return 1\n", "return\n", "return 0\n"]) if r.random() < 0.3 else "") + f"}}\n{name}"
        return f"(\n{inner()}\n)" if kind == "sub" else f"{{\n{inner()}\n}}"

    def pipeline(self, depth):
        commands = [self.command(depth) for _ in range(2 if self.r.random() < 0.15 else 1)]
        if any("() {" in c for c in commands) and len(commands) > 1:
            commands = commands[:1]
        return ("! " if self.r.random() < 0.06 and "() {" not in commands[0] else "") + " | ".join(commands)

    def statement(self, depth):
        out = self.pipeline(depth)
        while self.r.random() < 0.25 and "() {" not in out:
            more = self.pipeline(depth)
            if "() {" in more:
                break
            out += self.r.choice([" && ", " || "]) + more
        return out

    def block(self, depth, most):
        return "\n".join(self.statement(depth) for _ in range(self.r.randint(1, most)))


def bash(script, flags, values, cage):
    path = os.path.join(cage, "script")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(script)
    args = ["/bin/bash", "--noprofile", "--norc"] + (["-e"] if flags[0] else []) + (["-o", "pipefail"] if flags[1] else []) + [path]
    env = dict(zip(("T", "U1", "U2", "U3"), map(str, values)), BASH_ENV=os.path.join(cage, "env"), PATH="/nowhere", x="0")
    return subprocess.run(args, env=env, cwd=cage, stdin=subprocess.DEVNULL, capture_output=True, timeout=10).returncode


HANDLERS = ["x=1", "n=1", "n=$((n+1))", "a+=(1)", "s=bad", "echo x", ":", "exit 1", "exit 0", "exit $x", '[ "$x" = 0 ]', "[ $n -eq 0 ]", "set -e", "set +e", "false"]


def trapped(seed, script):
    """One script in five gets a trap in front of a line of its own (Amendment 2). Drawn apart, so that the script of a seed stays what it was without one."""
    rng = random.Random(f"trap-{seed}")
    if rng.random() >= 0.2:
        return script
    handler, start, rest = rng.choice(HANDLERS), *script.split("\n", 1)
    when = rng.choice(["ERR", "ERR", "EXIT", "EXIT", "DEBUG", "ERR EXIT"])
    if rng.random() < 0.3:
        return f"{start}\nh() {{\n{handler}\n}}\ntrap h {when}\n{rest}"
    return f"{start}\ntrap '{handler}' {when}\n{rest}"


def make(seed):
    """One random script that holds one check, and the shell flags to start it with."""
    rng = random.Random(seed)
    while True:
        maker = Maker(rng)
        script = "x=0; n=0; s=; a=()\n" + maker.block(2, 5)
        if rng.random() < 0.4:  # often end on what was kept, the way real scripts do
            script += "\n" + rng.choice(["[ ${#a[@]} -eq 0 ]", "if [ ${#a[@]} -gt 0 ]; then\nexit 1\nfi", "[ $n -eq 0 ]", "exit $n", '[ -z "$s" ]',
                                         "if (( n > 0 )); then\nexit 1\nfi", "exit $x", '[[ -z $s && $n -eq 0 ]]'])
        if script.count("pytest") == 1:
            return trapped(seed, script), rng.choice([(True, False), (True, False), (True, True), (False, False)])


def says(scanner, script, flags):
    try:
        tree = scanner.Shell(script).script()
        target = [n for n, _ in scanner.inside(tree) if n.kind == "simple" and n.words and n.words[0].raw == "pytest"][0]
        return scanner.follow(script, tree, target, (), flags)
    except scanner.Unreadable:
        return "cannot tell"


def truth(script, flags):
    """What bash does, over every combination of outcomes of the other commands."""
    used, green = [f"u{n}" in script for n in (1, 2, 3)], False
    with tempfile.TemporaryDirectory() as cage:
        with open(os.path.join(cage, "env"), "w", encoding="utf-8") as handle:
            handle.write(STAND_IN)
        for others in itertools.product(*[(0, 1) if u else (0,) for u in used]):
            if bash(script, flags, (0, *others), cage) == 0:
                green = True
                if bash(script, flags, (3, *others), cage) != 0:
                    return "noticed"
    return "unnoticed" if green else "never green"


def compare(mine, bash_says):
    if mine == "cannot tell":
        return mine
    if bash_says == "never green":
        return "never green in bash"
    return "same" if ("noticed" if mine in ("noticed", "depends") else "unnoticed") == bash_says else f"scanner {mine}, bash {bash_says}"


def one(seed):
    script, flags = make(seed)
    return compare(says(v, script, flags), truth(script, flags)), script, flags


def main():
    total, seed = int(sys.argv[1]) if len(sys.argv) > 1 else 2000, int(sys.argv[2]) if len(sys.argv) > 2 else 20261223
    count, shown = {}, {}
    with pool.ThreadPoolExecutor(4) as workers:
        for result in workers.map(one, range(seed, seed + total)):
            count[result[0]] = count.get(result[0], 0) + 1
            if result[0] not in ("same", "cannot tell", "never green in bash"):
                shown.setdefault(result[0], []).append(result)
    print(count)
    for kind, cases in shown.items():
        for _, script, flags in sorted(cases, key=lambda c: len(c[1]))[:3]:
            print(f"---- {kind}   flags {flags}\n{script}")
    return int(any(kind.startswith("scanner unnoticed") for kind in count))


if __name__ == "__main__":
    sys.exit(main())
