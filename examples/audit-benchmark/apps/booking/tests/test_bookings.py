from datetime import timedelta

import pytest


def listed(client, headers, **params):
    answer = client.get("/bookings", params=params, headers=headers)
    assert answer.status_code == 200
    return [b["id"] for b in answer.json()["bookings"]]


def test_book_and_read_back(client, acme, at):
    created = acme.book(at(2), attendees=5)
    assert created.status_code == 201
    booking = created.json()
    assert booking["status"] == "confirmed"
    assert booking["start"] == at(2).strftime("%Y-%m-%dT%H:%M:%SZ")
    assert client.get(f"/bookings/{booking['id']}", headers=acme.admin).json() == booking


@pytest.mark.parametrize("offset, minutes", [(0, 60), (-30, 60), (30, 60), (15, 15), (-30, 120)])
def test_overlapping_booking_is_refused(acme, at, offset, minutes):
    assert acme.book(at(2)).status_code == 201
    assert acme.book(at(2, 9, offset), minutes=minutes).status_code == 409


def test_back_to_back_bookings_are_allowed(acme, at):
    assert acme.book(at(2, 9)).status_code == 201
    assert acme.book(at(2, 10)).status_code == 201
    assert acme.book(at(2, 8)).status_code == 201


def test_booking_rules(acme, at):
    assert acme.book(at(-1)).status_code == 422
    assert acme.book(at(400)).status_code == 422
    assert acme.book(at(2), minutes=10).status_code == 422
    assert acme.book(at(2), minutes=8 * 60 + 1).status_code == 422
    assert acme.book(at(2), minutes=-60).status_code == 422
    assert acme.book(at(2), attendees=9).status_code == 422
    assert acme.book(at(2).replace(tzinfo=None)).status_code == 422


def test_cancelling_frees_the_slot(client, acme, at):
    booking = acme.book(at(2)).json()["id"]
    for _ in range(2):
        answer = client.post(f"/bookings/{booking}/cancel", headers=acme.member)
        assert answer.json()["status"] == "cancelled"
    assert acme.book(at(2)).status_code == 201


def test_only_owner_or_admin_changes_a_booking(client, acme, at):
    booking = acme.book(at(2)).json()["id"]
    _, other = acme.add_user("Nina")
    url = f"/bookings/{booking}"
    assert client.patch(url, json={"title": "Mine"}, headers=other).status_code == 403
    assert client.post(f"{url}/cancel", headers=other).status_code == 403
    assert client.patch(url, json={"title": "Review"}, headers=acme.admin).status_code == 200


def test_change_checks_the_new_slot(client, acme, at):
    first = acme.book(at(2, 9)).json()["id"]
    acme.book(at(2, 11))

    def move(start, minutes=60, **fields):
        end = start + timedelta(minutes=minutes)
        body = {"start": start.isoformat(), "end": end.isoformat(), **fields}
        return client.patch(f"/bookings/{first}", json=body, headers=acme.member)

    assert move(at(2, 9, 30)).status_code == 200
    assert move(at(2, 10, 30)).status_code == 409
    assert move(at(2, 9), minutes=5).status_code == 422
    assert move(at(2, 9), attendees=50).status_code == 422
    found = client.get(f"/bookings/{first}", headers=acme.member).json()
    assert found["start"] == at(2, 9, 30).strftime("%Y-%m-%dT%H:%M:%SZ")


def test_list_filters(client, acme, at):
    hall = acme.add_room("Hall")
    a = acme.book(at(2)).json()["id"]
    b = acme.book(at(3), room_id=hall).json()["id"]
    c = acme.book(at(4), headers=acme.admin).json()["id"]
    client.post(f"/bookings/{c}/cancel", headers=acme.admin)
    assert listed(client, acme.member) == [a, b]
    assert listed(client, acme.member, room_id=hall) == [b]
    assert listed(client, acme.member, include_cancelled=True) == [a, b, c]
    assert listed(client, acme.admin, mine=True, include_cancelled=True) == [c]
    period = {"from": at(2, 9, 30).isoformat(), "to": at(3).isoformat()}
    assert listed(client, acme.member, **period) == [a]


def test_paging_through_bookings(client, acme, at):
    ids = [acme.book(at(2 + n)).json()["id"] for n in range(5)]
    seen, after, pages = [], None, 0
    while pages == 0 or after:
        params = {"limit": 2, **({"after": after} if after else {})}
        page = client.get("/bookings", params=params, headers=acme.member).json()
        seen += [b["id"] for b in page["bookings"]]
        after, pages = page["next_after"], pages + 1
    assert (seen, pages) == (ids, 3)
