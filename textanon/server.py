"""Text Anonymizer -- web app + HTTP API.

    uvicorn textanon.server:app --host 127.0.0.1 --port 8092      (or: textanon serve)

Review app (people):   /                       upload, review page by page, edit, download
One-shot API (agents): POST /api/anonymize       file in -> masked Markdown / JSON / PDF out
                       POST /api/anonymize/text  text in -> masked text out
API docs:              /api/docs  (OpenAPI: /api/openapi.json)

Look: TEXTANON_BRAND_DIR=/path/to/brand  (brand.json, logo, brand.css -- see docs/BRANDING.md)
What to find: TEXTANON_PROFILE=general | maritime | your.module  (see textanon/profiles.py)

Who may use it:
  TEXTANON_AUTH=accounts   people sign up once (name, e-mail, password) and sign in; each
                           sees only their own files (see textanon/accounts.py). Without it,
                           the app trusts whatever sits in front of it (your proxy / VPN).
  TEXTANON_API_TOKEN       "Authorization: Bearer <token>" for the endpoints agents use.
"""

from __future__ import annotations

import json
import os
import secrets
import tempfile
from pathlib import Path
from urllib.parse import quote

from fastapi import Body, Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from . import __version__, accounts, doc, jobs, llm, pipeline, profiles

MAX_MB = int(os.environ.get("TEXTANON_MAX_MB", "200"))
TOKEN = os.environ.get("TEXTANON_API_TOKEN", "")
WEB = Path(__file__).parent / "web"
# your own look on top of the built-in one: files there win, the rest come from web/brand
BRAND_DIRS = [Path(d).expanduser() for d in [os.environ.get("TEXTANON_BRAND_DIR", "")] if d] + [WEB / "brand"]
REPO = "https://github.com/Aryanacoder/text-anonymizer"

app = FastAPI(title="Text Anonymizer", version=__version__,
              description="Mask names, companies, addresses, phone numbers, e-mails, ages (and "
                          "whatever your profile adds) in documents (Japanese + English). Returns a masked PDF, or "
                          "LLM-ready Markdown / JSON.",
              docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")


def _token(request: Request, authorization: str = Header("")) -> None:
    if accounts.ENABLED and getattr(request.state, "user", None):
        return                                       # signed in: the app's own calls
    if TOKEN and not secrets.compare_digest(authorization, f"Bearer {TOKEN}"):
        raise HTTPException(401, "token required")


# ------------------------------------------------------------------ sign-in
_OPEN = ("/api/health", "/api/brand", "/api/formats", "/api/auth/", "/api/docs", "/api/openapi.json")
_SAFE = ("GET", "HEAD", "OPTIONS")


def _https(request: Request) -> bool:
    return request.headers.get("x-forwarded-proto", request.url.scheme) == "https"


def _set_session(response: Response, request: Request, token: str) -> None:
    response.set_cookie(accounts.COOKIE, token, max_age=accounts.SESSION_DAYS * 86400, httponly=True,
                        samesite="lax", secure=_https(request), path="/")
    response.delete_cookie(accounts.NO_AUTO, path="/")


async def _resolve(request: Request) -> tuple[dict | None, str]:
    """(user, new session token): our own session, else a provider's (signed in there already)."""
    user = accounts.user_for(request.cookies.get(accounts.COOKIE, ""))
    if user or request.cookies.get(accounts.NO_AUTO):
        return user, ""
    user = await run_in_threadpool(accounts.from_providers, request)
    return user, accounts.start_session(user) if user else ""


@app.middleware("http")
async def auth_guard(request: Request, call_next):
    request.state.user = None
    path = request.url.path
    if not accounts.ENABLED or not path.startswith("/api/") or path.startswith(_OPEN):
        return await call_next(request)
    if TOKEN and path.startswith("/api/anonymize") and \
            secrets.compare_digest(request.headers.get("authorization", ""), f"Bearer {TOKEN}"):
        return await call_next(request)              # an agent with the API token
    user, new = await _resolve(request)
    if not user:
        return JSONResponse({"detail": "not_signed_in"}, status_code=401)
    # the cookie goes with any request to this site; a state change must also carry this
    # header, which another site's form or <img> cannot set
    if request.method not in _SAFE and request.headers.get("x-requested-with") != "textanon":
        return JSONResponse({"detail": "csrf"}, status_code=403)
    request.state.user = user
    response = await call_next(request)
    if new:
        _set_session(response, request, new)
    return response


def _csrf(request: Request) -> None:
    if request.headers.get("x-requested-with") != "textanon":
        raise HTTPException(403, "csrf")


@app.exception_handler(accounts.AuthError)
def _auth_error(_, e: accounts.AuthError):
    return JSONResponse({"detail": e.code}, status_code=e.status)


@app.get("/api/auth/config", include_in_schema=False)
def auth_config():
    return accounts.config()


@app.get("/api/auth/me", include_in_schema=False)
async def auth_me(request: Request):
    if not accounts.ENABLED:
        return {"enabled": False, "user": None}
    user, new = await _resolve(request)
    if not user:
        raise HTTPException(401, "not_signed_in")
    response = JSONResponse({"enabled": True, "user": user})
    if new:
        _set_session(response, request, new)
    return response


@app.post("/api/auth/signup", include_in_schema=False)
def auth_signup(request: Request, name: str = Body(""), email: str = Body(""), password: str = Body("")):
    _csrf(request)
    user = accounts.signup(name, email, password)
    response = JSONResponse({"enabled": True, "user": user})
    _set_session(response, request, accounts.start_session(user))
    return response


@app.post("/api/auth/login", include_in_schema=False)
def auth_login(request: Request, email: str = Body(""), password: str = Body(""), provider: str = Body("")):
    _csrf(request)
    user = accounts.provider_login(provider, email, password) if provider else accounts.login(email, password)
    response = JSONResponse({"enabled": True, "user": user})
    _set_session(response, request, accounts.start_session(user))
    return response


@app.post("/api/auth/logout", include_in_schema=False)
def auth_logout(request: Request):
    _csrf(request)
    accounts.end_session(request.cookies.get(accounts.COOKIE, ""))
    response = JSONResponse({"ok": True})
    response.delete_cookie(accounts.COOKIE, path="/")
    # still signed in to a provider in this browser: don't sign straight back in through it
    response.set_cookie(accounts.NO_AUTO, "1", httponly=True, samesite="lax", secure=_https(request), path="/")
    return response


def _owned(job_id: str, request: Request) -> Path:
    """The job, if this user may see it (404 otherwise: whether it exists is not told)."""
    p = _job(job_id)
    if not accounts.can_see(jobs.read(p, "job.json", {}).get("owner", ""), getattr(request.state, "user", None)):
        raise HTTPException(404, "job not found")
    return p


@app.on_event("startup")
def _startup() -> None:
    jobs.cleanup()
    jobs.requeue()
    jobs.start_workers()


def _job(job_id: str) -> Path:
    try:
        return jobs.path(job_id)
    except KeyError:
        raise HTTPException(404, "job not found")


def _attachment(name: str) -> dict:
    return {"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"}


@app.get("/api/health")
def health():
    return {"ok": True, "version": __version__, "llm": llm.describe(), "profile": profiles.describe()}


def _brand_json() -> dict:
    out: dict = {}
    for d in reversed(BRAND_DIRS):                   # built-in first, yours on top
        f = d / "brand.json"
        if f.is_file():
            b = json.loads(f.read_text(encoding="utf-8"))
            i18n = {**out.get("i18n", {})}
            for lang, texts in (b.get("i18n") or {}).items():
                i18n[lang] = {**i18n.get(lang, {}), **texts}
            out.update(b)
            out["i18n"] = i18n
    return out


@app.get("/api/brand", summary="Name, logo, texts and colours of this app; what it hides")
def brand():
    b = _brand_json()
    b["profile"] = profiles.describe()
    # the license asks every app built on this one to say so: the UI always shows this line
    b["credit"] = {"text": "Built on Text Anonymizer by Aryanacoder", "url": REPO,
                   "custom": len(BRAND_DIRS) > 1}
    return b


@app.get("/brand/{name:path}", include_in_schema=False)
def brand_file(name: str):
    for d in BRAND_DIRS:
        root = d.resolve()
        f = (root / name).resolve()
        if f.is_file() and root in f.parents:
            return FileResponse(f, headers={"Cache-Control": "no-cache"})
    raise HTTPException(404)


@app.get("/api/formats")
def formats():
    return {"extensions": sorted(doc.SUPPORTED), "max_mb": MAX_MB, "view_dpi": jobs.VIEW_DPI,
            "outputs": list(pipeline.FORMATS)}


async def _read_upload(file: UploadFile) -> tuple[str, bytes]:
    name = Path(file.filename or "file").name
    if Path(name).suffix.lower() not in doc.SUPPORTED:
        raise HTTPException(400, f"unsupported:{Path(name).suffix.lower()}")
    data = await file.read(MAX_MB * 1024 * 1024 + 1)
    if len(data) > MAX_MB * 1024 * 1024:
        raise HTTPException(413, "too_large")
    if not data:
        raise HTTPException(400, "empty")
    return name, data


# ------------------------------------------------------------------ one-shot API (agents)
@app.post("/api/anonymize", dependencies=[Depends(_token)],
          summary="Mask a document in one call",
          description="Upload any supported file. `format=json` (default) returns the masked "
                      "Markdown, page texts, RAG chunks and what was hidden (labels only); "
                      "`format=md` returns Markdown; `format=pdf` returns the masked PDF.")
async def anonymize(file: UploadFile = File(...), format: str = Form("json"),
                    use_llm: bool = Form(True)):
    if format not in pipeline.FORMATS:
        raise HTTPException(400, "format must be pdf, md or json")
    name, data = await _read_upload(file)
    with tempfile.TemporaryDirectory(prefix="textanon-up-") as tmp:
        src = Path(tmp) / f"src{Path(name).suffix.lower()}"
        src.write_bytes(data)
        from starlette.concurrency import run_in_threadpool
        try:
            r = await run_in_threadpool(pipeline.anonymize_file, src, None, (format,), use_llm, None, name)
        except doc.Unsupported as e:
            raise HTTPException(400, f"unsupported:{e}")
    stem = Path(r["masked_name"]).stem
    if format == "pdf":
        return Response(r["pdf_bytes"], media_type="application/pdf",
                        headers=_attachment(stem + "_masked.pdf"))
    if format == "md":
        return PlainTextResponse(r["markdown"], media_type="text/markdown; charset=utf-8",
                                 headers=_attachment(stem + "_masked.md"))
    return {"masked_name": r["masked_name"], "pages": r["pages"], "stats": r["stats"],
            "still_readable": r["leaks"], "markdown": r["markdown"], **r["json"]}


@app.post("/api/anonymize/text", dependencies=[Depends(_token)],
          summary="Mask plain text (e.g. before sending it to an LLM)")
def anonymize_text(text: str = Body(..., embed=True), use_llm: bool = Body(True, embed=True)):
    if len(text) > 2_000_000:
        raise HTTPException(413, "too_large")
    return pipeline.anonymize_text(text, use_llm)


# ------------------------------------------------------------------ review app (people)
@app.post("/api/jobs")
async def upload(request: Request, file: UploadFile = File(...)):
    name, data = await _read_upload(file)
    me = request.state.user
    user = me["name"] if me else request.headers.get(os.environ.get("TEXTANON_USER_HEADER", "x-forwarded-user"), "")
    return {"id": jobs.create(name, data, user, accounts.owner_key(me))}


@app.get("/api/jobs")
def list_jobs(request: Request):
    me = request.state.user
    return jobs.list_jobs(visible=lambda j: accounts.can_see(j.get("owner", ""), me))


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str, _p: Path = Depends(_owned)):
    _job(job_id)
    return jobs.state(job_id)


@app.delete("/api/jobs/{job_id}")
def delete_job(job_id: str, _p: Path = Depends(_owned)):
    _job(job_id)
    jobs.delete(job_id)
    return {"ok": True}


@app.get("/api/jobs/{job_id}/img/{kind}/{n}.png")
def page_image(job_id: str, kind: str, n: int, _p: Path = Depends(_owned)):
    p = _job(job_id)
    if kind not in ("o", "m") or n < 1:
        raise HTTPException(404)
    f = p / "img" / f"{kind}-{n:04d}.png"
    if not f.exists():
        raise HTTPException(404)
    return FileResponse(f, media_type="image/png", headers={"Cache-Control": "no-cache"})


def _ready(job_id: str) -> None:
    j = jobs.read(_job(job_id), "job.json")
    if j.get("status") != "done":
        raise HTTPException(409, "not_ready")


@app.patch("/api/jobs/{job_id}/entities/{entity_id}")
def toggle_entity(job_id: str, entity_id: int, enabled: bool = Body(..., embed=True), _p: Path = Depends(_owned)):
    _ready(job_id)
    return jobs.set_entity(job_id, entity_id, enabled)


@app.patch("/api/jobs/{job_id}/boxes/{box_id}")
def toggle_box(job_id: str, box_id: int, enabled: bool = Body(..., embed=True), _p: Path = Depends(_owned)):
    _ready(job_id)
    return jobs.set_box(job_id, box_id, enabled)


@app.post("/api/jobs/{job_id}/boxes")
def add_box(job_id: str, page: int = Body(...), rect: list[float] = Body(...),
            everywhere: bool = Body(True), _p: Path = Depends(_owned)):
    _ready(job_id)
    if len(rect) != 4 or rect[2] - rect[0] < 2 or rect[3] - rect[1] < 2:
        raise HTTPException(400, "bad_rect")
    return jobs.add_box(job_id, page, rect, everywhere)


@app.get("/api/jobs/{job_id}/masked.pdf")
def masked_inline(job_id: str, _p: Path = Depends(_owned)):
    """The masked PDF shown in the browser (for "open in a new window")."""
    p = _job(job_id)
    _ready(job_id)
    return FileResponse(p / "masked.pdf", media_type="application/pdf",
                        headers={"Content-Disposition": "inline", "Cache-Control": "no-cache"})


@app.get("/api/jobs/{job_id}/text")
def text_view(job_id: str, _p: Path = Depends(_owned)):
    """LLM-ready Markdown of the job as it is now, for the Text tab."""
    _ready(job_id)
    name, md, _ = jobs.outputs(job_id)
    return PlainTextResponse(md, media_type="text/markdown; charset=utf-8")


@app.get("/api/jobs/{job_id}/download")
def download(job_id: str, format: str = "pdf", _p: Path = Depends(_owned)):
    p = _job(job_id)
    _ready(job_id)
    if format not in pipeline.FORMATS:
        raise HTTPException(400, "format must be pdf, md or json")
    name, md, js = jobs.outputs(job_id) if format != "pdf" else (
        jobs.read(p, "job.json").get("masked_name") or jobs.read(p, "job.json")["name"], "", {})
    stem = Path(name).stem + "_masked"
    if format == "md":
        return PlainTextResponse(md, media_type="text/markdown; charset=utf-8",
                                 headers=_attachment(stem + ".md"))
    if format == "json":
        return JSONResponse(js, headers=_attachment(stem + ".json"))
    return FileResponse(p / "masked.pdf", media_type="application/pdf",
                        headers=_attachment(stem + ".pdf"))


# ------------------------------------------------------------------ review sets (checking rounds)
@app.patch("/api/jobs/{job_id}/review", include_in_schema=False)
def review(job_id: str, request: Request, verdict: str = Body(""), note: str = Body(""),
           _p: Path = Depends(_owned)):
    """A reviewer's verdict on one file: ok / missed / over ("" clears it)."""
    if verdict and verdict not in jobs.VERDICTS:
        raise HTTPException(400, "bad_verdict")
    me = getattr(request.state, "user", None)
    return jobs.set_review(job_id, verdict, note, me["name"] if me else "")


def _set_jobs(request: Request, name: str = "") -> list[dict]:
    me = getattr(request.state, "user", None)
    return [j for j in jobs.list_jobs(limit=100_000, visible=lambda j: accounts.can_see(j.get("owner", ""), me))
            if j.get("set") and (not name or j["set"] == name)]


@app.get("/api/sets", include_in_schema=False)
def review_sets(request: Request):
    """Each checking round this user can see: how far the files are, and the verdicts so far."""
    out: dict[str, dict] = {}
    for j in _set_jobs(request):
        s = out.setdefault(j["set"], {"name": j["set"], "files": 0, "done": 0, "error": 0,
                                      "ok": 0, "missed": 0, "over": 0, "unchecked": 0})
        s["files"] += 1
        s["done"] += j["status"] == "done"
        s["error"] += j["status"] == "error"
        v = (j.get("review") or {}).get("verdict")
        s[v if v in jobs.VERDICTS else "unchecked"] += 1
    return sorted(out.values(), key=lambda s: s["name"])


@app.get("/api/sets/{name}/results.csv", include_in_schema=False)
def review_results(name: str, request: Request):
    """The round's verdicts as a spreadsheet. It has the ORIGINAL file names: keep it inside."""
    import csv
    import io
    rows = sorted(_set_jobs(request, name), key=lambda j: j["name"])
    if not rows:
        raise HTTPException(404, "set not found")
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["file", "masked name", "pages", "status", "hidden", "still readable", "verdict",
                "note", "by", "id"])
    for j in rows:
        r = j.get("review") or {}
        w.writerow([j["name"], j.get("masked_name", ""), j.get("pages", ""), j["status"], j.get("hidden", ""),
                    j.get("leaks", ""), r.get("verdict", ""), r.get("note", ""), r.get("by", ""), j["id"]])
    return Response("﻿" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers=_attachment(f"{name}-results.csv"))


@app.exception_handler(KeyError)
def _missing(_, __):
    return JSONResponse({"detail": "job not found"}, status_code=404)


app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
