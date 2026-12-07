# Answer key v2 (printed-label definition): kit for an outside preparer

**Status: TEMPLATE, not filled.** Nothing here is a result.

## Scope
Use the printed-label definition supplied in the template. Record each affected variant and its
reason. (Why v2 exists is explained to the team in `context/benchmark.md` §14; preparers should not
read it before handing in the key, because it names events and counts.)

## Who
Someone who did **not** write the rules, the compiler or key v1 (so not the AI assistant and not
the project author). Record name, role, date and independence in `preparer.yaml` next to the key.

## How (about 2-3 hours)
1. Read `data/oracle_manifests/change_events_v2_TEMPLATE.yaml` (definition at the top).
2. For each of the 22 events, decide from the rule files, product facts, templates and baseline
   labels which variants' printed labels change, and why. Do not run the app or open
   `artifacts/evaluation/`; do not read v1's `expected` blocks.
3. Replace every `TO_FILL_BY_PREPARER`; set `status: FILLED`, `author`.
4. Save as `change_events_v2.yaml`, commit it (the commit is the freeze), then tell the team.
5. The team scores it once and publishes every disagreement, misses included, beside v1.
