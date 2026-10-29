"""Score a returned expert-review workbook and re-run the key comparison on corrected data.

    PYTHONPATH=src python scripts/score_expert_review.py annotation/expert_review/KappiyaGraph_expert_review_XX.xlsx

Writes
  results/review/expert_agreement.json                     accuracy of the silver annotations (Wilson 95% CIs),
                                                    Cohen's kappa for action type and status, and
                                                    E8 recomputed with the expert's corrections
  annotation/expert_review/adjudicated_events.jsonl the reviewed events with corrections applied
  annotation/reference_pilot_adjudicated.jsonl      the NER pilot with the expert's corrections

Rows whose Q1 answer is empty are skipped, so a partly completed file can be scored.
"""
import math
import re
import sys
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook

from kappiyagraph.agency import share
from kappiyagraph.data import lines_by_uid, load_curated, read_jsonl, write_json, write_jsonl
from kappiyagraph.graphs import load_events
from kappiyagraph.ner import compile_lexicon, load_lexicon, prf, score, tag_line
from kappiyagraph.paths import ANNOTATION, RESULTS
from kappiyagraph.schema import CLASS_LAYER, CLASS_VALENCE, EPICS, STATUSES, VALENCES
from kappiyagraph.stats import permutation_test

COL = {"id": 1, "priority": 2, "class": 8, "status": 14, "q1": 16, "q2": 17, "q2_fix": 18, "q3": 19,
       "q3_fix": 20, "q4": 21, "q4_fix": 22, "q5": 23, "q5_fix": 24, "comment": 25, "event_id": 26}


def wilson(k: int, n: int):
    if n == 0:
        return None
    z = 1.96
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [round(centre - half, 3), round(centre + half, 3)]


def kappa(pairs: list[tuple]) -> float | None:
    if not pairs:
        return None
    n = len(pairs)
    observed = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    expected = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return round((observed - expected) / (1 - expected), 3) if expected < 1 else None


def answer(ws, row, key):
    v = ws.cell(row=row, column=COL[key]).value
    return str(v).strip() if v is not None else ""


def entity_id(text: str, lexicon: dict) -> str | None:
    """Accept 'kannaki', 'Kaṇṇaki  [kannaki]' or a lexicon label."""
    if not text:
        return None
    m = re.search(r"\[([a-z0-9_]+)\]", text)
    if m:
        return m.group(1)
    t = text.strip().lower().replace(" ", "_")
    if t in lexicon:
        return t
    for eid, entry in lexicon.items():
        if (entry.get("label") or "").lower() == text.strip().lower():
            return eid
    return None


def score_events(ws, events_by_id, lexicon):
    tallies = {q: Counter() for q in ("q1", "q2", "q3", "q4", "q5")}
    status_pairs, class_pairs = [], []
    adjudicated, unresolved = [], []
    for row in range(3, ws.max_row + 1):
        eid = answer(ws, row, "event_id")
        if not eid or not answer(ws, row, "q1"):
            continue
        ev = dict(events_by_id[eid])
        for q in tallies:
            a = answer(ws, row, q)
            if a:
                tallies[q][a] += 1
        ev["expert_q1"] = answer(ws, row, "q1")
        if answer(ws, row, "q2") == "No" and answer(ws, row, "q2_fix") in CLASS_LAYER:
            ev["action_class"] = answer(ws, row, "q2_fix")
            ev["moral_valence"] = CLASS_VALENCE.get(ev["action_class"], "NONE")
        class_pairs.append((events_by_id[eid]["action_class"], ev["action_class"]))
        if answer(ws, row, "q5") == "No" and answer(ws, row, "q5_fix") in STATUSES:
            ev["narrative_status"] = answer(ws, row, "q5_fix")
        status_pairs.append((events_by_id[eid]["narrative_status"], ev["narrative_status"]))
        if answer(ws, row, "q3") == "No":
            fixed = entity_id(answer(ws, row, "q3_fix"), lexicon)
            if fixed:
                ev["initiator"] = fixed
            else:
                unresolved.append({"event_id": eid, "field": "initiator", "expert": answer(ws, row, "q3_fix")})
        if answer(ws, row, "comment"):
            ev["expert_comment"] = answer(ws, row, "comment")
        ev["method"] = "human-gold" if ev["expert_q1"] in ("Yes", "Partly") else ev["method"]
        adjudicated.append(ev)

    def summary(q, good=("Yes",)):
        c = tallies[q]
        n = sum(v for k, v in c.items() if k != "Unsure")
        k = sum(c[g] for g in good)
        return {"answers": dict(c), "n_decided": n, "share_yes": round(k / n, 3) if n else None,
                "ci95": wilson(k, n)}

    return {
        "n_reviewed": len(adjudicated),
        "evidence_supports_event": summary("q1"),
        "evidence_supports_event_incl_partly": summary("q1", ("Yes", "Partly")),
        "action_type_correct": summary("q2"),
        "initiator_correct": summary("q3"),
        "target_beneficiary_correct": summary("q4", ("Yes", "Partly")),
        "status_correct": summary("q5"),
        "kappa_action_type_silver_vs_expert": kappa(class_pairs),
        "kappa_status_silver_vs_expert": kappa(status_pairs),
        "unresolved_corrections": unresolved,
    }, adjudicated


def corrected_e8(adjudicated):
    """E8 on the full analysis set with the expert's corrections applied and rejected events removed."""
    fixes = {e["event_id"]: e for e in adjudicated}
    events = []
    for e in load_events():
        f = fixes.get(e["event_id"])
        if f is None:
            events.append(e)
        elif f["expert_q1"] != "No":
            events.append(f)
    out = {}
    for cat in VALENCES:
        sil = share([e for e in events if e["epic"] == EPICS[0]], cat)
        man = share([e for e in events if e["epic"] == EPICS[1]], cat)
        diff, p = permutation_test(events, lambda s, c=cat: share(s, c))
        out[cat] = {"R_action_SIL": round(sil, 4), "R_action_MAN": round(man, 4), "SIL_minus_MAN": diff,
                    "permutation_p": p}
    out["n_events"] = len(events)
    out["n_rejected_by_expert"] = sum(f["expert_q1"] == "No" for f in adjudicated)
    return out


def score_names(ws, lexicon):
    lines = lines_by_uid()
    rows = {r["uid"]: r for r in read_jsonl(ANNOTATION / "reference_pilot.jsonl")}
    reviewed, wrong_total = 0, 0
    for row in range(3, ws.max_row + 1):
        uid = ws.cell(row=row, column=1).value
        verdict = ws.cell(row=row, column=6).value
        if uid not in rows or not verdict:
            continue
        reviewed += 1
        rec = rows[uid]
        wrong = str(ws.cell(row=row, column=7).value or "")
        if verdict == "No" and wrong:
            before = len(rec["mentions"])
            rec["mentions"] = [m for m in rec["mentions"] if m["surface"] not in wrong and m["entity"] not in wrong]
            wrong_total += before - len(rec["mentions"])
        missing = str(ws.cell(row=row, column=8).value or "")
        for item in filter(None, (x.strip() for x in missing.split(";"))):
            if "→" not in item:
                continue
            surface, who = (x.strip() for x in item.split("→", 1))
            eid = entity_id(who, lexicon) or who.lower().replace(" ", "_")
            start = rec["text"].find(surface)
            rec["mentions"].append({"surface": surface, "entity": eid, "kind": "EPITHET",
                                    "start": start, "end": start + len(surface) if start >= 0 else -1})
        rec["annotator"] = "expert-adjudicated"
    write_jsonl(ANNOTATION / "reference_pilot_adjudicated.jsonl", rows.values())
    ref = {u: {m["entity"] for m in r["mentions"]} for u, r in rows.items()}
    result = {"lines_reviewed": reviewed, "silver_mentions_removed": wrong_total}
    for name, epithets in (("lexical-names", False), ("lexical-full", True)):
        rules = compile_lexicon(lexicon, epithets)
        pred = {u: {m["entity"] for m in tag_line(lines[u], rules)} for u in ref}
        p, r, f = prf(*score(ref, pred))
        result[name] = {"precision": round(p, 3), "recall": round(r, 3), "f1": round(f, 3)}
    return result


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    wb = load_workbook(Path(sys.argv[1]), data_only=True)
    lexicon = load_lexicon()
    events_by_id = {e["event_id"]: e for e in load_curated()}
    agreement, adjudicated = score_events(wb["A_Events"], events_by_id, lexicon)
    agreement["E8_with_expert_corrections"] = corrected_e8(adjudicated)
    agreement["ner_pilot_adjudicated"] = score_names(wb["B_Names"], lexicon)
    write_jsonl(ANNOTATION / "expert_review" / "adjudicated_events.jsonl", adjudicated)
    write_json(RESULTS / "review" / "expert_agreement.json", agreement)
    for k in ("n_reviewed", "evidence_supports_event", "action_type_correct", "initiator_correct",
              "status_correct", "kappa_action_type_silver_vs_expert", "kappa_status_silver_vs_expert"):
        print(k, agreement[k])
    print("E8 corrected:", agreement["E8_with_expert_corrections"]["JUSTICE"])


if __name__ == "__main__":
    main()
