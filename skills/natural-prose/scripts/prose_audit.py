#!/usr/bin/env python3
"""Audit academic prose for machine-typical patterns, and guard its facts.

Two jobs, both deterministic and stdlib-only:

``audit`` (default)
    Scans a draft (.md, .txt, .tex or .docx) with the pattern pack for its
    language and reports, with line numbers: stock phrases (tells), wording to
    verify against the evidence (checks), runs of sentences that open with a
    filler connective, sentences far past a readable length, stretches where
    every sentence has the same length, uniform paragraph lengths, list-heavy
    structure, and dashes. It reports; it does not rewrite. The rewrite is a
    judgment call the skill makes with the author.

``--register slides``
    The same lexical patterns, applied to slide text: a .pptx (findings by
    slide number, speaker notes included) or a deck spec / plan file (.yaml,
    .md; findings by line). Bullets and short fragments are normal on a slide,
    so the prose structure rules (rhythm, paragraph length, list share,
    dashes) are off; instead a bullet longer than the pack's ``slide_unit``
    limit is flagged as dense.

``--compare BEFORE AFTER``
    The facts gate. Inventories every number, citation, cross-reference and
    inline equation in both versions and fails (exit 1) if any was dropped or
    added. Run it after every rewrite: removing a stock phrase must never move
    a result.

Exit codes: 0 clean, 1 facts changed (compare), 2 tell density above
``--max-density`` (audit), 3 bad input.
"""
from __future__ import annotations

import argparse
import json
import posixpath
import re
import statistics
import sys
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple
from xml.etree import ElementTree

PATTERN_DIR = Path(__file__).resolve().parent.parent / "references" / "patterns"
CJK = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
LATIN_WORD = re.compile(r"[A-Za-z][A-Za-z'\-]*")


# --------------------------------------------------------------------------
# Reading
# --------------------------------------------------------------------------

def read_docx(path: Path) -> str:
    """Return the paragraph text of a .docx, one paragraph per line."""
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with zipfile.ZipFile(path) as zf:
        root = ElementTree.fromstring(zf.read("word/document.xml"))
    paras = []
    for p in root.iter(f"{ns}p"):
        text = "".join(t.text or "" for t in p.iter(f"{ns}t"))
        paras.append(text)
    return "\n\n".join(paras)


PML = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
DML = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PKG_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"


@dataclass
class SlideText:
    number: int
    paragraphs: List[str]
    notes: List[str]


def _paragraphs(xml: bytes) -> List[str]:
    root = ElementTree.fromstring(xml)
    out = []
    for p in root.iter(f"{DML}p"):
        text = "".join(t.text or "" for t in p.iter(f"{DML}t")).strip()
        if text:
            out.append(text)
    return out


def _rels(zf: zipfile.ZipFile, part: str) -> Dict[str, str]:
    folder, name = part.rsplit("/", 1)
    rels_part = f"{folder}/_rels/{name}.rels"
    if rels_part not in zf.namelist():
        return {}
    root = ElementTree.fromstring(zf.read(rels_part))
    out = {}
    for r in root.iter(f"{PKG_REL}Relationship"):
        target = r.get("Target", "")
        out[r.get("Id", "")] = target.lstrip("/") if target.startswith("/") else posixpath.normpath(f"{folder}/{target}")
    return out


def read_pptx(path: Path) -> List[SlideText]:
    """Slide and speaker-note paragraphs, in presentation order."""
    slides: List[SlideText] = []
    with zipfile.ZipFile(path) as zf:
        pres = ElementTree.fromstring(zf.read("ppt/presentation.xml"))
        rels = _rels(zf, "ppt/presentation.xml")
        order = [rels.get(s.get(f"{REL}id", ""), "") for s in pres.iter(f"{PML}sldId")]
        for i, part in enumerate(order, 1):
            if part not in zf.namelist():
                continue
            notes: List[str] = []
            for target in _rels(zf, part).values():
                if "notesSlide" in target and target in zf.namelist():
                    notes = [t for t in _paragraphs(zf.read(target)) if not re.fullmatch(r"\d+", t)]
            slides.append(SlideText(i, _paragraphs(zf.read(part)), notes))
    return slides


def read_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".docx":
        return read_docx(path)
    if suffix == ".pptx":
        return "\n\n".join("\n".join(s.paragraphs + s.notes) for s in read_pptx(path))
    return path.read_text(encoding="utf-8")


# --------------------------------------------------------------------------
# Blocks and sentences
# --------------------------------------------------------------------------

@dataclass
class Block:
    kind: str  # prose | heading | list | table | code | quote
    text: str
    line: int  # 1-based first line


LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)]|\\item)\s+")
TEX_COMMENT = re.compile(r"(?<!\\)%.*$")


def split_blocks(text: str) -> List[Block]:
    """Split a document into blocks separated by blank lines.

    Fenced code and LaTeX environments that hold no prose (equation, align,
    figure, table, verbatim) are kept as code so their contents are never
    audited as sentences.
    """
    blocks: List[Block] = []
    lines = text.splitlines()
    buf: List[str] = []
    start = 1
    in_fence = False
    in_env: Optional[str] = None
    skip_envs = r"(equation|align|gather|multline|figure|table|tabular|verbatim|lstlisting|algorithm|minted)\*?"

    def flush(kind: Optional[str] = None) -> None:
        nonlocal buf
        if buf:
            body = "\n".join(buf)
            blocks.append(Block(kind or classify(buf), body, start))
        buf = []

    for i, raw in enumerate(lines, 1):
        line = TEX_COMMENT.sub("", raw) if not in_fence else raw
        if in_fence:
            buf.append(raw)
            if raw.strip().startswith("```"):
                in_fence = False
                flush("code")
            continue
        if in_env:
            buf.append(raw)
            if re.search(r"\\end\{" + in_env + r"\}", line):
                in_env = None
                flush("code")
            continue
        if raw.strip().startswith("```"):
            flush()
            start, in_fence = i, True
            buf.append(raw)
            continue
        m = re.search(r"\\begin\{(" + skip_envs + r")\}", line)
        if m:
            flush()
            start = i
            in_env = re.escape(m.group(1))
            buf.append(raw)
            if re.search(r"\\end\{" + in_env + r"\}", line):
                in_env = None
                flush("code")
            continue
        if not line.strip():
            flush()
            continue
        if not buf:
            start = i
        buf.append(line)
    flush()
    return blocks


def classify(lines: Sequence[str]) -> str:
    first = lines[0].lstrip()
    if first.startswith("#") or re.match(r"\\(sub)*section\*?\{|\\chapter\*?\{|\\paragraph\{", first):
        return "heading" if len(lines) == 1 else "prose"
    if first.startswith("|"):
        return "table"
    if first.startswith(">"):
        return "quote"
    if sum(1 for ln in lines if LIST_ITEM.match(ln)) >= max(1, len(lines) // 2):
        return "list"
    return "prose"


SENT_EN = re.compile(r"(?<=[.!?])[\"')\]]*\s+(?=[A-Z\[(\"'\\])")
SENT_ZH = re.compile(r"(?<=[。！？；])")
ABBREV = re.compile(r"\b(?:e\.g|i\.e|et al|etc|vs|cf|Fig|Figs|Eq|Eqs|Sec|Tab|No|approx|resp)\.$", re.I)


@dataclass
class Sentence:
    text: str
    line: int
    para: int


def sentences_of(block: Block, para_idx: int, lang: str) -> List[Sentence]:
    """Split one prose block into sentences, tracking each one's line."""
    out: List[Sentence] = []
    text = block.text
    if lang == "zh":
        pieces = [p for p in SENT_ZH.split(text) if p.strip()]
    else:
        pieces = []
        for piece in SENT_EN.split(text):
            if pieces and ABBREV.search(pieces[-1].rstrip()):
                pieces[-1] = pieces[-1] + " " + piece
            else:
                pieces.append(piece)
    offset = 0
    for piece in pieces:
        idx = text.find(piece.strip()[:20], offset)
        if idx < 0:
            idx = offset
        line = block.line + text.count("\n", 0, idx)
        offset = idx + 1
        out.append(Sentence(" ".join(piece.split()), line, para_idx))
    return out


def strip_markup(s: str) -> str:
    s = re.sub(r"\\(?:cite\w*|ref|eqref|autoref|cref|Cref|label)\*?(\[[^\]]*\])*\{[^}]*\}", " CITE ", s)
    s = re.sub(r"\$[^$]+\$", " MATH ", s)
    s = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?\{([^}]*)\}", r"\2", s)
    s = re.sub(r"[*_`]+", "", s)
    s = LIST_ITEM.sub("", s)
    return s


def length_of(s: str, lang: str) -> int:
    """Words for Latin-script text, characters for CJK text."""
    if lang == "zh":
        return len(CJK.findall(s)) + len(LATIN_WORD.findall(s))
    return len(LATIN_WORD.findall(s))


# --------------------------------------------------------------------------
# Language and pattern packs
# --------------------------------------------------------------------------

def detect_lang(text: str) -> str:
    cjk = len(CJK.findall(text))
    latin = len(LATIN_WORD.findall(text))
    return "zh" if cjk > latin else "en"


def load_pack(lang: str) -> Dict:
    path = PATTERN_DIR / f"{lang}.json"
    if not path.exists():
        raise FileNotFoundError(f"no pattern pack for '{lang}' at {path}")
    pack = json.loads(path.read_text(encoding="utf-8"))
    for cat in pack["categories"]:
        flags = re.I if pack.get("ignore_case", True) else 0
        cat["_re"] = [re.compile(p, flags) for p in cat["patterns"]]
        cat["_unless"] = re.compile(cat["unless_sentence_matches"], flags) if cat.get("unless_sentence_matches") else None
    flags = re.I if pack.get("ignore_case", True) else 0
    pack["_connective"] = re.compile(r"^\W*(?:" + "|".join(pack["filler_connectives"]) + r")", flags)
    return pack


# --------------------------------------------------------------------------
# Audit
# --------------------------------------------------------------------------

@dataclass
class Finding:
    kind: str  # tell | check | structure
    category: str
    line: int
    excerpt: str
    hint: str
    where: str = ""  # "S3", "S3 notes" in slide mode; empty means line


@dataclass
class Report:
    path: str
    lang: str
    units: int  # words (en) or characters (zh) of prose
    sentences: int
    findings: List[Finding] = field(default_factory=list)
    stats: Dict[str, object] = field(default_factory=dict)

    def count(self, kind: str) -> int:
        return sum(1 for f in self.findings if f.kind == kind)

    def density(self) -> float:
        """Tells per 1000 words (en) or per 2000 characters (zh)."""
        per = 2000 if self.lang == "zh" else 1000
        return round(self.count("tell") * per / max(self.units, 1), 2)


def hint(pack: Dict, key: str, default: str, **fmt: object) -> str:
    """A structural hint, in the pack's own language when the pack gives one."""
    return pack.get("structure_hints", {}).get(key, default).format(**fmt)


def excerpt(s: str, m: Optional[re.Match] = None, width: int = 90) -> str:
    if m is None:
        return s if len(s) <= width else s[: width - 1] + "…"
    a = max(0, m.start() - 30)
    b = min(len(s), m.end() + 40)
    return ("…" if a else "") + s[a:b] + ("…" if b < len(s) else "")


def audit(text: str, path: str, lang: Optional[str] = None,
          long_limit: Optional[int] = None) -> Report:
    lang = lang or detect_lang(text)
    pack = load_pack(lang)
    limits = pack["limits"]
    long_limit = long_limit or limits["long_sentence"]
    blocks = split_blocks(text)
    prose = [b for b in blocks if b.kind == "prose"]
    sents: List[Sentence] = []
    for pi, b in enumerate(prose):
        sents.extend(sentences_of(b, pi, lang))
    units = sum(length_of(strip_markup(s.text), lang) for s in sents)
    rep = Report(path, lang, units, len(sents))

    # Lexical tells and checks, sentence by sentence.
    for s in sents:
        for cat in pack["categories"]:
            if cat["_unless"] and cat["_unless"].search(s.text):
                continue
            for rx in cat["_re"]:
                for m in rx.finditer(s.text):
                    rep.findings.append(Finding(cat["kind"], cat["id"], s.line,
                                                excerpt(s.text, m), cat["hint"]))

    # Filler connectives opening consecutive sentences in one paragraph.
    prev: Optional[Sentence] = None
    for s in sents:
        hit = bool(pack["_connective"].search(strip_markup(s.text)))
        if hit and prev is not None and prev.para == s.para and pack["_connective"].search(strip_markup(prev.text)):
            rep.findings.append(Finding("tell", "connective-run", s.line, excerpt(s.text),
                                        hint(pack, "connective-run", "Two sentences in a row open with a filler connective. Let the logic carry the second one, or join them.")))
        prev = s if hit else None

    # Sentence length: overlong, and metronomic runs.
    lengths = [length_of(strip_markup(s.text), lang) for s in sents]
    for s, n in zip(sents, lengths):
        if n > long_limit:
            unit = "characters" if lang == "zh" else "words"
            rep.findings.append(Finding("structure", "long-sentence", s.line, excerpt(s.text),
                                        hint(pack, "long-sentence", "{n} {unit}. Split at the clause that carries a second idea.", n=n, unit=unit)))
    window = limits["rhythm_window"]
    band = limits["rhythm_band"]
    i = 0
    while i + window <= len(sents):
        chunk = lengths[i:i + window]
        same_para = len({sents[j].para for j in range(i, i + window)}) <= 2
        mean = sum(chunk) / window
        if same_para and mean >= limits["rhythm_min_mean"] and max(chunk) - min(chunk) <= band * mean:
            rep.findings.append(Finding("structure", "uniform-rhythm", sents[i].line,
                                        excerpt(sents[i].text),
                                        hint(pack, "uniform-rhythm", "{window} sentences in a row are all {lo}-{hi} long. Vary them: a short sentence for the key point, a longer one to qualify it.", window=window, lo=min(chunk), hi=max(chunk))))
            i += window
        else:
            i += 1

    # Paragraph-level structure.
    para_lens = [length_of(strip_markup(b.text), lang) for b in prose]
    if len(para_lens) >= 4:
        mean = statistics.mean(para_lens)
        cv = statistics.pstdev(para_lens) / mean if mean else 0
        rep.stats["paragraph_length_cv"] = round(cv, 2)
        if cv < limits["paragraph_cv_min"]:
            rep.findings.append(Finding("structure", "uniform-paragraphs", prose[0].line, "",
                                        hint(pack, "uniform-paragraphs", "Paragraph lengths barely vary (CV {cv:.2f}). Let short paragraphs carry single points and long ones carry arguments.", cv=cv)))
    for b in prose:
        rx = re.compile(pack["enumeration_scaffold"]) if pack.get("enumeration_scaffold") else None
        if rx and rx.search(b.text):
            rep.findings.append(Finding("check", "enumeration-scaffold", b.line, excerpt(b.text),
                                        hint(pack, "enumeration-scaffold", "First/second/finally scaffolding. Keep it only if the items really are a sequence; otherwise connect the points by their logic.")))

    n_list = sum(1 for b in blocks if b.kind == "list")
    n_body = n_list + len(prose)
    rep.stats["list_share"] = round(n_list / n_body, 2) if n_body else 0
    if n_body >= 4 and n_list / n_body > limits["list_share_max"]:
        rep.findings.append(Finding("structure", "list-heavy", 1, "",
                                    hint(pack, "list-heavy", "{n_list} of {n_body} body blocks are lists. A paper argues in paragraphs; keep lists for real enumerations (datasets, steps, hypotheses).", n_list=n_list, n_body=n_body)))
    bold_leads = [b for b in blocks if re.search(r"^\s*(?:[-*+]\s+)?\*\*[^*\n]{1,40}[:：]\*\*|^\s*(?:[-*+]\s+)?\*\*[^*\n]{1,40}\*\*[:：]", b.text, re.M)]
    if len(bold_leads) >= 3:
        rep.findings.append(Finding("structure", "bold-lead-ins", bold_leads[0].line, excerpt(bold_leads[0].text),
                                    hint(pack, "bold-lead-ins", "{n} blocks open with a bold label and colon. In a manuscript, turn them into topic sentences.", n=len(bold_leads))))

    # Dashes.
    dash_rx = re.compile(pack["dash_pattern"])
    dash_lines = [b.line + b.text.count("\n", 0, m.start()) for b in prose for m in dash_rx.finditer(b.text)]
    rep.stats["dashes"] = len(dash_lines)
    if len(dash_lines) > limits["dash_max"]:
        for ln in dash_lines:
            rep.findings.append(Finding("tell", "dash", ln, "",
                                        hint(pack, "dash", "Dash used as a parenthetical. Use a comma, colon, parentheses, or two sentences.")))

    if lengths:
        rep.stats["sentence_length_mean"] = round(statistics.mean(lengths), 1)
        rep.stats["sentence_length_cv"] = round(statistics.pstdev(lengths) / statistics.mean(lengths), 2) if statistics.mean(lengths) else 0
    rep.findings.sort(key=lambda f: (f.line, f.kind))
    return rep


YAML_KEY = re.compile(r"^\s*(?:-\s+)?[A-Za-z_][\w.\-]*:\s*")
NON_TEXT_VALUE = re.compile(r"^[\x21-\x7e]*$")  # one ASCII token: an id, path, colour, number


def slide_units_from_text(text: str) -> List[Tuple[str, int, str]]:
    """(where, line, text) units from a deck spec, plan, or outline file."""
    units = []
    for i, raw in enumerate(text.splitlines(), 1):
        line = YAML_KEY.sub("", raw, count=1).strip().strip("\"'|>").strip()
        line = re.sub(r"^(?:[-*+]|#+|\d+[.)])\s+", "", line)
        if not line or NON_TEXT_VALUE.match(line) or line == "---":
            continue
        units.append(("", i, line))
    return units


def audit_slides(units: List[Tuple[str, int, str]], path: str, lang: Optional[str] = None) -> Report:
    """Lexical audit of slide text. Units are (where, line, text), in order.

    Units sharing a ``where`` belong to one slide (or one slide's notes);
    file-based units have an empty ``where`` and are grouped as one run.
    """
    lang = lang or detect_lang("\n".join(u[2] for u in units))
    pack = load_pack(lang)
    limit = pack["limits"].get("slide_unit", 30)
    units_len = [length_of(strip_markup(u[2]), lang) for u in units]
    rep = Report(path, lang, sum(units_len), len(units), stats={"register": "slides"})
    for (where, line, text), n in zip(units, units_len):
        for cat in pack["categories"]:
            if cat["_unless"] and cat["_unless"].search(text):
                continue
            for rx in cat["_re"]:
                for m in rx.finditer(text):
                    rep.findings.append(Finding(cat["kind"], cat["id"], line, excerpt(text, m), cat["hint"], where))
        if n > limit and not where.endswith("notes"):
            unit = "characters" if lang == "zh" else "words"
            rep.findings.append(Finding("structure", "dense-bullet", line, excerpt(text),
                                        hint(pack, "dense-bullet", "{n} {unit} on one line. A slide line carries one point; move the rest to the speaker notes.", n=n, unit=unit), where))
    prev: Optional[Tuple[str, int, str]] = None
    for u in units:
        hit = bool(pack["_connective"].search(strip_markup(u[2])))
        if hit and prev is not None and prev[0] == u[0] and (u[0] or u[1] - prev[1] <= 2):
            rep.findings.append(Finding("tell", "connective-run", u[1], excerpt(u[2]),
                                        hint(pack, "connective-run", "Two sentences in a row open with a filler connective. Let the logic carry the second one, or join them."), u[0]))
        prev = u if hit else None
    return rep


def slide_units(path: Path, notes: bool = True) -> List[Tuple[str, int, str]]:
    if path.suffix.lower() == ".pptx":
        units = []
        for s in read_pptx(path):
            units += [(f"S{s.number}", s.number, t) for t in s.paragraphs]
            if notes:
                units += [(f"S{s.number} notes", s.number, t) for t in s.notes]
        return units
    return slide_units_from_text(read_text(path))


def render_report(rep: Report) -> str:
    unit = "characters" if rep.lang == "zh" else "words"
    per = "2000 characters" if rep.lang == "zh" else "1000 words"
    out = [f"# Prose audit: {rep.path}", "",
           f"Language pack: `{rep.lang}`. {rep.units} {unit} of {'slide text' if rep.stats.get('register') == 'slides' else 'prose'}, {rep.sentences} {'text units' if rep.stats.get('register') == 'slides' else 'sentences'}.",
           f"Tells: {rep.count('tell')} ({rep.density()} per {per}). Checks: {rep.count('check')}. Structure: {rep.count('structure')}.",
           ""]
    if rep.stats:
        out.append("Stats: " + ", ".join(f"{k} {v}" for k, v in rep.stats.items()))
        out.append("")
    by_cat = Counter(f.category for f in rep.findings)
    if by_cat:
        out.append("| Category | Kind | Count |")
        out.append("|---|---|---|")
        kinds = {f.category: f.kind for f in rep.findings}
        for cat, n in by_cat.most_common():
            out.append(f"| {cat} | {kinds[cat]} | {n} |")
        out.append("")
    for kind, title in (("tell", "Tells (rewrite)"), ("check", "Checks (verify against the evidence, then decide)"), ("structure", "Structure")):
        items = [f for f in rep.findings if f.kind == kind]
        if not items:
            continue
        out.append(f"## {title}")
        out.append("")
        for f in items:
            ex = f" `{f.excerpt}`" if f.excerpt else ""
            out.append(f"- {f.where or 'L' + str(f.line)} **{f.category}**{ex}: {f.hint}")
        out.append("")
    if not rep.findings:
        out.append("No findings.")
    return "\n".join(out).rstrip() + "\n"


# --------------------------------------------------------------------------
# Facts gate
# --------------------------------------------------------------------------

#: (kind, pattern, split group 1 on commas or semicolons into separate keys)
FACT_PATTERNS: Tuple[Tuple[str, re.Pattern, bool], ...] = (
    ("cite", re.compile(r"\\(?:cite\w*|nocite)\*?(?:\[[^\]]*\])*\{([^}]*)\}"), True),
    ("cite", re.compile(r"\[(@[^\]]+)\]"), True),
    ("cite", re.compile(r"\[(\d+(?:\s*[,–-]\s*\d+)*)\]"), True),
    ("cite", re.compile(r"\(([A-Z][A-Za-z'\-]+(?: et al\.)?(?:,| and| &)[^()]*?\d{4}[a-z]?)\)"), False),
    ("ref", re.compile(r"\\(?:ref|eqref|autoref|cref|Cref)\{([^}]*)\}"), False),
    ("ref", re.compile(r"\b((?:Table|Figure|Fig\.|Eq\.|Equation|Section|Sec\.|Appendix)\s*~?\s*[A-Z]?\d+(?:\.\d+)*[a-z]?)"), False),
    ("ref", re.compile(r"((?:表|圖|图|式|公式|第)\s*[A-Z]?\d+(?:\.\d+)*\s*(?:節|节|章)?)"), False),
    ("math", re.compile(r"(\$[^$]+\$)"), False),
)
NUMBER = re.compile(r"(?<![A-Za-z_\\])[-−]?\d+(?:[.,]\d+)*(?:\s?%)?")


def facts_of(text: str) -> Counter:
    """Multiset of the facts a rewrite must keep: numbers, citations, refs, math."""
    facts: Counter = Counter()
    scrub = text
    for kind, rx, split in FACT_PATTERNS:
        for m in rx.finditer(scrub):
            raw = m.group(1)
            if split:
                for key in re.split(r"[,;]", raw):
                    facts[(kind, key.strip().lstrip("@"))] += 1
            else:
                facts[(kind, " ".join(raw.split()).replace("~", " "))] += 1
            scrub = scrub.replace(m.group(0), " ")
    for m in NUMBER.finditer(scrub):
        facts[("number", m.group(0).replace("−", "-").replace(" ", ""))] += 1
    return facts


def compare(before: str, after: str) -> Dict[str, List[str]]:
    a, b = facts_of(before), facts_of(after)
    dropped = sorted(f"{k}: {v}" for (k, v), n in (a - b).items() for _ in range(n))
    added = sorted(f"{k}: {v}" for (k, v), n in (b - a).items() for _ in range(n))
    return {"dropped": dropped, "added": added, "kept": [str(sum(a.values()))]}


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("paths", nargs="*", type=Path, help="Drafts to audit (.md .txt .tex .docx .pptx .yaml)")
    ap.add_argument("--lang", choices=sorted(p.stem for p in PATTERN_DIR.glob("*.json")),
                    help="Pattern pack; detected from the text when omitted")
    ap.add_argument("--register", choices=("prose", "slides"), default=None,
                    help="prose (default) or slides; .pptx files are always audited as slides")
    ap.add_argument("--no-notes", action="store_true", help="Slides: skip speaker notes")
    ap.add_argument("--long", type=int, help="Override the long-sentence limit")
    ap.add_argument("--max-density", type=float,
                    help="Exit 2 when tells per 1000 words (2000 characters for zh) exceed this")
    ap.add_argument("--compare", nargs=2, type=Path, metavar=("BEFORE", "AFTER"),
                    help="Facts gate: fail if a number, citation, ref or equation changed")
    ap.add_argument("--json", action="store_true", help="Machine-readable output")
    args = ap.parse_args(argv)

    if args.compare:
        try:
            before, after = (read_text(p) for p in args.compare)
        except (OSError, zipfile.BadZipFile, KeyError) as e:
            print(f"error: {e}", file=sys.stderr)
            return 3
        diff = compare(before, after)
        ok = not diff["dropped"] and not diff["added"]
        if args.json:
            print(json.dumps({"ok": ok, **diff}, ensure_ascii=False, indent=2))
        else:
            print("Facts gate: " + ("PASS" if ok else "FAIL") + f" ({diff['kept'][0]} facts in the original)")
            for label in ("dropped", "added"):
                for item in diff[label]:
                    print(f"  {label}: {item}")
        return 0 if ok else 1

    if not args.paths:
        ap.error("give at least one path, or --compare BEFORE AFTER")
    worst = 0
    reports = []
    for p in args.paths:
        try:
            if args.register == "slides" or p.suffix.lower() == ".pptx":
                rep = audit_slides(slide_units(p, not args.no_notes), str(p), args.lang)
            else:
                rep = audit(read_text(p), str(p), args.lang, args.long)
        except (OSError, zipfile.BadZipFile, KeyError, FileNotFoundError) as e:
            print(f"error: {p}: {e}", file=sys.stderr)
            return 3
        reports.append(rep)
        if args.max_density is not None and rep.density() > args.max_density:
            worst = 2
    if args.json:
        print(json.dumps([{
            "path": r.path, "lang": r.lang, "units": r.units, "sentences": r.sentences,
            "density": r.density(), "stats": r.stats,
            "findings": [f.__dict__ for f in r.findings]} for r in reports],
            ensure_ascii=False, indent=2))
    else:
        print("\n".join(render_report(r) for r in reports))
    return worst


if __name__ == "__main__":
    sys.exit(main())
