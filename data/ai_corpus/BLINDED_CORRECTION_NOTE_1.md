# Blinded AODCL cases v1: correction note 1 (BL-04 'known risk' note)

**Date:** 1 Dec 2026 · **Found by:** Awnikant Ajay, H-6 peer review (finding B-1),
`docs/reviews/2026-12-01-awnikant-ajay-answer-key-and-ai-cases-review.md` · **Accepted by:** the
project author, 1 Dec 2026 · **Written by:** Claude

## What is wrong

`blinded_v1.yaml`, case BL-04, field `why`, says: "Known risk: the saved snapshot shows the
quotation marks around the words as U+FFFD, so an exact-quote span that includes them may fail
the evidence gate."

That is incorrect. `data/sources/eu-mdr-2017-745.json` contains **0** U+FFFD characters; the
quotation marks around 'custom-made device' are U+2018 and U+2019 (curly quotes), checked
1 Dec 2026. The note was most likely written from a Windows console that could not display curly
quotes.

## What this note does and does not change

- `blinded_v1.yaml` is **not edited**; its frozen hash (`BLINDED_FROZEN.json`) stays valid.
- Case BL-04's category, expected outcome and scoring are unchanged.
- If a live run fails BL-04 at the evidence gate, the U+FFFD explanation must not be given as the
  cause; look at the actual span instead.
- Earlier reported results (benchmark.md §12, §12.1) are unaffected: they did not rely on this note.
