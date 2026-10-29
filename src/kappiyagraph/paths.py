import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
LEXICON = ROOT / "lexicon"
ANNOTATION = ROOT / "annotation"
RESULTS = ROOT / "results"
RESULT_GROUPS = ("corpus", "extraction", "review", "graphs", "comparison", "exploratory_figures")
for p in (INTERIM, PROCESSED, RESULTS, *(RESULTS / g for g in RESULT_GROUPS)):
    p.mkdir(parents=True, exist_ok=True)
