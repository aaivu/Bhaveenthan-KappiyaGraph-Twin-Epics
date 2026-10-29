"""Collect the Tamil lines, an ISO 15919 romanisation and the event records for the paper's
three case studies. Writes results/comparison/case_studies.json.

    PYTHONPATH=src python scripts/case_studies.py
"""
import json

from kappiyagraph.data import lines_by_uid, load_curated
from kappiyagraph.paths import ROOT

V = {"அ": "a", "ஆ": "ā", "இ": "i", "ஈ": "ī", "உ": "u", "ஊ": "ū", "எ": "e", "ஏ": "ē", "ஐ": "ai",
     "ஒ": "o", "ஓ": "ō", "ஔ": "au", "ஃ": "ḵ"}
C = {"க": "k", "ங": "ṅ", "ச": "c", "ஞ": "ñ", "ட": "ṭ", "ண": "ṇ", "த": "t", "ந": "n", "ப": "p", "ம": "m",
     "ய": "y", "ர": "r", "ல": "l", "வ": "v", "ழ": "ḻ", "ள": "ḷ", "ற": "ṟ", "ன": "ṉ", "ஜ": "j", "ஷ": "ṣ",
     "ஸ": "s", "ஹ": "h"}
S = {"ா": "ā", "ி": "i", "ீ": "ī", "ு": "u", "ூ": "ū", "ெ": "e", "ே": "ē", "ை": "ai", "ொ": "o", "ோ": "ō",
     "ௌ": "au", "்": ""}


def romanise(text: str) -> str:
    out, i = [], 0
    while i < len(text):
        ch = text[i]
        if ch in C:
            nxt = text[i + 1] if i + 1 < len(text) else ""
            if nxt in S:
                out.append(C[ch] + S[nxt])
                i += 2
                continue
            out.append(C[ch] + "a")
        elif ch in V:
            out.append(V[ch])
        elif ch in S:
            out.append(S[ch])
        else:
            out.append(ch)
        i += 1
    return "".join(out)


CASES = [
    ("case1", ["SIL-20-0082", "SIL-20-0083", "SIL-20-0084", "SIL-20-0085", "SIL-20-0086", "SIL-20-0087",
               "SIL-20-0088"], ["SIL-20-E016", "SIL-20-E017", "SIL-20-E018"]),
    ("case2a", ["MAN-17-0017", "MAN-17-0018", "MAN-17-0019", "MAN-17-0020"], ["MAN-17-E003"]),
    ("case2b", ["MAN-11-0092", "MAN-11-0093", "MAN-11-0094", "MAN-11-0095", "MAN-11-0096"], ["MAN-11-E013"]),
    ("case3", ["MAN-13-0109", "MAN-13-0110", "MAN-13-0111", "MAN-13-0112"], ["MAN-13-E018"]),
]


def main():
    lines = lines_by_uid()
    events = {e["event_id"]: e for e in load_curated()}
    out = {}
    for key, uids, eids in CASES:
        out[key] = {"lines": [{"uid": u, "tamil": lines[u]["text"].rstrip(" 0123456789"),
                               "roman": romanise(lines[u]["text"].rstrip(" 0123456789"))} for u in uids],
                    "events": [{k: events[e].get(k) for k in ("event_id", "action_class", "moral_valence",
                                                               "initiator", "target", "beneficiary", "addressee",
                                                               "narrative_status", "evidence", "gloss", "method")}
                               for e in eids]}
    target = ROOT / "results" / "comparison" / "case_studies.json"
    target.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, v in out.items():
        print(k)
        for row in v["lines"]:
            print("  ", row["uid"], row["tamil"], "|", row["roman"])
        for e in v["events"]:
            print("  ", e)


if __name__ == "__main__":
    main()
