# OpsGate

A small Python gateway in front of an LLM API. It reuses answers so the same question is not paid for twice, stores a trace of every request without the personal data it recognises, and checks its own quality scores.

```
request (prompt, user_id)
   |
cache: same user, same question? --yes--> answer
   | no
LLM --> answer
   |
background thread: redact --> trace (SQLite)
```

What it does, each with a test that attacks it:

1. **A cached answer only goes to the same user for exactly the same question**, for one hour.
2. **Emails, IBANs and numbers with 9 or more digits never reach the trace file.** This covers the prompt, the answer, the eval tag and the reference.
3. **A wrong quality score shows up.** The dashboard scores every stored answer again and counts disagreements.
4. **Cost, hit rate and latency add up** from the gateway to the dashboard.
5. **Errors are visible.** A failed LLM call leaves a trace, and a trace that could not be written is logged and counted.

## The first version was wrong

An AI agent ([`fullproof-autopilot`](../../plugin/skills/fullproof-autopilot/SKILL.md)) built version 0.1. All 11 tests passed. A later [audit](../../examples/audit-comparison/README.md) attacked it, and this is what changed:

| Version 0.1 | Now |
|---|---|
| "How do I **enable** two-factor authentication?" and "How do I **disable** two-factor authentication?" got the same answer | Only the same text is reused |
| One user's answer, with their email address in it, could go to another user | Every entry belongs to one user, and a missing `user_id` is refused |
| Old answers were kept forever | They expire after an hour, and the cache has a size limit |
| `eval_tag` was stored without redaction | Every free text goes through redaction in one place |
| `123 45 6789` and most phone numbers were not recognised | Recognised |
| An eval function that always said "pass" was only caught inside a test | Caught by the dashboard |
| "0 vacation days" passed when the right answer was 20 | A missing number fails the eval |
| A failed LLM call left no trace | It leaves one, without the error text |

**Why not a better similarity threshold?** I measured it: no threshold works. At the old value, 9 of 15 look-alike questions got the wrong answer. At a value with no wrong answers, only 1 of 15 real repeats was found. See [`evals/RESULTS.md`](evals/RESULTS.md).

## Quickstart

```bash
pip install -r requirements.txt
python -m opsgate.cli                    # no API key needed
python -m pytest tests/                  # 91 tests
```

For a real model: `pip install anthropic`, set `OPSGATE_API_KEY`, then `python -m opsgate.cli --engine claude`.

## Known limitations

- **A reworded question is paid for again.** That is the price of never mixing up two questions.
- **It trusts the `user_id` it is given.** The calling program must take it from its own login.
- **An answer can be up to an hour old**, even if the facts changed. The time can be set.
- **Redaction finds patterns only.** Names, street addresses, short phone numbers and passwords are stored. Long order numbers are removed too.
- **The cache holds the original text in memory**, because it has to return it.
- **The eval counts words and numbers.** "Employees do **not** get 20 days" still passes.
- **Traces that are still being written are lost if the process is killed.** Call `flush()` before a normal exit.
- **Two identical requests at the same moment are both sent to the LLM.**
- **One process, one SQLite file.** The cache is empty after a restart.
- **Never tried with a real model.** Token counts of the fake engine and all prices are rough.
