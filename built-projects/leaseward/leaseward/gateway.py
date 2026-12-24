"""The HTTP API. Every route needs a token, sent as `Authorization: Bearer`.

- Only an admin can grant or revoke, and only inside their own tenant.
- A user can only act as themselves.
- Every grant, revoke, allowed action, denied action and refused admin
  attempt is written to the audit log.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, StringConstraints

from . import auditlog, authz, identity, tenancy
from .auditlog import audited_transaction
from .identity import Caller
from .ratelimiter import FairShareLimiter

Name = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.:@-]{1,100}$")]


class PermissionChange(BaseModel):
    user_id: Name
    permission: Name


class Action(BaseModel):
    permission: Name


@asynccontextmanager
async def lifespan(_app: FastAPI):
    auditlog.audit_key()  # refuse to start without a key
    tenancy.check_role()  # refuse to start if RLS would be skipped
    yield


app = FastAPI(title="Leaseward", lifespan=lifespan)
_limiter = FairShareLimiter(total_capacity=100, total_refill_per_second=50, expected_tenants=10)
_bearer = HTTPBearer(auto_error=False)


@app.exception_handler(auditlog.AnchorError)
def anchor_failed(_request: Request, _exc: auditlog.AnchorError):
    return JSONResponse(status_code=503, content={"detail": "audit anchor unavailable: no action was performed, but a grant or revoke may have been saved"})


def current_caller(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> Caller:
    caller = identity.authenticate(credentials.credentials) if credentials else None
    if caller is None:
        raise HTTPException(401, "missing, wrong or expired token", headers={"WWW-Authenticate": "Bearer"})
    return caller


def _require_admin(caller: Caller, user_id: str, permission: str) -> None:
    if not caller.is_admin:
        with audited_transaction(caller.tenant_id) as tx:
            tx.log(caller.user_id, "admin_denied", user_id, permission)
        raise HTTPException(403, "admins only")


@app.post("/grant")
def grant(change: PermissionChange, caller: Caller = Depends(current_caller)):
    _require_admin(caller, change.user_id, change.permission)
    if not identity.user_exists(caller.tenant_id, change.user_id):
        raise HTTPException(404, "no such user in your tenant")
    with audited_transaction(caller.tenant_id) as tx:
        authz.grant(tx.conn, caller.tenant_id, change.user_id, change.permission)
        tx.log(caller.user_id, "grant", change.user_id, change.permission)
    return {"granted": True}


@app.post("/revoke")
def revoke(change: PermissionChange, caller: Caller = Depends(current_caller)):
    _require_admin(caller, change.user_id, change.permission)
    with audited_transaction(caller.tenant_id) as tx:
        authz.revoke(tx.conn, caller.tenant_id, change.user_id, change.permission)
        tx.log(caller.user_id, "revoke", change.user_id, change.permission)
    return {"revoked": True}


@app.post("/act")
def act(action: Action, caller: Caller = Depends(current_caller)):
    if not _limiter.try_consume(caller.tenant_id):
        raise HTTPException(429, "rate limited")
    me = (caller.tenant_id, caller.user_id, action.permission)
    with audited_transaction(caller.tenant_id) as tx:
        lease = authz.issue_lease(tx.conn, *me)
        if lease is None:
            tx.log(caller.user_id, "deny", caller.user_id, action.permission)
    if lease is None:
        raise HTTPException(403, "not permitted")
    with audited_transaction(caller.tenant_id) as tx:
        allowed = authz.consume_lease(tx.conn, lease)
        tx.log(caller.user_id, "allow" if allowed else "deny", caller.user_id, action.permission)
    if not allowed:
        raise HTTPException(403, "permission was revoked before use")
    return {"action": "performed"}


@app.get("/audit/verify")
def verify_audit(caller: Caller = Depends(current_caller)):
    if not caller.is_admin:
        raise HTTPException(403, "admins only")
    return auditlog.verify(caller.tenant_id).__dict__
