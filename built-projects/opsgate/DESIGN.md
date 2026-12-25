# OpsGate — design (v1)

## What this is

A transparent gateway that sits in front of an LLM API (Anthropic Claude to
start, provider-pluggable the same way GroundedAsk's engine layer is).
Every request to it does three things that matter in real production LLM
systems and that a bare chatbot demo never has to prove: it tries to avoid
re-paying for a request it's effectively already answered (cost-aware
cache), it records exactly what happened without ever leaking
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
request --> cache (same user, same text) --> [hit: return the answer]
                 |
               [miss]
                 v
              real LLM --> eval, if a reference was given --> answer to the caller
                 |
                 v (background thread)
        redact --> write trace
```

## Decisions

| Decision | Instead of | Why | Revisit if |
|---|---|---|---|
| The cache reuses exact text only | Embedding similarity with a threshold (version 0.1) | Measured: no threshold avoids wrong answers and still finds repeats, see `evals/RESULTS.md` | A method shows no wrong answers on the look-alike pairs |
| Every entry belongs to one user, and `user_id` is required | One cache for everyone | An answer can hold personal data | A caller can prove that some answers are public |
| Entries expire after an hour | Keep forever | The facts behind an answer change | Hit rate matters more than freshness |
| Redaction by patterns, removing too much rather than too little | A language model that finds names | No extra model to run | Names or addresses must be found |
| Traces are written in the background | Write before answering | Storing must not delay the answer | A lost trace after a crash is not acceptable |
| The dashboard scores answers again | Trust the stored score | A broken eval function would look perfect | The eval becomes a model whose score cannot be repeated |
| One SQLite file | PostgreSQL | One process is enough here | Several processes are needed |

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
