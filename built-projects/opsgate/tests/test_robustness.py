"""RISKS.md invariant 6 (lower severity, included for completeness even
though it wasn't one of the four scenarios the design doc singled out as
top priority): the gateway must not crash on a malformed/edge-case request,
and must still produce a coherent dashboard afterward.
"""

import tempfile

from opsgate.engines import FakeLLMEngine
from opsgate.gateway import OpsGate


def _make_gate() -> OpsGate:
    db_path = tempfile.NamedTemporaryFile(suffix=".db", delete=False).name
    return OpsGate(engine=FakeLLMEngine(), db_path=db_path)


def test_empty_prompt_does_not_crash_the_gateway():
    gate = _make_gate()
    result = gate.handle("")
    gate.flush()
    assert isinstance(result["response"], str)
    summary = gate.store.dashboard_summary()
    assert summary["total_requests"] == 1


def test_very_large_prompt_does_not_crash_the_gateway():
    gate = _make_gate()
    huge_prompt = "word " * 50_000
    result = gate.handle(huge_prompt)
    gate.flush()
    assert isinstance(result["response"], str)
    summary = gate.store.dashboard_summary()
    assert summary["total_requests"] == 1
