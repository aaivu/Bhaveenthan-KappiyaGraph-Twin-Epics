# KāppiyaGraph annotation guidelines (v0.1)

These guidelines define the reference annotation used to evaluate E2–E5. They were written **before** any model output was scored.

## 0. Unit and provenance
- The atomic unit is a **line** (`uid`, e.g. `MAN-19-0042`). An annotation passage is 4 consecutive literary lines inside one section.
- Annotate only literary lines (PREFACE, VERSE, PROSE, POST_VENBA, EPILOGUE). Never annotate METADATA, TOC, LABEL or EDITORIAL_NOTE lines.
- Lines flagged `editorial_interpolation` are annotated normally but reported separately.

## 1. Entities (E2)
Types: `PER` (human), `DEITY`, `SUPER` (vidyādhara, bhūta, pāvai/statue-deity), `GROUP` (collectives: citizens, guards, Vēṭṭuvar, Brahmins), `INST` (court/kingship, prison, charity hall, monastery, temple, assembly), `LOC` (city, region, river, mountain, island, grove, street), `OBJ` (narratively important artefacts: anklet, Amutacurapi bowl), `EVENT_NAME` (named festivals).

Span rules
- Mark the **whole inflected word** containing the name (Tamil case suffixes are fused): `கோவலன்றன்`, `கண்ணகியை`.
- Multi-word names are one span: `கோப்பெருந் தேவி`, `மணிமேகலா தெய்வம்`, `அறவண அடிகள்`.
- In the sandhi-joined Silappatikāram e-text a span may cover only part of a whitespace token; record character offsets.
- Mark **titles/epithets** as entities only when they refer to a specific individual in context (`தென்னவன்` = the Pāṇṭiyaṉ king; generic `மன்னர்` = not an entity).
- Do **not** mark common nouns used generically (`அரசர்`, `மகளிர்`), metaphors, or poetic place conventions.

Disambiguation constraints
- `மணிமேகலை` heroine vs `மணிமேகலா (தெய்வம்)` goddess: the goddess is written மணிமேகலா or followed by தெய்வம்/தெய்வதம்.
- `மாதவி` the dancer vs `மாதவி` the creeper (kuruk-katti): plant use is not an entity.
- `கோவலன்` hero vs `கோவலர்` (cowherds, plural): plural is GROUP or nothing.
- `ஐயை` Mātari's daughter (SIL 15–17) vs `ஐயை` the goddess Koṟṟavai (SIL 12, MAN): decide by section and context.
- `வஞ்சி` the Cēra city vs `வஞ்சி` (vañci flower/theme, verb 'deceive').
- `சாத்தன்` the poet-friend (SIL பதிகம், நூற் கட்டுரை) vs `சாத்தன்` the deity (Aiyaṉār; SIL 9, 23).

## 2. Coreference (E3)
For each entity mention, give the canonical id from `lexicon/entities.json`.
- Mention kinds: `NAME`, `EPITHET`, `PRONOUN` (அவள், அவன், இவள், அவர், யான், நீ ...), `ZERO` (no overt subject; recovered from the finite verb ending).
- ZERO mentions are annotated on the verb token; the antecedent is the entity the reader understands as subject.
- Inside quoted speech, first person (யான், என், யாம்) refers to the **speaker**, second person (நீ, நின், நும்) to the **addressee**.
- Unresolvable → `UNRESOLVED` (do not guess).

## 3. Events (E4)
An event is a predicate that a character, deity, group or institution *does*, *undergoes* or *says*. Annotate:
`action` (Tamil predicate as written), `action_class` (ontology leaf), `initiator`, `target`, `beneficiary`, `addressee`, `instrument`, `location`, `outcome` (event id), `evidence` (uids).
- Purely descriptive predicates (beauty, landscape, similes) are not events unless an agent acts.
- One event per predicate; a verdict and its execution are two events linked by `outcome`.
- **Strict match** = same action_class + same initiator + same target + overlapping evidence. **Relaxed match** = same macro-category (CARE/HARM/JUSTICE/REFORM/NONE) + same initiator + overlapping evidence.

## 4. Narrative status (E5)
Choose exactly one of: NARRATED_EVENT, REPORTED_EVENT, SPEECH_ACT, BELIEF, HYPOTHETICAL, PROPHECY, DOCTRINAL, EMBEDDED_PAST, METAPHORICAL. Precedence when several apply: DOCTRINAL > PROPHECY > HYPOTHETICAL > BELIEF > EMBEDDED_PAST > REPORTED_EVENT > SPEECH_ACT > METAPHORICAL > NARRATED_EVENT. For example, a conditional inside a deity's prediction is PROPHECY.
- Speech boundary cues: quotation marks (Maṇimēkalai e-text), closing quotatives என / என்று / எனா / எனக், and speech verbs (கூறு, உரை, மொழி, செப்பு, இயம்பு, வினவு, என்றனள்/என்றான்).

## 5. Agreement and adjudication
- Two annotators label the overlap set independently. Report Cohen's κ for entity type and narrative status, span-F1 between annotators for entities and events, and B³/MUC for coreference.
- Disagreements are adjudicated by a third person. Both raw labels are kept (`annotator_a`, `annotator_b`, `adjudicated`).

## 6. Status of the files in this folder
`reference_pilot.jsonl` is a **pilot reference** drafted by an AI model (Claude) through close reading. It is **not** human gold. Its purpose is to start the benchmark: two Tamil-literate annotators should correct it following §5, and then `python -m kappiyagraph.evaluate` recomputes every metric. All metrics in `results/` that use the pilot reference are labelled as such.
