"""Find what must be hidden. Two detectors, then a keep filter:

  patterns  things recognisable by FORM: phone / fax numbers, e-mail addresses, postal codes,
            ages ("45歳", "Age: 45"), company legal forms, Japanese street addresses, display
            names in mail headers -- plus whatever the active profile adds (profiles.py)
  LLM       names, read in context (the model you configure in llm.py -- Ollama, vLLM, Claude ...):
            people, companies, addresses and the profile's own types -- Japanese and English,
            OCR errors included
  keep      the document owner's own organisation, the profile's keep list, model codes, roles,
            bare numbers and dates stay visible

Every finding is a Span(text, type, detector). Where it is on the page is mask.py's job.
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from . import llm, profiles

WINDOW = int(os.environ.get("TEXTANON_LLM_WINDOW", "1800"))   # characters per LLM call
OVERLAP = 200
WORKERS = int(os.environ.get("TEXTANON_LLM_WORKERS", "6"))
# Batches: a line the model has already read (in any earlier document) is not sent again;
# its findings come from this SQLite file. E-mail threads repeat quoted history and
# signatures thousands of times, so this saves most of the model's work on a mail archive.
CACHE = os.environ.get("TEXTANON_LLM_CACHE", "")

FORM_TYPES = ("phone", "email", "id", "age", "name")


def types() -> set[str]:
    """Every type the active profile can report."""
    p = profiles.active()
    return set(p.types) | set(FORM_TYPES) | {t for t, _ in p.patterns}


@dataclass(frozen=True)
class Span:
    text: str
    type: str
    detector: str = "llm"


# ---------------------------------------------------------------- patterns (form only)
_PHONE_LABEL = r"(?:TEL|Tel|tel|FAX|Fax|fax|Phone|PHONE|Mobile|MOBILE|Mob|携帯|電話|ＴＥＬ|ＦＡＸ|ファックス|ﾌｧｯｸｽ|直通)"
PATTERNS: list[tuple[str, re.Pattern]] = [
    ("email", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    # a number after a TEL / FAX label
    ("phone", re.compile(_PHONE_LABEL + r"\s*(?:No\.?)?\s*[:：.]?\s*(\+?[\d０-９][\d０-９\-－‐ ()（）]{7,}[\d０-９])")),
    # international and Japanese forms without a label
    ("phone", re.compile(r"(?<![\w\-/.])(\+\d{1,3}[\s\-]?\(?\d{1,4}\)?[\s\-]?\d{2,4}[\s\-]?\d{3,4})(?![\w\-/])")),
    ("phone", re.compile(r"(?<![\w\-/.])(0\d{1,4}[\-－‐(（]\d{1,4}[\-－‐)）]\d{3,4})(?![\w\-/])")),
    ("address", re.compile(r"(〒\s?\d{3}[\-－‐]?\d{4})")),
    ("address", re.compile(
        r"((?:北海道|東京都|大阪府|京都府|(?:青森|岩手|宮城|秋田|山形|福島|茨城|栃木|群馬|埼玉|千葉|神奈川|新潟|富山|石川|福井|山梨|長野|岐阜|静岡|愛知|三重|滋賀|兵庫|奈良|和歌山|鳥取|島根|岡山|広島|山口|徳島|香川|愛媛|高知|福岡|佐賀|長崎|熊本|大分|宮崎|鹿児島|沖縄)県)"
        r"[^\s、,。（）()]{1,30}?(?:\d+[\-－‐]\d+(?:[\-－‐]\d+)?|[0-9０-９一二三四五六七八九十]+丁目[0-9０-９\-－‐番号の]*|\d+番地?\d*号?))")),
    ("age", re.compile(r"(?<![\d.])(\d{1,3}\s?(?:歳|才))")),
    # the label is part of the span: a bare "52" would hide every other 52 in the document
    ("age", re.compile(r"((?:\bAge|\bAGE|年齢)\s*[:：]?\s*\d{1,3})\b")),
    # company forms: 〇〇株式会社, 株式会社〇〇, (株)〇〇, ... Co., Ltd.
    # 株式会社〇〇 -- only where a name starts (not "サンプル海運株式会社　工務部")
    ("company", re.compile(r"(?<![一-龥々ァ-ヴーぁ-んA-Za-z0-9])((?:株式会社|有限会社|合同会社|\(株\)|（株）)[ 　]?[一-龥々ァ-ヴーＡ-Ｚａ-ｚA-Za-z0-9・&]{2,12})")),
    ("company", re.compile(r"((?<![A-Za-z])(?!(?:From|To|Cc|CC|Sent|Subject|Re|RE|Fw|FW|Fwd|Date)\b)[一-龥々ァ-ヴーＡ-Ｚａ-ｚA-Za-z0-9・&]{2,10}[ 　]?(?:株式会社|有限会社|合同会社|\(株\)|（株）))")),
    ("company", re.compile(
        # words on ONE line ("3. Follow-up\nRiverside ... Co., Ltd" is not one company)
        r"\b([A-Z][A-Za-z0-9&.'\-]*(?:[ \t]+[A-Z&][A-Za-z0-9&.'\-]*){0,5},?[ \t]+"
        r"(?:Co\.?,?\s?Ltd\.?|CO\.?,?\s?LTD\.?|Corporation|CORPORATION|Corp\.|Inc\.|INC\.|Pte\.?\s?Ltd\.?|PTE\.?\s?LTD\.?|Limited|LIMITED|LLC|GmbH|S\.A\.|A/S|K\.K\.))")),
    # the display name in front of an address: From: Kenji Morimoto <k.m@...>, 山田 太郎 <...>
    ("person", re.compile(r"(?<![A-Za-z])([A-Z][a-z]+(?:[ \-][A-Z][a-zA-Z'\-]+){1,2})\"?\s*[<＜(][\w.+\-]+@")),
    ("person", re.compile(r"(?<![一-龥々])([一-龥々]{1,4}[ 　]?[一-龥々]{1,3})\"?\s*[<＜(][\w.+\-]+@")),
    # whoever is addressed: 〇〇殿 / 様 / さん / 氏 / 御中 (the safety net under the LLM)
    ("name", re.compile(r"((?<![一-龥々])[一-龥々]{2,4}|(?<![ァ-ヴー])[ァ-ヴー]{2,10})(?=\s?(?:殿|様|さん|氏|御中))")),
]
# what may follow a family name and is NOT a given name
_NOT_GIVEN = {"様", "殿", "氏", "君", "宛", "御中", "各位", "他", "等", "達", "主任", "課長", "部長", "係長", "社長",
              "所長", "次長", "室長", "工場長", "船長", "機関長", "担当", "監督", "常務", "専務", "取締役", "代表",
              "会長", "副長", "班長", "職長", "技師", "先生", "さん", "さま", "くん", "ちゃん"}

_HONORIFIC = re.compile(r"\s*(殿|様|さま|さん|氏|君|御中|各位)$")


class _Compiled:
    """The active profile's word lists as regexes (built once per profile)."""

    def __init__(self, p: profiles.Profile):
        self.profile = p
        words = sorted(set(p.prefixes), key=len, reverse=True)
        self.prefix = re.compile(r"^(?:" + "|".join(re.escape(w.rstrip(".")) + r"\.?" for w in words) + r")\s+",
                                 re.I) if words else None
        roles = sorted(set(p.roles), key=len, reverse=True)
        self.role = re.compile(r"^(?:" + "|".join(map(re.escape, roles)) + r")$", re.I) if roles else None
        self.owner = [norm(o) for o in p.owner_names]
        self.keep = {norm(k) for k in p.keep} | set(self.owner)


_compiled: _Compiled | None = None


def _c() -> _Compiled:
    global _compiled
    p = profiles.active()
    if _compiled is None or _compiled.profile is not p:
        _compiled = _Compiled(p)
    return _compiled


def clean(text: str, ty: str) -> str:
    """'テストケイキ殿' -> 'テストケイキ', 'M/T Coral Horizon' -> 'Coral Horizon': the bare name, so
    every other mention of it matches too."""
    t = text.strip(" 　\t,、。:：")
    t = _HONORIFIC.sub("", t)
    pre = _c().prefix
    if pre and ty not in ("company", "address", "phone", "email", "id", "age"):
        t = pre.sub("", t)
    return t.strip()


def pattern_spans(text: str) -> list[Span]:
    p = profiles.active()
    out = []
    for ty, rx in PATTERNS + p.patterns:
        for m in rx.finditer(text):
            s = (m.group(1) if m.groups() else m.group(0)).strip()
            if ty == "name":
                if s in p.not_names:
                    continue
                if len(s) == 4 and s[:2] in p.not_names:     # 購買松本 -> 松本
                    s = s[2:]
            if ty == "age" or (len(s) >= 2 and (len(s) >= 3 or ty in ("name", "company"))):
                out.append(Span(s, ty, "pattern"))
    for fn in p.extra:                                 # e.g. maritime: 尾道812 -> hull + shipyard
        out += [Span(t, ty, "pattern") for t, ty in fn(text) if t and t.strip()]
    return out


def full_names(spans: list[Span], texts: list[str]) -> list[Span]:
    """'森田' found, '森田 花子' written in a signature: add the full name, so the given name
    is hidden too. Only kanji given names right before a line end, '<', '(' or an honorific."""
    out = []
    joined = "\n".join(texts)
    for s in spans:
        if s.type not in ("person", "name") or not re.fullmatch(r"[一-龥々]{1,4}", s.text):
            continue
        rx = re.compile(re.escape(s.text) + r"[ 　]?([一-龥々]{1,3})(?=[ 　]*(?:$|\n|<|＜|\(|（|様|殿|さん|氏|/|／))", re.M)
        for m in rx.finditer(joined):
            g = m.group(1)
            if any(w in g for w in _NOT_GIVEN | profiles.active().not_names):     # 課長様, 担当 ... are not given names
                continue
            out.append(Span(s.text + (m.group(0)[len(s.text)] if m.group(0)[len(s.text)] in " 　" else "") + g,
                            "person", s.detector))
    return out


# ---------------------------------------------------------------- LLM (names in context)
SYSTEM = """You find identifying names in documents so they can be hidden before the document is shared. The text may be Japanese or English and may contain OCR errors.
{context}

Find EVERY occurrence of:
{types}

Do NOT return: {keep}.

The excerpt may start with "FILE NAME:": {file_hint}

Return ONLY JSON: {{"spans": [{{"text": "<exact substring>", "type": "<{names}>"}}]}}
Copy "text" EXACTLY as it appears in the excerpt. List each distinct name once. If there is nothing, return {{"spans": []}}."""


def system_prompt() -> str:
    p = profiles.active()

    def own(t: str) -> str:
        if p.owner:
            return t.replace("{owner}", p.owner)
        return t.replace(" ({owner})", "").replace("{owner}", "the document owner")
    keep = ([p.owner] if p.owner else []) + p.keep_desc
    return SYSTEM.format(context=p.context, types="\n".join(f"- {k}: {own(v)}" for k, v in p.types.items()),
                         keep=", ".join(keep), file_hint=p.file_hint, names="|".join(p.types))


def windows(text: str, size: int = WINDOW, overlap: int = OVERLAP) -> list[str]:
    if len(text) <= size:
        return [text] if text.strip() else []
    out, i = [], 0
    while i < len(text):
        out.append(text[i:i + size])
        i += size - overlap
    return out


def _ask(piece: str) -> list[Span]:
    allowed = set(profiles.active().types)
    for attempt in range(2):
        try:
            data = llm.complete_json(system_prompt(), "EXCERPT:\n" + piece)
            spans = []
            for s in data.get("spans", []) if isinstance(data.get("spans"), list) else []:
                if not isinstance(s, dict):
                    continue
                t, ty = str(s.get("text", "")).strip(), str(s.get("type", "")).strip().lower()
                if ty in allowed and len(t) >= 2 and norm(t) in norm(piece):
                    spans.append(Span(t, ty, "llm"))
            return spans
        except Exception:
            if attempt:
                raise
    return []


def llm_spans(texts: list[str]) -> list[Span]:
    if CACHE:
        return _cached_llm_spans(texts)
    pieces = [w for t in texts for w in windows(t)]
    with ThreadPoolExecutor(WORKERS) as ex:
        return [s for got in ex.map(_ask, pieces) for s in got]


_db = None


def _cache_db():
    global _db
    if _db is None:
        import sqlite3
        _db = sqlite3.connect(CACHE, timeout=120, check_same_thread=False)
        _db.execute("PRAGMA journal_mode=WAL")
        _db.execute("CREATE TABLE IF NOT EXISTS lines (h TEXT PRIMARY KEY, spans TEXT NOT NULL)")
        _db.commit()
    return _db


def _cached_llm_spans(texts: list[str]) -> list[Span]:
    import hashlib
    tag = gen_tag()
    key = {}                                   # line -> hash of its normalised form
    for t in texts:
        for ln in t.split("\n"):
            n = norm(ln)
            if len(n) >= 2 and ln not in key:
                key[ln] = hashlib.sha1((tag + n).encode()).hexdigest()
    db = _cache_db()
    known: dict[str, list] = {}
    hs = list(set(key.values()))
    for i in range(0, len(hs), 500):
        part = hs[i:i + 500]
        for h, js in db.execute(f"SELECT h, spans FROM lines WHERE h IN ({','.join('?' * len(part))})", part):
            known[h] = json.loads(js)
    out = [Span(t, ty, "llm") for h in set(key.values()) if h in known for t, ty in known[h]]
    new_lines, seen = [], set()
    for ln, h in key.items():
        if h not in known and h not in seen:
            seen.add(h)
            new_lines.append(ln)
    if new_lines:
        pieces = windows("\n".join(new_lines))
        with ThreadPoolExecutor(WORKERS) as ex:
            found = [s for got in ex.map(_ask, pieces) for s in got]
        out += found
        rows = []
        for ln in new_lines:
            n = norm(ln)
            rows.append((key[ln], json.dumps([[s.text, s.type] for s in found if norm(s.text) in n],
                                             ensure_ascii=False)))
        db.executemany("INSERT OR REPLACE INTO lines (h, spans) VALUES (?, ?)", rows)
        db.commit()
    return out


def gen_tag() -> str:
    """A different model, or a different profile / prompt, reads again."""
    import hashlib
    return f"{llm.PROVIDER}:{llm.MODEL}:{hashlib.sha1(system_prompt().encode()).hexdigest()[:10]}:"


# ---------------------------------------------------------------- keep filter
_CODE = re.compile(r"[A-Z]{1,5}[\-\s]?\d{2,6}[A-Z]{0,3}(?:[\-/]\w+)*")


def norm(s: str) -> str:
    """Compare text the way it should match: full/half width, case and spaces ignored."""
    s = unicodedata.normalize("NFKC", s).lower()
    return re.sub(r"\s+", "", s)


_FORM = {"phone", "email", "id", "age"}


def keep(span: Span) -> bool:
    """True when the span must stay VISIBLE."""
    c = _c()
    n = norm(span.text)
    if not n or n in c.keep:
        return True
    if span.type not in _FORM and span.type != "person" and any(len(o) >= 3 and o in n for o in c.owner):
        return True                           # the owner's own company ("Acme Corporation 東京支店") stays;
                                              # a person who happens to share the name does not
    if span.detector == "llm" and span.type not in _FORM and span.type != "address" \
            and _CODE.fullmatch(span.text.strip()):
        return True                           # a model code, not a name
    if c.role and c.role.match(span.text.strip()):
        return True
    if n.isdigit():                           # a bare number (also an age the model gave as "45")
        return True                           # would hide every other 45 in the document
    return False


# legal forms: "Example Trading Co., Ltd." is also written "Example Trading" (subjects,
# file names); "サンプル商事株式会社" also "サンプル商事"
_LEGAL_EN = re.compile(r"[\s,]*(?:Co\.?,?\s?Ltd\.?|Company\s+Limited|Corporation|Corp\.?|Inc\.?|Pte\.?\s?Ltd\.?|"
                       r"Limited|Ltd\.?|LLC|GmbH|S\.A\.|A/S|K\.K\.)$", re.I)
_LEGAL_JA = re.compile(r"^(?:株式会社|有限会社|合同会社|\(株\)|（株）)[ 　]?|[ 　]?(?:株式会社|有限会社|合同会社|\(株\)|（株）)$")


COMPANY_LIKE = ("company", "shipyard")          # types whose legal form can be dropped


def company_core(text: str) -> str:
    """The name without its legal form, or "" when that would be too short / too generic."""
    t = text.strip()
    core = _LEGAL_JA.sub("", t)
    if core == t:
        core = _LEGAL_EN.sub("", t).strip(" ,")
    if core == t:
        return ""
    if re.search(r"[一-龥々ァ-ヴーぁ-ん]", core):
        return core if len(core) >= 2 else ""
    return core if len(core) >= 5 and " " in core or len(core) >= 7 else ""


def widen_addresses(spans: list[Span], texts: list[str]) -> list[Span]:
    """The model often drops the house number: '4-5-6 Harbor Street' -> 'Harbor Street'."""
    joined = "\n".join(texts)
    out = []
    for s in spans:
        if s.type == "address":
            m = re.search(r"(?<![\w\-])(\d+(?:[\-－]\d+)*[ ,]+)" + re.escape(s.text), joined)
            if m:
                s = Span(m.group(1) + s.text, s.type, s.detector)
        out.append(s)
    return out


def detect(texts: list[str], use_llm: bool = True, file_name: str = "") -> list[Span]:
    """All spans to hide in a document whose pages are `texts` (deduplicated). `file_name`
    (without extension) is read together with the first page, so the model has context."""
    found = [s for t in texts + ([file_name] if file_name else []) for s in pattern_spans(t)]
    if use_llm and llm.enabled():
        ask = list(texts)
        if file_name:
            ask = [f"FILE NAME: {file_name}\n" + (ask[0] if ask else "")] + ask[1:]
        found += llm_spans(ask)
    found += full_names(found, texts + ([file_name] if file_name else []))
    # by FORM a phone / e-mail / IMO no. / age is certain: the pattern names it; for names the
    # LLM reading comes first (it knows a person from a company); other patterns fill the gaps
    found.sort(key=lambda s: 0 if (s.detector == "pattern" and s.type in _FORM) else 1 if s.detector == "llm" else 2)
    seen, out = set(), []
    for s in found:
        s = Span(clean(s.text, s.type), s.type, s.detector)
        k = norm(s.text)
        if len(k) < 2 or k in seen or keep(s):
            continue
        seen.add(k)
        out.append(s)
    out = widen_addresses(out, texts)
    joined = "\n".join(texts)
    for s in list(out):                        # the short form of each company / shipyard too
        core = company_core(s.text) if s.type in COMPANY_LIKE else ""
        if not core and s.type == "person":
            core = surname(s.text, joined)
        if core and norm(core) not in seen and not keep(Span(core, s.type, "alias")):
            seen.add(norm(core))
            out.append(Span(core, s.type, "alias"))
    return out


_TITLE = r"(?:Mr|Ms|Mrs|Miss|Dr|Prof|Capt|Captain|Dear|CE|C/E)\.?\s+"


def surname(name: str, text: str) -> str:
    """'Daniel Hartley' when the text also says 'Dear Mr. Hartley': the surname alone, as a
    short form of the person. Only when the text uses it after a title, so a surname that is
    also a common word ('Brown', 'Young') is not hidden everywhere."""
    parts = name.split()
    if len(parts) < 2 or not re.fullmatch(r"[A-Z][a-zA-Z'\-]{2,}", parts[-1]):
        return ""
    last = parts[-1]
    return last if re.search(_TITLE + re.escape(last) + r"\b", text) else ""
