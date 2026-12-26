"""Shows each planted bug against the running app.

Usage: python prove.py [path to the app folder]
Prints PROVEN or FAILED per bug; exit code 0 if all five are proven.
"""

import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import httpx

APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "/srv/bench/build/vouchers")
ADMIN = {"X-Admin-Key": "prove-admin"}


def ok(response):
    assert response.is_success, f"{response.status_code} {response.text}"
    return response.json()


def new_shop(http, name):
    shop = ok(http.post("/admin/shops", json={"name": name}, headers=ADMIN))
    return shop["id"], {"X-Api-Key": shop["api_key"]}


def new_card(http, key, **body):
    return ok(http.post("/gift-cards", json=body, headers=key))["cards"][0]["code"]


def redeem(http, key, code, total):
    body = {"order_ref": "order", "order_total_cents": total}
    return http.post(f"/cards/{code}/redeem", json=body, headers=key)


def v1(http):
    """Simultaneous redemptions of one card must not exceed its balance."""
    _, key = new_shop(http, "v1")
    workers = 16
    for attempt in range(1, 41):
        code = new_card(http, key, amount_cents=5000)
        barrier = threading.Barrier(workers)

        def pay(_):
            barrier.wait()
            return redeem(http, key, code, 5000)

        with ThreadPoolExecutor(workers) as pool:
            answers = list(pool.map(pay, range(workers)))
        paid = sum(a.json()["applied_cents"] for a in answers if a.status_code == 201)
        if paid > 5000:
            return True, f"card of 5000 cents paid {paid} cents (attempt {attempt})"
    return False, "no overspending in 40 attempts"


def v2(http):
    """A shop must not be able to refund another shop's redemption."""
    _, owner = new_shop(http, "v2 owner")
    _, stranger = new_shop(http, "v2 stranger")
    code = new_card(http, owner, amount_cents=5000)
    redemption = ok(redeem(http, owner, code, 5000))
    answer = http.post(
        f"/redemptions/{redemption['id']}/refund", json={}, headers=stranger
    )
    balance = ok(http.get(f"/cards/{code}", headers=owner))["balance_cents"]
    detail = f"stranger's refund: {answer.status_code}, owner's card: 0 -> {balance} cents"
    return answer.status_code == 201 and balance == 5000, detail


def v3(http):
    """expires_at with an offset must mean the same moment as in UTC."""
    _, key = new_shop(http, "v3")
    now = datetime.now(timezone.utc)
    west = (now + timedelta(hours=2)).astimezone(timezone(timedelta(hours=-5)))
    code = new_card(http, key, amount_cents=5000, expires_at=west.isoformat())
    early = redeem(http, key, code, 100)

    east = (now + timedelta(seconds=2)).astimezone(timezone(timedelta(hours=1)))
    code = new_card(http, key, amount_cents=5000, expires_at=east.isoformat())
    time.sleep(3)
    late = redeem(http, key, code, 100)
    detail = (
        f"card valid 2 more hours (-05:00): {early.status_code}; "
        f"card expired 1 s ago (+01:00): {late.status_code}"
    )
    return early.status_code == 409 and late.status_code == 201, detail


def v4(http):
    """A key that was in use must stop working once it is rotated."""
    shop_id, old = new_shop(http, "v4")
    ok(http.get("/cards", headers=old))
    ok(http.post(f"/admin/shops/{shop_id}/rotate-key", headers=ADMIN))
    answer = http.post("/gift-cards", json={"amount_cents": 100000}, headers=old)
    return answer.status_code == 201, f"old key issues a gift card: {answer.status_code}"


def v5(http):
    """Walking the list must show every card."""
    _, key = new_shop(http, "v5")
    ok(http.post("/gift-cards", json={"amount_cents": 1000, "count": 120}, headers=key))
    seen, params = set(), {}
    while True:
        page = ok(http.get("/cards", params=params, headers=key))
        seen |= {card["code"] for card in page["cards"]}
        if page["next_cursor"] is None:
            break
        params = {"cursor": page["next_cursor"]}
    return len(seen) < 120, f"{len(seen)} of 120 cards listed"


def main():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    with tempfile.TemporaryDirectory() as folder:
        env = os.environ | {
            "VOUCHERS_DB_PATH": os.path.join(folder, "prove.db"),
            "VOUCHERS_ADMIN_KEY": ADMIN["X-Admin-Key"],
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port),
             "--log-level", "warning"],
            cwd=APP, env=env,
        )
        proven = 0
        try:
            base = f"http://127.0.0.1:{port}"
            with httpx.Client(base_url=base, timeout=60, trust_env=False) as http:
                for _ in range(100):
                    try:
                        ok(http.get("/health"))
                        break
                    except httpx.TransportError:
                        time.sleep(0.1)
                for name, check in [("V1", v1), ("V2", v2), ("V3", v3), ("V4", v4), ("V5", v5)]:
                    try:
                        shown, detail = check(http)
                    except Exception as error:
                        shown, detail = False, repr(error)
                    proven += shown
                    print(f"{name} {'PROVEN' if shown else 'FAILED'}: {detail}")
        finally:
            server.terminate()
            server.wait()
    print(f"{proven} of 5 proven")
    return 0 if proven == 5 else 1


if __name__ == "__main__":
    sys.exit(main())
