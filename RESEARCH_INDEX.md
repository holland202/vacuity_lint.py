# Research index

**[PRIOR_ART.md](PRIOR_ART.md)** — the existing tools and research this work sits downstream of,
what overlaps, and what E15's numbers can and cannot be compared against. Not an experiment record;
read it before citing any result here as new.


Plain-language map of the research records in this repository. Each folder keeps its own registration and results; nothing here replaces them. Status lines are copied from the records as of 2026-10-27.

| ID | Folder | What it asks | Status |
|---|---|---|---|
| E15 | [E15/](E15/) | Do repositories differ in how much verification-shaped code they contain (author's repos vs sampled repos with and without CI)? Three-arm prevalence study. | Run 2026-10-28 on the re-registration ([RESULTS.md](E15/run/RESULTS.md)): P1 and P2 not confirmed, P3 inconclusive, P4 passed. Author's median 11 vs 3 and 3; the historical gap does not reproduce. Self-tested |
| E15-B | [E15B/](E15B/) | Does the historical 1.2-per-repository figure reproduce on the author's repositories as they were on 2026-07-27, using E15 v2's instruments? Separates "the repositories changed" from "the figure does not reproduce". | Run 2026-10-29 ([RESULTS.md](E15B/run/RESULTS.md)): DOES NOT REPRODUCE by 0.057 (July mean 4.8571, line 4.8; 7 repositories). P1 refuted; P2 not confirmed, and could not have been at n=7. Post hoc: with the small repositories included, 2.8462. Self-tested |
| E16 | [E16/](E16/) | Do `vacuity_lint` and `mutation_probe` catch the test-weakening edits that agentic repair is reported to make? | Run: the two tools together caught 4 of 6 edits ([RESULTS.md](E16/RESULTS.md)) |
| E17 | [E17/](E17/) | Does swarm-verify's `ci` (an outside tool) refuse test-weakening patches it was not built against, in Node and Python? | Run 2026-10-28 ([RESULTS.md](E17/RESULTS.md)): pass withheld on 17 of 18 weakening patches; missed a weakened test helper outside the test files (Node). P4 refuted for Python. Self-tested |
| E17-B | [E17B/](E17B/) | Is E17's helper result decided by where the helper lives? The helper is moved across swarm-verify's path rule in both languages. | Run 2026-10-29 ([RESULTS.md](E17B/RESULTS.md)): 5 of 5 as registered. Caught in `tests/`, missed at the root and in `tests_support/`, in either language. Self-tested; the owner's look at the named sample is pending |
| IE1 | [independent/IE1/](independent/IE1/) | First independent evaluation of the tool, by Putluru Sandeep, with cases he wrote. | Evaluation received 2026-10-18; rerun addendum 2026-10-25 |
| IE1-A | [IE1A/](IE1A/) | Change the VL002 message from "prints" to "contains", since the rule counts any failure string constant. | Results appended ([RESULTS.md](IE1A/RESULTS.md)) |
| IE1-B | [IE1B/](IE1B/) | Should an empty `test_*` function (`def test_x(): pass`) be reported? | REGISTERED, NOT RUN |
| VL-FP-001 | [VLFP001/](VLFP001/) | Four static false passes: a tuple `assert`, `assert True`, a swallowed `AssertionError`, and a `test_` function in a file pytest never collects. `assert True` was kept as a documented blind spot. | Executed, self-tested ([RESULTS.md](VLFP001/RESULTS.md)) |
| VL-FP-002 | [VLFP002/](VLFP002/) | Count `pytest.fail()` as a fail path (a false alarm before the fix). | Executed, self-tested; R1–R5 held ([RESULTS.md](VLFP002/RESULTS.md)) |
| VL-FP-003 | [VLFP003/](VLFP003/) | Stop counting failure words inside tuple/list/set/dict literals (HTTP status-code tables gave false alarms). Trade-off: a failure message stored in a list and printed later is now missed. | Executed, self-tested; R1–R5 held, R6 open; merged before independent review of the trade-off ([RESULTS.md](VLFP003/RESULTS.md)) |
| E18 | [E18/](E18/) | Are absence-only tests (every assertion satisfiable by empty output) a statically detectable, actually occurring class distinct from the 19-smell taxonomy and VL001–VL004? | Run 2026-11-11 ([RESULTS.md](E18/RESULTS.md)): P1 8/8+0/8, P2 sabotage rejected, P3 54 findings in 93 test files across 4 public repos; P4 (hand audit, device rerun, promotion) NOT RUN. Self-tested |
| CB-001 | [CB001/](CB001/) | Does a channel-blind check (compares RGBA images on alpha only, so lost colour passes) get flagged by `vacuity_lint` or `mutation_probe`? Idea from an outside AI agent's comment on principia-artificialis#26. | Run 2026-11-26 ([RESULTS.md](CB001/RESULTS.md)): P1–P4 confirmed. Neither tool flags it (0 findings; mutation score 100%, n = 1) while it misses the defect at 4/4 pixels. Pinned as a documented blind spot in CI. P5 (suite_mutation_probe) NOT RUN. Self-tested |
| CI-001 | [CI001/](CI001/) | If a check in a GitHub Actions step failed, would the step go red? A new scanner, `vacuity_ci.py`, judged by PyYAML, by real bash and by the real checkers. | Run 2026-12-23 ([RESULTS.md](CI001/RESULTS.md)): 3 of 368 much-used projects have a line where it would not. P4, P6, P8 and P10 refuted; half of the first findings were false alarms, found by reading |
| Issue #7 | [maintenance/](maintenance/) | Engineering maintenance record: scanner coverage errors, non-vacuous CI controls. Not a preregistered experiment. | Record |

"VL-FP" numbers cover scanner precision defects in either direction (false pass or false alarm); each record states its direction. "Self-tested" means the author ran it; only IE1 is independent.
