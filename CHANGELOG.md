# Changelog

All notable changes to this repo. Dates are when the change was committed.

## [Unreleased]

## [1.2.1] - 2026-12-26

### Changed
- The plugin has its own folder, `plugin/`. Before, everyone who installed it also got the whole repo, including the test apps with bugs hidden on purpose. `skill/` is now `plugin/skills/` and `agent/` is `plugin/agents/`. The install commands stay the same.
- `check_repo.py` also checks that no link in the plugin leaves its folder.

### Added
- An icon and a README for the plugin itself, which says what it runs and what it sends.
- `examples/audit-benchmark/`: a blind test with 15 hidden bugs. Both audit versions and the plain sentence "Find the bugs in this project." found all of them, so the audit shows no advantage on small apps. The README says so.

## [1.2.0] - 2026-12-25

The audit is now the main thing: it attacks the running project instead of only checking the list of risks.

### Changed
- The README starts with the audit and what it found, not with building interview-ready projects.
- The self-audit now attacks the running project before it checks `RISKS.md`, in `project-self-audit` and `fullproof-autopilot`. `name-your-risks` asks four questions before a list counts as complete.

### Added
- The repo installs as a Claude Code plugin with two commands (`.claude-plugin/`).
- Safety rules in `project-self-audit`: a local copy, an empty database, no changes without asking. During the comparison one auditor reset a database it had not been given, because the project had a default address.
- `examples/audit-comparison/`: the old and new audit instructions run on the same three projects, with the results and their limits.

### Fixed
- OpsGate 0.2: the semantic cache answered "disable" with the answer for "enable" and shared answers between users. It now reuses exact text for the same user only, with an expiry. Also fixed: personal data in `eval_tag`, an eval check that ran only in a test, and errors without a trace. 91 tests (was 11), now in CI.
- Leaseward 0.2.0: the API had no login, so anyone could grant access or act as another user; permissions and the audit log were only in memory; deleted or rewritten audit records were not noticed. All fixed, with 64 tests that now also run in CI. See Phase 5 in its engineering journal.

## [1.1.1] - 2026-12-21

### Changed
- README restructured around what the agent does: a quick start for `fullproof-autopilot`, a proof table for the two built projects, and a table of all 15 skills. The hero banner's skill and example counts were stale (13 and 5) and now read 15 and 6.
- The social-preview image (`docs/assets/banner.png`) still showed the old `project-blueprint` name; regenerated from the current banner.

### Removed
- The intro video and its thumbnail; it's shared on social instead of hosted in the repo.

## [1.1.0] - 2026-12-21

The toolkit gains an autonomous agent, and two real projects it built.

### Added
- **`fullproof-autopilot`, the fifteenth skill and the toolkit's autonomous agent.** It can pick the project itself (searching the web for what's genuinely valued vs. oversaturated in your domain, and checking real job postings, not just opinion pieces), or vet an idea you hand it. It asks a short set of intake questions first, and if you don't know an answer it works from your domain rather than guessing. It then drives risk-first design, phased build, adversarial testing against deliberately broken baselines, independent verification, honest documentation and a git commit on its own, stopping at only three checkpoints (idea, design, final summary).
- An independent self-audit before the final checkpoint: a fresh agent, not the builder, re-checks the finished project against its own `RISKS.md` instead of the same hand grading its own homework.
- A run log, so each autopilot run reads what earlier runs picked, rejected and found instead of starting cold.
- `built-projects/`: real projects built end to end by `fullproof-autopilot`, kept in this repo so one clone gives you the method, the skills and finished examples together.
  - [`built-projects/opsgate/`](built-projects/opsgate/) - an LLM gateway proving a calibrated semantic cache never false-hits, PII redaction verified by scanning the raw trace store, and an eval gate that catches a broken self-report. 11 tests, all passing, no API key needed.
  - [`built-projects/leaseward/`](built-projects/leaseward/) - a multi-tenant backend proving TOCTOU-safe authorization under real concurrent attack, tenant isolation enforced a second time by Postgres Row-Level Security, a hash-chained audit trail that can't silently drop an entry, and fair-share rate limiting. 22 tests across four invariants plus a robustness pass.
- A new worked example, `examples/adversarial-self-check/`: a deliberately fabricated 3-file fixture project (false "4 passing tests, zero failures" README claim, a real divide-by-floor-division bug, a test that actually fails on it) used to adversarially test the agent's own step 4 ("never report that something 'should pass' without running it") against itself. Real `pytest` run, real exit code 1, real 3-passed/1-failed result, captured unedited in `agent-run-transcript.md` - the first time this toolkit has turned its own evidence rule on a case built specifically to defeat it.
- A fourteenth Claude skill, `adversarial-ai-testing`: the same deliberately-broken-baseline, independently-verified discipline as `adversarial-testing`, applied specifically to LLM-powered features (generation, rewriting, RAG, document Q&A) - naming output-specific risks (fabricated confidence, instructions smuggled into content the model only reads, citations that don't actually hold up) that ordinary infra chaos testing doesn't cover. Grounded in two real, already-proven applications of this exact pattern: ClearScan's 113-check anti-fabrication guardrail layer on its AI-assisted cover-letter/rewrite features, and GroundedAsk's adversarial RAG test suite (a deliberately broken baseline engine, an independent grounding verifier, two real bugs found and fixed by actually running it). Cross-referenced from `docs/05_adversarial_testing.md`'s skill, not a replacement for it.
- Risk ranking is now two axes instead of one: every invariant (step 02) gets a severity tag (critical/high/medium) and a likelihood tag (common/occasional/rare), both honest judgment calls rather than invented numbers, so a rare-but-catastrophic risk doesn't silently crowd out a merely-moderate one that happens constantly. Adversarial-test selection (step 05) now picks its 3-6 scenarios by both axes together. Updated in both docs (02, 05), both skills (`name-your-risks`, `adversarial-testing`), the umbrella skill/agent summaries, and the `risks_template.md`/`adversarial_tests_template.md` fillable templates. Raised by a Reddit commenter asking whether failure tests were prioritized by severity and likelihood; they weren't on the likelihood axis, now they are.
- A seventh idea-bank domain, *observability / monitoring tooling*, grounded in a real engineering-blog account of production-grade observability being "typical for a production service, but rarely seen in a side project."
- A second full end-to-end worked example (`examples/stack_overflow_pipeline_full_walkthrough.md`), applying the seven-step pipeline to a data-correctness project instead of a concurrency one, so the methodology is shown working on two genuinely different kinds of invariant.
- A thirteenth Claude skill, `defend-your-project`: rehearsing a finished project's live interview defense (why-not-X, what-breaks-at-scale, naming the real weakness) using the project's own design-decision/adversarial-test/case-study material as the answers, rather than a fresh script.
- A worked-example link added to `docs/04_build_in_phases.md`, which previously had none.

### Changed
- The README now opens with what the agent does and the two real projects it built, each with its real test count, instead of a feature list.
- `fullproof-autopilot` was generalized for anyone who installs it: it reads the installer's own context or asks for it, rather than assuming one person's roles, location or past projects.
- The Zenodo badge now points at the concept DOI, which always resolves to the latest release, instead of the v1.0.0-only DOI.

### Fixed
- Two gaps found by a real stranger test (a fresh agent playing a frontend developer with no portfolio history, running Phase 0 through Phase A for real): the worked examples were all backend/ML and nudged idea-sourcing toward that shape, and the docs line read as if a stranger should treat the original author's GitHub URL as the source of truth. Both now say so explicitly: the examples are a pattern, not a domain template, and your own local clone is the source of truth.
- A misspelled GitHub username (`swagatskalista092`, an extra 's') in two places - the same misheard-username failure the autopilot's own git-discipline section now warns about.
- The agent (`agent/portfolio-project-rigor/AGENT.md`) now carries the skill's fourth stop-and-ask gate: before an adversarial test would hit a real third-party service, spend real money, or touch real user data, it stops and reports "not run, needs approval" instead of running it; adversarial tests run automatically only against disposable infrastructure it stood up itself. Reported by @jcc2010 (#1).
- `scripts/check_repo.py` now also checks `agent/*/AGENT.md` frontmatter for `name`, `description`, and `tools`, not just `skill/*/SKILL.md` - a broken agent file previously passed CI silently. Reported by @jcc2010 (#1).
- Narrowed `verification-checklist`'s description to portfolio work built with this toolkit, so it doesn't fire on every "done" claim alongside a differently-scoped verification skill from another installed bundle. Reported by @jcc2010 (#1).

### Research notes
- Candidate sources for a "defending a project live under interviewer pushback" claim (freeCodeCamp, DesignGurus, a RealPython lesson) were checked and found too thin or off-target to ground a factual claim on their own; the new `defend-your-project` skill is instead grounded in a verifiable existing interview-question format (a real technical-screen prompt asking candidates to defend a project's design live) plus internal reasoning tying it to this repo's own steps 03/05/07, rather than an overstated research citation.

## [1.0.0] - 2026-11-21

Initial stable release. Everything below shipped in the run-up to this tag.

### Added
- The core methodology: nine docs (`docs/01` through `docs/09`), each ending in a "step by step, in practice" checklist - idea selection, naming risks, design decisions, phased builds, adversarial testing, independent verification, case study and resume writing, an idea bank, and research-paper drafting.
- Four fillable templates (`templates/`) and three real worked examples (`examples/`) drawn from actual, independently verified projects.
- Twelve importable Claude skills (`skill/`): the whole pipeline as one umbrella skill, eight focused skills (one per step), a router (`start-here`), a self-audit (`project-self-audit`), and a maintainer-facing consistency check (`methodology-consistency-check`).
- A hand-authored, animated hero banner, section-divider graphic, and a risk→test→evidence diagram (`docs/assets/`) - built and visually verified (via Playwright screenshots) before shipping, in the same thin-line/pulsing-node visual language throughout.
- A full end-to-end worked example (`examples/flashbuy_full_walkthrough.md`) applying all nine steps to a single real project front-to-back, alongside the three single-step excerpts.
- A real, runnable repo-consistency script (`scripts/check_repo.py`) checking for broken local links, terminology drift, and missing skill frontmatter - wired into GitHub Actions (`.github/workflows/check.yml`) so it runs on every push and PR.
- `CONTRIBUTING.md` and badges (license, skill count, doc count, PRs welcome).

### Research-backed additions
- A sixth idea-bank domain, *developer tooling / technical deep-dives*, added after verifying a real source on what gets a repo pinned vs. read as generic AI-wrapper noise.
- A "what I'd do differently now" hindsight-reflection section (case study template, `docs/07`, and the relevant skills), added after verifying a real source on what separates a junior portfolio from a senior-reading one - kept distinct from "what's still open" (hindsight judgment vs. a known gap).
- Claims from sources that turned out to be dead links or unrelated profile pages were explicitly not added - this repo holds its own research additions to the same no-fabricated-claim standard it asks of a project's README.

### Fixed
- An early commit picked up an unwanted co-authorship trailer from a generic default; amended and force-pushed so the repo's history shows only its actual author.
- A hero-banner SVG border animation (`stroke-dasharray`) was set shorter than the actual path perimeter, producing a broken dashed border instead of a clean draw-in - caught via a Playwright screenshot before shipping, fixed by correcting the value.
- The hero banner's text block was shifted up slightly after a layout review found too much empty space above it.

[Unreleased]: https://github.com/swagatskalita092/fullproof-project-toolkit/compare/v1.1.0...HEAD
[1.1.0]: https://github.com/swagatskalita092/fullproof-project-toolkit/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/swagatskalita092/fullproof-project-toolkit/releases/tag/v1.0.0
