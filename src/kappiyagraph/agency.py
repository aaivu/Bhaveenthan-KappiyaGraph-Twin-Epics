"""E8 (initiation and reception of care, harm, justice, reform) and E11 (ablations).

R_action(k)    = enacted events of category k / all enacted events
R_discourse(k) = discussed events of category k / all discussed events
"Enacted" and "discussed" are defined in schema.py. The strict variant also counts
speech acts as discourse.

Uncertainty comes from a canto-block bootstrap (2,000 draws). The epic difference
uses a canto-level permutation test (5,000 draws). Actor profiles report each role
separately and do not collapse them into a single agency score.

Writes results/comparison/moral_agency.json, results/comparison/actor_profiles.csv and
results/comparison/ablations.json.
"""
from __future__ import annotations

import csv

from .data import lines_by_uid, read_jsonl, write_json
from .graphs import PROTAGONISTS, expand, load_events
from .ner import load_lexicon
from .paths import PROCESSED, RESULTS
from .schema import CLASS_VALENCE, DISCUSSED, ENACTED, EPICS, ROLES, VALENCES, is_enacted
from .stats import block_bootstrap, permutation_test

CHALLENGE_CLASSES = ("CHALLENGE_VERDICT", "PROVE_TESTIFY", "REQUEST_REFORM")
DOCTRINAL_CANTOS = (27, 29, 30)  # Maṇimēkalai


def share(events: list[dict], category: str, strict: bool = False, kind: str = "enacted"):
    want_enacted = kind == "enacted"
    base = [e for e in events if is_enacted(e, strict) == want_enacted]
    if not base:
        return None
    return sum(e["moral_valence"] == category for e in base) / len(base)


def initiation_rate(events, actor, category, lexicon):
    mine = [e for e in events if actor in expand(e["initiator"], lexicon) and is_enacted(e)]
    return sum(e["moral_valence"] == category for e in mine) / len(mine) if mine else None


def actor_profiles(events: list[dict], lexicon: dict) -> dict:
    out = {}
    for ep in EPICS:
        epic_events = [e for e in events if e["epic"] == ep]
        for actor in PROTAGONISTS:
            involved = [e for e in epic_events
                        if any(actor in expand(e[r], lexicon) for r in ROLES) or e.get("speaker") == actor]
            if len(involved) < 5:
                continue
            n = len(involved)
            row = {"n_events": n}
            for role in ROLES:
                row[f"as_{role}"] = round(sum(actor in expand(e[role], lexicon) for e in involved) / n, 3)
            row["as_speaker_reported"] = round(sum(e.get("speaker") == actor for e in involved) / n, 3)
            row["as_challenger"] = sum(actor in expand(e["initiator"], lexicon)
                                       and e["action_class"] in CHALLENGE_CLASSES for e in involved)
            for v in VALENCES:
                enacted_v = [e for e in involved if e["moral_valence"] == v and is_enacted(e)]
                row[f"{v}_initiated"] = sum(actor in expand(e["initiator"], lexicon) for e in enacted_v)
                row[f"{v}_received"] = sum(actor in expand(e["target"], lexicon)
                                           or actor in expand(e["beneficiary"], lexicon) for e in enacted_v)
                rate = initiation_rate(involved, actor, v, lexicon)
                row[f"{v}_initiation_rate"] = None if rate is None else round(rate, 3)
                row[f"{v}_initiation_rate_ci95"] = block_bootstrap(
                    involved, lambda s, a=actor, c=v: initiation_rate(s, a, c, lexicon), n=1000)
            out[f"{ep}:{actor}"] = row
    return out


def category_rates(events: list[dict], strict: bool) -> dict:
    table = {}
    for cat in VALENCES:
        row = {}
        for ep in EPICS:
            E = [e for e in events if e["epic"] == ep]
            ra, rd = share(E, cat, strict, "enacted"), share(E, cat, strict, "discussed")
            row[ep] = {
                "R_action": None if ra is None else round(ra, 4),
                "R_action_ci95": block_bootstrap(E, lambda s, c=cat: share(s, c, strict, "enacted")),
                "R_discourse": None if rd is None else round(rd, 4),
                "R_discourse_ci95": block_bootstrap(E, lambda s, c=cat: share(s, c, strict, "discussed")),
                "n_enacted": sum(is_enacted(e, strict) and e["moral_valence"] == cat for e in E),
                "n_discussed": sum(not is_enacted(e, strict) and e["moral_valence"] == cat for e in E),
            }
        diff, p = permutation_test(events, lambda s, c=cat: share(s, c, strict, "enacted"))
        row["SIL_minus_MAN_R_action"] = diff
        row["permutation_p"] = p
        diff_d, p_d = permutation_test(events, lambda s, c=cat: share(s, c, strict, "discussed"))
        row["SIL_minus_MAN_R_discourse"] = diff_d
        row["permutation_p_discourse"] = p_d
        table[cat] = row
    return table


def difference(events: list[dict], strict: bool = False) -> dict:
    out = {}
    for cat in VALENCES:
        a = share([e for e in events if e["epic"] == EPICS[0]], cat, strict)
        b = share([e for e in events if e["epic"] == EPICS[1]], cat, strict)
        out[cat] = None if a is None or b is None else round(a - b, 4)
    return out


def ablations(lexicon: dict) -> dict:
    base = load_events()
    resolved = {r["event_id"]: r for r in read_jsonl(PROCESSED / "events_resolved.jsonl")}
    lines = lines_by_uid()
    rule_events = [{"epic": lines[r["uid"]]["epic"], "section_no": lines[r["uid"]]["section_no"],
                    "moral_valence": CLASS_VALENCE.get(r["action_class"], "NONE"),
                    "narrative_status": "NARRATED_EVENT", "polarity": "positive"}
                   for r in read_jsonl(PROCESSED / "events_rule.jsonl")]
    explicit = [e for e in base if resolved.get(e["event_id"], {}).get("explicit_in_span")]

    res = {
        "baseline_SIL_minus_MAN_R_action": difference(base),
        "with_preface_section0": difference(load_events(include_preface=True)),
        "without_doctrinal_cantos(MAN27,29,30)": difference(
            [e for e in base if not (e["epic"] == "manimekalai" and e["section_no"] in DOCTRINAL_CANTOS)]),
        "without_attribution(all_statuses_enacted)": difference(
            [dict(e, narrative_status="NARRATED_EVENT", polarity="positive") for e in base]),
        "strict_speech_as_discourse": difference(base, strict=True),
        "without_coreference(explicit_initiators_only)": {"n_events": len(explicit), **difference(explicit)},
        "confidence>=0.8_only": difference([e for e in base if e["confidence"] >= 0.8]),
        "predicted_rule_events(no_attribution)": difference(rule_events),
    }
    baseline = res["baseline_SIL_minus_MAN_R_action"]
    res["categories_whose_direction_flips"] = {
        name: [c for c in VALENCES if v.get(c) is not None and baseline[c] is not None
               and (v[c] > 0) != (baseline[c] > 0)]
        for name, v in res.items() if not name.startswith("baseline")}
    return res


def main():
    lexicon = load_lexicon()
    events = load_events()
    r8 = {"partition": {"enacted": sorted(ENACTED), "discussed": sorted(DISCUSSED) + ["negated"]},
          "default": category_rates(events, strict=False),
          "strict_speech_as_discourse": category_rates(events, strict=True),
          "actor_profiles": actor_profiles(events, lexicon)}
    write_json(RESULTS / "comparison" / "moral_agency.json", r8)

    rows = r8["actor_profiles"]
    cols = [k for k in next(iter(rows.values())) if not k.endswith("_ci95")]
    with open(RESULTS / "comparison" / "actor_profiles.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["actor", *cols])
        for actor, v in rows.items():
            writer.writerow([actor, *(v[c] for c in cols)])

    r11 = ablations(lexicon)
    write_json(RESULTS / "comparison" / "ablations.json", r11)

    for cat, row in r8["default"].items():
        print(f"{cat:8s} SIL {row[EPICS[0]]['R_action']} MAN {row[EPICS[1]]['R_action']} p={row['permutation_p']}")
    print("direction flips:", r11["categories_whose_direction_flips"])


if __name__ == "__main__":
    main()
