"""R3: the authorization audit log must never silently drop an entry.

Integrity is checked by recompute_audit_integrity(), which re-derives the
hash chain from the stored records -- it is never told to simply trust
that a write "succeeded."
"""

from leaseward.auditlog import (
    AuditLog,
    BrokenAuditLog,
    WriteFailureInjector,
    recompute_audit_integrity,
)

TENANT = "tenant-a"
USER = "user-1"
PERM = "delete_invoice"


def test_broken_audit_log_silently_drops_a_record_under_transient_failure():
    injector = WriteFailureInjector()
    log = BrokenAuditLog(injector=injector)

    log.append(TENANT, USER, PERM, "grant")  # 1: ok
    injector.fire_next = True
    log.append(TENANT, USER, PERM, "deny")  # 2: simulated failure -- silently dropped
    log.append(TENANT, USER, PERM, "grant")  # 3: ok

    # Three real decisions happened; only two made it into the log, and
    # nothing in the stored records themselves says a third ever occurred.
    assert len(log.records) == 2, "the broken logger should have silently dropped the failed write"
    # There is no sequence/chain field at all to even check -- that
    # absence IS the bug: nothing in the stored data can reveal the gap.
    for record in log.records:
        assert "seq" not in record and "prev_hash" not in record


def test_real_audit_log_survives_a_transient_failure_via_retry():
    injector = WriteFailureInjector()
    log = AuditLog(injector=injector, max_retries=3)

    log.append(TENANT, USER, PERM, "grant")  # 1
    injector.fire_next = True  # fails once, then the retry succeeds
    log.append(TENANT, USER, PERM, "deny")  # 2 -- recovers via retry
    log.append(TENANT, USER, PERM, "grant")  # 3

    assert len(log.records) == 3, "a transient failure should be masked by retry, not dropped"
    intact, reason = recompute_audit_integrity(log.records)
    assert intact, f"chain should be intact after a recovered transient failure, got: {reason}"


def test_real_audit_log_raises_loudly_rather_than_silently_dropping():
    """A failure that outlasts every retry must be surfaced as a real
    error -- the caller finds out immediately, rather than the record
    vanishing with no trace."""
    class AlwaysFailInjector(WriteFailureInjector):
        def maybe_fail(self):
            raise IOError("storage is down")

    injector = WriteFailureInjector()
    log = AuditLog(injector=injector, max_retries=3)
    log.append(TENANT, USER, PERM, "grant")  # succeeds while storage is healthy

    log._injector = AlwaysFailInjector()  # storage now permanently down

    import pytest

    with pytest.raises(RuntimeError):
        log.append(TENANT, USER, PERM, "deny")

    # The failed decision never got silently appended -- the log still
    # only has the one record that actually succeeded, and the caller
    # was told loudly that the second one didn't.
    assert len(log.records) == 1


def test_recompute_detects_a_record_spliced_out_of_the_middle():
    """Simulate storage-level tampering (or a bug) that deletes a record
    directly, bypassing the append() API entirely -- the chain itself must
    reveal the gap when independently recomputed."""
    log = AuditLog()
    log.append(TENANT, USER, PERM, "grant")
    log.append(TENANT, USER, PERM, "deny")
    log.append(TENANT, USER, PERM, "grant")

    tampered = log.records[:1] + log.records[2:]  # middle record removed directly

    intact, reason = recompute_audit_integrity(tampered)
    assert not intact, "removing a record from the middle of the chain must be detectable"
    assert reason is not None


def test_recompute_detects_a_record_with_altered_content():
    """A record whose stored content was changed after the fact (its hash
    no longer matches its own contents) must also be caught."""
    log = AuditLog()
    log.append(TENANT, USER, PERM, "grant")
    log.append(TENANT, USER, PERM, "deny")

    tampered_record = log.records[1]
    tampered_record.decision = "grant"  # flip a deny into a grant after the fact

    intact, reason = recompute_audit_integrity([log.records[0], tampered_record])
    assert not intact
    assert "does not match" in reason
