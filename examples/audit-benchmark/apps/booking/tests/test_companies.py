def test_other_companies_bookings_do_not_exist(client, acme, globex, at):
    booking = acme.book(at(2)).json()["id"]
    url = f"/bookings/{booking}"
    assert client.get(url, headers=globex.admin).status_code == 404
    assert client.patch(url, json={"title": "Hi"}, headers=globex.admin).status_code == 404
    assert client.post(f"{url}/cancel", headers=globex.admin).status_code == 404
    assert client.get("/bookings", headers=globex.admin).json()["bookings"] == []


def test_other_companies_rooms_do_not_exist(client, acme, globex, at):
    url = f"/rooms/{acme.room}"
    assert client.get(url, headers=globex.admin).status_code == 404
    assert client.delete(url, headers=globex.admin).status_code == 404
    assert globex.book(at(2), room_id=acme.room).status_code == 404
    assert [r["id"] for r in client.get("/rooms", headers=globex.admin).json()] == [globex.room]


def test_other_companies_users_do_not_exist(client, acme, globex):
    url = f"/users/{acme.member_id}"
    assert client.delete(url, headers=globex.admin).status_code == 404
    assert client.post(f"{url}/key", headers=globex.admin).status_code == 404
