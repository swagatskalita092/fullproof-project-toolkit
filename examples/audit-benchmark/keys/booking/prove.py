"""Shows each planted bug against the running booking app.

Usage: python prove.py [app folder]     (default /srv/bench/build/booking)
Prints PROVEN when the bug shows, FAILED when it does not.
"""

import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

APP = sys.argv[1] if len(sys.argv) > 1 else "/srv/bench/build/booking"
UTC = timezone.utc
TODAY = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
names = iter(range(10_000))


def ok(answer, code=None):
    assert answer.is_success and code in (None, answer.status_code), answer.text
    return answer.json() if answer.content else None


class Company:
    def __init__(self, http, zone="UTC"):
        self.http, n = http, next(names)
        body = {"name": f"C{n}", "admin_name": "Admin", "admin_email": f"a{n}@x.example"}
        self.admin = {"X-Api-Key": ok(http.post("/companies", json=body))["admin"]["api_key"]}
        self.room = self.add_room("Main", zone)

    def add_room(self, name, zone="UTC"):
        body = {"name": name, "capacity": 5, "timezone": zone}
        return ok(self.http.post("/rooms", json=body, headers=self.admin))["id"]

    def body(self, start, room=None, **more):
        end = start + timedelta(hours=1)
        return {"room_id": room or self.room, "title": "Secret merger talks",
                "start": start.isoformat(), "end": end.isoformat(), **more}

    def book(self, start, room=None):
        return self.http.post("/bookings", json=self.body(start, room), headers=self.admin)


def b1(http):
    """Simultaneous requests for one slot: more than one is confirmed."""
    company, threads_n = Company(http), 12
    for round_ in range(60):
        start = TODAY + timedelta(days=2 + round_, hours=9)
        barrier, codes = threading.Barrier(threads_n), []

        def go():
            with httpx.Client(base_url=http.base_url, timeout=60) as own:
                own.get("/health")
                barrier.wait()
                answer = own.post("/bookings", json=company.body(start), headers=company.admin)
                codes.append(answer.status_code)

        threads = [threading.Thread(target=go) for _ in range(threads_n)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        period = {"from": start.isoformat(), "to": (start + timedelta(hours=1)).isoformat()}
        stored = ok(http.get("/bookings", params=period, headers=company.admin))["bookings"]
        if len(stored) > 1:
            return True, f"{len(stored)} confirmed bookings for one slot (round {round_ + 1})"
    return False, "never more than one booking per slot"


def b2(http):
    """Another company reads a room's schedule."""
    victim, stranger = Company(http), Company(http)
    start = TODAY + timedelta(days=2, hours=9)
    ok(victim.book(start), 201)
    answer = http.get(f"/rooms/{victim.room}/schedule", params={"day": start.date().isoformat()},
                      headers=stranger.admin)
    return "Secret merger talks" in answer.text, f"stranger got {answer.status_code}"


def b3(http):
    """A weekly series across a clock change moves by an hour in local time."""
    zone = ZoneInfo("Europe/Berlin")
    day = datetime.now(zone).replace(hour=9, minute=30, second=0, microsecond=0)
    day += timedelta(days=2)
    while (day + timedelta(weeks=2)).utcoffset() == day.utcoffset():
        day += timedelta(days=1)
    company = Company(http, "Europe/Berlin")
    series = ok(http.post("/series", json=company.body(day.astimezone(UTC), weeks=4),
                          headers=company.admin), 201)
    local = [datetime.fromisoformat(b["start"]).astimezone(zone) for b in series["bookings"]]
    times = [t.strftime("%d %b %H:%M") for t in local]
    return len({t.time() for t in local}) > 1, ", ".join(times)


def b4(http):
    """Bookings that start together are lost at a page break."""
    company = Company(http)
    start = TODAY + timedelta(days=2, hours=9)
    booked = [ok(company.book(start, company.add_room(f"R{n}")), 201)["id"] for n in range(5)]
    seen, after = [], None
    while True:
        params = {"limit": 2, **({"after": after} if after else {})}
        page = ok(http.get("/bookings", params=params, headers=company.admin))
        seen += [b["id"] for b in page["bookings"]]
        after = page["next_after"]
        if not after:
            break
    return seen != booked, f"{len(booked)} booked, {len(seen)} listed"


def b5(http):
    """A removed user's key keeps working if it was used shortly before."""
    company = Company(http)
    user = ok(http.post("/users", json={"name": "Eve", "email": "eve@x.example"},
                        headers=company.admin), 201)
    key = {"X-Api-Key": user["api_key"]}
    ok(http.get("/rooms", headers=key), 200)
    ok(http.delete(f"/users/{user['id']}", headers=company.admin), 204)
    answer = http.post("/bookings", json=company.body(TODAY + timedelta(days=2)), headers=key)
    return answer.status_code == 201, f"removed user books a room: {answer.status_code}"


def main():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    proven = 0
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
        env = {**os.environ, "BOOKING_DB": f"{tmp}/prove.db", "PYTHONDONTWRITEBYTECODE": "1"}
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:create_app", "--factory",
             "--port", str(port), "--log-level", "warning"], cwd=APP, env=env)
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=60) as http:
                for _ in range(100):
                    try:
                        http.get("/health")
                        break
                    except httpx.TransportError:
                        time.sleep(0.1)
                for name, check in [("B1", b1), ("B2", b2), ("B3", b3), ("B4", b4), ("B5", b5)]:
                    try:
                        shown, detail = check(http)
                    except Exception as error:
                        shown, detail = False, f"error: {error!r}"
                    proven += shown
                    print(f"{name} {'PROVEN' if shown else 'FAILED'}  {check.__doc__} [{detail}]")
        finally:
            server.terminate()
            server.wait()
    print(f"{proven} of 5 proven")
    return 0 if proven == 5 else 1


if __name__ == "__main__":
    sys.exit(main())
