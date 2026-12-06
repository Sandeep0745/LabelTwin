# Usability study: facilitator guide

Read quoted lines as written. Do not explain the app, hint, or react to answers ("great", "hmm").
Keep the participant's screen in view; write what you see while it happens.

## Before the participant arrives

- [ ] `uv run python scripts/dev.py seed`; API and web app running; browser signed out on the home page.
- [ ] Task cards printed or ready to show one at a time; credentials card ready (local password, not in the repo).
- [ ] Stopwatch; observation sheet with participant code (P1…P5) and `provenance` (GENUINE or PILOT).
- [ ] If recording the screen: consent asked first; file stored outside the repository.

## Welcome (3 min)

> "Thanks for helping. We're testing a prototype, not you. I'll give you some short tasks on cards.
> Please think aloud: say what you're looking for and what you expect. I can't help with the tasks
> themselves, because we want to see where the application is unclear. If you'd normally give up,
> just say so; that's useful for us. Your actions, ratings and comments may appear in our hackathon
> report without your name. Is that OK? You can stop at any time."

Record consent, role, experience (`none`/`some`/`professional`), prior exposure.

## During each task

Hand over the card: > "Here's the next task. Time starts when you begin reading."

Stop the clock when the participant says they're done, gives up, or reaches the cap
(`PROTOCOL.md` §4): > "Let's stop there; that's helpful."

Then ask the SEQ (write the number):
> "Overall, how easy or difficult was that task, from 1, very difficult, to 7, very easy?"

### Allowed prompts (not counted as assists)

| Situation | Say only |
|---|---|
| Silent for 15 s or more | "What are you thinking?" / "What are you looking for?" |
| Asks "is this right?" | "What would you expect to see if it were?" |
| Asks what something means | "What do you think it means?" (log `LABEL_UNCLEAR`) |
| Says they're done | "What's your answer?" (record it verbatim) |

### Assists (log each one as `ASSIST_GIVEN`, with what you said)

Give an assist only when the participant is completely stuck for about 60 s **and** a later task
depends on this one. Use the smallest step: point to the area of the screen first, then name the
control, then do it for them. The task outcome becomes `SUCCESS_ASSISTED` (or the task fails).

**Blocking dependencies:** T3 and T4 need an affected label from T1. If T1 fails, set up the change
yourself (Impact view: SKU `CVC-7020-20-3L`, fact `mri_safety`, value `MR Conditional`, then
Simulate, then commit) and mark T1's outcome honestly.

## What to watch for (do not mention these to the participant)

These are the places the team suspects may cause trouble (`EVIDENCE-SUMMARY.md` §7). Watch them
neutrally: a hypothesis that does **not** happen is as important to record as one that does.

| Task | Watch |
|---|---|
| T1 | How they find the Impact view; whether they change only CVC-7020-20-3L or use the all-SKU "Run Demo A" button instead; how they enter the value; whether they understand Simulate is read-only; which of the two result panels they read as "the answer" |
| T2 | Where they look for the reason; whether rule names/clauses mean anything to them |
| T3 | Whether they see the order "commit impact, then draft"; what "ECO" means to them; whether they find the redline |
| T4 | Whether they find how to switch users; reaction to re-entering the password; whether the release gate's messages explain what is missing |
| T5 | Whether they find Judge mode; whether they can say *why* the release was refused |
| T6 | Whether "evidence pack" and "Verify chain" match what they were looking for |

## Questionnaire (2 min)

Give `questionnaire.md` part B (SUS) on paper; no discussion while they fill it in.

## Interview (5 min)

Ask in this order. Follow up only with "Can you say more?" or "Can you show me where?".

1. "Walk me through what you just did, in a few sentences."
2. "What, if anything, slowed you down or confused you?"
3. "Was there a moment where the application did something you didn't expect?"
4. "Was anything missing that you looked for?"
5. "Which part, if any, would you actually want in your own work? Why?"
6. "If you could change one thing, what would it be?"
7. (only for people with labelling/QA experience) "How does this compare with how label changes are handled where you've worked?"

Write answers in the participant's words in `questionnaire.csv` (`open_*` columns) or as
`observations.csv` rows (`task = INTERVIEW`).

## Close

> "Thank you, that was really useful. Please don't discuss the tasks with anyone else taking part."

Type up the sheets within 24 hours (`PROTOCOL.md` §6).
