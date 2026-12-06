# Independent Requirement Reviews

## 1. Review Overview

Two independent reviewers evaluated the requirement-verification framework from different perspectives. The purpose was to assess whether the proposed checks adequately cover the relevant labeling requirements, whether the evidence supports the stated verification decisions, and where additional validation may be necessary.

| Reviewer | Name | Review perspective |
|---|---|---|
| DEMO-R1 | Sawan Kumar | Verification-focused |
| DEMO-R2 | Saksham Aggarwal | Evidence-and-scope-focused |

**Records Hash (both reviewers):**

`sha256:cf9e7873f822ceb4c87d7109bc7537aed80a596aedba13ca03e45eb2fee9d58c`

## 2. Reviewer 1 – Sawan Kumar

**Review ID:** DEMO-R1  
**Perspective:** Verification-focused

The first review concentrated on the technical checks required to verify label content, symbols, identifiers and barcode information. Particular attention was given to distinguishing the presence of an element from the correctness and applicability of that element.

| Requirement ID | Verification category | Reviewer rationale |
|---|---|---|
| EU-CE-MARK_CE_MARK | Verify symbol | Check CE artwork identity and geometry. The unit-label examples do not establish coverage of every required packaging location. |
| EU-CE-MARK_CE_NOTIFIED_BODY_ID | Verify printed text | Check the applicable notified-body identifier against approved evidence. Presence alone cannot establish that the number is correct. |
| EU-LOT-NUMBER_LOT_NUMBER | Multiple checks | Check the batch value and its identifying text or symbol. Include the serial-number alternative when applicable. |
| EU-SINGLE-USE_SINGLE_USE_STATEMENT | Verify printed text | Check the single-use indication against approved product facts. Treat the additional symbol as a separate policy requirement. |
| EU-SINGLE-USE_DO_NOT_REUSE_SYMBOL | Verify symbol | A symbol check fits the stated company policy. Record that policy separately from the statutory indication requirement. |
| EU-STERILE-INDICATION_STERILE_INDICATION | Multiple checks | Check sterile status and sterilisation method against product facts. Symbol recognition alone cannot establish factual correctness. |
| EU-UDI-CARRIER_UDI_DI | Verify barcode and HRI | Compare decoded identifiers with human-readable information and approved data. Evaluate applicability and packaging coverage separately. |
| US-MFR-NAME-PLACE_MANUFACTURER_NAME | Verify printed text | Compare the printed business name with approved identity data. The manufacturer-specific fixture is narrower than the provision allowing manufacturer, packer or distributor identification. |
| US-MFR-NAME-PLACE_MANUFACTURER_ADDRESS | Verify printed text | Compare address content with approved business records. Address omissions and alternative business locations require applicability review rather than unconditional text matching. |
| US-MR-UNSAFE-DEMO_MR_UNSAFE_SYMBOL | Verify symbol | Symbol verification fits the explicit demo policy. Schematic symbol examples cannot demonstrate fidelity to the actual standardized artwork or establish the device's MR classification. |
| US-RX-ONLY_RX_STATEMENT | Verify printed text | Check an accepted prescription statement and its applicability. This entry does not verify every condition associated with prescription-device labeling. |
| US-UDI-LABEL_UDI_DI | Verify barcode and HRI | Compare the decoded UDI, readable representation and approved identifiers. Include the applicable production information; route claimed exceptions for documented review. |
| US-MR-CONDITIONAL-DEMO_MR_CONDITIONAL_SYMBOL | Verify symbol | Check the symbol required by the declared demo policy. Its presence cannot establish that the device is safe under particular scanning conditions. |
| US-MR-CONDITIONAL-DEMO_MR_CONDITIONS_STATEMENT | Verify printed text | Check the policy-required reference to MRI safety information. A correct pointer does not establish that the referenced instructions contain complete, substantiated scanning conditions. |

### 2.1 Key Review Considerations

The first reviewer highlighted several important verification principles:

- Symbol verification should include artwork identity and geometry, not just presence.
- Printed identifiers should be checked against approved source evidence.
- Batch and serial-number alternatives should be considered where applicable.
- Barcode verification should include comparison between decoded information and human-readable interpretation.
- Product-specific facts should be validated independently of symbol recognition.
- Company-specific policies should remain distinguishable from statutory requirements.

## 3. Reviewer 2 – Saksham Aggarwal

**Review ID:** DEMO-R2  
**Perspective:** Evidence-and-scope-focused

The second review focused on whether the available evidence sufficiently supports each verification requirement. It also examined the limitations of the current examples, applicability conditions and the need for additional controlled references.

| Requirement ID | Verification category | Reviewer rationale |
|---|---|---|
| EU-CE-MARK_CE_MARK | Multiple checks | Assess symbol identity, legibility, location and applicability. The packet identifies an unmodelled investigational-device exception. |
| EU-CE-MARK_CE_NOTIFIED_BODY_ID | Multiple checks | Verify identifier correctness and its relationship to CE marking. Establish whether notified-body involvement applies. |
| EU-LOT-NUMBER_LOT_NUMBER | Multiple checks | Verify value and identifying text or symbol. A missing-text example does not exercise every symbol failure. |
| EU-SINGLE-USE_SINGLE_USE_STATEMENT | Verify printed text | Text verification fits this entry. Avoid interpreting one accepted wording as the only permissible indication. |
| EU-SINGLE-USE_DO_NOT_REUSE_SYMBOL | Insufficient evidence | The packet distinguishes its extra symbol policy from law. Supply controlled policy evidence supporting that additional obligation. |
| EU-STERILE-INDICATION_STERILE_INDICATION | Multiple checks | Evaluate sterile indication and method together. Connect expected content to approved facts and test incorrect-method examples. |
| EU-UDI-CARRIER_UDI_DI | Multiple checks | Barcode/HRI comparison is necessary but incomplete. Also assess applicability, required packaging levels and carrier placement. |
| US-MFR-NAME-PLACE_MANUFACTURER_NAME | Verify printed text | The technical check is appropriate. Also establish the named entity's role and any required qualification such as distributor wording; manufacturer-only logic has limited scope. |
| US-MFR-NAME-PLACE_MANUFACTURER_ADDRESS | Verify printed text | Verify applicable address particulars against controlled data. The interpretation should explicitly address permitted street-address omission and the differing ZIP-code provisions. |
| US-MR-UNSAFE-DEMO_MR_UNSAFE_SYMBOL | Insufficient evidence | The guidance-based policy does not itself establish a universal symbol mandate. Supply the controlled policy and authoritative symbol reference before treating symbol absence as a policy failure. |
| US-RX-ONLY_RX_STATEMENT | Verify printed text | Printed-text checking matches the listed statement requirement. Test accepted alternatives and document the separate, unencoded application-or-use information requirement. |
| US-UDI-LABEL_UDI_DI | Verify barcode and HRI | The category fits the encoded-versus-readable comparison. A negative example missing production information does not additionally prove detection of wrong identifiers, decoding failures or every exception. |
| US-MR-CONDITIONAL-DEMO_MR_CONDITIONAL_SYMBOL | Verify symbol | This is a reasonable technical category for the declared symbol policy. Use authoritative artwork and distinguish symbol verification from validation of the underlying MR safety claim. |
| US-MR-CONDITIONAL-DEMO_MR_CONDITIONS_STATEMENT | Insufficient evidence | The label pointer alone cannot substantiate the referenced safety conditions. Include the controlled instructions and supporting evidence when judging the broader interpretation. |

### 3.1 Key Review Considerations

The second reviewer emphasised the importance of evidence quality and requirement scope:

- Verify applicability before treating a missing element as a compliance failure.
- Distinguish company-specific requirements from universal legal obligations.
- Use authoritative references for standardized symbols.
- Include positive and negative examples that exercise different failure modes.
- Validate supporting documentation rather than relying only on label text.
- Consider permitted exceptions and alternative wording in requirement interpretation.

## 4. Combined Review Findings

Both reviewers examined the same set of 14 requirement records, but approached them from different perspectives.

| Review area | Reviewer 1 emphasis | Reviewer 2 emphasis |
|---|---|---|
| CE marking | Artwork identity and geometry | Identity, legibility, location and applicability |
| Notified-body identification | Correctness against approved evidence | Correctness and applicability |
| Lot and batch information | Value and identifying text or symbol | Coverage of different failure modes |
| Single-use indication | Separation of text and symbol policy | Permissible wording and supporting policy |
| Sterile indication | Status and sterilisation method | Approved facts and incorrect-method testing |
| UDI | Barcode and HRI comparison | Packaging coverage, placement and applicability |
| Manufacturer details | Approved identity and address data | Entity role, qualifications and permitted exceptions |
| MR-related requirements | Symbol and statement verification | Authoritative references and supporting safety evidence |
| Prescription statement | Accepted wording and applicability | Alternative wording and additional information requirements |

## 5. Recommended Follow-up Actions

The reviews identify several areas where the requirement-verification framework could be strengthened.

1. **Improve evidence traceability:** Link each requirement to its approved source, reference and supporting documentation.
2. **Expand symbol validation:** Include authoritative artwork references and checks for identity, geometry and legibility.
3. **Strengthen UDI verification:** Test decoding, HRI comparison, production information and packaging-level applicability.
4. **Improve exception handling:** Document applicable regulatory exceptions and permitted alternative presentations.
5. **Separate policy from regulation:** Clearly identify requirements introduced by internal company policy rather than presenting them as universal statutory obligations.
6. **Expand negative test coverage:** Include wrong identifiers, missing symbols, incorrect methods and other distinct failure scenarios.
7. **Validate referenced documentation:** Ensure that label pointers lead to complete and appropriately substantiated supporting information.

## 6. Overall Assessment

The two reviews provide complementary perspectives on the proposed requirement-verification framework. The first focuses on whether individual label elements can be checked correctly, while the second examines whether the available evidence and examples are sufficient to support broader verification conclusions.

Together, they highlight that a successful verification process must go beyond detecting whether a symbol, statement or identifier is present. It must also establish correctness, applicability, supporting evidence and the scope of the requirement being evaluated.

The findings provide a basis for refining the verification fixtures, strengthening evidence references and improving the coverage of the requirement-validation process.

**Record integrity:** Both review records reference the same supplied SHA-256 hash. This indicates a shared recorded hash value; independent verification of the underlying records and hash calculation remains a separate validation step.