"""RISKS.md invariant 4 / Scenario 4: dashboard aggregates must match an
independent recomputation from the raw data -- not from the dashboard's
own SQL aggregate query re-run, but from plain Python arithmetic over the
exact records that were written, which can't share a bug with the SQL.
"""

import tempfile

from opsgate.engines import GenerationResult
from opsgate.gateway import OpsGate
from opsgate.store import TraceRecord, TraceStore

_KNOWN_RECORDS = [
    TraceRecord(
        redacted_prompt="prompt A",
        redacted_response="response A",
        cache_hit=False,
        tokens_in=10,
        tokens_out=20,
        latency_ms=120.0,
        cost_estimate=0.01,
    ),
    TraceRecord(
        redacted_prompt="prompt B",
        redacted_response="response B",
        cache_hit=True,
        tokens_in=0,
        tokens_out=0,
        latency_ms=2.0,
        cost_estimate=0.0,
    ),
    TraceRecord(
        redacted_prompt="prompt C",
        redacted_response="response C",
        cache_hit=False,
        tokens_in=15,
        tokens_out=30,
        latency_ms=200.0,
        cost_estimate=0.02,
        eval_tag="check1",
        eval_score=0.1,
        eval_pass=False,
    ),
    TraceRecord(
        redacted_prompt="prompt D",
        redacted_response="response D",
        cache_hit=True,
        tokens_in=0,
        tokens_out=0,
        latency_ms=1.5,
        cost_estimate=0.0,
        eval_tag="check2",
        eval_score=0.9,
        eval_pass=True,
    ),
]


def test_dashboard_aggregates_match_independent_plain_python_recomputation():
    db_path = tempfile.NamedTemporaryFile(suffix=".db", delete=False).name
    store = TraceStore(db_path)
    for record in _KNOWN_RECORDS:
        store.write(record)

    summary = store.dashboard_summary()

    # Independent ground truth: plain Python arithmetic over the exact
    # same records, written with no dependency on the store's own SQL.
    expected_total = len(_KNOWN_RECORDS)
    expected_hits = sum(1 for r in _KNOWN_RECORDS if r.cache_hit)
    expected_cost = sum(r.cost_estimate for r in _KNOWN_RECORDS)
    expected_avg_latency = sum(r.latency_ms for r in _KNOWN_RECORDS) / expected_total
    expected_evaluated = sum(1 for r in _KNOWN_RECORDS if r.eval_tag is not None)
    expected_failures = sum(1 for r in _KNOWN_RECORDS if r.eval_pass is False)

    assert summary["total_requests"] == expected_total
    assert summary["cache_hits"] == expected_hits
    assert summary["cache_hit_rate"] == expected_hits / expected_total
    assert abs(summary["total_cost"] - expected_cost) < 1e-9
    assert abs(summary["avg_latency_ms"] - expected_avg_latency) < 1e-9
    assert summary["evaluated"] == expected_evaluated
    assert summary["eval_failures"] == expected_failures


def test_numbers_that_went_through_the_gateway_add_up(tmp_path):
    """The test above writes records by hand. This one checks that the gateway
    records the right ones in the first place."""

    class PricedEngine:
        def generate(self, prompt):
            return GenerationResult("answer", 10, 20, 100.0, 0.25, "priced")

    gate = OpsGate(PricedEngine(), str(tmp_path / "t.db"))
    for prompt in ("a", "b", "a", "a"):
        gate.handle(prompt, user_id="alice")

    summary = gate.dashboard()
    assert (summary["total_requests"], summary["cache_hits"]) == (4, 2)
    assert summary["total_cost"] == 0.5
    rows = gate.store.all_traces()
    assert [r["cache_hit"] for r in rows] == [0, 0, 1, 1]
    assert [r["tokens_out"] for r in rows] == [20, 20, 0, 0]
    assert all(0 < r["latency_ms"] < 100 for r in rows if r["cache_hit"])
