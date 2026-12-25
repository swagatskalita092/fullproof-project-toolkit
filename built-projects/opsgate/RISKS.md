# OpsGate risks

| # | This has failed if... | Severity | Likelihood | Test |
|---|---|---|---|---|
| 1 | a cached answer goes to a different question | High | Common with similarity search | `test_cache.py`: 15 look-alike pairs in both directions, plus case, punctuation and long prompts |
| 2 | one user's answer goes to another user | High | Common if the cache does not know the user | `test_cache.py` |
| 3 | recognised personal data is stored in a trace | High | Occasional | `test_pii_redaction.py` reads the raw file |
| 4 | a wrong quality score is believed | High | Occasional | `test_eval_gate.py` |
| 5 | the dashboard numbers are wrong | Medium | Occasional | `test_aggregation.py`: by hand, and through the gateway |
| 6 | an old answer is served without limit | Medium | Occasional | `test_cache.py` |
| 7 | an error or a lost trace is hidden | Medium | Occasional | `test_robustness.py` |

Risk 2 was missing from the first version of this list, so no test looked for it. Risk 1 was tested with a single pair, which happened to pass.

The weak versions the tests are compared with are in `opsgate/cache_baselines.py` (one broken on purpose, one the real cache of version 0.1) and `BrokenEvalFunction`.
