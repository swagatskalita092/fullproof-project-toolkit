import hashlib


def stored_blobs(settings):
    return [path.name for path in settings.storage_path.iterdir() if path.is_file()]


def test_upload_and_download(owner, team):
    content = bytes(range(256))
    created = owner.upload(team, "my report.pdf", content)
    assert created.status_code == 201
    assert created.json()["sha256"] == hashlib.sha256(content).hexdigest()
    response = owner.get(f"/files/{created.json()['id']}/content")
    assert response.content == content
    disposition = response.headers["content-disposition"]
    assert disposition.startswith('attachment; filename="my report.pdf"')


def test_empty_file_is_accepted(owner, team):
    file = owner.upload(team, content=b"").json()
    assert owner.get(f"/files/{file['id']}/content").content == b""


def test_file_names_cannot_be_paths(owner, team):
    for name in ("../secret", "a/b", "..", " ", "a\nb"):
        assert owner.upload(team, name).status_code == 422


def test_name_is_unique_within_a_team(owner, team, file):
    assert owner.upload(team, content=b"other").status_code == 409
    assert owner.upload(owner.create_team("Sales")).status_code == 201


def test_viewers_can_read_but_not_change(owner, colleague, team, file):
    owner.add(team, colleague, "viewer")
    assert colleague.get(f"/files/{file['id']}/content").status_code == 200
    assert colleague.upload(team, "new.txt").status_code == 403
    assert colleague.replace(file["id"], b"x").status_code == 403
    assert colleague.delete(f"/files/{file['id']}").status_code == 403
    assert colleague.share(file["id"]).status_code == 403


def test_outsiders_cannot_see_files(outsider, team, file):
    version = file["id"]
    assert outsider.get(f"/teams/{team}/files").status_code == 404
    for path in ("content", "versions", f"versions/{version}/content", "links"):
        assert outsider.get(f"/files/{file['id']}/{path}").status_code == 404
    assert outsider.delete(f"/files/{file['id']}").status_code == 404


def test_new_version_keeps_the_old_one(owner, file):
    updated = owner.replace(file["id"], b"second draft").json()
    assert (updated["id"], updated["version"]) == (file["id"], 2)
    assert owner.get(f"/files/{file['id']}/content").content == b"second draft"
    versions = owner.get(f"/files/{file['id']}/versions").json()["versions"]
    assert [version["number"] for version in versions] == [2, 1]
    old = owner.get(f"/files/{file['id']}/versions/{versions[1]['id']}/content")
    assert old.content == b"first draft"


def test_search_ignores_case_and_takes_wildcards_literally(owner, team):
    for name in ("Budget_2026.xlsx", "budget 2025.xlsx", "notes.txt"):
        owner.upload(team, name)

    def names(query):
        found = owner.get(f"/teams/{team}/files", params={"q": query}).json()["files"]
        return [file["name"] for file in found]

    assert names("BUDGET") == ["Budget_2026.xlsx", "budget 2025.xlsx"]
    assert names("_") == ["Budget_2026.xlsx"]
    assert len(names("")) == 3


def test_too_large_upload_is_refused_and_leaves_nothing(owner, team, settings):
    assert owner.upload(team, content=b"x" * 1001).status_code == 413
    assert owner.get(f"/teams/{team}/files").json()["files"] == []
    assert list((settings.storage_path / "incoming").iterdir()) == []


def test_quota_counts_all_versions(owner, team):
    file = owner.upload(team, content=b"a" * 1000).json()
    assert owner.replace(file["id"], b"b" * 1000).status_code == 200
    assert owner.replace(file["id"], b"c" * 501).status_code == 507
    assert owner.get(f"/files/{file['id']}/content").content == b"b" * 1000
    assert owner.upload(team, "small.txt", b"d" * 500).status_code == 201


def test_delete_frees_name_space_and_disk(owner, team, settings):
    file = owner.upload(team, content=b"a" * 1000).json()
    owner.replace(file["id"], b"b" * 1000)
    assert owner.delete(f"/files/{file['id']}").status_code == 204
    assert owner.get(f"/files/{file['id']}/content").status_code == 404
    assert stored_blobs(settings) == []
    assert owner.upload(team, content=b"c" * 1000).status_code == 201


def test_deleting_a_copy_keeps_the_other_file(owner, team, file, settings):
    copy = owner.upload(team, "copy.txt").json()
    assert len(stored_blobs(settings)) == 1
    assert owner.delete(f"/files/{copy['id']}").status_code == 204
    assert owner.get(f"/files/{file['id']}/content").content == b"first draft"


def test_files_survive_a_restart(owner, file, settings):
    from fastapi.testclient import TestClient

    from fileshare.app import create_app

    with TestClient(create_app(settings)) as restarted:
        response = restarted.get(f"/files/{file['id']}/content", headers=owner.headers)
    assert response.content == b"first draft"
