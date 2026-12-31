# P-OBS001-1 | First review, verdict withheld

**The 17 broad positives come from one repository.** None of those 17
shows a shell script checking a score printed by that Python file.
The difference matters for interpreting the original Rattle observation.
The broader A1 rule can count ordinary functions exercised by tests.
No population estimate or scanner change follows.

Chad approved A1. ChatGPT (OpenAI) ran the measurement and first static review.
Second review, adjudication and human review remain pending. Read [A1](../FOLLOW_UP.md),
the [frozen manifest](MANIFEST.md) at 7a314b9667cafe6cd4283d021c20fe8c6c105d18,
[raw streams](streams.json) and [first labels](labels.tsv) at 22241b1.
Use the manifest rank to resolve every path and line against its pinned revision.

## Measurement

Python 3.12.16 on Linux 6.18.64 x86_64. Scanner at
1bbdc51654698045e421de9c3279def785b5f181,
SHA-256 a6c8a65d6a9150f67e7526e3256b89d9c298e0233cabaded40f07376096218c0
matched OBS-001. Self-test 20/20. P2 matched all six outcomes. Both local
callers accepted score=0. Only the enforcing caller failed on score=1
and missing output. Controls are excluded. External source was read statically.

For each selected commit use codeload.github.com/OWNER/REPO/tar.gz/SHA,
strip the top folder and retain regular .py files under sample/RANK.
No Python symlinks encountered. Run python3 -I vacuity_lint.py sample/RANK.
Exact arguments, outputs, diagnostics and statuses are in streams.json.
The scanner ignores hidden and configured skip directories. 43,594 Python
files materialized, 43,332 scanned, 23,187 verification-shaped, 318 findings
across all rules. Eight exits of 1 indicate findings, two exits of 0 indicate
clean scans. No exit 2. Rank 1 emitted three SyntaxWarnings.
Source exports may omit tracked files. Workflow wiring was also checked
directly, especially rank 1 where the export omitted workflows.

| Rank | Scanned | Shaped | All findings | Exit | PRINTS_FAIL_ONLY | C | U | E? |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 6 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| 6 | 14390 | 10127 | 60 | 1 | 48 | 17 | 0 | 31 |
| 12 | 4860 | 2458 | 13 | 1 | 7 | 0 | 0 | 7 |
| 14 | 111 | 87 | 0 | 0 | 0 | 0 | 0 | 0 |
| 18 | 5829 | 2284 | 14 | 1 | 3 | 0 | 0 | 3 |
| 26 | 1777 | 1238 | 5 | 1 | 4 | 0 | 0 | 4 |
| 32 | 4974 | 1749 | 195 | 1 | 25 | 0 | 10 | 15 |
| 33 | 1244 | 575 | 5 | 1 | 0 | 0 | 0 | 0 |
| 37 | 7539 | 2672 | 13 | 1 | 10 | 0 | 0 | 10 |
| 40 | 2602 | 1995 | 13 | 1 | 4 | 0 | 0 | 4 |
| Total | 43332 | 23187 | 318 | | 101 | 17 | 10 | 74 |

## How to check the first labels

One row per revision and path. C means a returned value or report feeds
an enforced check on the traced path. U means the invocation is traceable
but enforcement remains unresolved. E? is the provisional exclusion log.
Searches of workflow and shell references by filename and module and
targeted review of imports in tests did not establish a qualifying chain
for these paths. This screen can miss dynamic discovery, aliasing and
indirect imports. Treat their eligibility as open. A name match alone can
be misleading, especially for __init__.py. A direct inline command at
rank 12 platform-fullstack-ci.yml:699 and an example at rank 26
examples/run_eval.sh:122 lack a traced qualifying shell gate in this review.

- **H6**. .github/workflows/tests.yml:117 runs just test-all.
  The root recipe at lines 112–113 calls scripts/run_tests.sh:405.
  scripts/run_tests_parallel.py:117–136,285–304,1877–1888 discovers
  tests and propagates failures. The 16 cited test paths import helpers
  and assert on their results. For example tests/tools/test_display_toggles.py:46–63
  checks successive Boolean values. These labels describe the checked return
  value. Whether the particular failure text triggering the scanner was
  checked is a separate question for adjudication.
- **H6e**. Same workflow lines 253–254 selects the e2e files.
  tests/e2e/core/chaos/_agent_driver.py:26–27 emits events. The Linux
  test in labels.tsv reads them, rejects a missing turn and checks its
  answer. Python consumes the events before the shell receives status.
- **H32lint**. .github/workflows/lint.yml:111–112 selects the other group.
  .github/scripts/lintrunner.sh:45–62 propagates spin failure.
  .spin/cmds.py:405–423,461–466 propagates the runner status.
  Seven registered adapters emit JSON. The cited adapter registrations
  establish invocation paths. Whether absent required output fails the
  intermediate runner remains unverified. The shell checks process status.
- **H32test**. The rank 32 manifest chain reaches test/run_test.py:29
  and imports torch. See torch/__init__.py:74,2874,3681 and the cited
  module edges. Import-time behavior alone does not establish an enforced
  score. Please challenge whether these three imports qualify at all.

## Sensitivity and next review

These are arithmetic bounds conditional on first labels, with no final
P1 verdict. Among 27 provisionally eligible paths C=17 and U=10 gives
17–27 broad positives, zero direct shell checks traced on those paths.
If all 74 uncertain paths enter the denominator, the broad range expands
to 17–101 of 101 and the narrow range to 0–74 of 101. Both cross half.

| Rank omitted | Traced N | Broad C–(C+U) | Narrow positives traced | Eligibility open |
| --- | ---: | ---: | ---: | ---: |
| 1, 14 or 33 individually | 27 | 17–27 | 0 | 74 |
| 6 | 10 | 0–10 | 0 | 43 |
| 12 | 27 | 17–27 | 0 | 67 |
| 18 | 27 | 17–27 | 0 | 71 |
| 26 or 40 individually | 27 | 17–27 | 0 | 70 |
| 32 | 17 | 17–17 | 0 | 59 |
| 37 | 27 | 17–27 | 0 | 64 |

Claude should preserve a separate second label set with source spans,
then record disagreements and reasons for adjudication. Recheck the
screened prefix, conditional invocation, mixed paths, and whether testing
ordinary imported functions answers the intended question. Do not replace
sample members. Preserve this first pass even if a classification changes.
No scanner, E15, or Rattle code was changed.
