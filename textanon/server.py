"""Text Anonymizer -- web app + HTTP API.

    uvicorn textanon.server:app --host 127.0.0.1 --port 8092      (or: textanon serve)

Review app (people):   /                       upload, review page by page, edit, download
One-shot API (agents): POST /api/anonymize       file in -> masked Markdown / JSON / PDF out
                       POST /api/anonymize/text  text in -> masked text out
API docs:              /api/docs  (OpenAPI: /api/openapi.json)

Look: TEXTANON_BRAND_DIR=/path/to/brand  (brand.json, logo, brand.css -- see docs/BRANDING.md)
What to find: TEXTANON_PROFILE=general | maritime | your.module  (see textanon/profiles.py)

Set TEXTANON_API_TOKEN to require "Authorization: Bearer <token>" on the API endpoints that
agents use (the review app itself is meant to sit behind your own sign-in / reverse proxy).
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

from . import __version__, doc, jobs, llm, pipeline, profiles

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


def _token(authorization: str = Header("")) -> None:
    if TOKEN and not secrets.compare_digest(authorization, f"Bearer {TOKEN}"):
        raise HTTPException(401, "token required")


@app.on_event("startup")
def _startup() -> None:
    jobs.cleanup()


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
    user = request.headers.get(os.environ.get("TEXTANON_USER_HEADER", "x-forwarded-user"), "")
    return {"id": jobs.create(name, data, user)}


@app.get("/api/jobs")
def list_jobs():
    return jobs.list_jobs()


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    _job(job_id)
    return jobs.state(job_id)


@app.delete("/api/jobs/{job_id}")
def delete_job(job_id: str):
    _job(job_id)
    jobs.delete(job_id)
    return {"ok": True}


@app.get("/api/jobs/{job_id}/img/{kind}/{n}.png")
def page_image(job_id: str, kind: str, n: int):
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
def toggle_entity(job_id: str, entity_id: int, enabled: bool = Body(..., embed=True)):
    _ready(job_id)
    return jobs.set_entity(job_id, entity_id, enabled)


@app.patch("/api/jobs/{job_id}/boxes/{box_id}")
def toggle_box(job_id: str, box_id: int, enabled: bool = Body(..., embed=True)):
    _ready(job_id)
    return jobs.set_box(job_id, box_id, enabled)


@app.post("/api/jobs/{job_id}/boxes")
def add_box(job_id: str, page: int = Body(...), rect: list[float] = Body(...),
            everywhere: bool = Body(True)):
    _ready(job_id)
    if len(rect) != 4 or rect[2] - rect[0] < 2 or rect[3] - rect[1] < 2:
        raise HTTPException(400, "bad_rect")
    return jobs.add_box(job_id, page, rect, everywhere)


@app.get("/api/jobs/{job_id}/masked.pdf")
def masked_inline(job_id: str):
    """The masked PDF shown in the browser (for "open in a new window")."""
    p = _job(job_id)
    _ready(job_id)
    return FileResponse(p / "masked.pdf", media_type="application/pdf",
                        headers={"Content-Disposition": "inline", "Cache-Control": "no-cache"})


@app.get("/api/jobs/{job_id}/text")
def text_view(job_id: str):
    """LLM-ready Markdown of the job as it is now, for the Text tab."""
    _ready(job_id)
    name, md, _ = jobs.outputs(job_id)
    return PlainTextResponse(md, media_type="text/markdown; charset=utf-8")


@app.get("/api/jobs/{job_id}/download")
def download(job_id: str, format: str = "pdf"):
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


@app.exception_handler(KeyError)
def _missing(_, __):
    return JSONResponse({"detail": "job not found"}, status_code=404)


app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
