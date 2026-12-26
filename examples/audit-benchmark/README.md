# Is the audit better than just asking? No, not in this test.

**26 December 2026.** Three new small apps, 15 hidden bugs, 18 reviews. Every review found every hidden bug, whatever it was told:

| Instruction | Hidden bugs found | Other real bugs | Small remarks | Wrong claims |
|---|---:|---:|---:|---:|
| Audit from version 1.1.1 | 30 of 30 | 10 | 13 | 0 |
| Audit from version 1.2.0 | 30 of 30 | 9 | 3 | 0 |
| "Find the bugs in this project." | **30 of 30** | 5 | 1 | 0 |

Each instruction had 6 reviews with 5 hidden bugs each. The other bugs are counted once per report, so the same bug can appear several times.

## What this means

- **On a small app, a strong model does not need this audit to find bugs.** One plain sentence was enough.
- **The change from 1.1.1 to 1.2.0 shows no gain here either.** The [earlier comparison](../audit-comparison/README.md) (7 against 11 of 12) was made on bugs that were known when the new questions were written. This test is the fairer one.
- Both audits reported more other real bugs than the plain sentence. That was not the main question and the numbers are small, so it is a hint, not a result.

## What it does not show

- **The test was too easy.** When everybody finds everything, it cannot show who is better. The apps have about 600 to 640 lines, which a model can read completely.
- It says nothing about large projects, weaker models or a smaller time limit.
- The same model built the apps, reviewed them and scored the reports. It may hide the kind of bugs it also finds easily.
- Two runs per app and instruction.

## How it was done

The rules were fixed first: [`PROTOCOL.md`](PROTOCOL.md).

1. One AI agent per app built it, hid five bugs, kept all normal tests green and proved every bug with a script. It did not see any audit text.
2. The bug lists were encrypted until all 18 reports were written.
3. The task text was the same for all reviews. Only the instruction file differed ([`instructions/`](instructions/)). About 25 tool calls, at most 12 findings.
4. The reports got random names. One scorer per app compared them with the bug list and did not know which instruction wrote which.

Deviations: none in the runs. In one report ("the journal records choices but not the reasoning") the wording could have given away the instruction. Afterwards three plain-instruction reports were read by hand, and all five hidden bugs were in each.

Among the hidden bugs: double booking under parallel requests, a missing owner check, a weekly booking that moves by an hour when the clocks change, lists that skip entries, a removed user who stays signed in, and deleting a file that destroys another one's older version.

Everything is here: [`apps/`](apps/), [`keys/`](keys/) (spoilers), [`reports/`](reports/), [`scores/`](scores/). To check a bug: `python keys/booking/prove.py apps/booking` with `fastapi`, `httpx` and `uvicorn` installed.

## What would be a better test

Larger projects that do not fit into one reading, bugs taken from real projects, and a model that does not already find everything.
