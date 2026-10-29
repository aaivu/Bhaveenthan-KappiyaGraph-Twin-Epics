"""E12: an expert-question benchmark answered from the event graph.

Each question is a declarative query over data/processed/events_curated.jsonl, so the
graph answer, the supporting event ids and the Tamil evidence lines are recomputed
every run and stay in sync with the annotations. The benchmark has three parts:
  * annotation/expert_questions/questions.json   questions + graph answers + evidence (for experts)
  * annotation/expert_questions/scoring_sheet.csv blank columns for expert scoring of three systems
    (graph, direct text retrieval, plain long-context LLM), as the brief specifies
  * results/review/expert_questions_answered.json  coverage statistics

Question types
  lookup       who did X to whom (a single relation)
  role         which entities hold role R in class C for actor A
  attribution  was X enacted, reported, prophesied or only taught?
  negative     does A ever do C? (the answer may be "no", backed by the empty result)
  multihop     the chain harm -> response, or request -> institutional change
  comparative  which epic or actor shows more of C, with the E8 statistic

The graph answers are only as good as the silver annotations. Experts should score
correctness and evidence support separately.
"""
from __future__ import annotations

import csv
import json

from .data import lines_by_uid, load_curated
from .paths import ANNOTATION, RESULTS
from .schema import is_enacted

S, M = "silappatikaram", "manimekalai"

# (id, epic, type, question, query)
# query: dict of field filters; special keys:
#   "answer": field(s) to report; "enacted": True/False; "involves": entity in any role
Q = [
    # ---------------- Silappatikaram: lookup / role
    ("Q01", S, "lookup", "Who falsely accuses Kōvalaṉ of stealing the queen's anklet?",
     {"action_class": "FALSE_ACCUSE", "target": "kovalan", "narrative_status": "SPEECH_ACT", "answer": "initiator"}),
    ("Q02", S, "lookup", "Who actually kills Kōvalaṉ, as narrated in the event itself (not in later reports)?",
     {"action_class": "KILL", "target": "kovalan", "narrative_status": "NARRATED_EVENT", "answer": "initiator"}),
    ("Q03", S, "lookup", "Whose failure to inquire (a JUDGE event) leads to Kōvalaṉ's execution?",
     {"action_class": "JUDGE", "target": "kovalan", "answer": "initiator"}),
    ("Q04", S, "role", "Against whom does Kaṇṇaki direct her challenges to a verdict?",
     {"action_class": "CHALLENGE_VERDICT", "initiator": "kannaki", "answer": "target"}),
    ("Q05", S, "lookup", "Who acknowledges wrongdoing toward Kōvalaṉ after Kaṇṇaki's proof?",
     {"action_class": "ACKNOWLEDGE_WRONG", "target": "kovalan", "answer": "initiator"}),
    ("Q06", S, "lookup", "Who burns Madurai in the narrated action of canto 21?",
     {"action_class": "DESTROY_BURN", "target": "madurai", "section_no": 21, "answer": "initiator"}),
    ("Q07", S, "role", "Which entities does Ceṅkuṭṭuvaṉ release from captivity?",
     {"action_class": "RESCUE_RELEASE", "initiator": "chenguttuvan", "enacted": True, "answer": ["target", "beneficiary"]}),
    ("Q08", S, "role", "Whom does Ceṅkuṭṭuvaṉ honour by establishing a temple and rites?",
     {"action_class": "ESTABLISH", "initiator": "chenguttuvan", "answer": "target"}),
    ("Q09", S, "lookup", "Which institution does Ceṅkuṭṭuvaṉ transform, and for whom?",
     {"action_class": "TRANSFORM_INSTITUTION", "initiator": "chenguttuvan", "answer": ["target", "beneficiary"]}),
    ("Q10", S, "lookup", "Whom does Kavunti curse in the forest journey?",
     {"action_class": "CURSE", "initiator": "kavunti", "answer": "target"}),
    ("Q11", S, "lookup", "Who rescues the Brahmin from the rogue elephant?",
     {"action_class": "RESCUE_RELEASE", "beneficiary": "old_brahmin", "answer": "initiator"}),
    ("Q12", S, "lookup", "Who forgives the Pāṇṭiyaṉ king after the burning of Madurai?",
     {"action_class": "FORGIVE", "target": "pandiyan", "answer": "initiator"}),
    ("Q13", S, "role", "Who punishes Kaṉakaṉ and Vijayaṉ, and in which cantos?",
     {"action_class": "PUNISH", "target": "kanaka_vijaya", "epic": S, "answer": ["initiator", "section_no"]}),
    ("Q14", S, "lookup", "Who sacrifices a thousand goldsmiths to Pattiṉi?",
     {"action_class": "KILL", "target": "goldsmiths", "answer": "initiator"}),
    ("Q15", S, "role", "Which actors challenge Ceṅkuṭṭuvaṉ's conduct?",
     {"action_class": "CHALLENGE_VERDICT", "target": "chenguttuvan", "answer": "initiator"}),
    ("Q16", S, "lookup", "Who, in a past birth, falsely denounced the merchant Caṅkamaṉ?",
     {"action_class": "FALSE_ACCUSE", "target": "sangaman", "epic": S, "answer": "initiator"}),
    ("Q17", S, "lookup", "Who cursed Kōvalaṉ and Kaṇṇaki in that past life?",
     {"action_class": "CURSE", "target": "kovalan_kannaki", "epic": S, "answer": "initiator"}),
    ("Q18", S, "role", "Which earlier Pāṇṭiya king (embedded tale) opened the prisons and to whose benefit?",
     {"action_class": "RESCUE_RELEASE", "initiator": "pandya_ancestor", "answer": ["initiator", "beneficiary"]}),
    ("Q19", S, "lookup", "Who confesses to having wronged Kaṇṇaki?",
     {"action_class": "ACKNOWLEDGE_WRONG", "target": "kannaki", "answer": "initiator"}),
    ("Q20", S, "lookup", "Who sentences himself after realising his error?",
     {"action_class": "PUNISH", "initiator": "pandiyan", "answer": "target"}),
    # ---------------- Manimekalai: lookup / role
    ("Q21", M, "lookup", "Who kills Udayakumāraṉ?",
     {"action_class": "KILL", "target": "udayakumaran", "narrative_status": "NARRATED_EVENT", "section_no": 20, "answer": "initiator"}),
    ("Q22", M, "lookup", "Who asks the king to turn the prison into a place of dharma?",
     {"action_class": "REQUEST_REFORM", "target": "prison", "answer": "initiator"}),
    ("Q23", M, "lookup", "Who carries out the transformation of the prison, and for whom?",
     {"action_class": "TRANSFORM_INSTITUTION", "initiator": "mavankilli", "answer": ["initiator", "beneficiary"]}),
    ("Q24", M, "lookup", "Who imprisons Maṇimēkalai in canto 22?",
     {"action_class": "IMPRISON", "target": "manimekalai", "section_no": 22, "answer": "initiator"}),
    ("Q25", M, "lookup", "Who locks Maṇimēkalai in a stifling cell to starve her?",
     {"action_class": "IMPRISON", "target": "manimekalai", "section_no": 23, "answer": "initiator"}),
    ("Q26", M, "lookup", "Who acknowledges having wronged Maṇimēkalai, and whom does she then forgive?",
     {"action_class": ["ACKNOWLEDGE_WRONG", "FORGIVE"], "section_no": 23, "answer": ["action_class", "initiator", "target"]}),
    ("Q27", M, "lookup", "Who gave Āputtiraṉ the inexhaustible bowl?",
     {"action_class": "GIVE", "target": "amudasurabhi", "beneficiary": "aputtiran", "answer": "initiator"}),
    ("Q28", M, "lookup", "Who cursed Kāyacaṇṭikai?",
     {"action_class": "CURSE", "target": "kayacandikai", "answer": "initiator"}),
    ("Q29", M, "lookup", "Who cursed the city of Pukār to be swallowed by the sea?",
     {"action_class": "CURSE", "target": "puhar", "answer": "initiator"}),
    ("Q30", M, "lookup", "Who rescued the shipwrecked ancestor of the Buddha (Bodhisattva)?",
     {"action_class": "RESCUE_RELEASE", "target": "bodhisattva_ancestor", "answer": "initiator"}),
    ("Q31", M, "lookup", "Who saves the sacrificial cow, and how is he punished socially?",
     {"action_class": ["RESCUE_RELEASE", "FALSE_ACCUSE"], "involves": "aputtiran", "section_no": 13,
      "answer": ["action_class", "initiator", "target"]}),
    ("Q32", M, "role", "Whose rebirth does the Buddha-seat reveal?",
     {"action_class": "REBIRTH_RECOGNITION", "initiator": "buddha_seat", "answer": "target"}),
    ("Q33", M, "lookup", "Who commands Maṇimēkalai to go to Kāñci and protect it?",
     {"action_class": "COMMAND", "beneficiary": "kanchi_people", "answer": "initiator"}),
    ("Q34", M, "lookup", "Who establishes the lotus-seat shrine at Kāñci?",
     {"action_class": "ESTABLISH", "target": "lotus_seat_shrine", "answer": "initiator"}),
    ("Q35", M, "role", "Whom does Maṇimēkalai feed at Kāñci?",
     {"action_class": "FEED", "initiator": "manimekalai", "section_no": 28, "answer": "beneficiary"}),
    ("Q36", M, "lookup", "Who kills his own son for pursuing a woman, in the embedded tale of canto 22?",
     {"action_class": "PUNISH", "target": "kakantan_son", "narrative_status": "EMBEDDED_PAST", "answer": "initiator"}),
    ("Q37", M, "role", "Who is falsely slandered in Maṇimēkalai's embedded tales?",
     {"action_class": "FALSE_ACCUSE", "epic": M, "narrative_status": "EMBEDDED_PAST", "answer": "target"}),
    ("Q38", M, "lookup", "To whom does Maṇimēkalai finally convert by taking refuge?",
     {"action_class": "CONVERT", "initiator": "manimekalai", "answer": "target"}),
    ("Q39", M, "lookup", "Who challenges King Puṇṇiyarācaṉ (Āputtiraṉ) when he wants to renounce?",
     {"action_class": "CHALLENGE_VERDICT", "target": "aputtiran", "answer": "initiator"}),
    ("Q40", M, "lookup", "Who, in Rāhulaṉ's past life, was killed by the prince?",
     {"action_class": "KILL", "initiator": "udayakumaran", "answer": "target"}),
    # ---------------- attribution
    ("Q41", S, "attribution", "Is the burning of Madurai in canto 18 an enacted event or a prophecy?",
     {"action_class": "DESTROY_BURN", "target": "madurai", "section_no": 18, "answer": "narrative_status"}),
    ("Q42", S, "attribution", "In canto 9, is Kaṇṇaki's challenge to the king enacted or dreamt/foretold?",
     {"action_class": "CHALLENGE_VERDICT", "section_no": 9, "answer": "narrative_status"}),
    ("Q43", M, "attribution", "Is Maṇimēkalai's imprisonment in canto 21 narrated or foretold?",
     {"action_class": "IMPRISON", "section_no": 21, "answer": "narrative_status"}),
    ("Q44", M, "attribution", "Is the slander of Maṇimēkalai in canto 23 carried out or only planned?",
     {"action_class": "FALSE_ACCUSE", "section_no": 23, "answer": "narrative_status"}),
    ("Q45", M, "attribution", "In canto 25, is 'dharma is food, clothing and shelter for all' an action or a teaching?",
     {"action_class": "FEED", "section_no": 25, "answer": "narrative_status"}),
    ("Q46", M, "attribution", "Is the prohibition on killing in Maṇimēkalai enacted or doctrinal?",
     {"action_class": "KILL", "epic": M, "narrative_status": "DOCTRINAL", "answer": ["section_no", "narrative_status"]}),
    ("Q47", S, "attribution", "Are the moral injunctions of canto 30 (do not kill, do not bear false witness) events?",
     {"section_no": 30, "epic": S, "narrative_status": "DOCTRINAL", "answer": ["action_class", "narrative_status"]}),
    # ---------------- negative
    ("Q48", M, "negative", "Does Maṇimēkalai ever initiate an enacted HARM event?",
     {"initiator": "manimekalai", "moral_valence": "HARM", "enacted": True, "answer": "event_id"}),
    ("Q49", S, "negative", "Does Kaṇṇaki initiate any REFORM event?",
     {"initiator": "kannaki", "moral_valence": "REFORM", "answer": "event_id"}),
    ("Q50", S, "negative", "Does Mātavi initiate any enacted JUSTICE event in Silappatikāram?",
     {"initiator": "madhavi", "epic": S, "moral_valence": "JUSTICE", "enacted": True, "answer": "event_id"}),
    ("Q51", M, "negative", "Does Udayakumāraṉ initiate any enacted CARE event toward Maṇimēkalai?",
     {"initiator": "udayakumaran", "target": "manimekalai", "moral_valence": "CARE", "enacted": True, "answer": "event_id"}),
    # ---------------- multihop
    ("Q52", S, "multihop", "After the false accusation of Kōvalaṉ, which JUSTICE events have him as target and who initiates them?",
     {"involves": "kovalan", "moral_valence": "JUSTICE", "epic": S, "section_no": [16, 17, 18, 19, 20],
      "answer": ["action_class", "initiator", "section_no"]}),
    ("Q53", M, "multihop", "Trace the prison reform chain in canto 19: request, release, transformation.",
     {"section_no": 19, "action_class": ["REQUEST_REFORM", "RESCUE_RELEASE", "TRANSFORM_INSTITUTION"],
      "answer": ["action_class", "initiator", "target", "beneficiary"]}),
    ("Q54", S, "multihop", "What chain of events follows Kaṇṇaki's curse-like vow in canto 21?",
     {"section_no": 21, "moral_valence": ["HARM", "JUSTICE"], "answer": ["action_class", "initiator", "target"]}),
    ("Q55", M, "multihop", "How does Rājamātēvi move from harm to reconciliation in canto 23?",
     {"section_no": 23, "involves": "rajamadevi", "moral_valence": ["HARM", "JUSTICE", "CARE"],
      "answer": ["action_class", "initiator", "target"]}),
    ("Q56", S, "multihop", "Which kings across Silappatikāram release prisoners or captives?",
     {"epic": S, "action_class": "RESCUE_RELEASE", "beneficiary_or_target_in": ["prisoners", "aryan_kings", "captive_kings"],
      "answer": ["initiator", "narrative_status", "section_no"]}),
    ("Q57", M, "multihop", "Which kings in Maṇimēkalai establish institutions or shrines, and at whose prompting?",
     {"epic": M, "action_class": ["ESTABLISH", "TRANSFORM_INSTITUTION"], "answer": ["initiator", "target", "section_no"]}),
    ("Q58", M, "multihop", "Who protects Maṇimēkalai from harm, and from whom?",
     {"epic": M, "action_class": "PROTECT", "beneficiary": "manimekalai", "answer": ["initiator", "section_no"]}),
]

COMPARATIVE = [
    ("Q59", "comparative", "Which epic enacts JUSTICE events at a higher rate?", "JUSTICE", "R_action"),
    ("Q60", "comparative", "Which epic presents CARE more through discussion (doctrine, prophecy, belief) than enactment?", "CARE", "R_discourse"),
    ("Q61", "comparative", "Do the epics differ in the enacted rate of HARM?", "HARM", "R_action"),
    ("Q62", "comparative", "Which epic enacts REFORM at a higher rate, and is the difference reliable?", "REFORM", "R_action"),
]


def match(e, q):
    if "section_no" not in q and e["section_no"] < 1:   # prefaces / pathikam summaries excluded
        return False
    for k, v in q.items():
        if k in ("answer",):
            continue
        if k == "enacted":
            if is_enacted(e) != v:
                return False
        elif k == "involves":
            if v not in (e["initiator"], e["target"], e["beneficiary"], e["addressee"]):
                return False
        elif k == "beneficiary_or_target_in":
            if e["beneficiary"] not in v and e["target"] not in v:
                return False
        elif isinstance(v, list):
            if e.get(k) not in v:
                return False
        elif e.get(k) != v:
            return False
    return True


def main():
    evs = load_curated()
    lines = {uid: line["text"] for uid, line in lines_by_uid().items()}
    out = []
    for qid, epic, typ, text, q in Q:
        hits = [e for e in evs if e["epic"] == epic and match(e, q)]
        fields = q["answer"] if isinstance(q["answer"], list) else [q["answer"]]
        ans = []
        for e in hits:
            a = {f: e.get(f) for f in fields}
            if a not in ans:
                ans.append(a)
        if typ == "negative":
            summary = "no" if not hits else f"yes ({len(hits)} events)"
        else:
            summary = "; ".join(", ".join(f"{k}={v}" for k, v in a.items()) for a in ans) or "NO GRAPH ANSWER"
        out.append({"id": qid, "epic": epic, "type": typ, "question": text, "graph_answer": summary,
                    "answers": ans, "event_ids": [e["event_id"] for e in hits],
                    "evidence": [{"event_id": e["event_id"], "uids": e["evidence"][:4],
                                  "tamil": " / ".join(lines[u] for u in e["evidence"][:2]),
                                  "gloss": e["gloss"]} for e in hits[:4]]})
    r8 = json.loads((RESULTS / "comparison" / "moral_agency.json").read_text())["default"]
    for qid, typ, text, cat, key in COMPARATIVE:
        a, b = r8[cat][S][key], r8[cat][M][key]
        ci_a, ci_b = r8[cat][S][key + "_ci95"], r8[cat][M][key + "_ci95"]
        p = r8[cat]["permutation_p"] if key == "R_action" else None
        hi = "Silappatikāram" if a > b else "Maṇimēkalai"
        out.append({"id": qid, "epic": "both", "type": typ, "question": text,
                    "graph_answer": f"{hi} ({key} SIL {a} {ci_a} vs MAN {b} {ci_b}"
                                    + (f"; permutation p={p})" if p is not None else ")"),
                    "answers": [{"SIL": a, "MAN": b, "p": p}], "event_ids": [], "evidence": []})
    (ANNOTATION / "expert_questions" / "questions.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(ANNOTATION / "expert_questions" / "scoring_sheet.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "epic", "type", "question", "graph_answer", "graph_event_ids",
                    "expert_reference_answer", "graph_correct(0/1/2)", "graph_evidence_supported(0/1/2)",
                    "retrieval_answer", "retrieval_correct", "retrieval_evidence_supported",
                    "llm_answer", "llm_correct", "llm_evidence_supported", "expert_notes"])
        for r in out:
            w.writerow([r["id"], r["epic"], r["type"], r["question"], r["graph_answer"],
                        " ".join(r["event_ids"][:8])] + [""] * 10)
    stats = {"n_questions": len(out),
             "by_type": {t: sum(1 for r in out if r["type"] == t) for t in sorted({r["type"] for r in out})},
             "answered_by_graph": sum(1 for r in out if r["graph_answer"] != "NO GRAPH ANSWER"),
             "unanswered": [r["id"] for r in out if r["graph_answer"] == "NO GRAPH ANSWER"],
             "status": "Graph answers computed; expert scoring and the retrieval/LLM comparison are pending "
                       "(see annotation/expert_questions/scoring_sheet.csv)."}
    (RESULTS / "review" / "expert_questions_answered.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1))
    for r in out:
        print(r["id"], r["type"], "|", r["graph_answer"][:150])
    print(stats)


if __name__ == "__main__":
    main()
