# P-OBS001-1 | Claude's blind first labels (second reviewer)

Committed **before** Claude opened `../labels.tsv` (ChatGPT's first labels). Nothing in this directory
was informed by those labels. Inputs read: `../streams.json` (raw scanner output), `../MANIFEST.md`,
`../../FOLLOW_UP.md` (rubric and A1), and the ten repositories' source at the pinned commits in the
manifest, by static reading only. No vendor code was executed. Status: **SELF-TESTED** reading by one
model, not independently reproduced.

`claude_blind_labels.tsv` sha256: `60d859c44506ccae4e58ca89444221a0a6649e847644f565307d08d1477d44b5`.

## Reading of the rubric, fixed before scoring

- **Eligibility.** `GATE`: a CI gate executes the file as a program, directly, through a script chain, or
  through a CI-run test that launches it. `IMPORT`: the file is only imported or loaded as a library by
  tests or product code. Under FOLLOW_UP ("invokes the file") this is **eligibility unclear**, so it is
  listed separately, as the rubric requires. `NONGATE_CI`: CI runs it, but in a telemetry or upload job,
  not a gate. `NONE`: no CI invocation found by the static search below. `NONGATE_CI` and `NONE` go to
  the exclusion log.
- **Caller-gated** (GATE rows only): the condition that the file's failure text announces would make
  the gate fail. A test that passes on the normal path does not count. Mixed or untraced: `UNRESOLVED`.

## How it was found

`refgraph.py`: ripgrep over each pinned checkout for every target's path, filename and dotted module
in CI, shell, task and packaging files, plus Python importers (tests counted separately).
`failtext.py`: every failure-word string the scanner counted (its `FAIL_WORDS`, outside data
literals), with its enclosing call, so the role of the text is visible (log, docstring, error return,
data, printed report). A second search found Python files that launch a target as a process.
Gate-side source was then read by hand for each candidate; evidence is in the `evidence` column.

## Counts

| Eligibility | n | | Label | n |
|---|---|---|---|---|
| GATE | 12 | | CALLER_GATED | 8 |
| IMPORT | 57 | | UNRESOLVED | 2 |
| NONE | 27 | | NOT_GATED | 2 |
| NONGATE_CI | 5 | | ELIG_UNCLEAR | 57 |
| | | | EXCLUDED | 32 |

Majority bounds on the confirmed-eligible rows only (N = 12, C = 8, U = 2): 2C = 16 > 12, so the
strict majority would be **supported** if the 57 IMPORT rows are adjudicated not eligible. The rubric
withholds the overall verdict while they are unadjudicated. Leave pytorch out (7 of the 12, 6 of them
behind one lintrunner gate, so correlated): N = 5, C = 2, U = 2, which is **inconclusive**. The
result rests on one harness.

## Things found along the way

- `tools/linter/adapters/lintrunner_version_linter.py` (pytorch, row 74): the "not installed" branch
  builds an ERROR LintMessage and calls `sys.exit(0)` without printing it. A genuine vacuous path, though
  unreachable in CI (lintrunner itself launches the linter).
- In 45 of 57 IMPORT rows every counted "failure text" hit is a logger call, a docstring, a returned
  tool error or a status value (the other 12 have at least one hit `failtext.py` could not place), in a library module that counts as executable because of a
  module-level registration call. That is a scanner false-positive class for VL002, separate from the
  caller-gating question; no scanner change is proposed here.

Correction (same day, after the labels commit, before reading `../labels.tsv`): the first version of this
README said "49 of 57" without computing it; the computed count from the TSV is 45 of 57. Labels unchanged.

Labelled by Claude Opus 5.5 on direction from Chad Edward Holland, 2026-12-20. Not reviewed by Chad
line by line. Chad Holland is responsible for the final artifact.
