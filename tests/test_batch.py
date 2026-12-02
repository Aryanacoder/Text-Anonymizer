"""A batch survives a worker process that dies (a reader crashing on one bad file)."""

import os
from pathlib import Path

from textanon.cli import _pool_loop


def _crashy(src: str, name: str, formats: tuple, use_llm: bool) -> dict:
    if name.startswith("bad"):
        os._exit(1)                                   # what a segfault in a reader looks like
    return {"name": name}


def test_one_crashing_file_fails_alone():
    names = [f"ok{i}.pdf" for i in range(6)] + ["bad.pdf"] + [f"ok{i}.pdf" for i in range(6, 12)]
    todo = [(Path(n), Path("out")) for n in names]
    got = {}

    def record(src, folder, r, err=""):
        assert src.name not in got, f"{src.name} recorded twice"
        got[src.name] = "ok" if r else err

    _pool_loop(todo, 3, ("pdf",), False, record, work=_crashy)
    assert set(got) == set(names)
    assert got.pop("bad.pdf").startswith("crashed")
    assert set(got.values()) == {"ok"}


def test_comments_with_popups_are_removed(tmp_path):
    import fitz
    from textanon import mask
    src, out = tmp_path / "in.pdf", tmp_path / "out.pdf"
    d = fitz.open()
    page = d.new_page()
    page.insert_text((72, 72), "Report")
    for i in range(3):                               # comments with popups, as Acrobat makes them
        a = page.add_text_annot((100 + 40 * i, 100), f"call Mr Example {i}")
        a.set_popup(fitz.Rect(300, 100 + 60 * i, 450, 150 + 60 * i))
        a.update()
    page.add_highlight_annot(fitz.Rect(72, 60, 140, 76))
    d.save(src)
    mask.apply(str(src), str(out), [], [])
    with fitz.open(out) as m:
        assert not list(m[0].annots()) and "Example" not in m[0].get_text()
