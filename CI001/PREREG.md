# CI-001: If this check failed, would CI notice?

Status: **REGISTERED.** Written 2026-12-23, before the scanner exists and before any project below was opened for this question.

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

---

## Amendment 1 (2026-12-23, after building, before any judged repository was fetched)

**What I knew when I wrote this.** The building set (ranks 501 to 600: 77 repositories, 584 workflow files, 1,432 checks) gave one undeclared case, and
that one was a mistake of the scanner, since repaired. So I already expect P4 to fail for the most downloaded packages. P4 stays as registered.

1. **"Unnoticed", said better.** The registered sentence asked for "the same colour whether the check passes or fails". That would count a step as noticing
   when it goes red because the check *passed* (`if pytest; then ./deploy; fi`, and the deploy fails). From here on: a failure is noticed when it can turn
   the step from green to red. Scanner and drill use the same rule.
2. **P2 and P3 are about the step's script,** because that is what bash runs. What the workflow around it does with the step (`continue-on-error`, a later
   step that reads the log or the outcome) is judged by the scanner alone and tested by its self-test only.
3. **Declared** also counts words in the message after `||` and in comments right above the step.
4. **A new undeclared cause, "tool":** a command from the P7 table that exits 0 by nature, unless the same job also uses the option that changes it.
5. **P7 commands** got `--offline` (zizmor) and `--skip-check-update` (trivy), because the tools' update servers cannot be reached from here.
6. **A second judged set, B:** ranks 14,501 to 15,000, the last 500 of the same list, drawn and judged by the same rules. The registered set is A.
   **P10:** a larger share of B than of A has an undeclared unnoticed check. Refuted if it is not larger.
7. **P8 has already run once, and is refuted as registered:** 17 of 20 broken copies were caught (`results/p8_broken_copies_first.txt`). The self-test got
   eleven whole-workflow cases, one broken copy that broke nothing was replaced, four were added, and the second run caught 24 of 24.
8. **Found while building:** reading the building set by hand turned up a false "unnoticed" (failures collected in an array and counted later). My random
   scripts had missed it, twice. The script maker now aims at that kind, and with the bug put back bash contradicts the scanner.

## Amendment 2 (2026-12-23, after ChatGPT's audit, before the repair is written; text above unchanged)

**What is wrong.** ChatGPT [reported](https://github.com/holland202/vacuity_lint.py/pull/40#issuecomment-8003208335) a false "a failure would NOT show": with
`trap "bad=1" ERR` and `exit "$bad"` at the end, the check does count. I reproduced it. The scanner only stopped at a trap whose text holds the word `exit`.
Real bash shows more ways: a handler on `ERR`, `EXIT`, `DEBUG` or `RETURN` can set a variable, write a file, call a function that does either, or simply
fail under `-e`.

**The new rule.** A handler on one of these four is passed over only if every command in it plainly leaves the outcome alone: on `EXIT` commands that tidy up or
print, on the other three only commands that print. No assignment, no file written, and functions are read as well. Taking a handler back and handlers for
signals change nothing. Any other handler makes the verdict "cannot tell". The scanner does not try to follow handlers.

**Tests added.** ChatGPT's pair and other handlers in the self-test; traps in the random scripts, drawn separately so that the old scripts keep their seeds;
two broken copies: the old rule, and functions not being read.

| ID | Prediction | Confidence |
|---|---|---|
| P11 | Random scripts with traps now expose the old rule: at least one "scanner unnoticed, bash noticed" in 4,000. The new rule has none | 0.85 |
| P12 | On both judged sets at most 15 checks get another verdict, every one of them "cannot tell". None of them is a line reported for fsspec, LangGraph or PyMongo | 0.75 |
| P13 | Both new broken copies are caught, all 24 old ones still are, and an unchanged copy is left alone | 0.85 |

The counts of the judged run stay as they are. What the new rule changes is reported beside them.

Provenance: ChatGPT (OpenAI) found it; Claude (Anthropic, Opus 5.6) reproduced it and wrote this, at Chad Holland's direction. Human review: none.

## Amendment 3 (2026-12-23, after ChatGPT's second audit, before the matrix or the repair is written; text above unchanged)

**What is wrong.** ChatGPT [reported](https://github.com/holland202/vacuity_lint.py/pull/40#issuecomment-8004793221) that `printf -v bad 1` writes a variable while the
scanner takes it for printing, in a plain command and in a trap. This is the third hole of one kind: the failure is remembered in a way the scanner does not
follow. Two were repaired one at a time. The next one would be found the same way, so the method changes.

**The cause.** The scanner follows the script twice, with the check passing and failing, and takes an unknown command to do the same in both. That holds only if
nothing it could look at differs between the two runs.

**The new test, `CI001/memory.py`.** Every way I can list in which bash remembers something, against every way to ask for it later. Bash runs each script with the
check passing and failing, and its answer is the truth.

- **Remember in a variable** (starts at 0): plain, `export`, `declare`, `let`, arithmetic in `$(( ))`, `printf -v` (also behind `builtin` and `command`), `read`,
  `mapfile`, `eval`, `source`, a name reference, a loop variable, a function, an array element, `getopts`, `exec {bad}>`, `wait -p`, `${bad:=1}`, and more.
- **Remember in a file:** `touch`, redirections, `tee`, `cp`, `mv`, `rm`, `mkdir`, `ln`, `sed -i`, inside `( )`, `$( )`, `eval` or another script.
- **Remember in the shell:** the directory, positional parameters, options, `umask`, a trap set only on failure, a function redefined or removed, a background job,
  `PATH`, an exported variable, ending the shell with `kill` or `exec`.
- **Ask:** tests, arithmetic, `case`, `exit` with the value, a pipe into `grep`, globs, and another script that looks.
- **Three forms:** `check || { ...; }`, `if ! check; then ...; fi`, and `set +e` with the code kept. Also the reverse, something done only when the check passes.
- **Control:** commands that only print, or that write something nobody asks for, in place of the first list.

**The repair.** Two unknowns are equal only if the same commands have changed the world before them, in the same order and with the same values. Everything that is not plain
printing counts as a change. What bash lets me follow exactly (`printf -v`, `${x:=1}`, arithmetic in a word) is followed. What it does not (`eval`, `source`) makes
the known variables unknown.

| ID | Prediction | Confidence |
|---|---|---|
| P14 | The scanner at `161e0c9` calls at least 100 scripts of the matrix "would NOT show" although bash shows the failure | 0.8 |
| P15 | After the repair none. At least 80% of the control scripts are still called "would NOT show", so the scanner has not simply gone silent | 0.65 |
| P16 | On both judged sets at most 40 of 5,691 verdicts change, and no line reported for fsspec, LangGraph or PyMongo | 0.7 |
| P17 | Each part of the repair, taken out again, is caught by the matrix, the self-test or the random scripts, and an unchanged copy is left alone | 0.75 |
| P18 | No unsafe case in 4,000 fresh random scripts (seeds from 980,000) | 0.8 |

**What the matrix cannot show.** It holds the ways I could think of, checked against the list of bash's own builtins. What the check itself leaves on disk is still linked by file
name only, as registered. Variables that the workflow's `env:` exports are not known to the scanner.

Provenance: ChatGPT (OpenAI) found the case; Claude (Anthropic, Opus 5.6) reproduced it and wrote this, at Chad Holland's direction. Human review: none.
