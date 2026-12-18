# OpsGate — design (v1)

## What this is

A transparent gateway that sits in front of an LLM API (Anthropic Claude to
start, provider-pluggable the same way GroundedAsk's engine layer is).
Every request to it does three things that matter in real production LLM
systems and that a bare chatbot demo never has to prove: it tries to avoid
re-paying for a request it's effectively already answered (cost-aware
semantic cache), it records exactly what happened without ever leaking
sensitive data into its own logs (PII-safe observability), and it refuses
to let a quality regression disappear into a reassuring-looking average
(an eval gate with teeth).

This is the ops layer GroundedAsk never had. GroundedAsk proves a RAG
engine can refuse correctly and resist injection. OpsGate proves the layer
*around* an LLM system — the part that makes it trustworthy to actually
run — can be held to the same adversarial standard. OpsGate's first real
subject can be GroundedAsk's own `ClaudeAnswerEngine` calls, continuing
that project rather than duplicating it.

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
                   v (async, after response sent -- never blocks the caller)
         redact PII --> write trace --> run eval gate (if tagged) --> update aggregates
```

## Provisional decisions

| Decision | Alternative rejected | Why | Revisit if |
|---|---|---|---|
| Semantic cache match uses embedding cosine similarity against a fixed, conservative threshold | LLM-judged equivalence per cache lookup | Judging equivalence with another LLM call costs as much latency/money as just answering for real -- it would defeat the entire point of a cache | Eval shows a single fixed threshold is too blunt across different prompt types/lengths |
| PII redaction is regex-based pattern matching (SSNs, card numbers, emails, phone numbers) applied before any trace is persisted | A full NER-based PII model | Lightweight, no extra model dependency, matches the real pattern found in current practice (see research below); its real limitation (regex misses some PII shapes, e.g. free-text addresses) is named honestly, not hidden | A real false-negative is found in testing that a slightly richer pattern set would have caught |
| Trace writing is asynchronous, submitted as a background task only after the response is already sent to the caller | Synchronous trace write in the request path | A latency/cost-focused tool must not itself add latency to every request -- the real "Sync Sidecar" pattern this design is based on, not invented from nothing | Never, for v1 -- tracing must stay off the critical path by design |
| Storage is a single SQLite file, not Postgres | A multi-instance Postgres-backed service | This project demonstrates the *pattern* (cache correctness, leak-free tracing, honest eval gating), not horizontal scale -- an explicit non-goal, not an oversight | Swagat wants a second phase proving the same invariants under concurrent/multi-process access |
| The eval gate's "pass" result is independently recomputed from the stored trace, never trusted from the generation call's own self-report | Trust whatever quality score the generation step reports | Same "never trust the engine's own self-report" principle GroundedAsk's `grounding.py` already proved out -- a component grading its own homework is exactly the failure mode worth adversarially testing | N/A -- this is the core invariant the whole eval-gate half of the project exists to prove |

## Non-goals (v1)

- No multi-tenant auth, billing, or rate-limiting system -- this proves an infra *pattern*, not a SaaS product.
- No fine-tuning / DPO data collection pipeline, even though the research this idea is based on mentions it as a natural next step -- out of scope for v1, a possible real extension later.
- No horizontally-scaled / multi-process deployment -- single-process by design (see decisions table).
- No support for streaming responses in v1 -- added only if it turns out to matter for the invariants being proven.

## Why this direction, not a RAG chatbot

Real, current signal (not assumption) backs this: a RAG chatbot with tests
and no runtime trace is a commodity portfolio piece right now (see
[dev.to: "Why your AI portfolio needs observability, not more repos"](https://dev.to/chunkytortoise_57/why-your-ai-portfolio-needs-observability-not-more-repos-2ac0)
and [Dataiku: "Stop building RAG chatbots"](https://www.dataiku.com/blog/stop-building-rag-chatbots)).
The differentiator both describe is exactly what OpsGate is built to prove:
tracing, cost/latency signal, tiered evals that gate real regressions
instead of averaging them away, and PII-safe logging by default.
