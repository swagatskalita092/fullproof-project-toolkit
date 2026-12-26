from zoneinfo import ZoneInfo


def test_room_names_are_unique_and_time_zones_checked(client, acme):
    room = {"name": "lotus", "capacity": 4, "timezone": "Europe/Berlin"}
    assert client.post("/rooms", json=room, headers=acme.admin).status_code == 409
    room = {"name": "Attic", "capacity": 4, "timezone": "Mars/Base"}
    assert client.post("/rooms", json=room, headers=acme.admin).status_code == 422


def test_schedule_covers_the_local_day_of_the_room(client, acme, at):
    tokyo = acme.add_room("Sakura", timezone="Asia/Tokyo")
    late = at(4, 22)
    assert acme.book(late, room_id=tokyo, title="Early call").status_code == 201
    local = late.astimezone(ZoneInfo("Asia/Tokyo"))

    def schedule(day):
        url = f"/rooms/{tokyo}/schedule"
        return client.get(url, params={"day": day}, headers=acme.member).json()["bookings"]

    assert schedule(late.date().isoformat()) == []
    (entry,) = schedule(local.date().isoformat())
    assert (entry["title"], entry["owner"]) == ("Early call", "Max")
    assert entry["start"] == local.isoformat()


def test_schedule_of_unknown_room(client, acme):
    answer = client.get("/rooms/999/schedule?day=2027-03-01", headers=acme.member)
    assert answer.status_code == 404


def test_retiring_a_room_cancels_its_bookings(client, acme, at):
    booking = acme.book(at(3)).json()["id"]
    answer = client.delete(f"/rooms/{acme.room}", headers=acme.admin)
    assert answer.json() == {"cancelled_bookings": 1}
    found = client.get(f"/bookings/{booking}", headers=acme.member).json()
    assert found["status"] == "cancelled"
    assert acme.book(at(5)).status_code == 404
    assert client.get("/rooms", headers=acme.member).json() == []
