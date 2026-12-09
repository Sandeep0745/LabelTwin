# Timing study v2: the two tasks (chosen 9 Dec 2026, before any session)

Chosen from cycle-time run `artifacts/cycle_time/20261209-142311` by the rule in PROTOCOL.md:
held-out events with the same number of affected labels and element changes that both complete
the full cycle in the app.

| Task | Event | Change | Labels affected | Element changes | Full cycle in the app |
|---|---|---|---|---|---|
| C | CE-09 | The family is no longer supplied sterile (`sterile: false`) | 24 | 24 | yes, 24 drawn and checked |
| D | CE-13 | New EU notified body number (`eu_notified_body_id: NB-DEMO-1111`) | 24 | 24 | yes, 24 drawn and checked |

Both are three times the size of the v1 tasks (8 labels), closer to the case study's "30+ labels"
per change. C removes elements and D changes a value, so the tasks differ in kind; the crossover
puts each task in both arms twice, so a task difference does not favour one method.

Not chosen: CE-07, CE-10 and CE-21 (24 labels, but 48-72 element changes, too long for a 60-minute
cap by hand); CE-08 (stops at WORDING_MISSING until a person approves the radiation wording);
CE-11 and CE-22 (32 labels).

The facilitator prepares the change notices and redline sheets from these two events and the
frozen answer key, in the same format as v1. Before the sessions, `scripts/timing_study.py` must be
extended for these events (it is fixed to v1's tasks A = CE-04 and B = CE-12 today). Reviewers
never see this file.
