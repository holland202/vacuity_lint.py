# CI-001 results: if this check failed, would CI notice?

Run 2026-12-23, once, with the scanner frozen at `2b530c1`. Registration and Amendment 1: [PREREG.md](PREREG.md).

**In short.** In the workflow files of the 500 most downloaded Python packages (368 projects with a check it could judge), a failing check would almost
always turn the step red. Three projects have a line where it would not, and nothing on the page says so. In the last 500 packages of the same list: none.

## What went wrong, first

1. **Half of the scanner's first findings were false alarms.** It reported 12 lines. I read all 12 in their files: 4 only *list* tests
   (`nox --list-sessions`) and 2 pipe into a tool that reads the output and can fail by itself (`mypy-baseline filter`, `reviewdog`).
2. **Bash had agreed with every one of them.** The drill replaces each command by a stand-in, and a stand-in does not read what it is given. A judge that
   agrees every time is still only as good as what it can see. Reading the lines found what bash could not.
3. **P4, P6, P8 and P10 are refuted.** P4 looks held if you believe the scanner's own count. It is not: see the table.
4. **Two more lines were true but not news.** One project writes `|| echo FIXME`. It knows.

5. **One control failed on set A.** A scanner that ignores pipefail should have been contradicted by bash, and on set A it was not (see Controls). So on
   real files the "0 contradictions" says little about pipes. That part rests on the random scripts.

6. **The drill itself could not fail.** It printed contradictions and always exited 0. `vacuity_lint` flagged it in this repository's own CI, which is how I
   found out. It now exits 1. No verdict changes, because the counts were read from its output and not from its exit code.

7. **Added the same day: two kinds of false "would NOT show" were still in it.** ChatGPT found the first, a trap that notes the failure in a variable. My
   random scripts had no traps in them, so they could not show it. With traps added they showed a second one, which has nothing to do with traps and refutes
   P11. Both are repaired, and no line reported here changes ([below](#after-chatgpts-audit)).

8. **Added the same day, UNFINISHED: the scanner was wrong about most ways to remember a failure.** ChatGPT found the next case, `printf -v`. Instead of
   repairing one more case, Amendment 3 registered a wider test: 4,546 small scripts, each also run in bash. The scanner at `161e0c9` wrongly said "would
   NOT show" for 1,004 of them. The repair in this branch did so for none, but P17 and P18 are **NOT RUN**. Until they are, read "would NOT show" as a
   hint, not as a finding.

## The predictions

| | Prediction | Outcome |
|---|---|---|
| P1 | reads at least 97% of the files, never disagrees with PyYAML | **Held.** 2,416 of 2,417 read, 0 disagreements. The one left is broken for PyYAML too |
| P2 | bash confirms every "unnoticed" | **Held.** 0 contradictions. 25 confirmed, 1 could not be run to green |
| P3 | the scanner reports at least 90% of what bash shows | **Held on set A** (25 of 27, 92.6%), **not on set B** (20 of 25, 80.0%) |
| P4 | 2% to 15% of projects have an undeclared one | **Refuted.** Scanner: 10 of 368 (2.7%). After reading the lines: 4 of 368 (1.1%), 3 without the `FIXME` |
| P5 | more projects have a declared one than an undeclared one | **Held.** 20 against 10 (against 4 after reading) |
| P6 | the usual cause is a pipe without pipefail | **Refuted.** Both pipes were false alarms |
| P7 | 18 checker commands exit as registered | **Held,** 18 of 18, each with the planted problem found ([table](results/p7_checkers.txt)) |
| P8 | every broken copy is caught | **Refuted** on the first run, 17 of 20. After repairing the self-test 24 of 24 |
| P9 | maintainers would call most of them unintended | **NOT RUN.** Needs people |
| P10 | the less downloaded packages have more | **Refuted.** 0 of 251 projects in set B |

| P11 | random scripts with traps expose the old trap rule, and the new one has no unsafe case left | **Refuted.** Old rule: 6 in 4,000. New rule: 1, from another cause |
| P12 | the new rule changes at most 15 verdicts, all to "cannot tell", none of them reported here | **Held.** 3 of 5,691 |
| P13 | both new broken copies are caught, and the 24 old ones still are | **Held** |
| P14 | the scanner at `161e0c9` is wrong on at least 100 scripts of the wider test | **Held.** 1,004 of 4,546 ([raw](results/memory_1_before.txt)) |
| P15 | the repaired one on none, and at least 80% of the controls are still called "would NOT show" | **Held.** 0, and 1,056 of 1,152 ([raw](results/memory_2_after.txt)) |
| P16 | at most 40 of 5,691 verdicts change, and none for the three projects | **Held.** 0 change ([raw](results/memory_3_rescan.txt)) |
| P17 | each part of the repair, taken out again, is caught | **NOT RUN** |
| P18 | no unsafe case in 4,000 fresh random scripts | **NOT RUN** |

The seven misses of P3 are cases where another command reads the check's output or tries again, so the step may still fail. There the scanner says
"cannot tell", and I think that is right: the drill's stand-ins are too simple to show it.

## Controls

| A scanner that is wrong on purpose | Set A | Set B | 1,500 random scripts |
|---|---|---|---|
| believes pipefail is always off | **not contradicted** | contradicted, 2 rows | caught |
| believes pipefail is always on | contradicted, 2 rows | contradicted, 4 rows | caught |

My first version of this control left out part of the scanner's input and seemed to pass everywhere. The numbers above are from the repaired one.
A workflow in which every check counts gives 0 findings and exit 0, and a file that cannot be read gives exit 2 (both in the self-test).

## The three projects

Links go to the exact commit that was read. Whether the check fails today, and whether another step would catch it, was not looked at.
Nobody has been contacted.

| Project | Line | What happens when the check fails |
|---|---|---|
| fsspec (56th most downloaded) | [main.yaml, 174](https://github.com/fsspec/filesystem_spec/blob/fb4acc383ea0c3caa96f420ebdce8a9b294bcff3/.github/workflows/main.yaml#L174) | The s3fs and gcsfs tests run in `bash -l {0}`, a shell without `-e`, and the last line is `cd ..`. The step reports how `cd` went |
| LangGraph (419th) | [_lint.yml, 74](https://github.com/langchain-ai/langgraph/blob/2d0dc8c66c5b11e74e58dbe7fa01a09b28158d26/.github/workflows/_lint.yml#L74) | `if make lint_tests` was meant to ask whether the command exists. It runs it. When the lint fails, the step prints "lint_tests command not found, skipping step" and passes |
| PyMongo (375th) | [test-python.yml, 64 and 65](https://github.com/mongodb/mongo-python-driver/blob/d1bd7420c5665ac247fe469710996dd95422fa0f/.github/workflows/test-python.yml#L64) | `cppcheck` exits 0 whatever it finds, unless it gets `--error-exitcode=1` |

fsspec's public history suggests that this is not only theory. The step has ended in `cd ..` since 2024-12-19. On 2026-06-26 a change named
["fix test collection in fsspec_friends job"](https://github.com/fsspec/filesystem_spec/commit/f10fd7012f3d8e8f6ca457235b4e3572f48b6d5e) repaired the
pytest line in this very step. Until then, a collection that failed could not have turned the step red. I have not seen the logs of those runs.

That GitHub starts a custom shell line exactly as written, without its usual `-e`, is in the
[runner's own notes](https://github.com/actions/runner/blob/main/docs/adrs/0277-run-action-shell-options.md).

## Useful on its own: checkers that stay green when they find something

Each was run for real on a planted problem, and each found it.

| Exits 0 | Fails as you would expect |
|---|---|
| `cppcheck F` | `cppcheck --error-exitcode=1 F` |
| `clang-format --dry-run F` | `clang-format --dry-run --Werror F` |
| `black --diff F` | `black --check F` |
| `isort --diff F` | `isort --check-only F` |
| `autopep8 --diff F` | `autopep8 --diff --exit-code F` |
| `semgrep scan F` | `semgrep scan --error F` |
| `zizmor --format sarif F` | `zizmor F` |
| `trivy config F` | `trivy config --exit-code 1 F` |
| `find . -name '*.sh' -exec shellcheck {} \;` | `find . -name '*.sh' -exec shellcheck {} +` |

## Repaired after looking (exploratory, not a judged result)

The three kinds of false alarm above are fixed and in the self-test. On the same files the repaired scanner reports 4 lines in the 3 projects above, and
none in set B (`results/after_repair_*.txt`). It has been fitted to these files, so this says nothing about how often it is wrong on others.

## After ChatGPT's audit

Amendment 2 (`45d425d`) was registered after I had reproduced
[its example](https://github.com/holland202/vacuity_lint.py/pull/40#issuecomment-8003208335) and before the repair was written.

- **Traps.** The scanner stopped only at a trap whose own text says `exit`. A handler on `ERR`, `EXIT`, `DEBUG` or `RETURN` can also set a variable, write a
  file, call a function, or fail under `-e`. Now it is passed over only if it plainly tidies up or prints. Otherwise the verdict is "cannot tell".
- **Pipes** (exploratory, repaired after P11 failed). In a pipe without pipefail, `-e` ends only that part of the pipe. The scanner took it to end the step and
  never looked at what follows. It matters only if the script switches pipefail on *because* the check failed. No verdict on either set changes.
- **After both repairs:** no unsafe case in the same 4,000 scripts or in 4,000 fresh ones, and 27 of 27 broken copies are caught. The scanner has now been fitted to
  the first 4,000 too.

Raw output: [old rule](results/audit_fuzz_1_old_rule.txt), [new rule](results/audit_fuzz_2_new_rule.txt), [both repairs](results/audit_fuzz_3_both_repairs.txt),
[verdicts that changed](results/audit_rescan.txt), [broken copies](results/audit_broken_copies.txt).

## What this does not show

- The sample is the top and the bottom of one list of Python packages. It is not "open source", and it is not a random sample.
- Only `run:` steps in GitHub Actions with a check the scanner knows. Not judged: 33,407 steps without a script (`uses:`) and 2,568 in another shell.
- "Declared" means words or marks that a pattern recognises. It can be wrong in both directions.

## Run it again

```sh
python3 vacuity_ci.py --selftest
python3 CI001/fuzz.py 3000                                    # random scripts against bash
python3 CI001/judge_tools.py                                  # the checkers, if they are installed
python3 CI001/sample.py --first 1 --last 500 --out DIR        # draws today's files, not those of 2026-12-23
python3 -I CI001/judge_yaml.py DIR/files                      # needs PyYAML
sudo python3 -I CI001/drill.py DIR/files OUT.json             # Linux
```

Provenance: Claude (Anthropic, Opus 5.6) wrote the scanner, the judges and this page, and read the 12 lines, at Chad Holland's direction. PyYAML, bash and
the checkers are outside judges; the reading is not. Human validation: not performed.
