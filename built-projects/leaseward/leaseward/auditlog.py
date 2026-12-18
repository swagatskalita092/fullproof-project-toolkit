"""Tamper-evident audit logging (R3 in RISKS.md).

The failure mode this guards against: a logger that silently drops a
record under a write failure, leaving no trace that anything is missing --
the audit trail looks complete and clean right up until someone needs it
and discovers a gap nobody could have detected from the log alone.

`AuditLog` hash-chains every record to the previous one. Integrity is
checked by `recompute_audit_integrity()`, which re-derives the chain from
the stored records and flags any break -- it never trusts the logger's own
"the write succeeded" return value, the same principle GroundedAsk and
OpsGate apply to their own self-reports, applied here to audit writes.

`BrokenAuditLog` is the deliberately-broken baseline: it appends records
with no chaining, and under a simulated write failure it just... doesn't
write the record, and reports success anyway (exactly how an under-tested
logger behaves when, say, a `try/except: pass` swallows the real error).
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field


@dataclass
class AuditRecord:
    seq: int
    tenant_id: str
    user_id: str
    permission: str
    decision: str  # "grant" or "deny"
    timestamp: float
    prev_hash: str
    record_hash: str = field(default="")

    def compute_hash(self) -> str:
        payload = json.dumps(
            {
                "seq": self.seq,
                "tenant_id": self.tenant_id,
                "user_id": self.user_id,
                "permission": self.permission,
                "decision": self.decision,
                "timestamp": self.timestamp,
                "prev_hash": self.prev_hash,
            },
            sort_keys=True,
        ).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()


class WriteFailureInjector:
    """Test-only hook: a callable that, when set to fire, simulates a
    storage write failure for the next append. Production code never
    installs one of these -- it exists so the adversarial test can force
    the exact failure condition each implementation is supposed to handle
    (or, for the broken baseline, fails to handle)."""

    def __init__(self) -> None:
        self.fire_next = False

    def maybe_fail(self) -> None:
        if self.fire_next:
            self.fire_next = False
            raise IOError("simulated storage write failure")


class AuditLog:
    """Real implementation: hash-chained, and a failed write is retried
    until it durably succeeds rather than being silently swallowed."""

    def __init__(self, injector: WriteFailureInjector | None = None, max_retries: int = 3) -> None:
        self._records: list[AuditRecord] = []
        self._injector = injector or WriteFailureInjector()
        self._max_retries = max_retries

    def append(self, tenant_id: str, user_id: str, permission: str, decision: str) -> AuditRecord:
        prev_hash = self._records[-1].record_hash if self._records else "GENESIS"
        record = AuditRecord(
            seq=len(self._records),
            tenant_id=tenant_id,
            user_id=user_id,
            permission=permission,
            decision=decision,
            timestamp=time.time(),
            prev_hash=prev_hash,
        )
        record.record_hash = record.compute_hash()

        last_error: Exception | None = None
        for _attempt in range(self._max_retries):
            try:
                self._injector.maybe_fail()
                self._records.append(record)
                return record
            except IOError as exc:
                last_error = exc
                continue
        raise RuntimeError(f"audit write failed after {self._max_retries} retries") from last_error

    @property
    def records(self) -> list[AuditRecord]:
        return list(self._records)


class BrokenAuditLog:
    """Deliberately-broken baseline: no chaining, and a write failure is
    swallowed -- the record is simply dropped with no error surfaced and
    no trace left behind."""

    def __init__(self, injector: WriteFailureInjector | None = None) -> None:
        self._records: list[dict] = []
        self._injector = injector or WriteFailureInjector()

    def append(self, tenant_id: str, user_id: str, permission: str, decision: str) -> None:
        try:
            self._injector.maybe_fail()
        except IOError:
            return  # the bug: swallow the failure, drop the record, report nothing
        self._records.append(
            {
                "tenant_id": tenant_id,
                "user_id": user_id,
                "permission": permission,
                "decision": decision,
            }
        )

    @property
    def records(self) -> list[dict]:
        return list(self._records)


def recompute_audit_integrity(records: list[AuditRecord]) -> tuple[bool, str | None]:
    """Independently re-derive the hash chain from the stored records and
    report whether it's intact. Returns (is_intact, reason_if_not).

    This is the one function in this module that must never be trusted to
    itself be the thing that wrote the records -- it only ever reads.
    """
    if not records:
        return True, None
    expected_prev = "GENESIS"
    for record in records:
        if record.prev_hash != expected_prev:
            return False, f"record seq={record.seq} has prev_hash={record.prev_hash!r}, expected {expected_prev!r}"
        if record.compute_hash() != record.record_hash:
            return False, f"record seq={record.seq} hash does not match its own contents (tampered or corrupted)"
        expected_prev = record.record_hash
    # A gap in the seq numbers themselves (a record missing wholesale, not
    # just tampered) would still chain correctly if the writer never
    # recorded it -- so also check seq is a dense 0..n-1 run.
    seqs = [r.seq for r in records]
    if seqs != list(range(len(records))):
        return False, f"sequence numbers are not contiguous: {seqs}"
    return True, None
