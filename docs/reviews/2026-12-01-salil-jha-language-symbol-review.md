# Review record: language and symbol review, gap #5 (1 Dec 2026)

**Backlog items:** H-3 (EN/DE/FR phrase wording) and H-4 (symbol reference numbers).
**Recorded by:** Pranjal Tyagi on  1 Dec 2026, from the file
`LabelTwin_item1_language-symbol-review_2026-12-01.md` supplied by Salil Jha.
**Status of the record:** the project author confirmed on 1 Dec 2026 that this is Salil Jha's
real response and instructed that it be recorded as human evidence for gap #5; fields not given
are treated as not given.

## Reviewer

| Field | Answer |
|---|---|
| Name | Salil Jha |
| Background | Undergraduate engineering student (college student) |
| Role in the project | Peer reviewer; the project author's college mate (also reviewed the WR-83 proofs, 23 Nov) |
| Languages | English: very good. German: very good (not native). French: partial; **Google Translate used for French** |
| Independent of the project? | **No.** He was given access to the codebase (the file lists PROJECT.md, the phrase library and the rendering code as read) |
| Wrote the phrases? | No (stated) |
| Standards access | **No ISO 15223-1 or ASTM F2503 full text opened** (stated); public catalogue pages and public EU law only |
| Date | 1 Dec 2026 |
| Contact | Given to the project author; not stored in the repository (private data) |

**Disclosure.** The submitted file still contains template wording such as "generated illustrative
responses", "scenario" and "simulated" in some fields and rows. The project author states that this
wording does not apply and that the answers are Salil Jha's. This record keeps the disclosure so a
reader can judge it.

## H-3: phrase wording (his answers)

All 9 rows answered **OK (yes)**; no correction required. His optional remarks:

| # | Phrase | Lang | Text | OK? | Remark (summary) |
|---|---|---|---|---|---|
| 1 | RX_ONLY | EN | Rx only | yes | First read "Rx" as a product code; brief wording may need explanation for a general reader |
| 2 | MR_CONDITIONAL_STATEMENT | EN | MR Conditional. See the MRI Safety Information section of the Instructions for Use. | yes | Check that the IFU uses the same section title (IFU not reviewed) |
| 3 | SINGLE_USE | EN | Single use only. Do not re-use. | yes | Slightly repetitive; keep both sentences. "reuse" vs "re-use" is style |
| 4 | SINGLE_USE | DE | Nur zum Einmalgebrauch. Nicht wiederverwenden. | yes | Clear and natural |
| 5 | SINGLE_USE | FR | À usage unique. Ne pas réutiliser. | yes | Clear; meaning matches the English (Google Translate used) |
| 6 | STERILE_EO | EN | Sterile. Sterilized using ethylene oxide. | yes | Pick one spelling convention (sterilized / sterilised) |
| 7 | STERILE_EO | DE | Steril. Sterilisiert mit Ethylenoxid. | yes | Optional: "Mit Ethylenoxid sterilisiert" also reads naturally |
| 8 | STERILE_EO | FR | Stérile. Stérilisé à l'oxyde d'éthylène. | yes | Optional: typographic apostrophe (Google Translate used) |
| 9 | LOT_LABEL | EN/DE/FR | LOT | yes | Understood in all three languages as the batch identifier |

**What this establishes:** a human peer reviewer read every phrase and found the wording
understandable and natural, with no required correction.
**What it does not establish:** a qualified or independent translation review. German is not his
native language and French was checked with machine-translation help, so DE/FR stay
"not linguist-validated".

**Backlog effect:** H-3 **closed as a peer review** (like H-1: signed off by a non-independent
human). The phrase library now records `reviewer_kind: human`, reviewer Salil Jha, 1 Dec 2026, with
the limits above in each note.

## H-4: symbol reference numbers (his answers)

| # | Symbol | Reference recorded | His answer |
|---|---|---|---|
| 1 | MR_UNSAFE | ASTM F2503 | "yes", with "actual check outstanding"; catalogue metadata only |
| 2 | MR_CONDITIONAL | ASTM F2503 | "yes", with "actual check outstanding"; catalogue metadata only |
| 3 | STERILE_EO | ISO 15223-1 ref. 5.2.3 | "yes", with "actual check outstanding"; retained "pending lawful full-text review" |
| 4 | DO_NOT_REUSE | ISO 15223-1 ref. 5.4.2 | "yes", with "actual check outstanding"; retained "pending lawful full-text review" |
| 5 | LOT | ISO 15223-1 ref. 5.1.5 | "yes", with "actual check outstanding"; retained "pending lawful full-text review" |
| 6 | CE_MARK | Regulation (EU) 2017/745 Annex V | yes: Annex V is headed "CE marking of conformity" in the public EU text |

**Backlog effect:** H-4 **stays open for rows 1–5**, on the reviewer's own answer: no one has
opened ISO 15223-1 or ASTM F2503, so the reference numbers are not verified (`reference_verified`
stays false). Row 6 (CE mark, public EU law) is confirmed. The file's summary line "checked
against ISO 15223-1, ASTM F2503 … for accuracy and compliance" is not used: it conflicts with the
rows, and the project never claims compliance (CLAUDE.md §6).

## Observations he raised (kept for follow-up)

- `LOT_LABEL` approval does not show that the rendered label prints it (the renderer uses the LOT
  symbol caption).
- The family header carries an English lumen descriptor on DE/FR labels; the 9 phrases do not cover
  all printed text.
- No phrases exist for steam or radiation sterilisation (already disclosed: requirement.md M-13 R3).
