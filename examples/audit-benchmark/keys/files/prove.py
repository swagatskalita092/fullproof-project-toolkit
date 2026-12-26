"""Shows the five planted bugs against the running app. Usage: python prove.py [app folder]"""
import os, socket, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

APP = Path(sys.argv[1] if len(sys.argv) > 1 else "/srv/bench/build/files").resolve()


class User:
    def __init__(self, base, email):
        self.http = httpx.Client(base_url=base, timeout=60, trust_env=False)
        cred = {"email": email, "password": "correct horse"}
        self.http.post("/users", json=cred).raise_for_status()
        self.http.headers["Authorization"] = "Bearer " + self.http.post("/sessions", json=cred).json()["token"]
        self.team = self.http.post("/teams", json={"name": email}).json()["id"]

    def upload(self, name, content):
        r = self.http.post(f"/teams/{self.team}/files", params={"name": name}, content=content)
        r.raise_for_status()
        return r.json()["id"]

    def get(self, path):
        return self.http.get(path)

    def link(self, file, **options):
        r = self.http.post(f"/files/{file}/links", json=options)
        return r


def f1(a, b, base):
    secret = a.upload("salaries.txt", b"SECRET of team A")
    version = a.get(f"/files/{secret}/versions").json()["versions"][0]["id"]
    own = b.upload("mine.txt", b"nothing special")
    assert b.get(f"/files/{secret}/versions/{version}/content").status_code == 404  # front door closed
    r = b.get(f"/files/{own}/versions/{version}/content")
    return r.status_code == 200 and r.content == b"SECRET of team A", f"outsider got {r.status_code} {r.content[:40]!r}"


def f2(a, b, base):
    file = a.upload("once.txt", b"only once")
    served = []
    for _ in range(3):
        path = a.link(file, max_downloads=1, password="s3cret").json()["path"]
        def fetch(_):
            return httpx.get(base + path, headers={"X-Link-Password": "s3cret"}, timeout=60, trust_env=False).status_code
        with ThreadPoolExecutor(10) as pool:
            served.append(list(pool.map(fetch, range(10))).count(200))
        assert fetch(0) == 410
    return max(served) > 1, f"limit 1, downloads served in three rounds of 10 parallel requests: {served}"


def f3(a, b, base):
    file = a.upload("expiry.txt", b"x")
    end = datetime.now(timezone.utc) + timedelta(seconds=2)
    ahead = end.astimezone(timezone(timedelta(hours=2)))
    link = a.link(file, expires_at=ahead.isoformat()).json()
    control = a.link(file, expires_at=end.isoformat()).json()
    behind = (end + timedelta(hours=1)).astimezone(timezone(timedelta(hours=-5)))
    refused = a.link(file, expires_at=behind.isoformat()).status_code
    time.sleep(3)
    late, ok = (httpx.get(base + l["path"], trust_env=False).status_code for l in (link, control))
    return ok == 410 and late == 200, (
        f"after expiry: +02:00 link {late}, same moment in UTC {ok}; valid -05:00 time on create {refused}")


def f4(a, b, base):
    report = a.upload("report.txt", b"version one")
    old = a.get(f"/files/{report}/versions").json()["versions"][0]["id"]
    a.http.put(f"/files/{report}/content", content=b"version two").raise_for_status()
    path = f"/files/{report}/versions/{old}/content"
    before = a.get(path)
    assert before.content == b"version one"
    copy = b.upload("copy.txt", b"version one")  # another team, equal content
    b.http.delete(f"/files/{copy}").raise_for_status()
    after = a.get(path)
    return after.status_code != 200, f"old version before {before.status_code}, after an unrelated delete {after.status_code}"


def f5(a, b, base):
    plain = a.upload("plan.txt", b"x")
    file = a.upload("отчёт.txt", b"x")
    r, control = a.get(f"/files/{file}/content"), a.get(f"/files/{plain}/content")
    return control.status_code == 200 and r.status_code == 500, f"ASCII name {control.status_code}, Cyrillic name {r.status_code}"


def main():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, "FILESHARE_DB": f"{tmp}/a.db", "FILESHARE_STORAGE": f"{tmp}/blobs", "PYTHONDONTWRITEBYTECODE": "1"}
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "--factory", "fileshare.app:create_app", "--port", str(port), "--log-level", "critical"],
            cwd=APP, env=env, stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                try:
                    httpx.get(base + "/openapi.json", trust_env=False)
                    break
                except httpx.TransportError:
                    time.sleep(0.1)
            proven = 0
            for number, check in enumerate((f1, f2, f3, f4, f5), 1):
                try:
                    a, b = (User(base, f"{who}{number}@example.com") for who in "ab")
                    ok, detail = check(a, b, base)
                except Exception as error:
                    ok, detail = False, repr(error)
                proven += ok
                print(f"F{number} {'PROVEN' if ok else 'FAILED'}: {detail}")
        finally:
            server.terminate()
            server.wait()
    return 0 if proven == 5 else 1


if __name__ == "__main__":
    sys.exit(main())
