"""The gateway: cache, then engine, then a redacted trace.

The trace is written on a background thread, so storing it does not delay the
answer. If that write fails, the error is logged and counted. `flush()` waits
for open writes; call it before the process ends.
"""

from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor, wait

from .cache import ExactCache
from .evalgate import check_evals, real_eval
from .redact import redact_pii
from .store import TraceRecord, TraceStore

log = logging.getLogger("opsgate")


def _redact(text: str | None) -> str | None:
    return None if text is None else redact_pii(text)


class OpsGate:
    def __init__(self, engine, db_path: str, cache: ExactCache | None = None, eval_fn=real_eval) -> None:
        self.engine = engine
        self.cache = cache if cache is not None else ExactCache()
        self.store = TraceStore(db_path)
        self.eval_fn = eval_fn
        self.lost_traces = 0
        self._executor = ThreadPoolExecutor(max_workers=1)
        self._pending: set[Future] = set()
        self._lock = threading.Lock()

    def handle(
        self,
        prompt: str,
        *,
        user_id: str,
        eval_tag: str | None = None,
        eval_reference: str | None = None,
    ) -> dict:
        """`user_id` must come from your own login, not from the request."""
        if not isinstance(prompt, str):
            raise TypeError("prompt must be a string")
        start = time.perf_counter()
        cached = self.cache.lookup(user_id, prompt)
        tokens_in = tokens_out = 0
        cost = 0.0
        if cached is not None:
            response = cached
            latency_ms = (time.perf_counter() - start) * 1000
        else:
            try:
                result = self.engine.generate(prompt)
            except Exception as exc:
                # Only the type: the message may repeat the prompt.
                self._trace(
                    prompt, "", cache_hit=False, eval_tag=eval_tag, error=type(exc).__name__,
                    latency_ms=(time.perf_counter() - start) * 1000,
                )
                raise
            response = result.text
            tokens_in, tokens_out = result.tokens_in, result.tokens_out
            latency_ms, cost = result.latency_ms, result.cost_estimate
            self.cache.store(user_id, prompt, response)

        score = passed = None
        if eval_tag is not None and eval_reference is not None:
            score, passed = self.eval_fn(response, eval_reference)

        self._trace(
            prompt, response, cache_hit=cached is not None, tokens_in=tokens_in, tokens_out=tokens_out,
            latency_ms=latency_ms, cost_estimate=cost, eval_tag=eval_tag, eval_score=score, eval_pass=passed,
            reference=eval_reference if passed is not None else None,
        )
        return {"response": response, "cache_hit": cached is not None, "eval_score": score, "eval_pass": passed}

    def _trace(
        self, prompt: str, response: str, *, eval_tag: str | None, reference: str | None = None,
        tokens_in: int = 0, tokens_out: int = 0, cost_estimate: float = 0.0, **fields,
    ) -> None:
        def write() -> None:
            # Every free text goes through redaction here, in one place.
            self.store.write(
                TraceRecord(
                    redacted_prompt=redact_pii(prompt),
                    redacted_response=redact_pii(response),
                    eval_tag=_redact(eval_tag),
                    redacted_reference=_redact(reference),
                    tokens_in=tokens_in,
                    tokens_out=tokens_out,
                    cost_estimate=cost_estimate,
                    **fields,
                )
            )

        future = self._executor.submit(write)
        with self._lock:
            self._pending.add(future)
        future.add_done_callback(self._written)

    def _written(self, future: Future) -> None:
        with self._lock:
            self._pending.discard(future)
            if future.exception() is not None:
                self.lost_traces += 1
                log.error("a trace could not be written: %s", type(future.exception()).__name__)

    def flush(self, timeout: float = 5.0) -> None:
        """Wait until every open trace is written or has failed."""
        with self._lock:
            pending = set(self._pending)
        if wait(pending, timeout=timeout).not_done:
            raise TimeoutError("traces are still being written")
        # The callback runs just after a write finishes, so let it catch up.
        self._executor.submit(lambda: None).result(timeout=timeout)

    def dashboard(self) -> dict:
        self.flush()
        return {
            **self.store.dashboard_summary(),
            **check_evals(self.store.all_traces()),
            "lost_traces": self.lost_traces,
        }
