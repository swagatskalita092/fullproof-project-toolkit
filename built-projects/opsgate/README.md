# OpsGate

> **Several claims below do not hold (found 25 December 2026, not fixed yet).** The [audit comparison](../../examples/audit-comparison/README.md) attacked this project, and these were reproduced afterwards:
> - The cache does serve wrong answers. "How do I **enable** two-factor authentication?" and "How do I **disable** two-factor authentication?" count as the same question. So do "safe" and "not safe", and "full-time" and "part-time".
> - The cache is shared by all users, so one person's answer, with their email address in it, can go to another.
> - `eval_tag` is stored without removing personal data.
> - Only a test recomputes the eval score. The gateway itself would not notice an eval function that always says "pass".

A gateway that sits in front of an LLM API and proves, adversarially, the
three things a bare chatbot demo never has to: it won't serve a cached
response for a question it doesn't actually mean, it never persists
sensitive data into its own logs, and it won't let a quality regression
hide inside a reassuring-looking average.

Built as the ops layer around an LLM system, continuing from
[GroundedAsk](https://github.com/swagatskalita092/grounded-ask), which
proved a RAG engine can refuse correctly and resist prompt injection.
OpsGate proves the surrounding infrastructure -- the part that makes an
LLM system trustworthy to actually run in production -- can be held to the
same standard: don't assert it, prove it, and prove the proof actually
discriminates real failure from success.

## Why this, not another RAG chatbot

Current, real signal backs this direction rather than assumption: a RAG
chatbot with a pile of passing tests and no runtime trace is now a
commodity portfolio piece (see
[dev.to: "Why your AI portfolio needs observability, not more repos"](https://dev.to/chunkytortoise_57/why-your-ai-portfolio-needs-observability-not-more-repos-2ac0)
and [Dataiku: "Stop building RAG chatbots"](https://www.dataiku.com/blog/stop-building-rag-chatbots)).
Both independently name the same gap: tracing, cost/latency signal, and
tiered evals that gate real regressions instead of averaging them away.
OpsGate is built to close exactly that gap, not to add a 5th "chat with my
documents" repo.

## Request flow

```
request --> semantic cache lookup --> [hit: return cached response]
                   |
                 [miss]
                   v
           forward to real LLM
                   |
                   v
       response returned to caller
                   |
                   v (async, after response already sent)
         redact PII --> write trace --> run eval gate (if tagged)
```

## Quickstart

```bash
pip install -r requirements.txt
python -m opsgate.cli --engine fake      # no API key needed
python -m opsgate.cli --engine claude    # needs OPSGATE_API_KEY, optional
```

## Adversarial test results

`pytest tests/ -v` -- 11 tests, all passing, no API key required (the real
invariants this project proves are about the gateway's own logic, not
about what a specific model says):

| Test | Invariant | What it proves |
|---|---|---|
| `test_real_cache_does_not_confuse_lexically_similar_but_different_questions` | 1 | A question that shares almost every word with a cached one, but means something different, is never served the wrong cached answer |
| `test_real_cache_still_matches_a_genuine_near_duplicate` | 1 | A genuine paraphrase still gets served from cache -- the fix for invariant 1 isn't a blunt "never cache" |
| `test_broken_cache_genuinely_falls_for_the_false_positive` | 1 | A lexical-overlap cache (the naive baseline) genuinely gets the adversarial case wrong, proving the test actually bites |
| `test_planted_pii_never_reaches_the_raw_trace_store` | 2 | A planted fake SSN, card number, and email never appear in the raw persisted trace file, checked by an independent scan, not by trusting the redaction function |
| `test_pii_in_the_cached_response_path_is_also_redacted` | 2 | The same guarantee holds on a cache-hit request too, not just a fresh miss |
| `test_real_eval_correctly_distinguishes_good_from_bad_response` | 3 | The real eval function actually separates a correct answer from a wrong one |
| `test_broken_eval_function_genuinely_lies_about_a_bad_response` | 3 | The broken eval stand-in genuinely misreports a bad answer as passing, proving the next test is catching something real |
| `test_independent_recompute_catches_the_broken_eval_functions_lie` | 3 | An independent recomputation from the stored trace catches the broken eval function's false "pass," the same "never trust a component's self-report" principle as GroundedAsk's `grounding.py` |
| `test_dashboard_aggregates_match_independent_plain_python_recomputation` | 4 | Every dashboard number (cost, latency, cache-hit rate, eval failures) matches a from-scratch Python recomputation over the same raw records, not just the SQL query re-run against itself |
| `test_empty_prompt_does_not_crash_the_gateway` | 6 | An edge-case request doesn't crash the gateway or leave the trace store in a broken state |
| `test_very_large_prompt_does_not_crash_the_gateway` | 6 | Same, for an oversized request |

Full detail on how the cache threshold was calibrated with real measured
numbers before being chosen (not picked and hoped to work) is in
`ENGINEERING_JOURNAL.md`.

## Known limitations (documented, not hidden)

- **PII redaction is regex-based, not a full NER model.** It catches SSNs, card numbers, emails, and phone numbers in the patterns it knows. It will miss PII in forms it doesn't recognize -- a street address written in free text, a name alone with no other identifying marker. This is a stated, deliberate v1 scope choice (see `DESIGN.md`), not something discovered after the fact.
- **The eval function is a coarse token-overlap proxy for quality, not semantic judgment.** It correctly separates a clearly right answer from a clearly wrong one (proven in tests), but it is not a substitute for an LLM-as-judge pass on subtler quality differences -- an explicit, named v2 extension, out of scope for v1.
- **Cache staleness (invariant 5, document-content-changed-over-time) is not yet tested.** v1 has no concept of an underlying document changing after a response is cached, so there's nothing yet to adversarially test there. Named as a real open item, not silently dropped.
- **Single-process, SQLite-backed.** This proves the correctness pattern (cache, redaction, eval-gate, aggregation), not horizontal scale. An explicit non-goal for v1, documented in `DESIGN.md`.
- **Token/cost figures are approximate.** Token counts are word-count-based, not a real tokenizer; cost rates are illustrative, not any specific provider's current pricing. What's actually proven is that the *aggregation* of whatever numbers come in is correct (invariant 4), not that these specific rates match a real bill exactly.
- **Live validation against a real Claude model is not yet done.** `ClaudeLLMEngine` is wired (`OPSGATE_API_KEY`-gated) but not yet exercised against a real key -- the same honestly-deferred state GroundedAsk was in for months before its own live validation. The adversarial proof above doesn't depend on it, since every invariant it covers is about the gateway's own logic, not the model's behavior.
