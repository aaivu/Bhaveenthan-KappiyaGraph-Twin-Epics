"""E2: entity recognition and linking.

Conditions:
  lexical-names   proper-name patterns from lexicon/entities.json
  lexical-full    names plus canto-scoped epithets
  transformer     scripts/ner_transformer.py (needs model-hub access)
  llm             scripts/ner_llm.py (score only against a human-adjudicated reference)

Scoring is entity-level per line: a predicted entity id is a true positive if the
reference lists it for that line. 95% intervals come from a line bootstrap.

Also tags the whole corpus (data/processed/mentions_lexical.jsonl) and measures how
often a curated event's initiator is named in the event's own lines.
"""
from __future__ import annotations

import json
import random
import re
from collections import Counter

from .data import load_curated, load_lines, read_jsonl, write_json, write_jsonl
from .paths import ANNOTATION, LEXICON, PROCESSED, RESULTS

WORD_START = r"(?<![஀-௿])"
TAGGED_BLOCKS = ("VERSE", "PROSE", "POST_VENBA", "PREFACE", "EPILOGUE")


def load_lexicon() -> dict:
    return json.loads((LEXICON / "entities.json").read_text(encoding="utf-8"))


def compile_lexicon(lexicon: dict, use_epithets: bool = True) -> list[tuple]:
    rules = []
    for eid, entry in lexicon.items():
        for pattern in entry.get("names", []):
            rules.append((eid, "NAME", re.compile(WORD_START + pattern), None))
        if use_epithets:
            for ep in entry.get("epithets", []):
                rules.append((eid, "EPITHET", re.compile(WORD_START + ep["pattern"]), ep.get("scope")))
    return rules


def in_scope(scope: dict | None, line: dict) -> bool:
    if not scope:
        return True
    if scope.get("epic") and scope["epic"] != line["epic"]:
        return False
    lo, hi = scope.get("sections", [0, 30])
    sec = line.get("section_no")
    return sec is not None and lo <= sec <= hi


def tag_line(line: dict, rules: list[tuple]) -> list[dict]:
    """Non-overlapping mentions in a line; longer matches win, then names over epithets."""
    candidates = []
    for eid, kind, rx, scope in rules:
        if in_scope(scope, line):
            candidates += [(m.start(), m.end(), eid, kind) for m in rx.finditer(line["text"])]
    candidates.sort(key=lambda c: (c[0] - c[1], c[3] != "NAME", c[0]))
    taken, mentions = [], []
    for start, end, eid, kind in candidates:
        if any(start < b and end > a for a, b in taken):
            continue
        taken.append((start, end))
        mentions.append({"start": start, "end": end, "surface": line["text"][start:end],
                         "entity": eid, "kind": kind})
    return sorted(mentions, key=lambda m: m["start"])


def prf(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def counts(ref: dict, pred: dict, uids=None) -> tuple[int, int, int]:
    tp = fp = fn = 0
    for u in uids if uids is not None else ref:
        gold, sys_ = ref[u], pred.get(u, set())
        tp += len(gold & sys_)
        fp += len(sys_ - gold)
        fn += len(gold - sys_)
    return tp, fp, fn


def score(ref: dict, pred: dict) -> tuple[int, int, int]:
    return counts(ref, pred)


def bootstrap(ref: dict, pred: dict, n: int = 2000, seed: int = 7) -> dict:
    uids = list(ref)
    rng = random.Random(seed)
    ps, rs, fs = [], [], []
    for _ in range(n):
        p, r, f = prf(*counts(ref, pred, [rng.choice(uids) for _ in uids]))
        ps.append(p)
        rs.append(r)
        fs.append(f)

    def ci(xs):
        xs = sorted(xs)
        return [round(xs[int(0.025 * n)], 3), round(xs[int(0.975 * n) - 1], 3)]

    return {"precision_ci95": ci(ps), "recall_ci95": ci(rs), "f1_ci95": ci(fs)}


def evaluate(condition_rules, ref, ref_rows, by_uid) -> dict:
    pred = {u: {m["entity"] for m in tag_line(by_uid[u], condition_rules)} for u in ref}
    tp, fp, fn = score(ref, pred)
    p, r, f = prf(tp, fp, fn)
    errors = [{"uid": u, "type": "FP", "entity": e} for u in ref for e in sorted(pred[u] - ref[u])]
    errors += [{"uid": u, "type": "FN", "entity": e} for u in ref for e in sorted(ref[u] - pred[u])]
    by_kind = {}
    for kind in sorted({m["kind"] for row in ref_rows for m in row["mentions"]}):
        gold = {row["uid"]: {m["entity"] for m in row["mentions"] if m["kind"] == kind} for row in ref_rows}
        n_gold = sum(len(g) for g in gold.values())
        hit = sum(len(gold[u] & pred[u]) for u in gold)
        by_kind[kind] = {"recall": round(hit / n_gold, 3) if n_gold else None, "n": n_gold}
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(p, 3), "recall": round(r, 3),
            "f1": round(f, 3), **bootstrap(ref, pred), "recall_by_kind": by_kind, "errors": errors}


def initiator_explicitness(events, by_uid, rules, lexicon) -> dict:
    """How often the curated initiator is named or epitheted inside its own evidence lines."""
    tally = Counter()
    for ev in events:
        actor = ev["initiator"]
        if not actor:
            tally["no_initiator"] += 1
            continue
        found = {m["entity"]: m["kind"] for u in ev["evidence"] for m in tag_line(by_uid[u], rules)}
        members = set(lexicon.get(actor, {}).get("members") or [])
        if actor in found:
            tally["named_" + found[actor].lower()] += 1
        elif members & set(found):
            tally["named_member"] += 1
        else:
            tally["implicit"] += 1
    total = sum(v for k, v in tally.items() if k != "no_initiator")
    return {**tally, "share_implicit": round(tally["implicit"] / total, 3)}


def main():
    lexicon = load_lexicon()
    lines = load_lines()
    by_uid = {line["uid"]: line for line in lines}
    adjudicated = ANNOTATION / "reference_pilot_adjudicated.jsonl"
    ref_path = adjudicated if adjudicated.exists() else ANNOTATION / "reference_pilot.jsonl"
    all_rows = list(read_jsonl(ref_path))

    def subset(kinds):
        rows = [dict(r, mentions=[m for m in r["mentions"] if m["kind"] in kinds]) for r in all_rows]
        return rows, {r["uid"]: {m["entity"] for m in r["mentions"]} for r in rows}

    strict_rows, strict = subset({"NAME", "EPITHET"})
    broad_rows, broad = subset({"NAME", "EPITHET", "PRONOUN", "ZERO", "GENERIC"})
    names_only, full = compile_lexicon(lexicon, False), compile_lexicon(lexicon, True)
    results = {
        "reference": {
            "file": str(ref_path.relative_to(ANNOTATION.parent)),
            "n_lines": len(all_rows),
            "n_mentions": sum(len(r["mentions"]) for r in all_rows),
            "by_kind": Counter(m["kind"] for row in all_rows for m in row["mentions"]),
            "status": "expert-adjudicated" if ref_path == adjudicated else "drafted",
        },
        "conditions": {
            "lexical-names": evaluate(names_only, strict, strict_rows, by_uid),
            "lexical-full": evaluate(full, strict, strict_rows, by_uid),
            "lexical-full_vs_all_referents": evaluate(full, broad, broad_rows, by_uid),
            "transformer": {"status": "not run", "script": "scripts/ner_transformer.py",
                            "reason": "no access to the Hugging Face hub from the build environment"},
            "llm": {"status": "not run", "script": "scripts/ner_llm.py",
                    "reason": "requires an API key; the adjudicated reference is ready for it"},
        },
        "definitions": {"strict": "names and epithets of specific referents (NAME, EPITHET)",
                        "all_referents": "also pronouns, zero (verb-agreement) referents and generic groups"},
    }

    rules = compile_lexicon(lexicon, True)
    mentions, per_kind = [], Counter()
    for line in lines:
        if line["block_type"] not in TAGGED_BLOCKS:
            continue
        for m in tag_line(line, rules):
            m["uid"] = line["uid"]
            per_kind[(line["epic_code"], m["kind"])] += 1
            mentions.append(m)
    write_jsonl(PROCESSED / "mentions_lexical.jsonl", mentions)
    results["corpus_mentions"] = {f"{a}-{b}": n for (a, b), n in sorted(per_kind.items())}
    results["initiator_explicitness"] = initiator_explicitness(load_curated(), by_uid, rules, lexicon)
    write_json(RESULTS / "extraction" / "entity_recognition.json", results)

    for name in ("lexical-names", "lexical-full", "lexical-full_vs_all_referents"):
        c = results["conditions"][name]
        print(f"{name:14s} P={c['precision']} R={c['recall']} F1={c['f1']} {c['f1_ci95']}")
    print("implicit initiators:", results["initiator_explicitness"]["share_implicit"])


if __name__ == "__main__":
    main()
