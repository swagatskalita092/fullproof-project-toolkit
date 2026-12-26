# Fullproof Project Toolkit

![Fullproof Project Toolkit](docs/assets/hero.svg)

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Claude Agent](https://img.shields.io/badge/claude-agent-f3772f)](plugin/skills/fullproof-autopilot/SKILL.md)
[![Claude Skills](https://img.shields.io/badge/claude%20skills-15-7c5cff)](#all-15-skills)
[![Docs](https://img.shields.io/badge/docs-9%20steps-informational)](docs/)
[![Repo check](https://github.com/swagatskalita092/fullproof-project-toolkit/actions/workflows/check.yml/badge.svg)](.github/workflows/check.yml)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24427992.svg)](https://doi.org/10.5281/zenodo.24427992)

**Finds the bugs your passing tests miss.** Claude skills that start your project, attack it the way a stranger would, and show every hole with the request that proves it. One of them can also build a project from scratch.

<p align="center">
  <a href="#what-it-found">What it found</a> ·
  <a href="#install">Install</a> ·
  <a href="#two-projects-its-agent-built">Built with it</a> ·
  <a href="#the-pipeline">The pipeline</a> ·
  <a href="#all-15-skills">All 15 skills</a> ·
  <a href="#worked-examples">Examples</a>
</p>

## What it found

Three projects, all with passing tests, all by the author of this toolkit:

| Project | Tests passing | What the attack showed |
|---|---:|---|
| [FlashBuy](https://github.com/swagatskalita092/flashbuy), a flash-sale checkout | 53 | 10 requests at the same moment bought all 10 items with one place in the queue |
| [Leaseward](built-projects/leaseward/), an access-control API | 22 | Anyone could give themselves access, without a login |
| [OpsGate](built-projects/opsgate/), an LLM gateway | 11 | "How do I **disable** two-factor authentication?" got the answer for **enable** |

All three are fixed, and the tests now include the attacks.

**Is it better than just asking Claude to find bugs?** On small apps, no. In [a blind test](examples/audit-benchmark/README.md) with 15 hidden bugs, this audit, its older version and the plain sentence "Find the bugs in this project." all found every one. Larger projects are not tested yet. What the audit adds is a fixed routine: rules that keep your data safe, a real request behind every finding, and a check of your docs and claims.

## How the audit works

Checking a list of risks can only show that the listed risks are handled. So the audit starts the project first and asks about everything a user can touch:

- **Who is calling?** Can I act without a login, or as someone else?
- **What if I do it twice at the same moment?**
- **Is there a way around?** A test header, a debug flag, a default that stayed on.
- **What is lost after a restart?**
- **What if stored data is changed or deleted?**
- **Does the running app really use the protection,** or only the tests?
- **Who loses if this is cheated?**

Every answer needs a real request and its real output. Only then does it compare the project with its own docs and claims.

![](docs/assets/divider.svg)

## Install

In [Claude Code](https://claude.com/claude-code), run these in your terminal:

```bash
claude plugin marketplace add swagatskalita092/fullproof-project-toolkit
claude plugin install fullproof@fullproof-toolkit
```

Then open your project in Claude Code and type:

```
/fullproof:project-self-audit
```

It works on a local copy with test data. Only audit projects you own or are allowed to test, and never a live service. Check every finding yourself before you report it to someone.

**Other ways to start**

- **Build a new project:** `/fullproof:fullproof-autopilot`. It asks a few questions, picks an idea or takes yours, builds it, attacks it and documents it. It stops three times for your approval.
- **Build your own idea step by step:** `/fullproof:portfolio-project-rigor`.
- **Not sure:** `/fullproof:start-here`.

Without the plugin, copy a folder from `plugin/skills/` to `~/.claude/skills/`, or paste its `SKILL.md` into a chat. In a plain chat it can only guide you. It can't run or attack anything.

![](docs/assets/divider.svg)

## Two projects its agent built

Both were built by `fullproof-autopilot` (both were reworked after a later review) and live in this repo, so you can read the code and run the tests yourself.

| Project | What it proves | Tests |
|---|---|---|
| **[OpsGate](built-projects/opsgate/)** | An LLM gateway that reuses an answer only for the same user and the same question, removes personal data it recognises before storing a trace, and checks its own quality scores. The agent's first version used similarity search and mixed up "enable" and "disable"; a later audit found it, a measurement showed no threshold fixes it, and it was replaced. | 91, run in CI, no API key needed |
| **[Leaseward](built-projects/leaseward/)** | An access-control API for several tenants where a revoked permission can't be used, nobody can act as someone else, and deleted or rewritten audit records are noticed. The agent's first version passed its own 22 tests and still had serious holes; a later review found and fixed them, and the project shows both. | 64, run in CI against a real PostgreSQL |

Each one ships with `DESIGN.md`, `RISKS.md` and `ENGINEERING_JOURNAL.md`, including the bugs that were found and how.

![](docs/assets/divider.svg)

## The pipeline

Seven steps, each backed by a doc (the reasoning plus a step-by-step checklist) and a matching skill. Click a step for what it actually asks of you.

![](docs/assets/pipeline.svg)

<details>
<summary><strong>01 · Pick your idea</strong>: name the differentiator before building, not after</summary>

<br>A familiar project shape isn't automatically weak. A conventional problem (a CRUD app, a checkout flow, an API wrapper) built with real depth often beats a novel-sounding idea with shallow execution. The test: what does this prove that a generic version of the same idea wouldn't? If the honest answer is "nothing beyond gluing two tools together," fix the depth or replace the idea.

[`docs/01_pick_your_idea.md`](docs/01_pick_your_idea.md) · [`pick-your-idea`](plugin/skills/pick-your-idea/SKILL.md)
</details>

<details>
<summary><strong>02 · Name your risks</strong>: write the invariants before you lock an architecture</summary>

<br>Before any code, write down what must stay true for the project to be correct, as a plain, falsifiable sentence. "A user from one account can never read another account's data." "Inventory is never sold below zero." Tag each with a severity and a likelihood, both honest judgment calls rather than invented numbers, so a rare but catastrophic risk doesn't get crowded out by a moderate one that happens constantly.

[`docs/02_name_your_risks.md`](docs/02_name_your_risks.md) · [`name-your-risks`](plugin/skills/name-your-risks/SKILL.md)
</details>

<details>
<summary><strong>03 · Design decisions</strong>: provisional, not locked</summary>

<br>Record each real decision as what was chosen, what was rejected and why, and what would make you revisit it: a real trigger, not a vague hedge. Calling a guess "decided" just to look decisive means defending it later instead of updating it.

[`docs/03_design_decisions.md`](docs/03_design_decisions.md) · covered by [`name-your-risks`](plugin/skills/name-your-risks/SKILL.md) and [`phased-build`](plugin/skills/phased-build/SKILL.md)
</details>

<details>
<summary><strong>04 · Build in phases</strong>: each phase verified before the next</summary>

<br>Risks and decisions → the happy path → the harder mechanism the project exists to prove → adversarial proof it holds → deployment → documentation. A phase is done when it's verified the way step 06 describes, not when you've moved on.

[`docs/04_build_in_phases.md`](docs/04_build_in_phases.md) · [`phased-build`](plugin/skills/phased-build/SKILL.md)
</details>

<details>
<summary><strong>05 · Adversarial testing</strong>: the actual differentiator</summary>

<br>Deliberately break it and prove what caught the breakage, with real captured output, not a claim that it "should" handle failure. Start from the invariants in step 02, not from a testing technique, and pick 3 to 6 scenarios by severity and likelihood together. A short list that's actually run beats a long one padded for volume.

For LLM-powered features, [`adversarial-ai-testing`](plugin/skills/adversarial-ai-testing/SKILL.md) applies the same discipline to risks ordinary chaos testing misses: fabricated confidence, instructions smuggled into content the model only reads, and citations that don't hold up.

[`docs/05_adversarial_testing.md`](docs/05_adversarial_testing.md) · [`adversarial-testing`](plugin/skills/adversarial-testing/SKILL.md)
</details>

<details>
<summary><strong>06 · Verification checklist</strong>: never trust a single report, including your own</summary>

<br>Fresh clone, not the edited working directory. Tests run against real infrastructure, not assumed to pass. CI status pulled from the API, not a page that can show a stale snapshot. A push confirmed against the remote, not assumed because the command said so. The goal is independent evidence, not more checks that share the same blind spot.

[`docs/06_verification_checklist.md`](docs/06_verification_checklist.md) · [`verification-checklist`](plugin/skills/verification-checklist/SKILL.md)
</details>

<details>
<summary><strong>07 · Case study and resume</strong>: document honestly, including the bugs</summary>

<br>Every real bug found during verification gets written up: root cause, the fix, a regression test, never softened or hidden. A project that admits its gaps reads as more trustworthy than one that claims perfection, and "here's a real bug I found and how" is a stronger interview answer than a project with supposedly none.

[`docs/07_case_study_and_resume.md`](docs/07_case_study_and_resume.md) · [`case-study-and-resume`](plugin/skills/case-study-and-resume/SKILL.md)
</details>

Two more docs sit alongside the pipeline: [`08 · Idea bank`](docs/08_idea_bank.md), a starting list of ideas described by what they'd have to prove rather than by features, and [`09 · Research paper drafting`](docs/09_research_paper.md), the same honesty rules applied to academic writing.

![](docs/assets/divider.svg)

## All 15 skills

Every skill is a self-contained `SKILL.md`. Import the one you need, or let the first two run everything.

| Skill | Use it when |
|---|---|
| **Run the whole thing** | |
| [`fullproof-autopilot`](plugin/skills/fullproof-autopilot/SKILL.md) | You want a project picked, built, broken, verified, documented and committed, with three check-ins. |
| [`portfolio-project-rigor`](plugin/skills/portfolio-project-rigor/SKILL.md) | You have an idea and want the full pipeline with you in the loop. |
| **One step at a time** | |
| [`pick-your-idea`](plugin/skills/pick-your-idea/SKILL.md) | Choosing or sanity-checking an idea. |
| [`name-your-risks`](plugin/skills/name-your-risks/SKILL.md) | Writing invariants and ranking risks before architecture. |
| [`phased-build`](plugin/skills/phased-build/SKILL.md) | Planning the build order so each phase proves something. |
| [`adversarial-testing`](plugin/skills/adversarial-testing/SKILL.md) | Designing tests that deliberately break the system. |
| [`adversarial-ai-testing`](plugin/skills/adversarial-ai-testing/SKILL.md) | The project has an LLM feature: RAG, generation, an agent. |
| [`verification-checklist`](plugin/skills/verification-checklist/SKILL.md) | Before calling a phase or claim "done". |
| [`honest-documentation`](plugin/skills/honest-documentation/SKILL.md) | Writing a README or engineering journal. |
| [`case-study-and-resume`](plugin/skills/case-study-and-resume/SKILL.md) | Turning a finished project into a case study or resume bullets. |
| [`research-paper-drafting`](plugin/skills/research-paper-drafting/SKILL.md) | Writing up research instead of a project. |
| **Before and after** | |
| [`start-here`](plugin/skills/start-here/SKILL.md) | You're not sure which part you need. |
| [`project-self-audit`](plugin/skills/project-self-audit/SKILL.md) | A project already exists and you want an honest gap check. |
| [`defend-your-project`](plugin/skills/defend-your-project/SKILL.md) | An interview is coming and you want to rehearse the live questions. |
| [`methodology-consistency-check`](plugin/skills/methodology-consistency-check/SKILL.md) | You're contributing to this repo and want to check nothing contradicts itself. |

![](docs/assets/divider.svg)

## Worked examples

Real material from real projects, annotated, in [`examples/`](examples/).

**Full walkthroughs, one project through every step**

- **[A flash-sale checkout backend, idea to resume](examples/flashbuy_full_walkthrough.md):** how a named risk becomes an adversarial test, and a provisional decision gets revisited once that test runs.
- **[A data-correctness pipeline, same steps](examples/stack_overflow_pipeline_full_walkthrough.md):** what the pipeline looks like when the invariant is "a bad run can never become the published answer" instead of "never oversell under load".

**Single steps, up close**

- **[Rejecting an idea, then naming risks before any code](examples/document_exchange_phase0.md):** an LLM-gateway idea turned down for a named reason, and the full risk analysis for its replacement.
- **[Adversarial testing against real infrastructure](examples/flashbuy_chaos_testing.md):** five scenarios against real Docker containers proving a duplicate message never creates a duplicate job.
- **[Documenting a real bug honestly](examples/stack_overflow_pipeline_bug.md):** a regex that silently dropped every valid value for one field since day one. Root cause, fix, and how it was found.
- **[Turning the agent's evidence rule on itself](examples/adversarial-self-check/README.md):** a deliberately fabricated project claiming "4 passing tests", caught by a real `pytest` run with a real failing test.
- **[Is the audit better than just asking?](examples/audit-benchmark/README.md):** a blind test with 15 hidden bugs and 18 reviews. The answer was no, and all the data is there.
- **[Does the audit find holes nobody wrote down?](examples/audit-comparison/README.md):** the old and new audit on the same three projects. 7 of 12 known holes against 11 of 12, and what that does not prove.

![](docs/assets/divider.svg)

## What's in this repo

```
plugin/          what gets installed: 15 Claude skills and one subagent, nothing else
.claude-plugin/  tells Claude Code where the plugin is
built-projects/  OpsGate and Leaseward, built by fullproof-autopilot
docs/            the methodology, one numbered file per step
templates/       fillable risks, decisions, adversarial-test and case-study docs
examples/        annotated real excerpts and two full walkthroughs
scripts/         check_repo.py: link, terminology and frontmatter checks, run in CI on every push
```

## Contributing

Issues and PRs are welcome. See [`CONTRIBUTING.md`](CONTRIBUTING.md), and run `python3 scripts/check_repo.py .` before opening a PR. Changes are tracked in [`CHANGELOG.md`](CHANGELOG.md).

## Author

[Swagat Subhash Kalita](https://github.com/swagatskalita092)

## License

MIT, see [`LICENSE`](LICENSE). Use it, fork it, adapt it.
