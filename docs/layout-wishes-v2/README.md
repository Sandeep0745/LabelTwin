# Layout wishes v2: a blind test of AI label design (pre-registered)

**Status: KIT, no wishes collected.** Written 9 Dec 2026, after prompt `label-layout-4` was
finished. The prompt, the checks and the renderer are frozen from now until the run below; any
change goes under "Deviations" with its date and reason.

## Why

Scorecard D2 (`docs/scorecard.md`) was measured on the 10 wishes of `data/ai_corpus/everyday_v1.txt`
part C: 7 of 10 followed with live `gemini-2.5-flash`. That test was **not blind**: the prompt was
improved after seeing answers to some of those wishes, and the two new layout choices (emphasis and
bottom, ADR-051) were added because of three wishes the app could not follow (C3, C6, C9). A
repeat on the same 10 wishes can only show that the new choices work. A fair measure needs wishes
nobody on the project has seen.

## Steps (in this order)

1. **Writer.** One person outside the project, who has not seen the app, writes 10 wishes for the
   label in `wishes_v2.txt` (format below), each with "What I should see". They may look at the
   printed standard label (`standard_label.png`, the German EU pouch of CVC-7020-15-1L) only.
2. **Lock.** Before anyone else reads the file: record its SHA-256 here under "Locked file", and
   commit it.
3. **Tests.** The developer writes one fixed test per wish from "What I should see" only, in the
   style of `WISHES` in `scripts/everyday_layouts.py`, and commits them **before** any model call.
   A wish that asks for something the app cannot do (for example a new word, a colour, a smaller
   element) keeps its test: it counts as not followed.
4. **Run once.** The live run, at most 3 calls per wish (30 in all), with the user's OK. Every answer
   is saved and replayed afterwards; no prompt change between the lock and the run.
5. **Report.** Followed out of 10, by the standard layout, the fixed search (no AI) and the AI loop;
   every accepted layout passes the checks; every wish not followed with its reason. The result is
   reported whatever it is.

## Format of `wishes_v2.txt`

```
W1. Wish: <one or two sentences, in your own words>

What I should see: <what is on the finished label if the wish is followed>
```

Then: the writer's name or role, the date, "Did you see the app or its code before writing? Yes or
No", and "Did you use any AI tool? Yes or No".

## Pass mark (fixed now)

At least 8 of 10 followed, 0 accepted layouts that fail a check, and the AI loop ahead of the fixed
search. Below that, D2 stays NOT YET.

## Locked file

None yet.

## Deviations

None yet.
