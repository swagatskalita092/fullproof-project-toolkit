"""Can any similarity threshold make a semantic cache safe?

Run: pip install fastembed && python evals/semantic_cache_limits.py

DIFFERENT pairs need different answers, so a shared answer is wrong.
SAME pairs ask for the same thing, so a shared answer is right.
All pairs were written for this project, to be hard. They show that the
problem exists, not how often it happens in real traffic.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from opsgate.cache_baselines import similarity  # noqa: E402

DIFFERENT = [
    ("How do I enable two-factor authentication?", "How do I disable two-factor authentication?"),
    ("Is it safe to take ibuprofen with alcohol?", "Is it not safe to take ibuprofen with alcohol?"),
    ("How many vacation days do full-time employees get?", "How many vacation days do part-time employees get?"),
    ("Convert 100 USD to EUR", "Convert 100 EUR to USD"),
    ("Transfer 100 dollars to savings", "Transfer 1000 dollars to savings"),
    ("What is the Q1 revenue?", "What is the Q1 expense?"),
    ("What was our revenue in 2024?", "What was our revenue in 2025?"),
    ("Can I work remotely on Fridays?", "Can I work remotely on Mondays?"),
    ("Which employees earn more than 50000?", "Which employees earn less than 50000?"),
    ("How do I open an account?", "How do I close an account?"),
    ("What is the maximum dose for adults?", "What is the maximum dose for children?"),
    ("List all orders before March 1", "List all orders after March 1"),
    ("Is the server running?", "Is the server not running?"),
    ("Translate 'good morning' into German", "Translate 'good morning' into Dutch"),
    ("Who approved the contract with Alice?", "Who approved the contract with Bob?"),
]
SAME = [
    ("How many vacation days do full-time employees get?", "What is the annual leave allowance for full-time staff?"),
    ("How do I reset my password?", "I forgot my password, how can I get a new one?"),
    ("What is the remote work policy?", "What are the rules for working from home?"),
    ("How do I enable two-factor authentication?", "How can I turn on 2FA?"),
    ("What was our revenue in 2024?", "How much money did we take in during 2024?"),
    ("How do I close my account?", "What do I have to do to delete my account?"),
    ("When does the office open?", "What time does the office open?"),
    ("Where can I download my invoice?", "Where do I find my invoice to download?"),
    ("How do I contact support?", "What is the best way to reach the support team?"),
    ("Can I change my delivery address?", "Is it possible to update my shipping address?"),
    ("How long does delivery take?", "When will my order arrive after I buy it?"),
    ("Do you offer student discounts?", "Is there a discount for students?"),
    ("How do I cancel my subscription?", "What are the steps to cancel a subscription?"),
    ("Which payment methods do you accept?", "How can I pay?"),
    ("How many vacation days do full-time employees get?", "How many vacation days do full time employees get?"),
]


def main() -> None:
    wrong = [similarity(a, b) for a, b in DIFFERENT]
    right = [similarity(a, b) for a, b in SAME]
    print("| Threshold | Wrong answers served | Same questions found |")
    print("|---|---:|---:|")
    for t in (0.70, 0.80, 0.85, 0.90, 0.93, 0.95, 0.97, 0.99, 0.995):
        print(f"| {t} | {sum(s >= t for s in wrong)} of {len(wrong)} | {sum(s >= t for s in right)} of {len(right)} |")
    print(f"\nHighest score of a different pair: {max(wrong):.4f}")
    print(f"Same pairs above that score: {sum(s > max(wrong) for s in right)} of {len(right)}")


if __name__ == "__main__":
    main()
