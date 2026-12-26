# Engineering journal

**1. Scope.** Companies, users, rooms, bookings, weekly series. No calendar sync
and no notifications. SQLite is enough for a few offices and keeps setup to one file.

**2. Data model.** Every table that belongs to a company carries `company_id`.
Instants are UTC text in one fixed format, so SQL can compare them directly. Rooms
have an IANA time zone. Users, rooms and bookings are never deleted, only marked.

**3. Transactions.** Connections are in autocommit mode and writes go through one
`transaction` helper that takes SQLite's write lock at the start.

**4. Keys.** Keys are random, shown once and stored as SHA-256 hashes. Each user has
one key and one role; two roles are enough for a small team.

**5. Series.** First version wrote week by week. Changed to check all weeks first
and report every taken week at once, which is more useful to the person booking.

**6. Lists.** Paging uses the last booking of the previous page rather than an
offset, so late pages cost the same as early ones.

**7. Testing.** Tests run against the full app through HTTP with a fresh database
file each. Dates are relative to today so the suite does not expire. `RISKS.md` lists
which test stands for which risk.
