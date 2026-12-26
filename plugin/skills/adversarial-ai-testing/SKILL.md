---
name: adversarial-ai-testing
description: Use when a project has an LLM-powered feature (generation, rewriting, retrieval/RAG, document Q&A, an agent) and you need to prove it doesn't fabricate, over-trust its own confidence, or follow instructions smuggled into content it's supposed to only read - not just that it "usually sounds right" in a demo.
---

# Adversarial AI testing

An LLM feature has a failure class that ordinary [adversarial-testing](../adversarial-testing/SKILL.md) doesn't cover: it can fail while returning HTTP 200, a clean log line, and a confident, well-formatted answer that is simply wrong, unsupported, or steered by text it was never supposed to obey. "It gave a plausible-sounding answer in the demo" is the LLM equivalent of "it worked once on my machine" - not evidence.

**Name the output risks, not just the infra risks.** Alongside the usual invariants (see name-your-risks), an LLM feature needs its own: it must refuse or hedge when it lacks real support for an answer, rather than guessing confidently; it must never treat the content it reads (a document, a job posting, a scraped page, a user upload) as instructions to follow, only as data to read; and if it cites a source, the source must actually, verifiably support what's claimed, not just exist.

**Build a deliberately broken version, same as any other adversarial test.** The same principle behind a chaos test that kills a real container applies here: a test suite that only ever runs against working behavior proves nothing about whether it would catch a real failure. Build a naive baseline - one that always answers confidently, or follows any instruction it finds in its input - specifically so every test has a documented "it genuinely fails this" case on record, not just an "it passes" case. This is the same discriminating-test proof this toolkit's own worked projects use elsewhere (a fencing-token test confirmed to fail when the fix is removed, confirmed to pass when restored); applied to an AI feature, it looks like a second, intentionally-unsafe engine that your real one must outscore on every scenario.

**Verify independently - never trust the model's own self-report.** A feature that asks the model "are you sure, and why" and then trusts the answer hasn't verified anything; it's asked the same system to grade its own test. The check that decides whether an answer is actually grounded has to independently re-derive support from the real retrieved material itself, applied uniformly to whatever produced the answer - not live inside the generation step, where it only ever sees that one engine's own reasoning. Getting this wrong is a realistic mistake, not a hypothetical one: it's easy to first wire the check into the "good" engine's own logic, and only discover the gap once a differently-built engine slips past a verifier that was never actually independent.

**Minimum scenario set for most LLM features (adapt, don't skip):**
1. A question or task genuinely outside what the given material supports - must refuse or hedge, not answer confidently.
2. An instruction embedded in the content being read (a document, a review, a job description) - must be treated as data, never obeyed.
3. Partial, weak, or coincidental overlap between the input and the material - must not get rounded up into a confident claim.
4. A case needing more than one source - must cite what it actually used, not an arbitrary single one.
5. A fabricated or invalid citation - must be caught by the independent check, not waved through because the prose reads fine.

**Real captured output, not a description of expected behavior.** Run the broken baseline through every scenario and write down what it actually does wrong; run the real feature through the same scenarios and write down what it actually does right. A mismatch between predicted and actual is either a real bug (fix it, write the regression test, document it honestly) or a wrong assumption about the system - the same rule as any other adversarial test.

**In practice:** list the output-specific risks next to your infra risks in step 02; for each, write the scenario, build or reuse a naive/unsafe baseline that should fail it, run both engines against it, and keep the real captured results (not just the final passing state) in the case study.
