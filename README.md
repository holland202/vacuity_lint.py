<p align="center">
  <img src="assets/vacuity-lint-mark.svg" alt="Vacuity Lint: a checkmark under inspection" width="112">
</p>

# vacuity-lint

**Finds checks that cannot fail.**

A green check means one of two things: everything is fine, or that check was never able to go red. This tool looks for the second kind:
`verify_*.py` scripts, gates and self-tests that report success whatever they find.

## See it in ten seconds

Python 3.10 or newer. No other packages.

```sh
pip install "git+https://github.com/holland202/vacuity_lint.py"

mkdir demo
echo 'print("[FAIL] the math is wrong")' > demo/verify_math.py
```

Run the check. It finds a problem, says so, and still reports success, so CI stays green:

```console
$ python demo/verify_math.py; echo "exit $?"
[FAIL] the math is wrong
exit 0
```

Run vacuity-lint on it:

```console
$ vacuity-lint demo; echo "exit $?"
python files scanned    : 1
verification-shaped     : 1
findings                : 1
declared intentional    : 0

PRINTS_FAIL_ONLY  (1)
  demo/verify_math.py
      contains failure text 1x but has no assert, raise, or nonzero exit

exit 1
```

Then try your own project: `vacuity-lint path/to/project`. **0** means it looked and found nothing, **1** that it found something, **2** that it
could not look. It never runs the code it reads and sends nothing anywhere.

## Use it on every commit

With [pre-commit](https://pre-commit.com), in `.pre-commit-config.yaml`:

```yaml
repos:
  - repo: https://github.com/holland202/vacuity_lint.py
    rev: 721d57d5b0fca424490090a3ac1d515157255f3b
    hooks:
      - id: vacuity-lint
```

Or in GitHub Actions:

```yaml
- uses: actions/checkout@v4
- uses: holland202/vacuity_lint.py@721d57d5b0fca424490090a3ac1d515157255f3b
  with:
    paths: .
```

## New: would your CI notice?

A check can be perfect and still protect nothing, because the workflow line that runs it throws the result away. `vacuity-ci` reads your GitHub Actions
files and finds those lines. It comes with the same install and never runs what it reads.

```text
$ vacuity-ci path/to/project

.github/workflows/test.yml:14
    pytest -q | tee test.log
    If pytest fails here, the step still passes: a pipe reports only its last command, unless pipefail is on.
    Fix: add `shell: bash` to the step, or `set -o pipefail` above the command.
```

It keeps apart what the author said out loud (`|| true`, `continue-on-error`) and what nobody said. Tested against real bash on real workflows: in the 500
most downloaded Python packages it found three projects with a check whose failure would go unnoticed, and half of its first findings were false alarms.
Both stories, and a table of checkers that exit 0 even when they find something, are in [CI001/RESULTS.md](CI001/RESULTS.md).

## What it is, and what it is not

- **It looks at files that are run as checks:** scripts, gates, self-tests, CI helpers. For a pytest or unittest suite,
  [falsegreen](https://pypi.org/project/falsegreen/) is broader. [PRIOR_ART.md](PRIOR_ART.md) says what came first and what overlaps.
- **It misses the harder half.** Of the four real defects that started it, it caught two. A check that *has* a way to fail, but can never reach
  it, looks fine to this tool. See [what it does not detect](#what-it-does-not-detect--measured-not-estimated).
- **A finding is a reason to look,** not proof that the code is wrong.
- **One outside person has tested it so far:** [IE1](independent/IE1/), with cases he wrote himself. It behaved as documented, blind spots included.
  More are welcome: a false alarm or a miss, with the smallest file that shows it, is the best thing you can send.
- **License:** free for individuals, nonprofits, schools, research, and organizations with fewer than 100 people and under US$1M revenue. Others need a
  [commercial license](COMMERCIAL.md) for production use. Trying it out is free for everyone. The controlling text is [LICENSE](LICENSE) (BSL 1.1);
  version 1.1.0 and earlier are MIT.

---

## More ways to install

To install from a checkout of this repository:

```sh
python3 -m pip install .
vacuity-lint --selftest
vacuity-lint ./your-python-project
```

It is also a single file with no dependencies, so `python3 vacuity_lint.py ./your-python-project` works without installing anything.

## JSON diagnostics (v1.1.0)

Use the **same scanner and exit codes** with machine-readable output:

```sh
vacuity-lint --version
vacuity-lint ./your-python-project --format json
```

The JSON includes file counts, an array of findings with stable rule IDs
(e.g. `VL002` for `PRINTS_FAIL_ONLY`), severity/category labels,
and reason-bearing intentional suppressions. It does **not** fabricate a
line number for its file-level findings. JSON output is also provided for
empty scans, which still exit **2**. Missing roots, unreadable directories,
and files that cannot be read produce `status: "analysis_error"`, named
`coverage_errors`, and exit **2**, even when another root was scanned.
Any findings from the partial scan remain in the report. Syntax errors
retain the historical VL005 finding and exit **1** unless a coverage error
also occurred.

Python encoding declarations and UTF-8 BOMs are honored. Invalid encodings
or undecodable source bytes are reported as VL005 (`UNPARSEABLE`), with
exit **1**, rather than replacing bytes and scanning altered source.

Use [RULES.md](RULES.md) for precise triggers, examples, rule metadata and
limitations. CI can enforce the existing code `1`, or capture and review it
as an advisory report; the tool does not provide a configurable
`--fail-on` override in this release. An `UNPARSEABLE` finding means
analysis was incomplete and is categorized separately from heuristic warnings.

This detector intentionally **does not** prove tests are correct, detect
all logically unreachable failure branches, or replace mutation testing.
See [RELEASE.md](RELEASE.md) for release acceptance and [LICENSE](LICENSE) for
reuse terms.


## How it works

**Operationally:** it flags runnable, verification-shaped Python files that contain no *recognized* failure mechanism. A clean scan does **not** establish that tests are collected, that assertions are effective, or that failure paths are reachable. See [Limitations](#limitations).

A test suite that always passes, a `verify_*.py` that prints
`MATH IS WRONG - STOP` and then exits 0, a `test_*.py` containing no test
functions — these report success to whatever calls them regardless of what
they discover. CI goes green. A `make` target succeeds. Nobody finds out.

`vacuity_lint.py` is a single file, AST-based, zero dependencies. It exits
with three exit codes, so a caller can tell looking from finding: **0**
looked and found nothing, **1** looked and found something, **2** could not
look. The third exists because an earlier version, run on a tree with no
Python files, printed a clean bill of health for a tree it never read.

```
python3 vacuity_lint.py .            # scan a tree
python3 vacuity_lint.py --selftest   # 20 checks, exit 1 on any failure
```

Example output:

```
python files scanned    : 19          verification-shaped     : 5
findings                : 1           declared intentional    : 1

  [intentional] ./tests/test_governance_loop.py
      reads live device temperature via ThermalMonitor, so its verdict
      depends on how warm the phone is; deliberately excluded from
      run_all_tests.py

PRINTS_FAIL_ONLY  (1)
  ./calibrate_thermal.py   prints failure text 1x but has no assert,
                           raise, or nonzero exit
```

(Pasted from a 2.0.0 run. Since IE1-A the VL002 message reads `contains failure
text …`, because the rule counts any failure string constant, docstrings
included; nothing has to be printed. See [IE1A/](IE1A/).)

## Also in this repository

`vacuity_lint.py` is one of six artifacts here. The other five exist
because the first one is not enough.

| | |
|---|---|
| `vacuity_lint.py` | Finds gates with no fail path. Static, AST-based. |
| `mutation_probe.py` | Asks the question the linter cannot: does the verdict actually *depend* on the logic it claims to check? Mutates the target and reports KILLED, SURVIVED, or CRASHED. A mutant that makes the target die to an uncaught exception has not been *detected* by it, so CRASHED is excluded from both sides of the score. |
| `suite_mutation_probe.py` | The two-file version of that question: mutates a *runtime module* and runs a *separate test suite* as the judge. If the code breaks, does the suite notice? It reports KILLED, SURVIVED, SURVIVED_OUT (the output changed but the exit code did not) and NOT_EXERCISED (the suite never ran that line), with the denominator and a 95% interval. Imports its operators from `mutation_probe.py`. Self-tested; see [SMP001/](SMP001/). ChatGPT's independent review found it could overwrite or delete user files and could not restore CRLF sources; fixed in [SMP002/](SMP002/). |
| `provenance_audit.py` | Measures whether a repository can say who wrote its verification code, under a five-tier evidence hierarchy frozen in code. Tier 5, "inferred from coding style", is inadmissible by construction, so the measurement cannot become circular. A low score is a result, not a build failure, so it exits 0 either way. |
| `repeatability_probe.py` | Runs a command repeatedly and retains each exit code and output hash. Separates consistent pass, consistent failure, changing exits and incomplete measurement. Six deterministic controls; see [REPEATABILITY.md](REPEATABILITY.md) for use and limitations. Experimental, POSIX only, run from a checkout. |
| `E15/PREREG.md` | Original frozen three-arm prevalence registration, pinned to `e549dbf`. Status remains REGISTERED, NOT RUN. The instrument-freeze deviation is recorded separately in [E15/DEVIATIONS.md](E15/DEVIATIONS.md); the development scanner is not substituted for that instrument. |

Each of the five tools ships a self-test that proves it can return **more than one
verdict**, under fixtures that force each answer in turn. A detector stuck on one answer is the defect this repository exists
to find, and that applies to these tools first.

## A third category, found 2026-09-11

The taxonomy below splits vacuity into Type A (no fail path) and Type B (a
fail path that cannot fire). A third kind turned up in another repository,
and `vacuity_lint.py` is blind to it by definition:

**a gate whose verdict is redrawn on every run.**

An assertion required that an estimator win at least 40 of 100 trials, and
drew those 100 trials from an unseeded generator. CI had passed it 45 times.
Measured over 60 executions of identical code, the statistic ranged 31 to 62
and fell below the threshold twice. This tool had scanned that repository and
reported it clean, correctly by its own definition: the assert was present,
it could raise, the exit code was wired. It was simply not asking the same
question twice.

The static scanner still does not detect this category. The experimental
[repeatability probe](REPEATABILITY.md) now checks for observed exit-code
changes by executing a command several times. A consistent finite sample
does not establish determinism, and changing state can also change a verdict.

## Why this exists

On 2026-07-26 four independent codebases were found to contain a verification
construct that could not fail. Different authors, different AI models, written
in different months. Nobody had noticed, because the failure path in each had
never been taken — so nobody discovered it could not be reported.

That is the whole mechanism. **A gate you have never seen fail is not evidence
that anything passed.**

Two months later the same defect turned up again in a second copy of a file
that had already been fixed elsewhere. Fixing a file does not fix its copies.

## What it detects

| Finding | Meaning |
|---|---|
| `NO_FAIL_PATH` | Verification-shaped and runnable, but contains no `assert`, no `raise`, no non-zero exit, and no `def test_` |
| `PRINTS_FAIL_ONLY` | Contains a failure-text string constant while having no fail path. The string need not be printed. Matched case-insensitively against exactly: `[fail]`, `fail:`, `failed`, `[error]`, `mismatch`, `does not match`. Bare "FAIL", "ERROR" or "WRONG" do **not** match, so `print("MATH IS WRONG - STOP")` is reported as `NO_FAIL_PATH`, not here |
| `UNCOLLECTABLE_TEST` | Named `test_*.py` but declares no test functions. Run alone, pytest collects nothing and exits 5; inside a larger suite the run stays green while this file contributes no tests |
| `ALWAYS_EXITS_ZERO` | Every exit in the file is `exit(0)` |
| `UNPARSEABLE` | Did not parse — reported, never silently skipped |

A file counts as **verification-shaped** only if it both looks like a check
(by name, or by declaring `def test_`) *and* is actually runnable — it has a
`__main__` guard, a module-level call, or test functions. Library modules that
merely happen to be called `something_gate.py` are not tests and are not
flagged.

## What it does NOT detect — measured, not estimated

The original four defects split into two kinds:

- **Type A — no fail path exists.** Statically detectable. This tool finds these.
- **Type B — a fail path exists but cannot fire.** A marker that is defined but
  never written; a boolean branch that is dead because one condition implies
  another. Needs reachability analysis.

The four split exactly 2 / 2, and **this tool caught 2 of 4**: both Type A
cases and neither Type B case. That is four cases, not a detection rate — and
Type B is the harder half.

Do not describe this as catching the pattern. It catches half of it. The blind
spot is encoded as selftest **P12**, so it is a documented property rather than
an omission:

```
[PASS] P12 documented blind spot: unreachable fail path not caught
```

## The suppression marker, and why it works the way it does

Some flagged files are deliberate. A test that reads live hardware temperature
has a machine-dependent verdict and may be excluded from a suite on purpose.
The tool cannot know that, so it would re-report it forever.

```python
# vacuity-lint: intentional - reads live device temperature, so its verdict depends on ambient conditions
```

The recorded reason is the text after the marker on that one comment line. A comment on the next line is ordinary prose and is not part of the recorded reason.

**A bare marker with no stated reason does not suppress anything.** That is
selftest P16, and it is the point of the design: the mechanism forces the
justification into the file instead of handing you a mute button. Suppressed
cases are printed under *declared intentional* with their reason attached, so
they stay visible and the open count can converge to zero honestly.

Only Python comment tokens declare a suppression. Marker text in strings
or docstrings does not suppress a finding. A reason applies to the comment
line itself; it is not taken from source on a following line.

## Self-test

20 checks. Run them before trusting a single finding.

```
P1  test_*.py with no test funcs -> UNCOLLECTABLE_TEST
P2  prints FAIL, no fail path -> PRINTS_FAIL_ONLY
P3  verification shape, exit 0 only -> flagged
P4  real pytest test -> no finding
P5  conditional nonzero exit -> no finding
P6  dynamic exit expression -> no finding
P7  ordinary module is not verification -> no finding
P8  assert counts as a fail path -> no finding
P9  clean tree yields zero findings (tool can find nothing)
P10 defective tree yields findings (tool can find something)
P11 syntax error reported, not silently skipped
P12 documented blind spot: unreachable fail path not caught
P13 library module named *_gate.py, no __main__ -> no finding
P14 test_*.py that exits nonzero is not UNCOLLECTABLE
P15 marker WITH a reason suppresses the finding
P16 bare marker with NO reason does NOT suppress
P17 suppression is recorded, not silent
P18 suppression in one file does not affect another
P19 tree with no python files -> exit 2, not a clean bill
P20 tree with a clean python file -> still exit 0

20/20 checks passed
```

P9/P10 and P19/P20 are the two anti-vacuity pairs, and they are not decoration: a detector
must be shown capable of returning *nothing* on a clean tree and *something* on
a defective one. Without both, this tool would be an instance of the defect it
looks for.

## Measurements

Run across 13 repositories belonging to one author. Every number below was
produced by this tool; each stage is reported because the corrections matter
more than the final figure.

| Stage | Findings | Note |
|---|---:|---|
| First pass | 21 | across 6 of 13 repos |
| After precision fixes | 13 | a 38% cut — see below |
| Counted as distinct files | 12 files | one file produced two findings |

**Two precision bugs, found by hand-checking rather than by the tool.** Of the
7 findings in one repository, 5 were false positives. Cause (a): library
modules matched on filename alone, so `*_gate.py` modules were judged as tests
— fixed by requiring executability. Cause (b): `UNCOLLECTABLE_TEST` fired on
runnable scripts that correctly exit non-zero — now suppressed when a fail path
exists. Both true positives survived the tightening. P13 and P14 are the
regression guards.

**Two predictions were registered before running, and both were refuted:**

1. "Findings in at least half the repos" → 6 of 13 (46%). Refuted, narrowly.
2. "Under 10 findings total after the fixes" → 13. Refuted.

Both are kept. They are the reason the numbers above are worth anything.

A separate clean-room reimplementation was later written to compare this
author's repositories against ten popular human-authored ones. **Its numbers
are not comparable to the figures above** — different instrument, different
thresholds — and it is not distributed here. The one durable result from that
experiment is worth stating anyway: the interesting difference was not the
finding *rate* but the *denominator*. The control repositories averaged 34.7
verification-shaped files each; these averaged 1.2. The problem was mostly not
that gates failed, but that there were almost none to fail.

## Suggested use

As a pre-commit step. The strongest argument for it: the tool flagged a file
that two people had committed the previous day, on a day they had spent fixing
three other instances of exactly this defect. Knowing about the pattern is not
sufficient protection against it.

```
vacuity-lint .              # or, without installing: python3 vacuity_lint.py .
```

Exit code 1 on findings is what blocks the commit or CI step. In a script
with several commands, keep that code: `vacuity-lint . || exit "$?"`.

Do not append `|| echo "..."`. A successful `echo` turns the scanner's 1 back
into 0, so the step passes while printing a warning — the exact defect this
tool looks for. This repository's own CI made that mistake until 2026-08-14
(see the comment in `.github/workflows/gate.yml`).

*Corrected 2026-10-16:* this section previously recommended
`python3 vacuity_lint.py . || echo "verification that cannot fail - fix or mark intentional"`.
On a tree the scanner flags (exit 1), that command exits 0.

## Limitations

- Python only.
- Static analysis. Nothing is executed, so a fail path that exists but is
  unreachable is not caught — see P12.
- Heuristic notion of "verification-shaped". A check named in a way the
  heuristic does not recognise will be missed.
- Filenames matter to it, which means unusual project layouts may need the
  suppression marker more than tidy ones.
- A `test_*` function whose body cannot fail (`def test_x(): pass`) is not
  flagged: declaring a test function counts as a fail path. Found by IE1.
- One human maintainer (Chad Holland). One independent evaluation so far:
  IE1, by Putluru Sandeep ([@sunny-kavixo](https://github.com/sunny-kavixo),
  2026-10-18), on 2.0.0 with cases he wrote. It
  found the tool behaving as documented, including the blind spots above,
  and a misleading VL002 message (`independent/IE1/`). That is one outside
  evaluation, not a validation. AI systems
  contributed code, tests and documentation; where recorded, they are named
  in commit trailers (Claude, Anthropic). CI runs the self-tests and a
  planted-defect probe on every push (`.github/workflows/gate.yml`). Judge
  accordingly.

## Releases, license history and research records

> **Release and license history:** [GitHub Releases](https://github.com/holland202/vacuity_lint.py/releases) include historical MIT versions `v1.0.0` (`6ee0671`) and `v1.1.0` (`92e1ced`), preserved in [ARCHIVED_RELEASES.md](ARCHIVED_RELEASES.md). The published [v2.0.0 baseline](https://github.com/holland202/vacuity_lint.py/releases/tag/v2.0.0) changes to BSL 1.1. Current source identifies the **unreleased 2.0.1.dev0** engineering revision; no new release is implied. See [the Issue #7 maintenance record](maintenance/ISSUE_7_2026-10-21.md). Python 3.10+ is supported. PyPI publication has not been verified.
>
> **Current license: BSL 1.1 (source-available), v2.0.0 and later.** GitHub's sidebar may show "MIT" because it recognizes `LICENSE-MIT`, which covers v1.1.0 and earlier only. The controlling license for current source is [LICENSE](LICENSE).
>
> **Research records** (E15, E16, IE1, VL-FP-…): see [RESEARCH_INDEX.md](RESEARCH_INDEX.md) for what each one is.
>
> **Prior art:** this is not the first tool to look for checks that cannot fail. See [PRIOR_ART.md](PRIOR_ART.md) for what came first, what overlaps, and when to prefer [falsegreen](https://pypi.org/project/falsegreen/) instead.

## Contributing

The useful contribution is a **false positive or a false negative**, with the
smallest file that reproduces it. Type B detection — reachability analysis for
fail paths that exist but cannot fire — is the open problem and the half this
tool does not solve.

## License

**Vacuity Lint v2.0.0 and later: [Business Source License 1.1](LICENSE).** Non-production testing, evaluation, research, and security review are free; defined individual, nonprofit, academic, and qualifying small-organization production uses are also permitted. Other production uses require a separate commercial license. See [COMMERCIAL.md](COMMERCIAL.md) for the summary and LICENSE for controlling terms. Each BSL-covered version converts to Apache-2.0 four years after that version's first publication.

**v1.1.0 and earlier: MIT.** Historical release tags and archives remain unchanged under their original [MIT license](LICENSE-MIT). See [ARCHIVED_RELEASES.md](ARCHIVED_RELEASES.md).

*Vincit Omnia Veritas.*
