# Risks

What could hurt a shop or its customers, how the service deals with it, and the
test that covers it.

| # | Risk | What we do | Test |
|---|---|---|---|
| 1 | A card pays out more than its balance | Status and balance are checked for every redemption; the database also refuses negative balances | `test_card_cannot_be_spent_beyond_its_balance` |
| 2 | A voucher is used too often | Uses are counted down and checked | `test_voucher_stops_after_its_last_use` |
| 3 | A shop retries after a timeout and the customer is charged twice | The answer is stored under the `Idempotency-Key`, in the same transaction as the redemption | `test_repeated_redeem_is_charged_once` |
| 4 | A retried refund is paid twice | Same as 3 | `test_repeated_refund_is_paid_once` |
| 5 | Partial refunds add up to more than was redeemed | The refunded total is kept on the redemption and checked | `test_partial_refunds_stop_at_the_redeemed_amount` |
| 6 | One shop reaches another shop's records | Records are looked up together with the id of the shop | `test_shops_cannot_reach_each_others_records` |
| 7 | A leaked API key stays usable | Keys can be rotated, shops can be deactivated, and only key hashes are stored | `test_rotated_key_replaces_the_old_one`, `test_deactivated_shop_is_locked_out` |
| 8 | An expired or voided card is accepted | Status is checked on redemption | `test_card_stops_working_when_it_expires`, `test_voided_card_cannot_be_used` |
| 9 | Codes can be guessed | 16 characters from a secure random source, about 79 bits | `test_batch_issues_distinct_codes` |
| 10 | Rounding errors in discounts | Whole cents and integer arithmetic only | `test_voucher_discount_rounds_half_a_cent_up` |
| 11 | Reports miss the edges of a period | Whole UTC days are compared, first and last day included | `test_summary_includes_the_first_and_the_last_day` |
| 12 | Data is lost on restart | Everything is committed to the SQLite file before the answer is sent | `test_data_survives_a_restart` |

## Accepted

- One SQLite file and one server process. Enough for a small group of shops, not
  for high traffic.
- No rate limit in the app. Put it behind a proxy that has one.
- Stored idempotency answers are never deleted.
- Backups are the operator's job.
