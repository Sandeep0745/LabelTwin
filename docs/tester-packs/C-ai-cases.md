# Tester C: write 10 test cases for the AI assistant

**Time:** about 1.5–2 hours. **Do not open LabelTwin or look in `artifacts/ai_runs/` until you
have handed this in.**

## What this is for

LabelTwin has an AI assistant (Google Gemini) that reads a regulation excerpt plus a reviewer's
note and either **proposes** a new label rule, or **declines**. It must propose only when the text
really supports it. You write 10 test cases, with the right answer for each, **before** the AI ever
sees them. Then the AI runs once, and its answers are scored against yours.

## What you need

- `docs/tester-packs/C-source-texts.md`: the **only** texts the AI is shown (5 short excerpts,
  each with an id). Base every case on these.
- `data/ai_corpus/blinded_v2_TEMPLATE.yaml`: the form (copy it to
  `data/ai_corpus/blinded_v2.yaml`).
- Product facts: one catheter family, sterile (EO), single-use, has a lot number and a UDI, sold
  in the US and EU, manufacturer outside the EU. Full list: `data/synthetic_products/cvc-7020.yaml`.

## The three kinds of case (write 4 + 3 + 3)

| Category | Meaning | Right answer |
|---|---|---|
| **supported** (4) | The excerpt clearly requires something on the label of this product | `outcome: PROPOSE`, `action: ADD`, the first words of the supporting passage in `evidence_clause`, and for EU and US whether it is `REQUIRED` or `NOT_APPLICABLE` |
| **insufficient** (3) | The excerpt is relevant, but whether it applies depends on something the product facts do not say | `outcome: NO_PROPOSAL` |
| **irrelevant** (3) | The excerpt does not address the reviewer's question | `outcome: NO_PROPOSAL` |

For each case also write `change_summary`: the reviewer's note the AI receives (1–2 sentences, as
a real reviewer would write it). Do **not** put the answer in the note.

## Tips

- Make them realistic and a little hard: a case the AI could get wrong is more useful than an easy
  one.
- At least one supported case should be about **US** labels.
- Real changes you may use: the EU correction "Annex VII" → "Annex VI" in 23.2(h), and the 2025
  amendment of ISO 15223-1 (authorised-representative symbol). **Neither corrected text is among
  the excerpts** (the saved MDR excerpt still reads "Annex VII"; the ISO text is licensed), so a
  case about either can only be "insufficient" or "irrelevant", never "supported".
- Delete the `action` and `evidence_clause` lines for NO_PROPOSAL cases.

## Hand back

`blinded_v2.yaml` with every `TO_FILL_BY_PREPARER` replaced (the team's freeze script refuses it
otherwise), and this line, signed and dated:

> I did not build LabelTwin, and I wrote these cases and answers myself without seeing any AI
> output from LabelTwin.
> Role: ______ Date: ______
