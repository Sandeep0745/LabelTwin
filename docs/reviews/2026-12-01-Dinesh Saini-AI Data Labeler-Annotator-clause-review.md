# Review record: outside clause review rehearsal, 3 rules (1 Dec 2026)

**Gap:** #3, independent regulatory review (review fix 5; form `docs/independent-clause-review.md`).
**Title as submitted:** "LabelTwin regulatory review rehearsal". **Recorded by:**  from the
review text supplied by Pranjal Tyagi on 1 Dec 2026. The reviewer's text is quoted verbatim below.

## Reviewer

| Field | Answer |
|---|---|
| Name | Dinesh Saini |
| Role and experience | AI Data Labeler / Annotator , 2 years  |
| Independent of the project? (did not write or review the rules) | Yes Independent |
| Scope reviewed | 3 of 11 rules: US-RX-ONLY@1.0, EU-LOT-NUMBER@1.0, EU-STERILE-INDICATION@1.0 (★ demo rule) |
| How the 3 rules were chosen | Randomly By Context |
| Sources read | 21 CFR 801.109 (eCFR link given); EU MDR Annex I from the archived project excerpt (`data/sources/eu-mdr-2017-745.json`): "The live EUR-Lex page could not be independently retrieved during this review." |
| Whether AI assistance was used | Reviewer Doesn't told it But I think little Ai assistance Everyone Uses. |
| Date | 1 Dec 2026 |

## How to describe this review (read before using it)

- The reviewer is a AI Data Labeler / Annotator, ** labelling professional who has experience in this role **. It must be described
  as a regulatory review, an RA review or a compliance opinion.
- It covers 3 of the 11 rules; the other 8, including 5 of the 6 ★ demo rules, are unreviewed.
- The review refers to a "T200" thermometer family (prescription, lot-controlled and sterile
  changes). That family is **not in this repository**; the findings are about the rules and are
  checked against the rules below.

## Findings (reviewer's text, verbatim)

### R1 · US prescription wording: US-RX-ONLY@1.0 · 21 CFR 801.109(b)(1)

> The T200 prescription change produces "Rx only," one wording the clause permits. My concern is
> the trigger: every US device tagged rx_device=true receives the same instruction. Paragraph (b)
> expressly excludes surgical instruments. The rule also selects one of several permitted wordings.
>
> Open finding R1. Document the device population covered by the demo. Ask the reviewer how
> surgical instruments should be routed and how an already approved alternative statement should
> be handled. Test both before claiming broader applicability. Paragraph (b)(2) is outside this
> wording check.

Summary row: "The "Rx only" output is supported by the cited provision. The applicability requires
further review because the rule activates whenever rx_device=true, while paragraph (b) excludes
surgical instruments. The rule selects one permitted wording. Alternative approved wording and the
separate method-of-use requirement need scope clarification."

### R2 · EU lot identification: EU-LOT-NUMBER@1.0 · MDR Annex I 23.2(g)

> The supplied EU excerpt addresses a lot or serial identifier and how it is introduced. For the
> lot-controlled T200-B, the rule requests a LOT symbol. A visible symbol alone would be weak
> evidence: I would want to read the identifier next to it and match it to the intended batch. A
> serial-only device follows a different branch that this rule does not encode.
>
> Open finding R2. Have the reviewer inspect one finished label with the correct symbol and an
> incorrect adjacent batch value. Record whether the combined output satisfies the intended check.
> Document serial-only handling separately.

Summary row: "The lot-controlled scenario supports checking lot identification. The rule requests a
LOT symbol. Review should establish that the finished label also prints the intended batch
identifier correctly beside it. Serial-number-only devices require separate handling."

### R3 · EU sterile state and method: EU-STERILE-INDICATION@1.0 · MDR Annex I 23.2(l)

> The cited excerpt supports indicating both sterile state and method when a device is supplied
> sterile. The rule takes its output from the method fact. The supplied artwork mapping explicitly
> pairs ethylene oxide (EO) with a symbol and phrase. The family vocabulary also admits steam and
> radiation. The EO example alone establishes little about those routes.
>
> Open finding R3. Ask for proofs with EO, steam, radiation and a missing method. For each, record
> the visible indication or the reason release is held. Have the reviewer identify which methods
> fall within their assessment.

Summary row: "The cited provision supports indicating sterile state and sterilization method. The
inspected artwork mapping explicitly supports ethylene oxide. Steam, radiation, and missing-method
cases need further examination to establish what the prototype renders"

## Check against the repository ( 1 Dec 2026)

| Finding | What the saved source and the rule file show | Status |
|---|---|---|
| R1 surgical instruments | `data/sources/ecfr-21-801.json` reads "(b) The label of the device, other than surgical instruments, bears: (1) …". `us-rx-only.yaml` applies on `rx_device: true` only; there is no surgical-instrument fact and no fixture for one. | **Confirmed gap**, new |
| R1 one wording | The rule requires phrase `RX_ONLY`; the clause also permits "℞ only" and the caution statement. A label with an approved alternative wording would be reported as missing `RX_STATEMENT`. | **Confirmed**, stricter than the clause; new |
| R1 (b)(2) method of use | Already a disclosed coverage gap (rule `verification_notes`; requirement.md M-11). | Known |
| R2 batch value | The rule requires symbol `LOT` with constraint `lot_field_present_next_to_symbol` (a field is present). Whether the printed value matches the intended batch was not established in this check. | **Open**: needs the test the reviewer proposes |
| R2 serial-only | 23.2(g) reads "the lot number or the serial number … as appropriate". The rule's fixture "serial-number-only device" expects NOT_APPLICABLE, so a serial-only device is not asked for a serial number. | **Confirmed gap**; listed in M-11 ("serial-number devices") |
| R3 steam / radiation | The phrase library has only `STERILE_EO` (phrase and symbol). The rule draws its output from `sterilization_method`, which also allows STEAM and RADIATION; no phrase, symbol or fixture exists for them. | **Confirmed gap**, new |
| R3 missing method | Fixtures cover sterile+EO, non-sterile and sterility unknown; none covers sterile with no method. | **Confirmed**: untested; behaviour not established |


