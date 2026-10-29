# Notice: source texts, third-party material and provenance

**Source texts.** *Cilappatikāram* (attributed to Iḷaṅkō Aṭikaḷ) and *Maṇimēkalai* (attributed to
Cīttalaic Cāttaṉār) are usually dated to the fifth or sixth century CE and are in the public
domain. The files in `data/raw/` are the Project Madurai Unicode e-texts, releases 0046, 0111
(parts 1 and 2) and 0141, from https://www.projectmadurai.org/. Each file carries the Project
Madurai header, which says: "You are welcome to freely distribute this file, provided this header
page is kept intact." The copies here are byte-identical to the downloaded files, header included;
their SHA-256 hashes are in `config/sources.json`. Project Madurai is an open, voluntary initiative,
and we thank its volunteers for the e-texts.

**Not included.** Kausalya Hart's English translation of *Maṇimēkalai* (Project Madurai release 710)
is a modern copyrighted work. It was not downloaded and is not used.

**Font.** `assets/fonts/NotoSerifTamil-Regular.ttf` is a static instance of Noto Serif Tamil
(Google Fonts), used only to draw Tamil script in Figure 1. It is distributed under the SIL Open
Font License 1.1 (`assets/fonts/OFL.txt`).

**Derived data.** Everything in `data/processed/`, `annotation/`, `lexicon/`, `ontology/` and
`results/` was made for this project. The English glosses in the records are new paraphrases, not
quotations from any translation.

**How the records were made.** The record tables in `annotation/curated/` were drafted by a
language model (Claude Opus 5.5, `claude-opus-5-5`, October 2026) from the Tamil text and the
guidelines, and every record is checked automatically (cited lines, cantos, schema, entities).
A Tamil scholar, Kajanie Sivarajah (Department of Tamil, University of Peradeniya), reviewed a
stratified sample of 150 records and a 100-line entity sample; her corrections are in
`annotation/expert_review/` and are applied on every run. Of the 1,180 records, 149 are marked
`human-gold`; the other 1,031 are drafted and automatically checked only. Please keep this in mind
when you use the records.
