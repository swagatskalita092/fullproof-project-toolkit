"""Minimal demo CLI: run a few requests through OpsGate, print the dashboard."""

from __future__ import annotations

import argparse
import tempfile

from .engines import ClaudeLLMEngine, FakeLLMEngine
from .gateway import OpsGate

_DEMO_PROMPTS = [
    "How many vacation days do full-time employees get?",
    "How many vacation days do full-time employees get?",  # same user, same question -> cache hit
    "How many vacation days do part-time employees get?",  # similar, but a different question
    "What is the remote work policy?",
]


def main() -> None:
    parser = argparse.ArgumentParser(description="OpsGate demo")
    parser.add_argument("--engine", choices=["fake", "claude"], default="fake")
    args = parser.parse_args()

    engine = FakeLLMEngine(
        answers={
            "how many vacation days do full-time employees get?": (
                "Full-time employees get 20 paid vacation days per year."
            ),
            "what is the remote work policy?": (
                "Employees may work remotely up to 3 days per week with manager approval."
            ),
        }
    ) if args.engine == "fake" else ClaudeLLMEngine()

    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        db_path = tmp.name

    gate = OpsGate(engine=engine, db_path=db_path)
    for prompt in _DEMO_PROMPTS:
        result = gate.handle(prompt, user_id="demo-user")
        tag = "CACHE HIT" if result["cache_hit"] else "miss"
        print(f"[{tag}] {prompt}\n  -> {result['response']}\n")

    gate.flush()
    summary = gate.dashboard()
    print("--- dashboard ---")
    for key, value in summary.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
