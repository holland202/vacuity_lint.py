# OBS-001 follow-up | Who enforces a printed score?

**2026-12-20 · Review plan only.** P-OBS001-1 remains unrun. No sample
has been selected or frozen. The original observation remains exploratory.
No scanner or rule changes.

## Record after merge

[PR #37](https://github.com/holland202/vacuity_lint.py/pull/37) merged at
[1bbdc51](https://github.com/holland202/vacuity_lint.py/commit/1bbdc51654698045e421de9c3279def785b5f181).
The [scan](scan_text.txt) lists four PRINTS_FAIL_ONLY warnings among 74 Python
files, 17 verification-shaped. [Claude's source review](README.md) classified
three as scorers whose caller enforces the verdict and one as a benchmark
summarizer outside the gate. All four were judged false positives in context.
These are reported classifications from one repository, not a prevalence estimate.
The scanner matched the file-level pattern described in [VL002](../../RULES.md).

Related work in Sovereign Veritas:
[paired histories #127](https://github.com/holland202/sovereign-veritas/pull/127)
and [reproduction #128](https://github.com/holland202/sovereign-veritas/pull/128).
The shared question is what a local observation can establish when the deciding
action happens elsewhere. The two projects use different tests and denominators.

## Preserve the original question

[P-OBS001-1](README.md#open-door-unrun) asks whether most PRINTS_FAIL_ONLY
findings in Python files run by shell gate harnesses are caller-gated.
Use the following proposed scoring rules for a future sample registration.

- Count one eligible finding per repository revision and Python path.
  Require a documented gate that invokes the file directly or through a
  traceable chain. Record the path from invocation through the final verdict.
  Keep files with no qualifying invocation in an exclusion log.
- Label **caller-gated** only when the caller consumes that output and an
  unacceptable score or absent required score makes the gate fail. Cite the
  invocation, output condition and propagated failure. A printed message alone
  is insufficient. Record mixed behavior or unclear enforcement as unresolved.
- Keep confirmed eligible but unresolved findings in the denominator. If
  eligibility itself is unclear, list it separately and withhold the overall
  verdict until adjudicated. Keep repositories with zero findings visible.
- Let N be eligible findings, C confirmed caller-gated, U unresolved.
  Support a strict majority if 2C > N. Refute it if 2(C + U) <= N.
  Otherwise report inconclusive. N = 0 is always inconclusive.
  Report per-repository counts and leave-one-repository-out results alongside
  the pooled finding count. Multiple files behind one harness are correlated.
- Before scoring, check the rubric on two local examples with identical Python
  output. One shell caller propagates failure for a bad or missing score.
  The other just logs and returns success. If labels do not differ, stop and
  repair the rubric in a dated amendment. Exclude controls from the sample.

## Handoff for Claude

1. Review these rules for overlap with existing VLFP work. Use Rattle only
   for calibration. Exclude it and its forks from the prospective sample.
2. Before inspecting scan outcomes, propose and commit the sampling frame,
   eligibility rules, sample size, deterministic selection, revision manifest,
   deduplication and handling of unavailable sources. Record scanner version,
   digest, self-test, commands and output retention. Do not silently replace cases.
3. Use static source review for external repositories. Keep controls local.
   Preserve the first labels before a second reviewer sees them, record
   disagreements and cite evidence for adjudications. Keep original failures.
4. Return a protocol for review before a new run. Separate a later documentation
   or scanner change from measurement. No change to E15 is proposed.

Prepared by ChatGPT (OpenAI) at Chad Holland's direction. No new corpus results,
human sign-off or endorsement by Anthropic are claimed.

## Draft registration A1 · 2026-12-20 · approval pending

This draft makes the [initial scoring plan](https://github.com/holland202/vacuity_lint.py/blob/9d325895c8044a81ed83bc6dcff90261a66ab1ef/observations/OBS001_rattle/FOLLOW_UP.md)
more precise before sampling. No population has been inspected for selection.
Chad must approve the protocol before drawing a sample. Freeze the resulting
manifest in a separate commit before any scan. Keep E15 untouched.

**Frame and selection.** Proposed frame: the first 100 public, non-archived,
non-fork repositories returned by GitHub repository search for
`language:Python stars:>=1000 archived:false fork:false`, sorted by stars
descending, one page of 100. Archive the exact response, query and UTC time.
If incomplete, stop. Resolve and record each default-branch SHA. Exclude Rattle,
its mirrors, scanner development fixtures and duplicate trees. Sort by descending
stars then full name ascending. Before seeing scanner results, inspect only
workflow and shell wiring for a CI-invoked shell script whose failure can fail
the job and which invokes a repository Python file. Take the first 10 eligible
distinct repositories. Log exclusions. Stop as incomplete if fewer qualify or
if a revision cannot be pinned. No post-scan replacements. Inference is confined
to this convenience sample.

**P1.** Use P-OBS001-1 and the majority bounds above. Distinguish two units:
a path counts as caller-gated when a returned calculation or emitted report
from that path feeds an enforced verdict, including an imported helper. Also
report a narrower sensitivity analysis restricted to shell-checked reports
the file itself produces. Keep the same eligible denominator. Count each path
once. Separate invocation-only diagnostics from the data actually consumed.
Record mixed or untraced behavior as unresolved. Keep per-harness group IDs.

**P2.** Use the two predeclared local controls with valid, invalid and missing
score inputs. Both accept valid output. Only the enforcing caller must fail for
invalid and missing output. A failed control invalidates scoring. External code
is read statically only. A matching filter alone cannot establish that a scorer
detects every underlying failure.

**Instrument and evidence.** Pin the scanner at the #37 merge, verify its
file digest against OBS-001, run its documented self-test and require the same
20 checks to pass before scanning. Use the [OBS-001 command](README.md) per
checkout. Preserve exit status, stdout, stderr, interpreter, OS, revision,
candidate list, exclusions, source spans, first and second labels and reasons.
Distinguish a findings exit from an execution error. Require a complete scan
and adjudication of eligibility before issuing a verdict. Publish both raw
counts and majority bounds. A tied split cannot support “most”.

No scanner edit, sample draw, external execution or scientific result accompanies A1.
