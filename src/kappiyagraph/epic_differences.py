"""E15 (statistical reanalysis) and E16 (annotation-uncertainty propagation).

E15 reports, for every category, the SIL - MAN difference in R_action and R_discourse
with a canto-bootstrap interval for the difference itself, and tests it four ways:
  canto      cantos are shuffled between the epics (the test used so far)
  paired     both epics have 30 cantos; canto i of one epic is swapped with canto i of the
             other with probability 1/2, so narrative position is held fixed
  blocks     runs of three consecutive cantos are shuffled between the epics, which keeps
             some of the dependence between neighbouring cantos
  events     single events are shuffled (ignores clustering; liberal, for reference only)
p-values from the canto test are adjusted for the eight principal tests (Holm and
Benjamini-Hochberg). The module also gives P(discussed | care) and a tipping-point
analysis for the justice difference.

E16 propagates annotation uncertainty. Each of 2,000 simulated graphs perturbs the
event records with error rates drawn from the expert review (type, status and
unsupported-event rates as Beta posteriors) and adds unrecorded events at an unknown
omission rate (uniform 0-30 % per epic, categories drawn around the observed mix). A
second scenario uses the category-specific omission rates suggested by the LLM
completeness probe (E21) when that file exists.

Writes results/comparison/epic_differences.json and results/comparison/annotation_error_simulation.json.
"""
from __future__ import annotations

import json
import random
from collections import Counter

from .data import write_json
from .graphs import load_events
from .paths import RESULTS
from .schema import EPICS, VALENCES, is_enacted
from .stats import SEED, by_canto, percentile_ci, permutation_test

N_BOOT, N_PERM, N_SIM = 2000, 5000, 2000


def share(events, cat, kind="enacted"):
    base = [e for e in events if is_enacted(e) == (kind == "enacted")]
    return sum(e["moral_valence"] == cat for e in base) / len(base) if base else None


def p_discussed_given(events, cat):
    c = [e for e in events if e["moral_valence"] == cat]
    return sum(not is_enacted(e) for e in c) / len(c) if c else None


def diff_bootstrap(events, stat, n=N_BOOT, seed=SEED):
    rng = random.Random(seed)
    blocks = {ep: [b for k, b in by_canto(events).items() if k[0] == ep] for ep in EPICS}
    vals = []
    for _ in range(n):
        a = [e for _ in blocks[EPICS[0]] for e in rng.choice(blocks[EPICS[0]])]
        b = [e for _ in blocks[EPICS[1]] for e in rng.choice(blocks[EPICS[1]])]
        sa, sb = stat(a), stat(b)
        if sa is not None and sb is not None:
            vals.append(sa - sb)
    return percentile_ci(vals)


def _p(observed, sims):
    sims = [s for s in sims if s is not None]
    return round((sum(abs(s) >= abs(observed) - 1e-12 for s in sims) + 1) / (len(sims) + 1), 4)


def paired_permutation(events, stat, n=N_PERM, seed=SEED):
    blocks = by_canto(events)
    rng = random.Random(seed)
    cantos = sorted({k[1] for k in blocks})

    def d(swap):
        a, b = [], []
        for c in cantos:
            x, y = blocks.get((EPICS[0], c), []), blocks.get((EPICS[1], c), [])
            if swap.get(c):
                x, y = y, x
            a += x
            b += y
        sa, sb = stat(a), stat(b)
        return None if sa is None or sb is None else sa - sb

    obs = d({})
    return _p(obs, [d({c: rng.random() < 0.5 for c in cantos}) for _ in range(n)])


def block_permutation(events, stat, size=3, n=N_PERM, seed=SEED):
    blocks = by_canto(events)
    groups = {}
    for (ep, c), evs in blocks.items():
        groups.setdefault((ep, (c - 1) // size), []).extend(evs)
    keys = list(groups)
    labels = [k[0] for k in keys]
    rng = random.Random(seed)

    def d(lab):
        a = [e for k, lb in zip(keys, lab, strict=True) if lb == EPICS[0] for e in groups[k]]
        b = [e for k, lb in zip(keys, lab, strict=True) if lb == EPICS[1] for e in groups[k]]
        sa, sb = stat(a), stat(b)
        return None if sa is None or sb is None else sa - sb

    obs = d(labels)
    sims = []
    for _ in range(n):
        lab = labels[:]
        rng.shuffle(lab)
        sims.append(d(lab))
    return _p(obs, sims)


def event_permutation(events, stat, n=2000, seed=SEED):
    rng = random.Random(seed)
    labels = [e["epic"] for e in events]
    obs = stat([e for e in events if e["epic"] == EPICS[0]]) - stat([e for e in events if e["epic"] == EPICS[1]])
    sims = []
    for _ in range(n):
        lab = labels[:]
        rng.shuffle(lab)
        a = [e for e, lb in zip(events, lab, strict=True) if lb == EPICS[0]]
        b = [e for e, lb in zip(events, lab, strict=True) if lb == EPICS[1]]
        sa, sb = stat(a), stat(b)
        sims.append(None if sa is None or sb is None else sa - sb)
    return _p(obs, sims)


def holm(pvals: dict) -> dict:
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m, out, running = len(items), {}, 0.0
    for i, (k, p) in enumerate(items):
        running = max(running, min(1.0, (m - i) * p))
        out[k] = round(running, 4)
    return out


def bh(pvals: dict) -> dict:
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m, out, running = len(items), {}, 1.0
    for i in range(m - 1, -1, -1):
        k, p = items[i]
        running = min(running, p * m / (i + 1))
        out[k] = round(running, 4)
    return out


def tipping_point(events) -> dict:
    n = {ep: sum(is_enacted(e) for e in events if e["epic"] == ep) for ep in EPICS}
    j = {ep: sum(is_enacted(e) and e["moral_valence"] == "JUSTICE" for e in events if e["epic"] == ep)
         for ep in EPICS}
    rs = j[EPICS[0]] / n[EPICS[0]]
    rm = j[EPICS[1]] / n[EPICS[1]]
    missing_man = (rs * n[EPICS[1]] - j[EPICS[1]]) / (1 - rs)          # justice events missing from MAN
    spurious_sil = (j[EPICS[0]] - rm * n[EPICS[0]]) / (1 - rm)        # justice events wrongly in SIL
    return {"enacted": n, "enacted_justice": j,
            "unrecorded_MAN_justice_events_needed_to_close_gap": round(missing_man, 1),
            "as_share_of_recorded_MAN_justice": round(missing_man / j[EPICS[1]], 2),
            "spurious_SIL_justice_events_needed_to_close_gap": round(spurious_sil, 1),
            "as_share_of_recorded_SIL_justice": round(spurious_sil / j[EPICS[0]], 2)}


def e15(events) -> dict:
    out, principal, conditional = {}, {}, {}
    for cat in VALENCES:
        row = {}
        for kind in ("enacted", "discussed"):
            def stat(s, c=cat, k=kind):
                return share(s, c, k)
            diff, p_canto = permutation_test(events, stat)
            row[kind] = {"diff": diff, "diff_ci95": diff_bootstrap(events, stat), "p_canto": p_canto,
                         "p_paired_position": paired_permutation(events, stat),
                         "p_blocks_of_3": block_permutation(events, stat),
                         "p_events_liberal": event_permutation(events, stat)}
            principal[f"{cat}:{kind}"] = p_canto
        def cond(s, c=cat):
            return p_discussed_given(s, c)
        diff, p = permutation_test(events, cond)
        conditional[f"{cat}:P(discussed|category)"] = p
        row["P(discussed|category)"] = {
            ep: round(cond([e for e in events if e["epic"] == ep]), 4) for ep in EPICS} | {
            "diff": diff, "diff_ci95": diff_bootstrap(events, cond), "p_canto": p,
            "p_paired_position": paired_permutation(events, cond), "p_blocks_of_3": block_permutation(events, cond)}
        out[cat] = row
    family = principal | conditional
    out["multiple_comparisons"] = {"tests": principal, "holm": holm(principal), "benjamini_hochberg": bh(principal),
                                   "family_with_conditional_shares": {"tests": family, "holm": holm(family),
                                                                      "benjamini_hochberg": bh(family)}}
    out["tipping_point_justice"] = tipping_point(events)
    return out


# ----------------------------------------------------------------------------- E16
def beta(rng, k, n):
    """Draw an error rate from Beta(k + 1, n - k + 1)."""
    return rng.betavariate(k + 1, n - k + 1)


def simulate(events, rng, omission=None) -> dict:
    """One perturbed copy of the analysis set; returns the SIL - MAN R_action differences."""
    p_type = beta(rng, 0, 150)      # action type judged wrong 0/150
    p_status = beta(rng, 2, 149)    # status judged wrong 2/149
    p_unsup = beta(rng, 2, 150)     # evidence only partly supports the event 2/150
    cats = [e["moral_valence"] for e in events]
    statuses = [e["narrative_status"] for e in events]
    sim = []
    for e in events:
        if rng.random() < p_unsup:
            continue
        e2 = {"epic": e["epic"], "section_no": e["section_no"], "moral_valence": e["moral_valence"],
              "narrative_status": e["narrative_status"], "polarity": e.get("polarity")}
        if rng.random() < p_type:
            e2["moral_valence"] = rng.choice(cats)
        if rng.random() < p_status:
            e2["narrative_status"] = rng.choice(statuses)
        sim.append(e2)
    for ep in EPICS:
        E = [e for e in events if e["epic"] == ep]
        rate = omission(ep, rng) if omission else {"ALL": rng.uniform(0, 0.3)}
        mix = Counter(e["moral_valence"] for e in E)
        weights = {c: rng.gammavariate(20 * mix[c] / len(E) + 1e-3, 1) for c in (*VALENCES, "NONE")}
        total = sum(weights.values())
        if "ALL" in rate:
            k = int(round(rate["ALL"] * len(E)))
            new_cats = rng.choices(list(weights), [w / total for w in weights.values()], k=k)
        else:  # category-specific omission rates
            new_cats = [c for c in (*VALENCES, "NONE")
                        for _ in range(int(round(rate.get(c, 0) * mix[c])))]
        for c in new_cats:
            donor = rng.choice(E)
            sim.append({"epic": ep, "section_no": donor["section_no"], "moral_valence": c,
                        "narrative_status": rng.choice([x["narrative_status"] for x in E]), "polarity": "positive"})
    out = {}
    for cat in VALENCES:
        a = share([e for e in sim if e["epic"] == EPICS[0]], cat)
        b = share([e for e in sim if e["epic"] == EPICS[1]], cat)
        out[cat] = a - b
    a = p_discussed_given([e for e in sim if e["epic"] == EPICS[0]], "CARE")
    b = p_discussed_given([e for e in sim if e["epic"] == EPICS[1]], "CARE")
    out["P(discussed|care)"] = a - b
    return out


def summarise(sims: list[dict]) -> dict:
    res = {}
    for k in sims[0]:
        v = [s[k] for s in sims]
        res[k] = {"ci95": percentile_ci(v), "mean": round(sum(v) / len(v), 4),
                  "share_positive": round(sum(x > 0 for x in v) / len(v), 3)}
    return res


def e16(events) -> dict:
    rng = random.Random(SEED)
    out = {"n_simulations": N_SIM,
           "error_model": {"action_type_error": "Beta(1, 151) from 0/150", "status_error": "Beta(3, 148) from 2/149",
                           "unsupported_event": "Beta(3, 149) from 2/150",
                           "omission": "uniform 0-30% of each epic's records; "
                                       "categories ~ Dirichlet(20 x observed mix)"}}
    out["random_omission"] = summarise([simulate(events, rng) for _ in range(N_SIM)])
    probe = RESULTS / "extraction" / "llm_event_extraction.json"
    if probe.exists():
        rates = json.loads(probe.read_text(encoding="utf-8")).get("candidate_omission_rate_by_category")
        if rates:
            def omission(ep, _rng, r=rates):
                return r[ep]
            out["probe_informed_omission"] = summarise([simulate(events, rng, omission) for _ in range(N_SIM)])
            out["probe_rates"] = rates
    return out


def main():
    events = load_events()
    r15 = e15(events)
    write_json(RESULTS / "comparison" / "epic_differences.json", r15)
    r16 = e16(events)
    write_json(RESULTS / "comparison" / "annotation_error_simulation.json", r16)
    for cat in VALENCES:
        r = r15[cat]["enacted"]
        print(cat, r["diff"], r["diff_ci95"], r["p_canto"], r["p_paired_position"], r["p_blocks_of_3"],
              r["p_events_liberal"], "| P(disc|cat)", r15[cat]["P(discussed|category)"])
    print(r15["multiple_comparisons"])
    print(r15["tipping_point_justice"])
    print(json.dumps({k: v for k, v in r16.items() if k != "error_model"}, indent=0)[:1500])


if __name__ == "__main__":
    main()
