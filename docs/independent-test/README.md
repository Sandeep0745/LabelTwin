# Outside reader check

People outside the team look for mistakes on 12 labels. Then the app checks the same 12 labels, and
both results are shown side by side.

**What this is not:** an independent test of the app. An AI assistant (Claude) that also helped to
build the app chose the labels and mistakes. Independent are only the readers and the two mistakes
each of them makes up. The full independent challenge (`data/independent_challenge/`) is still open.

| Folder | Content |
|---|---|
| `send-to-testers/` | `tester-pack.zip`: the booklet (PDF) and the answer sheet (CSV). **Send only this file.** |
| `keep-private/` | Answer key, the 12 label files and `LOCK.json`. **Never send this to a reader.** |
| `returned/` | Put the filled answer sheets here, one `.csv` per person. |
| `results/` | Written by the script. Never overwritten. |

## Steps

1. Send `tester-pack.zip` to 2 or 3 people who did not work on the project. Do not give hints.
2. Save each returned sheet unchanged in `returned/`, with a different name each, for example
   `reader1.csv`. A sheet saved as `.xlsx` must be saved as CSV first (Excel: "CSV UTF-8"). Answers on
   paper or in a message: copy them into a fresh `answers.csv` word for word, and keep the original.
3. Run `uv run python scripts/outside_reader_test.py score`. It stops if a locked file changed.

## Rules fixed before any result

- The app was not run on these 12 labels before `LOCK.json` was written. `score` runs it for the
  first time, and only once at least one sheet is back.
- The app uses the same check as the Compliance Check screen (without the label-rule gap list), with
  the true lot and use-by date, and with the four added EU rules, three of which are still only
  AI-reviewed (H-13).
- **Found** means: a label with a mistake was called WRONG (app: BLOCKED). **Right item** means that the
  wrong item was also named. "Sent to review" by the app is counted apart: neither found nor OK.
- A reader who does not answer "no" to Q3 is shown, but not as an outside reader.
- Every sheet in `returned/` is counted, good or bad. Results are raw counts, never percentages.
- If the app is changed after the lock, the report says so. A miss is not repaired and then scored
  again as if it were the first run.
