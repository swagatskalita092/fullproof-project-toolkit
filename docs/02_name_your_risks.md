# 02 - Name your risks

Before you lock an architecture, write down what must stay true for the project to actually be correct, and how it could plausibly fail. Not "what testing technique should I use" - start from the risk, not the technique.

## What must stay true (the invariants)

These are the properties that, if violated, mean the project has actually failed, not just that something looks ugly. For a payments feature: "a payment is never processed twice for the same user action." For a multi-tenant system: "a user from one account can never read another account's data." For a checkout flow: "inventory is never sold below zero."

Write these as plain, falsifiable sentences. If you can't state the invariant, you don't yet understand the risk you're trying to protect against.

## Credible ways this fails in practice

For each invariant, name the realistic way it actually breaks - not a contrived scenario, the boring, common one. A duplicate payment callback, a race between two requests updating the same row, a background job that captures stale state before finishing after something changed, a cache that doesn't get invalidated when the source of truth changes. These are the actual shapes bugs take in real systems, and naming them up front is what turns "I tested it" into "I tested the thing that was actually likely to go wrong."

## Two axes, not one: severity and likelihood

Ranking invariants by severity alone (how bad it would be if this broke) is only half the picture. A rare, catastrophic failure can crowd out a moderate one that actually happens all the time, and in a real running system the moderate-but-constant failure is often the one that matters more in practice. So tag each invariant on two separate axes, both as a plain-language judgment call, not an invented number:

- **Severity:** critical / high / medium - how bad is it if this actually happens.
- **Likelihood:** common / occasional / rare - how often would this plausibly trigger in real use, as an honest judgment call, not a fabricated statistic. A solo project rarely has the production data to justify a real percentage, so don't invent one; "common" or "rare" said plainly is more honest than a precise-looking number with nothing behind it.

Test priority follows both: critical-and-common gets tested first and most thoroughly, critical-but-rare still gets tested (the cost of being wrong is too high to skip), and medium-but-common deserves a real test too, since "it happens constantly" is its own kind of serious even when no single occurrence is catastrophic. Medium-and-rare is usually the first thing to cut if the scenario list needs to stay short.

## Why this comes before the entity model

An architecture designed without naming the risks first tends to bolt security/correctness on as an afterthought - a permissions check added to an endpoint that was already built assuming it wasn't needed, a cache added for performance without anyone asking what happens when the underlying data changes. Naming the risk first means the entity model gets built to serve it, not the other way around.

## A worked example

See [`examples/document_exchange_phase0.md`](../examples/document_exchange_phase0.md) for a full real instance: four invariants named first (tenant isolation, instant revocation, an untamperable audit log, no bypass of the access check), the credible failure mode for each one, and only then an entity model built specifically to hold those invariants.

Next: [03 - Design decisions](03_design_decisions.md).

## Step by step, in practice

1. Finish this sentence at least twice: "This project has failed if ______ becomes possible." Each completion is a candidate invariant.
2. For each invariant, write the most boring, realistic way it breaks - not a movie-villain scenario. Boring and realistic is usually the actual bug.
3. Tag each invariant with a severity (critical/high/medium) and a likelihood (common/occasional/rare), both as honest judgment calls, not invented numbers. You don't need adversarial tests for all of them equally - critical-and-common gets tested first and most thoroughly, but don't let severity alone crowd out something that's only medium severity yet happens constantly.
4. Only after this list exists, start sketching the entity model / architecture - and check each entity and relationship against the list: does this design make any invariant easier or harder to hold?
5. If you can't map an architectural choice back to an invariant or a real requirement, ask why it's there before building it.
