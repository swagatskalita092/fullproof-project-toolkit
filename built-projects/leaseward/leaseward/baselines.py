"""Deliberately weak versions, kept so the tests can prove they notice them.

`BrokenAuthz` and `BrokenAuditLog` were broken on purpose from the start.
`UnkeyedAuditLog` is different: it is the audit log this project first
shipped as its real one, unchanged. It passed all of its tests and still had
four holes (see tests/test_audit_integrity.py). Nothing in the API uses this
module.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field


class BrokenAuthz:
    """Checks once, remembers the answer, and acts on it later."""

    def __init__(self, store) -> None:
        self._store = store

    def check(self, tenant_id: str, user_id: str, permission: str) -> bool:
        return self._store.is_granted_unsafe(tenant_id, user_id, permission)

    def act_on_cached_decision(self, decision: bool) -> bool:
        return decision  # the bug: no second look at the current state


class WriteFailureInjector:
    """Makes the next write fail."""

    def __init__(self) -> None:
        self.fire_next = False

    def maybe_fail(self) -> None:
        if self.fire_next:
            self.fire_next = False
            raise IOError("simulated storage write failure")


class BrokenAuditLog:
    """No chain, and a failed write is swallowed without a trace."""

    def __init__(self, injector: WriteFailureInjector | None = None) -> None:
        self.records: list[dict] = []
        self._injector = injector or WriteFailureInjector()

    def append(self, tenant_id: str, user_id: str, permission: str, decision: str) -> None:
        try:
            self._injector.maybe_fail()
        except IOError:
            return  # the bug
        self.records.append(
            {"tenant_id": tenant_id, "user_id": user_id, "permission": permission, "decision": decision}
        )


@dataclass
class UnkeyedRecord:
    seq: int
    tenant_id: str
    user_id: str
    permission: str
    decision: str
    timestamp: float
    prev_hash: str
    record_hash: str = field(default="")

    def compute_hash(self) -> str:
        payload = {k: v for k, v in self.__dict__.items() if k != "record_hash"}
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


class UnkeyedAuditLog:
    """The first real version: in memory, plain SHA-256, no lock, no anchor."""

    def __init__(self) -> None:
        self.records: list[UnkeyedRecord] = []

    def append(self, tenant_id: str, user_id: str, permission: str, decision: str) -> None:
        prev_hash = self.records[-1].record_hash if self.records else "GENESIS"
        record = UnkeyedRecord(len(self.records), tenant_id, user_id, permission, decision, time.time(), prev_hash)
        record.record_hash = record.compute_hash()
        self.records.append(record)


def verify_unkeyed(records: list[UnkeyedRecord]) -> bool:
    prev = "GENESIS"
    for i, record in enumerate(records):
        if record.seq != i or record.prev_hash != prev or record.compute_hash() != record.record_hash:
            return False
        prev = record.record_hash
    return True
