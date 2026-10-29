# Data dictionary

This page explains every data file in the repository: what it holds, where it comes from and
which fields it has. All text files are UTF-8. JSONL files have one JSON object per line.

## 1. Source texts: `data/raw/`

| File | Text | Project Madurai release |
|---|---|---|
| `pmuni0046.html` | *Cilappatikāram*, Pukār kāṇṭam (cantos 1–10 and the preface) | 0046 |
| `pmuni0111_01.html` | *Cilappatikāram*, Maturai kāṇṭam (cantos 11–23) | 0111, part 1 |
| `pmuni0111_02.html` | *Cilappatikāram*, Vañci kāṇṭam (cantos 24–30) | 0111, part 2 |
| `pmuni0141.html` | *Maṇimēkalai* (preface and cantos 1–30) | 0141 |

The files are byte-identical copies of the Unicode e-texts, with the Project Madurai header kept.
Their SHA-256 hashes are in `config/sources.json`; `python3 scripts/download_texts.py --check`
compares them.

## 2. Lines: `data/processed/lines.jsonl`

One row per line of the e-texts (10,477 lines carry an id), written by `kappiyagraph.segment`.

| Field | Meaning |
|---|---|
| `uid` | Stable line id, `EPIC-CANTO-LINE`, e.g. `SIL-20-0082` (null for headers and metadata) |
| `epic`, `epic_code` | `silappatikaram` / `SIL` or `manimekalai` / `MAN` |
| `text_id`, `kandam` | Source part (`SIL1`, `SIL2`, `SIL3`, `MAN`) and kāṇṭam of *Cilappatikāram* |
| `section_no`, `section_title` | Canto number (0 is the preface) and its Tamil title |
| `block_type` | One of 12 types: `VERSE`, `PROSE`, `PREFACE`, `POST_VENBA`, `EPILOGUE`, `HEADING`, `LABEL`, `METADATA`, `ARTEFACT`, `COLOPHON`, `TOC`, `EDITORIAL_NOTE` |
| `sub_label` | Small labels inside a canto (for example the name of a song) |
| `text` | The Tamil line, cleaned (split words joined, detached line numbers removed) |
| `printed_line_no` | Line number printed in the e-text, where there is one |
| `source_file`, `source_sha256` | The HTML file the line came from and its hash |

`data/processed/sections.json` gives, for each canto, its title, kāṇṭam, line counts by block
type, and token and character counts.

## 3. Event records: `data/processed/events_curated.jsonl`

**This is the main dataset**: 1,180 event records, one per line, with the Tamil scholar's
corrections applied. It is rebuilt from the tables in `annotation/curated/` by
`kappiyagraph.curated`.

| Field | Meaning |
|---|---|
| `event_id` | `EPIC-CANTO-E###`, e.g. `SIL-20-E016` |
| `epic`, `section_no` | Epic and canto (0 = preface) |
| `action` | The Tamil predicate or phrase that expresses the event |
| `gloss` | A short English paraphrase written for the project (not a quotation from a translation) |
| `action_class` | One of 49 action types (`ontology/ONTOLOGY.md`), e.g. `FEED`, `KILL`, `PROVE_TESTIFY` |
| `moral_valence` | `CARE`, `HARM`, `JUSTICE`, `REFORM` (the 28 moral types) or `NONE` |
| `layer` | Coarse theme the drafter assigned: `NARRATIVE`, `MORAL`, `PHILOSOPHICAL`, `SOCIAL` or `POLITICAL` (not the narrative layer of the paper, which is derived from the status) |
| `initiator` | Who performs the act: an entity id from `lexicon/entities.json`; a group id (e.g. `kanaka_vijaya`) stands for its listed members |
| `target` | Who the act is aimed at (the patient of harm and justice) |
| `beneficiary` | Who benefits (the recipient of care and reform) |
| `addressee` | Who is spoken to, for speech acts |
| `speaker` | Who reports the event, for reported events |
| `narrative_status` | One of nine: `DOCTRINAL`, `PROPHECY`, `HYPOTHETICAL`, `BELIEF`, `EMBEDDED_PAST`, `REPORTED_EVENT`, `SPEECH_ACT`, `METAPHORICAL`, `NARRATED_EVENT` (first match wins in this order) |
| `polarity` | `positive`, or `negated` (5 records) |
| `evidence` | The line ids (`uid` in `lines.jsonl`) that support the record |
| `confidence` | The drafter's confidence, 0–1 |
| `notes` | Optional short note from the drafter or the review (present on some records) |
| `method` | `human-gold` (149 records checked by the scholar, or added by her) or `llm-curated` (drafted and checked automatically) |

**Enacted or discussed.** A record is *enacted* when its status is `NARRATED_EVENT`,
`REPORTED_EVENT`, `SPEECH_ACT` or `EMBEDDED_PAST` and it is not negated; otherwise it is
*discussed*. The rule is `is_enacted()` in `src/kappiyagraph/schema.py`.

Other files in `data/processed/`:

| File | What it is |
|---|---|
| `events_drafted.jsonl` | The same records *before* the scholar's corrections (used for one robustness check) |
| `events_resolved.jsonl` | For each record, whether its initiator is named in its own lines, and what the rule resolvers chose |
| `events_rule.jsonl` | Events predicted by the rule baseline from a Tamil cue lexicon |
| `mentions_lexical.jsonl` | Entity mentions found by the lexicon patterns |

## 4. Annotation files: `annotation/`

| Path | What it is |
|---|---|
| `GUIDELINES.md` | The annotation guidelines the records follow |
| `curated/SIL_19-20.tsv` etc. | The drafted record tables, one file per canto or pair of cantos. Columns: `sec`, `evidence` (line numbers), `action`, `gloss`, `class`, `initiator`, `target`, `beneficiary`, `addressee`, `status`, `speaker`, `conf` |
| `expert_review/KappiyaGraph_expert_review.xlsx` | The workbook sent to the Tamil scholar (150 records, 100-line entity pilot) |
| `expert_review/KappiyaGraph_expert_review_returned.xlsx` | The same workbook with her answers |
| `expert_review/expert_answers.json`, `name_answers.json` | Her answers, read out of the workbook |
| `expert_review/corrections.json` | Every correction, how it was applied, and the disputed cases |
| `expert_review/name_adjudication.json` | Decisions on the entity pilot |
| `reference_pilot.jsonl` | Entity mentions in the 100-line pilot, as drafted |
| `reference_pilot_adjudicated.jsonl` | The same after the scholar's corrections |
| `expert_questions/questions.json` | 62 questions a scholar might ask, with the graph's answers and evidence (for a later evaluation) |
| `expert_questions/scoring_sheet.csv` | Blank sheet for scoring those answers |

## 5. Lexicon and ontology

| Path | What it is |
|---|---|
| `lexicon/entities.json` | 333 entities: id, type, gender, English label, Tamil names and epithets (some scoped to cantos), group members |
| `lexicon/actions.json` | Tamil cue stems for each action type (used by the rule baseline) |
| `ontology/ONTOLOGY.md` | The 49 action types, roles and statuses in plain language |
| `ontology/kappiyagraph.ttl` | The same ontology in OWL (Turtle) |
| `ontology/event.schema.json` | JSON Schema that every record is checked against |

## 6. Results: `results/`

Every file here is written by `run_all.sh`. The experiment code (E1–E23) is the label used in the
code comments.

| File | Code | What it holds | Module |
|---|---|---|---|
| `corpus/segmentation_audit.json` | E1 | Block counts and checks against the printed line numbers | `segment` |
| `review/annotation_validation.json` | – | Automatic checks of all records (lines, cantos, schema, entities) | `curated` |
| `review/expert_agreement.json` | – | The scholar's acceptance rates, with Wilson intervals | `expert` |
| `review/expert_questions_answered.json` | E12 | Summary of the expert question set | `expert_questions` |
| `extraction/entity_recognition.json` | E2 | Name and epithet recognition on the pilot | `ner` |
| `extraction/coreference.json` | E3 | Rule-based resolution of epithets, pronouns and verb endings | `coref` |
| `extraction/rule_events.json` | E4 | Rule baseline for events and roles | `events` |
| `extraction/rule_status_attribution.json` | E5 | Rule baseline for narrative status | `events` |
| `extraction/llm_initiator_by_context.json` | E20 | Initiator accuracy of the model and rules at three context levels | `llm_baselines` |
| `extraction/llm_event_extraction.json` | E21 | Passage-level extraction compared with the graph | `llm_baselines` |
| `extraction/llm_initiator_controls.json` | E22 | No-text control, 3 prompts × 3 runs, McNemar tests, prompts and cost | `initiator_controls` |
| `graphs/graph_comparison.json` | E6 | Co-occurrence and triples against the event graph | `graphs` |
| `graphs/graph_structure.json` | E7 | Centrality, hubs, components | `graphs` |
| `graphs/null_models.json` | E17 | Degree-preserving rewiring, triad census, harm–response patterns | `null_models` |
| `graphs/projection_choices.json` | E18 | How the projection rule changes PageRank | `null_models` |
| `graphs/balanced_subsamples.json` | E19 | Hub comparison at equal sample sizes | `null_models` |
| `graphs/core_network_sizes.json` | – | Character counts of the role-consistent projection | `figure_core_networks` |
| `graphs/event_graph_*.graphml` | – | The event graphs (open in Gephi, Cytoscape or NetworkX) | `graphs` |
| `graphs/cooccurrence_graph_*.graphml` | – | The co-occurrence graphs, for comparison | `graphs` |
| `comparison/moral_agency.json` | E8 | Shares of each category, enacted and discussed | `agency` |
| `comparison/actor_profiles.csv` | E8 | What each character initiates and receives | `agency` |
| `comparison/ablations.json` | E11 | The main comparison under ablations | `agency` |
| `comparison/canto_trajectories.json`, `canto_series.csv` | E9 | Canto-by-canto agency and network turnover | `temporal` |
| `comparison/style_markers.json` | E10 | Quotative and other surface markers | `style` |
| `comparison/count_reconciliation.json` | E13 | Every count traced from records to edges; review outcomes | `reconciliation` |
| `comparison/factorised_status.json` | E14 | Factuality, layer and presentation; stricter definitions of enacted | `reconciliation` |
| `comparison/epic_differences.json` | E15 | Differences between the epics with intervals and permutation tests | `epic_differences` |
| `comparison/annotation_error_simulation.json` | E16 | 2,000 simulated graphs with annotation errors | `epic_differences` |
| `comparison/sensitivity_checks.json` | E23 | Disputed cases, equivalence test, robustness intervals, test family, windows, triads | `sensitivity_checks` |
| `comparison/window_agreement.json` | – | Agreement of 3-, 5- and 7-canto windows | `figure_results` |
| `llm_cache/` | – | Cached model responses, so that nothing needs to be called again | `llm_baselines`, `initiator_controls` |
| `comparison/case_studies.json` | – | Tamil lines, romanisation and records of the paper's three case studies | `scripts/extract_case_studies.py` |
| `exploratory_figures/` | – | Quick-look figures, not used in the paper | several |
