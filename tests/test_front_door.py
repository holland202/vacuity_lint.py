"""The front page must keep telling the truth: what README.md shows is what the tool prints, and the ways in it offers exist."""
import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as handle:
        return handle.read()


class FrontDoor(unittest.TestCase):
    def run_demo(self, scanner=os.path.join(ROOT, "vacuity_lint.py")):
        """The README's demo, run for real. Returns the two console transcripts."""
        with tempfile.TemporaryDirectory() as folder:
            os.mkdir(os.path.join(folder, "demo"))
            with open(os.path.join(folder, "demo", "verify_math.py"), "w", encoding="utf-8") as handle:
                handle.write('print("[FAIL] the math is wrong")\n')
            out = []
            for command in (["demo/verify_math.py"], [scanner, "demo"]):
                done = subprocess.run([sys.executable, *command], cwd=folder, capture_output=True, text=True)
                out.append(done.stdout + f"exit {done.returncode}")
            return out

    def shown(self):
        blocks = re.findall(r"```console\n\$ [^\n]*\n(.*?)\n```", read("README.md"), re.S)
        self.assertEqual(len(blocks), 2, "the README should show exactly two transcripts")
        return blocks

    @staticmethod
    def tidy(text):
        return [line.rstrip().replace("\\", "/") for line in text.strip().splitlines() if line.strip()]

    def test_readme_demo_is_real(self):
        for real, shown in zip(self.run_demo(), self.shown()):
            self.assertEqual(self.tidy(real), self.tidy(shown))

    def test_this_test_can_fail(self):
        """A scanner that prints something else must not match the README."""
        with tempfile.TemporaryDirectory() as folder:
            fake = os.path.join(folder, "fake.py")
            with open(fake, "w", encoding="utf-8") as handle:
                handle.write('print("no vacuous verification found")\n')
            self.assertNotEqual(self.tidy(self.run_demo(fake)[1]), self.tidy(self.shown()[1]))

    def test_the_hook_and_the_action_name_things_that_exist(self):
        entry = re.search(r"^  entry: (\S+)$", read(".pre-commit-hooks.yaml"), re.M).group(1)
        self.assertRegex(read("pyproject.toml"), rf'(?m)^{re.escape(entry)}\s*=')
        script = re.search(r"\$GITHUB_ACTION_PATH/(\S+?)\"", read("action.yml")).group(1)
        self.assertTrue(os.path.isfile(os.path.join(ROOT, script)))

    def test_the_ci_example_is_real(self):
        flow = "on: push\njobs:\n  t:\n    runs-on: ubuntu-latest\n    steps:\n" + "\n" * 8 + "    - run: pytest -q | tee test.log\n"
        with tempfile.TemporaryDirectory() as folder:
            os.makedirs(os.path.join(folder, ".github", "workflows"))
            with open(os.path.join(folder, ".github", "workflows", "test.yml"), "w", encoding="utf-8") as handle:
                handle.write(flow)
            done = subprocess.run([sys.executable, os.path.join(ROOT, "vacuity_ci.py"), "."], cwd=folder, capture_output=True, text=True)
        self.assertEqual(done.returncode, 1)
        shown = read("README.md").split("$ vacuity-ci path/to/project\n\n")[1].split("\n```")[0]
        self.assertIn(shown, done.stdout.replace("./.github", ".github").replace("\\", "/"))

    def test_both_ways_in_are_pinned_to_one_commit(self):
        pins = re.findall(r"(?:rev: |vacuity_lint\.py@)(\S+)", read("README.md"))
        self.assertEqual(len(pins), 2)
        self.assertEqual(len(set(pins)), 1)
        self.assertRegex(pins[0], r"^[0-9a-f]{40}$")


if __name__ == "__main__":
    unittest.main()
