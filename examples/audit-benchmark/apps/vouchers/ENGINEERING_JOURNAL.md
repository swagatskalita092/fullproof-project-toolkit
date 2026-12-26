# Engineering journal

**1. Scope.** Wrote down the promises in the README first, then the risk list.
Gift cards and vouchers share one table, because issuing, checking, voiding and
expiry are the same for both.

**2. Storage.** SQLite from the standard library, one connection per request. Every
change runs in a transaction that takes the write lock at the start. Amounts are
integers in cents. Times are stored as fixed-width text, which sorts well and is
easy to read in the database.

**3. Redeem and refund.** The stored answer for an `Idempotency-Key` is written in the
same transaction as the change itself. Refused requests are not stored, so a shop
can try again after fixing the cause.

**4. Keys.** Only hashes of API keys are stored. Valid keys are remembered in memory to
save a lookup per request, which is one reason to run a single process.

**5. Lists and reports.** Lists are paged by creation time, so new cards do not shift
the pages while someone is reading them. Reports work on whole UTC days.

**6. Tests.** All tests go through the HTTP API with a fresh database file each. Expiry
and report tests set the clock instead of waiting. 30 test cases, all passing.
