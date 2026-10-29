"""E2 transformer condition: run a token classifier on the NER pilot and score it.

Generic PER/LOC/ORG spans are linked to lexicon ids by matching the lexicon's name and
epithet patterns; a span that cannot be linked counts as a false positive.

    pip install torch transformers
    PYTHONPATH=src python scripts/ner_transformer.py --model ai4bharat/IndicNER

Writes results/extraction/entity_recognition_transformer_<model>.json.
"""
import argparse
import re

from kappiyagraph.data import read_jsonl, write_json
from kappiyagraph.ner import WORD_START, bootstrap, load_lexicon, prf, score
from kappiyagraph.paths import ANNOTATION, RESULTS


def link(surface, lexicon):
    for eid, entry in lexicon.items():
        patterns = entry.get("names", []) + [e["pattern"] for e in entry.get("epithets", [])]
        if any(re.match(WORD_START + p, surface) for p in patterns):
            return eid
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="ai4bharat/IndicNER")
    args = parser.parse_args()

    from transformers import pipeline

    tagger = pipeline("token-classification", model=args.model, aggregation_strategy="simple")
    lexicon = load_lexicon()
    rows = list(read_jsonl(ANNOTATION / "reference_pilot.jsonl"))
    ref = {r["uid"]: {m["entity"] for m in r["mentions"]} for r in rows}

    pred, raw = {}, []
    for r in rows:
        ids = set()
        for span in tagger(r["text"]):
            eid = link(span["word"], lexicon) or f"UNLINKED:{span['word']}"
            ids.add(eid)
            raw.append({"uid": r["uid"], "span": span["word"], "label": span["entity_group"], "linked": eid})
        pred[r["uid"]] = ids

    tp, fp, fn = score(ref, pred)
    p, r_, f = prf(tp, fp, fn)
    out = {"model": args.model, "tp": tp, "fp": fp, "fn": fn, "precision": p, "recall": r_, "f1": f,
           **bootstrap(ref, pred), "raw": raw}
    write_json(RESULTS / "extraction" / f"entity_recognition_transformer_{args.model.replace('/', '_')}.json", out)
    print({k: v for k, v in out.items() if k != "raw"})


if __name__ == "__main__":
    main()
