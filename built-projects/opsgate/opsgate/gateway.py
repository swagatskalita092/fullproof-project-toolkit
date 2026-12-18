"""The OpsGate orchestrator: cache -> engine -> redact -> trace -> eval gate.

Trace writing happens on a background thread, submitted only after the
response is already available to the caller -- the real "Sync Sidecar"
pattern DESIGN.md names, not synchronous work in the request path. Tests
call `flush()` to deterministically wait for pending background writes
before asserting on the trace store; production code never needs to.
"""

from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor

from .cache import SemanticCache
from .evalgate import real_eval
from .redact import redact_pii
from .store import TraceRecord, TraceStore


class OpsGate:
    def __init__(self, engine, db_path: str, cache=None, eval_fn=real_eval) -> None:
        self.engine = engine
        self.cache = cache if cache is not None else SemanticCache()
        self.store = TraceStore(db_path)
        self.eval_fn = eval_fn
        self._executor = ThreadPoolExecutor(max_workers=1)
        self._pending: list[Future] = []

    def handle(
        self,
        prompt: str,
        eval_tag: str | None = None,
        eval_reference: str | None = None,
    ) -> dict:
        cached = self.cache.lookup(prompt)
        if cached is not None:
            response_text = cached
            cache_hit = True
            tokens_in = tokens_out = 0
            latency_ms = 0.0
            cost_estimate = 0.0
        else:
            result = self.engine.generate(prompt)
            response_text = result.text
            cache_hit = False
            tokens_in = result.tokens_in
            tokens_out = result.tokens_out
            latency_ms = result.latency_ms
            cost_estimate = result.cost_estimate
            self.cache.store(prompt, response_text)

        eval_score = eval_pass = None
        if eval_tag is not None and eval_reference is not None:
            eval_score, eval_pass = self.eval_fn(response_text, eval_reference)

        # Submitted to the background thread AFTER the caller already has
        # everything it needs -- the response dict below is returned
        # immediately regardless of how long the trace write takes.
        future = self._executor.submit(
            self._write_trace,
            prompt,
            response_text,
            cache_hit,
            tokens_in,
            tokens_out,
            latency_ms,
            cost_estimate,
            eval_tag,
            eval_score,
            eval_pass,
        )
        self._pending.append(future)

        return {
            "response": response_text,
            "cache_hit": cache_hit,
            "eval_score": eval_score,
            "eval_pass": eval_pass,
        }

    def _write_trace(
        self,
        prompt: str,
        response: str,
        cache_hit: bool,
        tokens_in: int,
        tokens_out: int,
        latency_ms: float,
        cost_estimate: float,
        eval_tag: str | None,
        eval_score: float | None,
        eval_pass: bool | None,
    ) -> None:
        record = TraceRecord(
            redacted_prompt=redact_pii(prompt),
            redacted_response=redact_pii(response),
            cache_hit=cache_hit,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            latency_ms=latency_ms,
            cost_estimate=cost_estimate,
            eval_tag=eval_tag,
            eval_score=eval_score,
            eval_pass=eval_pass,
        )
        self.store.write(record)

    def flush(self, timeout: float = 5.0) -> None:
        """Block until every submitted trace write has completed.

        Used by tests to get a deterministic point to assert against the
        trace store. Never needed in the real request path -- that's the
        entire point of writing traces off the critical path.
        """
        for future in self._pending:
            future.result(timeout=timeout)
        self._pending.clear()
