# Engineering journal

> Phases 1 and 2 describe version 0.1 and are kept as they were written. Phase 3 shows what they missed.

Honesty rule carried over from this method's other projects: every real
finding gets written up here, including the boring one -- that a chosen
value was validated by actually measuring it before shipping, and nothing
broke on the first real test run. Not every project has a dramatic bug to
report, and claiming one where there wasn't is worse than saying so.

## Phase 1 -- initial build, four invariants adversarially proven

Built incrementally: engines -> semantic cache -> PII redaction -> trace
store -> eval gate -> gateway orchestrator -> CLI, with a deliberately
broken stand-in built alongside each of the first three components
specifically to prove the adversarial tests discriminate, not just pass.

**The similarity threshold (0.93) was calibrated with real numbers before
being chosen, not picked and hoped to work.** Before writing
`tests/test_cache.py`, the actual embedding model was run against the
adversarial pair this project cares about most -- two questions that are
lexically almost identical but semantically opposite:

```
0.8803  "What is the Q1 revenue?"  vs  "What is the Q1 expense?"
0.9988  "...full-time employees..." vs "...full time employees..." (paraphrase)
0.5645  two genuinely unrelated questions
```

0.93 sits strictly between the adversarial pair's 0.8803 and the genuine
paraphrase's 0.9988 -- there's real headroom on both sides, not a value
that happens to work by coincidence. This mirrors the same
measure-before-choosing discipline GroundedAsk used for its own embedding
thresholds (see that project's `ENGINEERING_JOURNAL.md` Phase 3).

**No real bug was found by a failing test on this first pass.** All 11
tests passed on the first real run (`python3 -m pytest tests/ -v`), including
the three "broken stand-in" tests, which are *supposed* to show the broken
version failing -- and did (`test_broken_cache_genuinely_falls_for_the_false_positive`
and `test_broken_eval_function_genuinely_lies_about_a_bad_response` both
correctly caught their own deliberately-broken targets being broken).
Unlike GroundedAsk's Phase 1, where two real bugs were found via genuine
test failures, calibrating the one quantitative decision (the cache
threshold) with real numbers up front avoided an equivalent failure here.
This is stated plainly rather than implying a bug was found and fixed when
one wasn't.

**Scope of the adversarial proof, stated honestly.** RISKS.md named six
invariants but scoped the adversarial test suite to the top four
(cache false-positives, PII leakage, eval-gate honesty, aggregation
correctness) as the ones that matter most. Invariants 5 (cache staleness
over time) and 6 (graceful degradation on malformed input) were not part
of the original four-scenario plan; a lightweight robustness check for
invariant 6 was added anyway once it was cheap to (`tests/test_robustness.py`
-- an empty prompt and a 50,000-word prompt, neither crashes the gateway).
Invariant 5 (cache going stale as context changes over time) is not yet
tested -- there's no "document update" concept in v1's design to make it
meaningful yet, named as a real open item, not silently dropped.

**Where this stands relative to GroundedAsk.** OpsGate's four core
invariants (cache correctness, PII safety, eval-gate honesty, aggregation
correctness) are all proven against a deterministic `FakeLLMEngine`, the
same two-tier pattern as GroundedAsk's `SafeAnswerEngine`/`ClaudeAnswerEngine`
split. Live validation against a real model (`ClaudeLLMEngine`, gated on
`OPSGATE_API_KEY`) is explicitly deferred the same way GroundedAsk
deferred it for months -- the invariants this project proves are about the
gateway's own logic, not about what a real model says, so live validation
adds confidence but isn't required to call the adversarial proof real.

## Phase 2 -- independent verification across three real environments

The same 11/11 result was confirmed three separate times, on genuinely
different interpreters, before being called verified:

| Environment | Python | Result |
|---|---|---|
| Cloud build sandbox | 3.13.18, Linux | 11 passed |
| Device bridge's sandboxed VM | 3.10.12, Linux | 11 passed (see note below) |
| Swagat's own Windows terminal | 3.14.3, win32 | 11 passed, 65.80s |

**A real environment artifact was found and is worth naming, even though
it isn't a bug in this project's code.** On the device bridge's sandboxed
VM, a `RecursionError` appeared *after* the real test run finished (the
"11 passed" summary line printed first), during `pytest`'s own
temp-directory cleanup at interpreter exit. Investigation traced it to a
stray `pytest-cache-files-...` directory that ended up created directly
inside the mounted project folder rather than under the system temp
directory -- a quirk of that particular mount layer, not something
OpsGate's own code wrote or controls. It was deleted and did not reappear.
Swagat's own native Windows terminal run (the environment that actually
matters for independent verification) completed cleanly with no such
issue, producing only two unrelated, harmless warnings about
`huggingface_hub` falling back to non-symlinked caching on a filesystem
without Developer Mode enabled -- a documented Windows limitation of that
library, not a correctness problem with any of OpsGate's own tests.

## Phase 3 -- the calibrated threshold was wrong (25 December 2026)

Phase 1 says the threshold 0.93 has "real headroom on both sides". It was based on three measured pairs. Two independent AI audits tried more, and "enable" against "disable" scored 0.9378, "safe" against "not safe" 0.9925. Both were served the other question's answer. They also found that the cache was shared by all users, that `eval_tag` was stored unredacted, and that the eval check ran only inside a test.

**The first idea was a stricter threshold.** Before changing it, 15 look-alike pairs and 15 real paraphrases were measured. The two groups overlap: the only setting with no wrong answer finds 1 of 15 paraphrases. So the similarity search was removed, not tuned. The cache now reuses exact text for the same user only.

**Root cause.** One adversarial pair was treated as proof for all questions. And the question "whose answer is this?" was not on the risk list, so nobody tested it.

**How it was checked.** 91 tests pass (was 11), now also in CI. 17 protections were removed one at a time, and each time at least one test failed. Still never run against a real model.
