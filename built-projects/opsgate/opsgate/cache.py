"""The answer cache: same user, same question, for a limited time.

An answer is reused only if the same user sends exactly the same text again
(spaces around it are ignored) before it expires. Upper and lower case count
as different, because "US" and "us" are.

OpsGate first shipped a semantic cache that also matched similar questions.
It gave the answer for "enable" to a question about "disable", and one user's
answer to another. evals/semantic_cache_limits.py shows that no threshold
fixes that. The price of this version is fewer hits: a reworded question is
paid for again.
"""

from __future__ import annotations

import threading
import time
from collections import OrderedDict


class ExactCache:
    def __init__(self, ttl_seconds: float = 3600, max_entries: int = 10_000, clock=time.monotonic) -> None:
        self._ttl = ttl_seconds
        self._max = max_entries
        self._clock = clock
        self._lock = threading.Lock()
        self._entries: OrderedDict[tuple[str, str], tuple[float, str]] = OrderedDict()

    @staticmethod
    def _key(user_id: str, prompt: str) -> tuple[str, str]:
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string, or answers could be shared between users")
        return user_id, prompt.strip()

    def lookup(self, user_id: str, prompt: str) -> str | None:
        key = self._key(user_id, prompt)
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None
            stored_at, response = entry
            if self._clock() - stored_at >= self._ttl:
                del self._entries[key]
                return None
            self._entries.move_to_end(key)
            return response

    def store(self, user_id: str, prompt: str, response: str) -> None:
        key = self._key(user_id, prompt)
        with self._lock:
            self._entries[key] = (self._clock(), response)
            self._entries.move_to_end(key)
            while len(self._entries) > self._max:
                self._entries.popitem(last=False)

    def __len__(self) -> int:
        return len(self._entries)
