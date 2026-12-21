# Second pass after reading `../labels.tsv` (first labels in `claude_blind_labels.tsv` are unchanged)

## Revisions to Claude's own labels, with the reason

| Row | Path | First label | Revised | Why |
|---|---|---|---|---|
| 36 | r6 scripts/bundles/dmgbuild_diagnostics.py | NONE / EXCLUDED | IMPORT / ELIG_UNCLEAR | `refgraph.py` missed `from pkg import module` imports. `tests/scripts/test_dmgbuild_diagnostics.py:12` imports it. Found because ChatGPT cited that test. |
| 97 | r37 vllm/tracing/startup_timing.py | NONE / EXCLUDED | IMPORT / ELIG_UNCLEAR | Same defect: imported by `tests/tracing/test_startup_timing.py`. Found by rerunning the search for that import form over all 27 NONE rows; no other row changed. |
| 74 | r32 lintrunner_version_linter.py | GATE / NOT_GATED | GATE / UNRESOLVED | The first label assumed an ADVICE message passes lint. The probe below shows lintrunner exits 1 on advice too, so the out-of-date branch is enforced; the unprinted ERROR branch still is not. Mixed. |

## Calibration probe (unregistered exploration; Claude-run, container)

`lintprobe.sh` with lintrunner 0.13.1, then 0.12.7 (the version pinned in pytorch
`.github/requirements-gha-cache.txt:10`). Identical output on both:

```
error -> lintrunner exit 1
advice -> lintrunner exit 1
silent -> lintrunner exit 0
crash -> lintrunner exit 1
garbage -> lintrunner exit 1
```

pytorch `.spin/cmds.py` sets `lint_found = bool(p.returncode)` and raises `SystemExit(1)`;
`.github/scripts/lintrunner.sh` sets `RC=1` when `spin lint` fails and ends with `exit $RC`.
So any printed lint message, a crash or unparseable output fails the gate. Silence passes, and
for a linter silence means "no lint", the valid clean result.

## Counts after revision

GATE 12 (CALLER_GATED 8, UNRESOLVED 3, NOT_GATED 1), IMPORT 59, NONE 25, NONGATE_CI 5.
If IMPORT rows are not eligible: N = 12, C = 8, 2C = 16 > 12, supported. Leave out rank 32:
N = 5, C = 2, U = 2, inconclusive. Leave out rank 6: N = 9, C = 7, supported. Seven of the 12
sit behind one lintrunner gate, so they are correlated.
