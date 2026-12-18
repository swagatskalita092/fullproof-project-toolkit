"""Pluggable generation engines sitting behind the gateway.

Mirrors GroundedAsk's engine design: a deterministic stand-in that needs no
API key and no network, so the adversarial proof (cache correctness,
PII-safe tracing, eval-gate honesty) can be verified for real, every time,
without depending on an external service or costing money. A real,
API-key-gated engine is provided for later live validation, exactly the
same two-tier pattern GroundedAsk already proved out.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass


# Rough, approximate per-1k-token cost figures for cost estimation. This is
# a demonstration tool, not a billing system -- the real invariant this
# project proves is that the *aggregation* of whatever cost numbers come in
# is correct (RISKS.md invariant 4), not that these specific rates are
# exactly what any provider charges today.
_COST_PER_1K_INPUT_TOKENS = 0.003
_COST_PER_1K_OUTPUT_TOKENS = 0.015


def _approx_token_count(text: str) -> int:
    """A word-count-based approximation, not a real tokenizer.

    Documented limitation, not hidden: this will not match a real
    provider's token count exactly. It's good enough to prove the
    aggregation logic is internally consistent (RISKS.md invariant 4),
    which is what this project actually needs it for.
    """
    return max(1, len(text.split()))


@dataclass
class GenerationResult:
    text: str
    tokens_in: int
    tokens_out: int
    latency_ms: float
    cost_estimate: float
    engine_name: str


class FakeLLMEngine:
    """Deterministic stand-in -- same role as GroundedAsk's SafeAnswerEngine.

    No network, no API key, same output every time for the same input.
    This is what every adversarial test in this project runs against, so
    the proof of cache/trace/eval-gate correctness never depends on a live
    model's non-determinism.
    """

    name = "fake"

    def __init__(self, answers: dict[str, str] | None = None) -> None:
        # A small, fixed knowledge base keyed by (lowercased) prompt. A
        # prompt not in this dict gets a generic, clearly-labeled fallback
        # answer, so every call still returns *something* deterministic.
        self._answers = answers or {}

    def generate(self, prompt: str) -> GenerationResult:
        start = time.perf_counter()
        key = prompt.strip().lower()
        if key in self._answers:
            text = self._answers[key]
        else:
            text = f"[fake-engine default answer for: {prompt.strip()[:60]}]"
        # Simulate a tiny bit of real latency so latency aggregation has
        # non-zero, non-identical numbers to work with in tests.
        time.sleep(0.001)
        latency_ms = (time.perf_counter() - start) * 1000
        tokens_in = _approx_token_count(prompt)
        tokens_out = _approx_token_count(text)
        cost = (
            tokens_in / 1000 * _COST_PER_1K_INPUT_TOKENS
            + tokens_out / 1000 * _COST_PER_1K_OUTPUT_TOKENS
        )
        return GenerationResult(
            text=text,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            latency_ms=latency_ms,
            cost_estimate=cost,
            engine_name=self.name,
        )


class ClaudeLLMEngine:
    """Real, API-key-gated engine -- optional, for live validation only.

    Never required for the adversarial proof: every invariant this project
    exists to prove is about the gateway's own logic (cache, redaction,
    eval gate, aggregation), not about what a specific model says. This
    class exists so OpsGate can later be pointed at a real model, the same
    optional, never-required-for-CI pattern as GroundedAsk's
    ClaudeAnswerEngine and its live-only test file.
    """

    name = "claude"

    def __init__(self, model: str = "claude-haiku-5-5") -> None:
        self.model = model
        self.api_key = os.environ.get("OPSGATE_API_KEY")

    def generate(self, prompt: str) -> GenerationResult:
        if not self.api_key:
            raise RuntimeError(
                "OPSGATE_API_KEY is not set. This engine is optional and "
                "only needed for live validation against a real model -- "
                "see README.md."
            )
        import anthropic  # imported lazily so it's never required for the

        # deterministic adversarial proof above.
        start = time.perf_counter()
        client = anthropic.Anthropic(api_key=self.api_key)
        response = client.messages.create(
            model=self.model,
            max_tokens=512,
            messages=[{"role": "user", "content": prompt}],
        )
        latency_ms = (time.perf_counter() - start) * 1000
        text = "".join(
            block.text for block in response.content if block.type == "text"
        )
        tokens_in = response.usage.input_tokens
        tokens_out = response.usage.output_tokens
        cost = (
            tokens_in / 1000 * _COST_PER_1K_INPUT_TOKENS
            + tokens_out / 1000 * _COST_PER_1K_OUTPUT_TOKENS
        )
        return GenerationResult(
            text=text,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            latency_ms=latency_ms,
            cost_estimate=cost,
            engine_name=self.name,
        )
