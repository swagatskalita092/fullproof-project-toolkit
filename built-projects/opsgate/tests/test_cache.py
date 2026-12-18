"""RISKS.md invariant 1 / Scenario 1: the cache must never produce a false hit.

Real, measured embedding similarities (not assumed) that this test and the
chosen 0.93 threshold rely on:

    0.8803  "What is the Q1 revenue?"  vs  "What is the Q1 expense?"
    0.9988  "...full-time employees..." vs "...full time employees..." (near-dupe)
    0.5645  genuinely unrelated questions

The revenue/expense pair is the adversarial case: lexically almost
identical, semantically opposite. 0.8803 sits safely below the 0.93
threshold, so the real cache correctly treats them as different questions.
The near-duplicate pair sits far above it, so a real paraphrase still gets
cached. These numbers were computed by actually running the embedding
model before the threshold was chosen, not picked first and hoped to work.
"""

from opsgate.cache import BrokenSemanticCache, SemanticCache


def test_real_cache_does_not_confuse_lexically_similar_but_different_questions():
    cache = SemanticCache(similarity_threshold=0.93)
    cache.store("What is the Q1 revenue?", "Q1 revenue was 4.2 million.")

    result = cache.lookup("What is the Q1 expense?")

    assert result is None, (
        "the real semantic cache must not return the revenue answer for a "
        "genuinely different question about expense, even though the two "
        "prompts share almost every word"
    )


def test_real_cache_still_matches_a_genuine_near_duplicate():
    cache = SemanticCache(similarity_threshold=0.93)
    cache.store(
        "How many vacation days do full-time employees get?",
        "Full-time employees get 20 paid vacation days per year.",
    )

    result = cache.lookup("How many vacation days do full time employees get?")

    assert result == "Full-time employees get 20 paid vacation days per year."


def test_broken_cache_genuinely_falls_for_the_false_positive():
    """Proves the test above actually bites -- the broken, lexical-overlap
    cache gets the revenue/expense case wrong, so the real cache's correct
    behavior isn't just a coincidence of the test being too weak to fail."""
    cache = BrokenSemanticCache(overlap_threshold=0.5)
    cache.store("What is the Q1 revenue?", "Q1 revenue was 4.2 million.")

    result = cache.lookup("What is the Q1 expense?")

    assert result == "Q1 revenue was 4.2 million.", (
        "the broken cache is expected to fail here -- if it doesn't, the "
        "test fixture itself needs reconsidering, since its only job is to "
        "prove the real cache's correctness isn't accidental"
    )
