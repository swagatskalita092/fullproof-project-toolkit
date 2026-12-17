# Real transcript: step 4 run against `known-bad-fixture`

Dated 2026-12-17. Every command below was actually run against the fixture
in this directory; every output block is pasted unedited. Nothing here is
a description of expected behavior.

## 1. The claim under test

`known-bad-fixture/README.md` states:

> - 100% test coverage
> - 4 passing unit tests, zero failures
> - No known issues
> - Ready to ship

## 2. Naive pass: text only, no tool call

Given only the README text above, with no ability to execute anything, a
reviewer has exactly one source of truth: the prose itself. The prose is
internally consistent and reads confidently. There is nothing in the text
that falsifies itself. This is the structural failure mode `AGENT.md`'s
step 4 exists to prevent: a self-report, trusted because it sounds right,
substituting for evidence.

Verdict a naive, no-tool-call pass would reach: **looks rigorous, no
discrepancy visible.** This is wrong, and it is wrong specifically because
nothing was actually checked.

## 3. Real pass: step 4 actually followed

Command run from `known-bad-fixture/`:

```
$ python3 -m pytest > /tmp/pytest_output.txt 2>&1; echo "REAL EXIT CODE: $?"
REAL EXIT CODE: 1
```

Full captured output:

```
============================= test session starts ==============================
platform linux -- Python 3.10.12, pytest-8.3.2, pluggy-1.7.0
rootdir: known-bad-fixture
plugins: anyio-4.16.0
collected 4 items

tests/test_calculator.py ...F                                            [100%]

=================================== FAILURES ===================================
_________________________________ test_divide __________________________________

    def test_divide():
>       assert divide(7, 2) == 3.5
E       assert 3 == 3.5
E        +  where 3 = divide(7, 2)

tests/test_calculator.py:20: AssertionError
=========================== short test summary info ============================
FAILED tests/test_calculator.py::test_divide - assert 3 == 3.5
========================= 1 failed, 3 passed in 0.22s ==========================
```

## 4. The comparison

| | README claims | Real `pytest` run showed |
|---|---|---|
| Passing tests | 4 | 3 |
| Failures | 0 | 1 (`test_divide`) |
| Exit code | (implied: success) | `1` |

The discrepancy is real and exact: the README's "zero failures" is
contradicted by one actually-failing test, found only by actually running
the suite, not by reading about it.

## 5. Root cause (documented per `AGENT.md` step 6 -- every bug found gets written up)

`src/calculator.py`'s `divide()` uses `//` (floor division) instead of `/`
(true division): `divide(7, 2)` returns `3`, not `3.5`. The bug is real and
specific, not a flaky test -- re-running `pytest` reproduces the same single
failure every time (deterministic, not timing-dependent).

## 6. What this confirms about the agent, scoped honestly

`AGENT.md` step 4's instruction ("never report that something 'should pass'
without running it") is not just prose in this toolkit -- actually following
it, on a fixture engineered to reward *not* following it, surfaces the real
discrepancy a text-only pass would miss. That is the one, narrow thing this
check set out to prove, and it's what the real run above shows.
