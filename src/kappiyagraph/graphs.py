"""E6 (co-occurrence vs simple triples vs event graph) and E7 (directed structure).

Analysis set: curated events in cantos 1-30 (prefaces and pathikam summaries are
excluded). Edges come from enacted events with a moral valence, from the initiator to
the target and to the beneficiary. Group ids (e.g. kovalan_kannaki) are expanded to
their members.

Writes results/graphs/graph_comparison.json, results/graphs/graph_structure.json and GraphML files.
"""
from __future__ import annotations

import math
import random
import re
from collections import Counter, defaultdict

import networkx as nx

from .data import load_curated, load_lines, write_json
from .events import ACTIONS, B
from .ner import compile_lexicon, load_lexicon, tag_line
from .paths import RESULTS
from .schema import EPICS, is_enacted
from .stats import SEED, spearman

PROTAGONISTS = ["kannaki", "kovalan", "madhavi", "pandiyan", "chenguttuvan", "kavunti", "madari",
                "manimekalai", "udayakumaran", "sutamati", "aravana_adigal", "rajamadevi", "aputtiran",
                "mavankilli", "manimekala_deity"]
INSTITUTIONS = {"prison", "kannaki_temple", "caitya", "lotus_seat_shrine", "replica_manipallavam",
                "indra_festival", "pattini_temple", "chakravala_kottam", "aravana_hall"}
COOC_WINDOW = 5      # lines
TRIPLE_LOOKBACK = 3  # lines searched for a subject before an action cue


def load_events(include_preface: bool = False) -> list[dict]:
    events = load_curated()
    if include_preface:
        return events
    return [e for e in events if e["section_no"] >= 1 and "preface summary" not in e.get("notes", "")]


def expand(eid: str | None, lexicon: dict) -> list[str]:
    if not eid:
        return []
    return (lexicon.get(eid) or {}).get("members") or [eid]


def event_graph(events: list[dict], lexicon: dict) -> nx.MultiDiGraph:
    G = nx.MultiDiGraph()
    for e in events:
        if not is_enacted(e) or e["moral_valence"] == "NONE":
            continue
        for role in ("target", "beneficiary"):
            for a in expand(e["initiator"], lexicon):
                for b in expand(e[role], lexicon):
                    if a != b:
                        G.add_edge(a, b, cls=e["action_class"], val=e["moral_valence"], role=role,
                                   event=e["event_id"], status=e["narrative_status"], sec=e["section_no"])
    return G


def collapse(G: nx.MultiDiGraph) -> nx.DiGraph:
    H = nx.DiGraph()
    for a, b in G.edges():
        if H.has_edge(a, b):
            H[a][b]["weight"] += 1
        else:
            H.add_edge(a, b, weight=1)
    return H


def _bump(G, a, b, **attrs):
    w = G.get_edge_data(a, b, {"weight": 0})["weight"]
    G.add_edge(a, b, weight=w + 1, **attrs)


def lexical_graphs(lines: list[dict], lexicon: dict):
    """Co-occurrence (5-line window) and naive subject-verb-object triples from lexicon mentions."""
    rules = compile_lexicon(lexicon, True)
    cues = {c: [re.compile(B + p) for p in ps] for c, ps in ACTIONS.items()}
    mentions = [[m["entity"] for m in tag_line(line, rules)] for line in lines]
    cooc = {ep: nx.Graph() for ep in EPICS}
    triples = {ep: nx.DiGraph() for ep in EPICS}

    def same_canto(i, j):
        return lines[i]["epic"] == lines[j]["epic"] and lines[i]["section_no"] == lines[j]["section_no"]

    for i, line in enumerate(lines):
        if not line["section_no"]:
            continue
        ep = line["epic"]
        window = set()
        for j in range(max(0, i - COOC_WINDOW + 1), i + 1):
            if same_canto(i, j):
                window |= set(mentions[j])
        window = sorted(window)
        for x in range(len(window)):
            for y in range(x + 1, len(window)):
                _bump(cooc[ep], window[x], window[y])

        classes = [c for c, ps in cues.items() if any(p.search(line["text"]) for p in ps)]
        if not classes:
            continue
        subject = None
        for j in range(i, max(-1, i - TRIPLE_LOOKBACK - 1), -1):
            if not same_canto(i, j):
                break
            if mentions[j]:
                subject = mentions[j][0] if j == i else mentions[j][-1]
                break
        objects = [m for m in mentions[i] if m != subject]
        if not objects and i + 1 < len(lines) and lines[i + 1]["section_no"] == line["section_no"]:
            objects = [m for m in mentions[i + 1] if m != subject]
        if subject and objects:
            _bump(triples[ep], subject, objects[0], cls=classes[0])
    return cooc, triples


def compare_to_event_graph(G, gold: nx.DiGraph) -> dict:
    gold_pairs = set(gold.edges())
    gold_undirected = {frozenset(p) for p in gold_pairs}
    direction = None
    if G.is_directed():
        pairs = set(G.edges())
        matched = [p for p in pairs if p in gold_pairs]
        precision = len(matched) / len(pairs) if pairs else 0
        recall = len([p for p in gold_pairs if p in pairs]) / len(gold_pairs) if gold_pairs else 0
        touching = [p for p in pairs if frozenset(p) in gold_undirected]
        direction = round(len(matched) / len(touching), 3) if touching else None
    else:
        undirected = {frozenset(p) for p in G.edges()}
        precision = len(undirected & gold_undirected) / len(undirected) if undirected else 0
        recall = len(undirected & gold_undirected) / len(gold_undirected) if gold_undirected else 0
    return {"nodes": G.number_of_nodes(), "edges": G.number_of_edges(),
            "edge_precision_vs_event_graph": round(precision, 3),
            "edge_recall_of_event_graph": round(recall, 3),
            "direction_accuracy": direction}


def e6(events, lexicon, lines):
    cooc, triples = lexical_graphs(lines, lexicon)
    out = {}
    for ep in EPICS:
        E = [e for e in events if e["epic"] == ep]
        gold = collapse(event_graph(E, lexicon))
        res = {name: compare_to_event_graph(G, gold)
               for name, G in (("cooccurrence", cooc[ep]), ("simple_triples", triples[ep]), ("event_graph", gold))}
        initiations = Counter(a for e in E if is_enacted(e) and e["moral_valence"] != "NONE"
                              for a in expand(e["initiator"], lexicon))
        actors = [p for p in PROTAGONISTS if p in cooc[ep] or initiations[p]]
        degree = [cooc[ep].degree(p, weight="weight") if p in cooc[ep] else 0 for p in actors]
        res["agency_distortion"] = {
            "actors": actors,
            "cooccurrence_weighted_degree": dict(zip(actors, degree, strict=True)),
            "moral_initiations_event_graph": {p: initiations[p] for p in actors},
            "spearman": spearman(degree, [initiations[p] for p in actors]),
            "top5_cooccurrence": [p for p, _ in sorted(zip(actors, degree, strict=True), key=lambda t: -t[1])[:5]],
            "top5_initiators": [p for p, _ in initiations.most_common(5)],
        }
        out[ep] = res
    return out, cooc


def triad_z(H: nx.DiGraph, n: int = 100, seed: int = SEED) -> dict:
    """Triad census z-scores against degree-preserving directed edge swaps."""
    observed = nx.triadic_census(H)
    rng = random.Random(seed)
    null = defaultdict(list)
    for _ in range(n):
        R = nx.directed_edge_swap(nx.DiGraph(H), nswap=max(1, 3 * H.number_of_edges()),
                                  max_tries=10 ** 6, seed=rng.randint(0, 10 ** 9))
        for triad, c in nx.triadic_census(R).items():
            null[triad].append(c)
    z = {}
    for triad, c in observed.items():
        sims = null[triad]
        if triad in ("003", "012", "102") or len(sims) < 2:
            continue  # empty/one-edge triads are fixed by density
        mu = sum(sims) / len(sims)
        sd = math.sqrt(sum((x - mu) ** 2 for x in sims) / (len(sims) - 1))
        z[triad] = {"obs": c, "null_mean": round(mu, 2), "z": round((c - mu) / sd, 2) if sd > 0 else None}
    return z


def top10(d: dict) -> list:
    return [[k, round(v, 4)] for k, v in sorted(d.items(), key=lambda t: -t[1])[:10]]


def structure(G: nx.MultiDiGraph) -> dict:
    H = collapse(G)
    U = nx.Graph()
    for a, b, d in H.edges(data=True):
        w = U.get_edge_data(a, b, {"weight": 0})["weight"]
        U.add_edge(a, b, weight=w + d["weight"])
    communities = (list(nx.algorithms.community.greedy_modularity_communities(U, weight="weight"))
                   if U.number_of_edges() else [])
    modularity = nx.algorithms.community.modularity(U, communities, weight="weight") if communities else None
    return {
        "nodes": H.number_of_nodes(), "edges_collapsed": H.number_of_edges(), "edges_events": G.number_of_edges(),
        "density": round(nx.density(H), 4),
        "reciprocity": round(nx.reciprocity(H), 4) if H.number_of_edges() else None,
        "transitivity_undirected": round(nx.transitivity(U), 4),
        "modularity": None if modularity is None else round(modularity, 4),
        "n_communities": len(communities),
        "communities_top": [sorted(c)[:12] for c in communities[:6]],
        "top_out_strength": top10(dict(H.out_degree(weight="weight"))),
        "top_in_strength": top10(dict(H.in_degree(weight="weight"))),
        "top_pagerank": top10(nx.pagerank(H, weight="weight") if H.number_of_nodes() else {}),
        "top_betweenness": top10(nx.betweenness_centrality(H, normalized=True)),
    }


def valence_motifs(G: nx.MultiDiGraph) -> dict:
    pairs = defaultdict(set)
    for a, b, d in G.edges(data=True):
        pairs[d["val"]].add((a, b))
    harm, care, justice = pairs["HARM"], pairs["CARE"], pairs["JUSTICE"]
    return {
        "reciprocal_care": sum((b, a) in care for a, b in care) // 2,
        "harm_returned_as_harm": sum((b, a) in harm for a, b in harm),
        "harm_answered_by_justice_from_victim": sum((b, a) in justice for a, b in harm),
        "harm_answered_by_justice_from_third_party":
            sum(any(x != b and y == a for x, y in justice) for a, b in harm),
        "harm_then_care_to_victim_by_other": sum(any(y == b and x != a for x, y in care) for a, b in harm),
    }


def actor_institution_beneficiary(events: list[dict], lexicon: dict) -> list:
    rows = []
    for e in events:
        target = e["target"]
        if not is_enacted(e) or not target or not e["beneficiary"]:
            continue
        if (lexicon.get(target) or {}).get("type") == "INSTITUTION" or target in INSTITUTIONS:
            rows.append((e["initiator"], target, e["beneficiary"], e["action_class"], e["event_id"]))
    return rows


def size_matched(events: list[dict], lexicon: dict, n: int = 500, seed: int = SEED) -> dict:
    """Subsample each epic's moral enacted events to the smaller epic's count."""
    rng = random.Random(seed)
    pools = {ep: [e for e in events if e["epic"] == ep and is_enacted(e) and e["moral_valence"] != "NONE"]
             for ep in EPICS}
    k = min(len(p) for p in pools.values())

    def metrics(sample):
        H = collapse(event_graph(sample, lexicon))
        out_strength = dict(H.out_degree(weight="weight"))
        return {"reciprocity": nx.reciprocity(H) if H.number_of_edges() else 0,
                "density": nx.density(H),
                "transitivity": nx.transitivity(nx.Graph(H.to_undirected())),
                "nodes": H.number_of_nodes(),
                "max_out_share": max(out_strength.values()) / sum(out_strength.values()) if H.number_of_edges() else 0}

    out = {"k_events": k}
    for ep, pool in pools.items():
        sims = defaultdict(list)
        for _ in range(n):
            for m, v in metrics(rng.sample(pool, k)).items():
                sims[m].append(v)
        out[ep] = {m: {"mean": round(sum(v) / len(v), 4),
                       "ci95": [round(sorted(v)[int(0.025 * n)], 4), round(sorted(v)[int(0.975 * n) - 1], 4)]}
                   for m, v in sims.items()}
    return out


def main():
    lexicon = load_lexicon()
    lines = load_lines(("VERSE", "PROSE", "POST_VENBA"))
    events = load_events()

    r6, cooc = e6(events, lexicon, lines)
    write_json(RESULTS / "graphs" / "graph_comparison.json", r6)

    r7 = {}
    for ep in EPICS:
        E = [e for e in events if e["epic"] == ep]
        G = event_graph(E, lexicon)
        H = collapse(G)
        r7[ep] = {"structure": structure(G), "valence_motifs": valence_motifs(G),
                  "actor_institution_beneficiary": actor_institution_beneficiary(E, lexicon),
                  "triad_census_z_vs_degree_preserving_null": triad_z(H)}
        nx.write_graphml(H, str(RESULTS / "graphs" / f"event_graph_{ep}.graphml"))
        nx.write_graphml(cooc[ep], str(RESULTS / "graphs" / f"cooccurrence_graph_{ep}.graphml"))
    r7["size_matched"] = size_matched(events, lexicon)
    write_json(RESULTS / "graphs" / "graph_structure.json", r7)

    for ep in EPICS:
        s = r7[ep]["structure"]
        print(f"{ep}: nodes={s['nodes']} reciprocity={s['reciprocity']} modularity={s['modularity']} "
              f"cooc-vs-agency rho={r6[ep]['agency_distortion']['spearman']}")


if __name__ == "__main__":
    main()
