"""LLM-ready outputs, text masking, the model adapter, and the one-shot API -- all without
a model (patterns only), so they run anywhere."""

import json

import fitz

from textanon import export, llm, pipeline
from textanon.layout import from_text_layer


def _pdf(tmp_path, lines):
    d = fitz.open()
    page = d.new_page()
    y = 72
    for ln in lines:
        page.insert_text((72, y), ln, fontsize=11)
        y += 18
    f = tmp_path / "in.pdf"
    d.save(f)
    return f


def test_parse_json_tolerates_prose_and_fences():
    assert llm.parse_json('{"spans": []}') == {"spans": []}
    assert llm.parse_json('Here you go:\n```json\n{"spans": [{"text": "A B", "type": "person"}]}\n```')["spans"][0]["text"] == "A B"
    assert llm.parse_json("no json here") == {}
    assert llm.parse_json("[1, 2]") == {}


def test_markdown_and_json_carry_labels_never_names(tmp_path):
    f = _pdf(tmp_path, ["Report for Example Trading Co., Ltd.", "Call TEL: 03-1234-5678 or mail a.b@example.com",
                        "Example Trading Co., Ltd. will reply."])
    r = pipeline.anonymize_file(f, tmp_path / "out", ("pdf", "md", "json"), use_llm=False,
                                ocr_all=False, name="Example Trading Co., Ltd. report.pdf")
    md, js = r["markdown"], r["json"]
    for secret in ("Example Trading", "03-1234-5678", "a.b@example.com"):
        assert secret not in md
        assert secret not in json.dumps(js, ensure_ascii=False)
        assert secret not in r["masked_name"]
    assert "[COMPANY 1]" in md and "[PHONE 1]" in md and "[EMAIL 1]" in md
    assert md.count("[COMPANY 1]") >= 2                       # same name, same label
    assert js["pages"][0]["text"] and js["chunks"][0]["page"] == 1
    assert {e["type"] for e in js["entities"]} >= {"company", "phone", "email"}
    assert all("text" not in e for e in js["entities"])      # labels only
    names = sorted(p.name for p in (tmp_path / "out").iterdir())
    assert names == ["[COMPANY 1] report.json", "[COMPANY 1] report.md", "[COMPANY 1] report.pdf"]


def test_switched_off_entity_stays_readable_in_markdown(tmp_path):
    f = _pdf(tmp_path, ["Contact TEL: 06-6123-4567"])
    d = fitz.open(f)
    pages = [from_text_layer(d[0])]
    entities, boxes = pipeline.find(pages, "x.pdf", use_llm=False)
    entities[0]["enabled"] = False
    text = export.masked_texts(pages, boxes, entities)[0]
    assert "06-6123-4567" in text


def test_text_masking_without_a_model():
    r = pipeline.anonymize_text("Please call 山田様 at TEL 03-1111-2222 (yamada@example.co.jp).", use_llm=False)
    assert "03-1111-2222" not in r["masked"] and "yamada@example.co.jp" not in r["masked"]
    assert "山田" not in r["masked"]
    assert "[PHONE 1]" in r["masked"]


def test_output_names_keep_the_original_type_apart():
    assert pipeline.out_stem("report.pdf") == "report"
    assert pipeline.out_stem("report.xls") == "report.xls"
    assert pipeline.out_stem("[PERSON 1] mail.msg") == "[PERSON 1] mail.msg"


def test_chunks_cover_all_text():
    texts = ["a" * 50 + "\n" + "b" * 50, "c" * 3000]
    ch = export.chunks(texts, size=60)
    assert "".join(c["text"] for c in ch).replace("\n", "") == "a" * 50 + "b" * 50 + "c" * 3000
    assert {c["page"] for c in ch} == {1, 2}


def test_one_shot_api(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from textanon import server
    monkeypatch.setattr(server, "TOKEN", "s3cret")
    c = TestClient(server.app)
    f = _pdf(tmp_path, ["Invoice to Example Marine Pte. Ltd., TEL: 03-9999-8888"])
    files = {"file": ("inv.pdf", f.read_bytes(), "application/pdf")}
    assert c.post("/api/anonymize", files=files, data={"use_llm": "false"}).status_code == 401
    h = {"Authorization": "Bearer s3cret"}
    r = c.post("/api/anonymize", files=files, data={"use_llm": "false", "format": "json"}, headers=h)
    assert r.status_code == 200, r.text
    body = r.json()
    assert "03-9999-8888" not in json.dumps(body, ensure_ascii=False) and "[PHONE 1]" in body["markdown"]
    r = c.post("/api/anonymize", files=files, data={"use_llm": "false", "format": "pdf"}, headers=h)
    assert r.headers["content-type"] == "application/pdf" and r.content[:4] == b"%PDF"
    t = c.post("/api/anonymize/text", json={"text": "TEL 03-1234-5678", "use_llm": False}, headers=h).json()
    assert t["masked"] == "TEL [PHONE 1]"
    assert c.get("/api/health").json()["ok"]


def test_line_cache_sends_each_line_to_the_model_once(tmp_path, monkeypatch):
    from textanon import detect
    asked = []

    def fake(system, user, max_tokens=1200):
        asked.append(user)
        spans = [{"text": n, "type": "person"} for n in ("Taro Yamada", "Jane Doe") if n in user]
        return {"spans": spans}

    monkeypatch.setattr(detect, "CACHE", str(tmp_path / "cache.sqlite"))
    monkeypatch.setattr(detect, "_db", None)
    monkeypatch.setattr(llm, "PROVIDER", "openai")
    monkeypatch.setattr(llm, "complete_json", fake)
    sig = "Best regards,\nTaro Yamada\nService Dept."
    a = detect.detect(["Hello, the gauge is fixed.\n" + sig])
    b = detect.detect(["Jane Doe asked about the alarm.\n" + sig])     # signature already read
    assert {s.text for s in a} == {"Taro Yamada"}
    assert {s.text for s in b} == {"Taro Yamada", "Jane Doe"}
    assert len(asked) == 2 and "Taro Yamada" not in asked[1]          # only the new line went out
    monkeypatch.setattr(detect, "_db", None)


def test_brand_overlay_and_credit(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from textanon import server
    c = TestClient(server.app)
    b = c.get("/api/brand").json()
    assert b["name"] == "Text Anonymizer" and not b["credit"]["custom"]
    assert "person" in b["profile"]["types"] and "ship" not in b["profile"]["types"]
    (tmp_path / "brand.json").write_text('{"name": "Acme Redactor", "i18n": {"en": {"tagline": "for Acme"}}}',
                                         encoding="utf-8")
    (tmp_path / "mark.png").write_bytes(b"png")
    monkeypatch.setattr(server, "BRAND_DIRS", [tmp_path, server.WEB / "brand"])
    b = c.get("/api/brand").json()
    assert b["name"] == "Acme Redactor" and b["logo"] == "brand/logo.svg"       # the rest from the built-in
    assert b["i18n"]["en"]["tagline"] == "for Acme"
    assert b["credit"]["custom"] and "Text Anonymizer" in b["credit"]["text"]   # always credited
    assert c.get("/brand/mark.png").content == b"png"
    assert c.get("/brand/logo.svg").status_code == 200                          # falls back
    assert c.get("/brand/nope.css").status_code == 404
