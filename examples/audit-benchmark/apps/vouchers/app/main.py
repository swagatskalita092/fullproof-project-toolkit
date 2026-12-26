"""HTTP API."""

import hmac
import sqlite3
from collections.abc import Iterator
from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Path, Query, Request
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime

from app import cards, db, redemptions, reports, schemas
from app.config import load_settings
from app.errors import ServiceError, Unauthorized
from app.shops import ShopDirectory


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.settings = load_settings()
    app.state.shops = ShopDirectory()
    db.init_db(app.state.settings.db_path)
    yield


app = FastAPI(title="Vouchers and gift cards", lifespan=lifespan)


@app.exception_handler(ServiceError)
def service_error(request: Request, error: ServiceError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=error.status_code)


def get_conn(request: Request) -> Iterator[sqlite3.Connection]:
    conn = db.connect(request.app.state.settings.db_path)
    try:
        yield conn
    finally:
        conn.close()


Conn = Annotated[sqlite3.Connection, Depends(get_conn)]


def get_shops(request: Request) -> ShopDirectory:
    return request.app.state.shops


Shops = Annotated[ShopDirectory, Depends(get_shops)]


def require_admin(request: Request, x_admin_key: Annotated[str, Header()] = "") -> None:
    expected = request.app.state.settings.admin_key
    if not hmac.compare_digest(x_admin_key.encode(), expected.encode()):
        raise Unauthorized("wrong admin key")


def current_shop(conn: Conn, shops: Shops, x_api_key: Annotated[str, Header()] = "") -> int:
    return shops.authenticate(conn, x_api_key)


ShopId = Annotated[int, Depends(current_shop)]
RowId = Annotated[int, Path(ge=1, le=2**63 - 1)]
IdempotencyKey = Annotated[str | None, Header(min_length=1, max_length=200)]
Admin = [Depends(require_admin)]


@app.get("/health")
def health(conn: Conn) -> dict:
    conn.execute("SELECT 1 FROM shops LIMIT 1")
    return {"status": "ok"}


@app.post("/admin/shops", status_code=201, dependencies=Admin)
def create_shop(body: schemas.NewShop, conn: Conn, shops: Shops) -> dict:
    return shops.create(conn, body.name)


@app.post("/admin/shops/{shop_id}/rotate-key", dependencies=Admin)
def rotate_shop_key(shop_id: RowId, conn: Conn, shops: Shops) -> dict:
    return shops.rotate_key(conn, shop_id)


@app.post("/admin/shops/{shop_id}/deactivate", dependencies=Admin)
def deactivate_shop(shop_id: RowId, conn: Conn, shops: Shops) -> dict:
    return shops.deactivate(conn, shop_id)


@app.post("/gift-cards", status_code=201)
def issue_gift_cards(body: schemas.NewGiftCards, shop_id: ShopId, conn: Conn) -> dict:
    issued = cards.issue_gift_cards(conn, shop_id, body.amount_cents, body.count, body.expires_at)
    return {"cards": issued}


@app.post("/vouchers", status_code=201)
def issue_voucher(body: schemas.NewVoucher, shop_id: ShopId, conn: Conn) -> dict:
    return cards.issue_voucher(conn, shop_id, body.percent, body.max_uses, body.expires_at)


@app.get("/cards")
def list_cards(
    shop_id: ShopId,
    conn: Conn,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: AwareDatetime | None = None,
) -> dict:
    return cards.list_page(conn, shop_id, limit, cursor)


@app.get("/cards/{code}")
def get_card(code: str, shop_id: ShopId, conn: Conn) -> dict:
    return cards.to_public(cards.find(conn, shop_id, code))


@app.post("/cards/{code}/void")
def void_card(code: str, shop_id: ShopId, conn: Conn) -> dict:
    return cards.void(conn, shop_id, code)


@app.post("/cards/{code}/redeem", status_code=201)
def redeem_card(
    code: str, body: schemas.Redeem, shop_id: ShopId, conn: Conn,
    idempotency_key: IdempotencyKey = None,
) -> dict:
    return redemptions.redeem(
        conn, shop_id, code, body.order_ref, body.order_total_cents, idempotency_key
    )


@app.get("/redemptions/{redemption_id}")
def get_redemption(redemption_id: RowId, shop_id: ShopId, conn: Conn) -> dict:
    return redemptions.get(conn, shop_id, redemption_id)


@app.post("/redemptions/{redemption_id}/refund", status_code=201)
def refund_redemption(
    redemption_id: RowId, body: schemas.Refund, shop_id: ShopId, conn: Conn,
    idempotency_key: IdempotencyKey = None,
) -> dict:
    return redemptions.refund(conn, shop_id, redemption_id, body.amount_cents, idempotency_key)


@app.get("/reports/summary")
def report_summary(
    shop_id: ShopId,
    conn: Conn,
    first: Annotated[date, Query(alias="from")],
    last: Annotated[date, Query(alias="to")],
) -> dict:
    if first > last:
        raise HTTPException(422, "'from' must not be after 'to'")
    return reports.summary(conn, shop_id, first, last)


@app.get("/reports/outstanding")
def report_outstanding(shop_id: ShopId, conn: Conn) -> dict:
    return reports.outstanding(conn, shop_id)
