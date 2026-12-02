"""LLM-ready output: the masked document as Markdown or JSON.

The text is rebuilt from every character's position (text layer AND OCR), so scanned pages,
logos and stamps are included. A character that sits under a mask box becomes that box's
label ("[PERSON 1]"); a final pass replaces any remaining mention of a hidden name by text,
so nothing that is hidden in the PDF can be read in the Markdown/JSON.

The original names are never written to these outputs.
"""

from __future__ import annotations

import re

import fitz

from .layout import PageText
from .mask import mask_string

CHUNK = 1200   # characters per chunk in the JSON (for RAG indexing)


def _covering(boxes: list[dict], labels: dict) -> list[tuple[fitz.Rect, str]]:
    return [(fitz.Rect(b["rect"]), labels[b["entity"]]) for b in boxes if b["entity"] in labels]


def masked_texts(pages: list[PageText], boxes: list[dict], entities: list[dict]) -> list[str]:
    """Each page's text with every masked span replaced by its [LABEL]."""
    on = {e["id"]: e for e in entities if e.get("enabled", True)}
    labels = {i: e["label"] for i, e in on.items()}
    by_page: dict[int, list[dict]] = {}
    for b in boxes:
        if b.get("enabled", True) and b["entity"] in on:
            by_page.setdefault(b["page"], []).append(b)
    named = [e for e in on.values() if e.get("text") and e["type"] not in ("region",)]
    out = []
    for p, pt in enumerate(pages):
        cover = _covering(by_page.get(p, []), labels)
        parts: list[str] = []
        last = None
        for ch, box in zip(pt.text, pt.boxes):
            label = None
            if box is not None and cover:
                cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
                for r, lb in cover:
                    if r.x0 <= cx <= r.x1 and r.y0 <= cy <= r.y1:
                        label = lb
                        break
            if label is None:
                parts.append(ch)
                last = None
            elif label != last:
                parts.append(f"[{label}]")
                last = label
        text = mask_string("".join(parts), named)       # safety net by text
        text = re.sub(r"[ \t]+\n", "\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        out.append(text)
    return out


def summary(entities: list[dict]) -> list[dict]:
    """Labels and types only -- never the original text."""
    out: dict[str, dict] = {}      # a long and a short form of one name share a label
    for e in entities:
        if e.get("enabled", True) and e.get("count", 0):
            r = out.setdefault(e["label"], {"label": e["label"], "type": e["type"], "occurrences": 0})
            r["occurrences"] += e["count"]
    return list(out.values())


def to_markdown(masked_name: str, texts: list[str], entities: list[dict], pages_meta=None) -> str:
    stats: dict[str, int] = {}
    for e in summary(entities):
        stats[e["type"]] = stats.get(e["type"], 0) + 1
    head = ["---", f"source: {masked_name}", f"pages: {len(texts)}",
            "masked: {" + ", ".join(f"{k}: {v}" for k, v in sorted(stats.items())) + "}",
            "generator: Text Anonymizer", "---", "", f"# {masked_name}", ""]
    body = []
    for i, t in enumerate(texts, 1):
        src = f" <!-- {pages_meta[i - 1]} -->" if pages_meta else ""
        body += [f"## Page {i}{src}", "", t or "_(no text on this page)_", ""]
    return "\n".join(head + body).rstrip() + "\n"


def chunks(texts: list[str], size: int = CHUNK) -> list[dict]:
    """Paragraph-aligned pieces of about `size` characters, each with its page number."""
    out = []
    for p, t in enumerate(texts, 1):
        buf = ""
        for para in re.split(r"\n{2,}|\n", t):
            if buf and len(buf) + len(para) + 1 > size:
                out.append({"id": len(out) + 1, "page": p, "text": buf.strip()})
                buf = ""
            buf += para + "\n"
            while len(buf) > size * 1.5:                       # one very long line
                out.append({"id": len(out) + 1, "page": p, "text": buf[:size].strip()})
                buf = buf[size:]
        if buf.strip():
            out.append({"id": len(out) + 1, "page": p, "text": buf.strip()})
    return out


def to_json(masked_name: str, texts: list[str], entities: list[dict], sources=None,
            leaks: int = 0) -> dict:
    return {
        "document": masked_name,
        "generator": "Text Anonymizer",
        "pages": [{"page": i, "text": t, **({"source": sources[i - 1]} if sources else {})}
                  for i, t in enumerate(texts, 1)],
        "entities": summary(entities),
        "chunks": chunks(texts),
        "check": {"still_readable": leaks},
    }


__all__ = ["masked_texts", "to_markdown", "to_json", "chunks", "summary"]
