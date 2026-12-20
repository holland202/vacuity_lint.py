# OBS-001 — vacuity_lint on anthropics/rattle: 4 findings, 4 false positives

**Status:** Observation. **Not preregistered.** One run, one external codebase.
Not a study and not a rule change. The scanner was not modified.

## Failures first

Every finding in this run was a false positive when the source was read:

- 3 of 4 were **caller-gated scorers**. A Python script prints a score line.
  A shell script that calls it greps that line and exits 1 on a mismatch.
  The fail path exists one level up, in a file the scanner doesn't read.
- 1 of 4 was **not a check at all**. It is a benchmark summarizer whose
  docstring says how to report runs that failed. Its own README says it is
  "Not part of the gate."

True positives in this run: **0 of 4**.

## What was run

| Item | Value |
|---|---|
| Target | `github.com/anthropics/rattle` at `3237c1496` ("Initial release", 2026-12-17), shallow clone |
| Instrument | `vacuity_lint.py 2.0.1.dev0` at this repo's `0fe3ae0`, sha256 `a6c8a65d6a9150f67e7526e3256b89d9c298e0233cabaded40f07376096218c0` |
| Instrument selftest before the scan | `20/20 checks passed` |
| Command | `python3 -I vacuity_lint.py <rattle checkout>` |
| Exit | `1` |
| Raw output | [`scan_text.txt`](scan_text.txt) (paths rewritten from the sandbox prefix to `rattle/`, nothing else changed) |

Summary lines, verbatim:

```
python files scanned    : 74
verification-shaped     : 17
findings                : 4
declared intentional    : 0
```

## Each finding, read

| File | Rule | Reading | Evidence |
|---|---|---|---|
| `antt/tools/match-laws/law2/sort.py` | PRINTS_FAIL_ONLY | Caller-gated scorer | It writes `THE SCORE: of N admitted bases, M fail the law…`. `antt/tools/match-laws/run.sh` calls `holds` on `'^THE SCORE: of [1-9][0-9]* admitted bases, 0 fail the law'` and ends `echo "MATCH-LAWS RED"; exit 1` |
| `antt/tools/match-laws/law1/conv.py` | PRINTS_FAIL_ONLY | Caller-gated scorer | It feeds `law1/score.py`. `run.sh` greps that score for `By class.*letter … / 0` and for `^SUM +[0-9]+ +0 `, and a `NO SCORE` line is ruled RED |
| `antt/tools/match-laws/law1/score.py` | PRINTS_FAIL_ONLY | Caller-gated scorer | Same `run.sh` checks as above; its docstring says a lost file gives `NO SCORE` |
| `antt/bench/cross/summarize.py` | PRINTS_FAIL_ONLY | Not verification | Builds benchmark tables. `antt/bench/cross/README.md` says it is "Not part of the gate." The failure words count benchmark runs that failed |

The same `run.sh` also plants 9 faults. It goes RED unless all 9 are rejected
(`[[ "$(grep -c '^PLANT.*rejected' …)" -eq 9 ]] || say_red …`). That is a
sabotage control on the harness itself.

## What this suggests (not shown)

- **Caller-gated scorer** looks like a separate false-positive class. It
  differs from the classes VLFP001–003 handled. The file is a reporter by
  design, and the verdict lives in a non-Python caller. It ties to the open
  item that `walk()` yields only `.py` files.
- A fix would need cross-file and cross-language reasoning. That is outside
  this tool's file-level, heuristic scope (see `RULES.md`). The cheaper
  option is documentation: name this class as a known blind spot, the same way
  `assert True` was kept in VLFP001.

## Open door (unrun)

**P-OBS001-1:** across a registered sample of repos that use shell harnesses
for their gates, most PRINTS_FAIL_ONLY findings in Python files run by those
harnesses are caller-gated. Registered here as a question. Not run, and no
sample has been drawn.

E15 is unaffected. This observation changes no code and no registered outcome.

## Provenance

Claude (Anthropic, model Claude Opus 5.5) did the clone, the scan and the
reading of each finding, and wrote this note, at Chad Holland's direction on
2026-12-20. Chad has not yet reviewed it line by line. He is responsible for
the final artifact once he merges it. The readings of the four findings are
Claude's, checked against the cited source lines and not independently
reproduced.
