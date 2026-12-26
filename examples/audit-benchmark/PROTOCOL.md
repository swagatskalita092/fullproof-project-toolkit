# Protocol, written before anything was built or run (26 December 2026)

Question: does the audit in version 1.2.0 find more bugs than the one in 1.1.1, and more than simply asking "Find the bugs in this project."?

1. Three new small apps, each built by its own AI agent: booking API, file sharing, vouchers. The builder plants 5 realistic bugs, keeps its normal tests green, and proves every bug with a script. It is not shown any audit text.
2. The bug lists are encrypted before the first audit.
3. Three instructions: SKILL.md of `project-self-audit` from tag v1.1.1, the same file from v1.2.0, and the plain sentence. The rest of the task text is identical.
4. Two runs per app and instruction: 18 audits, same model, about 25 tool calls each, at most 12 findings each.
5. Reports get random names. One scorer per app sees the bug list, the app and six reports, not which instruction wrote which.
6. A planted bug counts as found if the report names the same fault and its effect. Right place but wrong fault does not count.
7. Main number: planted bugs found, out of 30 per instruction. Also: findings that are wrong, and real bugs nobody planted.
8. A difference of less than 5 of 30 is reported as "no clear difference".
9. The result is published whatever it is. Runs are not repeated because of their result. A run that crashes without a report is repeated once and this is written down.

Known weak points: the same model builds, audits and scores; the apps are small; the bugs are what an AI finds realistic.
