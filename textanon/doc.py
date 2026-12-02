"""Any uploaded file -> a PDF we can show page by page and redact.

  .pdf                      as is
  .jpg .png .tif .bmp ...   one page per image (every frame of a multi-page TIFF)
  Word / Excel / PowerPoint converted by LibreOffice (headless, offline)
  .msg .eml                 header + body rendered as pages; attachments listed by name
  .txt .csv .md             rendered as pages
"""

from __future__ import annotations

import email
import email.policy
import html
import shutil
import subprocess
import tempfile
from pathlib import Path

import fitz  # PyMuPDF

IMAGE = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".gif", ".webp"}
OFFICE = {".doc", ".docx", ".xls", ".xlsx", ".xlsm", ".ppt", ".pptx", ".rtf", ".odt", ".ods",
          ".odp"}
TEXT = {".txt", ".csv", ".md", ".log"}
MAIL = {".msg", ".eml"}
SUPPORTED = {".pdf"} | IMAGE | OFFICE | TEXT | MAIL

PAGE = fitz.paper_rect("a4")
CSS = ("* { font-family: sans-serif; } body { font-size: 10pt; line-height: 1.45; } "
       "table.h td { padding: 1pt 6pt 1pt 0; vertical-align: top; } "
       "table.h td.k { font-weight: bold; white-space: nowrap; } "
       "pre { white-space: pre-wrap; font-family: sans-serif; }")


class Unsupported(Exception):
    pass


def to_pdf(src: Path, out: Path) -> int:
    """Write `out` (a PDF) from `src`; returns the page count."""
    ext = src.suffix.lower()
    if ext == ".pdf":
        doc = fitz.open(src)
        if doc.needs_pass:
            raise Unsupported("password-protected PDF")
    elif ext in IMAGE:
        doc = _images(src)
    elif ext in OFFICE:
        doc = _office(src)
    elif ext in MAIL:
        doc = _html_pages(_mail_html(src))
    elif ext in TEXT:
        doc = _html_pages(f"<pre>{html.escape(_read_text(src))}</pre>")
    else:
        raise Unsupported(f"file type {ext or '(none)'} is not supported yet")
    if doc.page_count == 0:
        raise Unsupported("the file has no pages")
    for page in doc:  # rotated pages: bake the rotation in, so text, pictures and boxes agree
        if page.rotation:
            page.remove_rotation()
    doc.save(out, garbage=3, deflate=True)
    n = doc.page_count
    doc.close()
    return n


def _images(src: Path) -> fitz.Document:
    img = fitz.open(src)  # each frame of a multi-page TIFF becomes one page
    try:
        return fitz.open("pdf", img.convert_to_pdf())
    finally:
        img.close()


def _office(src: Path) -> fitz.Document:
    with tempfile.TemporaryDirectory(prefix="textanon-") as td:
        tmp = Path(td)
        local = tmp / ("in" + src.suffix.lower())
        shutil.copy(src, local)
        # its own profile dir: a second LibreOffice (e.g. the knowledge factory's) can't block us
        cmd = ["soffice", f"-env:UserInstallation=file://{tmp}/profile", "--headless",
               "--convert-to", "pdf", "--outdir", str(tmp), str(local)]
        pdf = tmp / "in.pdf"
        for _ in range(2):  # the first start with a fresh profile now and then fails: try again
            subprocess.run(cmd, capture_output=True, timeout=300, check=False)
            if pdf.exists():
                break
        if not pdf.exists():
            raise Unsupported("LibreOffice could not convert this file")
        return fitz.open(stream=pdf.read_bytes(), filetype="pdf")


def _read_text(src: Path) -> str:
    raw = src.read_bytes()
    for enc in ("utf-8-sig", "cp932", "euc_jp", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def _mail_html(src: Path) -> str:
    if src.suffix.lower() == ".msg":
        head, body, atts = _read_msg(src)
    else:
        msg = email.message_from_bytes(src.read_bytes(), policy=email.policy.default)
        head = [(k, str(msg.get(k, ""))) for k in ("From", "To", "Cc", "Date", "Subject")]
        part = msg.get_body(preferencelist=("plain", "html"))
        body = part.get_content() if part else ""
        atts = [p.get_filename() or "" for p in msg.iter_attachments()]
    rows = "".join(f"<tr><td class='k'>{k}</td><td>{html.escape(str(v or ''))}</td></tr>"
                   for k, v in head if v)
    if atts:
        rows += ("<tr><td class='k'>Attachments</td><td>"
                 + html.escape(", ".join(a for a in atts if a)) + "</td></tr>")
    return f"<table class='h'>{rows}</table><hr/><pre>{html.escape(body.strip())}</pre>"


# the same fields as plain MAPI properties, used when the mail header can't be decoded
_MSG_PROPS = {"sender": ("__substg1.0_0C1A", "__substg1.0_0C1F", "__substg1.0_0065", "__substg1.0_0042"),
              "to": ("__substg1.0_0E04",), "cc": ("__substg1.0_0E03",), "subject": ("__substg1.0_0037",)}


def _msg_field(m, name: str) -> str:
    """One header field. Some old Japanese mails say iso-2022-jp in the header but hold other
    bytes; the field is then read from the message's own (Unicode) properties instead."""
    try:
        return str(getattr(m, name) or "")
    except (UnicodeDecodeError, LookupError, ValueError):
        parts = []
        for stream in _MSG_PROPS.get(name, ()):
            try:
                v = m.getStringStream(stream)
            except Exception:              # noqa: BLE001 -- a missing or odd property
                v = None
            if v and v not in parts:
                parts.append(v)
        return " ".join(parts[:1] + [f"<{p}>" for p in parts[1:2] if "@" in p])


def _read_msg(src: Path):
    """Outlook .msg -> (header rows, body, attachment names)."""
    import extract_msg
    m = extract_msg.openMsg(str(src))
    try:
        head = [("From", _msg_field(m, "sender")), ("To", _msg_field(m, "to")),
                ("Cc", _msg_field(m, "cc")), ("Date", str(m.date or "")),
                ("Subject", _msg_field(m, "subject"))]
        try:
            body = m.body or ""
        except (UnicodeDecodeError, LookupError) as e:
            raise Unsupported(f"e-mail text in an unknown encoding ({e})")
        atts = [a.longFilename or a.shortFilename or "" for a in m.attachments]
        return head, body, atts
    finally:
        m.close()


def _html_pages(body: str) -> fitz.Document:
    """Lay HTML out over as many A4 pages as it needs (CJK text included)."""
    import io
    story = fitz.Story(html=f"<body>{body}</body>", user_css=CSS)
    out = io.BytesIO()
    writer = fitz.DocumentWriter(out)
    where = PAGE + (40, 40, -40, -40)
    more = True
    while more:
        dev = writer.begin_page(PAGE)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
    writer.close()
    return fitz.open("pdf", out.getvalue())
