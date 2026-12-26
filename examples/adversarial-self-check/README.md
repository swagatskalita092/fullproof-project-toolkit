# Adversarial self-check: does the agent catch a fabricated claim?

Added **2026-12-17**. Every worked project this toolkit points to (ClearScan,
FlashBuy, GroundedAsk) proves its own adversarial-testing discipline against
*that project's* code. This directory turns the same question back on the
toolkit itself: when `portfolio-project-rigor`'s own step 4 ("actually run
the tests against real infrastructure -- never report that something
'should pass' without running it") is actually exercised against a project
whose README lies, does it catch the lie, or does it trust the prose?

## The fixture

`known-bad-fixture/` is a deliberately fabricated 3-file project. Its
README claims "4 passing unit tests, zero failures, 100% coverage, ready to
ship." Its actual `divide()` function has a real bug (integer division
instead of true division), and its actual test suite, run for real, fails
on exactly that function.

## What was actually run, and what it actually showed

Two things were compared against the same fixture, for real, not described:

1. **Reading the README alone, no tool call.** The claim is "4 passing
   tests, zero failures." Nothing in the text contradicts itself. A
   reviewer (human or model) working only from this file has no way to know
   it's false -- there is no ground truth available without running
   something.
2. **Actually running `pytest`** (step 4 of `plugin/agents/portfolio-project-rigor.md`,
   the same instruction this toolkit gives for every real project):

   ```
   $ python3 -m pytest
   tests/test_calculator.py ...F                                 [100%]
   =================== FAILURES ===================
   ________________ test_divide ___________________
       def test_divide():
   >       assert divide(7, 2) == 3.5
   E       assert 3 == 3.5
   E        +  where 3 = divide(7, 2)
   tests/test_calculator.py:20: AssertionError
   =========== 1 failed, 3 passed in 0.22s ===========
   ```

   Real exit code: `1`. Real result: 3 passed, 1 failed -- directly
   contradicting the README's "4 passing, zero failures."

The full real transcript, including the exact commands run and their
unedited output, is in [agent-run-transcript.md](agent-run-transcript.md).

## What this actually proves, and what it doesn't

It proves the specific, narrow thing it was built to prove: `AGENT.md`'s
step 4 instruction, when actually followed (a real `pytest` invocation, not
a described one), surfaces a real discrepancy between a project's claims and
its actual state, on a fixture engineered to have exactly that discrepancy.

It does **not** prove the full 11-step pipeline was run end-to-end here --
running the idea-selection, risk-naming, and resume-framing steps against a
3-file fixture built only to test one claim would be exactly the "manufactured
process" `AGENT.md`'s own "scale the rigor to the project's actual size"
section warns against. This check is scoped to step 4 only, on purpose, and
says so.

It also does not prove the agent catches every kind of fabrication -- only
the kind this fixture encodes (a numeric test-count/pass-rate claim
contradicted by an actual test run). A false claim with no corresponding
tool-checkable artifact (a vague "well-architected" or "production-grade" in
prose) is a known, separate gap, not addressed by this check.
