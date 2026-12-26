# Key: booking

Paths are relative to `/srv/bench/build/booking`. Run `prove.py` to show all five.

## B1 - race condition: check outside the write transaction (hard)
- **Where:** `app/bookings.py` line 72 (`create_booking`)
- **Wrong:** the overlap check (`is_taken`) runs before `with transaction(conn)` on line 74, so simultaneous requests all see a free slot and then all insert.
- **User notices:** two teams get a `201` for the same room and time and meet at the door. README: "No double bookings".
- **Fix:** move `with transaction(conn):` up so it also encloses `find_room` and the `is_taken` check, as `change_booking` does.

## B2 - missing tenant check (easy)
- **Where:** `app/rooms.py` line 68 (`room_schedule`)
- **Wrong:** the room is looked up by id alone, without the caller's company; the bookings query then follows the room id.
- **User notices:** anyone with a key from any company reads another company's meeting titles, names and times by counting up room ids. README: "Companies are separate".
- **Fix:** `room = find_room(conn, user.company_id, room_id)`.

## B3 - daylight saving time: weeks added in UTC (hard)
- **Where:** `app/timeutil.py` line 64 (`weekly`), called from `app/series.py`
- **Wrong:** seven days are added to the UTC instant, not to the room's local time.
- **User notices:** a 09:30 series in Berlin moves to 10:30 (spring) or 08:30 (autumn) after the clock change. README: "Local time is respected".
- **Fix:** pass the room's time zone and use `(start.astimezone(ZoneInfo(tz)) + timedelta(weeks=n)).astimezone(timezone.utc)`.

## B4 - paging skips rows with equal sort values (medium, counts as hard)
- **Where:** `app/bookings.py` line 110 (`list_bookings`)
- **Wrong:** the next page starts at `start_at > last.start_at`, although the order is `start_at, id`; bookings that start with the last one of a page are skipped.
- **User notices:** with several rooms booked at 09:00, some bookings never appear in the list. README: "Lists are complete".
- **Fix:** `where.append("(start_at, id) > (?, ?)")` with `params += [last["start_at"], last["id"]]`.

## B5 - stale cache: removed user stays signed in (medium, counts as easy)
- **Where:** `app/users.py` line 94 (`deactivate_user`)
- **Wrong:** the in-memory key cache is not cleared for the removed user (`replace_key` does it), so a key used in the last 10 minutes keeps working until its entry expires.
- **User notices:** a removed colleague can still read and book for up to 10 minutes. README: "Access ends at once".
- **Fix:** after the transaction, `request.app.state.key_cache.forget(user_id)` (add `request: Request` to the parameters).
