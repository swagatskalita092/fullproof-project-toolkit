"""Tamper-evident audit log in Postgres (R3 in RISKS.md).

Three things work together:

1. Every record is chained to the one before it with HMAC-SHA256. The key
   comes from the environment and is never stored in the database, so someone
   who can only write to the database cannot recompute the chain.
2. A per-tenant lock is held while a record is appended, so parallel requests
   cannot take the same place in the chain.
3. After each commit, the newest hash is also written to an anchor file
   outside the database. Without it, deleting the newest records would leave
   a shorter chain that still looks perfect.

The record is written in the same transaction as the change it describes, so
a permission cannot change without a record of it.

This detects tampering, it does not prevent it. Someone who holds the key, or
who can change both the database and the anchor file, can still hide it.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone

from . import tenancy

GENESIS = "GENESIS"
MIN_KEY_LENGTH = 32
COLUMNS = "seq, tenant_id, actor, event, user_id, permission, created_at, prev_hash, record_hash"


class AnchorError(RuntimeError):
    """The database committed, but the anchor file could not be written."""


def audit_key() -> bytes:
    key = os.environ.get("LEASEWARD_AUDIT_KEY", "")
    if len(key) < MIN_KEY_LENGTH:
        raise RuntimeError(f"set LEASEWARD_AUDIT_KEY to a random value of at least {MIN_KEY_LENGTH} characters")
    return key.encode()


def _mac(purpose: str, payload: dict) -> str:
    message = purpose + "\n" + json.dumps(payload, sort_keys=True)
    return hmac.new(audit_key(), message.encode(), hashlib.sha256).hexdigest()


@dataclass(frozen=True)
class AuditRecord:
    seq: int
    tenant_id: str
    actor: str  # who made the request
    event: str  # grant, revoke, allow, deny or admin_denied
    user_id: str  # whose permission it is about
    permission: str
    created_at: str
    prev_hash: str
    record_hash: str = ""

    def compute_hash(self) -> str:
        return _mac("record", {k: v for k, v in self.__dict__.items() if k != "record_hash"})


# --- the second place -------------------------------------------------------

_anchor_lock = threading.Lock()


def anchor_path() -> str:
    return os.environ.get("LEASEWARD_ANCHOR_PATH", "leaseward-anchors.jsonl")


def write_anchor(record: AuditRecord) -> None:
    entry = {"tenant_id": record.tenant_id, "seq": record.seq, "hash": record.record_hash}
    line = json.dumps({**entry, "mac": _mac("anchor", entry)}) + "\n"
    try:
        with _anchor_lock, open(anchor_path(), "a", encoding="utf-8") as f:
            f.write(line)
            f.flush()
            os.fsync(f.fileno())
    except OSError as exc:
        raise AnchorError(f"audit anchor could not be written: {exc}") from exc


def read_anchors(tenant_id: str) -> tuple[list[dict], str | None]:
    """All anchors of one tenant, or a reason why the file cannot be trusted."""
    anchors = []
    try:
        with open(anchor_path(), encoding="utf-8") as f:
            lines = f.read().splitlines()
    except FileNotFoundError:
        return [], None
    for number, line in enumerate(lines, 1):
        try:
            data = json.loads(line)
            entry = {k: data[k] for k in ("tenant_id", "seq", "hash")}
            valid = hmac.compare_digest(str(data["mac"]), _mac("anchor", entry))
        except (ValueError, KeyError, TypeError):
            valid = False
        if not valid:
            return [], f"anchor file line {number} is damaged or was not written by this service"
        if entry["tenant_id"] == tenant_id:
            anchors.append(entry)
    return anchors, None


# --- writing ----------------------------------------------------------------


class AuditedTransaction:
    def __init__(self, conn, tenant_id: str) -> None:
        self.conn = conn
        self.tenant_id = tenant_id
        self.newest: AuditRecord | None = None

    def log(self, actor: str, event: str, user_id: str, permission: str) -> AuditRecord:
        with self.conn.cursor() as cur:
            # Held until commit: one writer per tenant at a time.
            cur.execute("SELECT pg_advisory_xact_lock(hashtextextended('audit:' || %s, 0))", (self.tenant_id,))
            cur.execute("SELECT seq, record_hash FROM audit_log ORDER BY seq DESC LIMIT 1")
            tail = cur.fetchone()
            fields = dict(
                seq=tail[0] + 1 if tail else 0,
                tenant_id=self.tenant_id,
                actor=actor,
                event=event,
                user_id=user_id,
                permission=permission,
                created_at=datetime.now(timezone.utc).isoformat(),
                prev_hash=tail[1] if tail else GENESIS,
            )
            record = AuditRecord(**fields, record_hash=AuditRecord(**fields).compute_hash())
            cur.execute(
                f"INSERT INTO audit_log ({COLUMNS}) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                tuple(record.__dict__[c] for c in COLUMNS.split(", ")),
            )
        self.newest = record
        return record


@contextmanager
def audited_transaction(tenant_id: str):
    """Commit the change and its record together, then write the anchor.

    Any error before the commit undoes both. If only the anchor fails,
    AnchorError is raised and the caller must not let the action happen.
    """
    with tenancy.connect_as_tenant(tenant_id) as conn:
        tx = AuditedTransaction(conn, tenant_id)
        yield tx
    if tx.newest is not None:
        write_anchor(tx.newest)


# --- checking ---------------------------------------------------------------


@dataclass(frozen=True)
class AuditReport:
    intact: bool
    reason: str | None
    records: int
    unanchored: int  # newest records with no copy outside the database yet


def read_records(tenant_id: str) -> list[AuditRecord]:
    with tenancy.connect_as_tenant(tenant_id) as conn, conn.cursor() as cur:
        cur.execute(f"SELECT {COLUMNS} FROM audit_log ORDER BY seq")
        return [AuditRecord(*row) for row in cur.fetchall()]


def verify(tenant_id: str) -> AuditReport:
    # Anchors first: each one was written after its record was committed, so
    # every anchor read here must have a record in the later database read.
    anchors, problem = read_anchors(tenant_id)
    records = read_records(tenant_id)
    newest_anchor = max((a["seq"] for a in anchors), default=-1)
    unanchored = sum(r.seq > newest_anchor for r in records)

    def report(reason: str | None) -> AuditReport:
        return AuditReport(reason is None, reason, len(records), unanchored)

    if problem:
        return report(problem)
    prev = GENESIS
    for expected_seq, record in enumerate(records):
        if record.seq != expected_seq:
            return report(f"record {expected_seq} is missing")
        if record.prev_hash != prev:
            return report(f"record {record.seq} does not follow the record before it")
        if not hmac.compare_digest(record.compute_hash(), record.record_hash):
            return report(f"record {record.seq} was changed")
        prev = record.record_hash
    if records and not anchors:
        return report("there are records but no anchors, so deleted records could not be noticed")
    for anchor in anchors:
        if anchor["seq"] >= len(records):
            return report(f"the newest records are missing: record {anchor['seq']} was anchored but is gone")
        if records[anchor["seq"]].record_hash != anchor["hash"]:
            return report(f"record {anchor['seq']} is not the one that was anchored")
    return report(None)
