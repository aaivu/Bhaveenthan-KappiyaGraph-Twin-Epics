"""E22: controls for initiator resolution (Table 4 of the paper).

On the resolution set (the 141 reviewed records whose initiator the expert confirmed or
corrected, without an unresolved disagreement) this module adds

  * L0, a run without any Tamil lines: the model sees the epic, the canto number, the
    action (its Tamil predicate and type) and the entity list, so any accuracy here comes
    from what it already knows about the story;
  * two knowledge-free baselines: the canto's most frequent initiator among the *other*
    records of that canto, and the canto protagonist (most-mentioned lexicon entity);
  * three prompt wordings (P1 is the wording of E20) x three independent runs at L0, L1 and
    L2, and three runs of P1 at L3, all with 24 records per call (L3: two cantos per call);
  * McNemar's exact test for L1 against L2, on the per-record majority vote over the nine
    runs and on each of the nine paired runs.

Calls go through the Claude Code command line (model claude-sonnet-5-5, no tools, no session
memory, default sampling settings, which the command line does not expose). Responses are
cached under results/llm_cache/ with the prompt id and run number in the key.

Writes results/extraction/llm_initiator_controls.json.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from .coref import correct
from .data import load_curated, load_lines, read_jsonl, write_json
from .llm_baselines import (
    CACHE,
    CLASS_HELP,
    MODELS,
    SYSTEM,
    cost_summary,
    entity_list,
    numbered,
    parse_json,
    verified_events,
)
from .ner import compile_lexicon, load_lexicon, tag_line
from .paths import PROCESSED, RESULTS

BATCH, CONTEXT_L2 = 24, 20
MODEL = "sonnet"

PROMPTS = {
    "P1": (
        "Identify the INITIATOR of each event: the character or group who performs the action. The subject may "
        "be named, given by an epithet or pronoun, or shown only by the verb ending, so use the context."
    ),
    "P2": (
        "For every event below, say who carries out the action described. In this verse the doer is often not "
        "named: it may be an epithet, a pronoun, or only the person-number-gender ending of the verb."
    ),
    "P3": (
        "Each event below is an action taken from the epic. Decide which character or group is its agent (the "
        "one who acts, not the one acted upon). Look at the verb ending and at who is being spoken of."
    ),
}
TAIL = (
    "Choose each answer from this entity list (use the id before the colon). If no entity fits, answer "
    '"NONE".\n\nENTITIES\n{entities}\n\n{blocks}\n\nReturn a JSON object mapping each event id to the chosen '
    'entity id, e.g. {{"SIL-01-E003": "kannaki"}}.'
)


def call(prompt: str, tag: str, run: int) -> dict:
    CACHE.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(f"{MODEL}\n{SYSTEM}\n{prompt}\nrun={run}".encode()).hexdigest()[:24]
    path = CACHE / f"{tag}_r{run}_{MODEL}_{key}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    for attempt in range(3):
        t0 = time.time()
        proc = subprocess.run(
            [
                "claude",
                "-p",
                prompt,
                "--model",
                MODELS[MODEL],
                "--system-prompt",
                SYSTEM,
                "--tools",
                "",
                "--strict-mcp-config",
                "--no-session-persistence",
                "--output-format",
                "json",
            ],
            capture_output=True,
            text=True,
            timeout=900,
            cwd="/tmp",
        )
        try:
            out = json.loads(proc.stdout)
        except json.JSONDecodeError:
            time.sleep(5 * (attempt + 1))
            continue
        res = out.get("result", "")
        if re.search(r"hit your (session|usage) limit|usage limit|rate limit", res, re.I) and len(res) < 200:
            raise RuntimeError(f"model quota reached: {res}")
        rec = {
            "result": res,
            "cost_usd": out.get("total_cost_usd"),
            "seconds": round(time.time() - t0, 1),
            "usage": out.get("usage", {}),
            "model": MODELS[MODEL],
            "date": date.today().isoformat(),
        }
        if res:
            path.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
            return rec
        time.sleep(5 * (attempt + 1))
    return {"result": "", "cost_usd": 0, "seconds": 0, "usage": {}, "model": MODELS[MODEL], "failed": True}


def event_block(e, ctx: str | None) -> str:
    head = (
        f"EVENT {e['event_id']} (epic: {e['epic']}, canto {e['section_no']})\n"
        f"Action (Tamil predicate): {e['action']}\nAction type: {e['action_class']} "
        f"({CLASS_HELP.get(e['action_class'], '')})"
    )
    return head if ctx is None else head + f"\nEvidence lines are marked >>.\n{ctx}"


def jobs_for(level, test, lines, pos, canto_lines, ent, pid):
    jobs = []
    for ep in sorted({e["epic"] for e in test}):
        E = [e for e in test if e["epic"] == ep]
        if level == "L3":
            secs = sorted({e["section_no"] for e in E})
            for i in range(0, len(secs), 2):
                group = secs[i : i + 2]
                es = [e for e in E if e["section_no"] in group]
                texts = "\n\n".join(
                    f"CANTO {s}\n" + numbered(canto_lines[(ep, s)], {u for e in es for u in e["evidence"]})
                    for s in group
                )
                blocks = "\n\n".join(event_block(e, "(see the canto text above)") for e in es)
                jobs.append(
                    (es, f"CANTO TEXT\n{texts}\n\n{PROMPTS[pid]}\n" + TAIL.format(entities=ent[ep], blocks=blocks))
                )
            continue
        for i in range(0, len(E), BATCH):
            es = E[i : i + BATCH]
            blocks = []
            for e in es:
                if level == "L0":
                    blocks.append(event_block(e, None))
                    continue
                idx = sorted(pos[u] for u in e["evidence"] if u in pos)
                lo, hi = idx[0], idx[-1]
                if level == "L2":
                    lo, hi = max(0, lo - CONTEXT_L2), min(len(lines) - 1, hi + CONTEXT_L2)
                ctx = [r for r in lines[lo : hi + 1] if r["epic"] == e["epic"] and r["section_no"] == e["section_no"]]
                blocks.append(event_block(e, numbered(ctx, set(e["evidence"]))))
            jobs.append((es, f"{PROMPTS[pid]}\n" + TAIL.format(entities=ent[ep], blocks="\n\n".join(blocks))))
    return jobs


def mcnemar(a: list[bool], b: list[bool]) -> dict:
    """Exact two-sided McNemar test on paired correctness vectors."""
    n01 = sum(x and not y for x, y in zip(a, b, strict=True))
    n10 = sum(y and not x for x, y in zip(a, b, strict=True))
    n = n01 + n10
    k = min(n01, n10)
    p = min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2**n) if n else 1.0
    return {"only_first_correct": n01, "only_second_correct": n10, "p": round(p, 4)}


def baselines(test, events, lexicon, lines):
    """Knowledge-free baselines: most frequent initiator of the other records in the canto; canto protagonist."""
    by_canto = defaultdict(list)
    for e in events:
        if e["initiator"]:
            by_canto[(e["epic"], e["section_no"])].append(e)
    rules = compile_lexicon(lexicon, True)
    mention = defaultdict(Counter)
    for r in lines:
        if r["section_no"]:
            for m in tag_line(r, rules):
                mention[(r["epic"], r["section_no"])][m["entity"]] += 1
    out = Counter()
    for e in test:
        others = Counter(
            x["initiator"] for x in by_canto[(e["epic"], e["section_no"])] if x["event_id"] != e["event_id"]
        )
        freq = others.most_common(1)[0][0] if others else None
        prot = mention[(e["epic"], e["section_no"])].most_common(1)
        prot = prot[0][0] if prot else None
        out["canto_most_frequent_initiator"] += correct(freq, e["initiator"], lexicon)
        out["canto_protagonist"] += correct(prot, e["initiator"], lexicon)
    return {k: round(v / len(test), 3) for k, v in out.items()}


def main():
    lexicon = load_lexicon()
    lines = load_lines()
    events = [e for e in load_curated() if e["section_no"] >= 1]
    test = verified_events(events)
    resolved = {r["event_id"]: r for r in read_jsonl(PROCESSED / "events_resolved.jsonl")}
    implicit = {e["event_id"] for e in test if not resolved.get(e["event_id"], {}).get("explicit_in_span")}
    pos = {r["uid"]: i for i, r in enumerate(lines)}
    canto_lines = defaultdict(list)
    for r in lines:
        if r["section_no"]:
            canto_lines[(r["epic"], r["section_no"])].append(r)
    ent = {ep: entity_list(lexicon, ep, events, False) for ep in ("silappatikaram", "manimekalai")}

    plan = [(lv, pid, run) for lv in ("L0", "L1", "L2") for pid in PROMPTS for run in (1, 2, 3)]
    plan += [("L3", "P1", run) for run in (1, 2, 3)]
    calls = []
    for lv, pid, run in plan:
        for es, prompt in jobs_for(lv, test, lines, pos, canto_lines, ent, pid):
            calls.append((lv, pid, run, es, prompt))

    def go(c):
        lv, pid, run, es, prompt = c
        rec = call(prompt, f"E22{lv}{pid}", run)
        return c, rec, parse_json(rec["result"]) or {}

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(go, calls))
    correct_by = defaultdict(dict)  # (level, prompt, run) -> event_id -> bool
    records = defaultdict(list)
    for (lv, pid, run, es, _), rec, ans in results:
        records[lv].append(rec)
        for e in es:
            pred = ans.get(e["event_id"]) if isinstance(ans, dict) else None
            pred = None if pred in (None, "NONE") else pred
            correct_by[(lv, pid, run)][e["event_id"]] = correct(pred, e["initiator"], lexicon)
    ids = [e["event_id"] for e in test]

    def acc(d, subset=None):
        keys = [i for i in ids if subset is None or i in subset]
        return sum(d[i] for i in keys) / len(keys)

    summary = {}
    for lv in ("L0", "L1", "L2", "L3"):
        runs = [k for k in correct_by if k[0] == lv]
        vals = [acc(correct_by[k]) for k in runs]
        imp = [acc(correct_by[k], implicit) for k in runs]
        per_prompt = {
            pid: round(
                sum(acc(correct_by[k]) for k in runs if k[1] == pid) / max(1, sum(1 for k in runs if k[1] == pid)), 3
            )
            for pid in PROMPTS
            if any(k[1] == pid for k in runs)
        }
        mean = sum(vals) / len(vals)
        sd = (sum((v - mean) ** 2 for v in vals) / (len(vals) - 1)) ** 0.5 if len(vals) > 1 else 0.0
        mi = sum(imp) / len(imp)
        sdi = (sum((v - mi) ** 2 for v in imp) / (len(imp) - 1)) ** 0.5 if len(imp) > 1 else 0.0
        summary[lv] = {
            "runs": len(runs),
            "mean": round(mean, 3),
            "sd": round(sd, 3),
            "min": round(min(vals), 3),
            "max": round(max(vals), 3),
            "implicit_mean": round(mi, 3),
            "implicit_sd": round(sdi, 3),
            "by_prompt": per_prompt,
            "cost": cost_summary(records[lv]),
        }

    def majority(lv):
        runs = [k for k in correct_by if k[0] == lv]
        return [sum(correct_by[k][i] for k in runs) * 2 > len(runs) for i in ids]

    paired = []
    for pid in PROMPTS:
        for run in (1, 2, 3):
            a = [correct_by[("L1", pid, run)][i] for i in ids]
            b = [correct_by[("L2", pid, run)][i] for i in ids]
            paired.append(mcnemar(a, b)["p"])
    res = {
        "n_resolution_set": len(test),
        "n_implicit": len(implicit),
        "model": MODELS[MODEL],
        "batch_size": BATCH,
        "context_l2_lines": CONTEXT_L2,
        "prompts": PROMPTS,
        "prompt_tail": TAIL,
        "system_prompt": SYSTEM,
        "sampling": "default settings of the Claude Code command line (temperature not exposed)",
        "levels": summary,
        "baselines": baselines(test, events, lexicon, lines),
        "mcnemar_L1_vs_L2_majority_vote": mcnemar(majority("L1"), majority("L2")),
        "mcnemar_L1_vs_L2_paired_runs_p": sorted(paired),
        "mcnemar_L0_vs_L1_majority_vote": mcnemar(majority("L0"), majority("L1")),
        "dates": sorted({r.get("date", "cached") for rs in records.values() for r in rs}),
        "total_cost": cost_summary([r for rs in records.values() for r in rs]),
    }
    write_json(RESULTS / "extraction" / "llm_initiator_controls.json", res)
    print(
        json.dumps(
            {k: v for k, v in res.items() if k not in ("prompts", "prompt_tail", "system_prompt")},
            ensure_ascii=False,
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
