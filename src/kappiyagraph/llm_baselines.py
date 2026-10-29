"""E20 (actor resolution at three context levels) and E21 (passage-level event extraction)
with contextual language-model baselines.

Both experiments call a model through the Claude Code command line (`claude -p`) with a
fixed system prompt, no tools and no session memory. Responses are cached under
results/llm_cache/, keyed by model, prompt and input, so the evaluation re-runs without
new calls. The drafting model that produced the event graph is not used here: the
baseline is Claude Sonnet 5.5.

E20  Test set: reviewed events whose initiator the expert confirmed or corrected (gold).
     L1 = the evidence lines only; L2 = evidence with 20 lines either side; L3 = the whole
     canto. The model chooses the initiator from the epic's entity list (labels only), or
     from the list with the lexicon's Tamil names and canto-scoped epithets. The rule
     resolvers of E3 are run at the same three levels, together with the candidate-pool
     oracle, which separates finding the actor from choosing it.

E21  Forty 25-line passages (20 per epic), stratified by how many events the graph records
     in them and including passages with none. Each system returns event records
     (type, roles, status, evidence lines). Records are aligned one-to-one with the graph's
     events. Relaxed match: same moral category (or both non-moral), evidence within one
     line. Strict match: same action type, initiator and enacted/discussed status.
     Unmatched model events are counted as candidate omissions from the graph; they are an
     upper bound, because some are model errors.

Note on circularity: the graph was drafted with an LLM of the same family and then
verified by the expert, so agreement with the graph is an upper bound on independent
accuracy. E20 scores only expert-verified roles.

Writes results/extraction/llm_initiator_by_context.json and results/extraction/llm_event_extraction.json.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import random
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

from .coref import compatible, correct, verb_png
from .data import load_curated, load_lines, read_jsonl, write_json
from .graphs import expand as expand_list
from .ner import compile_lexicon, load_lexicon, tag_line
from .paths import ANNOTATION, PROCESSED, RESULTS, ROOT
from .schema import CLASS_VALENCE, EPICS, is_enacted

CACHE = RESULTS / "llm_cache"
MODELS = {"sonnet": "claude-sonnet-5-5"}
SEED = 20261024
PASSAGE_LINES, PASSAGES_PER_EPIC = 25, 20
CONTEXT_L2 = 20


def _workbook_help():
    spec = importlib.util.spec_from_file_location("wb", ROOT / "scripts" / "make_review_workbook.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["wb"] = mod
    spec.loader.exec_module(mod)
    return mod.CLASS_HELP, mod.STATUS_HELP


CLASS_HELP, STATUS_HELP = _workbook_help()

SYSTEM = """You annotate classical Tamil narrative verse (Cilappatikaram, Manimekalai) for a research
dataset. Read the Tamil carefully, including epithets, pronouns and subjects that are expressed only
by the verb ending. Answer only with the JSON requested, without commentary."""


# ----------------------------------------------------------------------------- model calls
def call(model: str, prompt: str, tag: str) -> dict:
    CACHE.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(f"{model}\n{SYSTEM}\n{prompt}".encode()).hexdigest()[:24]
    path = CACHE / f"{tag}_{model}_{key}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    for attempt in range(3):
        t0 = time.time()
        proc = subprocess.run(
            ["claude", "-p", prompt, "--model", MODELS[model], "--system-prompt", SYSTEM, "--tools", "",
             "--strict-mcp-config", "--no-session-persistence", "--output-format", "json"],
            capture_output=True, text=True, timeout=900, cwd="/tmp")
        try:
            out = json.loads(proc.stdout)
            rec = {"result": out.get("result", ""), "cost_usd": out.get("total_cost_usd"),
                   "seconds": round(time.time() - t0, 1), "usage": out.get("usage", {}), "model": MODELS[model]}
            if re.search(r"hit your (session|usage) limit|usage limit|rate limit", rec["result"], re.I) \
                    and len(rec["result"]) < 200:
                raise RuntimeError(f"model quota reached: {rec['result']}")
            if rec["result"]:
                path.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
                return rec
        except json.JSONDecodeError:
            pass
        time.sleep(5 * (attempt + 1))
    return {"result": "", "cost_usd": 0, "seconds": 0, "usage": {}, "model": MODELS[model], "failed": True}


def parse_json(text: str):
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    for opener, closer in (("[", "]"), ("{", "}")):
        i, j = text.find(opener), text.rfind(closer)
        if i >= 0 and j > i:
            try:
                return json.loads(text[i:j + 1])
            except json.JSONDecodeError:
                continue
    return None


def cost_summary(records: list[dict]) -> dict:
    return {"calls": len(records), "usd": round(sum(r.get("cost_usd") or 0 for r in records), 2),
            "seconds": round(sum(r.get("seconds") or 0 for r in records), 1),
            "output_tokens": sum((r.get("usage") or {}).get("output_tokens", 0) for r in records),
            "failed": sum(bool(r.get("failed")) for r in records)}


# ----------------------------------------------------------------------------- shared inputs
# Entity labels as they were sent to the model in the E20 and E21 runs (October 2026). The E22 runs
# came after the figure label of the Pāṇṭiya king was changed, so they use the figure labels as they
# are now. Keeping the old label here makes the prompts, and so the cached responses, match exactly.
E20_E21_LABELS = {"pandiyan": "Pāṇṭiyaṉ king"}


def entity_list(lexicon: dict, epic: str, events: list[dict], with_lexicon: bool,
                overrides: dict | None = None) -> str:
    from .plotting import SHORT

    labels = {**SHORT, **(overrides or {})}
    used = Counter()
    for e in events:
        if e["epic"] == epic:
            for r in ("initiator", "target", "beneficiary", "addressee", "speaker"):
                if e.get(r):
                    used[e[r]] += 1
    rows = []
    for eid in sorted(used):
        ent = lexicon.get(eid) or {}
        label = labels.get(eid) or ent.get("label") or eid
        line = f"{eid}: {label}"
        if ent.get("members"):
            line += f" (group: {', '.join(ent['members'])})"
        if with_lexicon:
            names = ent.get("names") or []
            epis = [x["pattern"] for x in ent.get("epithets") or []
                    if (x.get("scope") or {}).get("epic") in (None, epic)]
            if names or epis:
                line += " | Tamil: " + "; ".join(n for n in names + epis)
        rows.append(line)
    return "\n".join(rows)


def numbered(lines: list[dict], mark: set | None = None) -> str:
    return "\n".join(f"{'>> ' if mark and r['uid'] in mark else ''}{r['uid']}  {r['text']}" for r in lines)


# ----------------------------------------------------------------------------- E20
def verified_events(events: list[dict]) -> list[dict]:
    answers = json.loads((ANNOTATION / "expert_review" / "expert_answers.json").read_text(encoding="utf-8"))
    corr = json.loads((ANNOTATION / "expert_review" / "corrections.json").read_text(encoding="utf-8"))
    disputed = {e["event_id"] for e in corr["edits"] if e.get("conflict")}
    ok = {a["event_id"] for a in answers if a.get("q3") in ("Yes", "No")} - disputed
    return [e for e in events if e["event_id"] in ok and e["initiator"] and e["section_no"] >= 1]


def rule_levels(test: list[dict], lexicon: dict, lines: list[dict]) -> dict:
    rules = compile_lexicon(lexicon, True)
    pos = {r["uid"]: i for i, r in enumerate(lines)}
    mentions = {}

    def ment(i):
        if i not in mentions:
            mentions[i] = tag_line(lines[i], rules)
        return mentions[i]

    resolved = {r["event_id"]: r for r in read_jsonl(PROCESSED / "events_resolved.jsonl")}
    out = {}
    for level in ("L1", "L2", "L3"):
        hits = defaultdict(Counter)
        for e in test:
            idx = sorted(pos[u] for u in e["evidence"] if u in pos)
            lo, hi = idx[0], idx[-1]
            key = (lines[lo]["epic"], lines[lo]["section_no"])
            start = {"L1": lo, "L2": lo - CONTEXT_L2, "L3": 0}[level]
            left = []
            for i in range(hi, max(-1, start - 1), -1):
                if (lines[i]["epic"], lines[i]["section_no"]) != key:
                    break
                left += [m["entity"] for m in reversed(ment(i))]
            png = verb_png(lines[hi]["text"])
            recency = left[0] if left else None
            fitting = [c for c in left if compatible(png, lexicon.get(c))]
            agree = fitting[0] if fitting else recency
            pool = set().union(*(expand_list(c, lexicon) for c in left)) if left else set()
            split = "explicit" if resolved.get(e["event_id"], {}).get("explicit_in_span") else "implicit"
            for name, pred in (("recency", recency), ("recency+PNG", agree)):
                for b in ("all", split):
                    hits[f"{name}:{b}"]["n"] += 1
                    hits[f"{name}:{b}"]["ok"] += correct(pred, e["initiator"], lexicon)
            for b in ("all", split):
                hits[f"oracle:{b}"]["n"] += 1
                hits[f"oracle:{b}"]["ok"] += bool(set(expand_list(e["initiator"], lexicon)) & pool)
        out[level] = {k: round(v["ok"] / v["n"], 3) for k, v in hits.items()} | {
            "n": hits["recency:all"]["n"]}
    return out


def actor_prompt(items: list[tuple], entities: str) -> str:
    blocks = []
    for e, ctx in items:
        blocks.append(f"EVENT {e['event_id']}\nAction (Tamil predicate): {e['action']}\n"
                      f"Action type: {e['action_class']} ({CLASS_HELP.get(e['action_class'], '')})\n"
                      f"Evidence lines are marked >>.\n{ctx}")
    return ("Identify the INITIATOR of each event: the character or group who performs the action. "
            "The subject may be named, given by an epithet or pronoun, or shown only by the verb ending, "
            "so use the context.\nChoose each answer from this entity list (use the id before the colon). "
            "If no entity fits, answer \"NONE\".\n\nENTITIES\n" + entities + "\n\n" + "\n\n".join(blocks) +
            "\n\nReturn a JSON object mapping each event id to the chosen entity id, e.g. "
            "{\"SIL-01-E003\": \"kannaki\"}.")


def llm_levels(test, lexicon, lines, events, model, with_lexicon, levels=("L1", "L2", "L3")) -> tuple:
    pos = {r["uid"]: i for i, r in enumerate(lines)}
    resolved = {r["event_id"]: r for r in read_jsonl(PROCESSED / "events_resolved.jsonl")}
    canto_lines = defaultdict(list)
    for r in lines:
        if r["section_no"]:
            canto_lines[(r["epic"], r["section_no"])].append(r)
    ent = {ep: entity_list(lexicon, ep, events, with_lexicon, E20_E21_LABELS) for ep in EPICS}
    jobs = []
    for level in levels:
        for ep in EPICS:
            E = [e for e in test if e["epic"] == ep]
            if level in ("L1", "L2"):
                items = []
                for e in E:
                    idx = sorted(pos[u] for u in e["evidence"] if u in pos)
                    lo, hi = idx[0], idx[-1]
                    if level == "L2":
                        lo, hi = max(0, lo - CONTEXT_L2), min(len(lines) - 1, hi + CONTEXT_L2)
                    ctx = [r for r in lines[lo:hi + 1] if r["epic"] == e["epic"] and r["section_no"] == e["section_no"]]
                    items.append((e, numbered(ctx, set(e["evidence"]))))
                for i in range(0, len(items), 12):
                    jobs.append((level, ep, items[i:i + 12], None))
            else:
                by_canto = defaultdict(list)
                for e in E:
                    by_canto[e["section_no"]].append(e)
                for sec, es in sorted(by_canto.items()):
                    canto = numbered(canto_lines[(ep, sec)], {u for e in es for u in e["evidence"]})
                    jobs.append((level, ep, [(e, "(see the canto text above)") for e in es], canto))

    def run(job):
        level, ep, items, canto = job
        prompt = actor_prompt(items, ent[ep])
        if canto:
            prompt = f"CANTO TEXT\n{canto}\n\n" + prompt
        rec = call(model, prompt, f"E20{'lex' if with_lexicon else ''}{level}")
        return job, rec, parse_json(rec["result"]) or {}

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(run, jobs))
    hits = defaultdict(Counter)
    records = []
    for (level, _ep, items, _), rec, ans in results:
        records.append(rec)
        for e, _ in items:
            pred = ans.get(e["event_id"]) if isinstance(ans, dict) else None
            pred = None if pred in (None, "NONE") else pred
            split = "explicit" if resolved.get(e["event_id"], {}).get("explicit_in_span") else "implicit"
            for b in ("all", split):
                hits[(level, b)]["n"] += 1
                hits[(level, b)]["ok"] += correct(pred, e["initiator"], lexicon)
    acc = {level: {b: round(hits[(level, b)]["ok"] / hits[(level, b)]["n"], 3)
                   for b in ("all", "explicit", "implicit") if hits[(level, b)]["n"]} for level in levels}
    return acc, cost_summary(records)


# ----------------------------------------------------------------------------- E21
def sample_passages(lines: list[dict], events: list[dict]) -> list[list[dict]]:
    rng = random.Random(SEED)
    verse = [r for r in lines if r["section_no"] and r["block_type"] in ("VERSE", "PROSE")]
    by_canto = defaultdict(list)
    for r in verse:
        by_canto[(r["epic"], r["section_no"])].append(r)
    chosen = []
    for ep in EPICS:
        windows = []
        for (e, _sec), rows in by_canto.items():
            if e != ep:
                continue
            for i in range(0, len(rows) - PASSAGE_LINES + 1, PASSAGE_LINES):
                w = rows[i:i + PASSAGE_LINES]
                density = sum(1 for ev in events if sum(u in {r["uid"] for r in w} for u in ev["evidence"])
                              * 2 >= len(ev["evidence"]))
                windows.append((density, w))
        windows.sort(key=lambda t: t[0])
        zero = [w for d, w in windows if d == 0]
        rest = [(d, w) for d, w in windows if d > 0]
        third = len(rest) // 3
        strata = [rest[:third], rest[third:2 * third], rest[2 * third:]]
        pick = rng.sample(zero, min(3, len(zero)))
        for k, s in zip((6, 6, 5), strata, strict=True):
            pick += [w for _, w in rng.sample(s, k)]
        chosen += pick
    return chosen


def extraction_prompt(passage: list[dict], entities: str) -> str:
    classes = "\n".join(f"{c}: {h}" for c, h in CLASS_HELP.items())
    statuses = "\n".join(f"{s}: {h}" for s, h in STATUS_HELP.items())
    return ("List every event in this passage that involves a character's action, speech, perception or "
            "experience, as the dataset does: one record per distinct event. Use these action types:\n"
            f"{classes}\n\nNarrative status (choose one):\n{statuses}\n\n"
            "Participants are entity ids from the list below (initiator = who acts; target = who or what is "
            "acted upon; beneficiary = who gains). Use null when a role is absent, and \"NEW:<name>\" if the "
            "participant is not in the list. Set polarity to \"negated\" if the text says the act did not happen.\n\n"
            f"ENTITIES\n{entities}\n\nPASSAGE\n{numbered(passage)}\n\n"
            "Return a JSON array; each item: {\"action_class\": ..., \"initiator\": ..., \"target\": ..., "
            "\"beneficiary\": ..., \"narrative_status\": ..., \"polarity\": \"positive\"|\"negated\", "
            "\"evidence\": [line ids]}. Return [] if the passage has no events.")


def category(cls: str | None) -> str:
    return CLASS_VALENCE.get(cls or "", "NONE")


def align(preds: list[dict], gold: list[dict], boundary: list[dict], uid_pos: dict, lexicon: dict) -> dict:
    def span(ev):
        ps = [uid_pos[u] for u in ev.get("evidence") or [] if u in uid_pos]
        return (min(ps), max(ps)) if ps else None

    def near(a, b):
        return a and b and a[0] <= b[1] + 1 and b[0] <= a[1] + 1

    pairs = []
    for i, p in enumerate(preds):
        sp = span(p)
        for j, g in enumerate(gold):
            if not near(sp, span(g)):
                continue
            cat_ok = category(p.get("action_class")) == category(g["action_class"])
            if not cat_ok:
                continue
            score = 3 * (p.get("action_class") == g["action_class"]) + correct(
                p.get("initiator"), g["initiator"], lexicon) + 0.1
            pairs.append((score, i, j))
    pairs.sort(reverse=True)
    used_p, used_g, matches = set(), set(), []
    for _s, i, j in pairs:
        if i not in used_p and j not in used_g:
            used_p.add(i)
            used_g.add(j)
            matches.append((i, j))
    # predictions overlapping only boundary events are neither right nor wrong
    ignored = set()
    for i, p in enumerate(preds):
        if i in used_p:
            continue
        sp = span(p)
        if any(near(sp, span(b)) and category(p.get("action_class")) == category(b["action_class"])
               for b in boundary):
            ignored.add(i)
    unmatched = [i for i in range(len(preds)) if i not in used_p and i not in ignored]
    return {"matches": matches, "unmatched_pred": unmatched,
            "unmatched_gold": [j for j in range(len(gold)) if j not in used_g]}


def score_extraction(outputs: list[tuple], lexicon: dict, uid_pos: dict, resolved: dict) -> dict:
    tot = Counter()
    by = defaultdict(Counter)
    fields = Counter()
    omissions = defaultdict(Counter)
    gold_moral = defaultdict(Counter)
    for passage, gold, boundary, preds in outputs:
        ep = passage[0]["epic"]
        preds = [p for p in preds if isinstance(p, dict)]
        a = align(preds, gold, boundary, uid_pos, lexicon)
        tot["pred"] += len(a["matches"]) + len(a["unmatched_pred"])
        tot["gold"] += len(gold)
        tot["relaxed_tp"] += len(a["matches"])
        for i, j in a["matches"]:
            p, g = preds[i], gold[j]
            same_init = correct(p.get("initiator"), g["initiator"], lexicon)
            strict = (p.get("action_class") == g["action_class"] and same_init
                      and is_enacted(dict(narrative_status=p.get("narrative_status") or "", polarity=p.get("polarity")))
                      == is_enacted(g))
            tot["strict_tp"] += strict
            fields["n"] += 1
            fields["action_type"] += p.get("action_class") == g["action_class"]
            fields["initiator"] += correct(p.get("initiator"), g["initiator"], lexicon) if g["initiator"] else 1
            g_rec = g["target"] or g["beneficiary"]
            p_rec = p.get("target") or p.get("beneficiary")
            fields["target_or_beneficiary"] += correct(p_rec, g_rec, lexicon) if g_rec else (p_rec is None)
            fields["status"] += p.get("narrative_status") == g["narrative_status"]
            fields["enacted_vs_discussed"] += is_enacted(
                dict(narrative_status=p.get("narrative_status") or "", polarity=p.get("polarity"))) == is_enacted(g)
            fields["exact_record"] += strict and p.get("narrative_status") == g["narrative_status"]
        matched_gold = {j for _, j in a["matches"]}
        for j, g in enumerate(gold):
            hit = j in matched_gold
            keys = [f"epic:{ep}", f"status:{g['narrative_status']}", f"category:{category(g['action_class'])}",
                    "initiator:" + ("explicit" if resolved.get(g["event_id"], {}).get("explicit_in_span")
                                    else "implicit")]
            for k in keys:
                by[k]["n"] += 1
                by[k]["hit"] += hit
            if category(g["action_class"]) != "NONE":
                gold_moral[ep][category(g["action_class"])] += 1
        for i in a["unmatched_pred"]:
            c = category(preds[i].get("action_class"))
            omissions[ep][c] += 1
        by[f"epic:{ep}"]["pred"] += len(a["matches"]) + len(a["unmatched_pred"])
        by[f"epic:{ep}"]["tp"] += len(a["matches"])

    def prf(tp, pred, gold):
        p = tp / pred if pred else 0
        r = tp / gold if gold else 0
        return {"P": round(p, 3), "R": round(r, 3), "F1": round(2 * p * r / (p + r), 3) if p + r else 0}

    res = {"relaxed": prf(tot["relaxed_tp"], tot["pred"], tot["gold"]),
           "strict": prf(tot["strict_tp"], tot["pred"], tot["gold"]),
           "n_pred": tot["pred"], "n_gold": tot["gold"],
           "field_accuracy_on_relaxed_matches": {k: round(v / fields["n"], 3) for k, v in fields.items() if k != "n"}
           | {"n": fields["n"]},
           "recall_by": {k: {"recall": round(v["hit"] / v["n"], 3), "n": v["n"]} for k, v in sorted(by.items())},
           "precision_by_epic": {k: round(v["tp"] / v["pred"], 3) for k, v in by.items() if v.get("pred")},
           "unmatched_predictions_by_category": {ep: dict(c) for ep, c in omissions.items()},
           "gold_moral_in_sample": {ep: dict(c) for ep, c in gold_moral.items()}}
    return res


def rule_extraction(passages, gold_sets, uid_pos, lexicon) -> dict:
    rule = list(read_jsonl(PROCESSED / "events_rule.jsonl"))
    by_uid = defaultdict(list)
    for r in rule:
        by_uid[r["uid"]].append(r)
    outs = []
    for passage, (gold, boundary) in zip(passages, gold_sets, strict=True):
        preds = [{"action_class": r["action_class"], "evidence": [r["uid"]], "initiator": None,
                  "narrative_status": "NARRATED_EVENT"} for row in passage for r in by_uid.get(row["uid"], [])]
        outs.append((passage, gold, boundary, preds))
    return outs


def e21(lexicon, lines, events) -> dict:
    uid_pos = {r["uid"]: i for i, r in enumerate(lines)}
    resolved = {r["event_id"]: r for r in read_jsonl(PROCESSED / "events_resolved.jsonl")}
    passages = sample_passages(lines, events)
    gold_sets = []
    for w in passages:
        ids = {r["uid"] for r in w}
        inside = [e for e in events if sum(u in ids for u in e["evidence"]) * 2 >= len(e["evidence"])]
        border = [e for e in events if e not in inside and any(u in ids for u in e["evidence"])]
        gold_sets.append((inside, border))
    res = {"passages": [{"epic": w[0]["epic"], "first": w[0]["uid"], "last": w[-1]["uid"], "gold_events": len(g)}
                        for w, (g, _) in zip(passages, gold_sets, strict=True)]}
    res["rule_cue_lexicon"] = score_extraction(rule_extraction(passages, gold_sets, uid_pos, lexicon),
                                               lexicon, uid_pos, resolved)
    for model, with_lex in (("sonnet", True),):
        ent = {ep: entity_list(lexicon, ep, events, with_lex, E20_E21_LABELS) for ep in EPICS}

        def run(i, m=model, lx=with_lex, ent=ent):
            w = passages[i]
            rec = call(m, extraction_prompt(w, ent[w[0]["epic"]]), f"E21{'lex' if lx else ''}")
            out = parse_json(rec["result"])
            return rec, out if isinstance(out, list) else []

        with ThreadPoolExecutor(max_workers=4) as pool:
            got = list(pool.map(run, range(len(passages))))
        outs = [(w, g, b, preds) for w, (g, b), (_, preds) in zip(passages, gold_sets, got, strict=True)]
        name = f"{model}{'+lexicon' if with_lex else ''}"
        res[name] = score_extraction(outs, lexicon, uid_pos, resolved) | {"cost": cost_summary([r for r, _ in got])}
    # candidate-omission rates from the strongest condition, used by E16
    best = res["sonnet+lexicon"]
    rates = {}
    for ep in EPICS:
        gm = best["gold_moral_in_sample"].get(ep, {})
        um = best["unmatched_predictions_by_category"].get(ep, {})
        rates[ep] = {c: round(um.get(c, 0) / gm[c], 3) if gm.get(c) else 0.0
                     for c in ("CARE", "HARM", "JUSTICE", "REFORM")}
    res["candidate_omission_rate_by_category"] = rates
    return res


def main():
    lexicon = load_lexicon()
    lines = load_lines()
    events = [e for e in load_curated() if e["section_no"] >= 1]
    test = verified_events(events)
    r20 = {"n_test_events": len(test), "rules": rule_levels(test, lexicon, lines)}
    for model, with_lex, levels in (("sonnet", False, ("L1", "L2", "L3")), ("sonnet", True, ("L1",))):
        acc, cost = llm_levels(test, lexicon, lines, events, model, with_lex, levels)
        r20[f"{model}{'+lexicon' if with_lex else ''}"] = {"accuracy": acc, "cost": cost}
        print(model, with_lex, acc, cost)
    write_json(RESULTS / "extraction" / "llm_initiator_by_context.json", r20)
    print("rules", r20["rules"])
    r21 = e21(lexicon, lines, events)
    write_json(RESULTS / "extraction" / "llm_event_extraction.json", r21)
    for k, v in r21.items():
        if isinstance(v, dict) and "relaxed" in v:
            print(k, v["relaxed"], v["strict"], v["field_accuracy_on_relaxed_matches"], v.get("cost"))
    print(r21["candidate_omission_rate_by_category"])


if __name__ == "__main__":
    main()
