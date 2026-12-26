# Vouchers and gift cards

A small HTTP service that online shops use to issue gift cards and discount
vouchers, apply them to orders, refund them, and report on them. One
installation serves many shops. Data is kept in a single SQLite file.

- A **gift card** holds money. It pays as much of an order as its balance allows.
- A **voucher** takes a percentage off an order and can be used a fixed number of times.

All amounts are whole cents in one currency.

## What it promises

- **A card is never overspent.** The amounts taken from a gift card never add up to
  more than its balance, and a voucher is never used more often than allowed.
- **Retries are safe.** Send an `Idempotency-Key` header with a redeem or refund. The
  same request with the same key is carried out once and gets the first answer again.
  Using the key for a different request gives 409. Refused requests are not
  remembered, so they can be tried again.
- **Refunds never exceed what was redeemed.** A redemption can be refunded in parts.
  Gift card money goes back on the card. A voucher gets its use back once the
  whole discount is refunded. A refund does not extend an expiry date.
- **Shops are separate.** A shop can neither see nor change the cards and redemptions
  of another shop. They answer 404, as if they did not exist.
- **Keys can be replaced.** Rotating a shop's key gives a new key, and the old one stops
  working at once. Deactivating a shop locks it out at once and for good.
- **Cards expire on time.** `expires_at` is an ISO 8601 time with any UTC offset, for
  example `2027-01-01T00:00:00+01:00`. The card works until that moment and not after.
  Times in answers are in UTC.
- **Lists are complete.** `GET /cards` returns the newest cards first. Following
  `next_cursor` until it is `null` shows every card once.
- **Batches are all or nothing.** A batch of gift cards is issued completely or not at all.
- **Discounts are rounded to the cent**, with half a cent rounded up.

## Start it

    pip install -r requirements.txt
    export VOUCHERS_ADMIN_KEY=choose-a-long-secret
    export VOUCHERS_DB_PATH=/var/lib/vouchers/vouchers.db
    uvicorn app.main:app --port 8000

| Variable | Meaning |
|---|---|
| `VOUCHERS_ADMIN_KEY` | Secret for the `/admin` routes. Required. |
| `VOUCHERS_DB_PATH` | Path of the database file. Default: `vouchers.db` in the current folder. The file is created if missing; its folder must exist. |

Run one server process (the default). It handles requests in parallel threads.
Interactive API docs are at `/docs`. Run the tests with `python -m pytest`.

## Routes

Admin routes need the header `X-Admin-Key`, shop routes need `X-Api-Key`.

| Route | Body or query | Purpose |
|---|---|---|
| `POST /admin/shops` | `name` | Create a shop. The answer holds its API key, shown only once. |
| `POST /admin/shops/{id}/rotate-key` | | Replace the shop's API key |
| `POST /admin/shops/{id}/deactivate` | | Lock the shop out |
| `POST /gift-cards` | `amount_cents`, `count` (1 to 500, default 1), `expires_at` (optional) | Issue gift cards |
| `POST /vouchers` | `percent`, `max_uses` (default 1), `expires_at` (optional) | Issue a voucher |
| `GET /cards` | `limit` (1 to 100, default 50), `cursor` | List cards |
| `GET /cards/{code}` | | Check a card |
| `POST /cards/{code}/void` | | Block a card for good |
| `POST /cards/{code}/redeem` | `order_ref`, `order_total_cents` | Apply a card to an order |
| `GET /redemptions/{id}` | | Look up a redemption |
| `POST /redemptions/{id}/refund` | `amount_cents` (optional; default: all that is left). Send `{}` for a full refund. | Refund a redemption |
| `GET /reports/summary` | `from`, `to` | Gift cards issued and cards redeemed on these UTC days, both included. Refunds count on the day of the redemption. |
| `GET /reports/outstanding` | | Gift card money that can still be spent |
| `GET /health` | | Health check |

Codes can be typed in upper or lower case, with or without dashes. A card is
`active`, `used_up`, `expired` or `voided`.

Errors are JSON with a `detail` field: 401 for a wrong key, 404 for unknown
records, 409 if the current state does not allow the request, 422 for bad input.
