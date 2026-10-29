# KāppiyaGraph ontology (v0.1.0)

Machine-readable versions: `kappiyagraph.ttl` (OWL 2 / Turtle) and `event.schema.json` (JSON Schema for event records).

## Design principles

1. **Evidence first.** Every event must cite at least one line uid (`SIL-20-0045`). A graph edge without evidence is invalid.
2. **Events, not co-occurrences.** Edges are projections of typed, directed events (initiator → target). Co-occurrence is kept only as a baseline.
3. **Who says so.** Each event has a `speaker` and a `narrative_status`. Doctrine, belief, prophecy and embedded stories are never silently merged with narrated events.
4. **Profiles, not scores.** Agency is reported as a profile of roles (initiator / target / beneficiary / speaker / addressee) per action class, never one composite number.
5. **Hard identity constraints.** `kg:distinctFrom` blocks merges that names alone would cause, e.g. Maṇimēkalai (heroine) ≠ Maṇimēkalā teyvam (goddess), Aiyai (Mātari's daughter) ≠ Aiyai/Koṟṟavai (goddess).

## Five modules

| Module | Classes | Purpose |
|---|---|---|
| Text & evidence | Work, Kandam, Section, Line, BlockType, DiscourseType | Provenance: source hash, section, line, block type (PREFACE, VERSE, PROSE, POST_VENBA, EPILOGUE, EDITORIAL_NOTE) |
| Entities | Agent → Person, Deity, Supernatural, Collective, Animal, Institution; Place → City, Region, River, Mountain, Island, Grove; Artifact; Concept | Referents. Institutions are agents because they imprison, feed and judge |
| Mentions | NameMention, EpithetMention, PronounMention, ZeroMention | Coreference. ZeroMention = implicit actor recovered from verb agreement (-அள்/-ஆள் f.sg, -அன்/-ஆன் m.sg, -அர்/-ஆர் pl./hon., -ஏன் 1sg, -ஆய் 2sg) |
| Events | Event + roles (initiator, target, beneficiary, addressee, instrument, atPlace, speaker), hasOutcome/causes, precedes, evidence, confidence, extractionMethod | Directed, typed, temporal, source-traceable relations |
| Action classes | 49 leaf classes grouped under CARE, HARM, JUSTICE, REFORM and neutral classes; each assigned to one of five layers | RQ3/E8 macro-categories and the five graph layers |

## Narrative status (attribution)

| Status | Definition | Typical cue in the text |
|---|---|---|
| NARRATED_EVENT | Primary narrator asserts it happens in story time | finite past verb outside quotation |
| REPORTED_EVENT | A character reports an event | inside a quotation closed by என / என்று / எனா |
| SPEECH_ACT | The utterance itself is the event | கூறு, உரை, மொழி, செப்பு, இயம்பு, வினவு + quotation |
| BELIEF | Thought / (false) belief | எண்ணி, நினைந்து, கருதி, உணர்ந்து, ஐயுற்று |
| HYPOTHETICAL | Conditional, wish, vow-if | -ஆயின், -எனின், -ஏல், -இன் (conditional) |
| PROPHECY | Prediction by a deity, sage, dream or omen | கனா, தெய்வம் கூறு, future forms in divine speech |
| DOCTRINAL | Generic teaching, not story time | doctrinal cantos (MAN 27, 29, 30), generic statements |
| EMBEDDED_PAST | Event in an embedded story or past birth | பழம்பிறப்பு, முற்பிறப்பு, embedded tales (Āputtiraṉ, Cātuvaṉ, Mādhavi's past) |
| METAPHORICAL | Simile / poetic convention | போல, அன்ன, ஒப்ப, இன்ன |

## Graph layers

| Layer | Action classes |
|---|---|
| SOCIAL | MARRY, SEPARATE, REUNITE, PURSUE_ROMANTICALLY, ACCOMPANY, PERFORM_ART, REQUEST, LAMENT, ABANDON |
| POLITICAL | JUDGE, PUNISH, CHALLENGE_VERDICT, PROVE_TESTIFY, ACKNOWLEDGE_WRONG, FALSE_ACCUSE, IMPRISON, WAR_CONQUER, COMMAND, TRANSFORM_INSTITUTION, ESTABLISH, REQUEST_REFORM |
| MORAL | FEED, GIVE_ALMS, PROTECT, CONSOLE, HEAL, GIVE, RESCUE_RELEASE, KILL, WOUND_STRIKE, DECEIVE, DESTROY_BURN, CURSE, ABDUCT, RETRIBUTION, FORGIVE, VOW |
| PHILOSOPHICAL | TEACH, DEBATE_QUESTION, WORSHIP, RENOUNCE, CONVERT, REBIRTH_RECOGNITION |
| NARRATIVE | SPEAK, TRAVEL, PERCEIVE_LEARN, BELIEF, DIVINE_INTERVENTION, DIE, OTHER |

## Moral macro-categories (E8)

- **CARE**: FEED, GIVE_ALMS, PROTECT, CONSOLE, HEAL, GIVE, RESCUE_RELEASE
- **HARM**: KILL, WOUND_STRIKE, DECEIVE, FALSE_ACCUSE, DESTROY_BURN, IMPRISON, ABANDON, CURSE, WAR_CONQUER, ABDUCT
- **JUSTICE**: JUDGE, PUNISH, CHALLENGE_VERDICT, PROVE_TESTIFY, ACKNOWLEDGE_WRONG, RETRIBUTION, FORGIVE (restorative)
- **REFORM**: TRANSFORM_INSTITUTION, ESTABLISH, REQUEST_REFORM, CONVERT

Borderline cases are resolved by the annotation guidelines (`annotation/GUIDELINES.md`). For example, the Pāṇṭiyaṉ king's order to kill Kōvalaṉ is coded twice: JUDGE (as a verdict) and KILL (as its executed outcome by the guards), linked by `hasOutcome`. Kaṇṇaki burning Madurai is DESTROY_BURN with moral valence HARM, and is additionally linked as the outcome of a RETRIBUTION event. Imprisonment (IMPRISON) is HARM even when ordered by a king, so the king's agency appears in both the JUSTICE and HARM profiles.

## Example (from SIL §20, cited by line uid, not by quotation)

```json
{"event_id": "SIL-20-E005", "epic": "silappatikaram", "section_no": 20,
 "action": "உடைத்தல் (சிலம்பு)", "gloss": "breaks open the anklet before the king",
 "action_class": "PROVE_TESTIFY", "moral_valence": "JUSTICE", "layer": "POLITICAL",
 "initiator": "kannaki", "target": "pandiyan_nedunceliyan", "instrument": "silambu",
 "narrative_status": "NARRATED_EVENT", "evidence": ["SIL-20-0067", "SIL-20-0068"],
 "method": "llm-curated", "confidence": 0.9}
```
(The uids above illustrate the format; the actual uids are in `data/processed/events_curated.jsonl`.)


## Revision note (v0.2)

Three classes were added during curation. FORGIVE (JUSTICE, restorative) covers the Pandya successor's and the queen's reconciliations. ABDUCT (HARM) covers seizure of persons. BELIEF (no valence) is a predicate class for mental states; do not confuse it with the narrative status BELIEF, which qualifies another event.
