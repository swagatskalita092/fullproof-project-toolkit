"""R3: a changed, missing or deleted audit record must be noticed.

Each attack runs twice: against `UnkeyedAuditLog`, the version this project
first shipped, where it must succeed, and against the current log, where it
must be reported. The attacker here can write to the database directly.
"""

import json
import os
import sys
import threading

import pytest

from leaseward import auditlog, authz, tenancy
from leaseward.auditlog import AnchorError, audited_transaction, verify
from leaseward.authz import PermissionStore
from leaseward.baselines import BrokenAuditLog, UnkeyedAuditLog, WriteFailureInjector, verify_unkeyed

TENANT = "tenant-a"
USER = "user-1"
PERM = "door-1"

pytestmark = pytest.mark.usefixtures("fresh_schema")


def write(count, tenant=TENANT, event="deny"):
    for _ in range(count):
        with audited_transaction(tenant) as tx:
            tx.log("admin", event, USER, PERM)


def old_log(count):
    log = UnkeyedAuditLog()
    for _ in range(count):
        log.append(TENANT, USER, PERM, "deny")
    return log


def sql(statement, *args):
    with tenancy.connect_as_tenant(TENANT) as conn, conn.cursor() as cur:
        cur.execute(statement, args)


def test_an_untouched_log_is_intact():
    write(5)
    assert verify(TENANT) == auditlog.AuditReport(True, None, 5, 0)


def test_an_empty_log_is_intact():
    assert verify(TENANT).intact


# --- deleting the newest records --------------------------------------------


def test_old_log_did_not_notice_deleted_newest_records():
    records = old_log(5).records
    assert verify_unkeyed(records[:3])
    assert verify_unkeyed([])


@pytest.mark.parametrize("keep", [0, 1, 4])
def test_deleted_newest_records_are_noticed(keep):
    write(5)
    sql("DELETE FROM audit_log WHERE seq >= %s", keep)
    report = verify(TENANT)
    assert not report.intact and "gone" in report.reason


def test_new_records_do_not_hide_an_earlier_deletion():
    write(5)
    sql("DELETE FROM audit_log WHERE seq >= 3")
    write(4)  # the log grows past its old length again
    report = verify(TENANT)
    assert not report.intact and "not the one that was anchored" in report.reason


# --- rewriting ---------------------------------------------------------------


def test_old_log_accepted_a_rewritten_history():
    records = old_log(5).records
    records[1].decision = "grant"
    prev = "GENESIS"
    for record in records:  # the attacker simply recalculates every hash
        record.prev_hash = prev
        record.record_hash = prev = record.compute_hash()
    assert verify_unkeyed(records)


def test_a_rewritten_history_is_noticed_without_the_key(monkeypatch):
    write(5)
    records = auditlog.read_records(TENANT)
    real_key = os.environ["LEASEWARD_AUDIT_KEY"]
    monkeypatch.setenv("LEASEWARD_AUDIT_KEY", "the attacker has to guess the key.....")
    prev = "GENESIS"
    for r in records:
        fields = {**r.__dict__, "prev_hash": prev, "event": "allow" if r.seq == 1 else r.event}
        prev = auditlog.AuditRecord(**fields).compute_hash()
        sql(
            "UPDATE audit_log SET event = %s, prev_hash = %s, record_hash = %s WHERE seq = %s",
            fields["event"], fields["prev_hash"], prev, r.seq,
        )
    monkeypatch.setenv("LEASEWARD_AUDIT_KEY", real_key)
    # Without its anchors as well, so that the key alone has to catch it.
    os.remove(auditlog.anchor_path())
    report = verify(TENANT)
    assert not report.intact and report.reason == "record 0 was changed"


@pytest.mark.parametrize("column", ["actor", "event", "user_id", "permission", "created_at"])
def test_changing_any_field_is_noticed(column):
    write(3)
    sql(f"UPDATE audit_log SET {column} = 'changed' WHERE seq = 1")
    assert verify(TENANT).reason == "record 1 was changed"


def test_a_record_removed_from_the_middle_is_noticed():
    write(3)
    sql("DELETE FROM audit_log WHERE seq = 1")
    assert verify(TENANT).reason == "record 1 is missing"


# --- parallel writers --------------------------------------------------------


def in_parallel(work, threads=8):
    barrier = threading.Barrier(threads)

    def run():
        barrier.wait()
        work()

    workers = [threading.Thread(target=run) for _ in range(threads)]
    [w.start() for w in workers]
    [w.join() for w in workers]


def test_old_log_raised_a_false_alarm_under_parallel_writes():
    interval = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)  # makes threads interrupt each other often
    try:
        for _ in range(50):
            log = UnkeyedAuditLog()
            in_parallel(lambda: [log.append(TENANT, USER, PERM, "deny") for _ in range(50)])
            if not verify_unkeyed(log.records):
                return
    finally:
        sys.setswitchinterval(interval)
    pytest.fail("the old log should break when nobody tampered with it")


def test_parallel_writes_stay_intact():
    in_parallel(lambda: write(10))
    assert verify(TENANT) == auditlog.AuditReport(True, None, 80, 0)


def test_verify_while_writing_gives_no_false_alarm():
    reports = []
    stop = threading.Event()

    def check():
        while not stop.is_set():
            reports.append(verify(TENANT))

    write(1)
    checker = threading.Thread(target=check)
    checker.start()
    in_parallel(lambda: write(10), threads=4)
    stop.set()
    checker.join()
    assert reports and all(r.intact for r in reports)


# --- failures ----------------------------------------------------------------


def test_broken_log_drops_a_record_silently():
    injector = WriteFailureInjector()
    log = BrokenAuditLog(injector)
    log.append(TENANT, USER, PERM, "grant")
    injector.fire_next = True
    log.append(TENANT, USER, PERM, "deny")
    assert len(log.records) == 1


def test_a_permission_does_not_change_if_its_record_cannot_be_written(monkeypatch):
    def fail(self, *args):
        raise IOError("audit storage is down")

    monkeypatch.setattr(auditlog.AuditedTransaction, "log", fail)
    with pytest.raises(IOError):
        with audited_transaction(TENANT) as tx:
            authz.grant(tx.conn, TENANT, USER, PERM)
            tx.log("admin", "grant", USER, PERM)
    assert not PermissionStore().is_granted_unsafe(TENANT, USER, PERM)


def test_a_failed_anchor_is_reported_and_visible(monkeypatch, tmp_path):
    write(2)
    good = auditlog.anchor_path()
    monkeypatch.setenv("LEASEWARD_ANCHOR_PATH", str(tmp_path / "missing" / "anchors"))
    with pytest.raises(AnchorError):
        write(1)
    monkeypatch.setenv("LEASEWARD_ANCHOR_PATH", good)
    assert verify(TENANT) == auditlog.AuditReport(True, None, 3, 1)


# --- the anchor file ---------------------------------------------------------


def test_a_deleted_anchor_file_is_noticed():
    write(2)
    os.remove(auditlog.anchor_path())
    assert not verify(TENANT).intact


def test_an_edited_anchor_is_noticed():
    write(3)
    path = auditlog.anchor_path()
    lines = open(path).read().splitlines()
    last = json.loads(lines[-1])
    last["seq"] = 0
    open(path, "w").write("\n".join([*lines[:-1], json.dumps(last)]) + "\n")
    assert "line 3 is damaged" in verify(TENANT).reason


def test_tenants_have_separate_chains():
    write(3)
    write(2, tenant="tenant-b")
    sql("DELETE FROM audit_log")
    assert not verify(TENANT).intact
    assert verify("tenant-b") == auditlog.AuditReport(True, None, 2, 0)


def test_known_limit_deleting_both_copies_is_not_noticed():
    """Not a goal, but written down as a test so nobody claims otherwise."""
    write(5)
    sql("DELETE FROM audit_log WHERE seq >= 3")
    path = auditlog.anchor_path()
    lines = open(path).read().splitlines()
    open(path, "w").write("\n".join(lines[:3]) + "\n")
    assert verify(TENANT).intact


def test_a_short_key_is_refused(monkeypatch):
    monkeypatch.setenv("LEASEWARD_AUDIT_KEY", "short")
    with pytest.raises(RuntimeError):
        auditlog.audit_key()
