"""The eval gate: score an answer, then check the score again from storage.

`real_eval` is a rough score, not a judge of quality: enough words of the
reference answer must appear, and all of its numbers.

`check_evals` scores every stored answer again and compares. The dashboard
uses it, so an eval function that always says "pass" shows up there.
"""

from __future__ import annotations

import re

_PASS_THRESHOLD = 0.3
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def real_eval(response: str, reference: str) -> tuple[float, bool]:
    """Share of reference words in the response. A missing number fails it:
    "0 vacation days" is not nearly right when the reference says 20."""
    wanted = set(reference.lower().split())
    if not wanted:
        return 0.0, False
    score = len(wanted & set(response.lower().split())) / len(wanted)
    numbers_ok = set(_NUMBER.findall(reference)) <= set(_NUMBER.findall(response))
    return score, score >= _PASS_THRESHOLD and numbers_ok


class BrokenEvalFunction:
    """Always reports a pass. For tests only."""

    def __call__(self, response: str, reference: str) -> tuple[float, bool]:
        return 1.0, True


def check_evals(traces) -> dict:
    """Score the stored answers again, without trusting the stored result."""
    failures = disagreements = 0
    for trace in traces:
        if trace["eval_pass"] is None or trace["redacted_reference"] is None:
            continue
        _, passed = real_eval(trace["redacted_response"], trace["redacted_reference"])
        failures += not passed
        disagreements += passed != bool(trace["eval_pass"])
    return {"rechecked_failures": failures, "eval_disagreements": disagreements}
