# Related-work matrix

Feature coverage of prior work against the six capabilities KāppiyaGraph combines. `yes`/`partial`/`no`; `?` = unknown because the source could not be verified. Full rows (URL, contribution, gap) are in `matrix.csv`.

| id | work | year | ner | coreference | event_extraction | attribution_factuality | directed_typed_graph | agency_power | classical_tamil | these_two_epics | evidence_grounding | verified_2026_10_22 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| RW01 | [Elson, Dames & McKeown — Extracting Social Networks from Literary Fiction](https://aclanthology.org/P10-1015/) | 2010 | partial | partial | no | partial (dialogue only) | no (conversation network) | no | no | no | no | yes |
| RW02 | [Labatut & Bost — Extraction and Analysis of Fictional Character Networks: A Survey](https://arxiv.org/abs/1907.02704) | 2019 | survey | survey | survey | no | survey | no | no | no | no | yes |
| RW03 | [Amalvy, Labatut & Dufour — The Role of NLP Tasks in Automatic Literary Character Network Construction](https://arxiv.org/abs/2412.11560) | 2025 | yes | yes | no | no | no (co-occurrence) | no | no | no | no | yes (venue per ACL Anthology preview) |
| RW04 | [Funing Yang — An Extraction and Representation Pipeline for Literary Characters](https://ojs.aaai.org/index.php/AAAI/article/view/21709) | 2022 | yes | yes | no | no | no | no | no | no | no | yes (title/venue) |
| RW05 | [Bamman, Popat & Shen — An Annotated Dataset of Literary Entities (LitBank)](https://aclanthology.org/N19-1220) | 2019 | yes | no | no | no | no | no | no | no | no | yes |
| RW06 | [Bamman, Lewke & Mansoor — An Annotated Dataset of Coreference in English Literature](https://arxiv.org/abs/1912.01140) | 2020 | no | yes | no | no | no | no | no | no | no | yes |
| RW07 | [Sims, Park & Bamman — Literary Event Detection](https://aclanthology.org/P19-1353/) | 2019 | no | no | yes (realis events) | partial (realis vs irrealis) | no | no | no | no | no | yes |
| RW08 | [Saurí & Pustejovsky — FactBank: a corpus annotated with event factuality](https://catalog.ldc.upenn.edu/LDC2009T23) | 2009 | no | no | yes | yes (factuality + source) | no | no | no | no | no | yes |
| RW09 | [Sap et al. — Connotation Frames of Power and Agency in Modern Films](https://aclanthology.org/D17-1247/) | 2017 | no | no | verb-level | no | partial | yes | no | no | no | yes |
| RW10 | [Antoniak et al. — Riveter: Measuring Power and Social Dynamics Between Entities](https://aclanthology.org/2023.acl-demo.36) | 2023 | uses NER | yes | verb-frame | no | yes (entity-entity) | yes | no | no | no | yes |
| RW11 | [Thai & Iyyer — Literary Evidence Retrieval via Long-Context Language Models](https://arxiv.org/abs/2506.03090) | 2025 | no | no | no | no | no | no | no | no | yes (evidence retrieval) | yes |
| RW12 | [Thai et al. — RELiC: Retrieving Evidence for Literary Claims](https://aclanthology.org/2022.acl-long.517) | 2022 | no | no | no | no | no | no | no | no | yes | yes |
| RW13 | [Mhaske et al. — Naamapadam: Large-Scale NER data for Indic Languages (IndicNER)](https://aclanthology.org/2023.acl-long.582) | 2023 | yes | no | no | no | no | no | no | no | no | yes |
| RW14 | [A Multi-way Parallel Named Entity Annotated Corpus for English, Tamil and Sinhala](https://arxiv.org/abs/2412.02056) | 2024/2025 | yes | no | no | no | no | no | no | no | no | yes |
| RW15 | [Sarveswaran, Dias & Butt — ThamizhiMorph: A morphological parser for Tamil](https://github.com/sarves/thamizhi-morph) | 2021 | no | no | no | no | no | no | no | no | no | yes |
| RW16 | [Gopinath & Sivanesan — Vectorizing Classical Tamil: Representation Learning for Verse–Commentary Pairs](https://arxiv.org/abs/2609.04755) | 2026 | no | no | no | no | no | no | yes | no | no | yes |
| RW17 | [Thiruppugazh-KG Dataset: A Manually Annotated Resource for Computational Analysis of Tamil Devotional Literature](https://aclanthology.org/2026.dravidianlangtech-1.8/) | 2026 | yes (manual) | no | no | no | partial (KG in Neo4j) | no | yes | no | partial | yes |
| RW18 | [Vasuki & Priyadarsana — Politics in Tamil Epics](https://shanlaxjournals.in/journals/index.php/tamil/article/view/10744) | 2026 | no | no | no | no | no | qualitative | yes | partial (Silappatikāram only) | no | yes |
| RW19 | [Values Reflected in the Social Conditions Presented by the Twin Epics](https://www.shanlaxjournals.in/journals/index.php/tamil/article/view/5674) | n.d. | no | no | no | no | no | qualitative | yes | yes | no | yes (title) |
| RW20 | [Milo et al. — Network Motifs: Simple Building Blocks of Complex Networks](https://doi.org/10.1126/science.298.5594.824) | 2002 | n/a | n/a | n/a | n/a | yes | n/a | n/a | n/a | n/a | yes (standard reference) |
| RW21 | ThinaiKG (Sangam landscape knowledge graph; 2,313 nodes / 21,950 edges) | 2026 (claimed) | ? | ? | ? | ? | ? | ? | yes | no | ? | NOT VERIFIED |
| RW22 | Sentamizh Corpus (structured interpretations of classical Tamil incl. epics) | ? | ? | ? | ? | ? | ? | ? | yes | ? | ? | NOT VERIFIED |
| RW23 | Tamil Epics as Cultural and Political Texts (2026) | 2026 (claimed) | no | no | no | no | no | qualitative | yes | yes | no | NOT VERIFIED |

## Novelty position (as of 2026-10-22)

No verified prior work combines (a) classical Tamil, (b) typed directed event extraction, (c) source-relative narrative status, (d) line-level evidence for every edge, and (e) a quantitative comparison of Silappatikāram and Maṇimēkalai. The thematic contrast between the two epics (justice vs. compassion) is well established in qualitative scholarship (RW18, RW19), so it is the *method and evidence*, not the theme, that is new.

## Unverified items from the project brief

RW21 (ThinaiKG), RW22 (Sentamizh Corpus) and RW23 ("Tamil Epics as Cultural and Political Texts", 2026) could not be located through ACL Anthology, arXiv or web search on 2026-10-22. They are listed so they are not lost, but should not be cited until a primary source is found. The closest verified Tamil literary knowledge graph is Thiruppugazh-KG (RW17).
