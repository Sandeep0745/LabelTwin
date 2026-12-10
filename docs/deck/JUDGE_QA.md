# Twenty hard judge questions, answered from the evidence (10 Dec 2026)

Every answer names its file. Re-check all numbers with `uv run python scripts/verify_claims.py`.

**1. Your 100% is on a benchmark you wrote. Why should we believe it?**
You should believe only what it shows: the answers were frozen and hashed before the run (`artifacts/evaluation/20261122-ccbe61b-20261122-heldout`),
so we could not tune afterwards. It does not show the key is right. The same author wrote key, faults and checker (`docs/EVIDENCE.md`, first section).
The fix is an outsider-written key; the kit is ready (`data/independent_challenge/`), the result is not.

**2. 191/192 or 192/192?**
191/192 is the frozen result. One removed lot number was still printed beside the barcode. After a fix, later runs gave 192/192 (22 Nov post-hoc, commit 88b8692; 6 Dec, e680a43). We quote 191/192.

**3. Why did artwork comparison pass only 24 of 54 correct labels?**
It flags any difference from the last approved artwork. 30 correct labels had legitimately changed (24 shelf-life, 6 MR), so it flagged all of them (`ci_summary.json`, `B1_flags_on_clean_by_context`). It is a generic baseline, not a commercial product.

**4. Precision, recall, F1?**
Defects: TP 191, FN 1, TN 54, FP 0. Precision 100%, recall 99.5%, specificity 100%, F1 99.7%. Impact: 262 of 262 labels found, 0 extra.

**5. Why are the 8 US labels unchanged after the radiation change?**
None of the 4 encoded US rules depends on the sterilisation method, so no US artwork element changes. That is a limit of our rule scope, not a regulatory conclusion. The same run flags the US instructions-for-use sterile-barrier section, and an RA reviews whether US submissions or GUDID data are affected (`artifacts/e2e/*/record.json`).

**6. Does EO → radiation need a new UDI-DI?**
The tool does not decide it. The method is not one of the elements listed in MDR Annex VI Part C 3.9, but the general clause about misidentification may apply. The check now returns REVIEW_REQUIRED on all 8 packs and never invents a GTIN (`packages/labeltwin/udi_di.py`, key v2). Until 10 Dec it said "not flagged"; we changed this because a silent "no" was not justified.

**7. What did the outside RA reviewer say, and did you fix it?**
Of 18 rules: 5 accept, 13 change, 0 reject, plus 12 missing requirements (25 findings). 5 are implemented with tests, 3 were already disclosed in part, 17 are open, and 0 have been confirmed by the reviewer. The re-confirmation packet has blank decision fields (`docs/reviews/2026-12-10-reconfirmation-packet.md`).

**8. Is the AI layout designer good enough?**
Not yet by our own target. The completed run with prompt v4 (10 Dec, live Gemini 2.5 Flash) met 7 of 10 wishes, as v3 did; our target was 8.
- 2 wishes were met on the first try. The standard template met 4 and a fixed search met 2.
- The missed wishes are C1, C3 and C9.
- All 10 layouts the checks accepted kept every required element and passed a second check from their saved description.

The wishes came from an outside student, but the developer read them first (`artifacts/evaluation/20261210-001315-everyday-layouts-LIVE`).

**9. What stops the AI from releasing a bad label?**
AI output is only a proposal. Fixed checks verify every file, and release needs RA and QA to sign the same file hash with Ed25519. In the recorded run, a stale hash was refused (STALE_ARTIFACT) and the RA account was refused at the QA step (WRONG_STAGE).

**10. Does it work without AI or internet?**
Yes. The whole test suite runs with AI and network off (1,145 passed). An integration test blocks sockets during an end-to-end release.

**11. Show one complete run.**
Run `chg-20261210-abb736a1`:
- The sentence was read by a saved model answer.
- The commit was refused because the radiation wording didn't exist yet.
- An RA approved EN/DE/FR wording.
- 24 labels were found, and revision `rev-515f3c0481` was verified.
- RA and QA signed hash `sha256:0750136c…`, and it was released as `eco-20261210-abb736a1`.
- The audit chain was verified.

`tests/integration/test_e2e_radiation_record.py` reproduces it; the sign-offs are test accounts, not a human review.

**12. Is the barcode block real or caused by other missing approvals?**
Both are recorded. The copy with one wrong check digit has exactly one blocking verification finding, UDI_INVALID; the released original has none. The sandbox copy also lacks signatures (by design it can never be signed), and those reasons are listed separately in the record.

**13. Have you tested printed labels with a phone?**
No. All photo results use simulated damage. A printable kit and protocol are ready (`docs/physical-test-kit/`).

**14. Symbol recognition on turned pictures?**
On 9 Dec it found 17 of 26 symbols at 3 degrees. A deterministic deskew step was added: it measures the tilt from the text lines, straightens the picture, then maps boxes back. On the same 8 labels it now finds 26 of 26 at 3, -5 and 8 degrees and with all damage combined; without deskew it finds 17, 17, 11 and 20 (`artifacts/symbol_detection/20261210-002738` vs `-001442-NO-DESKEW`). There were no extra false hits, and all 9 blanked symbols stayed unreported. The pictures are simulated damage of our own renders, not photos.

**15. The timing study is 4 people. What can it show?**
That on one 24-label task, all 4 testers were faster with the tool: median 38.5 to 14.5 minutes. They missed 1 label instead of 26. It cannot show industry-wide savings. The files were compiled by the author, and the facilitator was not recorded.

**16. Cost savings?**
They are modelled, not measured. Base case ₹3.35 lakh to ₹0.80 lakh per year, using the study's step times. Redraw and approval minutes are assumed. AI, hosting, integration and validation costs are excluded (`artifacts/cost_model/`).

**17. Is this Part 11 compliant?**
No claim is made. The signatures are a "Part 11-style demonstration control (not a validated e-signature)", which is the app's own wording in each approval record.

**18. Does it scale?**
On one family cloned to 1,000 SKUs (8,000 labels), finding every affected label took a median of 12.9 s and at most 13.3 s, with exact counts. This covers impact analysis only, not rendering or approval.

**19. Can a regulation change activate a rule by itself?**
No. Proposed rules enter only through `rule_add` after a recorded review. A changed or unreviewed rule file is refused (`tests/integration/test_bl01_demo.py`).

**20. What would you need to deserve 97?**
Four things:
- An outsider-written answer key on a second device family.
- The RA reviewer's decisions on the packet.
- Real printed and photographed labels.
- An AI layout run that meets the target (today 7/10).

None of these can be produced by our team alone.
