# Risks and invariants - [project name]

## What must stay true (the invariants)
1.
2.
3.

## Credible ways this fails in practice
(For each invariant above, name the realistic, boring way it actually breaks - not a contrived edge case.)

- Invariant 1 fails if:
- Invariant 2 fails if:
- Invariant 3 fails if:

## Severity and likelihood
(Tag each invariant on both axes, as an honest judgment call - not an invented number. Severity: critical / high / medium. Likelihood: common / occasional / rare.)

| Invariant | Severity | Likelihood |
|---|---|---|
| 1 |  |  |
| 2 |  |  |
| 3 |  |  |

Critical-and-common gets tested first and most thoroughly. Critical-but-rare still gets a test, the cost of being wrong is too high to skip. Medium-but-common deserves a real test too, don't let severity alone crowd it out.
