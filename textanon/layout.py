"""Where every character is on the page.

A page's text comes from its text layer when it has one, otherwise from OCR (RapidOCR,
PP-OCR models on the CPU: Japanese + English, about 2-3 s a page). Every character keeps a
box in PDF points, so a name found in the text can be blacked out exactly where it is.

OCR gives a box per character (Japanese) or word (English); a word's characters share its
box by width. Older RapidOCR gives line boxes only: then each character gets its share of
the line (full-width characters count double).
"""

from __future__ import annotations

import threading
import unicodedata
from dataclasses import dataclass, field

import fitz

MIN_TEXT = 40        # fewer real characters than this on a page: treat it as a scan
OCR_DPI = 200
OCR_ALL = __import__("os").environ.get("TEXTANON_OCR_ALL", "1") == "1"

_ocr = None
_ocr_lock = threading.Lock()


def ocr_engine():
    global _ocr
    with _ocr_lock:
        if _ocr is None:
            from rapidocr import RapidOCR
            params = {"Global.log_level": "error"}
            # CPU threads per OCR. By default each one takes every core, so a batch of N files in
            # parallel runs N x cores threads; set this to about cores / N (deploy/batch.sh does)
            threads = int(__import__("os").environ.get("TEXTANON_OCR_THREADS", "0") or 0)
            if threads > 0:
                params["EngineConfig.onnxruntime.intra_op_num_threads"] = threads
                params["EngineConfig.onnxruntime.inter_op_num_threads"] = 1
            _ocr = RapidOCR(params=params)
        return _ocr


@dataclass
class PageText:
    """`text` with one box (x0, y0, x1, y1 in points) per character; None for the line
    breaks we insert. `line` is the line each character is on (boxes merge per line)."""
    text: str = ""
    boxes: list[tuple | None] = field(default_factory=list)
    line: list[int] = field(default_factory=list)
    source: str = "text"            # "text" (text layer) or "ocr"

    def add(self, s: str, box, line: int) -> None:
        self.text += s
        self.boxes.append(box)
        self.line.append(line)


def _wide(ch: str) -> float:
    if ch.isspace():
        return 0.6
    return 2.0 if unicodedata.east_asian_width(ch) in "WF" else 1.0


def from_text_layer(page: fitz.Page) -> PageText:
    pt = PageText(source="text")
    raw = page.get_text("rawdict", flags=fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_MEDIABOX_CLIP)
    n = 0
    for block in raw.get("blocks", []):
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                for c in span.get("chars", []):
                    pt.add(c["c"], tuple(c["bbox"]), n)
            pt.add("\n", None, n)
            n += 1
    return pt


def from_ocr_image(png: bytes, scale: float, offset=(0.0, 0.0)) -> PageText:
    """OCR an image; boxes are mapped to points with `scale` (points per pixel)."""
    pt = PageText(source="ocr")
    try:
        res = ocr_engine()(png, return_word_box=True)
    except TypeError:                                   # older RapidOCR: line boxes only
        res = ocr_engine()(png)
    if res is None or res.boxes is None:
        return pt
    words = getattr(res, "word_results", None) or [None] * len(res.txts)
    lines = sorted(zip(res.boxes, res.txts, words),
                   key=lambda b: (min(p[1] for p in b[0]), min(p[0] for p in b[0])))
    ox, oy = offset

    def put(ch, x0, y0, x1, y1, n):
        pt.add(ch, (ox + x0 * scale, oy + y0 * scale, ox + x1 * scale, oy + y1 * scale), n)

    for n, (quad, txt, wr) in enumerate(lines):
        xs = [float(p[0]) for p in quad]
        ys = [float(p[1]) for p in quad]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        items = [(w[0], [float(v) for p in (w[2][0], w[2][2]) for v in p]) for w in (wr or ()) if w and w[0]]
        if items and "".join(t for t, _ in items).replace(" ", "") == txt.replace(" ", ""):
            # real boxes per character (Japanese) or word (English); a space only where the
            # picture has a gap -- OCR's own spaces ("t a k a h a s hi @...") are noise
            gap = 0.4 * (y1 - y0)
            prev = None
            for t, (bx0, by0, bx1, by1) in items:
                t = t.replace(" ", "")
                if prev is not None and bx0 - prev > gap:
                    put(" ", prev, y0, bx0, y1, n)
                cw = (bx1 - bx0) / (sum(_wide(c) for c in t) or 1.0)
                x = bx0
                for ch in t:
                    put(ch, x, y0, x + cw * _wide(ch), y1, n)
                    x += cw * _wide(ch)
                prev = bx1
        else:                                           # a character's share of the line
            total = sum(_wide(ch) for ch in txt) or 1.0
            x = x0
            for ch in txt:
                w = (x1 - x0) * _wide(ch) / total
                put(ch, x, y0, x + w, y1, n)
                x += w
        pt.add("\n", None, n)
    return pt


def page_text(page: fitz.Page, ocr_all: bool = OCR_ALL) -> PageText:
    """The text layer when the page has one, else OCR. With `ocr_all`, a page WITH a text
    layer is OCR'd too and every line the text layer does not already cover is added:
    letterheads, logos, stamps and photos carry names as pictures."""
    pt = from_text_layer(page)
    digital = sum(1 for ch in pt.text if not ch.isspace()) >= MIN_TEXT
    if digital and not ocr_all:
        return pt
    pix = page.get_pixmap(dpi=OCR_DPI)
    ocr = from_ocr_image(pix.tobytes("png"), 72.0 / OCR_DPI)
    if not digital:
        return ocr
    covered = _line_rects(pt)
    extra = PageText()
    for n in sorted(set(ocr.line)):
        idx = [i for i, ln in enumerate(ocr.line) if ln == n]
        boxes = [ocr.boxes[i] for i in idx if ocr.boxes[i] is not None]
        if not boxes:
            continue
        r = fitz.Rect(boxes[0])
        for b in boxes[1:]:
            r |= fitz.Rect(b)
        hit = sum((r & c).get_area() for c in covered)
        if hit < 0.3 * max(r.get_area(), 1e-6):
            for i in idx:
                extra.add(ocr.text[i], ocr.boxes[i], n)
    if extra.text:
        base = (max(pt.line) + 1) if pt.line else 0
        for ch, b, ln in zip(extra.text, extra.boxes, extra.line):
            pt.add(ch, b, base + ln)
        pt.source = "text+ocr"
    return pt


def _line_rects(pt: PageText) -> list[fitz.Rect]:
    rects: dict[int, fitz.Rect] = {}
    for ch, b, ln in zip(pt.text, pt.boxes, pt.line):
        if b is not None and not ch.isspace():
            rects[ln] = rects[ln] | fitz.Rect(b) if ln in rects else fitz.Rect(b)
    return list(rects.values())


def text_in_rect(page: fitz.Page, rect: fitz.Rect, pt: PageText | None = None) -> str:
    """The text inside a box the user drew: from the page's characters if we have them,
    else OCR of just that region."""
    if pt is not None:
        inside = [ch for ch, b in zip(pt.text, pt.boxes)
                  if b is not None and fitz.Rect(b).intersect(rect).get_area() > 0.5 * fitz.Rect(b).get_area()]
        s = "".join(inside).strip()
        if s:
            return s
    dpi = int(OCR_DPI * 1.5)  # PyMuPDF wants a whole number
    pix = page.get_pixmap(dpi=dpi, clip=rect)
    got = from_ocr_image(pix.tobytes("png"), 72.0 / dpi)
    return got.text.replace("\n", " ").strip()
