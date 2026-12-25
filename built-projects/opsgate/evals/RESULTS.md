# Can a similarity threshold make the cache safe?

Run on 25 December 2026 with `python evals/semantic_cache_limits.py` and the embedding model from version 0.1 (`BAAI/bge-small-en-v1.5`). 15 pairs that look alike but need different answers, and 15 pairs that ask the same thing in other words. Version 0.1 used 0.93.

| Threshold | Wrong answers served | Same questions found |
|---|---:|---:|
| 0.7 | 15 of 15 | 15 of 15 |
| 0.8 | 14 of 15 | 10 of 15 |
| 0.85 | 13 of 15 | 9 of 15 |
| 0.9 | 10 of 15 | 5 of 15 |
| 0.93 | 9 of 15 | 5 of 15 |
| 0.95 | 4 of 15 | 4 of 15 |
| 0.97 | 3 of 15 | 2 of 15 |
| 0.99 | 1 of 15 | 1 of 15 |
| 0.995 | 0 of 15 | 1 of 15 |

Highest score of a different pair: 0.9925
Same pairs above that score: 1 of 15

**No threshold works.** At 0.93 the old cache gave a wrong answer for 9 of the 15 look-alikes. The first setting with none finds 1 of 15 real repeats. "Safe" and "not safe" score higher than almost every real paraphrase.

The pairs were written for this project and are hard on purpose. They show that the problem exists, not how often it happens in real traffic. Another embedding model would give other numbers and was not tried.
