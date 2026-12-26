# Engineering journal

**1. Scope.** Teams, files with versions, share links. No folders, no previews, no e-mail. Uploads are
raw request bodies, which keeps streaming simple and avoids a form parser.

**2. Records.** SQLite with one short connection per transaction. Writes use `BEGIN IMMEDIATE`, so the
role check, the quota check and the change happen under one lock. The `files` row carries the current
version's digest and size, so listing needs no join.

**3. Contents.** Stored under their SHA-256, once per distinct content. An upload goes to `incoming/`
first and is moved into place inside the transaction that records it. Deleting removes the records
first and unused content afterwards.

**4. Access.** `find_file` and `require_role` are the only places that decide about roles. Outsiders
get 404 instead of 403, so ids reveal nothing.

**5. Links.** Random 256-bit tokens. Password, expiry and download limit are optional and can be
combined.

**6. Errors.** The default validation response repeats the input, which included passwords. Replaced it
with one that names only the field and the problem.

**7. Tests.** All tests go through the HTTP API with a fresh database and folder each. Limits are set
low in the fixtures so that the size and quota tests stay fast. Also tried by hand with `curl` against
uvicorn: upload, new version, link with password, restart.
