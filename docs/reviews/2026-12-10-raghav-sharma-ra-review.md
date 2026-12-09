# Regulatory affairs review of the 18 rules (10 Dec 2026)

**Source document:** `2026-12-10-raghav-sharma-ra-review-report.pdf` (8 pages), the answer to `docs/ra-review/RA_REVIEW_PACKET.pdf`
(18 rules, 12 open questions, wording). Supplied by the project author on 10 Dec 2026.

## Who, as stated in the report

| | |
|---|---|
| Reviewer | Raghav Sharma |
| Role | Regulatory Affairs Associate |
| Experience | 8 years |
| Scope reviewed | All 18 rules, 12 open questions, one prototype change-impact finding, a translation review |
| Declaration (the reviewer's words) | "a preliminary regulatory review of a student prototype with synthetic data; it is not a certification of any device or label" |

**Not stated in the report, so not recorded here:** the reviewer's employer, whether the reviewer is independent of the project team,
the time the review took, the markets the reviewer knows best, and a signature or date (the packet's `04-SIGN-OFF.md` form was not returned
as such). The repository's author recorded the role and experience as given; neither has been verified by anyone else.

**How the review is recorded.** The report is kept as it came. No rule file was changed and no rule's `review` block was edited: the
reviewer's decisions are *Change* for 13 rules and *Accept in limited scope* for 5, so none of them is "approved" in the sense the rule
files use. Editing a rule file would also change its content hash, which the frozen benchmark depends on.

## Part 1: the answer sheet, as written

Codes: Y = correct, N = needs correction, ? = further verification required. Decision: A = accept within documented prototype scope,
C = change, R = reject. (Letters transcribed from the PDF.)

| # | Rule | Scope | Requirement | Exceptions | Citation | Decision |
|---|---|---|---|---|---|---|
| 1 | EU-CE-MARK | N | N | N | Y | C |
| 2 | EU-LOT-NUMBER | Y | N | Y | Y | C |
| 3 | EU-SINGLE-USE | Y | N | Y | Y | C |
| 4 | EU-STERILE-INDICATION | Y | Y | Y | Y | A |
| 5 | EU-UDI-CARRIER | N | N | N | N | C |
| 6 | US-MFR-NAME-PLACE | Y | N | N | Y | C |
| 7 | US-MR-CONDITIONAL-DEMO | Y | ? | ? | Y | C |
| 8 | US-MR-UNSAFE-DEMO | Y | N | Y | Y | C |
| 9 | US-RX-ONLY | N | Y | N | Y | C |
| 10 | US-UDI-LABEL | Y | N | Y | Y | C |
| 11 | EU-AUTHORISED-REP | Y | Y | Y | Y | A |
| 12 | EU-CUSTOM-MADE | Y | Y | Y | Y | A |
| 13 | EU-DEVICE-NAME | Y | Y | Y | Y | A |
| 14 | EU-MD-INDICATION | N | N | N | Y | C |
| 15 | EU-MFR-NAME-ADDRESS | Y | Y | Y | Y | A |
| 16 | EU-PACKAGE-CONTENTS | N | N | N | Y | C |
| 17 | EU-USE-BY-DATE | ? | N | ? | Y | C |
| 18 | US-DATE-FORMAT | N | N | N | Y | C |

**Totals:** 18 rules; accept in limited scope 5; recommended changes 13; rejected 0. The reviewer's note: marking 13 rules "Change" "does not
mean they are completely wrong. Many are workable for the fictional catheter family", but as general rules their applicability,
alternative representations and exceptions must be improved. The **citation** column is Y for 17 of 18 rules (EU-UDI-CARRIER: N, the
Annex VI source excerpt is missing).

## Part 2: the reviewer's comment on each rule

1. **EU-CE-MARK:** add an investigational-device exception; require the notified body number only where applicable.
2. **EU-LOT-NUMBER:** accept equivalent text representations; add separate serial-number validation; verify the identifier against approved product data.
3. **EU-SINGLE-USE:** the single-use indication is correct; requiring both text and symbol should be classed as company policy, not a universal legal obligation.
4. **EU-STERILE-INDICATION:** applicability and sterilization-method checks are appropriate; add separate sterile-packaging integrity instructions.
5. **EU-UDI-CARRIER:** include investigational-device exemptions, packaging-level exceptions and conditional UDI-PI requirements; add the missing Annex VI source excerpt.
6. **US-MFR-NAME-PLACE:** support manufacturer, packer or distributor information, including relationship statements and applicable address exceptions.
7. **US-MR-CONDITIONAL-DEMO:** verify that actual approved MRI safety conditions exist in the IFU; a reference to the IFU alone is insufficient evidence; keep its guidance-based classification.
8. **US-MR-UNSAFE-DEMO:** accept textual or symbolic representations; clearly distinguish FDA guidance from mandatory regulation.
9. **US-RX-ONLY:** account for the surgical-instrument exception; add a separate method-of-use requirement.
10. **US-UDI-LABEL:** verify individual production-identifier values against printed information; account for Class I and PI exemptions and UPC alternatives.
11. **EU-AUTHORISED-REP:** name and registered business address are appropriate; verify the representative's identity against approved master data.
12. **EU-CUSTOM-MADE:** the English wording is appropriate; verify device classification and obtain multilingual wording review before activation.
13. **EU-DEVICE-NAME:** the name or trade name satisfies this specific requirement; add separate identification and intended-purpose checks.
14. **EU-MD-INDICATION:** support an appropriate medical-device indication rather than mandating only the MD symbol; handle investigational devices separately.
15. **EU-MFR-NAME-ADDRESS:** appropriate for the packaged-device scope; support registered trade names and trademarks.
16. **EU-PACKAGE-CONTENTS:** do not automatically exempt all unit pouches; verify necessary package contents, product identification and intended-purpose information.
17. **EU-USE-BY-DATE:** determine applicability from approved shelf-life data; accept unambiguous year-month representations; implement a manufacturing-date fallback.
18. **US-DATE-FORMAT:** separate mandatory date-format validation from date-presence policy; support other printed dates and applicable exceptions.

## Part 3: the 12 open questions, as answered

1. **EU-PACKAGE-CONTENTS:** *partially correct.* Reasonable for a clearly identifiable single-device pouch, but the regulation has no blanket exemption for unit pouches; check quantity wherever necessary, verify name, REF, size and configuration, add an intended-purpose check where the purpose is not obvious.
2. **EU-DEVICE-NAME:** *correct within prototype scope.* 23.2(a) requires the name or trade name, not both; the header is sufficient if it shows the correct approved name legibly. Change: validate the rendered name against the approved product master.
3. **EU-CUSTOM-MADE:** *correct, subject to classification and wording verification.* The German and French terminology appears in the official language versions. Change: activate only when the product genuinely meets the definition of a custom-made device.
4. **EU-USE-BY-DATE:** *partially correct.* YYYY-MM-DD is acceptable when unambiguous, but the MDR requires at least year and month; do not present the full date as universally mandatory. Support YYYY-MM and YYYY-MM-DD; validate against shelf-life data; add manufacturing-date validation when no use-by date is indicated (Annex I 23.2(j)); cross-check against barcode data.
5. **US-DATE-FORMAT:** *needs correction.* 21 CFR 801.18 specifies the format of dates when they appear; it does not independently require an expiry date. Split into US-DATE-FORMAT and a separate expiry-presence policy rule.
6. **EU-AUTHORISED-REP:** *correct within the packaged-device scope.* The clause does not mandate a particular authorised-representative symbol. Change: validate the approved representative's identity, address and the symbol version if a symbol is used.
7. **EU-MD-INDICATION:** *partially correct.* The indication is required but the MD symbol is not the only permissible way; devices intended exclusively for clinical investigation need specific wording. Add an `investigational_device` attribute; support text or validated symbols.
8. **EU-CE-MARK:** *needs correction.* The logic depends mainly on `custom_made_device`; the investigational-device exclusion is acknowledged in the packet but not in the rule condition. Applicability should come from device classification and conformity-assessment route (the reviewer's table: Class I without notified body: CE mark yes, notified body number no; with notified body: both; custom-made: generally neither; clinical investigation only: generally neither). Add attributes for classification, conformity status, investigational status and notified-body applicability.
9. **US-RX-ONLY:** *correct but incomplete.* 21 CFR 801.109 also addresses method of application or use and has a surgical-instruments exception. Add a US-RX-METHOD-OF-USE rule and model the exception.
10. **EU-STERILE-INDICATION:** *correct but additional requirements are missing.* MDR Annex I 23.3(j) and 23.4 also address damaged or unintentionally opened sterile packaging and the related IFU instructions. Add validation for sterile-packaging instructions and approved IFU references.
11. **Electronic IFU:** *partially correct but significantly incomplete.* The professional-use, foreseeable lay use and UDI-database points are broadly correct; the amended eIFU regulation contains further conditions, including documented risk assessment and paper-copy availability. The reviewer's capability table: retain the professional-user check; require paper IFU for foreseeable lay use; add validation for documented risk assessment; model paper IFU on request within the deadlines; add website-availability checks; verify IFU version control; add market-based language validation; retain and verify website/UDI-database information.
12. **Missing requirements (priority as given):** manufacturing date when use-by date is absent, MDR 23.2(j), High; special storage and handling, 23.2(k), High; immediate warnings and precautions, 23.2(m), High; damaged sterile-packaging instructions, 23.3(j), High; serial-number validation, 23.2(g), High; device identification and intended purpose, 23.2(b), High; UDI-DI reassignment after qualifying changes, MDR Annex VI Part C 3.9, High; US method of application or use, 21 CFR 801.109(b)(2), High; importer information on permitted documentation, Article 13(3), Medium; market-specific language requirements, Article 10(11), Medium; investigational-device indication, 23.2(q), Medium; reprocessed single-use device information, 23.2(o), Conditional.

## Part 4: the one major problem the reviewer identified

**UDI-DI reassignment on a sterile-status change (Timing Study Task C, CE-09).** Task C changes the family from sterile to non-sterile. The study's
expected output removes the sterilization-related elements. The reviewer states that under EU MDR Annex VI, Part C, Section 3.9 a change in
packaged sterile status is a qualifying condition that requires a **new UDI-DI**, asks that the codebase be checked for whether such a trigger
exists, and says that if the timing study has begun, the frozen answer key must **not** be altered silently: run a separately versioned study
for the corrected workflow instead.

**What the repository shows (checked 10 Dec 2026):** there is no rule or trigger for UDI-DI reassignment (`grep` of the packages, data and docs
finds only the citation "Annex VI Part C" on EU-UDI-CARRIER). The frozen answer key and the 8 completed Task C/D sessions were scored against
the key as it was; **the key was not altered.** The repository does not hold the text of Annex VI, so the section number the reviewer gives
(3.9) was first recorded as stated; on 10 Dec it was checked against the consolidated EUR-Lex text and **is correct**
(`data/sources/eu-mdr-annex-vi-part-c.json`).

## Part 5: translation review

The reviewer's preliminary check of the wording: English "Rx only", "Single use only. Do not re-use.", "Sterile. Sterilized using ethylene oxide.":
correct or appropriate. German "Nur zum Einmalgebrauch. Nicht wiederverwenden.", "Steril. Sterilisiert mit Ethylenoxid.": linguistically
appropriate. French "À usage unique. Ne pas réutiliser.", "Stérile. Stérilisé à l'oxyde d'éthylène.": linguistically appropriate. "Sonderanfertigung"
and "Dispositif sur mesure": appropriate terminology. Greek "Μόνο για μία χρήση. Μην επαναχρησιμοποιείτε." and "Αποστειρωμένο. Αποστειρώθηκε με οξείδιο του αιθυλενίου.":
linguistically appropriate. "LOT": recognizable, subject to symbol requirements. The reviewer's disclaimer: "These are preliminary language
checks, not professional medical translation approvals. Keep the unreviewed translations pending until appropriately validated."

## What this means for the repository

| Finding | What the repository does now | Status |
|---|---|---|
| 5 rules accepted in limited scope, 13 to be changed | Recorded here; rule files unchanged; item-by-item status in the response record | 1 done in part, 3 partly satisfied already, 9 open |
| UDI-DI reassignment on sterile-status change | Not implemented; Task C key not altered | OPEN: needs a rule, and a separately versioned study |
| Missing requirements (12 listed) | Recorded here | OPEN |
| EU-CE-MARK, EU-MD-INDICATION, EU-UDI-CARRIER need investigational-device logic | Not modelled | OPEN |
| US-DATE-FORMAT to be split into format and presence rules | Split into two proposed rules on 10 Dec (`docs/reviews/2026-12-10-raghav-sharma-ra-review-response.md`); the format rule stays classed `demo` because of an engine limit | DONE IN PART |
| Translation check | The reviewer calls the DE/FR/EL wording appropriate but not a translation approval | Wording stays DRAFT_PENDING_REVIEW where it is a draft; the reviewer's note says keep unreviewed translations pending |
| eIFU: further conditions | `labeltwin.eifu` encodes three provisions only (stated in its docstring) | OPEN |
