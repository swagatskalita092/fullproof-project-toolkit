# Meeting room booking API

A small HTTP API that lets several companies manage and book their meeting
rooms. Each company signs up, adds its people and rooms, and books. FastAPI and
SQLite, no other services.

## Start it

```
pip install -r requirements.txt
BOOKING_DB=/var/lib/booking/booking.db uvicorn app.main:create_app --factory --port 8000
```

`BOOKING_DB` is the path of the SQLite file (default `booking.db` in the current
folder). The file and its tables are created on first start. Run one server
process per database. Interactive API docs are at `/docs`.

Tests: `python -m pytest`

## What it promises

- **No double bookings.** A room never has two confirmed bookings that overlap.
  Whoever comes second gets a `409`. Back-to-back bookings are fine.
- **Companies are separate.** Nobody sees or changes anything that belongs to
  another company; for them it does not exist (`404`).
- **Local time is respected.** A weekly series stays at the same local time in the
  room's time zone: a stand-up at 09:30 is at 09:30 every week of the year. A
  room's daily schedule covers the calendar day where the room is.
- **A series is all or nothing.** If one week is taken, no week is booked and the
  answer lists the taken weeks.
- **Lists are complete.** Paging through the bookings gives every booking exactly
  once, as long as nobody changes them meanwhile.
- **Access ends at once.** When an admin removes a user or replaces a key, the old
  key stops working immediately.

## Rules

- Send your key in the `X-Api-Key` header. It is shown once, when the user is
  created or the key is replaced. Only a hash is stored.
- Times need a UTC offset (`2027-03-01T09:00:00Z`) and are whole minutes.
  Answers are in UTC, except the daily schedule, which is in the room's time.
- A booking lasts 15 minutes to 8 hours, starts in the future and at most 366
  days ahead (for a series: the first week), and fits the room's capacity.
- Everyone in a company sees all its bookings. The owner of a booking or an admin
  can change or cancel it until it starts.
- Removing a user keeps their bookings; an admin can cancel them. A company
  always keeps at least one admin.
- Retiring a room cancels its bookings that have not started.

## Endpoints

| Call | Who | What |
|---|---|---|
| `POST /companies` | anyone | sign up: `name`, `admin_name`, `admin_email`; returns the admin's key |
| `GET /users` | admin | list users, removed ones included |
| `POST /users` | admin | add a user: `name`, `email`, `role` (`member` or `admin`) |
| `POST /users/{id}/key` | admin | replace a user's key |
| `DELETE /users/{id}` | admin | remove a user |
| `GET /rooms` | all | list rooms; `include_retired=true` for all |
| `POST /rooms` | admin | add a room: `name`, `capacity`, `timezone` (IANA name) |
| `GET /rooms/{id}` | all | one room |
| `GET /rooms/{id}/schedule` | all | bookings on one `day` (`YYYY-MM-DD`) |
| `DELETE /rooms/{id}` | admin | retire a room |
| `POST /bookings` | all | book: `room_id`, `title`, `start`, `end`, `attendees` |
| `GET /bookings` | all | list by start time; filters `room_id`, `from`, `to`, `mine`, `include_cancelled` |
| `GET /bookings/{id}` | all | one booking |
| `PATCH /bookings/{id}` | owner, admin | change room, title, time or attendees; fields left out stay |
| `POST /bookings/{id}/cancel` | owner, admin | cancel; cancelling twice is harmless |
| `POST /series` | all | like a booking, plus `weeks` (2 to 26) |
| `POST /series/{id}/cancel` | owner, admin | cancel the weeks that have not started |
| `GET /health` | anyone | is the server up |

Lists of bookings come in pages of `limit` (default 50, at most 200). If
`next_after` is not null, pass it as `after` to get the next page.
