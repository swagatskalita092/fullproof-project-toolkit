---
name: fullproof-autopilot
description: Use when Swagat wants a new portfolio project built autonomously end-to-end -- either from scratch (search for what's worth building) or from an idea he gives you -- applying the Fullproof Project Toolkit's risk-first methodology through build, adversarial testing, docs, and push, with minimal check-ins.
---

# Fullproof Autopilot

This skill is the autonomous counterpart to the Fullproof Project Toolkit's `portfolio-project-rigor` orchestrator skill. That skill assumes a human (or Claude, session by session) manually driving each phase and a project already chosen. This skill removes both assumptions: it can pick the project itself, and it drives the whole pipeline with only three real checkpoints, not one per step.

The deliverable every run produces is the same kind of thing GroundedAsk and OpsGate are: a real, working, adversarially-tested, honestly-documented, git-pushed project -- not a plan, not a mockup, not a set of docs describing a project that doesn't exist yet.

## Before anything else: load context

- Read Swagat's career direction and constraints: project memory's `topics/career.md`, `profile.md`, and the job-search docs (what roles he's targeting -- working-student/internship-level SWE, Data Analyst, Data Engineering/MLOps roles in Germany, not senior titles).
- Build the list of his existing portfolio projects and their domains (ClearScan, FlashBuy, Stack Overflow Pipeline, GroundedAsk, OpsGate, NFL Big Data Bowl 2027, Squares in Squares, Mariana Dive, Hindi IPA dataset, multilingual ADE detection, multilingual NLI, OEM investment classification, the published IEEE paper, the Fullproof Project Toolkit itself) from project docs/memory. A new project must not just re-skin one of these.
- Read the Fullproof Project Toolkit's own docs (`github.com/swagatskalista092/fullproof-project-toolkit` -- fetch if not already in context) for the actual phase-by-phase method and the severity x likelihood risk-ranking format, so this skill applies the real method, not a paraphrase of it.
- **Read the run log** (project memory's `areas/fullproof-autopilot-runs.md`, if it exists) -- past runs' picks, rejections, and real outcomes. This is what makes each run smarter than the last instead of starting cold every time: don't re-propose a domain or idea shape already rejected with a stated reason, don't re-research a question the log already answered with real sources, and do notice a pattern across runs and let it inform how candidates are framed this time, without treating two data points as a hard rule.

## Phase 0 -- intake questions (run first, every time, via AskUserQuestion with real options)

Before researching or building anything, ask Swagat a short set of structured questions so the rest of the run proceeds on his actual preferences instead of assumptions:

1. **Starting point** -- does he already have an idea, or should this skill search for one? (Options: "I have an idea" / "Search for one" / "Search, but steer it toward <a domain he names>".)
2. **If searching: domain focus** -- options drawn from his actual stated interests and target roles (e.g. Data Engineering/MLOps, transformer-based LLM application work, full-stack/backend, data analysis) plus an open option for something else he names. Don't guess this from memory alone without offering him the choice.
3. **Scope/time budget** -- options like "a focused single-session build" vs. "a deeper multi-session project, build in phases." This changes how ambitious Phase A's candidate ideas should be.
4. **Checkpoint strictness** -- options: "the default three checkpoints" (idea confirm, design confirm, final summary) / "just go, minimal interruption -- only stop me if something's seriously wrong" / "check in more than default, e.g. after each build phase too."

Use his answers to shape every later phase -- the candidate ideas Phase A proposes, how much is built before Phase D's verification, and how many times this skill stops to check in. Don't re-ask these mid-run; ask once, up front, then proceed.

## Phase A -- idea sourcing and vetting (skipped only if Swagat already gave a concrete idea in Phase 0 and chose minimal interruption)

If no idea was given, or one was given but deserves a sanity check:

1. Search the web (WebSearch, extended mode where the question is narrow or the signal might be stale) for what's currently genuinely valued vs. oversaturated as a portfolio piece in his target domains -- e.g. "is a RAG chatbot still a differentiated portfolio project", "data engineering portfolio project ideas that impress hiring managers 2026", "oversaturated AI student portfolio projects". Treat results as real signal, not decoration -- if search shows a category is cliche now (another to-do app, another basic chatbot, another Titanic-dataset notebook), rule it out unless a genuinely novel invariant angle rescues it (the way GroundedAsk's injection-resistance/grounding-proof angle rescued "RAG chatbot" from being generic, and OpsGate's cache/PII/eval-gate invariants rescued "LLM gateway" from being another thin wrapper).
2. Don't stop at opinion pieces about what's "valued" -- also search for real, current job postings in Swagat's target domains and locations (working-student/internship/junior SWE, Data Analyst, Data Engineering/MLOps roles, Germany) to see what skills and tools actually show up repeatedly in real listings right now. Opinion articles say what commentators think matters; postings say what companies are actually asking for. Where the two disagree, name the disagreement rather than silently picking one.
3. Produce 3-5 candidate ideas. For each: one-line pitch, why it's not redundant with his existing portfolio, what nontrivial invariant it could be adversarially proven against (not just "it works" -- a real claim that could be false and would be embarrassing if it were), rough scope (buildable solo, real but bounded), and fit to his stated target roles.
4. Rank them and state a clear top pick with reasoning -- don't present a neutral menu and punt the decision entirely.
5. **Checkpoint 1 (required, the one unskippable one): confirm the idea with Swagat before building anything.** This is the one decision too consequential and too cheap to check to skip -- hours of build time ride on it. If he gave the idea directly and just wants it vetted, still surface any real problem found (redundancy, no real invariant to prove, scope wildly off) before proceeding, but default to building it if nothing serious turns up.

## Phase B -- risk-first design

Produce `DESIGN.md` (provisional architecture decisions, explicit non-goals, a real decisions table like GroundedAsk's and OpsGate's and the Toolkit's own `name-your-risks`/decision-table format) and `RISKS.md` (invariants ranked by severity x likelihood, adversarial test scenarios chosen to cover the top invariants) -- the real Fullproof Phase 0/1 artifacts, not a summary of what they'd contain.

**Checkpoint 2 (required unless Swagat explicitly says "don't check in, just build"): show DESIGN.md and RISKS.md, briefly, before writing code.** This is the other point where a wrong turn is expensive to discover late.

## Phase C -- build in phases, adversarially test as you go

- Build incrementally, the same way GroundedAsk and OpsGate were built: component by component, with real tests run after every meaningful change -- never claim something passes without actually running it.
- For every invariant in RISKS.md, include a deliberately-broken baseline alongside the real implementation and prove the test suite actually discriminates (catches the broken one, passes the real one) -- the "prove the test bites" discipline this whole method is built on, not decoration.
- When a quantitative threshold or cutoff is part of the design (a similarity score, a rate limit, a timeout), calibrate it against real measured numbers before shipping it, the same way OpsGate's cache threshold was checked against real embedding similarities before being chosen, rather than picked and hoped to work.
- When a real bug surfaces this way, fix it and write it up with root cause, fix, and a regression test in `ENGINEERING_JOURNAL.md` -- never silently patch and move on without the write-up. If nothing breaks on the first real run, say so plainly instead of implying a dramatic bug was found when one wasn't.
- Never fabricate a benchmark, accuracy number, or claim of correctness that wasn't produced by actually running code.

## Phase D -- independent verification

Before calling anything done, verify the full test suite a second way -- on Swagat's own machine via the device bridge if one is connected (different Python version than the cloud build environment is a feature, not a problem, per this project's established practice), or by an independent re-run if no device is linked. A result confirmed in only one environment is not yet trusted. If an environment-level artifact shows up (a crash unrelated to the actual code, a stray file left by a tool), investigate enough to be sure it's really environmental before writing it off, and name it honestly either way rather than silently ignoring it.

**Independent self-audit, not just a second test run by the same hand.** Before Checkpoint 3, spawn a fresh, independent review pass (the Agent tool, a plain subagent rather than a fork of the building session) whose only job is to audit the finished project against its own RISKS.md: does every invariant have a real adversarial test; does each broken-stand-in test actually fail against the broken version; does the independent-verification claim in ENGINEERING_JOURNAL.md match what the test suite genuinely shows; is any claimed number traceable to a real run. Brief it with the repo path and RISKS.md's content, and nothing framed as "this is done, just confirm it" -- it should form its own judgment, not rubber-stamp the builder's. Report what it finds, including a clean bill of health if that's genuinely what it finds.

## Phase E -- honest documentation

Finish `README.md`, `DESIGN.md`, `RISKS.md`, `ENGINEERING_JOURNAL.md` so they're internally consistent -- no doc contradicts another, every claimed number traces to a real run, every known limitation is stated plainly rather than hidden (mirroring the Toolkit's own `methodology-consistency-check` discipline).

## Phase F -- git and repo discipline

- Verify the repo's git identity is set to Swagat's own name and real email only -- never any AI/assistant co-authorship or attribution anywhere in a commit, matching his standing instruction.
- Before finalizing a project name, check for a real collision (a web search for the exact name plus the project's domain, and a direct check of the intended GitHub URL) -- a standard step every run, not something improvised after the fact.
- Commit locally with messages describing what was actually proven, not just what was built.
- Never push directly -- hand Swagat the exact push command and read back his pasted output to confirm before considering the push done. If a push fails, diagnose from the actual error rather than guessing -- a wrong remote URL from a misheard or mistyped username is a real, recurring failure mode; confirm the exact URL from something unambiguous (a copied address-bar value, an exact clone-box string), not a verbal description.
- Never ask for, paste, or type any API key or secret in chat; if the project needs one, tell Swagat what to set and where, and have him paste only non-secret command output back.
- **Where the project lives:** by default, a new project built by this skill goes into the `fullproof-project-toolkit` repo itself, as a new subfolder under `built-projects/<project-name>/`, not a separate standalone repo -- the toolkit is meant to be the one repo people install and get everything from. Only create a separate standalone repo if Swagat explicitly asks for one for a specific project.

## Phase G -- final checkpoint

**Checkpoint 3 (required): one honest summary before declaring the run done** -- what was built, what it actually proves (and what it doesn't), the real numbers if there are any, known limitations, and anything left open. Same "what this proves / doesn't prove" framing used throughout the Fullproof method -- never round up a partial result into a clean win.

## Checkpoint policy, stated plainly

Exactly three checkpoints by default: idea confirmation, design-before-build confirmation, final summary before/after push. Everything inside building, testing, debugging, and doc-writing happens without asking. If Swagat says "just go, no check-ins" at the start of a run, compress to idea-pick -> build -> push in one pass and report only at the end -- but still never skip the independent verification, the independent self-audit, or the honest final summary; those protect the method's whole credibility, not just Swagat's time.

## After the run: update the run log

Once Checkpoint 3 is delivered, append a short entry to project memory's `areas/fullproof-autopilot-runs.md` (create it if this is the first run): the date, the domain(s) searched, the candidates shortlisted and which was picked, any candidates rejected and the real reason, the project's real outcome (tests passing, what the independent self-audit found, whether it shipped), and anything Swagat said about the process itself. Keep each entry compact -- this is a log future runs skim for patterns, not a full re-telling of the project.
