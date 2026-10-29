"""E23: sensitivity checks behind Section 6 and Appendices A, C and D of the paper.

  verification   acceptance of addressee and speaker fields, and the share of reviewed records
                 that needed no change at all
  disputed       the six records where an expert comment conflicts with the cited lines, and
                 the main differences with those records removed
  tost           two one-sided tests for equivalence of enacted care (margin +/- .03), from the
                 90% canto-bootstrap interval of the difference
  robustness     every robustness condition with a canto-bootstrap 95% interval for the
                 justice and care differences in the share of enacted records
  family         the twelve tests of the comparison, with Holm-adjusted p-values
  cooccurrence   precision and recall of co-occurrence links and the correlation of
                 co-occurrence degree with initiative, for windows of 3, 5, 10 and 20 lines,
                 with n and a bootstrap interval over characters
  triads         triad census against 2,000 degree-preserving rewirings with raw observed
                 and expected counts and Holm adjustment, with and without group expansion

Writes results/comparison/sensitivity_checks.json.
"""

from __future__ import annotations

import json
import random

from . import graphs
from .agency import DOCTRINAL_CANTOS
from .data import load_lines, read_jsonl, write_json
from .epic_differences import diff_bootstrap, holm
from .graphs import PROTAGONISTS, collapse, event_graph, expand, load_events
from .ner import load_lexicon
from .null_models import triad_null
from .paths import ANNOTATION, PROCESSED, RESULTS
from .reconciliation import DEFINITIONS, factorise
from .schema import EPICS, VALENCES, is_enacted
from .stats import SEED, percentile_ci, spearman

REVIEW = ANNOTATION / "expert_review"


def share(events, cat, strict=False):
    base = [e for e in events if is_enacted(e, strict)]
    return sum(e["moral_valence"] == cat for e in base) / len(base) if base else None


def diff_ci(events, cat, strict=False, level=0.95):
    def stat(s):
        return share(s, cat, strict)

    a = share([e for e in events if e["epic"] == EPICS[0]], cat, strict)
    b = share([e for e in events if e["epic"] == EPICS[1]], cat, strict)
    ci = diff_bootstrap(events, stat)
    if level != 0.95:  # 90% interval for the equivalence test
        rng = random.Random(SEED)
        blocks = {ep: [b2 for k, b2 in graphs_by_canto(events).items() if k[0] == ep] for ep in EPICS}
        vals = []
        for _ in range(2000):
            x = [e for _ in blocks[EPICS[0]] for e in rng.choice(blocks[EPICS[0]])]
            y = [e for _ in blocks[EPICS[1]] for e in rng.choice(blocks[EPICS[1]])]
            vals.append(stat(x) - stat(y))
        vals.sort()
        lo, hi = (1 - level) / 2, 1 - (1 - level) / 2
        ci = [round(vals[int(lo * len(vals))], 4), round(vals[int(hi * len(vals)) - 1], 4)]
    return round(a - b, 4), ci


def graphs_by_canto(events):
    from .stats import by_canto

    return by_canto(events)


def verification(events_all):
    answers = json.loads((REVIEW / "expert_answers.json").read_text(encoding="utf-8"))
    corr = json.loads((REVIEW / "corrections.json").read_text(encoding="utf-8"))
    edits = {e["event_id"]: e for e in corr["edits"]}
    by_id = {e["event_id"]: e for e in events_all}
    out = {}
    for field in ("addressee", "speaker"):
        have = [a["event_id"] for a in answers if by_id.get(a["event_id"], {}).get(field)]
        changed = [i for i in have if field in (edits.get(i, {}).get("set") or {})]
        out[field] = {"records_with_field": len(have), "corrected": len(changed), "accepted": len(have) - len(changed)}
    unchanged = sum(1 for a in answers if a["event_id"] not in edits)
    out["record_unchanged"] = {"n": unchanged, "of": len(answers)}
    return out


def disputed(events):
    corr = json.loads((REVIEW / "corrections.json").read_text(encoding="utf-8"))
    rows = [
        {
            "event_id": e["event_id"],
            "row": e["row"],
            "kind": "unresolved" if e.get("conflict") else "partly applied",
            "note": e["expert"],
        }
        for e in corr["edits"]
        if e.get("conflict") or e.get("conflict_partial")
    ]
    ids = {r["event_id"] for r in rows}
    kept = [e for e in events if e["event_id"] not in ids]
    res = {}
    for cat in VALENCES:
        res[cat] = {"with": diff_ci(events, cat), "without": diff_ci(kept, cat)}
    return {"cases": rows, "effect_on_differences": res}


def tost(events, margin=0.03):
    d, ci90 = diff_ci(events, "CARE", level=0.90)
    return {
        "margin": margin,
        "difference": d,
        "ci90": ci90,
        "equivalent": ci90[0] > -margin and ci90[1] < margin,
        "note": "equivalence is shown only if the whole 90% interval lies inside the margin",
    }


def robustness(events, lexicon):
    resolved = {r["event_id"]: r for r in read_jsonl(PROCESSED / "events_resolved.jsonl")}
    corr = json.loads((REVIEW / "corrections.json").read_text(encoding="utf-8"))
    disputed_ids = {e["event_id"] for e in corr["edits"] if e.get("conflict") or e.get("conflict_partial")}
    drafted = [
        e
        for e in read_jsonl(PROCESSED / "events_drafted.jsonl")
        if e["section_no"] >= 1 and "preface summary" not in e.get("notes", "")
    ]

    def with_definition(name):
        defn = DEFINITIONS[name]
        return [dict(e, narrative_status="NARRATED_EVENT" if defn(factorise(e)) else "DOCTRINAL") for e in events]

    conditions = [
        ("main", "Reviewed and corrected graph (main result)", events, False),
        (
            "def_main_layer",
            "Enacted = asserted, main narrative layer only",
            with_definition("D2_asserted_main_layer_only"),
            False,
        ),
        (
            "def_no_speech_content",
            "Enacted = asserted, without speech content",
            with_definition("D3_asserted_without_speech_content"),
            False,
        ),
        ("def_narration", "Enacted = asserted narration only", with_definition("D4_asserted_narration_only"), False),
        ("def_speech_discussed", "All speech acts counted as discussed", events, True),
        (
            "def_no_attribution",
            "No status distinction (every record enacted)",
            [dict(e, narrative_status="NARRATED_EVENT", polarity="positive") for e in events],
            False,
        ),
        ("data_prefaces", "Prefaces included", load_events(include_preface=True), False),
        (
            "data_no_doctrinal",
            "Doctrinal cantos MAN 27, 29, 30 removed",
            [e for e in events if not (e["epic"] == EPICS[1] and e["section_no"] in DOCTRINAL_CANTOS)],
            False,
        ),
        (
            "data_explicit",
            "Records with an explicitly named initiator only",
            [e for e in events if resolved.get(e["event_id"], {}).get("explicit_in_span")],
            False,
        ),
        ("data_confidence", "Annotation confidence at least 0.8", [e for e in events if e["confidence"] >= 0.8], False),
        (
            "data_no_disputed",
            "Six disputed records removed",
            [e for e in events if e["event_id"] not in disputed_ids],
            False,
        ),
        ("data_drafted", "Drafted graph, before the expert's corrections", drafted, False),
    ]
    out = []
    for key, label, evs, strict in conditions:
        row = {"key": key, "label": label, "n": len(evs)}
        for cat in ("JUSTICE", "CARE"):
            d, ci = diff_ci(evs, cat, strict)
            row[cat] = {"diff": d, "ci95": ci}
        out.append(row)
    sims = json.loads((RESULTS / "comparison" / "annotation_error_simulation.json").read_text(encoding="utf-8"))
    for key, label in (
        ("random_omission", "Simulated errors, random omission up to 30%"),
        ("probe_informed_omission", "Simulated errors, every unmatched model prediction an omission"),
    ):
        s = sims[key]
        out.append(
            {
                "key": "sim_" + key,
                "label": label,
                "n": sims["n_simulations"],
                "JUSTICE": {"diff": s["JUSTICE"]["mean"], "ci95": s["JUSTICE"]["ci95"]},
                "CARE": {"diff": s["CARE"]["mean"], "ci95": s["CARE"]["ci95"]},
            }
        )
    return out


def family():
    r15 = json.loads((RESULTS / "comparison" / "epic_differences.json").read_text(encoding="utf-8"))
    fam = r15["multiple_comparisons"]["family_with_conditional_shares"]
    rows = []
    for k, p in fam["tests"].items():
        cat, measure = k.split(":")
        block = r15[cat][
            "enacted" if measure == "enacted" else "discussed" if measure == "discussed" else "P(discussed|category)"
        ]
        rows.append(
            {
                "test": k,
                "diff": block["diff"],
                "ci95": block["diff_ci95"],
                "p_canto": p,
                "p_paired": block["p_paired_position"],
                "p_blocks": block["p_blocks_of_3"],
                "p_holm": fam["holm"][k],
            }
        )
    return {"n_tests": len(rows), "primary": "canto shuffle", "rows": rows}


def cooccurrence(events, lexicon):
    lines = load_lines(("VERSE", "PROSE", "POST_VENBA"))
    out = {}
    for w in (3, 5, 10, 20):
        graphs.COOC_WINDOW = w
        cooc, _ = graphs.lexical_graphs(lines, lexicon)
        row = {}
        for ep in EPICS:
            E = [e for e in events if e["epic"] == ep]
            gold = collapse(event_graph(E, lexicon))
            cmp = graphs.compare_to_event_graph(cooc[ep], gold)
            init = {}
            for e in E:
                if is_enacted(e) and e["moral_valence"] != "NONE":
                    for a in expand(e["initiator"], lexicon):
                        init[a] = init.get(a, 0) + 1
            actors = [p for p in PROTAGONISTS if p in cooc[ep] or init.get(p)]
            deg = {p: cooc[ep].degree(p, weight="weight") if p in cooc[ep] else 0 for p in actors}
            rho = spearman([deg[p] for p in actors], [init.get(p, 0) for p in actors])
            rng = random.Random(SEED)
            boots = []
            for _ in range(2000):
                s = [rng.choice(actors) for _ in actors]
                r = spearman([deg[p] for p in s], [init.get(p, 0) for p in s])
                if r is not None:
                    boots.append(r)
            row[ep] = {
                "precision": cmp["edge_precision_vs_event_graph"],
                "recall": cmp["edge_recall_of_event_graph"],
                "rho": rho,
                "n_characters": len(actors),
                "rho_ci95": percentile_ci(boots, 3),
            }
        out[str(w)] = row
    graphs.COOC_WINDOW = 5
    return out


def triads(events, lexicon):
    flat = {k: dict(v, members=[]) for k, v in lexicon.items()}
    out = {}
    for label, lex in (("with_group_expansion", lexicon), ("without_group_expansion", flat)):
        out[label] = {}
        for ep in EPICS:
            H = collapse(event_graph([e for e in events if e["epic"] == ep], lex))
            t = triad_null(H)
            pv = {k: v["p_empirical"] for k, v in t["triads"].items()}
            adj = holm(pv)
            out[label][ep] = {
                "nodes": H.number_of_nodes(),
                "edges": H.number_of_edges(),
                "triads": {
                    k: {
                        "observed": v["obs"],
                        "expected": v["null_mean"],
                        "z": v["z"],
                        "p": v["p_empirical"],
                        "p_holm": adj[k],
                    }
                    for k, v in t["triads"].items()
                },
                "mixing": t["mixing_edge_overlap_with_original"],
            }
    return out


def main():
    lexicon = load_lexicon()
    events = load_events()
    from .data import load_curated

    res = {
        "verification": verification(load_curated()),
        "disputed": disputed(events),
        "tost_care": tost(events),
        "robustness": robustness(events, lexicon),
        "family": family(),
        "cooccurrence_windows": cooccurrence(events, lexicon),
        "triads": triads(events, lexicon),
    }
    write_json(RESULTS / "comparison" / "sensitivity_checks.json", res)
    print(json.dumps({k: v for k, v in res.items() if k not in ("triads", "disputed")}, ensure_ascii=False)[:4000])
    print(json.dumps(res["disputed"]["effect_on_differences"]))
    for lab, d in res["triads"].items():
        for ep, v in d.items():
            print(
                lab,
                ep,
                v["nodes"],
                v["edges"],
                {k: (x["observed"], x["expected"], x["p_holm"]) for k, x in v["triads"].items()},
            )


if __name__ == "__main__":
    main()
