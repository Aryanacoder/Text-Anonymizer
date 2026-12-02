"""Profiles: what kind of documents these are, and so what to hide and what to keep.

    TEXTANON_PROFILE=general                       (default) people, companies, addresses, contact details, ages
    TEXTANON_PROFILE=maritime                      + ships, hull / IMO numbers, shipyards; keeps classification societies
    TEXTANON_PROFILE=maritime,mycompany.profile    + your own pack (any importable module with a PROFILE dict)

A pack is a plain dict; every key is optional:

    PROFILE = {
        "context": "The documents belong to Acme, a maker of pumps; they are shared with partners after masking.",
        "owner": "Acme: Acme Corporation, ACME, アクメ",     # your own organisation: stays visible
        "types": {"project": "internal project code names (\"Blue Falcon\")"},   # more things for the model to find
        "patterns": [("id", r"\\b(EMP-\\d{5})\\b")],          # (type, regex; group 1 = the part to hide)
        "keep": ["ISO 9001"],                                 # names that always stay visible
        "keep_desc": ["standards (ISO, JIS)"],                # told to the model: do NOT return these
        "roles": ["plant manager"],                           # role words that are not names (plain text)
        "prefixes": ["Eng"],                                  # titles stripped from names ("." optional)
        "not_names": ["貴社"],                                # words before 様/殿 that are not names
        "file_hint": "file names often carry the customer and project (\"Acme_BlueFalcon_2024\")",
        "extra": [callable],                                  # text -> [(text, type)] for anything else
    }

Later packs add to earlier ones (lists are joined, "types" merged, texts replaced).
Settings on top: TEXTANON_CONTEXT, TEXTANON_OWNER, TEXTANON_KEEP (comma-separated).
"""

from __future__ import annotations

import importlib
import os
import re
from dataclasses import dataclass, field
from typing import Callable

# ---------------------------------------------------------------- general (always on)
GENERAL = {
    "context": "The documents are business documents (reports, letters, e-mails, forms) that will be shared "
               "or given to an AI system after masking.",
    "owner": "",
    "types": {
        "person": "ANY person's name: customers, employees, patients, applicants, officials, inspectors, "
                  "signatures. With or without honorifics (様, 殿, さん, 氏, 君, Mr., Ms., Dr.); return the name "
                  "itself without the honorific (\"山田様\" -> \"山田\", \"Dr. John Smith\" -> \"John Smith\"). Names "
                  "in romaji, katakana or with initials count (\"T. Yamada\", \"ヤマダ\").",
        "company": "names of companies and organisations: customers, suppliers, partners, agents, banks, "
                   "hospitals, schools, government offices. NOT the document owner's own organisation ({owner}).",
        "address": "postal or street addresses, and the name of a person's or company's town when it is part "
                   "of an address.",
        "age": "a person's age.",
    },
    "patterns": [],
    "keep": [],
    "keep_desc": ["product names and model codes", "part / drawing / order / serial numbers", "dates",
                  "technical values and units", "standards", "roles without a name (担当者, manager)",
                  "generic places (Japan, head office)"],
    "roles": ["担当", "担当者", "manager", "customer", "owner", "owners", "the customer", "head office", "本社"],
    "prefixes": ["Mr", "Ms", "Mrs", "Miss", "Dr", "Prof"],
    "not_names": ["各位", "皆", "皆様", "貴社", "御社", "担当", "担当者", "関係者", "お客", "客", "弊社", "先方",
                  "メーカー", "業者", "工場", "購買", "営業", "技術", "品証", "品質", "設計", "部長", "課長",
                  "係長", "社長", "所長", "監督", "検査官", "御担当"],
    "file_hint": "file names often carry the customer, project or person (\"Smith_contract_2024\"); report those too.",
    "extra": [],
}

# ---------------------------------------------------------------- maritime
# Japanese shipyards as written in subjects and file names: short name + hull number. The short
# name alone is too common a word to hide everywhere; next to a hull number it is a yard.
YARDS = [y.strip() for y in os.environ.get("TEXTANON_YARDS", "").split(",") if y.strip()] or [
    "今治", "大島", "伯方", "尾道", "常石", "新来島", "来島", "三菱", "川崎", "川重", "名村", "佐世保", "内海",
    "檜垣", "臼杵", "旭洋", "新高知", "渡辺", "金川", "寺岡", "山中", "本瓦", "栗之浦", "北日本", "三浦",
    "函館", "興亜", "越智", "岩城", "神田", "小池", "福岡", "三井", "住友", "日立", "幸陽", "新山本",
    "浅川", "中谷", "前畑", "墨田川", "白浜", "南日本", "下田", "山西", "新潟", "三保", "東和", "讃岐",
    "四国", "波止浜", "多度津", "林兼", "金指", "瀬戸内", "向島", "IHI", "JMU", "MHI", "KHI", "NACKS", "DACKS"]
_YARD_HULL = re.compile(r"(?<![一-龥々A-Za-z])((" + "|".join(map(re.escape, sorted(YARDS, key=len, reverse=True)))
                        + r")[ 　_\-－・]?(?:S\.?\s?NO\.?\s?|ＳＮＯ|No\.?\s?)?(\d{3,5}))(?![\d])")


def _yard_hull(text: str) -> list[tuple[str, str]]:
    """尾道812 -> hull "尾道812" (ship) + yard "尾道" (shipyard)."""
    out = []
    for m in _YARD_HULL.finditer(text):
        out += [(m.group(1), "ship"), (m.group(2), "shipyard")]
    return out


MARITIME = {
    "context": "The documents are from the shipping / marine industry (service reports, surveys, e-mails) and "
               "will be shared with customers and partners after masking.",
    "types": {
        "person": "ANY person's name: customers, ship owners' and managers' staff, captains / masters / chief "
                  "engineers, officials, inspectors, surveyors, employees, signatures. With or without honorifics "
                  "(様, 殿, さん, 氏, 君, Mr., Ms., Capt., Dr.); return the name itself without the honorific "
                  "(\"山田様\" -> \"山田\", \"Capt. John Smith\" -> \"John Smith\"). Names in romaji, katakana or "
                  "with initials count (\"T. Yamada\", \"ヤマダ\").",
        "company": "names of companies and organisations: customers, ship owners, operators, managers, agents, "
                   "trading houses, suppliers, makers, government offices. NOT the document owner's own company "
                   "({owner}) and NOT classification societies (NK, 日本海事協会, ClassNK, ABS, DNV, LR, BV, KR, CCS, RINA).",
        "shipyard": "shipyards and their works (今治造船, 大島造船所, 三菱重工 長崎造船所, JMU 有明事業所, "
                    "Hyundai Heavy Industries).",
        "ship": "ship / vessel names (\"MORNING CHRISTINA\", \"さくら丸\", \"HELIOS LEADER\", "
                "\"M/V OCEAN STAR\" -> \"OCEAN STAR\").",
    },
    "patterns": [
        ("id", r"\b(IMO\s*(?:No\.?)?\s*[:：]?\s*\d{7})\b"),
        ("ship", r"(?i)((?:S\.?\s?NO\.?|S/NO\.?|Hull\s*No\.?|HULL\s*NO\.?|船番)\s*[:：]?\s*[A-Z]{0,2}\d{2,5})"),
        ("ship", r"(第?\d{3,5}番船)"),
        ("company", r"([一-龥々ァ-ヴー]{1,8}(?:海運|汽船|商船|船舶|造船所|造船|重工業|重工|ドック|ドッグ|マリン|商事|運輸|海事))(?![一-龥ァ-ヴー])"),
        ("company", r"\b([A-Z][A-Za-z0-9&.'\-]*(?:[ \t]+[A-Z&][A-Za-z0-9&.'\-]*){0,5},?[ \t]+"
                    r"(?:Shipping|SHIPPING|Shipyard|SHIPYARD|Marine|MARINE|Shipbuilding|SHIPBUILDING|"
                    r"Heavy Industries|HEAVY INDUSTRIES|Navigation|NAVIGATION|Line|LINE))\b"),
    ],
    "keep": ["nk", "classnk", "日本海事協会", "abs", "dnv", "dnv gl", "lr", "lloyd's register", "bv",
             "bureau veritas", "kr", "korean register", "ccs", "china classification society", "rina"],
    "keep_desc": ["classification societies", "roles without a name (船長, Master, Chief Engineer)",
                  "generic places (engine room, 機関室)"],
    "roles": ["船長", "機関長", "一等航海士", "master", "captain", "chief engineer", "c/e", "superintendent",
              "the master", "shipyard", "yard", "engine room", "機関室"],
    "prefixes": ["M/V", "M/T", "M.V.", "M.T.", "MV", "MT", "S/S", "SS", "Capt", "Captain"],
    "not_names": ["船主", "造船所", "本船", "船長", "機関長"],
    "file_hint": "file names often carry the customer, shipyard, hull number and ship (\"尾道_812 みなと丸_20200115\" "
                 "= shipyard 尾道, hull number 812, ship みなと丸); report those too.",
    "extra": [_yard_hull],
}

BUILTIN = {"general": GENERAL, "maritime": MARITIME}


@dataclass
class Profile:
    names: list[str]
    context: str = ""
    owner: str = ""
    types: dict[str, str] = field(default_factory=dict)
    patterns: list[tuple[str, re.Pattern]] = field(default_factory=list)
    keep: list[str] = field(default_factory=list)
    keep_desc: list[str] = field(default_factory=list)
    roles: list[str] = field(default_factory=list)
    prefixes: list[str] = field(default_factory=list)
    not_names: set[str] = field(default_factory=set)
    file_hint: str = ""
    extra: list[Callable[[str], list[tuple[str, str]]]] = field(default_factory=list)

    @property
    def owner_names(self) -> list[str]:
        """'Acme: Acme Corporation, ACME' -> ['Acme', 'Acme Corporation', 'ACME']"""
        return [x.strip() for x in re.split(r"[:,、，]", self.owner) if x.strip()]


def _load(name: str) -> dict:
    if name in BUILTIN:
        return BUILTIN[name]
    mod = importlib.import_module(name)
    if not isinstance(getattr(mod, "PROFILE", None), dict):
        raise ValueError(f"profile module {name} has no PROFILE dict")
    return mod.PROFILE


def build(spec: str = "") -> Profile:
    names = ["general"] + [n.strip() for n in (spec or "").split(",") if n.strip() and n.strip() != "general"]
    p = Profile(names=[])
    for n in names:
        if n in p.names:
            continue
        d = _load(n)
        bases = d.get("base") or []
        for base in [bases] if isinstance(bases, str) else bases:
            if base not in p.names:                       # a pack can build on another ("base": "maritime")
                p.names.append(base)
                _merge(p, _load(base))
        p.names.append(n)
        _merge(p, d)
    if os.environ.get("TEXTANON_CONTEXT"):
        p.context = os.environ["TEXTANON_CONTEXT"]
    if os.environ.get("TEXTANON_OWNER"):
        p.owner = os.environ["TEXTANON_OWNER"]
    p.keep += [k.strip() for k in os.environ.get("TEXTANON_KEEP", "").split(",") if k.strip()]
    return p


def _merge(p: Profile, d: dict) -> None:
    for k in ("context", "owner", "file_hint"):
        if d.get(k):
            setattr(p, k, d[k])
    p.types.update(d.get("types", {}))
    p.patterns += [(ty, rx if isinstance(rx, re.Pattern) else re.compile(rx)) for ty, rx in d.get("patterns", [])]
    for k in ("keep", "keep_desc", "roles", "prefixes", "extra"):
        getattr(p, k).extend(x for x in d.get(k, []) if x not in getattr(p, k))
    p.not_names |= set(d.get("not_names", []))


_active: Profile | None = None


def active() -> Profile:
    global _active
    if _active is None:
        _active = build(os.environ.get("TEXTANON_PROFILE", "general"))
    return _active


def use(spec: str) -> Profile:
    """Switch profile at run time (tests, or an app that serves several)."""
    global _active
    _active = build(spec)
    return _active


def describe() -> dict:
    p = active()
    # what this profile can report: the model's types, the core patterns' (phone, e-mail, ...)
    # and the profile's own patterns ("id" only where a pack finds IDs)
    core = {"phone", "email", "address", "age", "company", "person"}
    return {"profiles": p.names, "types": sorted(set(p.types) | core | {t for t, _ in p.patterns}),
            "owner": p.owner_names[:1]}
