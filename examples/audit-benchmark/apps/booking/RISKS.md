# Risks

What could hurt users most, what the app does about it, and the test that checks it.

| # | Risk | What we do | Test |
|---|---|---|---|
| 1 | Two teams hold the same room at the same time | Every new or changed booking is checked against the confirmed ones | `test_overlapping_booking_is_refused`, `test_change_checks_the_new_slot` |
| 2 | One company sees or changes another company's data | Lookups go by company; foreign ids answer 404 | all of `test_companies.py` |
| 3 | A former employee or a leaked key still gets in | Removing a user or replacing a key makes the old key invalid | `test_removed_user_cannot_sign_in`, `test_replaced_key_stops_working` |
| 4 | A series is booked only partly | All weeks are checked and written in one transaction | `test_series_is_all_or_nothing` |
| 5 | Times are read in the wrong zone | Times without an offset are refused; stored in UTC; schedule uses the room's zone | `test_booking_rules`, `test_schedule_covers_the_local_day_of_the_room`, `test_series_books_the_same_local_time_every_week` |
| 6 | A member changes a colleague's booking | Only the owner or an admin may | `test_only_owner_or_admin_changes_a_booking`, `test_cancelling_a_series` |
| 7 | A company locks itself out | The last admin cannot be removed | `test_last_admin_stays` |
| 8 | A cancelled booking keeps blocking the room | Only confirmed bookings count | `test_cancelling_frees_the_slot` |
| 9 | People turn up at a room that is gone | Retiring a room cancels its upcoming bookings | `test_retiring_a_room_cancels_its_bookings` |
| 10 | Long lists are cut off without notice | Pages with a `next_after` marker | `test_paging_through_bookings` |

Accepted for now: no rate limit on sign-up, no email notifications, one server
process per database, backups are up to whoever runs the server.
