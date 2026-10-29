"""E13 (count reconciliation and review disposition) and E14 (factorised narrative status).

E13 traces every number used in the paper from event records to graph edges, so that
"events", "moral events", "enacted moral events", "role links" and "actor pairs" are
never confused. It also accounts for every event the expert reviewed and re-weights
her verdicts by sampling stratum, because the review sample over-represents moral
events.

E14 splits the single narrative-status label into three dimensions that the label
mixes together:
  factuality    is the event asserted to happen?  (asserted / negated / believed /
                hypothetical / prophesied / generic / figurative)
  layer         where does it happen?  (main narrative / reported offstage / embedded past /
                future / doctrinal example)
  presentation  how is it given to the reader?  (narration / performed speech /
                speech content / exposition)
The view is derived deterministically from the status, the polarity, the action class
and the speaker field, so the nine-label status stays the source of truth. The main
comparison is then repeated under four definitions of "enacted" built from these
dimensions.

Writes results/comparison/count_reconciliation.json and results/comparison/factorised_status.json.
"""
from __future__ import annotations

import json
from collections import Counter

from .data import load_curated, write_json
from .expert import wilson
from .graphs import collapse, event_graph, load_events
from .ner import load_lexicon
from .paths import ANNOTATION, RESULTS
from .schema import EPICS, STATUSES, VALENCE_CLASSES, VALENCES, is_enacted
from .stats import block_bootstrap, permutation_test

REVIEW = ANNOTATION / "expert_review"
MORAL_CLASSES = sorted(c for v in VALENCE_CLASSES.values() for c in v)

# Action classes that are themselves carried out by speaking. A SPEECH_ACT event of one of
# these classes is a performed speech act; any other SPEECH_ACT event is an action that a
# character describes (speech content).
SPEECH_CLASSES = frozenset({
    "SPEAK", "COMMAND", "REQUEST", "LAMENT", "VOW", "TEACH", "DEBATE_QUESTION", "CHALLENGE_VERDICT",
    "CURSE", "FALSE_ACCUSE", "CONSOLE", "REQUEST_REFORM", "ACKNOWLEDGE_WRONG", "FORGIVE", "JUDGE",
    "PROVE_TESTIFY", "DECEIVE",
})


# ----------------------------------------------------------------------------- E13
def reconciliation(events_all: list[dict], lexicon: dict) -> dict:
    analysis = load_events()  # cantos 1-30, preface summaries excluded
    out = {}
    for ep in EPICS:
        rec = [e for e in events_all if e["epic"] == ep]
        A = [e for e in analysis if e["epic"] == ep]
        moral = [e for e in A if e["moral_valence"] != "NONE"]
        enacted = [e for e in A if is_enacted(e)]
        enacted_moral = [e for e in moral if is_enacted(e)]
        with_init = [e for e in enacted_moral if e["initiator"]]
        with_recipient = [e for e in with_init if e["target"] or e["beneficiary"]]
        G = event_graph(A, lexicon)
        H = collapse(G)
        out[ep] = {
            "event_records_all_sections": len(rec),
            "event_records_cantos_1_30": len(A),
            "moral_event_records": len(moral),
            "moral_by_category": dict(Counter(e["moral_valence"] for e in moral)),
            "enacted_records": len(enacted),
            "discussed_records": len(A) - len(enacted),
            "enacted_moral_records": len(enacted_moral),
            "enacted_moral_by_category": dict(Counter(e["moral_valence"] for e in enacted_moral)),
            "discussed_moral_records": len(moral) - len(enacted_moral),
            "enacted_moral_with_initiator": len(with_init),
            "enacted_moral_with_initiator_and_recipient": len(with_recipient),
            "role_links_after_group_expansion": G.number_of_edges(),
            "role_links_by_role": dict(Counter(d["role"] for _, _, d in G.edges(data=True))),
            "unique_directed_actor_pairs": H.number_of_edges(),
            "actors_in_graph": H.number_of_nodes(),
        }
    out["definitions"] = {
        "event_records_cantos_1_30": "the analysis set: curated records in cantos 1-30, preface summaries excluded",
        "enacted_records": "status NARRATED, REPORTED, SPEECH_ACT or EMBEDDED_PAST and not negated",
        "role_links_after_group_expansion": "one link per (initiator member, target or beneficiary member) of an "
                                            "enacted moral event; an event with a target and a beneficiary, or "
                                            "with a group as a participant, yields several links",
        "unique_directed_actor_pairs": "role links collapsed to distinct (initiator, recipient) pairs",
        "figure_2_counts": "moral_event_records (enacted and discussed)",
    }
    out["ontology"] = {
        "action_types": 49, "moral_action_types": len(MORAL_CLASSES),
        "moral_types_by_category": {v: len(c) for v, c in VALENCE_CLASSES.items()},
        "non_moral_action_types": 49 - len(MORAL_CLASSES),
        "narrative_statuses": list(STATUSES),
        "negation": "a separate polarity flag (positive / negated), not a status; negated events count as discussed",
    }
    return out


def review_disposition(events_all: list[dict]) -> dict:
    corr = json.loads((REVIEW / "corrections.json").read_text(encoding="utf-8"))
    answers = json.loads((REVIEW / "expert_answers.json").read_text(encoding="utf-8"))
    edits = {e["event_id"]: e for e in corr["edits"]}
    reviewed = [a["event_id"] for a in answers]
    kinds = Counter()
    fields = Counter()
    for eid in reviewed:
        e = edits.get(eid)
        if e is None:
            kinds["confirmed_unchanged"] += 1
        elif e.get("conflict"):
            kinds["unresolved_disagreement_kept_text_reading"] += 1
        elif e.get("conflict_partial"):
            kinds["corrected_with_one_field_disputed"] += 1
            fields.update(e.get("set", {}).keys())
        elif e.get("set"):
            kinds["corrected"] += 1
            fields.update(e["set"].keys())
        else:
            kinds["comment_only"] += 1
    gold = sum(e["method"] == "human-gold" for e in events_all)
    return {
        "reviewed": len(reviewed),
        "disposition": dict(kinds),
        "fields_corrected": dict(fields),
        "comments": len(corr["edits"]),
        "comments_leading_to_added_events": sum(1 for e in corr["edits"] if e.get("see_added")),
        "events_added": len(corr.get("added_events", [])),
        "human_gold": gold,
        "gold_rule": "reviewed events without an unresolved disagreement, plus the added events",
        "protocol": "verification design: the expert saw each drafted event (text, Tamil lines, labels) and "
                    "answered Yes / No / Partly / Unsure per field, writing the correct value when she answered No",
    }


def stratum_weighted(events_all: list[dict]) -> dict:
    """Re-weight per-stratum agreement by the stratum's share of the analysis set."""
    answers = json.loads((REVIEW / "expert_answers.json").read_text(encoding="utf-8"))
    by_id = {e["event_id"]: e for e in events_all}
    analysis = load_events()
    size = Counter(e["moral_valence"] for e in analysis)
    out = {"sample_by_stratum": dict(Counter(by_id[a["event_id"]]["moral_valence"] for a in answers
                                             if a["event_id"] in by_id)),
           "population_by_stratum": dict(size)}
    for q, label in (("q1", "evidence_supports"), ("q3", "initiator_correct"),
                     ("q4", "target_beneficiary_correct"), ("q5", "status_correct")):
        num = den = 0.0
        for v in (*VALENCES, "NONE"):
            rows = [a for a in answers if a["event_id"] in by_id and by_id[a["event_id"]]["moral_valence"] == v
                    and a.get(q) in ("Yes", "No", "Partly")]
            if rows:
                acc = sum(a[q] == "Yes" for a in rows) / len(rows)
                num += size[v] * acc
                den += size[v]
        out[label] = round(num / den, 4)
    return out


def by_epic_agreement(events_all: list[dict]) -> dict:
    answers = json.loads((REVIEW / "expert_answers.json").read_text(encoding="utf-8"))
    by_id = {e["event_id"]: e for e in events_all}
    out = {}
    for ep in EPICS:
        rows = [a for a in answers if by_id.get(a["event_id"], {}).get("epic") == ep]
        out[ep] = {"n": len(rows)}
        for q, label in (("q1", "evidence"), ("q3", "initiator"), ("q4", "target_beneficiary"), ("q5", "status")):
            dec = [a for a in rows if a.get(q) in ("Yes", "No", "Partly")]
            k = sum(a[q] == "Yes" for a in dec)
            out[ep][label] = {"agree": k, "decided": len(dec), "ci95": wilson(k, len(dec))}
    return out


# ----------------------------------------------------------------------------- E14
def factorise(e: dict) -> dict:
    s, cls = e["narrative_status"], e["action_class"]
    voiced = bool(e.get("speaker"))
    if e.get("polarity") == "negated":
        fact = "NEGATED"
    else:
        fact = {"NARRATED_EVENT": "ASSERTED", "REPORTED_EVENT": "ASSERTED", "SPEECH_ACT": "ASSERTED",
                "EMBEDDED_PAST": "ASSERTED", "BELIEF": "BELIEVED", "HYPOTHETICAL": "HYPOTHETICAL",
                "PROPHECY": "PROPHESIED", "DOCTRINAL": "GENERIC", "METAPHORICAL": "FIGURATIVE"}[s]
    layer = {"NARRATED_EVENT": "MAIN", "SPEECH_ACT": "MAIN", "REPORTED_EVENT": "REPORTED_OFFSTAGE",
             "EMBEDDED_PAST": "EMBEDDED_PAST", "PROPHECY": "FUTURE", "DOCTRINAL": "DOCTRINAL_EXAMPLE",
             "BELIEF": "MAIN", "HYPOTHETICAL": "MAIN", "METAPHORICAL": "NONE"}[s]
    if s == "DOCTRINAL":
        mode = "EXPOSITION"
    elif s == "SPEECH_ACT":
        mode = "PERFORMED_SPEECH" if cls in SPEECH_CLASSES else "SPEECH_CONTENT"
    elif s in ("REPORTED_EVENT", "PROPHECY") or (voiced and s != "NARRATED_EVENT"):
        mode = "SPEECH_CONTENT"
    else:
        mode = "NARRATION"
    return {"factuality": fact, "layer": layer, "presentation": mode}


DEFINITIONS = {
    "D1_asserted (= current enacted)": lambda f: f["factuality"] == "ASSERTED",
    "D2_asserted_main_layer_only": lambda f: f["factuality"] == "ASSERTED" and f["layer"] == "MAIN",
    "D3_asserted_without_speech_content": lambda f: f["factuality"] == "ASSERTED"
    and f["presentation"] != "SPEECH_CONTENT",
    "D4_asserted_narration_only": lambda f: f["factuality"] == "ASSERTED" and f["presentation"] == "NARRATION",
}


def share_under(defn):
    def stat(sample, cat):
        base = [e for e in sample if defn(e["_f"])]
        return sum(e["moral_valence"] == cat for e in base) / len(base) if base else None
    return stat


def factorised(events: list[dict]) -> dict:
    for e in events:
        e["_f"] = factorise(e)
    dist = {}
    for ep in EPICS:
        E = [e for e in events if e["epic"] == ep]
        dist[ep] = {dim: dict(Counter(e["_f"][dim] for e in E)) for dim in ("factuality", "layer", "presentation")}
        dist[ep]["speech_act_split"] = dict(Counter(e["_f"]["presentation"] for e in E
                                                    if e["narrative_status"] == "SPEECH_ACT"))
    comparisons = {}
    for name, defn in DEFINITIONS.items():
        stat = share_under(defn)
        row = {}
        for cat in VALENCES:
            diff, p = permutation_test(events, lambda s, c=cat, f=stat: f(s, c))
            row[cat] = {
                "SIL": round(stat([e for e in events if e["epic"] == EPICS[0]], cat), 4),
                "MAN": round(stat([e for e in events if e["epic"] == EPICS[1]], cat), 4),
                "diff": diff, "p": p}
        row["n_base"] = {ep: sum(defn(e["_f"]) for e in events if e["epic"] == ep) for ep in EPICS}
        comparisons[name] = row
    # agreement per dimension, from the expert's status verdicts
    answers = json.loads((REVIEW / "expert_answers.json").read_text(encoding="utf-8"))
    by_id = {e["event_id"]: e for e in load_curated()}
    agree = Counter()
    n = 0
    for a in answers:
        if a.get("q5") not in ("Yes", "No") or a["event_id"] not in by_id:
            continue
        n += 1
        base = dict(by_id[a["event_id"]])
        drafted = factorise(dict(base, narrative_status=a["drafted_status"]))
        expert = factorise(dict(base, narrative_status=a["q5_fix"] if a["q5"] == "No" and a.get("q5_fix")
                                else a["drafted_status"]))
        for dim in drafted:
            agree[dim] += drafted[dim] == expert[dim]
    for e in events:
        e.pop("_f", None)
    return {"distribution": dist, "comparisons": comparisons,
            "agreement_with_expert_status": {d: f"{agree[d]}/{n}" for d in ("factuality", "layer", "presentation")},
            "speech_classes": sorted(SPEECH_CLASSES)}


def main_layer_profiles(events: list[dict], lexicon: dict) -> dict:
    """Initiations per category counting only asserted events in the main narrative layer (D2)."""
    from .graphs import PROTAGONISTS, expand
    out = {}
    for ep in EPICS:
        for actor in PROTAGONISTS:
            mine = [e for e in events if e["epic"] == ep and actor in expand(e["initiator"], lexicon)
                    and e["moral_valence"] != "NONE"]
            if not mine:
                continue
            row = {}
            for d, defn in (("D1", DEFINITIONS["D1_asserted (= current enacted)"]),
                            ("D2", DEFINITIONS["D2_asserted_main_layer_only"])):
                for v in VALENCES:
                    row[f"{v}_{d}"] = sum(defn(factorise(e)) and e["moral_valence"] == v for e in mine)
            out[f"{ep}:{actor}"] = row
    return out


def care_conditional(events: list[dict]) -> dict:
    """P(care | discussed) and P(discussed | care) per epic, with canto-bootstrap intervals."""
    def p_care_given_disc(s):
        d = [e for e in s if not is_enacted(e)]
        return sum(e["moral_valence"] == "CARE" for e in d) / len(d) if d else None

    def p_disc_given_care(s):
        c = [e for e in s if e["moral_valence"] == "CARE"]
        return sum(not is_enacted(e) for e in c) / len(c) if c else None

    out = {}
    for name, f in (("P(care|discussed)", p_care_given_disc), ("P(discussed|care)", p_disc_given_care)):
        row = {}
        for ep in EPICS:
            E = [e for e in events if e["epic"] == ep]
            row[ep] = {"value": round(f(E), 4), "ci95": block_bootstrap(E, f)}
        row["diff_SIL_minus_MAN"], row["permutation_p"] = permutation_test(events, f)
        out[name] = row
    for ep in EPICS:
        E = [e for e in events if e["epic"] == ep and e["moral_valence"] == "CARE"]
        out[f"care_counts_{ep}"] = {"enacted": sum(is_enacted(e) for e in E),
                                    "discussed": sum(not is_enacted(e) for e in E)}
    return out


def main():
    lexicon = load_lexicon()
    events_all = load_curated()
    r13 = {"counts": reconciliation(events_all, lexicon), "review": review_disposition(events_all),
           "review_stratum_weighted": stratum_weighted(events_all), "review_by_epic": by_epic_agreement(events_all)}
    write_json(RESULTS / "comparison" / "count_reconciliation.json", r13)
    events = load_events()
    r14 = {"factorised": factorised(events), "care_conditional": care_conditional(events),
           "profiles_by_definition": main_layer_profiles(events, lexicon)}
    write_json(RESULTS / "comparison" / "factorised_status.json", r14)
    for ep in EPICS:
        print(ep, r13["counts"][ep])
    print(r13["review"])
    print(r13["review_stratum_weighted"])
    for k, v in r14["factorised"]["comparisons"].items():
        print(k, v["n_base"], {c: (v[c]["diff"], v[c]["p"]) for c in VALENCES})
    print(json.dumps(r14["care_conditional"], ensure_ascii=False))


if __name__ == "__main__":
    main()
