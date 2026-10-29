#!/usr/bin/env bash
# Rebuild every derived file, table and figure from the raw texts and the annotations.
#
#   bash run_all.sh   # full rebuild (about 20-30 minutes on a laptop)
#
# Model outputs are read from results/llm_cache/, so no API key or model call is needed.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH=src
export PYTHONHASHSEED=0   # fixed set order, so the network layouts come out the same every time
step() { printf '\n== %s\n' "$1"; }

step "1. Corpus: segment the Project Madurai e-texts into lines with stable ids"
python3 -m kappiyagraph.segment

step "2. Records: build the event records and apply the expert's corrections"
python3 -m kappiyagraph.curated              # first pass, gives the actors for the lexicon
python3 scripts/build_lexicon.py             # lexicon/entities.json
python3 -m kappiyagraph.curated              # second pass, checks speakers against the lexicon
python3 -m kappiyagraph.expert               # expert acceptance rates, adjudicated NER pilot

step "3. Extraction baselines: names, coreference, rule-based events and status"
python3 -m kappiyagraph.ner
python3 -m kappiyagraph.coref
python3 -m kappiyagraph.events

step "4. Graphs: event graph against co-occurrence, structure, null models"
python3 -m kappiyagraph.graphs
python3 -m kappiyagraph.null_models

step "5. Moral agency: shares, profiles, canto trajectories, style markers"
python3 -m kappiyagraph.agency
python3 -m kappiyagraph.temporal
python3 -m kappiyagraph.style
python3 -m kappiyagraph.reconciliation       # count reconciliation, factorised status

step "6. Language model baselines (cached responses)"
python3 -m kappiyagraph.llm_baselines        # initiator by context level, passage extraction
python3 -m kappiyagraph.initiator_controls   # no-text control, 3 prompts x 3 runs, McNemar

step "7. Statistics: epic differences, error simulation, sensitivity checks"
python3 -m kappiyagraph.epic_differences
KAPPIYAGRAPH_DRAFTED=1 python3 -m kappiyagraph.curated   # the drafted graph, before the expert's corrections
python3 -m kappiyagraph.curated                          # back to the corrected graph
python3 -m kappiyagraph.sensitivity_checks
python3 -m kappiyagraph.expert_questions     # question set for a later expert evaluation

step "8. Figures"
python3 -m kappiyagraph.exploratory_figures  # results/exploratory_figures/
python3 -m kappiyagraph.figure_workflow      # figures/
python3 -m kappiyagraph.figure_core_networks
python3 -m kappiyagraph.figure_full_networks
python3 -m kappiyagraph.figure_results
python3 scripts/extract_case_studies.py

step "Done"
