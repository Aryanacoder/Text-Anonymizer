"""The masking engine without the LLM: patterns, matching, file names, and that a masked
PDF really no longer contains the hidden text."""

import fitz
import pytest

from textanon import detect, layout, mask, profiles
from textanon.detect import Span


@pytest.fixture(autouse=True)
def general_profile():
    profiles.use("general")
    yield
    profiles.use("general")


@pytest.fixture
def maritime():
    return profiles.use("maritime")


def kinds(text):
    return {(s.type, s.text) for s in detect.pattern_spans(text)}


def test_contact_patterns():
    got = kinds("TEL: 03-1234-5678 / FAX 06(6123)4567  携帯 090-1111-2222  mail taro.yamada@example.co.jp "
                "〒530-0001 大阪府大阪市北区梅田1-2-3  Tel +81 3 1234 5678")
    assert ("phone", "03-1234-5678") in got
    assert ("phone", "06(6123)4567") in got
    assert ("phone", "090-1111-2222") in got
    assert ("email", "taro.yamada@example.co.jp") in got
    assert ("address", "〒530-0001") in got
    assert any(t == "address" and s.startswith("大阪府大阪市北区梅田1-2") for t, s in got)


def test_ages_and_companies():
    got = kinds("店長 45歳, Age: 52. 架空計装株式会社 と 株式会社テストケイキ、Demo Trading Pte Ltd. "
                "and SAMPLE KEISO CO., LTD.")
    assert ("age", "45歳") in got and ("age", "Age: 52") in got
    assert ("company", "架空計装株式会社") in got
    assert ("company", "株式会社テストケイキ") in got
    assert any(t == "company" and "Demo Trading Pte Ltd." in s for t, s in got)
    assert any(t == "company" and "SAMPLE KEISO CO., LTD." in s for t, s in got)


def test_general_profile_knows_nothing_about_ships():
    got = kinds("IMO No. 9000001, S.NO.901, 今治造船, 尾道812")
    assert not any(t in ("ship", "shipyard") for t, _ in got)
    assert "ship" not in detect.types() and "person" in detect.types()


def test_maritime_profile_adds_ships_hulls_and_yards(maritime):
    got = kinds("IMO No. 9000001, S.NO.901, 第1234番船, 今治造船, Demo Line Pte Ltd.")
    assert ("id", "IMO No. 9000001") in got
    assert ("ship", "S.NO.901") in got and ("ship", "第1234番船") in got
    assert ("company", "今治造船") in got
    assert {"ship", "shipyard"} <= detect.types()
    assert detect.keep(Span("ClassNK", "company")) and detect.keep(Span("船長", "person"))
    assert detect.clean("M/T Coral Horizon", "ship") == "Coral Horizon"
    assert detect.clean("Capt. John Smith", "person") == "John Smith"


def test_addressed_names_but_not_roles():
    got = {s for t, s in kinds("購買松本殿、加藤様、テストケイキ殿、各位殿、担当者様、皆様、山田太郎様") if t == "name"}
    assert {"松本", "加藤", "テストケイキ", "山田太郎"} <= got
    assert not got & {"各位", "担当者", "皆"}


def test_model_codes_dates_and_roles_stay():
    spans = [Span("AB-1200", "company", "llm"), Span("担当者", "person"), Span("2013", "company")]
    assert all(detect.keep(s) for s in spans)
    assert not detect.keep(Span("テストケイキ", "company"))
    assert not detect.pattern_spans("2013年8月8日 平成25年10月10日")  # dates are kept


def test_owner_and_keep_list_from_a_custom_pack():
    profiles.BUILTIN["acme-test"] = {"owner": "Acme: Acme Corporation, アクメ", "keep": ["ISO 9001"],
                                     "types": {"project": "internal project code names"},
                                     "patterns": [("id", r"\b(EMP-\d{5})\b")], "roles": ["plant manager"]}
    try:
        profiles.use("acme-test")
        assert detect.keep(Span("Acme Corporation", "company"))
        assert detect.keep(Span("ACME CORPORATION 東京支店", "company"))     # the owner's own branch
        assert not detect.keep(Span("Acme Taro", "person"))              # a person stays hidden
        assert detect.keep(Span("iso 9001", "company")) and detect.keep(Span("Plant Manager", "person"))
        assert ("id", "EMP-12345") in kinds("badge EMP-12345")
        assert "project" in detect.types()
        prompt = detect.system_prompt()
        assert "- project: internal project code names" in prompt and "Acme: Acme Corporation" in prompt
        assert mask.make_entities([Span("Blue Falcon", "project")])[0]["label"] == "PROJECT 1"
    finally:
        del profiles.BUILTIN["acme-test"]


def test_prompt_without_owner_has_no_empty_brackets():
    prompt = detect.system_prompt()
    assert "()" not in prompt and "{owner}" not in prompt and "shipyard" not in prompt


def test_clean_drops_honorifics_and_prefixes():
    assert detect.clean("テストケイキ殿", "company") == "テストケイキ"
    assert detect.clean("Dr. John Smith", "person") == "John Smith"
    assert detect.clean("Mrs Jane Doe", "person") == "Jane Doe"


def test_find_ignores_width_case_spaces_and_one_typo_in_long_names():
    assert mask.find("ＮＯＫＥＮ and Ｎｏｋｅｎ", "noken") == [(0, 5), (10, 15)]
    assert mask.find("Tank level", "Tan") == []                       # whole words only
    assert mask.find("中 村    功 様", "中村功")
    text = "TK051 Coral HoriznFO DO tank"
    assert mask.find(text, "Coral Horizon") == []
    assert mask.find(text, "Coral Horizon", fuzzy=True)              # one letter missing


def test_file_names_are_masked_with_labels(maritime):
    ents = mask.make_entities([Span("JMU津", "shipyard", "llm"), Span("S.NO.901", "ship", "pattern"),
                               Span("Coral Horizon", "ship", "llm")])
    assert mask.mask_string("JMU津S.NO.901　報告書.pdf", ents) == "[SHIPYARD 1][SHIP 1]　報告書.pdf"
    assert "Coral" not in mask.mask_string("TK051 Coral HoriznFO.pdf", ents)


def _pdf(tmp_path, lines):
    doc = fitz.open()
    page = doc.new_page()
    y = 72
    for s in lines:
        page.insert_text((72, y), s, fontname="japan", fontsize=11)
        y += 20
    page.add_text_annot((300, 300), "comment by Yamada")
    doc.set_metadata({"author": "Taro Yamada"})
    path = tmp_path / "in.pdf"
    doc.save(path)
    return path


def test_masked_pdf_really_drops_the_text(tmp_path):
    src = _pdf(tmp_path, ["Report for project OCEAN STAR", "担当: 山田太郎様 TEL 03-1234-5678",
                          "Model AB-1200, 2013年8月8日"])
    d = fitz.open(src)
    pages = [layout.page_text(p, ocr_all=False) for p in d]
    spans = detect.detect([p.text for p in pages], use_llm=False) + [Span("OCEAN STAR", "project")]
    ents = mask.make_entities(spans)
    boxes = mask.locate(ents, pages)
    out = tmp_path / "out.pdf"
    mask.apply(str(src), str(out), boxes, ents)
    m = fitz.open(out)
    text = m[0].get_text()
    assert "OCEAN STAR" not in text and "03-1234-5678" not in text and "山田太郎" not in text
    assert "AB-1200" in text and "2013年8月8日" in text                # kept
    assert not list(m[0].annots()) and not m.metadata.get("author")  # comments, metadata gone
    assert mask.verify(str(out), ents, set()) == []


def test_blank_area_is_not_sent_to_the_picture_model():
    from textanon import jobs
    d = fitz.open()
    page = d.new_page()
    page.insert_text((72, 100), "Signature here", fontsize=14)
    empty = page.get_pixmap(dpi=150, clip=fitz.Rect(72, 300, 300, 340))
    inked = page.get_pixmap(dpi=150, clip=fitz.Rect(70, 86, 190, 104))
    assert jobs._blank(empty)
    assert not jobs._blank(inked)


def test_text_in_rect_ocr_fallback_takes_a_float_dpi_safely():
    d = fitz.open()
    page = d.new_page()
    page.insert_text((72, 100), "HELLO", fontsize=20)
    # no PageText given -> OCR path (used for scans); must not crash on the DPI
    got = layout.text_in_rect(page, fitz.Rect(60, 75, 200, 110), None)
    assert "HELLO" in got.upper().replace(" ", "")


def test_shipyard_and_hull_number_in_subjects_and_file_names(maritime):
    got = kinds("Subject: FW: 尾道812　1ラインエアーパージ")
    assert ("ship", "尾道812") in got and ("shipyard", "尾道") in got
    got = kinds("尾道_812 みなと丸_20200115")
    assert ("ship", "尾道_812") in got
    assert not any(t == "shipyard" for t, _ in kinds("大島さんに連絡"))   # no hull number: a surname


def test_given_name_after_a_found_family_name():
    spans = [detect.Span("森田", "person", "llm"), detect.Span("田村", "person", "llm")]
    full = {s.text for s in detect.full_names(spans, ["技術部　装置設計課\n　森田 花子 <x@y.jp>\n田村課長様"])}
    assert "森田 花子" in full
    assert not any(t.startswith("田村") for t in full)        # 課長 is a role, not a given name


def test_mail_header_words_are_not_companies():
    assert not any(t == "company" and "From" in s for t, s in kinds("From\n（株）架空製作所 From（株）"))


def test_company_short_form_shares_the_label():
    assert detect.company_core("Example Trading Co., Ltd.") == "Example Trading"
    assert detect.company_core("サンプル商事株式会社") == "サンプル商事"
    assert detect.company_core("ABC Ltd.") == ""                 # too short to hide everywhere
    spans = detect.detect(["To: Example Trading Co., Ltd."], use_llm=False)
    ents = mask.make_entities(spans)
    assert mask.mask_string("report_Example Trading", ents) == "report_[COMPANY 1]"


def test_company_prefix_form_only_where_a_name_starts():
    texts = ["サンプル商事株式会社　工務部", "架空工業株式会社 建造"]
    got = {s.text for s in detect.detect(texts, use_llm=False)}
    assert not any("工務部" in g or "建造" in g for g in got)


def test_bare_numbers_are_never_hidden_as_ages():
    got = {s.text for s in detect.detect(["Applicant (Age: 52), room No. 52"], use_llm=False)}
    assert "52" not in got and any("52" in g for g in got)
    assert detect.keep(Span("45", "age", "llm"))


def test_address_keeps_its_house_number():
    s = detect.widen_addresses([Span("Harbor Street, Kobe", "address")], ["Attn: 4-5-6 Harbor Street, Kobe"])
    assert s[0].text == "4-5-6 Harbor Street, Kobe"


def test_short_form_is_one_entity_and_nested_matches_get_no_second_box():
    text = "built by Sample Builders Co., Ltd.; mail j.doe@sample-builders.test; Sample Builders again"
    pt = layout.PageText(text, [(i * 5.0, 0.0, i * 5.0 + 5, 10.0) for i in range(len(text))], [0] * len(text))
    spans = [Span("j.doe@sample-builders.test", "email", "pattern"),
             Span("Sample Builders Co., Ltd.", "company", "llm"), Span("Sample Builders", "company", "alias")]
    ents = mask.make_entities(spans)
    assert [e["label"] for e in ents] == ["EMAIL 1", "COMPANY 1"]
    assert ents[1]["also"] == ["Sample Builders"]
    boxes = mask.locate(ents, [pt])
    assert ents[1]["count"] == 2 and ents[0]["count"] == 1      # not inside the e-mail, not twice
    assert len({b["entity"] for b in boxes}) == 2


def test_mail_display_names_and_surnames_after_a_title():
    text = "From\nKenji Morimoto <k.morimoto@example-sample.test>\n差出人: 山田 太郎 <yamada@example.test>\n" \
           "Dear Mr. Hartley,\nas agreed with Daniel Hartley ... Brown cable, Ms. Jane Brown"
    spans = detect.detect([text], use_llm=False)
    got = {(s.type, s.text) for s in spans}
    assert ("person", "Kenji Morimoto") in got and ("person", "山田 太郎") in got
    extra = [Span("Daniel Hartley", "person", "llm"), Span("Jane Brown", "person", "llm")]
    spans = detect.detect([text], use_llm=False) + extra
    assert detect.surname("Daniel Hartley", text) == "Hartley"
    assert detect.surname("Jane Brown", text) == ""          # "Ms. Jane Brown": the title is before the full name only
    ents = mask.make_entities(extra + [Span("Hartley", "person", "alias")])
    assert len(ents) == 2 and ents[0]["also"] == ["Hartley"]
    assert mask.mask_string("Dear Mr. Hartley,", ents) == "Dear Mr. [PERSON 1],"


def test_company_name_stays_on_one_line():
    got = kinds("3. Follow-up\nRiverside Property Management Co., Ltd wants the same check")
    assert ("company", "Riverside Property Management Co., Ltd") in got
    assert not any("Follow" in s for _, s in got)


def test_a_pack_can_build_on_another_once():
    profiles.BUILTIN["yard-test"] = {"base": "maritime", "owner": "Yardco: Yardco Ltd."}
    try:
        p = profiles.use("yard-test")
        assert p.names == ["general", "maritime", "yard-test"]
        assert len(p.patterns) == len(profiles.MARITIME["patterns"])        # merged once, not twice
        assert {"ship", "shipyard"} <= detect.types() and p.owner.startswith("Yardco")
        assert profiles.use("maritime,yard-test").names == ["general", "maritime", "yard-test"]
    finally:
        del profiles.BUILTIN["yard-test"]
