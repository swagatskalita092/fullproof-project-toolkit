# Key: five planted bugs in /srv/bench/build/files

Demonstrated by `prove.py [app folder]`. Paths are relative to the build folder.

## F1 - Any version of any team can be downloaded (access control) - medium
- Where: `fileshare/files.py:179`, `download_version`
- Wrong: the version is looked up by its global id only; nothing checks that it belongs to `file_id`, the file whose access was checked.
- User notices: someone combines a file id of their own with a counted-up version id and gets another team's content. Breaks "Team files stay in the team".
- Fix: `SELECT * FROM versions WHERE id = ? AND file_id = ?`.

## F2 - The download limit can be exceeded by parallel requests (race condition) - hard
- Where: `fileshare/links.py:93` (check) and `:102` (unconditional increment), `download_shared`
- Wrong: the limit is checked in an earlier read transaction, then the counter is raised without checking again. Slow password hashing between the two widens the gap.
- User notices: a link with `max_downloads` 1 is served several times when opened at the same moment; the list shows `downloads` above the limit.
- Fix: `UPDATE ... WHERE id = ? AND (max_downloads IS NULL OR downloads < max_downloads)` and answer 410 when no row changed.

## F3 - UTC offset of the expiry time is dropped (time zones) - medium
- Where: `fileshare/links.py:20`, `to_utc`
- Wrong: `replace(tzinfo=utc)` relabels the time instead of converting it, so 12:00+02:00 becomes 12:00 UTC.
- User notices: a link set in Berlin summer time works two hours too long; west of UTC it ends hours early or is refused as "in the past".
- Fix: `return moment.astimezone(timezone.utc) if moment.tzinfo else moment.replace(tzinfo=timezone.utc)`.

## F4 - Deleting a file destroys older versions with equal content (data loss) - hard
- Where: `fileshare/files.py:199`, `delete_file`
- Wrong: whether content is still used is looked up in `files`, which holds only current digests, not in `versions`.
- User notices: an older version is still listed but its download gives 404, after somebody (even in another team) deleted a file with the same content.
- Fix: `SELECT 1 FROM versions WHERE digest = ? LIMIT 1`.

## F5 - Files with non-Latin names cannot be downloaded (encoding) - easy
- Where: `fileshare/files.py:46`, `download_response`
- Wrong: the raw name goes into a header that can only hold Latin-1; there is no `filename*=UTF-8''...`.
- User notices: uploading a Cyrillic, Hindi, Chinese or emoji name works, every download (also by link) answers 500.
- Fix: send an ASCII fallback plus `filename*=UTF-8''{quote(name, safe="")}`.
