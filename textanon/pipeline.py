"""The whole pipeline in one call -- used by the CLI, the MCP server, the one-shot HTTP API,
folder batches and the review app.

    any file --> PDF --> text + character boxes (text layer / OCR)
             --> names found (patterns + LLM) --> keep filter --> labels
             --> real redaction --> re-check --> masked PDF / Markdown / JSON

    from textanon import pipeline
    r = pipeline.anonymize_file("report.pdf", "out/", formats=("pdf", "md", "json"))
    r["markdown"], r["files"], r["stats"]

    pipeline.anonymize_text("Dr. John Smith of Example Trading Co., Ltd., tel 03-1234-5678")
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Callable

import fitz

from . import detect, doc, export, layout, mask

FORMATS = ("pdf", "md", "json")
# Pages of these kinds are already complete text after conversion; OCR'ing them too would
# only cost time. PDFs and images get the full OCR pass (logos, stamps, scans).
_NO_EXTRA_OCR = doc.MAIL | doc.TEXT | (doc.OFFICE if os.environ.get("TEXTANON_OCR_OFFICE", "0") != "1" else set())


def out_stem(masked_name: str) -> str:
    """'report.pdf' -> 'report'; 'mail.msg' -> 'mail.msg' (so report.pdf and report.xls in one
    folder do not overwrite each other)."""
    p = Path(masked_name)
    return p.stem if p.suffix.lower() == ".pdf" else p.name


def ocr_all_for(name: str) -> bool:
    return layout.OCR_ALL and Path(name).suffix.lower() not in _NO_EXTRA_OCR


def read_pages(pdf: Path, ocr_all: bool, on_page: Callable[[fitz.Page, int], None] | None = None
               ) -> list[layout.PageText]:
    d = fitz.open(pdf)
    pages = []
    for page in d:
        pages.append(layout.page_text(page, ocr_all=ocr_all))
        if on_page:
            on_page(page, len(d))
    d.close()
    return pages


def find(pages: list[layout.PageText], name: str, use_llm: bool = True) -> tuple[list[dict], list[dict]]:
    """Entities (one per distinct name, labelled) and the boxes of every occurrence."""
    spans = detect.detect([t.text for t in pages], use_llm=use_llm, file_name=Path(name).stem)
    entities = mask.make_entities(spans)
    boxes = mask.locate(entities, pages)
    for e in entities:                     # names only in the file name still count
        if not e["count"] and mask.finds(Path(name).stem, e):
            e["count"] = 1
    return entities, boxes


def redact(orig: Path, out: Path, pages: list[layout.PageText], entities: list[dict],
           boxes: list[dict], only_pages: set[int] | None = None) -> list[dict]:
    """Write the masked PDF and return what the re-check could still read."""
    mask.apply(str(orig), str(out), boxes, entities)
    ocr_pages = {i for i, t in enumerate(pages) if "ocr" in t.source}
    return mask.verify(str(out), entities, ocr_pages if only_pages is None else ocr_pages & only_pages)


def stats(entities: list[dict]) -> dict:
    out: dict[str, int] = {}
    for e in entities:
        if e["enabled"] and e["count"]:
            out[e["type"]] = out.get(e["type"], 0) + 1
    return out


def anonymize_file(src: str | Path, out_dir: str | Path | None = None, formats=FORMATS,
                   use_llm: bool = True, ocr_all: bool | None = None, name: str | None = None,
                   keep_name: bool = False) -> dict:
    """Mask one file. Writes the chosen formats to `out_dir` (if given) under the MASKED
    file name, and returns {masked_name, stats, leaks, markdown, json, files}."""
    src = Path(src)
    name = name or src.name
    if Path(name).suffix.lower() not in doc.SUPPORTED:
        raise doc.Unsupported(Path(name).suffix.lower())
    with tempfile.TemporaryDirectory(prefix="textanon-") as tmp:
        tmp = Path(tmp)
        orig, masked = tmp / "orig.pdf", tmp / "masked.pdf"
        doc.to_pdf(src, orig)
        pages = read_pages(orig, ocr_all_for(name) if ocr_all is None else ocr_all)
        entities, boxes = find(pages, name, use_llm)
        leaks = redact(orig, masked, pages, entities, boxes)
        masked_name = name if keep_name else mask.mask_string(name, entities)
        texts = export.masked_texts(pages, boxes, entities)
        sources = [t.source for t in pages]
        md = export.to_markdown(masked_name, texts, entities, sources)
        js = export.to_json(masked_name, texts, entities, sources, len(leaks))
        files = {}
        if out_dir is not None:
            out = Path(out_dir)
            out.mkdir(parents=True, exist_ok=True)
            stem = out_stem(masked_name)
            if "pdf" in formats:
                files["pdf"] = out / f"{stem}.pdf"
                files["pdf"].write_bytes(masked.read_bytes())
            if "md" in formats:
                files["md"] = out / f"{stem}.md"
                files["md"].write_text(md, "utf-8")
            if "json" in formats:
                files["json"] = out / f"{stem}.json"
                files["json"].write_text(json.dumps(js, ensure_ascii=False, indent=1), "utf-8")
            pdf_bytes = None
        else:
            pdf_bytes = masked.read_bytes() if "pdf" in formats else None
    return {"masked_name": masked_name, "pages": len(pages), "stats": stats(entities),
            "leaks": len(leaks), "markdown": md, "json": js,
            "files": {k: str(v) for k, v in files.items()}, "pdf_bytes": pdf_bytes}


def anonymize_text(text: str, use_llm: bool = True) -> dict:
    """Mask plain text (a chat message, an e-mail body, a prompt before it goes to an LLM)."""
    spans = detect.detect([text], use_llm=use_llm)
    entities = mask.make_entities(spans)
    for e in entities:
        e["count"] = len(mask.finds(text, e))
    return {"masked": mask.mask_string(text, entities), "entities": export.summary(entities),
            "stats": stats(entities)}
