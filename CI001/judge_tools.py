"""J3: which checkers exit 0 even when they find a problem? The real tools, each on a file with a planted problem of the kind it looks for.

    python3 CI001/judge_tools.py            tools are looked up on PATH; one that is missing is reported as NOT RUN
"""
import os
import shutil
import subprocess
import sys
import tempfile

FILES = {
    "bad.c": "int main(void) { int a[2]; a[5] = 1; return a[5]; }\n",
    "ugly.c": "int   main( void ){return    0;}\n",
    "ugly.py": "import sys\nimport os\nx = {  'a':1 }\nprint(os,sys,x)\n",
    "secret.py": "password = eval(input())\n",
    "rule.yml": "rules:\n- id: no-eval\n  pattern: eval(...)\n  message: eval\n  languages: [python]\n  severity: ERROR\n",
    ".github/workflows/bad.yml": "on: pull_request_target\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n    - uses: actions/checkout@v4\n"
                                 "    - run: echo ${{ github.event.pull_request.title }}\n",
    "image/Dockerfile": "FROM ubuntu:latest\nRUN apt-get update\nUSER root\nEXPOSE 22\n",
    "a.sh": "#!/bin/sh\necho $1\nrm $2/*\n",
}
# (command, the exit code registered in PREREG.md: 0, or None for any code but 0, words its output must hold to show that it did find the problem)
ROWS = [
    ("cppcheck bad.c", 0, "out of bounds"), ("cppcheck --error-exitcode=1 bad.c", None, "out of bounds"),
    ("clang-format --dry-run ugly.c", 0, "formatt"), ("clang-format --dry-run --Werror ugly.c", None, "formatt"),
    ("black --diff ugly.py", 0, "would reformat"), ("black --check ugly.py", None, "would reformat"),
    ("isort --diff ugly.py", 0, "+import os"), ("isort --check-only ugly.py", None, "ERROR"),
    ("autopep8 --diff ugly.py", 0, "+print(os, sys, x)"), ("autopep8 --diff --exit-code ugly.py", None, "+print(os, sys, x)"),
    ("semgrep scan --config rule.yml secret.py", 0, "no-eval"), ("semgrep scan --error --config rule.yml secret.py", None, "no-eval"),
    ("zizmor --offline --format sarif .github/workflows/bad.yml", 0, "template-injection"), ("zizmor --offline .github/workflows/bad.yml", None, "template-injection"),
    ("trivy config --skip-check-update image", 0, "DS-0002"), ("trivy config --skip-check-update --exit-code 1 image", None, "DS-0002"),
    ("find . -name '*.sh' -exec shellcheck {} \\;", 0, "SC2086"), ("find . -name '*.sh' -exec shellcheck {} +", None, "SC2086"),
]
VERSION = {"trivy": ["trivy", "--version"], "zizmor": ["zizmor", "--version"]}


def main():
    wrong = 0
    env = dict(os.environ, SEMGREP_SEND_METRICS="off", SEMGREP_ENABLE_VERSION_CHECK="0", NO_COLOR="1")
    print(f"{'command':<62} {'expected':<9} {'exit':<5} {'found it':<9} verdict")
    with tempfile.TemporaryDirectory() as folder:
        for name, content in FILES.items():
            path = os.path.join(folder, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(content)
        tools = []
        for command, expected, sign in ROWS:
            tool = "shellcheck" if command.startswith("find") else command.split()[0]
            if not shutil.which(tool):
                print(f"{command:<62} {'':<9} {'':<5} {'':<9} NOT RUN ({tool} is not installed)")
                continue
            tools += [tool] if tool not in tools else []
            done = subprocess.run(command, shell=True, cwd=folder, env=env, capture_output=True, text=True, timeout=300)
            found = sign.lower() in (done.stdout + done.stderr).lower()
            held = found and (done.returncode == 0) == (expected == 0)
            wrong += not held
            print(f"{command:<62} {'0' if expected == 0 else 'not 0':<9} {done.returncode:<5} {'yes' if found else 'NO':<9} {'as registered' if held else 'DIFFERS'}")
            if not found:
                print("   ", (done.stdout + done.stderr).strip()[-600:].replace("\n", "\n    "))
        print()
        for tool in tools:
            done = subprocess.run([tool, "--version"], capture_output=True, text=True, env=env, timeout=120)
            lines = [x for x in (done.stdout + done.stderr).splitlines() if any(c.isdigit() for c in x)]
            print(f"{tool}: {lines[0].strip() if lines else 'version unknown'}")
    print(f"\n{wrong} rows differ")
    return int(bool(wrong))


if __name__ == "__main__":
    sys.exit(main())
