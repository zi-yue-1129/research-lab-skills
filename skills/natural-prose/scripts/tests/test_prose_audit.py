"""Tests for natural-prose's prose_audit.py: pattern packs, structure, facts gate."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import prose_audit as pa  # noqa: E402

PACKS = sorted(p.stem for p in pa.PATTERN_DIR.glob("*.json"))


def cats(text: str, lang: str | None = None) -> set[str]:
    return {f.category for f in pa.audit(text, "t", lang).findings}


@pytest.mark.parametrize("lang", PACKS)
def test_pack_schema(lang: str) -> None:
    pack = json.loads((pa.PATTERN_DIR / f"{lang}.json").read_text(encoding="utf-8"))
    for key in ("limits", "dash_pattern", "filler_connectives", "categories"):
        assert key in pack
    ids = [c["id"] for c in pack["categories"]]
    assert len(ids) == len(set(ids))
    for c in pack["categories"]:
        assert c["kind"] in {"tell", "check"}
        assert c["hint"] and c["patterns"]
    assert (pa.PATTERN_DIR / f"{lang}.md").exists(), "every pack needs its .md guide"
    pa.load_pack(lang)  # every regex compiles


@pytest.mark.parametrize("sentence,category", [
    ("In recent years, graph learning has attracted increasing attention.", "formulaic-opener"),
    ("We delve into the problem.", "stock-vocabulary"),
    ("This paves the way for better models.", "significance-hype"),
    ("It is worth noting that the gain holds.", "boilerplate-emphasis"),
    ("We use dropout in order to regularize.", "filler-phrase"),
    ("The model is not only fast but also accurate.", "negative-parallelism"),
    ("The method beats the baseline, highlighting its potential.", "ing-tail"),
    ("Our method significantly outperforms the baseline.", "significance-without-test"),
    ("We conduct extensive experiments.", "empty-intensifier"),
    ("Many methods exist [3, 7, 9, 12].", "citation-dump"),
    ("We prove that the method works.", "overclaiming-verb"),
])
def test_en_patterns(sentence: str, category: str) -> None:
    assert category in cats(sentence, "en")


@pytest.mark.parametrize("sentence,category", [
    ("隨著深度學習的快速發展，該問題受到關注。", "formulaic-opener"),
    ("随着深度学习的快速发展，该问题受到关注。", "formulaic-opener"),
    ("本研究具有重要的理論意義。", "significance-hype"),
    ("值得注意的是，結果穩定。", "boilerplate-emphasis"),
    ("綜上所述，方法有效。", "stock-conclusion"),
    ("我們對特徵進行了分析。", "nominalization"),
    ("準確率顯著提升。", "significance-without-test"),
    ("本方法賦能下游任務。", "stock-vocabulary"),
])
def test_zh_patterns(sentence: str, category: str) -> None:
    assert category in cats(sentence, "zh")


def test_significance_with_test_is_not_flagged() -> None:
    assert "significance-without-test" not in cats("Accuracy rose 4 points, significant at p < 0.01.", "en")
    assert "significance-without-test" not in cats("準確率顯著提升 4.2%（表 3）。", "zh")


def test_plain_academic_prose_is_quiet() -> None:
    text = (
        "We evaluate on three datasets. Accuracy improves by 4.2 points over TabNet (Table 3). "
        "The gain shrinks to 1.1 points when labels are delayed, which suggests the encoder relies on "
        "recent feedback. We did not test streams longer than one million rows.\n"
    )
    rep = pa.audit(text, "t", "en")
    assert rep.count("tell") == 0


def test_connective_run() -> None:
    text = "Moreover, it is fast. Furthermore, it is simple. The end.\n"
    assert "connective-run" in cats(text, "en")
    assert "connective-run" not in cats("Moreover, it is fast. It is simple.\n", "en")


def test_uniform_rhythm_and_long_sentence() -> None:
    same = " ".join(["The model reads each row and writes one score for it."] * 6)
    assert "uniform-rhythm" in cats(same, "en")
    long = "The " + " ".join(["model"] * 45) + " works."
    assert "long-sentence" in cats(long, "en")


def test_code_and_equations_are_not_prose() -> None:
    text = "```\nIn recent years we delve\n```\n\n\\begin{equation}\nx = 1\n\\end{equation}\n"
    assert pa.audit(text, "t", "en").findings == []


def test_language_detection() -> None:
    assert pa.detect_lang("本研究提出一個方法。") == "zh"
    assert pa.detect_lang("We propose a method.") == "en"


def test_facts_gate_catches_changed_number_and_dropped_cite() -> None:
    before = "Accuracy is 91.2% (Table 3) \\cite{a2020,b2021}. See [@smith2019]."
    after_ok = "Table 3 reports 91.2% accuracy \\cite{a2020,b2021}; see [@smith2019]."
    after_bad = "Accuracy is 92.1% (Table 3) \\cite{a2020}. See [@smith2019]."
    assert pa.compare(before, after_ok) == {"dropped": [], "added": [], "kept": [pa.compare(before, before)["kept"][0]]}
    diff = pa.compare(before, after_bad)
    assert "number: 91.2%" in diff["dropped"] and "number: 92.1%" in diff["added"]
    assert "cite: b2021" in diff["dropped"]


def test_cli_exit_codes(tmp_path: Path) -> None:
    a = tmp_path / "a.md"
    b = tmp_path / "b.md"
    a.write_text("In recent years, X has attracted increasing attention. It is 3.5.\n", encoding="utf-8")
    b.write_text("X is 3.6.\n", encoding="utf-8")
    assert pa.main([str(a)]) == 0
    assert pa.main([str(a), "--max-density", "1"]) == 2
    assert pa.main(["--compare", str(a), str(b)]) == 1
    assert pa.main(["--compare", str(a), str(a)]) == 0


# --------------------------------------------------------------------------
# Slide register
# --------------------------------------------------------------------------

def _deck(tmp_path: Path, slides: list[tuple[list[str], str]]) -> Path:
    pptx = pytest.importorskip("pptx")
    prs = pptx.Presentation()
    for bullets, notes in slides:
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = bullets[0]
        body = slide.placeholders[1].text_frame
        body.text = bullets[1] if len(bullets) > 1 else ""
        for b in bullets[2:]:
            body.add_paragraph().text = b
        if notes:
            slide.notes_slide.notes_text_frame.text = notes
    path = tmp_path / "deck.pptx"
    prs.save(path)
    return path


def test_pptx_slide_audit_reports_by_slide(tmp_path: Path) -> None:
    deck = _deck(tmp_path, [
        (["Results", "Accuracy 91.2% (Table 3)", "Training takes 2 h"], ""),
        (["Takeaways", "This paves the way for robust models",
          "Our method significantly outperforms all baselines"], "It is worth noting that we delve into this."),
    ])
    rep = pa.audit_slides(pa.slide_units(deck), str(deck), "en")
    where = {(f.category, f.where) for f in rep.findings}
    assert ("significance-hype", "S2") in where
    assert ("significance-without-test", "S2") in where
    assert ("boilerplate-emphasis", "S2 notes") in where
    assert not any(f.where == "S1" for f in rep.findings)
    # bullets are normal on slides: no prose structure rules
    assert not {"list-heavy", "uniform-rhythm", "uniform-paragraphs", "dash"} & {f.category for f in rep.findings}
    assert pa.main([str(deck)]) == 0


def test_pptx_skip_notes_and_dense_bullet(tmp_path: Path) -> None:
    long = "The encoder " + " ".join(["reads"] * 30) + " rows."
    deck = _deck(tmp_path, [(["Method", long], "It is worth noting that this matters.")])
    rep = pa.audit_slides(pa.slide_units(deck, notes=False), str(deck), "en")
    cats_found = {f.category for f in rep.findings}
    assert "dense-bullet" in cats_found and "boilerplate-emphasis" not in cats_found


def test_pptx_facts_gate(tmp_path: Path) -> None:
    a = _deck(tmp_path, [(["Results", "Accuracy 91.2% (Table 3)"], "")])
    b_dir = tmp_path / "b"
    b_dir.mkdir()
    b = _deck(b_dir, [(["Results", "Accuracy 92.1% (Table 3)"], "")])
    assert pa.main(["--compare", str(a), str(a)]) == 0
    assert pa.main(["--compare", str(a), str(b)]) == 1


def test_slide_spec_file(tmp_path: Path) -> None:
    spec = tmp_path / "deck.yaml"
    spec.write_text(
        "deck:\n  preset: zh-classroom\nslides:\n"
        "  - layout: title\n    title: 隨著深度學習的快速發展，影像分類受到關注\n"
        "  - layout: facts\n    image: img/a.png\n    title: 準確率 91.2%（表 3）\n",
        encoding="utf-8")
    rep = pa.audit_slides(pa.slide_units(spec), str(spec))
    assert rep.lang == "zh"
    assert [(f.category, f.line) for f in rep.findings] == [("formulaic-opener", 5)]
