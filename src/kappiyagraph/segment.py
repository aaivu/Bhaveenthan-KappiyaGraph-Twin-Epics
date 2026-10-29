"""E1: clean and segment the Project Madurai e-texts.

Each physical line of the HTML gets one block type:

  METADATA        Project Madurai header/footer, CSS, URLs
  TOC             table of contents (உள்ளுரை)
  HEADING         kāṇṭam and canto headings
  LABEL           metre/genre labels, e.g. (நிலைமண்டில ஆசிரியப்பா), வேறு, உரைப்பாட்டு மடை
  PREFACE         the பதிகம் of either epic
  VERSE           narrative verse
  PROSE           உரைப்பாட்டு மடை and in-canto கட்டுரை
  POST_VENBA      closing வெண்பா after a canto
  EPILOGUE        kāṇṭam-final and நூற் கட்டுரை with their venbas
  EDITORIAL_NOTE  bracketed notes by the e-text editors
  COLOPHON        முற்றிற்று / முற்றும்
  ARTEFACT        stray markup left by malformed HTML

These releases contain the mūlam only (no urai), so EDITORIAL_NOTE is the only
commentary-like material.

Writes data/processed/lines.jsonl, data/processed/sections.json and
results/corpus/segmentation_audit.json.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import unicodedata
from collections import Counter, defaultdict

from .data import TEXT_BLOCKS, write_json, write_jsonl
from .paths import PROCESSED, RAW, RESULTS

FILES = [
    ("pmuni0046.html", "SIL", "SIL1", "pukar"),
    ("pmuni0111_01.html", "SIL", "SIL2", "madurai"),
    ("pmuni0111_02.html", "SIL", "SIL3", "vanji"),
    ("pmuni0141.html", "MAN", "MAN", None),
]
EPIC_NAME = {"SIL": "silappatikaram", "MAN": "manimekalai"}

TAMIL = re.compile(r"[஀-௿]")
HEAD_RE = re.compile(
    r"^(?P<num>\d{1,2})\s*\.?\s+(?P<title>[஀-௿][஀-௿\s]*?(காதை|கதை|வரி|மாலை|குரவை|பாடல்))\s*$")
KANDAM_RE = re.compile(r"(\d\.\s*)?(புகார்|மதுரை|வஞ்சி)க்?\s*காண்டம்")
TRAIL_NUM = re.compile(r"[\s ]+(\d{1,3})\s*$")
ROW_ID = re.compile(r"@@ID (\d\d-\d{3})@@")
VOWEL_SIGN_START = re.compile(r"^[ா-்ௗ]")

LABEL_PATTERNS = [
    re.compile(r"^\((?!ஆசிரியர்)[^)]{2,40}\)$"),
    re.compile(r"^வேறு\s*(\(.*\))?$"),
    re.compile(r"^(நேரிசை\s*)?வெண்பா\.?$"),
    re.compile(r"^(உரைப்\s*பாட்டு\s*மடை|உரைப்பாட்டுமடை|பாட்டு\s*மடை|துறைப்\s*பாட்டு\s*மடை|பாட்டு"
               r"|உள்வரி வாழ்த்து|அம்மானை வரி|கந்துக வரி|ஊசல் வரி|வள்ளைப் பாட்டு)\.?$"),
    re.compile(r"^(நூற்\s*)?கட்டுரை$"),
]

# Song cantos whose printed numbers count stanzas rather than lines.
STANZA_SECTIONS = {("SIL", s) for s in (1, 7, 12, 17, 24, 29)}
MAN_AUTHOR_LINE = "(ஆசிரியர் - சீத்தலைச்சாத்தனார்)"


def clean(s: str) -> str:
    s = unicodedata.normalize("NFC", s)
    s = s.replace("﻿", "").replace(" ", " ").replace("\t", " ")
    s = re.sub(r"[​-‍]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def html_lines(raw: str, man: bool) -> list[str]:
    """Visible text lines in document order. Maṇimēkalai row ids become @@ID ..@@ lines."""
    s = raw
    if man:
        s = re.sub(r"<td valign=bottom>\s*(\d\d-\d{3})\s*</tr>", r"\n@@ID \1@@\n", s, flags=re.I)
    s = re.sub(r"(?is)<style.*?</style>", "\n@@CSS@@\n", s)
    s = re.sub(r"(?i)<br\s*/?>|</p>|<p[^>]*>|</tr>|</h\d>|<h\d[^>]*>|<hr[^>]*>|</td>|</li>|</center>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s))
    return [c for c in (clean(x) for x in s.split("\n")) if c]


def is_label(t: str) -> bool:
    return any(p.match(t) for p in LABEL_PATTERNS)


def label_state(core: str, state: str, after_venba: bool, epic: str, section_no) -> tuple[str, bool]:
    """New running block type after a label line."""
    if "வெண்பா" in core and not core.startswith("கலி") and "சிந்தியல்" not in core:
        return ("EPILOGUE" if state == "EPILOGUE" else "POST_VENBA"), True
    if core in ("கட்டுரை", "நூற்கட்டுரை", "வேறு(கட்டுரை)"):
        # Only SIL 7 has an in-canto கட்டுரை that is prose rather than an epilogue.
        if after_venba or core == "நூற்கட்டுரை" or (epic == "SIL" and section_no != 7):
            return "EPILOGUE", after_venba
        return "PROSE", after_venba
    if "உரைப்பாட்டு" in core:
        return "PROSE", after_venba
    if state in ("PREFACE", "EPILOGUE"):
        return state, after_venba
    return "VERSE", after_venba


def segment_file(fname: str, epic: str, text_id: str, kandam: str | None) -> list[dict]:
    raw = (RAW / fname).read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    recs: list[dict] = []
    section_no = section_title = None
    state, sub_label = "METADATA", None
    resume_state = "VERSE"
    in_toc = started = after_venba = False
    seen_heads: set[int] = set()
    per_block = Counter()

    def add(text, btype, num=None, label=None):
        rec = {
            "epic": EPIC_NAME[epic], "epic_code": epic, "text_id": text_id, "kandam": kandam,
            "section_no": section_no, "section_title": section_title,
            "block_type": btype, "sub_label": label, "text": text,
            "printed_line_no": num, "source_file": fname, "source_sha256": sha,
        }
        if btype in TEXT_BLOCKS:
            per_block[(section_no, btype)] += 1
            rec["line_in_block_type"] = per_block[(section_no, btype)]
        recs.append(rec)

    for t in html_lines(raw.decode("utf-8"), man=(epic == "MAN")):
        if t == "@@CSS@@":
            continue
        m_id = ROW_ID.fullmatch(t)
        if m_id:
            for r in reversed(recs):
                if r["block_type"] not in ("METADATA", "HEADING", "LABEL", "TOC"):
                    r["pm_row_id"] = m_id.group(1)
                    break
            continue

        # Front matter. The MAN author line appears twice; the second one opens the பதிகம்.
        if not started:
            if epic == "SIL" and (t.startswith("பதிகம்") or HEAD_RE.match(t) or t == "உள்ளுரை"):
                started = True
            elif epic == "MAN" and t == MAN_AUTHOR_LINE and any(r["text"] == t for r in recs):
                started = True
                add(t, "METADATA")
                section_no, section_title, state = 0, "பதிகம்", "PREFACE"
                continue
            else:
                add(t, "METADATA")
                continue

        if not TAMIL.search(t):
            if re.search(r"[A-Za-z]{3,}", t):
                add(t, "METADATA")
                continue
            if not re.fullmatch(r"\d{1,3}", t):
                add(t, "ARTEFACT")
                continue

        if t == "உள்ளுரை":
            in_toc = True
            add(t, "TOC")
            continue
        hm = HEAD_RE.match(t)
        man_canto9 = epic == "MAN" and t.startswith("பீடிகை கண்டு பிறப்புணர்ந்த காதை")  # unnumbered heading
        if in_toc:
            if hm and int(hm.group("num")) in seen_heads:
                in_toc = False  # the first repeated heading starts the text proper
            else:
                if hm:
                    seen_heads.add(int(hm.group("num")))
                add(t, "TOC")
                continue

        if t.startswith("பதிகம்") and section_no is None:
            section_no, section_title, state = 0, "பதிகம்", "PREFACE"
            add(t, "HEADING")
            continue
        if KANDAM_RE.fullmatch(t):
            add(t, "HEADING")
            continue
        if hm or man_canto9:
            section_no = 9 if man_canto9 else int(hm.group("num"))
            section_title = t if man_canto9 else hm.group("title").strip()
            state, sub_label, after_venba = "VERSE", None, False
            add(t, "HEADING")
            continue

        if re.search(r"முற்றிற்று|^முற்றும்\.?$", t) and len(t) < 40 and not TRAIL_NUM.search(t):
            add(t, "COLOPHON")
            continue
        if t.startswith("["):
            add(t, "EDITORIAL_NOTE")
            if not t.endswith("]"):
                resume_state, state = state, "EDITORIAL_NOTE"
            continue
        if state == "EDITORIAL_NOTE":
            add(t, "EDITORIAL_NOTE")
            if t.endswith("]"):
                state = resume_state
            continue

        if is_label(t):
            core = t.strip("().").replace(" ", "")
            state, after_venba = label_state(core, state, after_venba, epic, section_no)
            sub_label = t
            add(t, "LABEL", label=t)
            continue

        # A printed line number that fell onto its own line belongs to the previous line.
        if re.fullmatch(r"\d{1,3}", t):
            for r in reversed(recs):
                if r["block_type"] in TEXT_BLOCKS:
                    r["printed_line_no"] = int(t)
                    r.setdefault("repairs", []).append("number_on_own_line")
                    break
            continue
        # A line starting with a vowel sign was broken inside a word.
        if VOWEL_SIGN_START.match(t) and recs and recs[-1]["block_type"] in TEXT_BLOCKS:
            prev = recs[-1]
            prev["text"] += t
            prev.setdefault("repairs", []).append("rejoined_split_word")
            mnum = TRAIL_NUM.search(prev["text"])
            if mnum and epic == "SIL":
                prev["printed_line_no"] = int(mnum.group(1))
                prev["text"] = prev["text"][: mnum.start()].rstrip()
            continue

        num = None
        mnum = TRAIL_NUM.search(t)
        if mnum and epic == "SIL":
            num = int(mnum.group(1))
            t = t[: mnum.start()].rstrip()
        add(t, state, num=num, label=sub_label)

    return recs


def validate_sil(recs: list[dict]) -> dict:
    """Printed line numbers should match a running count within each labelled run."""
    ok = bad = 0
    examples = []
    run = defaultdict(int)
    key_prev = None
    for r in recs:
        if r["epic_code"] != "SIL" or r["block_type"] not in TEXT_BLOCKS:
            if r["block_type"] in ("LABEL", "HEADING"):
                key_prev = None
            continue
        key = (r["text_id"], r["section_no"], r["block_type"], r["sub_label"])
        if key != key_prev:
            key_prev = key
        run[key] += 1
        if r["printed_line_no"] is None or r.get("number_kind") == "stanza":
            continue
        if r["printed_line_no"] == run[key]:
            ok += 1
        else:
            bad += 1
            if len(examples) < 25:
                examples.append({"section": r["section_no"], "block": r["block_type"],
                                 "printed": r["printed_line_no"], "counted": run[key]})
            run[key] = r["printed_line_no"]
    return {"numbered_lines_checked": ok + bad, "matches": ok, "mismatches": bad,
            "mismatch_examples": examples}


def validate_man(recs: list[dict]) -> dict:
    """Project Madurai prints 'SS-LLL' every few lines of Maṇimēkalai; check our counts against it."""
    ok = bad = 0
    examples = []
    count = Counter()
    for r in recs:
        if r["epic_code"] != "MAN" or r["block_type"] not in ("VERSE", "PREFACE"):
            continue
        count[r["section_no"]] += 1
        rid = r.get("pm_row_id")
        if not rid:
            continue
        sec, line_no = int(rid[:2]), int(rid[3:])
        if sec == r["section_no"] and line_no == count[sec]:
            ok += 1
        else:
            bad += 1
            if len(examples) < 25:
                examples.append({"row_id": rid, "section_assigned": r["section_no"],
                                 "counted": count[r["section_no"]]})
    return {"row_ids_checked": ok + bad, "matches": ok, "mismatches": bad, "mismatch_examples": examples}


def flag_interpolations(recs: list[dict]) -> None:
    """Mark verse lines that an editorial note calls a later interpolation (இடைச்செருகல்).

    The ranges are read from the note itself (e.g. "17 முதல் 33 வரையும்").
    """
    notes = defaultdict(list)
    for r in recs:
        if r["block_type"] == "EDITORIAL_NOTE":
            notes[(r["epic_code"], r["section_no"])].append(r["text"])
    ranges = {}
    for key, texts in notes.items():
        joined = " ".join(texts)
        if re.search(r"இடைச்\s*(செருகல்|சேர்க்கை)", joined):
            rs = [(int(a), int(b)) for a, b in re.findall(r"(\d+)\s*முதல்\s*(\d+)", joined)]
            rs += [(int(a), int(a)) for a in re.findall(r"(\d+)\s*ஆம்\s*வரி", joined)]
            ranges[key] = rs
    for r in recs:
        rs = ranges.get((r["epic_code"], r["section_no"]))
        if rs and r["block_type"] == "VERSE":
            n = r["line_in_block_type"]
            r["editorial_interpolation"] = any(a <= n <= b for a, b in rs)


def main():
    recs = [r for f in FILES for r in segment_file(*f)]
    flag_interpolations(recs)

    for r in recs:
        if r.get("printed_line_no") is not None:
            r["number_kind"] = "stanza" if (r["epic_code"], r["section_no"]) in STANZA_SECTIONS else "line"
        if r["block_type"] in ("VERSE", "PROSE") and len(r["text"].split()) == 1 and len(r["text"]) <= 10:
            r["detached_word"] = True  # தனிச்சொல் or refrain; editions differ on counting it

    per = Counter()
    for r in recs:
        if r["block_type"] in TEXT_BLOCKS:
            key = (r["epic_code"], r["section_no"])
            per[key] += 1
            r["uid"] = f"{r['epic_code']}-{r['section_no']:02d}-{per[key]:04d}"
        else:
            r["uid"] = None
    write_jsonl(PROCESSED / "lines.jsonl", recs)

    secs = {}
    for r in recs:
        if r["uid"] is None:
            continue
        k = f"{r['epic_code']}-{r['section_no']:02d}"
        s = secs.setdefault(k, {"epic": r["epic"], "section_no": r["section_no"], "title": r["section_title"],
                                "kandam": r["kandam"], "lines": Counter(), "tokens": 0, "chars": 0})
        s["lines"][r["block_type"]] += 1
        s["tokens"] += len(r["text"].split())
        s["chars"] += len(TAMIL.findall(r["text"]))
    for s in secs.values():
        s["lines"] = dict(s["lines"])
    write_json(PROCESSED / "sections.json", secs)

    audit = {"block_type_counts": {}, "sections_found": {}, "validation": {}}
    for epic in ("SIL", "MAN"):
        rows = [r for r in recs if r["epic_code"] == epic]
        audit["block_type_counts"][epic] = dict(Counter(r["block_type"] for r in rows))
        audit["sections_found"][epic] = sorted({r["section_no"] for r in rows if r["section_no"] is not None})
        text = [r for r in rows if r["uid"]]
        toks = [w for r in text for w in r["text"].split()]
        audit[f"{epic}_tokens_whitespace"] = len(toks)
        audit[f"{epic}_types_whitespace"] = len(set(toks))
        audit[f"{epic}_tamil_chars"] = sum(len(TAMIL.findall(r["text"])) for r in text)
    audit["validation"]["SIL_printed_line_numbers"] = validate_sil(recs)
    audit["validation"]["MAN_row_ids"] = validate_man(recs)
    audit["editorial_notes"] = [r["text"] for r in recs if r["block_type"] == "EDITORIAL_NOTE"]
    audit["traditional_commentary_lines"] = 0
    audit["note"] = ("Project Madurai releases 46/111/141 contain the mūlam only; no traditional urai. "
                     "Whitespace token counts are not comparable across the epics: the Silappatikāram "
                     "e-text keeps sandhi-joined forms, the Maṇimēkalai e-text separates words.")
    write_json(RESULTS / "corpus" / "segmentation_audit.json", audit)
    print(json.dumps(audit["validation"], ensure_ascii=False, indent=1)[:1500])


if __name__ == "__main__":
    main()
