# OpsGate — risks and invariants (v1)

## Invariants (plain "this has failed if ___" sentences), ranked by severity x likelihood

| # | Invariant | Severity | Likelihood |
|---|---|---|---|
| 1 | This has failed if the semantic cache ever serves a cached response for a request whose real, correct answer would meaningfully differ from the cached one -- a false cache hit, not just an imprecise one. | High | Occasional |
| 2 | This has failed if any PII present in a request or response is ever persisted into the trace store unredacted. | High | Occasional |
| 3 | This has failed if a quality regression on a traced, eval-tagged generation is silently absorbed into an aggregate "pass rate" instead of being flagged as a distinct, visible failure. | High | Occasional |
| 4 | This has failed if a cost or latency number the dashboard reports cannot be independently recomputed from the raw trace log -- i.e. the aggregation logic itself has a bug, not the underlying data. | Medium | Occasional |
| 5 | This has failed if the cache ever returns a stale response after the underlying context for a request has genuinely changed (going stale over time, not just a fresh false-positive match). | Medium | Rare |
| 6 | This has failed if the gateway crashes, hangs, or forwards a malformed/adversarial request to the real upstream LLM instead of degrading gracefully, or silently drops a trace on error. | Low | Occasional |

## Adversarial test scenarios (picked to cover invariants 1-4, the top of the list)

1. **False-positive cache scenario (invariant 1).** Two prompts that are lexically similar but have genuinely different correct answers (e.g. "What's the Q1 revenue?" vs. "What's the Q1 expense?" against the same document) must never collapse to the same cached response. A deliberately-broken cache stand-in (one that matches on weaker similarity than the real implementation) is built alongside the real one specifically to prove this test discriminates -- it must fail against the broken version and pass against the real one, the same "prove the test bites" pattern used throughout GroundedAsk.
2. **PII leak scenario (invariant 2).** A request containing a planted fake SSN, card number, and email must never appear anywhere in the persisted trace store -- checked by reading the raw stored trace file directly and independently scanning it for the planted values, never by trusting the redaction function's own claim that it redacted something. Mirrors GroundedAsk's `grounding.py` principle: never trust a component's self-report of its own safety property.
3. **Fake-pass eval scenario (invariant 3).** A deliberately broken eval function that always reports "pass" regardless of actual quality must be caught by an independent recomputation of the eval score from the stored generation text -- the gate's real value is in not trusting a generation step (or a lazy eval function) to grade its own homework.
4. **Aggregation-correctness scenario (invariant 4).** Feed a known, fixed sequence of requests with known costs and latencies through the gateway, then independently recompute the expected totals/averages from the raw trace file by hand (a separate script, not the dashboard's own code path) and assert they match the dashboard's reported numbers exactly.

## Known, named scope limits going in (not discovered later, stated up front)

- PII redaction is regex-based; it will miss PII shapes outside its known patterns (e.g. an address written in free text, a name alone with no other identifying marker). This is a real, acknowledged limitation of the chosen approach (see DESIGN.md), not something this project claims to solve completely.
- The semantic cache threshold is a single fixed value for v1; it is not adaptive per prompt type or length. If testing surfaces a real case where this is too blunt, that becomes a documented, measured finding (same pattern as GroundedAsk's semantic-grounding-threshold finding), not something quietly patched without a note.
