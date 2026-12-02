"""From findings to a masked PDF.

  entities   one per distinct name, with a stable label per type ("PERSON 1", "SHIP 2"):
             the same name gets the same label everywhere, so the masked document still
             reads naturally ("PERSON 1 asked PERSON 2 about SHIP 1")
  locate     every occurrence of every entity on every page (width, case, spaces and line
             breaks ignored), as boxes in PDF points
  apply      real redaction (PyMuPDF): the text under a box is DELETED from the PDF and the
             picture pixels under it are blanked, then a black box with the label is drawn.
             Metadata, comments and embedded files are removed too.
  verify     read the masked PDF again (text layer, and OCR for scanned pages): no hidden
             name may still be there
"""

from __future__ import annotations

import re
import unicodedata

import fitz

from .detect import COMPANY_LIKE, Span, company_core, norm
from .layout import PageText

_LABEL = {"manual": "MASK", "region": "MASK"}


def label_of(ty: str) -> str:
    """'person' -> 'PERSON'; a profile's own type ('project') -> 'PROJECT'."""
    return _LABEL.get(ty) or (ty or "mask").upper().replace("_", " ")
PAD = 1.2            # points around each box


def make_entities(spans: list[Span]) -> list[dict]:
    """Distinct names -> entities with labels numbered per type in reading order."""
    count: dict[str, int] = {}
    out, seen, cores = [], {}, {}
    for s in spans:
        key = norm(s.text)
        if key in seen:
            continue
        core = norm(company_core(s.text) or s.text) if s.type in COMPANY_LIKE else ""
        if core and (s.type, core) in cores:   # "Example Shipping" = "Example Shipping Co., Ltd."
            cores[(s.type, core)].setdefault("also", []).append(s.text)
            seen[key] = cores[(s.type, core)]
            continue
        if s.type == "person" and s.detector == "alias":     # "Hartley" = "Daniel Hartley"
            full = next((e for e in out if e["type"] == "person" and e["text"].split()[-1] == s.text), None)
            if full:
                full.setdefault("also", []).append(s.text)
                seen[key] = full
                continue
        count[s.type] = count.get(s.type, 0) + 1
        e = {"id": len(out) + 1, "type": s.type, "text": s.text,
             "label": f"{label_of(s.type)} {count[s.type]}",
             "detector": s.detector, "enabled": True, "count": 0}
        if core:
            cores[(s.type, core)] = e
        seen[key] = e
        out.append(e)
    return out


def next_label(entities: list[dict], ty: str) -> str:
    n = len({e["label"] for e in entities if label_of(e["type"]) == label_of(ty)}) + 1
    return f"{label_of(ty)} {n}"


def _ascii_word(s: str) -> bool:
    return bool(re.fullmatch(r"[a-z0-9][a-z0-9 .,&'\-/]*", s))


def _index(text: str) -> tuple[str, list[int]]:
    """Normalised text (no spaces / line breaks) and, per character, where it came from."""
    out, where = [], []
    for i, ch in enumerate(text):
        for c in unicodedata.normalize("NFKC", ch).lower():
            if not c.isspace():
                out.append(c)
                where.append(i)
    return "".join(out), where


FUZZY_MIN = 8        # names at least this long (letters, spaces ignored) also match with one typo
EXACT_TYPES = {"address", "phone", "email", "age", "id", "name", "manual", "region"}   # everything else: names


def find(text: str, needle: str, fuzzy: bool = False) -> list[tuple[int, int]]:
    """(start, end) character ranges of `needle` in `text`, compared normalised."""
    n = norm(needle)
    if len(n) < 2:
        return []
    hay, where = _index(text)
    word = _ascii_word(n)

    def letter(k: int) -> bool:          # an ASCII letter/digit right next to the match
        if k < 0 or k >= len(text):
            return False
        c = unicodedata.normalize("NFKC", text[k])
        return bool(c) and c[0].isascii() and c[0].isalnum()

    long = len(n) >= FUZZY_MIN           # a long name inside a longer word is still that name
    out, i = [], hay.find(n)
    while i >= 0:
        a, b = where[i], where[i + len(n) - 1] + 1
        # an ASCII name must be a whole word: "Tan" is not in "Tank" (checked on the
        # original text, where the spaces still are)
        if not word or long or not (letter(a - 1) or letter(b)):
            out.append((a, b))
        i = hay.find(n, i + 1)
    if fuzzy and word and len(n) >= FUZZY_MIN:
        # one letter wrong, missing or extra ("Coral Horizn" for "Coral Horizon")
        import regex
        for m in regex.finditer(rf"(?:{regex.escape(n)}){{e<=1}}", hay, overlapped=False):
            a, b = where[m.start()], where[m.end() - 1] + 1
            if not any(x < b and a < y for x, y in out) and (long or not (letter(a - 1) or letter(b))):
                out.append((a, b))
    return out


def finds(text: str, e: dict) -> list[tuple[int, int]]:
    """Every place where entity `e` (its name or a short form of it) is in `text`."""
    fuzzy = e["type"] not in EXACT_TYPES
    return sorted({r for needle in [e["text"], *e.get("also", [])] for r in find(text, needle, fuzzy)})


def locate(entities: list[dict], pages: list[PageText]) -> list[dict]:
    """Boxes for every occurrence. A match inside a longer one ('Sample Shipyard' inside
    'Sample Shipyard Co., Ltd.', 'example-shipping' inside an e-mail) is left to the longer
    one, so labels never print on top of each other."""
    boxes = []
    for e in entities:
        e["count"] = 0
    for p, pt in enumerate(pages):
        hits = [(a, b, e) for e in entities for a, b in finds(pt.text, e)]
        hits.sort(key=lambda h: (-(h[1] - h[0]), h[0]))
        taken: list[tuple[int, int]] = []
        for a, b, e in hits:
            if any(x <= a and b <= y for x, y in taken):
                continue
            taken.append((a, b))
            e["count"] += 1
            for rect in _rects(pt, a, b):
                boxes.append({"id": len(boxes) + 1, "page": p, "rect": rect, "entity": e["id"],
                              "manual": False, "enabled": True})
    return boxes


def _rects(pt: PageText, a: int, b: int) -> list[list[float]]:
    """One rectangle per line the match runs over."""
    per_line: dict[int, fitz.Rect] = {}
    for i in range(a, b):
        box = pt.boxes[i]
        if box is None or pt.text[i].isspace():
            continue
        r = fitz.Rect(box)
        per_line[pt.line[i]] = per_line[pt.line[i]] | r if pt.line[i] in per_line else r
    return [[r.x0 - PAD, r.y0 - PAD, r.x1 + PAD, r.y1 + PAD] for r in per_line.values()]


def mask_string(s: str, entities: list[dict], bracket: bool = True) -> str:
    """The same masking for plain text (file names, the extracted text): each enabled
    entity becomes its label."""
    hits = []
    for e in entities:
        if e.get("enabled", True):
            hits += [(a, b, e["label"]) for a, b in finds(s, e)]
    out, pos = [], 0
    for a, b, label in sorted(hits, key=lambda h: (h[0], -(h[1] - h[0]))):
        if a < pos:
            continue                       # inside a longer match already replaced
        out.append(s[pos:a])
        out.append(f"[{label}]" if bracket else label)
        pos = b
    out.append(s[pos:])
    return "".join(out)


def apply(src_pdf: str, out_pdf: str, boxes: list[dict], entities: list[dict]) -> None:
    labels = {e["id"]: e["label"] for e in entities}
    enabled = {e["id"] for e in entities if e["enabled"]}
    doc = fitz.open(src_pdf)
    by_page: dict[int, list[dict]] = {}
    for b in boxes:
        if b["enabled"] and (b["entity"] is None or b["entity"] in enabled):
            by_page.setdefault(b["page"], []).append(b)
    for page in doc:
        # comments can carry names too. Delete from the front: deleting a comment also deletes
        # its popup, so a list made beforehand would hold annotations that no longer exist.
        for _ in range(100_000):
            a = page.first_annot
            if a is None:
                break
            page.delete_annot(a)
        for b in by_page.get(page.number, []):
            r = fitz.Rect(b["rect"])
            label = labels.get(b["entity"], b.get("label") or "MASK")
            fs = max(3.5, min(8.0, r.height * 0.62))
            page.add_redact_annot(r, text=label if fitz.get_text_length(label, "helv", fs) <= r.width else "",
                                  fontname="helv", fontsize=fs, text_color=(1, 1, 1),
                                  fill=(0.08, 0.08, 0.09), align=fitz.TEXT_ALIGN_CENTER)
        page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_PIXELS)
    doc.set_metadata({})
    doc.del_xml_metadata()
    for name in doc.embfile_names():
        doc.embfile_del(name)
    doc.save(out_pdf, garbage=4, deflate=True, clean=True)
    doc.close()


def verify(masked_pdf: str, entities: list[dict], ocr_pages: set[int]) -> list[dict]:
    """Names still readable in the masked PDF -> [{entity, page}] (empty = clean)."""
    from .layout import OCR_DPI, from_ocr_image, from_text_layer
    leaks = []
    doc = fitz.open(masked_pdf)
    for page in doc:
        pt = from_text_layer(page)
        if page.number in ocr_pages:                   # read the masked picture again too
            pix = page.get_pixmap(dpi=OCR_DPI)
            pt.text += "\n" + from_ocr_image(pix.tobytes("png"), 72.0 / OCR_DPI).text
        for e in entities:
            if e["enabled"] and any(find(pt.text, n) for n in [e["text"], *e.get("also", [])]):
                leaks.append({"entity": e["id"], "page": page.number})
    doc.close()
    return leaks
