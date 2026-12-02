"""One upload = one job folder:

  jobs/<id>/job.json     status, progress, names, counts
            src.<ext>    the upload as received
            orig.pdf     the upload as a PDF
            text.json    every page's characters and boxes (for boxes the user draws)
            masks.json   entities + boxes (what is hidden, and what the user switched off)
            masked.pdf   the result
            img/o-0001.png, img/m-0001.png   page pictures for the review screen

Nothing here leaves the machine. Jobs older than KEEP_DAYS are deleted at start-up.
"""

from __future__ import annotations

import json
import os
import queue
import re
import secrets
import shutil
import threading
import time
import traceback
from pathlib import Path

import fitz

from . import detect, doc, export, layout, mask, pipeline

ROOT = Path(os.environ.get("TEXTANON_JOBS", Path.home() / ".textanon" / "jobs"))
KEEP_DAYS = int(os.environ.get("TEXTANON_KEEP_DAYS", "14"))
VIEW_DPI = 110
VLM_URL = os.environ.get("TEXTANON_VLM_URL", "")
VLM_MODEL = os.environ.get("TEXTANON_VLM_MODEL", "")
_ID = re.compile(r"^[0-9a-f]{16}$")
_locks: dict[str, threading.Lock] = {}


def path(job_id: str) -> Path:
    if not _ID.match(job_id):
        raise KeyError(job_id)
    p = ROOT / job_id
    if not (p / "job.json").exists():
        raise KeyError(job_id)
    return p


def lock(job_id: str) -> threading.Lock:
    return _locks.setdefault(job_id, threading.Lock())


def read(p: Path, name: str, default=None):
    try:
        return json.loads((p / name).read_text("utf-8"))
    except FileNotFoundError:
        return default


def write(p: Path, name: str, data) -> None:
    tmp = p / (name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), "utf-8")
    os.replace(tmp, p / name)


def update(p: Path, **kw) -> dict:
    j = read(p, "job.json", {})
    j.update(kw)
    write(p, "job.json", j)
    return j


def create(filename: str, data: bytes, user: str = "", owner: str = "", review_set: str = "",
           start: bool = True) -> str:
    """owner: who may see it (an account, or a shared set such as "@admins"; empty = anyone
    when sign-in is off). review_set: the name of a checking round this file belongs to."""
    ROOT.mkdir(parents=True, exist_ok=True)
    job_id = secrets.token_hex(8)
    p = ROOT / job_id
    (p / "img").mkdir(parents=True)
    ext = Path(filename).suffix.lower()
    (p / f"src{ext}").write_bytes(data)
    j = {"id": job_id, "name": filename, "user": user, "owner": owner, "created": time.time(),
         "status": "queued", "step": "", "progress": 0, "pages": 0, "size": len(data)}
    if review_set:
        j.update(set=review_set, keep=True)              # kept until the round is over
    write(p, "job.json", j)
    if start:
        start_workers()
        _put(job_id)
    return job_id


# One job at a time per worker (TEXTANON_JOB_WORKERS, default 2): a whole folder or a review
# set uploaded at once waits its turn instead of all running together.
_queue: queue.Queue[str] = queue.Queue()


_seen: set[str] = set()
_seen_lock = threading.Lock()


def _put(job_id: str) -> None:
    with _seen_lock:
        if job_id not in _seen:
            _seen.add(job_id)
            _queue.put(job_id)


def _worker() -> None:
    while True:
        try:
            job_id = _queue.get(timeout=20)
        except queue.Empty:
            requeue(("queued",))          # added by another process (textanon review-set)
            continue
        run(job_id)


_workers: list[threading.Thread] = []


def start_workers() -> None:
    """In the server only (a command that just adds jobs must not start running them)."""
    with _seen_lock:
        if _workers:
            return
        for i in range(int(os.environ.get("TEXTANON_JOB_WORKERS", "2"))):
            _workers.append(threading.Thread(target=_worker, daemon=True, name=f"jobs-{i}"))
            _workers[-1].start()


def requeue(statuses: tuple = ("queued", "running")) -> int:
    """Queue the jobs waiting on disk. At start-up also those that were running when the
    server stopped: they run again from the start."""
    n = 0
    for d in sorted(ROOT.iterdir()) if ROOT.exists() else []:
        j = read(d, "job.json", {}) if d.is_dir() else {}
        if j and j.get("status") in statuses and j["id"] not in _seen:
            _put(j["id"])
            n += 1
    return n


VERDICTS = ("ok", "missed", "over")


def set_review(job_id: str, verdict: str, note: str, by: str) -> dict:
    """A reviewer's verdict on a file of a review set: ok, missed (something still readable)
    or over (something that should stay was blacked out)."""
    p = path(job_id)
    with lock(job_id):
        review = {"verdict": verdict, "note": note[:500], "by": by, "at": time.time()} if verdict else None
        return update(p, review=review)


def _render(pdf: Path, p: Path, prefix: str, pages: list[int] | None = None) -> None:
    d = fitz.open(pdf)
    for page in d:
        if pages is None or page.number in pages:
            page.get_pixmap(dpi=VIEW_DPI).save(p / "img" / f"{prefix}-{page.number + 1:04d}.png")
    d.close()


def run(job_id: str) -> None:
    p = ROOT / job_id
    with lock(job_id):
        try:
            j = read(p, "job.json")
            if not j or j.get("status") not in ("queued", "running"):
                return                                   # finished meanwhile, or deleted
            src = next(p.glob("src.*"), None) or next(p.glob("src"))
            update(p, status="running", step="reading", progress=2)
            n = doc.to_pdf(src, p / "orig.pdf")
            update(p, pages=n)

            def seen(page, total):
                page.get_pixmap(dpi=VIEW_DPI).save(p / "img" / f"o-{page.number + 1:04d}.png")
                update(p, progress=2 + int(38 * (page.number + 1) / total))

            pages = pipeline.read_pages(p / "orig.pdf", pipeline.ocr_all_for(j["name"]), seen)
            write(p, "text.json", [{"text": t.text, "boxes": t.boxes, "line": t.line,
                                    "source": t.source} for t in pages])
            update(p, step="finding", progress=42)
            entities, boxes = pipeline.find(pages, j["name"])
            update(p, step="masking", progress=80)
            _save_and_mask(p, j, entities, boxes, pages)
            update(p, status="done", step="", progress=100, finished=time.time())
        except doc.Unsupported as e:
            update(p, status="error", error=str(e))
        except Exception as e:  # keep the reason for the screen and the log
            traceback.print_exc()
            update(p, status="error", error=f"{type(e).__name__}: {e}")


def _pages(p: Path) -> list[layout.PageText]:
    return [layout.PageText(t["text"], [tuple(b) if b else None for b in t["boxes"]], t["line"],
                            t["source"]) for t in read(p, "text.json", [])]


def _save_and_mask(p: Path, j: dict, entities: list[dict], boxes: list[dict],
                   pages: list[layout.PageText], changed: set[int] | None = None) -> dict:
    update(p, step="checking", progress=max(read(p, "job.json")["progress"], 88))
    # check every page the first time; after an edit only the pages that changed
    leaks = pipeline.redact(p / "orig.pdf", p / "masked.pdf", pages, entities, boxes, changed)
    if changed is not None:
        leaks = [lk for lk in leaks if lk["page"] in changed] + \
                [lk for lk in (read(p, "masks.json", {}) or {}).get("leaks", []) if lk["page"] not in changed]
    _render(p / "masked.pdf", p, "m", None if changed is None else sorted(changed))
    data = {"entities": entities, "boxes": boxes, "leaks": leaks}
    write(p, "masks.json", data)
    stats = pipeline.stats(entities)
    update(p, masked_name=mask.mask_string(j["name"], entities), stats=stats,
           hidden=sum(1 for b in boxes if b["enabled"]), leaks=len(leaks))
    return data


def outputs(job_id: str) -> tuple[str, str, dict]:
    """(masked file name, Markdown, JSON) of a finished job, as it is now (after edits)."""
    p = path(job_id)
    j, m, pages = read(p, "job.json"), read(p, "masks.json"), _pages(p)
    texts = export.masked_texts(pages, m["boxes"], m["entities"])
    sources = [t.source for t in pages]
    name = j.get("masked_name") or j["name"]
    return (name, export.to_markdown(name, texts, m["entities"], sources),
            export.to_json(name, texts, m["entities"], sources, len(m.get("leaks", []))))


def state(job_id: str) -> dict:
    p = path(job_id)
    return {"job": read(p, "job.json"), **(read(p, "masks.json", {}) or {})}


def set_entity(job_id: str, entity_id: int, enabled: bool) -> dict:
    p = path(job_id)
    with lock(job_id):
        m = read(p, "masks.json")
        changed = set()
        for e in m["entities"]:
            if e["id"] == entity_id:
                e["enabled"] = enabled
                changed = {b["page"] for b in m["boxes"] if b["entity"] == entity_id}
        _save_and_mask(p, read(p, "job.json"), m["entities"], m["boxes"], _pages(p), changed)
    return state(job_id)


def set_box(job_id: str, box_id: int, enabled: bool) -> dict:
    p = path(job_id)
    with lock(job_id):
        m = read(p, "masks.json")
        changed = set()
        for b in m["boxes"]:
            if b["id"] == box_id:
                b["enabled"] = enabled
                changed = {b["page"]}
        _save_and_mask(p, read(p, "job.json"), m["entities"], m["boxes"], _pages(p), changed)
    return state(job_id)


def add_box(job_id: str, page_no: int, rect: list[float], everywhere: bool = True) -> dict:
    """The user drew a box. Read what is inside it (text, or OCR of that spot); if it is
    text, hide that text on every page too; if not (a signature, a stamp, a photo), ask the
    small picture model what it is, for the label. The drawn area is always hidden."""
    p = path(job_id)
    with lock(job_id):
        m = read(p, "masks.json")
        pages = _pages(p)
        d = fitz.open(p / "orig.pdf")
        page = d[page_no]
        r = fitz.Rect(rect) & page.rect
        text = layout.text_in_rect(page, r, pages[page_no] if page_no < len(pages) else None)
        kind, what = "manual", ""
        if len(detect.norm(text)) < 2:
            text, kind = "", "region"
            what = _what_is(page, r)
        d.close()
        ents = m["entities"]
        e = {"id": max([x["id"] for x in ents], default=0) + 1, "type": kind, "text": text,
             "label": mask.next_label(ents, kind) if kind == "manual" or not what else what.upper(),
             "detector": "user", "enabled": True, "count": 1}
        ents.append(e)
        boxes = m["boxes"]
        new = [{"id": 0, "page": page_no, "rect": [r.x0, r.y0, r.x1, r.y1], "entity": e["id"],
                "manual": True, "enabled": True}]
        if text and everywhere:
            found = mask.locate([e], pages)
            new += [b for b in found if not (b["page"] == page_no and fitz.Rect(b["rect"]).intersects(r))]
        nid = max([b["id"] for b in boxes], default=0)
        for b in new:
            nid += 1
            b["id"] = nid
            boxes.append(b)
        e["count"] = max(1, sum(1 for b in new))
        _save_and_mask(p, read(p, "job.json"), ents, boxes, pages, {b["page"] for b in new})
    out = state(job_id)
    out["added"] = {"entity": e, "boxes": len(new), "text": text}
    return out


def _what_is(page: fitz.Page, r: fitz.Rect) -> str:
    """One word for an area without text (signature, stamp, logo, photo ...), from the small
    picture model. Empty if it is not configured or not sure."""
    if not (VLM_URL and VLM_MODEL):
        return ""
    import base64
    try:
        from openai import OpenAI
        pix = page.get_pixmap(dpi=150, clip=r)
        if _blank(pix):  # the small model calls an empty area "logo"; don't ask it
            return ""
        png = pix.tobytes("png")
        url = "data:image/png;base64," + base64.b64encode(png).decode()
        out = OpenAI(base_url=VLM_URL, api_key=os.environ.get("TEXTANON_VLM_API_KEY", "local"), timeout=30).chat.completions.create(
            model=VLM_MODEL, temperature=0.0, max_tokens=5,
            messages=[{"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": url}},
                {"type": "text", "text": "What is this? Answer with ONE word from: signature, stamp, "
                                         "logo, photo, handwriting, drawing, text, other."}]}])
        w = re.sub(r"[^a-z]", "", (out.choices[0].message.content or "").lower())
        return w if w in {"signature", "stamp", "logo", "photo", "handwriting", "drawing"} else ""
    except Exception:
        return ""


def _blank(pix: fitz.Pixmap, ink: float = 0.004) -> bool:
    """True if almost no pixel in the area is darker than light grey."""
    g = fitz.Pixmap(fitz.csGRAY, pix) if pix.n > 1 else pix
    data = g.samples
    if not data:
        return True
    dark = sum(1 for v in data if v < 200)
    return dark / len(data) < ink


def list_jobs(limit: int = 1000, visible=None) -> list[dict]:
    if not ROOT.exists():
        return []
    out = [read(d, "job.json") for d in ROOT.iterdir() if (d / "job.json").exists()]
    out = [j for j in out if j and (visible is None or visible(j))]
    return sorted(out, key=lambda j: j.get("created", 0), reverse=True)[:limit]


def delete(job_id: str) -> None:
    shutil.rmtree(path(job_id))


def cleanup() -> None:
    if not ROOT.exists():
        return
    old = time.time() - KEEP_DAYS * 86400
    for d in ROOT.iterdir():
        j = read(d, "job.json", {}) if d.is_dir() else None
        if j is not None and j.get("created", 0) < old and not j.get("keep"):
            shutil.rmtree(d, ignore_errors=True)
