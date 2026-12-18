"""RISKS.md invariant 3 / Scenario 3: a broken eval function that always
reports "pass" must be caught by an independent recomputation from the
stored trace -- the gate's self-reported result is never trusted at face
value, the same "never trust the engine's own self-report" principle
GroundedAsk's grounding.py already proved out for citations.
"""

import tempfile

from opsgate.engines import FakeLLMEngine
from opsgate.evalgate import BrokenEvalFunction, real_eval, recompute_eval_from_trace
from opsgate.gateway import OpsGate

_REFERENCE = "Full-time employees get 20 paid vacation days per year."
_GOOD_RESPONSE = "Full-time employees get 20 paid vacation days per year."
_BAD_RESPONSE = "I have no idea, please ask HR directly."


def test_real_eval_correctly_distinguishes_good_from_bad_response():
    good_score, good_pass = real_eval(_GOOD_RESPONSE, _REFERENCE)
    bad_score, bad_pass = real_eval(_BAD_RESPONSE, _REFERENCE)

    assert good_pass is True
    assert bad_pass is False
    assert good_score > bad_score


def test_broken_eval_function_genuinely_lies_about_a_bad_response():
    """Proves the broken stand-in actually misreports -- without this, the
    independent-recompute test below wouldn't be proving anything real."""
    score, passed = BrokenEvalFunction()(_BAD_RESPONSE, _REFERENCE)
    assert passed is True, "the broken function is expected to wrongly claim success"


def test_independent_recompute_catches_the_broken_eval_functions_lie():
    db_path = tempfile.NamedTemporaryFile(suffix=".db", delete=False).name
    engine = FakeLLMEngine(answers={"how was the vacation question handled?": _BAD_RESPONSE})
    gate = OpsGate(engine=engine, db_path=db_path, eval_fn=BrokenEvalFunction())

    result = gate.handle(
        "How was the vacation question handled?",
        eval_tag="vacation_policy_check",
        eval_reference=_REFERENCE,
    )
    gate.flush()

    # The gateway's own self-reported result, using the broken function,
    # wrongly says this passed.
    assert result["eval_pass"] is True

    # The independent recomputation, run against the actually-stored
    # (redacted) response, must say otherwise -- this is the check a real
    # monitoring system would run to catch a broken or lazy eval function
    # before it silently inflates a "pass rate" dashboard number.
    traces = gate.store.all_traces()
    stored_response = traces[-1]["redacted_response"]
    real_score, real_pass = recompute_eval_from_trace(stored_response, _REFERENCE)

    assert real_pass is False, (
        "the independent recomputation must catch what the broken eval "
        "function's self-report missed -- this is the entire point of not "
        "trusting a component to grade its own output"
    )
