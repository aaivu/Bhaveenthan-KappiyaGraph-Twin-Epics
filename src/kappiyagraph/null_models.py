"""E17 (null models for structure and typed motifs), E18 (event-centric projections) and
E19 (balanced subsampling).

E17
  * Triad census against 2,000 directed degree-preserving rewirings, with empirical
    two-sided p-values, Benjamini-Hochberg adjustment over the triad types, and a mixing
    check (overlap of each rewired graph with the original).
  * Typed motifs defined with an explicit order condition: a response must come after
    the act it answers in narrative order (canto, then event position). Events in an
    embedded past are left out, because their fictional chronology differs from the order
    in which they are told.
        harm_returned        a harms b, later b harms a
        justice_by_victim    a harms b, later b brings justice against a
        justice_by_third     a harms b, later x (not a or b) brings justice against a
        care_after_harm      a harms b, later x (not a) cares for b
        care_returned        a cares for b, later b cares for a
    Each motif count is compared with three nulls (2,000 draws each): category labels
    shuffled across links, labels shuffled within each initiator's links, and narrative
    order shuffled. p-values are BH-adjusted over motifs x nulls within each epic.

E18 builds the event-centric graph (event nodes linked to actors by role) and compares
the character graph under four projection rules, to show how much the projection
changes centrality.

E19 repeats the size-matched comparison at several sample sizes.

Writes results/graphs/null_models.json, results/graphs/projection_choices.json, results/graphs/balanced_subsamples.json.
"""
from __future__ import annotations

import random
from collections import Counter, defaultdict

import networkx as nx

from .data import write_json
from .epic_differences import bh
from .graphs import collapse, event_graph, expand, load_events
from .ner import load_lexicon
from .paths import RESULTS
from .schema import EPICS, is_enacted
from .stats import SEED, percentile_ci, spearman

N_REWIRE, N_NULL, N_SUB = 2000, 2000, 500
MOTIFS = ("harm_returned", "justice_by_victim", "justice_by_third", "care_after_harm", "care_returned")


# ----------------------------------------------------------------------------- triads
def triad_null(H: nx.DiGraph, n: int = N_REWIRE, seed: int = SEED) -> dict:
    observed = nx.triadic_census(H)
    rng = random.Random(seed)
    sims = defaultdict(list)
    overlap = []
    E0 = set(H.edges())
    for _ in range(n):
        R = nx.directed_edge_swap(nx.DiGraph(H), nswap=max(1, 5 * H.number_of_edges()),
                                  max_tries=10 ** 6, seed=rng.randint(0, 10 ** 9))
        overlap.append(len(E0 & set(R.edges())) / len(E0))
        for t, c in nx.triadic_census(R).items():
            sims[t].append(c)
    out, pvals = {}, {}
    for t, c in observed.items():
        if t in ("003", "012", "102"):
            continue
        v = sims[t]
        mu = sum(v) / len(v)
        sd = (sum((x - mu) ** 2 for x in v) / (len(v) - 1)) ** 0.5
        p = (sum(abs(x - mu) >= abs(c - mu) - 1e-9 for x in v) + 1) / (len(v) + 1)
        out[t] = {"obs": c, "null_mean": round(mu, 2), "z": round((c - mu) / sd, 2) if sd else None,
                  "p_empirical": round(p, 4)}
        pvals[t] = p
    adj = bh(pvals)
    for t in out:
        out[t]["p_bh"] = adj[t]
    return {"triads": out, "n_rewirings": n,
            "mixing_edge_overlap_with_original": {"mean": round(sum(overlap) / len(overlap), 3),
                                                  "ci95": percentile_ci(overlap, 3)}}


# ----------------------------------------------------------------------------- typed motifs
def links(events: list[dict], lexicon: dict) -> list[dict]:
    """Enacted moral links in narrative order, embedded-past events excluded."""
    order = sorted((e for e in events if is_enacted(e) and e["moral_valence"] != "NONE"
                    and e["narrative_status"] != "EMBEDDED_PAST"),
                   key=lambda e: (e["section_no"], int(e["event_id"].split("E")[-1])))
    rows = []
    for t, e in enumerate(order):
        for role in ("target", "beneficiary"):
            for a in expand(e["initiator"], lexicon):
                for b in expand(e[role], lexicon):
                    if a != b:
                        rows.append({"a": a, "b": b, "val": e["moral_valence"], "t": t})
    return rows


def _latest(rows, key):
    """For each key, the latest time per initiator, newest first."""
    best = defaultdict(dict)
    for r in rows:
        k = key(r)
        if r["t"] > best[k].get(r["a"], -1):
            best[k][r["a"]] = r["t"]
    return {k: sorted(v.items(), key=lambda kv: -kv[1]) for k, v in best.items()}


def _later_from_other(index, k, excluded, t) -> bool:
    for a, ta in index.get(k, ()):
        if ta <= t:
            return False
        if a not in excluded:
            return True
    return False


def motif_counts(rows: list[dict]) -> dict:
    by_val = defaultdict(list)
    for r in rows:
        by_val[r["val"]].append(r)
    harm, care, just = by_val["HARM"], by_val["CARE"], by_val["JUSTICE"]
    last_pair = defaultdict(lambda: -1)
    for r in rows:
        last_pair[(r["val"], r["a"], r["b"])] = max(last_pair[(r["val"], r["a"], r["b"])], r["t"])
    just_on = _latest(just, lambda r: r["b"])
    care_to = _latest(care, lambda r: r["b"])
    return {
        "harm_returned": sum(last_pair[("HARM", h["b"], h["a"])] > h["t"] for h in harm),
        "justice_by_victim": sum(last_pair[("JUSTICE", h["b"], h["a"])] > h["t"] for h in harm),
        "justice_by_third": sum(_later_from_other(just_on, h["a"], (h["a"], h["b"]), h["t"]) for h in harm),
        "care_after_harm": sum(_later_from_other(care_to, h["b"], (h["a"],), h["t"]) for h in harm),
        "care_returned": sum(last_pair[("CARE", c["b"], c["a"])] > c["t"] for c in care),
    }


def motif_nulls(rows: list[dict], n: int = N_NULL, seed: int = SEED) -> dict:
    rng = random.Random(seed)
    observed = motif_counts(rows)
    sims = {k: defaultdict(list) for k in ("label_shuffle", "label_shuffle_within_initiator", "order_shuffle")}
    by_init = defaultdict(list)
    for i, r in enumerate(rows):
        by_init[r["a"]].append(i)
    times = sorted({r["t"] for r in rows})
    for _ in range(n):
        vals = [r["val"] for r in rows]
        rng.shuffle(vals)
        for m, c in motif_counts([dict(r, val=v) for r, v in zip(rows, vals, strict=True)]).items():
            sims["label_shuffle"][m].append(c)
        new = [dict(r) for r in rows]
        for idx in by_init.values():
            vs = [rows[i]["val"] for i in idx]
            rng.shuffle(vs)
            for i, v in zip(idx, vs, strict=True):
                new[i]["val"] = v
        for m, c in motif_counts(new).items():
            sims["label_shuffle_within_initiator"][m].append(c)
        perm = times[:]
        rng.shuffle(perm)
        remap = dict(zip(times, perm, strict=True))
        for m, c in motif_counts([dict(r, t=remap[r["t"]]) for r in rows]).items():
            sims["order_shuffle"][m].append(c)
    out, pvals = {}, {}
    for m in MOTIFS:
        out[m] = {"observed": observed[m]}
        for null, d in sims.items():
            v = d[m]
            hi = (sum(x >= observed[m] for x in v) + 1) / (len(v) + 1)
            lo = (sum(x <= observed[m] for x in v) + 1) / (len(v) + 1)
            p = min(1.0, 2 * min(hi, lo))
            out[m][null] = {"null_mean": round(sum(v) / len(v), 2), "ci95": percentile_ci(v, 1),
                            "p_upper": round(hi, 4), "p_lower": round(lo, 4), "p_two_sided": round(p, 4)}
            pvals[f"{m}|{null}"] = p
    adj = bh(pvals)
    for key, p in adj.items():
        m, null = key.split("|")
        out[m][null]["p_bh"] = p
    return out


# ----------------------------------------------------------------------------- E18
def projection(events: list[dict], lexicon: dict, rule: str) -> nx.DiGraph:
    H = nx.DiGraph()

    def add(a, b):
        if a != b:
            H.add_edge(a, b, weight=H.get_edge_data(a, b, {"weight": 0})["weight"] + 1)

    for e in events:
        if not is_enacted(e) or e["moral_valence"] == "NONE":
            continue
        if rule == "merged":
            roles = ("target", "beneficiary")
        elif rule == "target_only":
            roles = ("target",)
        elif rule == "beneficiary_only":
            roles = ("beneficiary",)
        else:  # role_consistent: the patient of harm/justice, the recipient of care/reform
            roles = ("target",) if e["moral_valence"] in ("HARM", "JUSTICE") else (
                ("beneficiary",) if e["beneficiary"] else ("target",))
        for role in roles:
            for a in expand(e["initiator"], lexicon):
                for b in expand(e[role], lexicon):
                    add(a, b)
    return H


def e18(events: list[dict], lexicon: dict) -> dict:
    out = {}
    for ep in EPICS:
        E = [e for e in events if e["epic"] == ep]
        # event-centric graph: one node per event, role-labelled links to actors
        B = nx.MultiDiGraph()
        for e in E:
            if e["moral_valence"] == "NONE":
                continue
            B.add_node(e["event_id"], kind="event", val=e["moral_valence"], status=e["narrative_status"])
            for role in ("initiator", "target", "beneficiary", "addressee", "speaker"):
                for a in expand(e.get(role), lexicon):
                    if role == "initiator":
                        B.add_edge(a, e["event_id"], role=role)
                    else:
                        B.add_edge(e["event_id"], a, role=role)
        role_count = Counter(d["role"] for *_, d in B.edges(data=True))
        res = {"event_centric": {"event_nodes": sum(1 for _, d in B.nodes(data=True) if d.get("kind") == "event"),
                                 "actor_nodes": sum(1 for _, d in B.nodes(data=True) if d.get("kind") != "event"),
                                 "role_links": dict(role_count)}}
        base = None
        for rule in ("merged", "target_only", "beneficiary_only", "role_consistent"):
            H = projection(E, lexicon, rule)
            bt = nx.betweenness_centrality(H)
            pr = nx.pagerank(H, weight="weight")
            outs = dict(H.out_degree(weight="weight"))
            row = {"nodes": H.number_of_nodes(), "pairs": H.number_of_edges(),
                   "reciprocity": round(nx.reciprocity(H), 3) if H.number_of_edges() else None,
                   "top5_betweenness": [k for k, _ in sorted(bt.items(), key=lambda t: -t[1])[:5]],
                   "top5_pagerank": [k for k, _ in sorted(pr.items(), key=lambda t: -t[1])[:5]],
                   "top5_out_strength": [k for k, _ in sorted(outs.items(), key=lambda t: -t[1])[:5]]}
            if base is None:
                base = pr
            else:
                common = sorted(set(base) & set(pr))
                row["spearman_pagerank_vs_merged"] = spearman([base[k] for k in common], [pr[k] for k in common])
                row["top5_pagerank_overlap_with_merged"] = len(set(row["top5_pagerank"]) & set(
                    out_rule_top(base)))
            res[rule] = row
        out[ep] = res
    return out


def out_rule_top(pr: dict) -> list:
    return [k for k, _ in sorted(pr.items(), key=lambda t: -t[1])[:5]]


# ----------------------------------------------------------------------------- E19
def e19(events: list[dict], lexicon: dict, sizes=(50, 75, 100, 125, 140), n: int = N_SUB) -> dict:
    rng = random.Random(SEED)
    pools = {ep: [e for e in events if e["epic"] == ep and is_enacted(e) and e["moral_valence"] != "NONE"]
             for ep in EPICS}

    def metrics(sample):
        H = collapse(event_graph(sample, lexicon))
        outs = dict(H.out_degree(weight="weight"))
        tot = sum(outs.values())
        return {"max_out_share": max(outs.values()) / tot if tot else 0,
                "reciprocity": nx.reciprocity(H) if H.number_of_edges() else 0,
                "transitivity": nx.transitivity(nx.Graph(H.to_undirected())), "nodes": H.number_of_nodes()}

    out = {}
    for k in sizes:
        sims = {ep: defaultdict(list) for ep in EPICS}
        diffs = defaultdict(list)
        for _ in range(n):
            ms = {ep: metrics(rng.sample(pools[ep], k)) for ep in EPICS}
            for ep in EPICS:
                for m, v in ms[ep].items():
                    sims[ep][m].append(v)
            for m in ms[EPICS[0]]:
                diffs[m].append(ms[EPICS[1]][m] - ms[EPICS[0]][m])
        out[str(k)] = {ep: {m: {"mean": round(sum(v) / n, 4), "ci95": percentile_ci(v)} for m, v in d.items()}
                       for ep, d in sims.items()}
        out[str(k)]["MAN_minus_SIL"] = {m: {"mean": round(sum(v) / n, 4), "ci95": percentile_ci(v),
                                            "share_positive": round(sum(x > 0 for x in v) / n, 3)}
                                        for m, v in diffs.items()}
    return out


def main():
    lexicon = load_lexicon()
    events = load_events()
    r17 = {}
    for ep in EPICS:
        E = [e for e in events if e["epic"] == ep]
        H = collapse(event_graph(E, lexicon))
        r17[ep] = {"triad_census": triad_null(H), "typed_motifs": motif_nulls(links(E, lexicon))}
    write_json(RESULTS / "graphs" / "null_models.json", r17)
    write_json(RESULTS / "graphs" / "projection_choices.json", e18(events, lexicon))
    write_json(RESULTS / "graphs" / "balanced_subsamples.json", e19(events, lexicon))
    for ep in EPICS:
        print(ep, {t: (v["z"], v["p_empirical"], v["p_bh"]) for t, v in r17[ep]["triad_census"]["triads"].items()})
        print("  mixing", r17[ep]["triad_census"]["mixing_edge_overlap_with_original"])
        for m, v in r17[ep]["typed_motifs"].items():
            print("  ", m, v["observed"], {k: (x["null_mean"], x["p_two_sided"], x["p_bh"]) for k, x in v.items()
                                           if k != "observed"})


if __name__ == "__main__":
    main()
