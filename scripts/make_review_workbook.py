"""Build the expert-review workbook for a Tamil scholar.

    PYTHONPATH=src python scripts/make_review_workbook.py

Writes annotation/expert_review/KappiyaGraph_expert_review.xlsx with:
  Instructions   what to do, how long it takes, and a worked example
  A_Events       150 sampled events (rows 1-80 are priority A) with yellow answer columns
  B_Names        the 100-line name-recognition pilot
  C_Missing      optional: events the annotation missed
  Reference      plain-language definitions of action types, statuses and the people/places

Rows are drawn by a fixed seed, so the file can be regenerated. scripts/score_expert_review.py
reads the returned file.
"""
import random
from collections import defaultdict

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from kappiyagraph.data import lines_by_uid, load_curated, read_jsonl
from kappiyagraph.ner import load_lexicon
from kappiyagraph.paths import ANNOTATION
from kappiyagraph.schema import STATUSES

SEED = 28102026
OUT = ANNOTATION / "expert_review" / "KappiyaGraph_expert_review.xlsx"
FONT = "Arial"
HEAD_FILL = PatternFill("solid", fgColor="1F3A5F")
INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")
EXAMPLE_FILL = PatternFill("solid", fgColor="E2EFDA")
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")

PRIORITY_A = {"JUSTICE": 25, "HARM": 20, "CARE": 20, "REFORM": 15}
PRIORITY_B = {"JUSTICE": 15, "HARM": 15, "CARE": 15, "REFORM": 0, "NONE": 25}

CLASS_HELP = {
    "FEED": "gives food / relieves hunger", "GIVE_ALMS": "gives alms or charity",
    "PROTECT": "protects or guards someone", "CONSOLE": "comforts someone in grief",
    "HEAL": "cures illness", "GIVE": "gives an object or gift", "RESCUE_RELEASE": "rescues or frees someone",
    "KILL": "kills", "WOUND_STRIKE": "strikes, wounds, poisons or assaults", "DECEIVE": "tricks or deceives",
    "FALSE_ACCUSE": "falsely accuses or slanders", "DESTROY_BURN": "destroys or burns a place",
    "IMPRISON": "imprisons or confines", "ABANDON": "abandons or neglects", "CURSE": "curses",
    "WAR_CONQUER": "makes war or conquers", "ABDUCT": "seizes or carries someone off",
    "JUDGE": "passes (or fails to pass) a judgement", "PUNISH": "punishes",
    "CHALLENGE_VERDICT": "challenges a ruling or a ruler's justice", "PROVE_TESTIFY": "proves or testifies",
    "ACKNOWLEDGE_WRONG": "admits a wrong", "RETRIBUTION": "karmic or moral retribution",
    "FORGIVE": "forgives or reconciles", "TRANSFORM_INSTITUTION": "changes an institution (e.g. prison)",
    "ESTABLISH": "founds a temple, shrine, rite or charity", "REQUEST_REFORM": "asks for an institutional change",
    "CONVERT": "takes refuge / converts", "SPEAK": "speaks or tells", "COMMAND": "orders",
    "REQUEST": "asks or pleads", "LAMENT": "laments or weeps", "VOW": "vows or promises",
    "TEACH": "teaches doctrine", "DEBATE_QUESTION": "asks or debates", "WORSHIP": "worships or bows",
    "RENOUNCE": "renounces worldly life", "MARRY": "marries / unites", "SEPARATE": "separates",
    "REUNITE": "reunites", "PURSUE_ROMANTICALLY": "pursues in love", "ACCOMPANY": "accompanies",
    "PERFORM_ART": "dances, sings, performs", "TRAVEL": "travels or enters a place",
    "PERCEIVE_LEARN": "sees, hears or learns", "BELIEF": "believes, fears or intends",
    "DIVINE_INTERVENTION": "a deity intervenes", "DIE": "dies", "REBIRTH_RECOGNITION": "recognises a past birth",
    "OTHER": "other",
}
STATUS_HELP = {
    "NARRATED_EVENT": "The narrator tells it as happening in the story now.",
    "REPORTED_EVENT": "A character reports that it happened (we only know it through their report).",
    "SPEECH_ACT": "The act is performed by speaking (a plea, a consolation, a challenge, an order).",
    "BELIEF": "Someone believes, fears, suspects or intends it; it is not (yet) a fact.",
    "HYPOTHETICAL": "Conditional or planned: 'if...', 'should...'; it may not happen.",
    "PROPHECY": "Foretold: a prediction, a dream, an omen or a curse about the future.",
    "DOCTRINAL": "Taught as a general moral or religious principle, not a story event.",
    "EMBEDDED_PAST": "A past event recounted inside the story (a former birth, an old tale).",
    "METAPHORICAL": "Used only as a figure of speech or comparison.",
}


def sample_events(events):
    rng = random.Random(SEED)
    pool = defaultdict(list)
    for e in events:
        if e["section_no"] >= 1 and "preface summary" not in e.get("notes", ""):
            pool[e["moral_valence"]].append(e)
    for v in pool:
        rng.shuffle(pool[v])

    def take(valence, k, used):
        # alternate epics so both are represented
        by_epic = defaultdict(list)
        for e in pool[valence]:
            if e["event_id"] not in used:
                by_epic[e["epic"]].append(e)
        chosen = []
        while len(chosen) < k and any(by_epic.values()):
            for ep in ("silappatikaram", "manimekalai"):
                if by_epic[ep] and len(chosen) < k:
                    chosen.append(by_epic[ep].pop(0))
        return chosen

    used = set()
    tiers = []
    for tier, quota in (("A", PRIORITY_A), ("B", PRIORITY_B)):
        rows = []
        for v, k in quota.items():
            got = take(v, k, used)
            used |= {e["event_id"] for e in got}
            rows += got
        rng.shuffle(rows)
        tiers += [(tier, e) for e in rows]
    return tiers


def header(ws, cols, widths):
    for i, (name, width) in enumerate(zip(cols, widths, strict=True), 1):
        c = ws.cell(row=1, column=i, value=name)
        c.font = Font(name=FONT, bold=True, color="FFFFFF")
        c.fill = HEAD_FILL
        c.alignment = Alignment(wrap_text=True, vertical="center")
        c.border = BORDER
        ws.column_dimensions[get_column_letter(i)].width = width
    ws.row_dimensions[1].height = 45
    ws.freeze_panes = "B2"


def style_row(ws, row, ncols, input_cols, fill=None):
    for col in range(1, ncols + 1):
        c = ws.cell(row=row, column=col)
        c.font = Font(name=FONT, size=10)
        c.alignment = WRAP
        c.border = BORDER
        if fill is not None:
            c.fill = fill
        elif col in input_cols:
            c.fill = INPUT_FILL


def label(eid, lexicon):
    if not eid:
        return ""
    entry = lexicon.get(eid) or {}
    name = entry.get("label") or eid.replace("_", " ")
    return f"{name}  [{eid}]"


def evidence_text(uids, lines, max_lines=8):
    shown = [lines[u]["text"] for u in uids[:max_lines]]
    more = f"  … (+{len(uids) - max_lines} lines)" if len(uids) > max_lines else ""
    return " / ".join(shown) + more


def build_events(wb, lexicon, lines):
    ws = wb.create_sheet("A_Events")
    cols = ["Review ID", "Priority", "Epic", "Canto", "Lines (uid)", "Tamil evidence", "Our English gloss",
            "Action type", "Category", "Who acts", "Acted upon (target)", "For whom (beneficiary)",
            "Addressed to", "Status", "Status meaning",
            "Q1 Evidence supports the event?", "Q2 Action type correct?", "Q2 Correct action type",
            "Q3 'Who acts' correct?", "Q3 Correct actor", "Q4 Target / beneficiary correct?",
            "Q4 Correction", "Q5 Status correct?", "Q5 Correct status", "Comments"]
    widths = [9, 9, 13, 7, 16, 55, 45, 18, 10, 22, 22, 22, 18, 17, 30, 14, 12, 18, 12, 20, 12, 22, 12, 18, 30]
    header(ws, cols, widths)
    inputs = set(range(16, 26))

    example = ["EX-1", "example", "silappatikaram", 20, "SIL-20-0060 … 0062",
               "(evidence lines appear here)", "Kannaki breaks open the anklet and its gems prove her case",
               "PROVE_TESTIFY", "JUSTICE", "Kaṇṇaki  [kannaki]", "Neṭuñceḻiyaṉ (Pāṇṭiyaṉ)  [pandiyan]", "", "",
               "NARRATED_EVENT", STATUS_HELP["NARRATED_EVENT"],
               "Yes", "Yes", "", "Yes", "", "Partly", "target should also include the queen", "Yes", "",
               "Example row: shows the expected format. Please do not edit."]
    for i, v in enumerate(example, 1):
        ws.cell(row=2, column=i, value=v)
    style_row(ws, 2, len(cols), inputs, fill=EXAMPLE_FILL)

    events = load_curated()
    tiers = sample_events(events)
    for n, (tier, e) in enumerate(tiers, 1):
        r = n + 2
        uids = e["evidence"]
        span = uids[0] if len(uids) == 1 else f"{uids[0]} … {uids[-1][-4:]}"
        values = [f"R{n:03d}", tier, e["epic"], e["section_no"], span, evidence_text(uids, lines),
                  e["gloss"], f"{e['action_class']}: {CLASS_HELP.get(e['action_class'], '')}",
                  e["moral_valence"], label(e["initiator"], lexicon), label(e["target"], lexicon),
                  label(e["beneficiary"], lexicon), label(e["addressee"], lexicon), e["narrative_status"],
                  STATUS_HELP[e["narrative_status"]]]
        for i, v in enumerate(values, 1):
            ws.cell(row=r, column=i, value=v)
        ws.cell(row=r, column=26, value=e["event_id"])
        style_row(ws, r, len(cols), inputs)
        ws.row_dimensions[r].height = 90
    last = len(tiers) + 2
    ws.cell(row=1, column=26, value="event_id (hidden)")
    ws.column_dimensions["Z"].hidden = True

    yes_no = DataValidation(type="list", formula1='"Yes,No,Partly,Unsure"', allow_blank=True)
    yes_no_only = DataValidation(type="list", formula1='"Yes,No,Unsure"', allow_blank=True)
    status_dv = DataValidation(type="list", formula1=f'"{",".join(STATUSES)}"', allow_blank=True)
    class_dv = DataValidation(type="list", formula1=f"=Reference!$A$3:$A${2 + len(CLASS_HELP)}", allow_blank=True)
    for dv in (yes_no, yes_no_only, status_dv, class_dv):
        ws.add_data_validation(dv)
    yes_no.add(f"P3:P{last}")
    yes_no.add(f"U3:U{last}")
    for col in ("Q", "S", "W"):
        yes_no_only.add(f"{col}3:{col}{last}")
    class_dv.add(f"R3:R{last}")
    status_dv.add(f"X3:X{last}")
    ws.auto_filter.ref = f"A1:Y{last}"
    ws["P1"].comment = Comment("Yes = the Tamil lines say this happened (or was said/taught) as described.\n"
                               "Partly = roughly right but something is off (explain in Comments).\n"
                               "No = the lines do not support it.", "KappiyaGraph")
    return len(tiers)


def build_names(wb, lines):
    ws = wb.create_sheet("B_Names")
    cols = ["Line uid", "Epic", "Canto", "Tamil line", "Names/epithets we found (surface → who)",
            "Q1 All listed mentions correct?", "Q1 Which are wrong?", "Q2 Missing mentions (surface → who)",
            "Comments"]
    header(ws, cols, [14, 13, 6, 55, 45, 14, 30, 40, 30])
    inputs = {6, 7, 8, 9}
    example = ["EX-1", "silappatikaram", 15, "(Tamil line)", "மாதரி → madari; மடந்தை → kannaki",
               "Yes", "", "கணவன் → kovalan", "Example row: please do not edit."]
    for i, v in enumerate(example, 1):
        ws.cell(row=2, column=i, value=v)
    style_row(ws, 2, len(cols), inputs, fill=EXAMPLE_FILL)
    rows = list(read_jsonl(ANNOTATION / "reference_pilot.jsonl"))
    for n, row in enumerate(rows, 3):
        line = lines[row["uid"]]
        found = "; ".join(f"{m['surface']} → {m['entity']}" for m in row["mentions"]) or "(none)"
        for i, v in enumerate([row["uid"], line["epic"], line["section_no"], row["text"], found], 1):
            ws.cell(row=n, column=i, value=v)
        style_row(ws, n, len(cols), inputs)
        ws.row_dimensions[n].height = 32
    dv = DataValidation(type="list", formula1='"Yes,No,Unsure"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"F3:F{len(rows) + 2}")
    return len(rows)


def build_missing(wb):
    ws = wb.create_sheet("C_Missing")
    cols = ["Epic", "Canto", "Line numbers", "What happens (English or Tamil)", "Who acts", "Acted upon / for whom",
            "Action type (Reference sheet)", "Status", "Comments"]
    header(ws, cols, [14, 7, 14, 50, 20, 22, 20, 18, 30])
    example = ["manimekalai", 28, "28-0219 … 0228", "Manimekalai calls all beings and feeds them from the bowl",
               "manimekalai", "hungry_poor", "FEED", "NARRATED_EVENT", "Example row: please do not edit."]
    for i, v in enumerate(example, 1):
        ws.cell(row=2, column=i, value=v)
    style_row(ws, 2, len(cols), set(), fill=EXAMPLE_FILL)
    for r in range(3, 33):
        style_row(ws, r, len(cols), set(range(1, 10)))


def build_reference(wb, lexicon):
    ws = wb.create_sheet("Reference")
    ws["A1"] = "Action types"
    ws["D1"] = "Statuses"
    ws["G1"] = "People, deities, groups and places"
    for c in ("A1", "D1", "G1"):
        ws[c].font = Font(name=FONT, bold=True, size=12)
    ws["A2"], ws["B2"] = "Type", "Meaning"
    ws["D2"], ws["E2"] = "Status", "Meaning"
    ws["G2"], ws["H2"], ws["I2"] = "id", "Name", "Kind"
    for c in ("A2", "B2", "D2", "E2", "G2", "H2", "I2"):
        ws[c].font = Font(name=FONT, bold=True)
    for i, (k, v) in enumerate(CLASS_HELP.items(), 3):
        ws.cell(row=i, column=1, value=k)
        ws.cell(row=i, column=2, value=v)
    for i, (k, v) in enumerate(STATUS_HELP.items(), 3):
        ws.cell(row=i, column=4, value=k)
        ws.cell(row=i, column=5, value=v)
    people = [(k, v) for k, v in sorted(lexicon.items()) if not v.get("stub")]
    for i, (k, v) in enumerate(people, 3):
        ws.cell(row=i, column=7, value=k)
        ws.cell(row=i, column=8, value=v.get("label"))
        ws.cell(row=i, column=9, value=v.get("type"))
    for col, w in zip("ABCDEFGHI", (24, 40, 3, 18, 60, 3, 20, 36, 12), strict=True):
        ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=3):
        for c in row:
            c.font = Font(name=FONT, size=10)
            c.alignment = WRAP


def build_instructions(wb, n_events, n_lines):
    ws = wb.active
    ws.title = "Instructions"
    ws.column_dimensions["A"].width = 4
    ws.column_dimensions["B"].width = 110
    text = [
        ("KāppiyaGraph: expert review of the event annotations", "title"),
        ("சிலப்பதிகாரம், மணிமேகலை: நிகழ்வுக் குறிப்புகளின் மதிப்பாய்வு", "subtitle"),
        ("", None),
        ("Why we need you", "h"),
        ("We have built a graph of who does what to whom in Silappatikāram and Maṇimēkalai (Project Madurai text). "
         "Each 'event' records an action, the person who acts, the person acted upon or helped, and whether the "
         "text narrates it, reports it, foretells it, or teaches it as doctrine. The annotations were drafted with "
         "computational help and have NOT yet been checked by a Tamil scholar. Your judgements will tell us how "
         "accurate they are and will correct the ones that are wrong.", None),
        ("", None),
        ("What to do (about 4–5 hours in total; priority A alone takes about 2 hours)", "h"),
        (f"1. Sheet A_Events ({n_events} rows). Read the Tamil evidence and our English gloss, then answer the "
         "yellow columns Q1–Q5. Use the drop-down lists. If something is wrong, write the correction in the "
         "column next to it. Please do the rows marked Priority A first (the first 80 by the 'Priority' filter).",
         None),
        ("   Q1  Do the Tamil lines support this event at all?  (Yes / Partly / No / Unsure)", None),
        ("   Q2  Is the action type right? If not, choose the right one from the list.", None),
        ("   Q3  Is 'Who acts' the right person? Pronouns and unstated subjects are common. Please tell us who "
         "it really is.", None),
        ("   Q4  Are the target and beneficiary right? (Partly is fine if one is missing.)", None),
        ("   Q5  Is the status right? The key question is whether this happens in the story, is only said or "
         "taught, or is foretold or hypothetical. The definitions are on the Reference sheet.", None),
        (f"2. Sheet B_Names ({n_lines} lines). Check the names and epithets we found in each line and add any "
         "we missed (for example மடந்தை, கணவன், ஆய் இழை when they refer to a character).", None),
        ("3. Sheet C_Missing (optional). If you notice an important event in the lines you read that we did "
         "not record, add it here.", None),
        ("", None),
        ("Guidance", "h"),
        ("• Judge by the Tamil text, not by the English gloss. The gloss is our paraphrase.", None),
        ("• An event can be performed in speech. For example, Kaṇṇaki's challenge to the king is a SPEECH_ACT and "
         "counts as an action.", None),
        ("• Doctrinal passages (e.g. Maṇimēkalai 27, 29, 30) teach principles. 'Do not kill' is DOCTRINAL, not a "
         "killing.", None),
        ("• Past births and inset tales are EMBEDDED_PAST. Dreams, omens and curses about the future are PROPHECY.",
         None),
        ("• Group ids such as kovalan_kannaki mean both people together.", None),
        ("• If you are unsure, choose 'Unsure' and say why in Comments. That is useful information too.", None),
        ("• Yellow cells are for your answers. Please do not edit the other cells or the green example rows.",
         None),
        ("", None),
        ("Colour legend", "h"),
        ("Yellow = your answer · Green = worked example (do not edit) · Blue header = column titles", None),
        ("", None),
        ("Returning the file", "h"),
        ("Please save it as KappiyaGraph_expert_review_<your initials>.xlsx and send it back. You will be "
         "acknowledged in the paper as the expert annotator, or listed as a co-author if you prefer and the "
         "contribution warrants it. Please tell us your preference.", None),
    ]
    for i, (line, kind) in enumerate(text, 1):
        c = ws.cell(row=i, column=2, value=line)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        if kind == "title":
            c.font = Font(name=FONT, size=16, bold=True, color="1F3A5F")
        elif kind == "subtitle":
            c.font = Font(name=FONT, size=12, italic=True)
        elif kind == "h":
            c.font = Font(name=FONT, size=12, bold=True, color="1F3A5F")
        else:
            c.font = Font(name=FONT, size=11)
    row = len(text) + 2
    ws.cell(row=row, column=2, value="Progress (fills in automatically)").font = Font(name=FONT, bold=True)
    ws.cell(row=row + 1, column=2,
            value=f'="Events reviewed: "&COUNTA(A_Events!P3:P{n_events + 2})&" of {n_events}   ·   '
                  f'Priority A: "&COUNTIFS(A_Events!B3:B{n_events + 2},"A",A_Events!P3:P{n_events + 2},"<>")&" of 80'
                  f'   ·   Name lines reviewed: "&COUNTA(B_Names!F3:F{n_lines + 2})&" of {n_lines}"')
    ws.cell(row=row + 1, column=2).font = Font(name=FONT, size=11, color="1F3A5F")


def main():
    lexicon = load_lexicon()
    lines = lines_by_uid()
    wb = Workbook()
    n_events = build_events(wb, lexicon, lines)
    n_lines = build_names(wb, lines)
    build_missing(wb)
    build_reference(wb, lexicon)
    build_instructions(wb, n_events, n_lines)
    wb.move_sheet("Instructions", offset=-wb.index(wb["Instructions"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    print(f"wrote {OUT} ({n_events} events, {n_lines} name lines)")


if __name__ == "__main__":
    main()
