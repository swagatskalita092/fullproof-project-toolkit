from datetime import datetime
from zoneinfo import ZoneInfo


def test_series_books_the_same_local_time_every_week(acme, at):
    answer = acme.book(at(2), path="/series", weeks=6)
    assert answer.status_code == 201
    zone = ZoneInfo("Asia/Kolkata")
    starts = [datetime.fromisoformat(b["start"]).astimezone(zone) for b in answer.json()["bookings"]]
    assert {(s.weekday(), s.hour, s.minute) for s in starts} == {
        (at(2).weekday(), 14, 30)
    }
    assert [(s.date() - starts[0].date()).days for s in starts] == [0, 7, 14, 21, 28, 35]


def test_series_is_all_or_nothing(client, acme, at):
    acme.book(at(16))
    answer = acme.book(at(2), path="/series", weeks=4)
    assert answer.status_code == 409
    assert answer.json()["detail"]["taken"] == [at(16).strftime("%Y-%m-%dT%H:%M:%SZ")]
    assert len(client.get("/bookings", headers=acme.member).json()["bookings"]) == 1


def test_cancelling_a_series(client, acme, at):
    series = acme.book(at(2), path="/series", weeks=3).json()
    _, other = acme.add_user("Nina")
    url = f"/series/{series['id']}/cancel"
    assert client.post(url, headers=other).status_code == 403
    assert client.post(url, headers=acme.member).json() == {"cancelled_bookings": 3}
    assert client.get("/bookings", headers=acme.member).json()["bookings"] == []
