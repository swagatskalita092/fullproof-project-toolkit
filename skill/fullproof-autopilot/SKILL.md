---
name: fullproof-autopilot
description: Use when the user wants a new portfolio project built autonomously end-to-end -- either from scratch (search for what's worth building) or from an idea they give you -- applying the Fullproof Project Toolkit's risk-first methodology through build, adversarial testing, docs, and push, with minimal check-ins.
---

# Fullproof Autopilot

This skill is the autonomous counterpart to the Fullproof Project Toolkit's `portfolio-project-rigor` orchestrator skill. That skill assumes a human (or Claude, session by session) manually driving each phase and a project already chosen. This skill removes both assumptions: it can pick the project itself, and it drives the whole pipeline with only three real checkpoints, not one per step.

The deliverable every run produces is a real, working, adversarially-tested, honestly-documented, git-pushed project -- not a plan, not a mockup, not a set of docs describing a project that doesn't exist yet. (Two real examples built this way: OpsGate, an LLM gateway proving cache correctness, PII-safe tracing, and eval-gate honesty, and Leaseward, a multi-tenant backend proving revocation-safe permission checks, tenant isolation, and a tamper-evident audit log -- see `built-projects/` in this repo for both in full.)

## Before anything else: load context

- If this user has project memory, career docs, or a stated portfolio/job-search direction available to you, read it -- their target roles, constraints, and existing project history. Don't invent this if it isn't there: ask for it in Phase 0 instead of assuming.
- If a project history is available, use it only to avoid redundancy -- a new project shouldn't just re-skin one the user already has. If no history is available (a first run, or a user with no prior projects), skip this check rather than guessing at what they might have built.
- Read the Fullproof Project Toolkit's own docs (this repo's `docs/` and `README.md` -- treat your own local copy as the source of truth; `github.com/swagatskalita092/fullproof-project-toolkit` is only a fallback reference if the repo itself genuinely isn't available locally) for the actual phase-by-phase method and the severity x likelihood risk-ranking format, so this skill applies the real method, not a paraphrase of it.
- **Read the run log**, if one exists (project memory's `areas/fullproof-autopilot-runs.md`, or wherever this user's prior-run notes live) -- past runs' picks, rejections, and real outcomes. This is what makes each run smarter than the last instead of starting cold every time: don't re-propose a domain or idea shape already rejected with a stated reason, don't re-research a question the log already answered with real sources, and do notice a pattern across runs and let it inform how candidates are framed this time, without treating two data points as a hard rule. If no log exists yet, this run will start one (see "After the run," below).

## Phase 0 -- intake questions (run first, every time, via AskUserQuestion with real options)

Before researching or building anything, ask the user a short set of structured questions so the rest of the run proceeds on their actual preferences instead of assumptions. If the context load above didn't surface their target roles/domain, ask for it directly here rather than guessing:

1. **Starting point** -- do they already have an idea, or should this skill search for one? (Options: "I have an idea" / "Search for one" / "Search, but steer it toward <a domain they name>".)
2. **If searching: domain focus** -- options drawn from whatever's actually known about their interests and target roles (from context, or from what they just told you if nothing was known), plus an open option for something else they name. Don't guess this from a hunch without offering them the choice.
3. **Scope/time budget** -- options like "a focused single-session build" vs. "a deeper multi-session project, build in phases." This changes how ambitious Phase A's candidate ideas should be.
4. **Checkpoint strictness** -- options: "the default three checkpoints" (idea confirm, design confirm, final summary) / "just go, minimal interruption -- only stop me if something's seriously wrong" / "check in more than default, e.g. after each build phase too."

Use their answers to shape every later phase -- the candidate ideas Phase A proposes, how much is built before Phase D's verification, and how many times this skill stops to check in. Don't re-ask these mid-run; ask once, up front, then proceed.

## Phase A -- idea sourcing and vetting (skipped only if the user already gave a concrete idea in Phase 0 and chose minimal interruption)

If no idea was given, or one was given but deserves a sanity check:

1. Search the web (WebSearch, extended mode where the question is narrow or the signal might be stale) for what's currently genuinely valued vs. oversaturated as a portfolio piece in the user's target domain(s) -- e.g. "is a RAG chatbot still a differentiated portfolio project", "data engineering portfolio project ideas that impress hiring managers 2026", "oversaturated AI student portfolio projects" (swap in the user's actual domain -- frontend, mobile, data, security, whatever it is, not just AI/backend). Treat results as real signal, not decoration -- if search shows a category is cliche now (another to-do app, another basic chatbot, another Titanic-dataset notebook), rule it out unless a genuinely novel invariant angle rescues it. The worked examples in this repo happen to be backend/ML-flavored (GroundedAsk's injection-resistance/grounding-proof, OpsGate's cache/PII/eval-gate, Leaseward's TOCTOU-safe authorization and DB-enforced tenant isolation) -- treat those as examples of the *pattern* (a falsifiable, embarrassing-if-false claim), not a domain template to force onto an unrelated field. A frontend candidate's invariant might be about state-consistency under offline/concurrent edits or accessibility operability proven by automated tests, not a cache or an auth system -- invent the domain-appropriate shape rather than reaching for a backend/ML analogy just because that's what the examples show.
2. Don't stop at opinion pieces about what's "valued" -- also search for real, current job postings in the user's target domain(s) and location(s) to see what skills and tools actually show up repeatedly in real listings right now. Opinion articles say what commentators think matters; postings say what companies are actually asking for. Where the two disagree, name the disagreement rather than silently picking one.
3. Produce 3-5 candidate ideas. For each: one-line pitch, why it's not redundant with the user's existing portfolio (if known), what nontrivial invariant it could be adversarially proven against (not just "it works" -- a real claim that could be false and would be embarrassing if it were), rough scope (buildable solo, real but bounded), and fit to the user's stated target roles.
4. Rank them and state a clear top pick with reasoning -- don't present a neutral menu and punt the decision entirely.
5. **Checkpoint 1 (required, the one unskippable one): confirm the idea with the user before building anything.** This is the one decision too consequential and too cheap to check to skip -- hours of build time ride on it. If they gave the idea directly and just want it vetted, still surface any real problem found (redundancy, no real invariant to prove, scope wildly off) before proceeding, but default to building it if nothing serious turns up.

## Phase B -- risk-first design

Produce `DESIGN.md` (provisional architecture decisions, explicit non-goals, a real decisions table like the Toolkit's own `name-your-risks`/decision-table format) and `RISKS.md` (invariants ranked by severity x likelihood, adversarial test scenarios chosen to cover the top invariants) -- the real Fullproof Phase 0/1 artifacts, not a summary of what they'd contain.

**Checkpoint 2 (required unless the user explicitly says "don't check in, just build"): show DESIGN.md and RISKS.md, briefly, before writing code.** This is the other point where a wrong turn is expensive to discover late.

## Phase C -- build in phases, adversarially test as you go

- Build incrementally: component by component, with real tests run after every meaningful change -- never claim something passes without actually running it.
- For every invariant in RISKS.md, include a deliberately-broken baseline alongside the real implementation and prove the test suite actually discriminates (catches the broken one, passes the real one) -- the "prove the test bites" discipline this whole method is built on, not decoration.
- When a quantitative threshold or cutoff is part of the design (a similarity score, a rate limit, a timeout), calibrate it against real measured numbers before shipping it, rather than picking one and hoping it works.
- When a real bug surfaces this way, fix it and write it up with root cause, fix, and a regression test in `ENGINEERING_JOURNAL.md` -- never silently patch and move on without the write-up. If nothing breaks on the first real run, say so plainly instead of implying a dramatic bug was found when one wasn't.
- Never fabricate a benchmark, accuracy number, or claim of correctness that wasn't produced by actually running code.

## Phase D -- independent verification

Before calling anything done, verify the full test suite a second way -- on a different machine via the device bridge if one is connected (a different environment/interpreter version than the cloud build environment is a feature, not a problem), or by an independent re-run if no second environment is available. If the project needs a real service (a database, say) that the second environment can't install with root/admin access, look for a root-less embedded alternative (e.g. a pip-installable embedded Postgres) rather than skipping that invariant's cross-environment check entirely -- a genuinely different runtime path for the same service is still worth more than re-running the same environment twice. A result confirmed in only one environment is not yet trusted. If an environment-level artifact shows up (a crash unrelated to the actual code, a stray file left by a tool), investigate enough to be sure it's really environmental before writing it off, and name it honestly either way rather than silently ignoring it.

**Independent self-audit, not just a second test run by the same hand.** Before Checkpoint 3, spawn a fresh, independent review pass (the Agent tool, a plain subagent rather than a fork of the building session, if one is available in this environment -- otherwise do the equivalent as a clean, separately-framed re-read rather than trusting the builder's own summary). Give it both parts of `project-self-audit`, in this order. **First, attack the running project:** start it like a user would, list everything someone can do to it, and try each with real requests: who is calling, the same thing twice at once, any way around (headers, flags, defaults), after a restart, with stored data changed or deleted, whether the protection is really used by the running app, and who loses if the promise is cheated. Every hole that RISKS.md does not mention is a missing risk and the most important finding. **Then audit it against its own RISKS.md: does every invariant have a real adversarial test; does each broken-stand-in test actually fail against the broken version; does the independent-verification claim in ENGINEERING_JOURNAL.md match what the test suite genuinely shows; is any claimed number traceable to a real run.** A check against the list alone can never show that a risk is missing. Brief it with the repo path and RISKS.md's content, and nothing framed as "this is done, just confirm it" -- it should form its own judgment, not rubber-stamp the builder's. Report what it finds, including a clean bill of health if that's genuinely what it finds.

## Phase E -- honest documentation

Finish `README.md`, `DESIGN.md`, `RISKS.md`, `ENGINEERING_JOURNAL.md` so they're internally consistent -- no doc contradicts another, every claimed number traces to a real run, every known limitation is stated plainly rather than hidden (mirroring the Toolkit's own `methodology-consistency-check` discipline).

## Phase F -- git and repo discipline

- Verify the repo's git identity is set to the user's own name and real email only -- never any AI/assistant co-authorship or attribution anywhere in a commit. If the user has a standing instruction about this, follow it; if not, confirm the identity with them before the first commit of a run rather than assuming.
- Before finalizing a project name, check for a real collision (a web search for the exact name plus the project's domain, and a direct check of the intended GitHub URL) -- a standard step every run, not something improvised after the fact. Budget for rejecting 2-3 plausible-sounding candidates before finding a clear one -- security/infra-flavored names collide often -- and prefer a name that describes the actual mechanism over a generic buzzword.
- **A note on where this repo's URL appears in these instructions:** `github.com/swagatskalita092/fullproof-project-toolkit` is this skill's original source, kept here only as a fallback reference for someone who copied this one file without the rest of the toolkit. If you have the whole toolkit repo locally (you usually will, since that's how this skill is normally distributed), treat *this repo* -- not that URL -- as the real source of truth, including for which GitHub account a new project under `built-projects/` should actually push to (the current user's own account, confirmed with them, never assumed to be the original author's).
- Commit locally with messages describing what was actually proven, not just what was built.
- Never push directly -- hand the user the exact push command and read back their pasted output to confirm before considering the push done. If a push fails, diagnose from the actual error rather than guessing -- a wrong remote URL from a misheard or mistyped username is a real, recurring failure mode; confirm the exact URL from something unambiguous (a copied address-bar value, an exact clone-box string), not a verbal description.
- Never ask for, paste, or type any API key or secret in chat; if the project needs one, tell the user what to set and where, and have them paste only non-secret command output back.
- **Where the project lives:** ask the user once, the first time this skill is run in a given setup, whether new projects should live as a subfolder of this toolkit repo (`built-projects/<project-name>/`, so one repo gives installers the methodology, the skills, and real finished examples together) or as their own separate repo. Default to whichever this installation has already established a pattern for (check for an existing `built-projects/` folder); if there's no existing pattern, ask rather than assuming.

## Phase G -- final checkpoint

**Checkpoint 3 (required): one honest summary before declaring the run done** -- what was built, what it actually proves (and what it doesn't), the real numbers if there are any, known limitations, and anything left open. Same "what this proves / doesn't prove" framing used throughout the Fullproof method -- never round up a partial result into a clean win.

## Checkpoint policy, stated plainly

Exactly three checkpoints by default: idea confirmation, design-before-build confirmation, final summary before/after push. Everything inside building, testing, debugging, and doc-writing happens without asking. If the user says "just go, no check-ins" at the start of a run, compress to idea-pick -> build -> push in one pass and report only at the end -- but still never skip the independent verification, the independent self-audit, or the honest final summary; those protect the method's whole credibility, not just the user's time.

## After the run: update the run log

Once Checkpoint 3 is delivered, append a short entry to this user's run log (project memory's `areas/fullproof-autopilot-runs.md` if that's available, or create an equivalent record if not -- create the file if this is the first run): the date, the domain(s) searched, the candidates shortlisted and which was picked, any candidates rejected and the real reason, the project's real outcome (tests passing, what the independent self-audit found, whether it shipped), and anything the user said about the process itself. Keep each entry compact -- this is a log future runs skim for patterns, not a full re-telling of the project.
