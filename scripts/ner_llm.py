"""E2 LLM condition: zero-shot entity tagging of the NER pilot.

Run this only after a human has adjudicated annotation/reference_pilot.jsonl, and use a
model that was not involved in drafting that reference.

    pip install anthropic
    export ANTHROPIC_API_KEY=...
    PYTHONPATH=src python scripts/ner_llm.py --model <model-id>

Writes results/extraction/entity_recognition_llm.json.
"""
import argparse
import json

from kappiyagraph.data import load_lines, read_jsonl, write_json
from kappiyagraph.ner import bootstrap, load_lexicon, prf, score
from kappiyagraph.paths import ANNOTATION, RESULTS

PROMPT = """You are annotating Old Tamil epic verse ({epic}, canto {sec}).
Context lines:
{ctx}
Target line: {text}
List every mention in the TARGET line of a person, deity, group, place or named object.
Choose entity ids only from this list (or "OTHER:<english name>"): {ids}
Answer with JSON only: [{{"surface": "...", "kind": "NAME|EPITHET", "entity": "..."}}]"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    args = parser.parse_args()

    import anthropic

    client = anthropic.Anthropic()
    ids = ", ".join(sorted(load_lexicon()))
    lines = load_lines()
    index = {line["uid"]: i for i, line in enumerate(lines)}
    rows = list(read_jsonl(ANNOTATION / "reference_pilot.jsonl"))
    ref = {r["uid"]: {m["entity"] for m in r["mentions"]} for r in rows}

    pred = {}
    for r in rows:
        i = index[r["uid"]]
        line = lines[i]
        context = "\n".join(x["text"] for x in lines[max(0, i - 2):i + 3])
        prompt = PROMPT.format(epic=line["epic"], sec=line["section_no"], ctx=context, text=line["text"], ids=ids)
        reply = client.messages.create(model=args.model, max_tokens=500,
                                       messages=[{"role": "user", "content": prompt}])
        try:
            mentions = json.loads(reply.content[0].text)
        except (json.JSONDecodeError, IndexError):
            mentions = []
        pred[r["uid"]] = {m.get("entity") for m in mentions if m.get("kind") in ("NAME", "EPITHET")}

    tp, fp, fn = score(ref, pred)
    p, r_, f = prf(tp, fp, fn)
    out = {"model": args.model, "precision": p, "recall": r_, "f1": f, **bootstrap(ref, pred),
           "pred": {u: sorted(map(str, s)) for u, s in pred.items()}}
    write_json(RESULTS / "extraction" / "entity_recognition_llm.json", out)
    print({k: v for k, v in out.items() if k != "pred"})


if __name__ == "__main__":
    main()
