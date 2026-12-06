# Independent challenge: instructions for the preparer (review fix 5)

Thank you for helping. You will write test cases for LabelTwin, a student prototype that works out
which medical-device labels a change affects and checks label artwork. Its rules and its first
test set were written by the people who built it. **Your job is to test it independently**: a
second (fictional) product family, changes you choose, and what YOU expect, written down and
frozen before LabelTwin is run. Where you and LabelTwin disagree, both views are published.

**Who can do this:** anyone who did not write or review LabelTwin's rules or its fault generator
(so not Pranjal Tyagi and not the AI assistant). You do not need regulatory training, but say what
your background is. **Time:** about 3–5 hours. Everything is synthetic; no real device or data.

## The rules of the exercise

1. **Do not run LabelTwin on your cases before they are frozen**, and do not look at its outputs
   (the app, `artifacts/`, test results). Your expectations must come from the rules and the
   official text, worked out by hand.
2. You MAY read: this folder, `GLOSSARY.md`, `docs/citation-review.md` (each rule next to the
   official clause), the rule files in `data/curated_rules/rules/`, the official excerpts in
   `data/sources/`, and the FORMAT of `data/synthetic_products/cvc-7020.yaml` and
   `data/baseline_labels/revision_c.yaml`. Do not copy that family; invent a different one.
3. Expect "what LabelTwin's rules say", not "everything the law requires": LabelTwin only knows
   its 10 rules. If you think a rule is wrong or missing, write it in `why`; that is valuable too.
4. Once frozen, the files are never edited. If you later change your mind, say so in a new note;
   the frozen expectation is what is scored.

## Steps

1. **Create your folder** (someone on the team can run this for you):
   `uv run python scripts/independent_challenge.py init <your-family-id>`, for example
   `init piv-3100`. It copies the four template files into `data/independent_challenge/piv-3100/`.
2. **preparer.yaml**: your name, role, context, date, the two statements (set both to `true` only
   if they are true), and what you read.
3. **family.yaml**: a second fictional device family. 2–4 SKUs, each with a unit and a shelf pack
   and valid GTINs (prefix `0614141`; `check` tells you a wrong check digit). Keep
   `fact_vocabulary` exactly as it is. Choose facts that make the rules interesting (for example a
   non-sterile SKU, a different sterilisation method, MR Conditional, not lot-controlled).
4. **baseline.yaml**: what each group of labels (US unit, US shelf, EU unit, EU shelf) carries
   TODAY, one line per element. You may build in imperfections (a missing element, an element no
   rule requires); note them.
5. **cases.yaml**:
   - `baseline_closure`: what is wrong with today's labels before any change, per group.
   - `change_cases`: changes and their expected effect. **At least 3 distinct changes must create a
     new requirement** (`creates_new_requirement: true`): for example a SKU becoming MR
     Conditional, a sterile SKU becoming lot-controlled, or a rule version that removes an
     obligation (that one retires, so it does not count as "new"). Add others freely.
   - `artwork_cases`: one variant, one fault, BLOCKED or PASSES. **At least one
     `WRONG_SYMBOL_IMAGE`** (correct caption, another symbol's picture). Add a couple of `NONE`
     controls you expect to PASS, and any other faults from the glossary.
   - Every case needs a `why`: the rule or clause and the fact behind your expectation.
6. **Check** (structure only; it never runs a case, so it cannot reveal an answer):
   `uv run python scripts/independent_challenge.py check <your-family-id>`. Fix what it lists.
7. **Freeze**: `uv run python scripts/independent_challenge.py freeze <your-family-id>`. This writes
   `FROZEN.json` with the hash of your four files. Then the team commits the folder to git, so the
   freeze is on record before anything runs.
8. **Run** (the team does this after the commit):
   `uv run python scripts/independent_challenge.py run <your-family-id>`. It refuses if any file
   changed after freezing, then writes `artifacts/independent/<run>/results.md`: one table with who
   prepared the cases, what you expected, what LabelTwin found and where you disagree.

## What is published

The one-page table, unedited, beside (never merged into) the original benchmark, misses
included. Your name and role appear as you wrote them in `preparer.yaml`.
