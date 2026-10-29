# KāppiyaGraph

**Separating deed from discourse in the moral events of the Tamil twin epics**

KāppiyaGraph is a record of the moral events in *Cilappatikāram* and *Maṇimēkalai*, the two
earliest Tamil epics. For every event it says who acts, on whom, whether the act really happens in
the story or is only spoken of, and which verse lines show it. This repository has the data, the
code that builds and analyses it, and every figure and result reported in our paper.

[![Code: MIT](https://img.shields.io/badge/code-MIT-blue.svg)](LICENSE)
[![Data: CC BY 4.0](https://img.shields.io/badge/data-CC%20BY%204.0-lightgrey.svg)](https://creativecommons.org/licenses/by/4.0/)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)

> Bhaveenthan Kajanikanth (University of Peradeniya) and Uthayasanker Thayasivam (University of
> Moratuwa). *KāppiyaGraph: Separating Deed from Discourse in the Moral Events of the Tamil Twin
> Epics.* International Tamil Internet Conference (ITIC) 2026.

---

## Contents

1. [Why this project](#1-why-this-project)
2. [What is in the dataset](#2-what-is-in-the-dataset)
3. [How the data was made](#3-how-the-data-was-made)
4. [Main results](#4-main-results)
5. [Repository layout](#5-repository-layout)
6. [Reproducing everything](#6-reproducing-everything)
7. [Where each table and figure comes from](#7-where-each-table-and-figure-comes-from)
8. [Using the data in your own work](#8-using-the-data-in-your-own-work)
9. [Limitations](#9-limitations)
10. [Licences, citation and acknowledgements](#10-licences-citation-and-acknowledgements)

---

## 1. Why this project

In canto 17 of *Maṇimēkalai* the heroine puts food from her bowl into the hand of a starving woman,
and her hunger goes away. Six cantos earlier the same act appears as a teaching:
உண்டி கொடுத்தோர் உயிர் கொடுத்தோரே, *uṇṭi koṭuttōr uyir koṭuttōrē*, "those who give food give
life". Both passages are about feeding, but only the first one *happens* in the story. The second
is only *spoken of*.

Character networks, the usual way of studying who matters in a story, link characters who appear
near each other. They cannot tell the feeding from the sermon, and they cannot say who acted on
whom. Classical Tamil makes this harder still: the person who acts is often not named at all, only
shown by an epithet or the ending of the verb, and much of the moral content of the epics sits in
reported speech, prophecy, teaching and stories of former births.

KāppiyaGraph keeps these apart. Every event record has:

- the **people** involved: initiator, target, beneficiary, addressee and, for reported events, the speaker;
- a **status** that says whether the event is **enacted** (narrated, reported, done in speech,
  or told as a past event) or only **discussed** (taught, prophesied, believed, imagined);
- the **verse lines** that support it, by stable line id, so anyone can check it against the Tamil.

![How a verse line becomes a graph edge](docs/images/pipeline_and_example.png)

*Figure 1 of the paper. (a) How the resource was built and checked. (b) One record: Kaṇṇaki breaks
her anklet before the Pāṇṭiya king (Cilappatikāram 20.82–83).*

## 2. What is in the dataset

| | *Cilappatikāram* | *Maṇimēkalai* | Total |
|---|---:|---:|---:|
| Segmented lines | 5,551 | 4,926 | 10,477 |
| Event records (all sections) | 577 | 603 | 1,180 |
| Records in cantos 1–30 (enacted / discussed) | 553 (484 / 69) | 591 (474 / 117) | 1,144 |
| Moral records (care / harm / justice / reform) | 189 (80 / 56 / 47 / 6) | 184 (89 / 58 / 27 / 10) | 373 |
| Characters in the moral graph | 108 | 96 | |

- **49 action types**, 28 of them moral, in four categories: care, harm, justice and reform.
- **9 narrative statuses**, also split three ways: factuality, narrative layer and presentation.
- **333 entities** in the lexicon, with Tamil names and epithets (some valid only in certain cantos).
- **150 records reviewed** by a Tamil scholar; 149 records are marked as gold.

The main file is [`data/processed/events_curated.jsonl`](data/processed/events_curated.jsonl). One
record looks like this (shortened):

```json
{
  "event_id": "SIL-20-E016",
  "epic": "silappatikaram", "section_no": 20,
  "action_class": "PROVE_TESTIFY", "moral_valence": "JUSTICE",
  "initiator": "kannaki", "target": "pandiyan", "addressee": "pandiyan",
  "narrative_status": "NARRATED_EVENT", "polarity": "positive",
  "evidence": ["SIL-20-0082", "SIL-20-0083"],
  "gloss": "Kannaki breaks the anklet and a gem flies to the king's mouth",
  "method": "llm-curated"
}
```

The line ids in `evidence` point to [`data/processed/lines.jsonl`](data/processed/lines.jsonl),
which has the Tamil text of every line. Every field of every file is described in
[`docs/DATA.md`](docs/DATA.md). The action types and statuses are explained in
[`ontology/ONTOLOGY.md`](ontology/ONTOLOGY.md), and the annotation rules in
[`annotation/GUIDELINES.md`](annotation/GUIDELINES.md).

## 3. How the data was made

```mermaid
flowchart LR
    A["Project Madurai<br/>e-texts<br/>(data/raw)"] --> B["Segmentation<br/>10,477 lines<br/>with stable ids"]
    B --> C["Drafting with an LLM<br/>canto by canto<br/>(annotation/curated)"]
    C --> D["Automatic checks<br/>lines, cantos,<br/>schema, entities"]
    D --> E["Expert review<br/>150 records<br/>(annotation/expert_review)"]
    E --> F["Event records<br/>1,180, 149 gold<br/>(data/processed)"]
    F --> G["Event graph and<br/>character projection"]
    G --> H["Analyses<br/>and figures<br/>(results, figures)"]
```

1. **Texts.** The Unicode e-texts of Project Madurai (releases 0046, 0111 and 0141) are kept
   unchanged in `data/raw/`. Their hashes are recorded in `config/sources.json`.
2. **Segmentation.** `kappiyagraph.segment` splits the HTML into lines, sorts them into twelve block
   types (verse, prose, preface, closing veṇpā and others), repairs split words and detached line
   numbers, and gives every line an id such as `SIL-20-0082`. All printed row ids of *Maṇimēkalai*
   and 827 of 833 printed line numbers of *Cilappatikāram* line up with this segmentation.
3. **Drafting.** The record tables in `annotation/curated/` were drafted canto by canto with
   Claude Opus 5.5 (`claude-opus-5-5`), following the guidelines.
4. **Automatic checks.** `kappiyagraph.curated` checks that every cited line exists in the right
   canto, every participant is a known entity or group, and every record fits the JSON Schema.
5. **Expert review.** A Tamil scholar checked a stratified sample of 150 records against the
   Tamil, using the workbook in `annotation/expert_review/`. She accepted 97–100% of the labels she
   was asked about and corrected 22 records, mostly addressees and speakers. Her corrections are
   applied on every run. Six cases where her note did not match the cited lines are listed in
   Appendix A of the paper and in `corrections.json`.

The review was a check of drafted labels, so the numbers above measure **precision**, not how many
events are missing. Section 9 says more.

## 4. Main results

The full story is in the paper. In short:

**Can the record be trusted?** Where the scholar checked it, mostly yes. Most initiators (82%) are
not named in their own lines. A language model still identifies 79% of them from the canto, where
rules reach 14%. Part of that comes from the model already knowing the story: with no Tamil text at
all it still gets 65% right.

**What does the event graph add?** Only about 14% of co-occurrence links are real event relations,
and they find only 16–21% of the event graph. Being mentioned a lot is not the same as acting.

![Core of each epic's character graph](docs/images/core_networks.png)

*Maṇimēkalai is a one-hub star around its heroine; Cilappatikāram has three hubs.*

**How do the epics differ?** The two epics give about the same share of their enacted action to
care. *Maṇimēkalai* keeps more of its care and justice in teaching, prophecy and belief (20% and
26% of those records are discussed, against 6% in *Cilappatikāram*), and *Cilappatikāram* enacts
more justice (9.1% against 4.2% of enacted records).

![Enacted and discussed moral records, and the differences between the epics](docs/images/enacted_vs_discussed.png)

These differences point the same way under every robustness check we ran, but with 30 cantos per
epic none of them survives correction for multiple tests. We offer them as a reading for scholars
to test, not as a settled result.

![Robustness of the justice and care differences](docs/images/robustness_checks.png)

## 5. Repository layout

```text
Bhaveenthan-KappiyaGraph-Twin-Epics/
├── README.md               this page
├── LICENSE                 MIT for code, CC BY 4.0 for data
├── NOTICE.md               source texts, font, and how the records were made
├── CITATION.cff            how to cite (GitHub shows a "Cite this repository" button)
├── requirements.txt        Python packages
├── pyproject.toml          package settings and lint rules
├── .gitattributes          line endings; keeps the raw e-texts byte-identical
├── run_all.sh              rebuilds every result and figure
│
├── config/
│   └── sources.json        the four Project Madurai e-texts, their URLs and SHA-256 hashes
├── data/
│   ├── raw/                the e-texts, unchanged (HTML)
│   └── processed/          lines, cantos and event records (JSONL / JSON)
├── annotation/
│   ├── GUIDELINES.md       annotation guidelines
│   ├── curated/            drafted record tables, one per canto or pair of cantos (TSV)
│   ├── expert_review/      the scholar's workbook, her answers and how they were applied
│   ├── expert_questions/   62 scholar questions answered from the graph (for later evaluation)
│   └── reference_pilot*.jsonl   the 100-line entity pilot, before and after review
├── lexicon/                entities with names and epithets; Tamil cue stems for actions
├── ontology/               action types, roles and statuses (Markdown, OWL, JSON Schema)
├── src/kappiyagraph/       the Python package (one module per step, see below)
├── scripts/                download check, lexicon build, review workbook, optional NER runs
├── results/
│   ├── corpus/             segmentation checks
│   ├── extraction/         entity, coreference, rule and language-model baselines
│   ├── review/             automatic checks and the scholar's acceptance rates
│   ├── graphs/             graph comparisons, null models, GraphML files
│   ├── comparison/         moral agency, epic differences, robustness and sensitivity checks
│   ├── exploratory_figures/  quick-look figures, not in the paper
│   └── llm_cache/          cached language-model responses (so nothing has to be re-run)
├── figures/                every figure of the paper, as PDF and 600-dpi PNG
├── assets/fonts/           Noto Serif Tamil, for Tamil text inside Figure 1 (OFL)
└── docs/
    ├── DATA.md             data dictionary
    ├── images/             smaller copies of the figures for this page
    └── related_work_matrix.*  comparison with related resources
```

**The Python modules**, in the order `run_all.sh` runs them:

| Module | What it does |
|---|---|
| `segment` | Splits the e-texts into lines with stable ids |
| `curated` | Builds the event records from the tables and applies the expert's corrections |
| `expert` | Scores the expert review (acceptance rates with Wilson intervals) |
| `ner`, `coref`, `events` | Rule baselines: names and epithets, implicit initiators, events and status |
| `graphs` | Event graph against co-occurrence and simple triples |
| `null_models` | Degree-preserving rewiring, triad census, projection choices, equal-size samples |
| `agency`, `temporal`, `style` | Moral agency shares and profiles, canto trajectories, style markers |
| `reconciliation` | Traces every count from records to edges; factorised status |
| `llm_baselines`, `initiator_controls` | Language-model tests of initiator resolution and extraction |
| `epic_differences` | Differences between the epics with intervals, permutation tests and error simulation |
| `sensitivity_checks` | Disputed cases, equivalence test, robustness intervals, the test family, triads |
| `figure_workflow`, `figure_core_networks`, `figure_full_networks`, `figure_results` | The paper figures |
| `plotting` | Shared colours, labels and helpers for the figures |
| `schema`, `paths`, `data`, `stats` | Shared definitions, file locations, readers and statistics |

## 6. Reproducing everything

Everything in `results/` and `figures/` can be rebuilt from `data/raw/`,
`annotation/` and `lexicon/actions.json` with one command. The language-model responses are cached
in `results/llm_cache/`, so **you do not need an API key or any model access**.

### What you need

- Python 3.10 or newer (tested with 3.13)
- About 2 GB of free memory and 20–30 minutes

Pillow needs `libraqm` to draw the Tamil line in Figure 1. The wheels from PyPI include it on
most systems. If the Tamil looks broken, install `libraqm` (`sudo apt install libraqm0` on
Ubuntu, `brew install libraqm` on macOS).

### Steps

```bash
git clone https://github.com/aaivu/Bhaveenthan-KappiyaGraph-Twin-Epics.git
cd Bhaveenthan-KappiyaGraph-Twin-Epics

python3 -m venv .venv
source .venv/bin/activate          # on Windows: .venv\Scripts\activate
pip install -r requirements.txt

python3 scripts/download_texts.py --check   # the four e-texts match the recorded hashes
bash run_all.sh                             # everything
```

On Windows, run `run_all.sh` from Git Bash or WSL. If `python3` is not found there, use `python`
instead, or run the steps inside WSL (Ubuntu), which is the easiest route.

### Running one step

Each step is a module you can run on its own once the earlier steps have run:

```bash
export PYTHONPATH=src
export PYTHONHASHSEED=0   # same as run_all.sh, so network layouts come out identical
python3 -m kappiyagraph.epic_differences     # writes results/comparison/epic_differences.json
python3 -m kappiyagraph.figure_results       # writes the result figures to figures/
```

### Re-running the language models (optional)

To make fresh model calls instead of using the cache, install the
[Claude Code](https://docs.claude.com/en/docs/claude-code/overview) command line, sign in, and
move `results/llm_cache/` out of the way. The prompts, model ids, dates and cost of every run are
stored in `results/extraction/llm_initiator_controls.json` and listed in Appendix B of the paper.
Expect small differences, because the command line does not let you fix the sampling temperature.

## 7. Where each table and figure comes from

| In the paper | File | Made by |
|---|---|---|
| Table 2 (counts from lines to edges) | `results/comparison/count_reconciliation.json` | `reconciliation` |
| Table 3 (expert acceptance rates) | `results/review/expert_agreement.json`, `results/comparison/sensitivity_checks.json` | `expert`, `sensitivity_checks` |
| Table 4 (initiator accuracy) | `results/extraction/llm_initiator_by_context.json`, `llm_initiator_controls.json` | `llm_baselines`, `initiator_controls` |
| Table 5 (agreement with the graph) | `results/extraction/llm_event_extraction.json` | `llm_baselines` |
| Table 6 (agency profiles) | `results/comparison/moral_agency.json`, `factorised_status.json` | `agency`, `reconciliation` |
| Figure 1 | `figures/pipeline_and_example.*` | `figure_workflow` |
| Figure 2 | `figures/core_networks.*` | `figure_core_networks` |
| Figure 3 | `figures/enacted_vs_discussed.*` | `figure_results` |
| Figure 4 | `figures/robustness_checks.*` | `figure_results` |
| Figure 5 | `figures/canto_heatmap.*` | `figure_results` |
| Figure 6 | `figures/initiator_trajectories.*` | `figure_results` |
| Appendix A, C, D | `results/comparison/sensitivity_checks.json` | `sensitivity_checks` |
| Figures E1, E2 | `figures/moral_flows_*.*` | `figure_results` |
| Figure F1 | `figures/full_event_graphs.*` | `figure_full_networks` |

Every number in the paper was read from these files by a script, not typed by hand. The Tamil lines,
romanisation and records of the paper's three case studies are in `results/comparison/case_studies.json`.

## 8. Using the data in your own work

Load the records and lines in Python:

```python
import json

records = [json.loads(line) for line in open("data/processed/events_curated.jsonl", encoding="utf-8")]
lines = {}
for line in open("data/processed/lines.jsonl", encoding="utf-8"):
    row = json.loads(line)
    if row["uid"]:
        lines[row["uid"]] = row["text"]

# every enacted justice event in Cilappatikāram, with its Tamil evidence
enacted = {"NARRATED_EVENT", "REPORTED_EVENT", "SPEECH_ACT", "EMBEDDED_PAST"}
for r in records:
    if (r["epic"] == "silappatikaram" and r["moral_valence"] == "JUSTICE"
            and r["narrative_status"] in enacted and r["polarity"] != "negated"):
        print(r["event_id"], r["initiator"], "->", r["target"], "|", lines[r["evidence"][0]])
```

The graphs are also in GraphML (`results/graphs/event_graph_*.graphml`), which opens in Gephi,
Cytoscape or NetworkX. If you only want the gold records, keep those with
`"method": "human-gold"`.

If you think a record is wrong, please open an issue with the event id and the lines. A change to a
table in `annotation/curated/` followed by `bash run_all.sh` rebuilds every number that depends on it.

## 9. Limitations

- **Missing events are not measured.** The scholar checked records that were already drafted, so we
  know they are precise, but not how many events were missed, or whether more were missed in one
  epic than the other.
- **The check is anchored.** One scholar reviewed drafted labels and a machine-written English
  gloss. Her acceptance rate is not the same as agreement between two people annotating from scratch.
- **Most records have no human check.** 1,031 of the 1,180 records are drafted and checked
  automatically only.
- **Same model family.** The drafting model and the tested model come from the same family, and
  the tested model knows the story without the text.
- **Small numbers.** Thirty cantos per epic are too few to confirm the differences between the epics.
- **Interpretation.** Statuses involve judgement. A curse is a speech act, a prophecy and a harm at
  once; the fixed order of statuses settles such cases by convention.

## 10. Licences, citation and acknowledgements

**Licences.** Code is under the MIT License. Data, annotations, ontology, lexicon, results and
figures are under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The Project Madurai
e-texts keep their own terms (free distribution with the header kept), and the Noto Serif Tamil
font is under the SIL Open Font License. See [`LICENSE`](LICENSE) and [`NOTICE.md`](NOTICE.md).

**Citation.** Please cite the paper; GitHub's "Cite this repository" button uses
[`CITATION.cff`](CITATION.cff).

```bibtex
@inproceedings{kajanikanth2026kappiyagraph,
  author    = {Kajanikanth, Bhaveenthan and Thayasivam, Uthayasanker},
  title     = {K{\=a}ppiyaGraph: Separating Deed from Discourse in the Moral Events of the Tamil Twin Epics},
  booktitle = {Proceedings of the International Tamil Internet Conference (ITIC)},
  year      = {2026}
}
```

**Acknowledgements.** We thank Kajanie Sivarajah, Department of Tamil, University of Peradeniya,
for reviewing the records and the entity sample, and the volunteers of Project Madurai for the
e-texts.

**Use of AI tools.** Claude Opus 5.5 drafted the event records and their English glosses and helped
with parts of the code and text. Claude Sonnet 5.5 is the model tested in the paper. The authors
checked the results and take responsibility for them.

**Contact.** Bhaveenthan Kajanikanth, e22051@eng.pdn.ac.lk. Questions and corrections are welcome
as GitHub issues.
