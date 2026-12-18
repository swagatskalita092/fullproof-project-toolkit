"""The eval gate -- never trusts a generation's own self-reported quality.

A real, deterministic scoring function plus a deliberately broken one that
always reports "pass" regardless of actual quality, built specifically to
prove RISKS.md's Scenario 3: an independent recomputation from the stored
trace must catch the broken function, not just trust whatever score it
handed back. Same "never trust the engine's own self-report" principle as
GroundedAsk's grounding.py, applied here to eval-gating instead of
citation-checking.
"""

from __future__ import annotations

_PASS_THRESHOLD = 0.3


def _token_overlap_score(response: str, reference: str) -> float:
    response_tokens = set(response.lower().split())
    reference_tokens = set(reference.lower().split())
    if not reference_tokens:
        return 0.0
    return len(response_tokens & reference_tokens) / len(reference_tokens)


def real_eval(response: str, reference: str) -> tuple[float, bool]:
    """Deterministic, approximate quality score against a reference answer.

    Documented limitation: token overlap is a coarse proxy for real
    semantic quality -- an LLM-as-judge pass is the natural v2 extension
    (see README.md "Known limitations"), explicitly out of scope for v1
    per DESIGN.md's non-goals.
    """
    score = _token_overlap_score(response, reference)
    return score, score >= _PASS_THRESHOLD


class BrokenEvalFunction:
    """Deliberately broken: always reports a passing score.

    Exists only so the independent recomputation check can be proven to
    catch it -- never used in the real gateway path.
    """

    def __call__(self, response: str, reference: str) -> tuple[float, bool]:
        return 1.0, True


def recompute_eval_from_trace(redacted_response: str, reference: str) -> tuple[float, bool]:
    """Independently re-derive the eval result from a stored trace record.

    This is what the eval-gate adversarial test actually calls to decide
    whether a trace's self-reported `eval_pass` can be trusted -- it never
    reads `eval_pass` as ground truth.
    """
    return real_eval(redacted_response, reference)
