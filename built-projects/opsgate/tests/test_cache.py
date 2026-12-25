"""Invariant 1: a cached answer only goes to the same user for the same question."""

import threading

import pytest

from evals.semantic_cache_limits import DIFFERENT
from opsgate.cache import ExactCache
from opsgate.gateway import OpsGate

USER = "alice"


class CountingEngine:
    """Answers with the prompt itself, so a wrong answer is easy to see."""

    def __init__(self):
        self.calls = 0

    def generate(self, prompt):
        from opsgate.engines import GenerationResult

        self.calls += 1
        return GenerationResult(f"answer to: {prompt}", 1, 1, 1.0, 0.01, "counting")


@pytest.fixture
def gate(tmp_path):
    return OpsGate(CountingEngine(), str(tmp_path / "traces.db"))


@pytest.mark.parametrize("first, second", DIFFERENT + [(b, a) for a, b in DIFFERENT])
def test_similar_questions_get_their_own_answer(gate, first, second):
    gate.handle(first, user_id=USER)
    assert gate.handle(second, user_id=USER)["response"] == f"answer to: {second}"


@pytest.mark.parametrize(
    "first, second",
    [
        ("Who can help us?", "Who can help US?"),
        ("What is 1.5 plus 1?", "What is 15 plus 1?"),
        ("Subtract 10 - 5", "Subtract 10 5"),
        ("word " * 600 + "What is the Q1 revenue?", "word " * 600 + "Write a poem about cats"),
    ],
)
def test_small_differences_count(gate, first, second):
    gate.handle(first, user_id=USER)
    assert not gate.handle(second, user_id=USER)["cache_hit"]


def test_the_same_question_is_answered_from_the_cache(gate):
    first = gate.handle("What is the remote work policy?", user_id=USER)
    second = gate.handle("  What is the remote work policy?\n", user_id=USER)
    assert second["cache_hit"] and second["response"] == first["response"]
    assert gate.engine.calls == 1


def test_one_users_answer_never_goes_to_another(gate):
    question = "What is my account balance?"
    gate.handle(question, user_id="alice")
    assert not gate.handle(question, user_id="bob")["cache_hit"]
    # Names that would collide if user and question were simply joined.
    gate.handle("b question", user_id="a")
    assert not gate.handle("question", user_id="a b")["cache_hit"]


@pytest.mark.parametrize("nobody", ["", None, 5])
def test_a_missing_user_is_refused_before_the_engine_is_called(gate, nobody):
    with pytest.raises(ValueError):
        gate.handle("What is my account balance?", user_id=nobody)
    assert gate.engine.calls == 0
    with pytest.raises(TypeError):
        gate.handle("What is my account balance?")


def test_answers_expire():
    now = [0.0]
    cache = ExactCache(ttl_seconds=60, clock=lambda: now[0])
    cache.store(USER, "q", "old")
    now[0] = 59.9
    assert cache.lookup(USER, "q") == "old"
    now[0] = 60.0
    assert cache.lookup(USER, "q") is None


def test_the_cache_cannot_grow_without_limit():
    cache = ExactCache(max_entries=2)
    for name in ("a", "b"):
        cache.store(USER, name, name)
    cache.lookup(USER, "a")  # "b" is now the one not used for longest
    cache.store(USER, "c", "c")
    assert [cache.lookup(USER, n) for n in ("a", "b", "c")] == ["a", None, "c"]


def test_parallel_users_never_mix(gate):
    wrong = []

    def ask(user):
        for i in range(50):
            prompt = f"question {i % 5}"
            if gate.handle(prompt, user_id=user)["response"] != f"answer to: {prompt}":
                wrong.append(user)

    threads = [threading.Thread(target=ask, args=(f"user-{n}",)) for n in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not wrong
    assert len(gate.cache) == 40


# --- the versions that got it wrong -------------------------------------------


def test_word_overlap_cache_gives_the_wrong_answer():
    from opsgate.cache_baselines import BrokenSemanticCache

    cache = BrokenSemanticCache(overlap_threshold=0.5)
    cache.store("What is the Q1 revenue?", "4.2 million")
    assert cache.lookup("What is the Q1 expense?") == "4.2 million"


def test_the_first_shipped_cache_gives_the_wrong_answer():
    pytest.importorskip("fastembed")
    from opsgate.cache_baselines import SemanticCache

    cache = SemanticCache()
    cache.store(DIFFERENT[0][0], "Open settings and switch it on.")
    assert cache.lookup(DIFFERENT[0][1]) == "Open settings and switch it on."
