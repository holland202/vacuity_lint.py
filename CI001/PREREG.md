# CI-001: If this check failed, would CI notice?

Status: **REGISTERED, NOT RUN.** Written 2026-12-23, before the scanner exists and before any project below was opened for this question.

`vacuity_lint` finds Python checks that cannot fail. It never opens the workflow file that runs them. A check can be perfect and still protect
nothing, because the line that runs it throws the result away:

```yaml
- run: pytest | tee test.log     # GitHub's default shell has no pipefail: a failing pytest leaves this step green
```

## Question

Take a check command in a GitHub Actions `run:` step (pytest, ruff, `npm test`, `make check`, ...). **If it fails, does the step fail?**

**Unnoticed** means: the step ends in the same colour whether the check passes or fails, whatever the other commands do that the scanner cannot
work out. Two kinds are counted apart:

- **Declared.** The author wrote that the result does not count: `|| true`, `|| :`, `|| exit 0`, a `::warning` or `::notice` as the only reaction,
  `continue-on-error: true` whose outcome nobody reads, an option such as `--exit-zero`, or words such as "allowed to fail", "non-blocking" or
  "advisory" in the step's or job's name or in a comment in the script.
- **Undeclared.** Nothing on the page says so. This is the kind worth a second look.

## Instrument (to be built after this file is committed)

`vacuity_ci.py`: one file, no dependencies, never runs what it reads. It reads the workflow, works out which shell flags GitHub would use, and
follows the script twice, once with the check passing and once with it failing. What it cannot read or follow it reports as "cannot tell".

## Judges that are not the author

I write the scanner, so I may not grade it. Three outside judges do:

- **J1, PyYAML.** The scanner's own YAML reader is compared with PyYAML on every real workflow file.
- **J2, bash.** A fire drill. Each real step is run by real bash with the flags GitHub uses, in a sealed sandbox: no network, no files, nothing but
  bash. **Every external command is a stand-in.** The check under test returns 0, then 1; the others return 0, and then, in 8 seeded rounds, 0 or 1 at
  random. If the step's colour never changes, bash says "unnoticed".
- **J3, the real checkers.** Some tools exit 0 even when they find a problem. The commands in the table below are run for real on a planted problem.

## Sets

- **To build on:** the owner's public repositories, hand-written cases, and ranks 501 to 600 of the list below.
- **To judge on:** ranks 1 to 500 of the most downloaded PyPI packages, from the newest snapshot in `hugovk/top-pypi-packages`. A package's repository
  is the first `github.com/OWNER/REPO` among its PyPI project links, in the order Source, Source Code, Repository, Code, GitHub, Homepage, then the rest
  in PyPI's order. Repeats are dropped. All files `.github/workflows/*.yml` and `*.yaml` on the default branch are taken; commits are recorded.
- The judged set is fetched **after** the scanner is frozen in a commit, and scanned once. Any later fix is reported as made after looking.

## Predictions

| | Prediction | Refuted if |
|---|---|---|
| P1 | On the judged files the scanner's YAML reader accepts at least 97%, and never disagrees with PyYAML on one it accepts | any disagreement, or below 97% |
| P2 | Bash confirms every "unnoticed" verdict it can run, in all 9 rounds | one contradiction |
| P3 | Of the checks bash shows as unnoticed while the other commands succeed, the scanner reports at least 90% | below 90% |
| P4 | Between 2% and 15% of the repositories with at least one judged check have an undeclared unnoticed one | outside the range |
| P5 | More repositories have a declared one than an undeclared one | not more |
| P6 | The most common undeclared cause is a pipe without pipefail | another cause is more common, or a tie |
| P7 | The commands in the table exit as written there | any row differs |
| P8 | Every broken copy of the scanner is caught by its self-test or by bash, and an unchanged copy is not | a broken copy survives, or the unchanged copy is "caught" |
| P9 | **Left unrun.** Asked, maintainers would call more than half of the undeclared cases unintended | needs people |

P7, each command on a file with a planted problem of the kind that tool looks for ("other" means any code but 0):

| Command | Exit | | Command | Exit |
|---|---|---|---|---|
| `cppcheck F` | 0 | | `cppcheck --error-exitcode=1 F` | other |
| `clang-format --dry-run F` | 0 | | `clang-format --dry-run --Werror F` | other |
| `black --diff F` | 0 | | `black --check F` | other |
| `isort --diff F` | 0 | | `isort --check-only F` | other |
| `autopep8 --diff F` | 0 | | `autopep8 --diff --exit-code F` | other |
| `semgrep scan --config R F` | 0 | | `semgrep scan --error --config R F` | other |
| `zizmor --format sarif F` | 0 | | `zizmor F` | other |
| `trivy config F` | 0 | | `trivy config --exit-code 1 F` | other |
| `find . -name '*.sh' -exec shellcheck {} \;` | 0 | | `find . -name '*.sh' -exec shellcheck {} +` | other |

A tool that cannot be installed here is recorded as NOT RUN.

## Controls

- **The drill must be able to disagree.** It is also run against a scanner that believes pipefail is always on, and one that believes it is always
  off. Both must be contradicted.
- **The scan must be able to find nothing.** A workflow whose checks all count must give 0 findings.

## What this can and cannot show

It can show that a failing check would leave a step green. It **cannot** show that the project is broken, that anyone was misled, or that the author
did not mean it. Other steps, other jobs and required reviews may still catch the failure. Only GitHub Actions `run:` steps with a check the
scanner knows are judged; PowerShell and cmd steps and steps made of `uses:` are counted as not judged.

Design: a cross-sectional count on a mechanically chosen, non-random sample. The strongest claim it supports is about those repositories on that day.

## Prior art (checked 2026-12-23)

The trap itself is well known: blog posts describe `|| true`, `| tee` and `continue-on-error`. A 2025 study of industrial CI
([arXiv:2509.14347](https://arxiv.org/abs/2509.14347), read in summary) lists ignored exit codes among the most frequent kinds of silent failure.
actionlint checks workflow syntax and zizmor checks security. I found no tool that makes the check fail and watches the step; two searches are not
proof that none exists, and nothing here claims to be first.

## Off-ramp

Two failures of one approach mean a different approach. If the scanner cannot reach P2 on the building set, the drill alone is kept and the scanner is
not shipped. Nothing is posted outside this repository and no project is contacted.

Provenance: Claude (Anthropic, Opus 5.6) at Chad Holland's direction. Human validation: not performed.
