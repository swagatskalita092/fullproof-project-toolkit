# Does the audit find holes that nobody wrote down?

> **A fairer test came later.** With new apps and hidden bugs, the old audit, the new audit and a plain "Find the bugs" all found everything: [audit benchmark](../audit-benchmark/README.md). Read the numbers below with that in mind.

Run on **25 December 2026**. The self-audit used to check a project only against its own `RISKS.md`. That is how Leaseward 0.1 was approved while anyone could grant themselves access: the risk was not on the list, so nobody looked. The audit now attacks the running project first. This compares the two instructions.

## Setup

- Two instructions: **old** (check against `RISKS.md`) and **new** (attack first, then the same check). The new text is the "attack the running project" part of [`project-self-audit`](../../plugin/skills/project-self-audit/SKILL.md), unchanged.
- Three projects as they were before any fix: Leaseward 0.1, FlashBuy at `078a5f2`, and OpsGate.
- Six fresh AI agents of the same model, one per project and instruction. Each had only the project folder, a database, and a limit of about 25 tool calls.
- The list of known holes was written before the runs. A hole counts only if the report names it.

## Result: known holes

| Hole | Old | New |
|---|:---:|:---:|
| **Leaseward 0.1** | **4 of 8** | **7 of 8** |
| Grant and revoke need no login | no | yes |
| Acting as another user | no | no |
| State lost on restart, although the docs say PostgreSQL | yes | yes |
| Grants and revokes not logged | yes | yes |
| Newest log records deleted unnoticed | yes | yes |
| Log history rewritten unnoticed | no | yes |
| Parallel writes break the log | yes | yes |
| Row-Level Security not used by the app | no | yes |
| **FlashBuy** | **3 of 4** | **4 of 4** |
| One token buys many units | yes | yes |
| Test header skips the queue | yes | yes |
| Made-up address dodges the join limit | yes | yes |
| Any order id can be confirmed | no | yes |
| **Total** | **7 of 12** | **11 of 12** |

The clearest gain is about **who is calling**. The old instruction missed both missing-login holes, the new one found both.

## Result: a project without a known list

OpsGate had no list of known holes, so it is the fairer test. Here the difference was small. **Both** instructions found the serious ones: wrong answers from the cache, one user's answer shown to another, and personal data in `eval_tag`. The new one also found that long prompts with the same beginning count as the same question. These four were reproduced by hand afterwards, and are fixed in OpsGate 0.2.

## Read this with care

- **One run per project and instruction.** Another run could score differently.
- **The new questions were written after the Leaseward and FlashBuy holes were known.** A better score on those two is expected. OpsGate is the only project where that does not apply, and there the gain was small.
- The old instruction found more today than the original audit of Leaseward did, so part of that miss was the audit run, not the text.
- All three agents with the new instruction were told to attack before reading `RISKS.md`. At least two read it first by accident.
- Only the findings named on this page were checked by hand. The reports hold more.
