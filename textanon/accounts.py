"""Accounts: sign up once (name, e-mail, password), then sign in. Each person sees only the
files they uploaded. Off by default (the app then trusts whatever sits in front of it).

    TEXTANON_AUTH=accounts              sign-in required for the review app and the API
    TEXTANON_SIGNUP=open | off          anyone who reaches the app may make an account (default open)
    TEXTANON_SIGNUP_DOMAINS=acme.com    only these e-mail domains may sign up (comma-separated)
    TEXTANON_ADMINS=me@acme.com         admins: they also see the shared review sets ("@admins")
    TEXTANON_AUTH_PROVIDERS=my.module   more ways in: your company's existing sign-in (see below)
    TEXTANON_DATA=~/.textanon           where accounts.sqlite is kept

A provider is a module with:

    PROVIDER = {"id": "acme", "name": "Acme portal"}
    def from_request(request) -> dict | None     # already signed in there? (its cookie, a header)
    def login(login, password) -> dict | None    # check a user name / password there
    # both return {"id": "<their user id>", "email": ..., "name": ..., "admin": bool}
    # and may raise ProviderError("provider_down" | "locked")

Passwords are stored as scrypt hashes; sessions as SHA-256 of a random token (the cookie).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import importlib
import os
import re
import secrets
import sqlite3
import threading
import time
from pathlib import Path

ENABLED = os.environ.get("TEXTANON_AUTH", "").lower() in ("accounts", "1", "on", "yes")
SIGNUP = os.environ.get("TEXTANON_SIGNUP", "open").lower() != "off"
DOMAINS = {d.strip().lower().lstrip("@") for d in os.environ.get("TEXTANON_SIGNUP_DOMAINS", "").split(",") if d.strip()}
ADMINS = {e.strip().lower() for e in os.environ.get("TEXTANON_ADMINS", "").split(",") if e.strip()}
DATA = Path(os.environ.get("TEXTANON_DATA", Path.home() / ".textanon")).expanduser()
COOKIE = "ta_session"
NO_AUTO = "ta_noauto"                  # set at sign-out: don't sign in again through a provider
SESSION_DAYS = int(os.environ.get("TEXTANON_SESSION_DAYS", "30"))
MIN_PASSWORD = 8
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_FAILS, LOCK_SECONDS = 8, 300


class AuthError(Exception):
    """A refusal the screen can explain: the code is shown in the user's language."""

    def __init__(self, code: str, status: int = 400):
        super().__init__(code)
        self.code, self.status = code, status


class ProviderError(AuthError):
    def __init__(self, code: str = "provider_down"):
        super().__init__(code, 503 if code == "provider_down" else 423)


# ------------------------------------------------------------------ storage
_lock = threading.Lock()
_db: sqlite3.Connection | None = None


def db() -> sqlite3.Connection:
    global _db
    with _lock:
        if _db is None:
            DATA.mkdir(parents=True, exist_ok=True)
            _db = sqlite3.connect(DATA / "accounts.sqlite", check_same_thread=False, isolation_level=None)
            _db.row_factory = sqlite3.Row
            _db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY, key TEXT UNIQUE NOT NULL, email TEXT NOT NULL,
                    name TEXT NOT NULL, pw TEXT NOT NULL DEFAULT '', source TEXT NOT NULL,
                    admin INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL, last_login REAL);
                CREATE TABLE IF NOT EXISTS sessions (
                    token TEXT PRIMARY KEY, user_id INTEGER NOT NULL, created REAL NOT NULL,
                    expires REAL NOT NULL);
            """)
        return _db


def _q(sql: str, *args) -> list[sqlite3.Row]:
    conn = db()
    with _lock:
        return conn.execute(sql, args).fetchall()


# ------------------------------------------------------------------ passwords
def hash_password(pw: str) -> str:
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
    return "scrypt$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(h).decode()


def check_password(stored: str, pw: str) -> bool:
    try:
        kind, salt, h = stored.split("$")
        got = hashlib.scrypt(pw.encode(), salt=base64.b64decode(salt), n=2 ** 14, r=8, p=1, dklen=32)
        return kind == "scrypt" and hmac.compare_digest(got, base64.b64decode(h))
    except Exception:
        return False


# ------------------------------------------------------------------ users
def public(u: sqlite3.Row | dict) -> dict:
    return {"id": u["id"], "name": u["name"], "email": u["email"], "source": u["source"],
            "admin": bool(u["admin"]) or u["email"].lower() in ADMINS}


def owner_key(user: dict | None) -> str:
    """What a job's "owner" holds for this user."""
    return f"u{user['id']}" if user else ""


def can_see(owner: str, user: dict | None) -> bool:
    if not ENABLED:
        return True
    if not user:
        return False
    if owner == owner_key(user):
        return True
    # shared sets ("@admins": a review set loaded for the admins); jobs from before
    # accounts were switched on have no owner and are kept for the admins too
    return user["admin"] and owner in ("", "@admins")


def signup(name: str, email: str, password: str) -> dict:
    if not SIGNUP:
        raise AuthError("signup_closed", 403)
    name, email = (name or "").strip()[:80], (email or "").strip().lower()[:254]
    if not name:
        raise AuthError("name_required")
    if not EMAIL_RE.match(email):
        raise AuthError("bad_email")
    if DOMAINS and email.split("@")[1] not in DOMAINS:
        raise AuthError("email_domain")
    if len(password or "") < MIN_PASSWORD or len(password) > 256 or email.split("@")[0] in password.lower():
        raise AuthError("weak_password")
    if _q("SELECT 1 FROM users WHERE key = ?", "local:" + email):
        raise AuthError("email_taken", 409)
    _q("INSERT INTO users (key, email, name, pw, source, admin, created, last_login) VALUES (?,?,?,?,?,?,?,?)",
       "local:" + email, email, name, hash_password(password), "local", int(email in ADMINS), time.time(), time.time())
    return public(_q("SELECT * FROM users WHERE key = ?", "local:" + email)[0])


_fails: dict[str, list[float]] = {}


def _throttle(key: str) -> None:
    n, until = _fails.get(key, [0, 0])
    if until > time.time():
        raise AuthError("locked", 423)


def _failed(key: str) -> None:
    n, until = _fails.get(key, [0, 0])
    n += 1
    _fails[key] = [0, time.time() + LOCK_SECONDS] if n >= MAX_FAILS else [n, 0]


def login(email: str, password: str) -> dict:
    email = (email or "").strip().lower()
    _throttle("local:" + email)
    rows = _q("SELECT * FROM users WHERE key = ?", "local:" + email)
    if not rows or not check_password(rows[0]["pw"], password or ""):
        _failed("local:" + email)
        raise AuthError("bad_credentials", 401)
    _fails.pop("local:" + email, None)
    _q("UPDATE users SET last_login = ? WHERE id = ?", time.time(), rows[0]["id"])
    return public(rows[0])


def external(provider: str, who: dict) -> dict:
    """A user another system vouched for: their own account here, made on first sign-in."""
    key = f"{provider}:{who['id']}"
    email = (who.get("email") or "").strip().lower()
    name = (who.get("name") or email or key)[:80]
    admin = int(bool(who.get("admin")) or email in ADMINS)
    if _q("SELECT 1 FROM users WHERE key = ?", key):
        _q("UPDATE users SET email = ?, name = ?, admin = ?, last_login = ? WHERE key = ?",
           email, name, admin, time.time(), key)
    else:
        _q("INSERT INTO users (key, email, name, source, admin, created, last_login) VALUES (?,?,?,?,?,?,?)",
           key, email, name, provider, admin, time.time(), time.time())
    return public(_q("SELECT * FROM users WHERE key = ?", key)[0])


# ------------------------------------------------------------------ sessions
def _th(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(user: dict) -> str:
    token = secrets.token_urlsafe(32)
    _q("INSERT INTO sessions (token, user_id, created, expires) VALUES (?,?,?,?)",
       _th(token), user["id"], time.time(), time.time() + SESSION_DAYS * 86400)
    return token


def end_session(token: str) -> None:
    if token:
        _q("DELETE FROM sessions WHERE token = ?", _th(token))


def user_for(token: str) -> dict | None:
    if not token:
        return None
    rows = _q("SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token = ? AND s.expires > ?",
              _th(token), time.time())
    return public(rows[0]) if rows else None


# ------------------------------------------------------------------ providers
def _load_providers() -> list:
    out = []
    for name in [n.strip() for n in os.environ.get("TEXTANON_AUTH_PROVIDERS", "").split(",") if n.strip()]:
        mod = importlib.import_module(name)
        if isinstance(getattr(mod, "PROVIDER", None), dict):
            out.append(mod)
    return out


PROVIDERS = _load_providers() if ENABLED else []


def provider(pid: str):
    return next((m for m in PROVIDERS if m.PROVIDER["id"] == pid), None)


def provider_login(pid: str, login_name: str, password: str) -> dict:
    m = provider(pid)
    if not m:
        raise AuthError("unknown_provider", 404)
    key = f"{pid}:{(login_name or '').strip().lower()}"
    _throttle(key)
    who = m.login((login_name or "").strip(), password or "")
    if not who:
        _failed(key)
        raise AuthError("bad_credentials", 401)
    _fails.pop(key, None)
    return external(pid, who)


def from_providers(request) -> dict | None:
    """Signed in to a provider in this browser already? Then signed in here too."""
    for m in PROVIDERS:
        try:
            who = m.from_request(request)
        except Exception:
            who = None
        if who:
            return external(m.PROVIDER["id"], who)
    return None


def config() -> dict:
    return {"enabled": ENABLED, "signup": SIGNUP, "domains": sorted(DOMAINS), "min_password": MIN_PASSWORD,
            "providers": [{k: m.PROVIDER[k] for k in ("id", "name") if k in m.PROVIDER} | {"hint": m.PROVIDER.get("hint", {})}
                          for m in PROVIDERS]}
