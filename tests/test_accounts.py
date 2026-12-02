"""Accounts (TEXTANON_AUTH=accounts): sign up, sign in, each person sees only their files,
providers (an existing company sign-in), review rounds."""

import types

import pytest
from fastapi.testclient import TestClient

from textanon import accounts, jobs, server

H = {"X-Requested-With": "textanon"}


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(accounts, "ENABLED", True)
    monkeypatch.setattr(accounts, "SIGNUP", True)
    monkeypatch.setattr(accounts, "DOMAINS", set())
    monkeypatch.setattr(accounts, "ADMINS", {"boss@example.com"})
    monkeypatch.setattr(accounts, "DATA", tmp_path / "data")
    monkeypatch.setattr(accounts, "_db", None)
    monkeypatch.setattr(accounts, "_fails", {})
    monkeypatch.setattr(accounts, "PROVIDERS", [])
    monkeypatch.setattr(jobs, "ROOT", tmp_path / "jobs")
    yield lambda: TestClient(server.app)


def signup(c, name, email, pw="long-enough-1"):
    return c.post("/api/auth/signup", headers=H, json={"name": name, "email": email, "password": pw})


def test_sign_up_once_then_sign_in(app):
    c = app()
    assert c.get("/api/jobs").status_code == 401
    assert c.get("/api/auth/me").status_code == 401
    r = signup(c, "Laura Chen", "Laura@Example.com")
    assert r.status_code == 200 and r.json()["user"]["email"] == "laura@example.com"
    assert c.get("/api/auth/me").json()["user"]["name"] == "Laura Chen"
    assert c.get("/api/jobs").json() == []
    assert signup(c, "Again", "laura@example.com").json()["detail"] == "email_taken"
    c.post("/api/auth/logout", headers=H)
    assert c.get("/api/jobs").status_code == 401
    bad = c.post("/api/auth/login", headers=H, json={"email": "laura@example.com", "password": "nope-nope-1"})
    assert bad.status_code == 401 and bad.json()["detail"] == "bad_credentials"
    ok = c.post("/api/auth/login", headers=H, json={"email": "LAURA@example.com", "password": "long-enough-1"})
    assert ok.status_code == 200 and c.get("/api/jobs").status_code == 200


def test_rules(app, monkeypatch):
    c = app()
    assert signup(c, "X", "x@example.com", "short").json()["detail"] == "weak_password"
    assert signup(c, "X", "x@example.com", "x-is-in-it-123").json()["detail"] == "weak_password"
    assert signup(c, "", "x@example.com").json()["detail"] == "name_required"
    assert signup(c, "X", "not-an-email").json()["detail"] == "bad_email"
    monkeypatch.setattr(accounts, "DOMAINS", {"acme.com"})
    assert signup(c, "X", "x@example.com").json()["detail"] == "email_domain"
    # a state change without the app's header is refused (another site cannot set it)
    assert c.post("/api/auth/signup", json={"name": "X", "email": "x@acme.com", "password": "long-enough-1"}).status_code == 403
    assert signup(c, "X", "x@acme.com").status_code == 200
    assert c.post("/api/jobs", files={"file": ("a.txt", b"hi")}).status_code == 403
    for _ in range(accounts.MAX_FAILS):
        c.post("/api/auth/login", headers=H, json={"email": "x@acme.com", "password": "wrong-wrong-1"})
    assert c.post("/api/auth/login", headers=H, json={"email": "x@acme.com", "password": "long-enough-1"}).status_code == 423


def test_each_person_sees_only_their_files(app):
    a, b, boss = app(), app(), app()
    ua = signup(a, "A", "a@example.com").json()["user"]
    signup(b, "B", "b@example.com")
    signup(boss, "Boss", "boss@example.com")
    mine = jobs.create("a.txt", b"x", "A", accounts.owner_key(ua), start=False)
    shared = jobs.create("set.txt", b"x", "", "@admins", "Round 1", start=False)
    assert [j["id"] for j in a.get("/api/jobs").json()] == [mine]
    assert a.get(f"/api/jobs/{mine}").status_code == 200
    assert b.get(f"/api/jobs/{mine}").status_code == 404           # not even told it exists
    assert b.delete(f"/api/jobs/{mine}", headers=H).status_code == 404
    assert b.get(f"/api/jobs/{shared}").status_code == 404
    assert boss.get("/api/auth/me").json()["user"]["admin"]
    assert [j["id"] for j in boss.get("/api/jobs").json()] == [shared]
    # a reviewer's verdict, the round's summary and its spreadsheet
    assert boss.patch(f"/api/jobs/{shared}/review", headers=H, json={"verdict": "missed", "note": "p.2"}).json()["review"]["by"] == "Boss"
    assert boss.patch(f"/api/jobs/{shared}/review", headers=H, json={"verdict": "maybe"}).status_code == 400
    s = boss.get("/api/sets").json()
    assert s == [{"name": "Round 1", "files": 1, "done": 0, "error": 0, "ok": 0, "missed": 1, "over": 0, "unchecked": 0}]
    csv = boss.get("/api/sets/Round 1/results.csv").text
    assert "set.txt" in csv and "missed" in csv
    assert b.get("/api/sets").json() == [] and b.get("/api/sets/Round 1/results.csv").status_code == 404


def test_signed_in_elsewhere_means_signed_in_here(app, monkeypatch):
    calls = []

    def from_request(request):
        calls.append(1)
        return {"id": "7", "email": "kim@corp.example", "name": "Kim", "admin": True} \
            if request.cookies.get("corp") == "ok" else None

    def login(name, pw):
        return {"id": "8", "email": "lee@corp.example", "name": "Lee"} if (name, pw) == ("lee", "pw") else None

    corp = types.SimpleNamespace(PROVIDER={"id": "corp", "name": "Corp portal"}, from_request=from_request, login=login)
    monkeypatch.setattr(accounts, "PROVIDERS", [corp])
    c = app()
    assert c.get("/api/auth/config").json()["providers"][0]["name"] == "Corp portal"
    c.cookies.set("corp", "ok")
    me = c.get("/api/auth/me").json()["user"]
    assert me["name"] == "Kim" and me["source"] == "corp" and me["admin"]
    n = len(calls)
    assert c.get("/api/jobs").status_code == 200 and len(calls) == n    # own session from now on
    c.post("/api/auth/logout", headers=H)                               # out means out, even while
    assert c.get("/api/auth/me").status_code == 401                     # still signed in there
    d = app()
    assert d.post("/api/auth/login", headers=H, json={"provider": "corp", "email": "lee", "password": "x"}).status_code == 401
    r = d.post("/api/auth/login", headers=H, json={"provider": "corp", "email": "lee", "password": "pw"})
    assert r.status_code == 200 and r.json()["user"]["name"] == "Lee"
    # a local account with the same e-mail is a different account
    assert signup(app(), "Fake Kim", "kim@corp.example").json()["user"]["id"] != me["id"]


def test_off_by_default_changes_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(accounts, "ENABLED", False)
    monkeypatch.setattr(jobs, "ROOT", tmp_path / "jobs")
    c = TestClient(server.app)
    assert c.get("/api/auth/me").json() == {"enabled": False, "user": None}
    jid = jobs.create("a.txt", b"x", start=False)
    assert c.get("/api/jobs").json()[0]["id"] == jid and c.get(f"/api/jobs/{jid}").status_code == 200
