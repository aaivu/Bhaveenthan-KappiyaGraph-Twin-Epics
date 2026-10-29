"""Copy the expert's answers out of the returned review workbook into plain JSON.

    PYTHONPATH=src python scripts/import_expert_review.py \
        annotation/expert_review/KappiyaGraph_expert_review_returned.xlsx

Writes annotation/expert_review/expert_answers.json (sheet A_Events) and
annotation/expert_review/name_answers.json (sheet B_Names). The rest of the pipeline
reads these JSON files, so it does not depend on the spreadsheet.
"""
import sys
import warnings

from openpyxl import load_workbook

from kappiyagraph.data import write_json
from kappiyagraph.paths import ANNOTATION

EVENT_COLS = {"row_id": 1, "priority": 2, "drafted_class": 8, "drafted_status": 14,
              "q1": 16, "q2": 17, "q2_fix": 18, "q3": 19, "q3_fix": 20,
              "q4": 21, "q4_fix": 22, "q5": 23, "q5_fix": 24, "comment": 25, "event_id": 26}
NAME_COLS = {"uid": 1, "found": 5, "q1": 6, "wrong": 7, "missing": 8, "comment": 9}


def clean(v):
    return str(v).strip() if v not in (None, "") else None


def main():
    warnings.filterwarnings("ignore", category=UserWarning)
    wb = load_workbook(sys.argv[1], data_only=True)
    ws = wb["A_Events"]
    events = []
    for r in range(3, ws.max_row + 1):
        row = {k: clean(ws.cell(row=r, column=c).value) for k, c in EVENT_COLS.items()}
        if row["event_id"] and row["q1"]:
            row["drafted_class"] = (row["drafted_class"] or "").split(":")[0]
            events.append(row)
    ws = wb["B_Names"]
    names = []
    for r in range(3, ws.max_row + 1):
        row = {k: clean(ws.cell(row=r, column=c).value) for k, c in NAME_COLS.items()}
        if row["uid"] and row["uid"] != "EX-1" and row["q1"]:
            names.append(row)
    out = ANNOTATION / "expert_review"
    write_json(out / "expert_answers.json", events)
    write_json(out / "name_answers.json", names)
    print(f"{len(events)} event reviews, {len(names)} name-line reviews")


if __name__ == "__main__":
    main()
