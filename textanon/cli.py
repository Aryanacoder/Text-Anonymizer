"""Command line.

  textanon mask FILE_OR_FOLDER ... -o OUT [--format pdf,md,json] [-j 4] [--no-llm]
        A folder is mirrored: OUT/<same sub-folders>/<masked file name>.pdf|.md|.json
        Batches resume where they stopped (a manifest of what is done is kept OUTSIDE the
        output folder, in ~/.textanon/batches/, because it lists the original file names).
  textanon text "Dr. John Smith, Example Trading Co., Ltd."  (or pipe text in)  [--json]
  textanon serve [--host 127.0.0.1] [--port 8092]          review app + HTTP API
  textanon mcp                                             MCP server (stdio) for AI agents
  textanon check                                           which model is configured; one test call
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from pathlib import Path


def _work(src: str, name: str, formats: tuple, use_llm: bool) -> dict:
    from . import pipeline
    r = pipeline.anonymize_file(src, None, formats, use_llm, None, name)
    return {k: r[k] for k in ("masked_name", "pages", "stats", "leaks", "markdown", "json", "pdf_bytes")}


def _unique(folder: Path, stem: str, formats: tuple, taken: set) -> str:
    n, s = 1, stem
    while s.lower() in taken or any((folder / f"{s}.{f}").exists() for f in formats):
        n += 1
        s = f"{stem} ({n})"
    taken.add(s.lower())
    return s


def cmd_mask(a) -> int:
    from . import doc, pipeline
    formats = tuple(f.strip() for f in a.format.split(",") if f.strip())
    out = Path(a.output).resolve()
    jobs: list[tuple[Path, Path]] = []            # (source file, output folder)
    skipped = 0
    for raw in a.paths:
        src = Path(raw).resolve()
        if src.is_dir():
            for f in sorted(src.rglob("*")):
                if f.is_file() and not f.name.startswith(("~$", "._", ".~lock")):   # Office lock files, Mac metadata
                    if f.suffix.lower() in doc.SUPPORTED:
                        jobs.append((f, out / f.parent.relative_to(src)))
                    else:
                        skipped += 1
        elif src.suffix.lower() in doc.SUPPORTED:
            jobs.append((src, out))
        else:
            skipped += 1
    key = hashlib.sha1(("|".join(sorted(map(str, a.paths))) + "|" + str(out)).encode()).hexdigest()[:12]
    manifest = Path(a.manifest) if a.manifest else Path.home() / ".textanon" / "batches" / f"{key}.jsonl"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if manifest.exists():
        for line in manifest.read_text("utf-8").splitlines():
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if rec.get("status") in ("done", "error") and not (a.retry_errors and rec["status"] == "error"):
                done.add(rec["src"])
    todo = [(s, o) for s, o in jobs if str(s) not in done]
    print(f"{len(jobs)} files ({skipped} of other types skipped), {len(jobs) - len(todo)} already done, "
          f"{len(todo)} to go -> {out}\nmanifest: {manifest}", file=sys.stderr)
    taken: dict[Path, set] = {}
    t0, n_ok, n_err, pages = time.time(), 0, 0, 0
    log = manifest.open("a", encoding="utf-8")

    def record(src: Path, folder: Path, r: dict | None, err: str = "") -> None:
        nonlocal n_ok, n_err, pages
        rec = {"src": str(src), "time": round(time.time())}
        if r is None:
            n_err += 1
            rec.update(status="error", error=err[:300])
        else:
            folder.mkdir(parents=True, exist_ok=True)
            stem = _unique(folder, pipeline.out_stem(r["masked_name"]), formats, taken.setdefault(folder, set()))
            if "pdf" in formats and r["pdf_bytes"]:
                (folder / f"{stem}.pdf").write_bytes(r["pdf_bytes"])
            if "md" in formats:
                (folder / f"{stem}.md").write_text(r["markdown"], "utf-8")
            if "json" in formats:
                (folder / f"{stem}.json").write_text(json.dumps(r["json"], ensure_ascii=False, indent=1), "utf-8")
            n_ok += 1
            pages += r["pages"]
            rec.update(status="done", out=str((folder / stem).relative_to(out)), pages=r["pages"],
                       stats=r["stats"], leaks=r["leaks"])
        log.write(json.dumps(rec, ensure_ascii=False) + "\n")
        log.flush()
        k = n_ok + n_err
        rate = k / max(time.time() - t0, 1e-6)
        eta = (len(todo) - k) / rate if rate else 0
        print(f"\r[{k}/{len(todo)}] ok {n_ok} err {n_err} · {pages} pages · {rate * 3600:.0f} files/h · "
              f"eta {eta / 3600:.1f} h   ", end="", file=sys.stderr, flush=True)

    if a.jobs <= 1:
        for src, folder in todo:
            try:
                record(src, folder, _work(str(src), src.name, formats, not a.no_llm))
            except Exception as e:  # one bad file never stops a batch
                record(src, folder, None, f"{type(e).__name__}: {e}")
    else:
        with ProcessPoolExecutor(a.jobs) as ex:
            it = iter(todo)
            running = {}
            while True:
                while len(running) < a.jobs * 2:
                    nxt = next(it, None)
                    if nxt is None:
                        break
                    running[ex.submit(_work, str(nxt[0]), nxt[0].name, formats, not a.no_llm)] = nxt
                if not running:
                    break
                fin, _ = wait(running, return_when=FIRST_COMPLETED)
                for f in fin:
                    src, folder = running.pop(f)
                    try:
                        record(src, folder, f.result())
                    except Exception as e:
                        record(src, folder, None, f"{type(e).__name__}: {e}")
    log.close()
    print(f"\ndone: {n_ok} masked, {n_err} failed, {skipped} not supported -> {out}", file=sys.stderr)
    return 0 if not n_err else 2


def cmd_text(a) -> int:
    from . import pipeline
    text = " ".join(a.text) if a.text else sys.stdin.read()
    r = pipeline.anonymize_text(text, not a.no_llm)
    print(json.dumps(r, ensure_ascii=False, indent=1) if a.json else r["masked"])
    return 0


def cmd_serve(a) -> int:
    import uvicorn
    uvicorn.run("textanon.server:app", host=a.host, port=a.port)
    return 0


def cmd_mcp(a) -> int:
    from .mcp_server import main
    main()
    return 0


def cmd_check(a) -> int:
    from . import llm, pipeline, profiles
    print(json.dumps({**llm.describe(), "profile": profiles.describe()}, indent=1, ensure_ascii=False))
    if not llm.enabled():
        print("no model configured: patterns only")
        return 0
    try:
        r = pipeline.anonymize_text("Dr. John Smith of Example Trading Co., Ltd. (Springfield) "
                                    "called 山田太郎様 at 03-1234-5678.")
    except Exception as e:                       # noqa: BLE001 -- say what is wrong, no traceback
        print(f"the model did not answer: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    print(r["masked"])
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="textanon", description="Text Anonymizer")
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("mask", help="mask files or folders")
    m.add_argument("paths", nargs="+")
    m.add_argument("-o", "--output", required=True)
    m.add_argument("--format", default="pdf,md", help="any of pdf,md,json (default pdf,md)")
    m.add_argument("-j", "--jobs", type=int, default=1, help="files in parallel")
    m.add_argument("--no-llm", action="store_true", help="patterns only")
    m.add_argument("--manifest", help="where to keep the resume list")
    m.add_argument("--retry-errors", action="store_true")
    m.set_defaults(fn=cmd_mask)
    t = sub.add_parser("text", help="mask text (argument or stdin)")
    t.add_argument("text", nargs="*")
    t.add_argument("--json", action="store_true")
    t.add_argument("--no-llm", action="store_true")
    t.set_defaults(fn=cmd_text)
    s = sub.add_parser("serve", help="review app + HTTP API")
    s.add_argument("--host", default=os.environ.get("TEXTANON_HOST", "127.0.0.1"))
    s.add_argument("--port", type=int, default=int(os.environ.get("TEXTANON_PORT", "8092")))
    s.set_defaults(fn=cmd_serve)
    sub.add_parser("mcp", help="MCP server on stdio").set_defaults(fn=cmd_mcp)
    sub.add_parser("check", help="test the configured model").set_defaults(fn=cmd_check)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
