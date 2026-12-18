"""Thin FastAPI wiring layer demonstrating the four pieces working
together. This is not the proof itself -- the proof is in tests/, run
against the real implementations and their broken baselines. This module
exists so the pieces have one obvious place they'd actually be used from.
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException

from .auditlog import AuditLog
from .authz import LeaseAuthorizer, PermissionStore
from .ratelimiter import FairShareLimiter

app = FastAPI(title="Leaseward")

_store = PermissionStore()
_authz = LeaseAuthorizer(_store)
_audit = AuditLog()
_limiter = FairShareLimiter(total_capacity=100, total_refill_per_second=50, expected_tenants=10)


@app.post("/grant")
def grant(tenant_id: str, user_id: str, permission: str):
    _store.grant(tenant_id, user_id, permission)
    return {"granted": True}


@app.post("/revoke")
def revoke(tenant_id: str, user_id: str, permission: str):
    _store.revoke(tenant_id, user_id, permission, authorizer=_authz)
    return {"revoked": True}


@app.post("/act")
def act(tenant_id: str, user_id: str, permission: str):
    if not _limiter.try_consume(tenant_id):
        raise HTTPException(status_code=429, detail="rate limited")

    lease = _authz.check_and_lease(tenant_id, user_id, permission)
    if lease is None:
        _audit.append(tenant_id, user_id, permission, decision="deny")
        raise HTTPException(status_code=403, detail="not permitted")

    allowed = _authz.consume(lease)
    _audit.append(tenant_id, user_id, permission, decision="grant" if allowed else "deny")
    if not allowed:
        raise HTTPException(status_code=403, detail="lease invalidated before use")
    return {"action": "performed"}


@app.get("/audit-intact")
def audit_intact():
    from .auditlog import recompute_audit_integrity

    ok, reason = recompute_audit_integrity(_audit.records)
    return {"intact": ok, "reason": reason}
