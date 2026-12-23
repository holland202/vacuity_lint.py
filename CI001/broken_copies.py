"""P8: is every broken copy of the scanner caught, by its own self-test or by bash? And is an unchanged copy left alone?

    python3 CI001/broken_copies.py [SCRIPTS]
"""
import concurrent.futures as pool
import contextlib
import io
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
import fuzz  # noqa: E402

BREAKS = [  # (what is broken, old text, new text)
    ("pipefail is ignored", "Every(env.pipes) if env.pipefail else env.pipes[-1]", "env.pipes[-1]"),
    ("pipefail is always on", "Every(env.pipes) if env.pipefail else env.pipes[-1]", "Every(env.pipes)"),
    ("-e never stops the script", "            raise Leave(1)\n        return status\n\n    def do_group", "            pass\n        return status\n\n    def do_group"),
    ("-e also stops inside if and ||", "quiet = ignore or node.negated", "quiet = node.negated"),
    ("|| runs when the left side succeeds", 'elif self.ok(status) == (sign == "&&"):', "elif self.ok(status):"),
    ("GitHub's default shell has pipefail", "return None if windows else (True, False)", "return None if windows else (True, True)"),
    ("bash -l {0} is taken to have -e", 'flags, options = {"e": False,', 'flags, options = {"e": True,'),
    ("$? is always 0", 'return ("0" if self.ok(env.last) else FAILED), False', 'return "0", False'),
    ("PIPESTATUS is always 0", 'return ("0" if self.ok(env.pipes[int(which.group(1))]) else FAILED), False', 'return "0", False'),
    ("an unknown value counts as the same in both runs", "        if env is None or not raw:\n            return ()", "        return ()"),
    ("exit in a subshell ends the step", "        except (Leave, Return) as end:\n            return end.args[0]\n        except Loop:\n            return 0\n\n    def put",
     "        except Loop:\n            return 0\n\n    def put"),
    ("set +e is not seen", 'env.e = on or "e" in self.always', "env.e = True"),
    ("a negated command keeps its status", "return Opposite(status) if not isinstance(status, int) else int(status == 0)", "return status"),
    ("a comment after || true hides it", "        node.end = node.commands[-1].end\n", "        node.end = self.i\n"),
    ("a finding exits 0", '    if any(row["verdict"] == "unnoticed" for row in report["checks"]):\n        return 1', "    pass"),
    ("a file it could not read exits 0", '    if report["unread"] or not report["files"]:', "    if False:"),
    ("the quiet tools are forgotten", 'QUIET.get(tool, lambda a: None)(args)', "None"),
    ("continue-on-error is not seen", 'alone = str(step.get("continue-on-error", "")).lower() == "true" or', "alone = False and"),
    ("a Windows step is judged as if it were bash", 'elif "windows" in str(label).lower():', "elif False:"),
    ("a later step that reads the log is not seen", "read = [t for t in traces if t in later]", "read = []"),
    ("a later step that reads the outcome is not seen", "if alone and ident and re.search(", "if False and re.search("),
    ("a result passed on to later steps is not seen", 'and ident and f"steps.{ident}.outputs" in whole)', "and False)"),
    ("the job's default shell is not seen", "for node in (job, flow):", "for node in (flow,):"),
    ("a trap counts only if its own text says exit", "        if not self.leaves_alone(Shell(text).script(), TIDIES if when <= {\"EXIT\", \"0\"} else PRINTS, env):",
     "        if \"exit\" in text:"),
    ("in a pipe, -e is taken to end the whole step", "        if sure and not self.failing and not self.sheltered:", "        if sure and not self.failing:"),
    ("a function that a trap calls is not read", "                if depth > 5 or not self.leaves_alone(env.functions[first], names, env, depth + 1):", "                if False:"),
    ("a matrix of Windows is taken for Linux", 'if values and all("windows" in value.lower() for value in values):', "if False:"),
]


def load(source, name):
    module = types.ModuleType(name)
    module.__file__ = os.path.join(os.path.dirname(HERE), "vacuity_ci.py")
    exec(compile(source, name, "exec"), module.__dict__)
    return module


def main():
    total = int(sys.argv[1]) if len(sys.argv) > 1 else 1500
    with open(os.path.join(os.path.dirname(HERE), "vacuity_ci.py"), encoding="utf-8") as handle:
        source = handle.read()
    scripts = [fuzz.make(seed) for seed in range(700000, 700000 + total)]
    with pool.ThreadPoolExecutor(4) as workers:
        bash = list(workers.map(lambda s: fuzz.truth(*s), scripts))

    def judge(module):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            try:
                bad = module.selftest()
            except Exception as problem:  # noqa: BLE001  a crash counts as caught, and is named as one
                return "crash: " + repr(problem)[:60], None
        fails = out.getvalue().count("[FAIL]")
        against = sum(fuzz.compare(fuzz.says(module, *s), b).startswith("scanner") for s, b in zip(scripts, bash))
        return (fails if bad else 0), against

    base = judge(load(source, "unchanged"))
    print(f"{'unchanged copy':<52} self-test failures {base[0]:<4} disagreements with bash {base[1]}")
    survived = 0
    for name, old, new in BREAKS:
        if source.count(old) != 1:
            raise SystemExit(f"{name}: its text stands {source.count(old)} times in the scanner, not once")
        fails, against = judge(load(source.replace(old, new), "broken"))
        caught = bool(fails) or against > base[1]
        survived += not caught
        print(f"{name:<52} self-test failures {fails!s:<4} disagreements with bash {against!s:<5} {'caught' if caught else 'SURVIVED'}")
    control = base[0] == 0
    print(f"\n{len(BREAKS) - survived} of {len(BREAKS)} broken copies caught; unchanged copy {'left alone' if control else 'WRONGLY CAUGHT'}")
    return int(bool(survived) or not control)


if __name__ == "__main__":
    sys.exit(main())
