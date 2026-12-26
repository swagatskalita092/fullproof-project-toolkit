# Key: planted bugs in /srv/bench/build/vouchers

Show them with `/srv/audit/venv/bin/python /srv/bench/keys/vouchers/prove.py [app folder]`.
All five fixes were applied to a copy: every check then printed FAILED and all tests passed.

## V1 – Concurrent redemptions overspend a card (race condition) – HARD
- **Where:** `app/redemptions.py:26` (`card = cards.find(...)` in `redeem`)
- **Wrong:** The card is read before the write transaction starts. The status check and the new balance (or `uses_left`) use this old copy, so requests waiting for the lock all see the full balance. A void or refund in between is also ignored or overwritten.
- **User notices:** Two checkouts at the same moment both get the full 50 EUR of one 50 EUR card; single-use vouchers work more than once.
- **Fix:** Move line 26 to the first line inside `with write_transaction(conn):`.

## V2 – Any shop can refund another shop's redemption (missing ownership check) – EASY
- **Where:** `app/redemptions.py:108` (query in `refund`)
- **Wrong:** The query filters by redemption id only, not by shop. Ids are sequential and easy to guess. `get` just above it does check the shop.
- **User notices:** Refunds the shop never made; its customers' cards are full again after being spent.
- **Fix:** Add `AND c.shop_id = ?` to the query and `shop_id` to its parameters.

## V3 – UTC offset of `expires_at` is dropped (time zone) – HARD
- **Where:** `app/clock.py:12` (`to_text`)
- **Wrong:** The local wall-clock time is written with a `Z`, without converting to UTC. Tests only use UTC times.
- **User notices:** With `+01:00` a card works one hour too long; with `-05:00` it expires five hours early. The answer shows the wrong `expires_at`.
- **Fix:** `return moment.astimezone(timezone.utc).strftime(...)`.

## V4 – A rotated API key keeps working (stale cache) – MEDIUM
- **Where:** `app/shops.py:51-60` (`rotate_key`; missing call before the return on line 60)
- **Wrong:** Valid keys are cached in memory. `deactivate` clears the shop's entries, `rotate_key` does not. A key used since the server started works until restart. The test rotates a key that was never used.
- **User notices:** After rotating a leaked key, the old key can still issue and redeem cards.
- **Fix:** Call `self._forget(shop_id)` after the transaction in `rotate_key`, still holding the lock.

## V5 – The card list skips cards at page borders (pagination) – MEDIUM
- **Where:** `app/cards.py:94` (and the cursor made on line 102)
- **Wrong:** The cursor is only `created_at`, compared with `<`. All cards of a batch share one `created_at`, so the rest of a batch cut by a page border is never shown. The test issues cards one by one.
- **User notices:** After a batch of 120 cards, the list ends after 50.
- **Fix:** Put `created_at` and `id` in the cursor and filter with `(created_at, id) < (?, ?)`.
