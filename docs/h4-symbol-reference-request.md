# Request: check six symbol references (backlog H-4)

**For:** someone with lawful access to ISO 15223-1 and ASTM F2503 (for example a regulatory or
labelling colleague, a university library login, or a company standards subscription).
**Time needed:** about 15 minutes. **Nothing to sign; please reply with the table below filled in.**

## Background (one paragraph to send with the request)

LabelTwin is a student engineering prototype that generates and checks medical-device label
artwork using synthetic data. It shows each required symbol as a **schematic placeholder**; it
does not include or reproduce any licensed symbol artwork. The prototype records which standard
and reference number each symbol comes from. Those reference numbers were written from public
secondary sources and have **not** been checked against the standards themselves, because the
standards are paywalled. We need someone with access to confirm or correct the six numbers below.
Please do not send copies of the standard's text or artwork; the reference number and title are
enough.

## What to check

For each row: is the reference number right for this meaning, in the edition you have?

| # | Key | Meaning | Reference recorded now | Correct? (yes / no) | If no: correct reference | Edition checked |
|---|---|---|---|---|---|---|
| 1 | MR_UNSAFE | MR Unsafe | ASTM F2503 (MR Unsafe symbol) | | | |
| 2 | MR_CONDITIONAL | MR Conditional | ASTM F2503 (MR Conditional symbol) | | | |
| 3 | STERILE_EO | Sterilized using ethylene oxide | ISO 15223-1 ref. 5.2.3 | | | |
| 4 | DO_NOT_REUSE | Do not re-use | ISO 15223-1 ref. 5.4.2 | | | |
| 5 | LOT | Batch code | ISO 15223-1 ref. 5.1.5 | | | |
| 6 | CE_MARK | CE marking of conformity | Regulation (EU) 2017/745 Annex V | | | |

Row 6 is EU law, which is public (EUR-Lex), so anyone can check it; rows 1–5 need the standards.

**Reviewer:** name ______________________ · role ______________________ · date __________

## What happens with the answer (for the team)

- Each confirmed row: Claude sets `reference_verified: true` for that symbol in
  `data/approved_demo_phrases/library.yaml` and records who checked it and which edition.
- Each corrected row: the reference is fixed, the change is listed in the CHANGELOG, and the
  phrase library hash changes, so any label drafted before the fix must be re-verified.
- H-4 is closed only when all six rows are answered; until then the deck keeps the disclosure
  "symbol reference numbers not verified against the standards".
