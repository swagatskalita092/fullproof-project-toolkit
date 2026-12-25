"""RISKS.md invariant 3 / Scenario 3: a broken eval function that always
reports "pass" must be caught by an independent recomputation from the
stored trace -- the gate's self-reported result is never trusted at face
value, the same "never trust the engine's own self-report" principle
GroundedAsk's grounding.py already proved out for citations.
"""

import tempfile

import pytest

from opsgate.engines import FakeLLMEngine
from opsgate.evalgate import BrokenEvalFunction, real_eval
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
        user_id="alice",
        eval_tag="vacation_policy_check",
        eval_reference=_REFERENCE,
    )
    gate.flush()

    # The gateway's own self-reported result, using the broken function,
    # wrongly says this passed.
    assert result["eval_pass"] is True

    # The dashboard scores the stored answer again and shows both facts.
    summary = gate.dashboard()
    assert summary["eval_failures"] == 0  # what the broken function claimed
    assert summary["rechecked_failures"] == 1
    assert summary["eval_disagreements"] == 1


def test_the_gateway_reports_a_bad_answer_with_the_normal_eval(tmp_path):
    engine = FakeLLMEngine(answers={"q": _BAD_RESPONSE, "ok": _GOOD_RESPONSE})
    gate = OpsGate(engine=engine, db_path=str(tmp_path / "t.db"))
    assert gate.handle("q", user_id="alice", eval_tag="t", eval_reference=_REFERENCE)["eval_pass"] is False
    assert gate.handle("ok", user_id="alice", eval_tag="t", eval_reference=_REFERENCE)["eval_pass"] is True
    gate.handle("no eval", user_id="alice", eval_tag="t")
    summary = gate.dashboard()
    assert (summary["evaluated"], summary["eval_failures"]) == (2, 1)
    assert (summary["rechecked_failures"], summary["eval_disagreements"]) == (1, 0)


@pytest.mark.parametrize("wrong", ["0", "no", "2", "200"])
def test_a_wrong_number_fails(wrong):
    assert real_eval(_REFERENCE.replace("20", wrong), _REFERENCE)[1] is False


def test_known_limit_a_negation_still_passes():
    """Words are counted, not understood."""
    assert real_eval(_REFERENCE.replace("get", "do not get"), _REFERENCE)[1] is True
