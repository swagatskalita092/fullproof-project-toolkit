# Risks

What could hurt users most, and the test that covers it.

| # | Risk | What we do | Test |
| --- | --- | --- | --- |
| 1 | Someone outside a team reads its files | every file route checks membership first; others get 404 | `test_outsiders_cannot_see_files` |
| 2 | A removed member keeps access | roles are read from the database on every request | `test_removed_member_loses_access_at_once` |
| 3 | A viewer changes or shares files | each route names the role it needs | `test_viewers_can_read_but_not_change`, `test_only_owners_manage_members` |
| 4 | A team is left without an owner | the last owner cannot leave or be removed | `test_last_owner_cannot_leave` |
| 5 | An update destroys earlier work | each upload is a new version | `test_new_version_keeps_the_old_one` |
| 6 | Deleting a file damages another with equal content | content is removed only when unused | `test_deleting_a_copy_keeps_the_other_file` |
| 7 | A link works longer than intended | expiry, download limit and revocation are checked on each download | `test_link_expires`, `test_link_stops_at_its_download_limit`, `test_revoked_link_stops_working` |
| 8 | A link password can be skipped | the password is checked before the file is opened | `test_link_password` |
| 9 | A file name reaches outside the storage folder | contents are stored under their SHA-256, names only in the database | `test_file_names_cannot_be_paths` |
| 10 | Uploads fill the disk | size limit while receiving, quota per team, rejected uploads are removed | `test_too_large_upload_is_refused_and_leaves_nothing`, `test_quota_counts_all_versions` |
| 11 | Data is lost on restart | nothing is kept in memory only | `test_files_survive_a_restart` |

## Accepted for now

- There is no rate limit on login or link passwords. Put the service behind a proxy that has one.
- The service speaks plain HTTP; TLS is the job of the proxy.
- Login tokens stay valid until logout.
- Files are not scanned for malware. Downloads are always sent as attachments.
- A crash in the middle of an upload can leave a file in `incoming/`, and a crash in the middle of a
  deletion can leave unused content. Both cost space, nothing else.
