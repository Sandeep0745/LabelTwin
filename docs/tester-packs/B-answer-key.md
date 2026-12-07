# Tester B: write the v2 answer key

**Time:** about 2–3 hours. **Do not open or run the LabelTwin app until you have handed this in.**

## What this is for

LabelTwin is tested on 22 recorded label changes ("change events"). For each one, the system says
which labels are affected. To score it fairly, someone who did not build it must write down, by
hand and in advance, which labels **should** be affected. That is the answer key. You are writing
version 2, which counts any change to what is **printed** on the label.

## Background in 5 lines

- One product family: a catheter, 4 sizes (SKUs) × 2 pack levels (unit pouch, shelf carton).
- Markets: US (English) and EU (English, German, French). So 32 label variants, named like
  `CVC-7020-20-1L:unit:US-en`.
- What each label must show comes from 10 rules; each rule says when it applies and what it adds.
- A change event changes a product fact (e.g. "this SKU is no longer prescription-only") or a rule.
- You decide which of the 32 variants' printed labels would change, and why.

## Files you may read (and only these)

| File | What it is |
|---|---|
| `data/oracle_manifests/change_events_v2_TEMPLATE.yaml` | **The file you fill in.** The definition of "affected" is at the top. |
| `data/curated_rules/rules/*.yaml` | The 10 active rules (when they apply, what they require). |
| `data/synthetic_products/cvc-7020.yaml` | The product facts per SKU. |
| `data/templates/unit.yaml`, `shelf.yaml` | What a unit and a shelf label print, in which order. |
| `data/baseline_labels/revision_c.yaml` | The labels as they are now (revision C). |
| `docs/answer-key-v2/README.md` | Short instructions. |

**Do not read:** `change_events_v1.yaml` (the old key), anything in `artifacts/`, or the app.

## Steps

1. Read the definition at the top of the template.
2. For each event (CE-01 … CE-22), replace `expected_printed: TO_FILL_BY_PREPARER` with a list:
   ```yaml
   expected_printed:
     - variant: <SKU>:<pack>:<market>-<language>
       reasons: [describe the change]
   ```
   A selector is fine for many variants, e.g. `variant: "all :US-en"`. Use `[]` if nothing changes.
   Short reasons in your own words.
3. Set `status: FILLED` and `author:` to your role (e.g. "QA intern, independent of the project").
4. Save as `data/oracle_manifests/change_events_v2.yaml`.
5. Where you were unsure, add a YAML comment (`# unsure: ...`). Never look up the answer.
6. Scoring convention (fixed before you start): if a variant counts only because a required
   element's *justification* changes while the printed artwork stays identical, list it with the
   reason `justification only (no reprint)`. If a change would block release without a clear new
   print, list it with the reason `release blocked (no determinate print)`. Both still count as
   affected; the tag lets physical reprints be reported separately.

## Hand back

`change_events_v2.yaml` and this line, signed and dated:

> I did not write LabelTwin's rules, compiler or first answer key. I wrote this key myself from the
> files listed, without running LabelTwin or seeing its outputs.
> Role: ______ Date: ______

After you hand it in, the team freezes it (a git commit) and scores the system against it once.
Every disagreement is published, including the ones where the system was right and you were not.
