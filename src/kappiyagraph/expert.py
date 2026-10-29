"""Expert agreement and the expert-adjudicated NER reference.

Reads annotation/expert_review/{expert_answers,name_answers,name_adjudication,corrections}.json.
Writes
  annotation/reference_pilot_adjudicated.jsonl   NER pilot after the expert's corrections
  results/review/expert_agreement.json                  accuracy of the drafted annotations against the
                                                 expert (Wilson 95% intervals), Cohen's kappa for
                                                 action type and narrative status, and a log of the
                                                 comments that conflict with the cited lines
"""
from __future__ import annotations

import json
import math
from collections import Counter

from .data import read_jsonl, write_json, write_jsonl
from .paths import ANNOTATION, RESULTS

REVIEW = ANNOTATION / "expert_review"


def wilson(k: int, n: int) -> list | None:
    if n == 0:
        return None
    z = 1.96
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [round(centre - half, 3), round(min(1.0, centre + half), 3)]


def kappa(pairs: list[tuple]) -> float | None:
    if not pairs:
        return None
    n = len(pairs)
    observed = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    expected = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return round((observed - expected) / (1 - expected), 3) if expected < 1 else 1.0


def tally(answers: list[dict], key: str, good=("Yes",)) -> dict:
    c = Counter(a[key] for a in answers if a.get(key))
    decided = sum(v for k, v in c.items() if k != "Unsure")
    k = sum(c[g] for g in good)
    return {"answers": dict(c), "n_decided": decided, "share": round(k / decided, 3) if decided else None,
            "ci95": wilson(k, decided)}


def event_agreement() -> dict:
    answers = json.loads((REVIEW / "expert_answers.json").read_text(encoding="utf-8"))
    corr = json.loads((REVIEW / "corrections.json").read_text(encoding="utf-8"))
    status_pairs, class_pairs = [], []
    for a in answers:
        drafted_status, drafted_class = a["drafted_status"], a["drafted_class"]
        if a.get("q5") in ("Yes", "No"):
            expert_status = a["q5_fix"] if a["q5"] == "No" and a.get("q5_fix") else drafted_status
            status_pairs.append((drafted_status, expert_status))
        if a.get("q2") in ("Yes", "No"):
            expert_class = a["q2_fix"] if a["q2"] == "No" and a.get("q2_fix") else drafted_class
            class_pairs.append((drafted_class, expert_class))
    by_priority = {}
    for tier in ("A", "B"):
        sub = [a for a in answers if a.get("priority") == tier]
        by_priority[tier] = {"n": len(sub), "evidence_supports": tally(sub, "q1"),
                             "actor_correct": tally(sub, "q3"), "status_correct": tally(sub, "q5")}
    conflicts = [{"row": e["row"], "event_id": e["event_id"], "note": e["expert"]}
                 for e in corr["edits"] if e.get("conflict") or e.get("conflict_partial")]
    return {
        "n_reviewed": len(answers),
        "evidence_supports_event": tally(answers, "q1"),
        "evidence_supports_event_incl_partly": tally(answers, "q1", ("Yes", "Partly")),
        "action_type_correct": tally(answers, "q2"),
        "initiator_correct": tally(answers, "q3"),
        "target_beneficiary_correct": tally(answers, "q4"),
        "target_beneficiary_correct_incl_partly": tally(answers, "q4", ("Yes", "Partly")),
        "status_correct": tally(answers, "q5"),
        "kappa_action_type": kappa(class_pairs),
        "kappa_status": kappa(status_pairs),
        "n_comments": sum(1 for a in answers if a.get("comment") or a.get("q4_fix") or a.get("q3_fix")),
        "n_corrections_applied": sum(1 for e in corr["edits"] if e.get("set")),
        "n_events_added_from_comments": len(corr.get("added_events", [])),
        "by_priority": by_priority,
        "comments_conflicting_with_cited_lines": conflicts,
    }


def adjudicated_reference() -> dict:
    adj = json.loads((REVIEW / "name_adjudication.json").read_text(encoding="utf-8"))["lines"]
    answers = {a["uid"]: a for a in json.loads((REVIEW / "name_answers.json").read_text(encoding="utf-8"))}
    rows = list(read_jsonl(ANNOTATION / "reference_pilot.jsonl"))
    kinds = Counter()
    for row in rows:
        fix = adj.get(row["uid"], {})
        for m in row["mentions"]:
            m["entity"] = fix.get("replace", {}).get(m["entity"], m["entity"])
        for surface, eid, kind in fix.get("add", []):
            start = row["text"].find(surface)
            row["mentions"].append({"surface": surface, "entity": eid, "kind": kind, "start": start,
                                    "end": start + len(surface) if start >= 0 else -1, "source": "expert"})
        row["expert_verdict"] = answers.get(row["uid"], {}).get("q1")
        row["annotator"] = "expert-adjudicated"
        kinds.update(m["kind"] for m in row["mentions"])
    write_jsonl(ANNOTATION / "reference_pilot_adjudicated.jsonl", rows)
    verdicts = Counter(a["q1"] for a in answers.values())
    n_lines_with = sum(1 for r in rows if r["mentions"])
    return {"lines": len(rows), "lines_with_mentions": n_lines_with, "mentions": sum(kinds.values()),
            "by_kind": dict(kinds), "expert_verdicts_on_drafted_lines": dict(verdicts),
            "replacements": sum(len(v.get("replace", {})) for v in adj.values()),
            "additions": sum(len(v.get("add", [])) for v in adj.values())}


def main():
    res = {"events": event_agreement(), "ner_reference": adjudicated_reference()}
    write_json(RESULTS / "review" / "expert_agreement.json", res)
    ev = res["events"]
    for k in ("evidence_supports_event", "action_type_correct", "initiator_correct",
              "target_beneficiary_correct", "status_correct"):
        print(f"{k:32s} {ev[k]['share']} {ev[k]['ci95']} n={ev[k]['n_decided']}")
    print("kappa type/status:", ev["kappa_action_type"], ev["kappa_status"])
    print("NER reference:", res["ner_reference"])


if __name__ == "__main__":
    main()
