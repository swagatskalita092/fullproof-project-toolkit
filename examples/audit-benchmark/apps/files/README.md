# Team file sharing

A small HTTP service where teams keep files, update them without losing older versions, and share
them with people outside the team through links. It uses SQLite for its records and a local folder
for file contents. No other services are needed.

## Start

```
pip install -r requirements.txt
export FILESHARE_DB=/var/lib/fileshare/fileshare.db
export FILESHARE_STORAGE=/var/lib/fileshare/blobs
uvicorn --factory fileshare.app:create_app --port 8000
```

| Variable | Meaning | Default |
| --- | --- | --- |
| `FILESHARE_DB` | path of the SQLite database | `data/fileshare.db` |
| `FILESHARE_STORAGE` | folder for file contents | `data/blobs` |
| `FILESHARE_MAX_UPLOAD_BYTES` | largest accepted file | 100 MiB |
| `FILESHARE_TEAM_QUOTA_BYTES` | space per team | 1 GiB |

Both paths are created when missing. Interactive API docs are at `/docs`. Run the tests with
`python -m pytest`.

## Use

Send `Authorization: Bearer <token>` with every request except registration, login and share links.
Uploads are the raw request body, not a form.

| Request | What it does | Who |
| --- | --- | --- |
| `POST /users` | register with `email`, `password` | anyone |
| `POST /sessions` | log in, returns `token` | anyone |
| `DELETE /sessions/current` | log out | user |
| `POST /teams`, `GET /teams` | create a team, list your teams | user |
| `GET /teams/{id}/members` | list members | viewer |
| `POST /teams/{id}/members` | add a registered user: `email`, `role` | owner |
| `DELETE /teams/{id}/members/{user}` | remove a member, or leave | owner, or yourself |
| `POST /teams/{id}/files?name=plan.txt` | upload a new file | editor |
| `GET /teams/{id}/files?q=plan` | list files, or search by name | viewer |
| `GET /files/{id}/content` | download the current version | viewer |
| `PUT /files/{id}/content` | upload a new version | editor |
| `GET /files/{id}/versions` | list versions | viewer |
| `GET /files/{id}/versions/{version id}/content` | download one version | viewer |
| `DELETE /files/{id}` | delete the file with its versions and links | editor |
| `POST /files/{id}/links` | create a link: `expires_at`, `password`, `max_downloads`, all optional | editor |
| `GET /files/{id}/links`, `DELETE /files/{id}/links/{link}` | list links, revoke one | editor |
| `GET /s/{token}` | download through a link; password in `X-Link-Password` | anyone with the link |

Example:

```
curl -H "Authorization: Bearer $TOKEN" --data-binary @plan.txt \
  "http://localhost:8000/teams/1/files?name=plan.txt"
```

## What you can rely on

- **Team files stay in the team.** Only members can see or download a team's files. For everybody
  else they do not exist (404). The only way out is a share link. Removing a member takes effect at
  once.
- **Roles.** Viewers read, editors also upload, delete and share, owners also manage members. A team
  always has at least one owner.
- **Every version is kept** and can be downloaded until the file itself is deleted. Deleting is
  permanent and affects only that file.
- **Names.** Files keep the name they were given, in any language, and downloads carry that name. A
  name is unique within a team and cannot contain slashes or control characters.
- **Links end when you say.** A link stops working at `expires_at` (ISO 8601, with any UTC offset;
  without an offset the time is read as UTC), after `max_downloads` downloads, when it is revoked, or
  when the file is deleted. Links belong to the file, so they outlive the membership of the person who
  created them. A link always gives the current version.
- **Limits.** A file over the size limit is refused with 413. All versions count towards the team's
  space, also when their content is equal; an upload that does not fit is refused with 507 and
  changes nothing.
- **Passwords** are stored only as salted hashes. Link passwords have 4 to 200 printable ASCII
  characters without spaces.
