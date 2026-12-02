"""Minimal client for a running `textanon serve` (standard library only).

    python examples/client.py report.pdf            -> report.masked.md / .json / .pdf next to it
    TEXTANON_URL=http://my-server:8092 TEXTANON_API_TOKEN=... python examples/client.py mail.msg
"""

import json
import mimetypes
import os
import sys
import urllib.request
import uuid
from pathlib import Path

URL = os.environ.get("TEXTANON_URL", "http://127.0.0.1:8092").rstrip("/")
TOKEN = os.environ.get("TEXTANON_API_TOKEN", "")


def _post(path: str, body: bytes, ctype: str) -> bytes:
    req = urllib.request.Request(URL + path, data=body, method="POST", headers={"Content-Type": ctype})
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=900) as r:
        return r.read()


def anonymize_file(path: str, fmt: str = "json") -> bytes:
    """fmt: "json" (pages, chunks, labels), "md" (Markdown) or "pdf" (masked PDF)."""
    b = uuid.uuid4().hex
    p = Path(path)
    ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
    body = (f'--{b}\r\nContent-Disposition: form-data; name="format"\r\n\r\n{fmt}\r\n'
            f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="{p.name}"\r\n'
            f"Content-Type: {ctype}\r\n\r\n").encode() + p.read_bytes() + f"\r\n--{b}--\r\n".encode()
    return _post("/api/anonymize", body, f"multipart/form-data; boundary={b}")


def anonymize_text(text: str) -> dict:
    return json.loads(_post("/api/anonymize/text", json.dumps({"text": text}).encode(), "application/json"))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(anonymize_text("Dr. John Smith of Example Trading Co., Ltd. called 090-1234-5678")["masked"])
        sys.exit(0)
    src = Path(sys.argv[1])
    res = json.loads(anonymize_file(src, "json"))
    print("masked name:", res["masked_name"], "| hidden:", res["stats"], "| still readable:", res["check"])
    for fmt in ("md", "json", "pdf"):
        out = src.with_name(src.stem + ".masked." + fmt)
        out.write_bytes(anonymize_file(src, fmt) if fmt != "json" else json.dumps(res, ensure_ascii=False, indent=1).encode())
        print("wrote", out)
