"""Build the event graph: curated tables plus the expert's corrections, as schema-valid JSONL.

Input:  annotation/curated/{SIL,MAN}_*.tsv           drafted event tables (pipe-delimited)
        annotation/expert_review/corrections.json   expert corrections, aliases and added events
        annotation/expert_review/expert_answers.json which events the expert reviewed
Output: data/processed/events_curated.jsonl, results/review/annotation_validation.json

Checks: field count, known action class and status, entity id format, every evidence
uid exists and lies in the stated canto, and JSON-schema validity. Reviewed events are
marked method="human-gold" (unless the expert's note conflicts with the cited lines);
the rest keep method="llm-curated".
"""
from __future__ import annotations

import json
import os
import re
import sys
from collections import Counter

import jsonschema

from .data import lines_by_uid, write_json, write_jsonl
from .paths import ANNOTATION, LEXICON, PROCESSED, RESULTS, ROOT
from .schema import CLASS_LAYER, CLASS_VALENCE, EPIC_CODE, ROLES, STATUSES

FIELDS = ["sec", "evidence", "action", "gloss", "class", "initiator", "target",
          "beneficiary", "addressee", "status", "speaker", "conf"]

# Spelling variants in the tables, mapped to the lexicon id.
ENTITY_ALIASES = {"killi_valavan": "killivalavan"}
ENTITY_RE = re.compile(r"^[a-z][a-z0-9_]*$")
# Statuses whose free-text note may begin with the voice that asserts the event.
SPEAKER_STATUSES = {"REPORTED_EVENT", "DOCTRINAL", "EMBEDDED_PAST", "PROPHECY"}


def entity(x: str) -> str | None:
    x = x.strip()
    return ENTITY_ALIASES.get(x, x) if x else None


def parse_table(path, uids, problems) -> list[dict]:
    code = path.name[:3]
    epic = {v: k for k, v in EPIC_CODE.items()}[code]
    events = []
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.startswith("#"):
            continue
        where = f"{path.name}:{n}"
        parts = raw.split("|")
        if len(parts) != len(FIELDS):
            problems.append({"where": where, "error": f"{len(parts)} fields"})
            continue
        row = dict(zip(FIELDS, parts, strict=True))

        evidence = []
        for ref in filter(None, (x.strip() for x in row["evidence"].split(","))):
            uid = f"{code}-{ref}" if re.fullmatch(r"\d{2}-\d{4}", ref) else ref
            if uid in uids:
                evidence.append(uid)
            else:
                problems.append({"where": where, "error": f"unknown uid {uid}"})
        if not evidence:
            problems.append({"where": where, "error": "no valid evidence"})
            continue

        cls, status = row["class"].strip(), row["status"].strip()
        if cls not in CLASS_LAYER:
            problems.append({"where": where, "error": f"unknown class {cls}"})
        if status not in STATUSES:
            problems.append({"where": where, "error": f"unknown status {status}"})
        roles = {k: entity(row[k]) for k in ROLES}
        for k, v in roles.items():
            if v and not ENTITY_RE.match(v):
                problems.append({"where": where, "error": f"bad entity id {k}={v}"})

        note = row["speaker"].strip()
        speaker = None
        m = re.match(r"^([a-z][a-z0-9_]*)\b", note)
        if m and status in SPEAKER_STATUSES and not note.startswith(("as ", "also ", "with ")):
            speaker = entity(m.group(1))

        ev = {
            "epic": epic,
            "section_no": int(row["sec"]),
            "action": row["action"].strip(),
            "gloss": row["gloss"].strip(),
            "action_class": cls,
            "moral_valence": CLASS_VALENCE.get(cls, "NONE"),
            "layer": CLASS_LAYER.get(cls, "NARRATIVE"),
            **roles,
            "speaker": speaker,
            "narrative_status": status,
            "polarity": "negated" if "negated" in note.lower() else "positive",
            "evidence": evidence,
            "confidence": float(row["conf"]),
            "method": "llm-curated",
        }
        if note:
            ev["notes"] = note
        events.append(ev)
    return events


def assign_ids(events: list[dict]) -> None:
    events.sort(key=lambda e: (e["epic"] != "silappatikaram", e["section_no"],
                               min(int(u[-4:]) for u in e["evidence"])))
    seen = Counter()
    for e in events:
        code = EPIC_CODE[e["epic"]]
        seen[(code, e["section_no"])] += 1
        e["event_id"] = f"{code}-{e['section_no']:02d}-E{seen[(code, e['section_no'])]:03d}"


def apply_expert_review(events: list[dict], uids: dict, problems: list) -> dict:
    review_dir = ANNOTATION / "expert_review"
    corr_path, ans_path = review_dir / "corrections.json", review_dir / "expert_answers.json"
    if not corr_path.exists():
        return {"applied": False}
    corr = json.loads(corr_path.read_text(encoding="utf-8"))
    reviewed = {a["event_id"] for a in json.loads(ans_path.read_text(encoding="utf-8"))} if ans_path.exists() else set()
    by_id = {e["event_id"]: e for e in events}
    conflicts = set()
    for edit in corr["edits"]:
        e = by_id.get(edit["event_id"])
        if e is None:
            problems.append({"where": edit["row"], "error": f"correction for unknown {edit['event_id']}"})
            continue
        if edit.get("conflict"):
            conflicts.add(e["event_id"])
        for k, v in edit.get("set", {}).items():
            e[k] = v
            if k == "action_class":
                e["moral_valence"] = CLASS_VALENCE.get(v, "NONE")
                e["layer"] = CLASS_LAYER.get(v, "NARRATIVE")
        e["notes"] = (e.get("notes", "") + f" | expert ({edit['row']}): {edit['expert']}").strip(" |")
    for e in events:
        if e["event_id"] in reviewed:
            e["method"] = "llm-curated" if e["event_id"] in conflicts else "human-gold"
    added = Counter()
    for a in corr.get("added_events", []):
        code = EPIC_CODE[a["epic"]]
        added[(code, a["section_no"])] += 1
        ev = {k: v for k, v in a.items() if k not in ("id", "row")}
        ev.update({"event_id": f"{code}-{a['section_no']:02d}-E{900 + added[(code, a['section_no'])]}",
                   "moral_valence": CLASS_VALENCE.get(a["action_class"], "NONE"),
                   "layer": CLASS_LAYER.get(a["action_class"], "NARRATIVE"),
                   "polarity": "positive", "method": "human-gold",
                   "notes": f"added from expert comment ({a['row']})"})
        for u in ev["evidence"]:
            if u not in uids:
                problems.append({"where": a["id"], "error": f"unknown uid {u}"})
        events.append(ev)
    # entity aliases (per epic or global)
    for scope, mapping in corr.get("entity_aliases", {}).items():
        for e in events:
            if scope != "all" and e["epic"] != scope:
                continue
            for k in (*ROLES, "speaker"):
                if e.get(k) in mapping:
                    e[k] = mapping[e[k]]
    return {"applied": True, "n_reviewed": len(reviewed), "n_edits": len(corr["edits"]),
            "n_conflicts": len(conflicts), "n_added": sum(added.values())}


def main() -> int:
    uids = lines_by_uid()
    problems: list[dict] = []
    events = []
    for path in sorted((ANNOTATION / "curated").glob("*.tsv")):
        events += parse_table(path, uids, problems)
    assign_ids(events)
    # KAPPIYAGRAPH_DRAFTED=1 rebuilds the drafted graph without the expert's corrections (Table 6, last row)
    review = {} if os.environ.get("KAPPIYAGRAPH_DRAFTED") else apply_expert_review(events, uids, problems)
    lexicon_ids = set(json.loads((LEXICON / "entities.json").read_text(encoding="utf-8"))) \
        if (LEXICON / "entities.json").exists() else None
    for e in events:  # a speaker parsed from a free-text note must be a known entity
        if lexicon_ids is not None and e.get("speaker") and e["speaker"] not in lexicon_ids:
            e["speaker"] = None
    events.sort(key=lambda e: (e["epic"] != "silappatikaram", e["section_no"], int(e["event_id"].split("E")[-1])))

    for e in events:
        for u in e["evidence"]:
            if int(u.split("-")[1]) != e["section_no"]:
                problems.append({"where": e["event_id"], "error": f"evidence {u} outside section"})

    schema = json.loads((ROOT / "ontology" / "event.schema.json").read_text())
    validator = jsonschema.Draft202012Validator(schema)
    n_schema = 0
    for e in events:
        for err in validator.iter_errors(e):
            n_schema += 1
            problems.append({"where": e["event_id"], "error": "schema: " + err.message})

    order = ["event_id"] + [k for k in schema["properties"] if k != "event_id"]
    drafted = bool(os.environ.get("KAPPIYAGRAPH_DRAFTED"))
    out_name = "events_drafted.jsonl" if drafted else "events_curated.jsonl"
    write_jsonl(PROCESSED / out_name, ({k: e[k] for k in order if k in e} for e in events))
    if drafted:  # the drafted graph is only written for comparison; validation files stay untouched
        return

    summary = {
        "n_events": len(events),
        "by_epic": Counter(e["epic"] for e in events),
        "by_status": Counter(e["narrative_status"] for e in events),
        "by_valence": Counter(e["moral_valence"] for e in events),
        "n_schema_errors": n_schema,
        "n_problems": len(problems),
        "problems": problems[:200],
        "n_distinct_entities": len({e[k] for e in events for k in ROLES if e[k]}),
        "evidence_lines_cited": len({u for e in events for u in e["evidence"]}),
        "expert_review": review,
        "by_method": Counter(e["method"] for e in events),
        "note": "Events drafted with an LLM; a stratified sample of 150 was reviewed and corrected by a Tamil scholar.",
    }
    write_json(RESULTS / "review" / "annotation_validation.json", summary)
    print(f"{len(events)} events, {len(problems)} problems, {n_schema} schema errors")
    for p in problems[:40]:
        print(p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
