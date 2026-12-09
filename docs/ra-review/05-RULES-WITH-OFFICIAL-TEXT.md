# Rules with the official text

## 1. US-MFR-NAME-PLACE@1.0: Name and place of business of the manufacturer

- **File:** `data/curated_rules/rules/us-mfr-name-place.yaml`
- **Basis:** regulation  ·  **Authority:** FDA
- **Exact clause:** 21 CFR 801.1(a), (d)
- **Verified:** 2026-11-21 by Claude (AI source check; provisional per ADR-015)
- **Evidence:** `data/sources/ecfr-21-801.json#801.1`
- **Applies when:** `{"fact": "in_package_form", "eq": true}`
- **Requires:**
  - `MANUFACTURER_NAME` (text): value of fact `manufacturer_name`, blocking
  - `MANUFACTURER_ADDRESS` (text): value of fact `manufacturer_address`, blocking
- **Fixtures:** REQUIRED: packaged device; NOT_APPLICABLE: not in package form
- **Verification notes:** 801.1(a) requires the name and place of business of the manufacturer, packer OR distributor; this rule requires the manufacturer's (stricter; our fixture is the manufacturer). 801.1(d): street address, city, state, ZIP.
- **Official text (saved excerpt):**
  > **801.1, cited clause:** (a) The label of a device in package form shall specify conspicuously the name and place of business of the manufacturer, packer, or distributor.
  > **801.1, cited clause:** (d) The statement of the place of business shall include the street address, city, State, and Zip Code; however, the street address may be omitted if it is shown in a current city directory or telephone directory. The requirement for inclusion of the ZIP Code shall apply only to consumer commodity labels developed or revised after the effective date of this section. In the case of nonconsumer packages, the ZIP Code shall appear on either the label or the labeling (including the invoice).

<details><summary>Full saved excerpt: 801.1</summary>

§ 801.1 Medical devices; name and place of business of manufacturer, packer or distributor. (a) The label of a device in package form shall specify conspicuously the name and place of business of the manufacturer, packer, or distributor. (b) The requirement for declaration of the name of the manufacturer, packer, or distributor shall be deemed to be satisfied, in the case of a corporation, only by the actual corporate name which may be preceded or followed by the name of the particular division of the corporation. Abbreviations for “Company,” “Incorporated,” etc., may be used and “The” may be omitted. In the case of an individual, partnership, or association, the name under which the business is conducted shall be used. (c) Where a device is not manufactured by the person whose name appears on the label, the name shall be qualified by a phrase that reveals the connection such person has with such device; such as, “Manufactured for ___”, “Distributed by _____”, or any other wording that expresses the facts. (d) The statement of the place of business shall include the street address, city, State, and Zip Code; however, the street address may be omitted if it is shown in a current city directory or telephone directory. The requirement for inclusion of the ZIP Code shall apply only to consumer commodity labels developed or revised after the effective date of this section. In the case of nonconsumer packages, the ZIP Code shall appear on either the label or the labeling (including the invoice). (e) If a person manufactures, packs, or distributes a device at a place other than his principal place of business, the label may state the principal place of business in lieu of the actual place where such device was manufactured or packed or is to be distributed, unless such statement would be misleading.

</details>

Human sign-off: [ ] scope  [ ] requirement  [ ] exceptions  [ ] recorded

## 2. US-MR-CONDITIONAL-DEMO@1.0: MR Conditional marking and pointer to scan conditions (demo policy from FDA guidance)

- **File:** `data/curated_rules/rules/us-mr-conditional-demo.yaml`
- **Basis:** guidance  ·  **Authority:** FDA
- **Exact clause:** FDA MR guidance (Oct 2023, FDA-2019-D-2837), section 'MRI Safety Labeling', subsection 'MR Conditional' (guidance p.19-20)
- **Verified:** 2026-11-21 by Claude (AI source check; provisional per ADR-015)
- **Evidence:** `data/sources/fda-mr-guidance-2023.json#MR Conditional`
- **Applies when:** `{"fact": "mri_safety", "eq": "MR Conditional"}`
- **Requires:**
  - `MR_CONDITIONAL_SYMBOL` (symbol): symbol `MR_CONDITIONAL`, blocking
  - `MR_CONDITIONS_STATEMENT` (phrase): phrase `MR_CONDITIONAL_STATEMENT`, blocking
- **Fixtures:** REQUIRED: MR Conditional device; NOT_APPLICABLE: MR Unsafe device; NOT_APPLICABLE: no MRI information on labeling
- **Verification notes:** Guidance, NOT binding: labeling 'should include the MR Conditional symbol ... and/or the term MR Conditional and list the conditions'. Our demo policy: symbol on the label plus a statement pointing to the 'MRI Safety Information' section of the IFU, where the conditions are listed (the guidance recommends that section name).
- **Official text (saved excerpt):**
  > **MR Conditional:** MR Conditional The labeling for MR Conditional medical devices should include the MR Conditional symbol, , and/or the term “MR Conditional” and list the conditions under which a medical device that is anticipated to enter the MR environment (or a patient with an implant or a medical device that is fastened to or carried by the patient) can safely enter the MR environment as described in ASTM F2503.

<details><summary>Full saved excerpt: MR Conditional</summary>

MR Conditional The labeling for MR Conditional medical devices should include the MR Conditional symbol, , and/or the term “MR Conditional” and list the conditions under which a medical device that is anticipated to enter the MR environment (or a patient with an implant or a medical device that is fastened to or carried by the patient) can safely enter the MR environment as described in ASTM F2503.

</details>

Human sign-off: [ ] scope  [ ] requirement  [ ] exceptions  [ ] recorded

## 3. US-MR-UNSAFE-DEMO@1.0: MR Unsafe marking (demo policy from FDA guidance)

- **File:** `data/curated_rules/rules/us-mr-unsafe-demo.yaml`
- **Basis:** guidance  ·  **Authority:** FDA
- **Exact clause:** FDA MR guidance (Oct 2023, FDA-2019-D-2837), section 'MRI Safety Labeling', subsection 'MR Unsafe' (guidance p.19)
- **Verified:** 2026-11-21 by Claude (AI source check; provisional per ADR-015)
- **Evidence:** `data/sources/fda-mr-guidance-2023.json#MR Unsafe`
- **Applies when:** `{"fact": "mri_safety", "eq": "MR Unsafe"}`
- **Requires:**
  - `MR_UNSAFE_SYMBOL` (symbol): symbol `MR_UNSAFE`, blocking
- **Fixtures:** REQUIRED: MR Unsafe device; NOT_APPLICABLE: MR Conditional device; UNKNOWN: MR status unknown
- **Verification notes:** Guidance, NOT binding (see its disclaimer): 'The MRI safety information for an MR Unsafe medical device should indicate that the medical device is MR Unsafe'. Requiring the ASTM F2503 symbol on the label is our demo policy (the guidance allows symbol and/or term).
- **Official text (saved excerpt):**
  > **MR Unsafe:** MR Unsafe The MRI safety information for an MR Unsafe medical device should indicate that the medical device is MR Unsafe and should remain outside the MRI scanner room as shown below.

<details><summary>Full saved excerpt: MR Unsafe</summary>

MR Unsafe The MRI safety information for an MR Unsafe medical device should indicate that the medical device is MR Unsafe and should remain outside the MRI scanner room as shown below.

</details>

Human sign-off: [ ] scope  [ ] requirement  [ ] exceptions  [ ] recorded

## 4. US-RX-ONLY@1.0: Prescription device statement

- **File:** `data/curated_rules/rules/us-rx-only.yaml`
- **Basis:** regulation  ·  **Authority:** FDA
- **Exact clause:** 21 CFR 801.109(b)(1)
- **Verified:** 2026-11-21 by Claude (AI source check; provisional per ADR-015)
- **Evidence:** `data/sources/ecfr-21-801.json#801.109`
- **Applies when:** `{"fact": "rx_device", "eq": true}`
- **Requires:**
  - `RX_STATEMENT` (phrase): phrase `RX_ONLY`, blocking
- **Fixtures:** REQUIRED: prescription device; NOT_APPLICABLE: OTC device; UNKNOWN: Rx status unknown
- **Verification notes:** Text matches: 'Rx only', the Rx-symbol form, or the caution statement. 801.109(b)(2) (method of application or use) is NOT encoded: coverage gap.
- **Official text (saved excerpt):**
  > **801.109, cited clause:** (b) The label of the device, other than surgical instruments, bears: (1) The symbol statement “Rx only” or “℞ only” or the statement “Caution: Federal law restricts this device to sale by or on the order of a ___”, the blank to be filled with the word “physician”, “dentist”, “veterinarian”, or with the descriptive designation of any other practitioner licensed by the law of the State in which the practitioner practices to use or order the use of the device; and (2) The method of its application or use.

<details><summary>Full saved excerpt: 801.109</summary>

§ 801.109 Prescription devices. A device which, because of any potentiality for harmful effect, or the method of its use, or the collateral measures necessary to its use is not safe except under the supervision of a practitioner licensed by law to direct the use of such device, and hence for which “adequate directions for use” cannot be prepared, shall be exempt from section 502(f)(1) of the act if all the following conditions are met: (a) The device is: (1)(i) In the possession of a person, or his agents or employees, regularly and lawfully engaged in the manufacture, transportation, storage, or wholesale or retail distribution of such device; or (ii) In the possession of a practitioner, such as physicians, dentists, and veterinarians, licensed by law to use or order the use of such device; and (2) Is to be sold only to or on the prescription or other order of such practitioner for use in the course of his professional practice. (b) The label of the device, other than surgical instruments, bears: (1) The symbol statement “Rx only” or “℞ only” or the statement “Caution: Federal law restricts this device to sale by or on the order of a ___”, the blank to be filled with the word “physician”, “dentist”, “veterinarian”, or with the descriptive designation of any other practitioner licensed by the law of the State in which the practitioner practices to use or order the use of the device; and (2) The method of its application or use. (c) Labeling on or within the package from which the device is to be dispensed bears information for use, including indications, effects, routes, methods, and frequency and duration of administration, and any relevant hazards, contraindications, side effects, and precautions under which practitioners licensed by law to administer the device can use the device safely and for the purpose for which it is intended, including all purposes for which it is advertised or represented: Provided, however, That such information may be omitted from the dispensing package if, but only if, the article is a device for which directions, hazards, warnings, and other information are commonly known to practitioners licensed by law to use the device. Upon written request, stating reasonable grounds therefor, the Commissioner will offer an opinion on a proposal to omit such information from the dispensing package under this proviso. (d) Any labeling, as defined in section 201(m) of the act, whether or not it is on or within a package from which the device is to be dispensed, distributed by or on behalf of the manufacturer, packer, or distributor of the device, that furnishes or purports to furnish information for use of the device contains adequate information for such use, including indications, effects, routes, methods, and frequency and duration of administration and any relevant hazards, contraindications, side effects, and precautions, under which practitioners licensed by law to employ the device can use the device safely and for the purposes for which it is intended, including all purposes for which it is advertised or represented. This information will not be required on so-called reminder—piece labeling which calls attention to the name of the device but does not include indications or other use information. (e) All labeling, except labels and cartons, bearing information for use of the device also bears the date of the issuance or the date of the latest revision of such labeling. [41 FR 6896, Feb. 13, 1976, as amended at 81 FR 38930, June 15, 2016]

</details>

Human sign-off: [ ] scope  [ ] requirement  [ ] exceptions  [ ] recorded

## 5. US-UDI-LABEL@1.0: Device identifier (UDI-DI) on the label of every package

- **File:** `data/curated_rules/rules/us-udi-label.yaml`
- **Basis:** regulation  ·  **Authority:** FDA
- **Exact clause:** 21 CFR 801.20(a)(1)-(2); 801.40(a)-(b); exceptions per 801.20(b)
- **Verified:** 2026-11-21 by Claude (AI source check; provisional per ADR-015)
- **Evidence:** `data/sources/ecfr-21-801.json#801.20,801.40,801.30`
- **Applies when:** `{"context": "pack_level", "in": ["unit", "shelf"]}`
- **Requires:**
  - `UDI_DI` (machine_readable_and_hri): value of fact `approved_gtin`, blocking, constraint `udi_di_matches_approved_and_pi_present`
- **Exemption `UDI-EXCEPTION-801-30`:** when `{"fact": "udi_exception_claimed", "eq": true}` → RA judgment. A UDI labeling exception (21 CFR 801.30, 801.45 or 801.128(f)(2), or an 801.55 grant) is claimed; RA must confirm and justify it.
- **Fixtures:** REQUIRED: unit pouch, no exception claimed; REQUIRED: shelf box, no exception claimed; JUDGMENT_REQUIRED: exception claimed routes to RA judgment, not silently skipped; JUDGMENT_REQUIRED: unknown exception status routes to judgment (fail closed)
- **Verification notes:** 801.20(a): label AND every device package bear a UDI. 801.40(b): when the label carries a lot or expiry date, the UDI must include a production identifier, so the constraint now requires DI match AND PI present. Exceptions: 801.30, 801.45, 801.128(f)(2); 801.55 requests.
- **Official text (saved excerpt):**
  > **801.20, cited clause:** (a) In general. (1) The label of every medical device shall bear a unique device identifier (UDI) that meets the requirements of this subpart and part 830 of this chapter. (2) Every device package shall bear a UDI that meets the requirements of this subpart and part 830 of this chapter.
  > **801.20, cited clause:** (b) Exceptions. Exceptions to the general rule of paragraph (a) of this section are provided by §§ 801.30, 801.45, and 801.128(f)(2), and § 801.55 provides a means to request an exception or alternative not provided by those provisions. [78 FR 58818, Sept. 24, 2013]

<details><summary>Full saved excerpt: 801.20</summary>

§ 801.20 Label to bear a unique device identifier. (a) In general. (1) The label of every medical device shall bear a unique device identifier (UDI) that meets the requirements of this subpart and part 830 of this chapter. (2) Every device package shall bear a UDI that meets the requirements of this subpart and part 830 of this chapter. (b) Exceptions. Exceptions to the general rule of paragraph (a) of this section are provided by §§ 801.30, 801.45, and 801.128(f)(2), and § 801.55 provides a means to request an exception or alternative not provided by those provisions. [78 FR 58818, Sept. 24, 2013]

</details>
  > **801.40, cited clause:** (a) Every unique device identifier (UDI) must meet the technical requirements of § 830.20 of this chapter. The UDI must be presented in two forms: (1) Easily readable plain-text, and (2) Automatic identification and data capture (AIDC) technology.
  > **801.40, cited clause:** (b) The UDI must include a device identifier segment. Whenever a device label includes a lot or batch number, a serial number, a manufacturing date, an expiration date, or for a human cell, tissue, or cellular or tissue-based product (HCT/P) regulated as a device, a distinct identification code as required by § 1271.290(c) of this chapter, the UDI must include a production identifier segment that conveys such information.

<details><summary>Full saved excerpt: 801.40</summary>

§ 801.40 Form of a unique device identifier. (a) Every unique device identifier (UDI) must meet the technical requirements of § 830.20 of this chapter. The UDI must be presented in two forms: (1) Easily readable plain-text, and (2) Automatic identification and data capture (AIDC) technology. (b) The UDI must include a device identifier segment. Whenever a device label includes a lot or batch number, a serial number, a manufacturing date, an expiration date, or for a human cell, tissue, or cellular or tissue-based product (HCT/P) regulated as a device, a distinct identification code as required by § 1271.290(c) of this chapter, the UDI must include a production identifier segment that conveys such information. (c) If the AIDC technology is not evident upon visual examination of the label or device package, the label or device package must disclose the presence of AIDC technology. (d) A class I device that bears a Universal Product Code (UPC) on its label and device packages is deemed to meet all requirements of subpart B of this part. The UPC will serve as the unique device identifier required by § 801.20. [78 FR 58818, Sept. 24, 2013]

</details>
  > **801.30, cited clause:** (a) In general. The following types of devices are excepted from the requirement of § 801.20; a device within one or more of the following exceptions is not required to bear a unique device identifier (UDI): (1) A finished device manufactured and labeled prior to the compliance date established by FDA for § 801.20 regarding the device. This exception expires with regard to a particular device 3 years after the compliance date established by FDA for the device. (2) A class I device that FDA has by regulation exempted from the good manufacturing practice requirements of part 820 of this chapter, exclusive of any continuing requirement for recordkeeping under § 820.35 of this chapter. (3) Individual single-use devices, all of a single version or model, that are distributed together in a single device package, intended to be stored in that device package until removed for use, and which are not intended for individual commercial distribution. This exception is not available for any implantable device. The device package containing these individual devices is not excepted from the requirement of § 801.20, and must bear a UDI. (4) A device used solely for research, teaching, or chemical analysis, and not intended for any clinical use. (5) A custom device within the meaning of § 812.3(b) of this chapter. (6) An investigational device within the meaning of part 812 of this chapter. (7) A veterinary medical device not intended for use in the diagnosis of disease or other conditions in man, in the cure, mitigation, treatment, or prevention of disease in man, or intended to affect the structure or any function of the body of man. (8) A device intended for export from the United States. (9) A device held by the Strategic National Stockpile and granted an exception or alternative under § 801.128(f)(2). (10) A device for which FDA has established a performance standard under section 514(b) of the Federal Food, Drug, and Cosmetic Act and has provided therein an exception from the requirement of § 801.20, or for which FDA has recognized all or part of a performance standard under section 514(c) of the Federal Food, Drug, and Cosmetic Act and has included an exception from the requirement of § 801.20 within the scope of that recognition. (11) A device packaged within the immediate container of a combination product or convenience kit, provided that the label of the combination product or convenience kit bears a UDI.
  > **801.30, cited clause:** (b) National Drug Code (NDC) Numbers. If a combination product properly bears an NDC number on its label— (1) The combination product is not subject to the requirements of § 801.20. (2) A device constituent of such a combination product whose components are physically, chemically, or otherwise combined or mixed and produced as a single entity as described by § 3.2(e)(1) of this chapter is not subject to the requirements of § 801.20. (3) Each device constituent of such a combination product, other than one described by § 3.2(e)(1) of this chapter, must bear a UDI on its label unless paragraph (a)(11) of this section applies.

<details><summary>Full saved excerpt: 801.30</summary>

§ 801.30 General exceptions from the requirement for the label of a device to bear a unique device identifier. (a) In general. The following types of devices are excepted from the requirement of § 801.20; a device within one or more of the following exceptions is not required to bear a unique device identifier (UDI): (1) A finished device manufactured and labeled prior to the compliance date established by FDA for § 801.20 regarding the device. This exception expires with regard to a particular device 3 years after the compliance date established by FDA for the device. (2) A class I device that FDA has by regulation exempted from the good manufacturing practice requirements of part 820 of this chapter, exclusive of any continuing requirement for recordkeeping under § 820.35 of this chapter. (3) Individual single-use devices, all of a single version or model, that are distributed together in a single device package, intended to be stored in that device package until removed for use, and which are not intended for individual commercial distribution. This exception is not available for any implantable device. The device package containing these individual devices is not excepted from the requirement of § 801.20, and must bear a UDI. (4) A device used solely for research, teaching, or chemical analysis, and not intended for any clinical use. (5) A custom device within the meaning of § 812.3(b) of this chapter. (6) An investigational device within the meaning of part 812 of this chapter. (7) A veterinary medical device not intended for use in the diagnosis of disease or other conditions in man, in the cure, mitigation, treatment, or prevention of disease in man, or intended to affect the structure or any function of the body of man. (8) A device intended for export from the United States. (9) A device held by the Strategic National Stockpile and granted an exception or alternative under § 801.128(f)(2). (10) A device for which FDA has established a performance standard under section 514(b) of the Federal Food, Drug, and Cosmetic Act and has provided therein an exception from the requirement of § 801.20, or for which FDA has recognized all or part of a performance standard under section 514(c) of the Federal Food, Drug, and Cosmetic Act and has included an exception from the requirement of § 801.20 within the scope of that recognition. (11) A device packaged within the immediate container of a combination product or convenience kit, provided that the label of the combination product or convenience kit bears a UDI. (b) National Drug Code (NDC) Numbers. If a combination product properly bears an NDC number on its label— (1) The combination product is not subject to the requirements of § 801.20. (2) A device constituent of such a combination product whose components are physically, chemically, or otherwise combined or mixed and produced as a single entity as described by § 3.2(e)(1) of this chapter is not subject to the requirements of § 801.20. (3) Each device constituent of such a combination product, other than one described by § 3.2(e)(1) of this chapter, must bear a UDI on its label unless paragraph (a)(11) of this section applies. (c) Exception for shipping containers. This rule does not require a UDI to be placed on any shipping container. (d) The UDI of a class I device is not required to include a production identifier. [78 FR 58818, Sept. 24, 2013, as amended at 90 FR 55979, Dec. 4, 2025]

</details>

Human sign-off: [ ] scope  [ ] requirement  [ ] exceptions  [ ] recorded

## 6. EU-CE-MARK@1.0: CE marking with notified body number

- **File:** `data/curated_rules/rules/eu-ce-mark.yaml`
- **Basis:** regulation  ·  **Authority:** European Union
- **Exact clause:** Regulation (EU) 2017/745 Art. 20(1), 20(3), 20(5); Annex V
- **Verified:** 2026-11-21 by Claude (AI source check; provisional per ADR-015)
- **Evidence:** `data/sources/eu-mdr-2017-745.json#Article 20`
- **Applies when:** `{"fact": "custom_made_device", "eq": false}`
- **Requires:**
  - `CE_MARK` (symbol): symbol `CE_MARK`, blocking
  - `CE_NOTIFIED_BODY_ID` (text): value of fact `eu_notified_body_id`, blocking, constraint `printed_adjacent_to_ce_mark`
- **Fixtures:** REQUIRED: standard device; NOT_APPLICABLE: custom-made device
- **Verification notes:** 20(1): custom-made and investigational devices excluded. 20(3): on the device or its sterile packaging and on any sales packaging. 20(5): NB number follows the CE marking where applicable. Investigational devices are not modelled (no fact).
- **Official text (saved excerpt):**
  > **Article 20:** Article 20 CE marking of conformity 1. Devices, other than custom-made or investigational devices, considered to be in conformity with the requirements of this Regulation shall bear the CE marking of conformity, as presented in Annex V. 2. The CE marking shall be subject to the general principles set out in Article 30 of Regulation (EC) No 765/2008. 3. The CE marking shall be affixed visibly, legibly and indelibly to the device or its sterile packaging. Where such affixing is not possible or not warranted on account of the nature of the device, the CE marking shall be affixed to the packaging. The CE marking shall also appear in any instructions for use and on any sales packaging. 4. The CE marking shall be affixed before the device is placed on the market. It may be followed by a pictogram or any other mark indicating a special risk or use. 5. Where applicable, the CE marking shall be followed by the identification number of the notified body responsible for the conformity assessment procedures set out in Article 52. The identification number shall also be indicated in any promotional material which mentions that a device fulfils the requirements for CE marking. 6. Where devices a …

<details><summary>Full saved excerpt: Article 20</summary>

Article 20 CE marking of conformity 1. Devices, other than custom-made or investigational devices, considered to be in conformity with the requirements of this Regulation shall bear the CE marking of conformity, as presented in Annex V. 2. The CE marking shall be subject to the general principles set out in Article 30 of Regulation (EC) No 765/2008. 3. The CE marking shall be affixed visibly, legibly and indelibly to the device or its sterile packaging. Where such affixing is not possible or not warranted on account of the nature of the device, the CE marking shall be affixed to the packaging. The CE marking shall also appear in any instructions for use and on any sales packaging. 4. The CE marking shall be affixed before the device is placed on the market. It may be followed by a pictogram or any other mark indicating a special risk or use. 5. Where applicable, the CE marking shall be followed by the identification number of the notified body responsible for the conformity assessment procedures set out in Article 52. The identification number shall also be indicated in any promotional material which mentions that a device fulfils the requirements for CE marking. 6. Where devices are subject to other Union legislation which also provides for the affixing of the CE marking, the CE marking shall indicate that the devices also fulfil the requirements of that other legislation.

</details>

Human sign-off: [ ] scope  [ ] requirement  [ ] exceptions  [ ] recorded

## 7. EU-LOT-NUMBER@1.0: Lot (batch) number with its symbol

- **File:** `data/curated_rules/rules/eu-lot-number.yaml`
- **Basis:** regulation  ·  **Authority:** European Union
- **Exact clause:** Regulation (EU) 2017/745 Annex I 23.2(g)
- **Verified:** 2026-11-21 by Claude (AI source check; provisional per ADR-015)
- **Evidence:** `data/sources/eu-mdr-2017-745.json#Annex I 23.2`
- **Applies when:** `{"fact": "has_lot_or_batch_number", "eq": true}`
- **Requires:**
  - `LOT_NUMBER` (symbol): symbol `LOT`, blocking, constraint `lot_field_present_next_to_symbol`
- **Fixtures:** REQUIRED: lot-controlled device; NOT_APPLICABLE: serial-number-only device
- **Verification notes:** 23.2(g): lot or serial number preceded by LOT NUMBER / SERIAL NUMBER or an equivalent symbol. Serial-number-only devices are not covered by this rule (coverage gap).
- **Official text (saved excerpt):**
  > **Annex I 23.2, cited clause:** (g) the lot number or the serial number of the device preceded by the words LOT NUMBER or SERIAL NUMBER or an equivalent symbol, as appropriate;

<details><summary>Full saved excerpt: Annex I 23.2</summary>

23.2. Information on the label The label shall bear all of the following particulars: (a) the name or trade name of the device; (b) the details strictly necessary for a user to identify the device, the contents of the packaging and, where it is not obvious for the user, the intended purpose of the device; (c) the name, registered trade name or registered trade mark of the manufacturer and the address of its registered place of business; (d) if the manufacturer has its registered place of business outside the Union, the name of the authorised representative and address of the registered place of business of the authorised representative; (e) where applicable, an indication that the device contains or incorporates: — a medicinal substance, including a human blood or plasma derivative, or — tissues or cells, or their derivatives, of human origin, or — tissues or cells of animal origin, or their derivatives, as referred to in Regulation (EU) No 722/2012; (f) where applicable, information labelled in accordance with Section 10.4.5.; (g) the lot number or the serial number of the device preceded by the words LOT NUMBER or SERIAL NUMBER or an equivalent symbol, as appropriate; (h) the UDI carrier referred to in Article 27(4) and Part C of Annex VII; (i) an unambiguous indication of t the time limit for using or implanting the device safely, expressed at least in terms of year and month, where this is relevant; (j) where there is no indication of the date until when it may be used safely, the date of manufacture. This date of manufacture may be included as part of the lot number or serial number, provided the date is clearly identifiable; (k) an indication of any special storage and/or handling condition that applies; (l) if the device is supplied sterile, an indication of its sterile state and the sterilisation method; (m) warnings or precautions to be taken that need to be brought to the immediate attention of the user of the device, and to any other person. This information may be kept to a minimum in which case more detailed information shall appear in the instructions for use, taking into account the intended users; (n) if the device is intended for single use, an indication of that fact. A manufacturer's indication of single use shall be consistent across the Union; (o) if the device is a single-use device that has been reprocessed, an indication of that fact, the number of reprocessing cycles already performed, and any limitation as regards the number of reprocessing cycles; (p) if the device is custom-made, the words ‘custom-made device’; (q) an indication that the device is a medical device. If the device is intended for clinical investigation only, the words ‘exclusively for clinical investigation’; (r) in the case of devices that are composed of substances or of combinations of substances that are intended to be introduced into the human body via a body orifice or applied to the skin and that are absorbed by or locally dispersed in the human body, the overall qualitative composition of the device and quantitative information on the main constituent or constituents responsible for achieving the principal intended action; (s) for active implantable devices, the serial number, and for other implantable devices, the serial number or the lot number.

</details>

Human sign-off: [ ] scope  [ ] requirement  [ ] exceptions  [ ] recorded

## 8. EU-SINGLE-USE@1.0: Single-use indication

- **File:** `data/curated_rules/rules/eu-single-use.yaml`
- **Basis:** regulation  ·  **Authority:** European Union
- **Exact clause:** Regulation (EU) 2017/745 Annex I 23.2(n)
- **Verified:** 2026-11-21 by Claude (AI source check; provisional per ADR-015)
- **Evidence:** `data/sources/eu-mdr-2017-745.json#Annex I 23.2`
- **Applies when:** `{"fact": "single_use", "eq": true}`
- **Requires:**
  - `SINGLE_USE_STATEMENT` (phrase): phrase `SINGLE_USE`, blocking
  - `DO_NOT_REUSE_SYMBOL` (symbol): symbol `DO_NOT_REUSE`, blocking
- **Fixtures:** REQUIRED: single-use device; NOT_APPLICABLE: reusable device
- **Verification notes:** 23.2(n) requires 'an indication of that fact' (single use). The statement satisfies it; requiring the DO_NOT_REUSE symbol as well is company labeling policy, stricter than the law.
- **Official text (saved excerpt):**
  > **Annex I 23.2, cited clause:** (n) if the device is intended for single use, an indication of that fact. A manufacturer's indication of single use shall be consistent across the Union;

<details><summary>Full saved excerpt: Annex I 23.2</summary>

23.2. Information on the label The label shall bear all of the following particulars: (a) the name or trade name of the device; (b) the details strictly necessary for a user to identify the device, the contents of the packaging and, where it is not obvious for the user, the intended purpose of the device; (c) the name, registered trade name or registered trade mark of the manufacturer and the address of its registered place of business; (d) if the manufacturer has its registered place of business outside the Union, the name of the authorised representative and address of the registered place of business of the authorised representative; (e) where applicable, an indication that the device contains or incorporates: — a medicinal substance, including a human blood or plasma derivative, or — tissues or cells, or their derivatives, of human origin, or — tissues or cells of animal origin, or their derivatives, as referred to in Regulation (EU) No 722/2012; (f) where applicable, information labelled in accordance with Section 10.4.5.; (g) the lot number or the serial number of the device preceded by the words LOT NUMBER or SERIAL NUMBER or an equivalent symbol, as appropriate; (h) the UDI carrier referred to in Article 27(4) and Part C of Annex VII; (i) an unambiguous indication of t the time limit for using or implanting the device safely, expressed at least in terms of year and month, where this is relevant; (j) where there is no indication of the date until when it may be used safely, the date of manufacture. This date of manufacture may be included as part of the lot number or serial number, provided the date is clearly identifiable; (k) an indication of any special storage and/or handling condition that applies; (l) if the device is supplied sterile, an indication of its sterile state and the sterilisation method; (m) warnings or precautions to be taken that need to be brought to the immediate attention of the user of the device, and to any other person. This information may be kept to a minimum in which case more detailed information shall appear in the instructions for use, taking into account the intended users; (n) if the device is intended for single use, an indication of that fact. A manufacturer's indication of single use shall be consistent across the Union; (o) if the device is a single-use device that has been reprocessed, an indication of that fact, the number of reprocessing cycles already performed, and any limitation as regards the number of reprocessing cycles; (p) if the device is custom-made, the words ‘custom-made device’; (q) an indication that the device is a medical device. If the device is intended for clinical investigation only, the words ‘exclusively for clinical investigation’; (r) in the case of devices that are composed of substances or of combinations of substances that are intended to be introduced into the human body via a body orifice or applied to the skin and that are absorbed by or locally dispersed in the human body, the overall qualitative composition of the device and quantitative information on the main constituent or constituents responsible for achieving the principal intended action; (s) for active implantable devices, the serial number, and for other implantable devices, the serial number or the lot number.

</details>

Human sign-off: [ ] scope  [ ] requirement  [ ] exceptions  [ ] recorded

## 9. EU-STERILE-INDICATION@1.0: Indication of sterile state and sterilisation method

- **File:** `data/curated_rules/rules/eu-sterile-indication.yaml`
- **Basis:** regulation  ·  **Authority:** European Union
- **Exact clause:** Regulation (EU) 2017/745 Annex I 23.2(l)
- **Verified:** 2026-11-21 by Claude (AI source check; provisional per ADR-015)
- **Evidence:** `data/sources/eu-mdr-2017-745.json#Annex I 23.2`
- **Applies when:** `{"fact": "sterile", "eq": true}`
- **Requires:**
  - `STERILE_INDICATION` (symbol): value of fact `sterilization_method`, blocking, constraint `sterile_phrase_and_symbol_match_method`
- **Fixtures:** REQUIRED: sterile device; NOT_APPLICABLE: non-sterile device; UNKNOWN: sterility unknown
- **Verification notes:** 23.2(l): 'if the device is supplied sterile, an indication of its sterile state and the sterilisation method'.
- **Official text (saved excerpt):**
  > **Annex I 23.2, cited clause:** (l) if the device is supplied sterile, an indication of its sterile state and the sterilisation method;

- **Rule notes:** The required value is the method itself, so a method change shows up as VALUE_DRIFT. The renderer maps EO to phrase STERILE_EO and symbol STERILE_EO.
<details><summary>Full saved excerpt: Annex I 23.2</summary>

23.2. Information on the label The label shall bear all of the following particulars: (a) the name or trade name of the device; (b) the details strictly necessary for a user to identify the device, the contents of the packaging and, where it is not obvious for the user, the intended purpose of the device; (c) the name, registered trade name or registered trade mark of the manufacturer and the address of its registered place of business; (d) if the manufacturer has its registered place of business outside the Union, the name of the authorised representative and address of the registered place of business of the authorised representative; (e) where applicable, an indication that the device contains or incorporates: — a medicinal substance, including a human blood or plasma derivative, or — tissues or cells, or their derivatives, of human origin, or — tissues or cells of animal origin, or their derivatives, as referred to in Regulation (EU) No 722/2012; (f) where applicable, information labelled in accordance with Section 10.4.5.; (g) the lot number or the serial number of the device preceded by the words LOT NUMBER or SERIAL NUMBER or an equivalent symbol, as appropriate; (h) the UDI carrier referred to in Article 27(4) and Part C of Annex VII; (i) an unambiguous indication of t the time limit for using or implanting the device safely, expressed at least in terms of year and month, where this is relevant; (j) where there is no indication of the date until when it may be used safely, the date of manufacture. This date of manufacture may be included as part of the lot number or serial number, provided the date is clearly identifiable; (k) an indication of any special storage and/or handling condition that applies; (l) if the device is supplied sterile, an indication of its sterile state and the sterilisation method; (m) warnings or precautions to be taken that need to be brought to the immediate attention of the user of the device, and to any other person. This information may be kept to a minimum in which case more detailed information shall appear in the instructions for use, taking into account the intended users; (n) if the device is intended for single use, an indication of that fact. A manufacturer's indication of single use shall be consistent across the Union; (o) if the device is a single-use device that has been reprocessed, an indication of that fact, the number of reprocessing cycles already performed, and any limitation as regards the number of reprocessing cycles; (p) if the device is custom-made, the words ‘custom-made device’; (q) an indication that the device is a medical device. If the device is intended for clinical investigation only, the words ‘exclusively for clinical investigation’; (r) in the case of devices that are composed of substances or of combinations of substances that are intended to be introduced into the human body via a body orifice or applied to the skin and that are absorbed by or locally dispersed in the human body, the overall qualitative composition of the device and quantitative information on the main constituent or constituents responsible for achieving the principal intended action; (s) for active implantable devices, the serial number, and for other implantable devices, the serial number or the lot number.

</details>

Human sign-off: [ ] scope  [ ] requirement  [ ] exceptions  [ ] recorded

## 10. EU-UDI-CARRIER@1.0: UDI carrier on the label and higher packaging levels

- **File:** `data/curated_rules/rules/eu-udi-carrier.yaml`
- **Basis:** regulation  ·  **Authority:** European Union
- **Exact clause:** Regulation (EU) 2017/745 Art. 27(1)(a), 27(4); Annex I 23.2(h); Annex VI Part C
- **Verified:** 2026-11-21 by Claude (AI source check; provisional per ADR-015)
- **Evidence:** `data/sources/eu-mdr-2017-745.json#Article 27(1)-(4)`
- **Applies when:** `{"all": [{"context": "pack_level", "in": ["unit", "shelf"]}, {"fact": "custom_made_device", "eq": false}]}`
- **Requires:**
  - `UDI_DI` (machine_readable_and_hri): value of fact `approved_gtin`, blocking, constraint `udi_di_matches_approved_and_pi_present`
- **Fixtures:** REQUIRED: standard device, unit pouch; NOT_APPLICABLE: custom-made device; UNKNOWN: custom-made status unknown
- **Verification notes:** 27(4): UDI carriers on the label and all higher levels of packaging (not shipping containers). 27(1)(a): a UDI comprises UDI-DI and UDI-PI, so the constraint requires PI too. 27(1): custom-made and investigational devices excluded.
- **Official text (saved excerpt):**
  > **Article 27(1)-(4), cited clause:** (a) production of a UDI that comprises the following: (i) a UDI device identifier (‘UDI-DI’) specific to a manufacturer and a device, providing access to the information laid down in Part B of Annex VI; (ii) a UDI production identifier (‘UDI-PI’) that identifies the unit of device production and if applicable the packaged devices, as specified in Part C of Annex VI;

<details><summary>Full saved excerpt: Article 27(1)-(4)</summary>

Article 27 Unique Device Identification system 1. The Unique Device Identification system (‘UDI system’) described in Part C of Annex VI shall allow the identification and facilitate the traceability of devices, other than custom-made and investigational devices, and shall consist of the following: (a) production of a UDI that comprises the following: (i) a UDI device identifier (‘UDI-DI’) specific to a manufacturer and a device, providing access to the information laid down in Part B of Annex VI; (ii) a UDI production identifier (‘UDI-PI’) that identifies the unit of device production and if applicable the packaged devices, as specified in Part C of Annex VI; (b) placing of the UDI on the label of the device or on its packaging; (c) storage of the UDI by economic operators, health institutions and healthcare professionals, in accordance with the conditions laid down in paragraphs 8 and 9 of this Article respectively; (d) establishment of an electronic system for Unique Device Identification (‘UDI database’) in accordance with Article 28. 2. The Commission shall, by means of implementing acts, designate one or several entities to operate a system for assignment of UDIs pursuant to this Regulation (‘issuing entity’). That entity or those entities shall satisfy all of the following criteria: (a) the entity is an organisation with legal personality; (b) its system for the assignment of UDIs is adequate to identify a device throughout its distribution and use in accordance with the requirements of this Regulation; (c) its system for the assignment of UDIs conforms to the relevant international standards; (d) the entity gives access to its system for the assignment of UDIs to all interested users in accordance with a set of predetermined and transparent terms and conditions; (e) the entity undertakes to do the following: (i) operate its system for the assignment of UDIs for at least 10 years after its designation; (ii) make available to the Commission and to the Member States, upon request, information concerning its system for the assignment of UDIs; (iii) remain in compliance with the criteria for designation and the terms of designation. When designating issuing entities, the Commission shall endeavour to ensure that UDI carriers, as defined in Part C of Annex VI, are universally readable regardless of the system used by the issuing entity, with a view to minimising financial and administrative burdens for economic operators and health institutions. 3. Before placing a device, other than a custom-made device, on the market, the manufacturer shall assign to the device and, if applicable, to all higher levels of packaging, a UDI created in compliance with the rules of the issuing entity designated by the Commission in accordance with paragraph 2. Before a device, other than a custom-made or investigational device, is placed on the market the manufacturer shall ensure that the information referred to in Part B of Annex VI of the device in question are correctly submitted and transferred to the UDI database referred to in Article 28. 4. UDI carriers shall be placed on the label of the device and on all higher levels of packaging. Higher levels of packaging shall not be understood to include shipping containers.

</details>

Human sign-off: [ ] scope  [ ] requirement  [ ] exceptions  [ ] recorded

## 11. EU-AUTHORISED-REP@1.0: Name and address of the EU authorised representative (non-EU manufacturer)

- **File:** `data/curated_rules/proposed/eu-authorised-rep.yaml`
- **Basis:** regulation  ·  **Authority:** European Union
- **Exact clause:** Regulation (EU) 2017/745 Annex I 23.2(d)
- **Verified:** 2026-12-07 by Claude (AI source check; provisional per ADR-015)
- **Evidence:** `data/sources/eu-mdr-2017-745.json#Annex I 23.2`
- **Applies when:** `{"all": [{"fact": "manufacturer_outside_eu", "eq": true}, {"fact": "in_package_form", "eq": true}]}`
- **Requires:**
  - `AUTHORISED_REP_NAME` (text): value of fact `authorised_rep_name`, blocking
  - `AUTHORISED_REP_ADDRESS` (text): value of fact `authorised_rep_address`, blocking
- **Fixtures:** REQUIRED: non-EU manufacturer, unit pouch; NOT_APPLICABLE: EU-based manufacturer; UNKNOWN: manufacturer location unknown
- **Verification notes:** 23.2(d): 'if the manufacturer has its registered place of business outside the Union, the name of the authorised representative and address of the registered place of business of the authorised representative'. Text is required; the authorised-representative symbol is optional. If a symbol is added later, ISO 15223-1:2021/Amd 1:2025 replaced 'EC REP' with a non-country-specific design (not modelled; licensed artwork).
- **Official text (saved excerpt):**
  > **Annex I 23.2, cited clause:** (d) if the manufacturer has its registered place of business outside the Union, the name of the authorised representative and address of the registered place of business of the authorised representative;

<details><summary>Full saved excerpt: Annex I 23.2</summary>

23.2. Information on the label The label shall bear all of the following particulars: (a) the name or trade name of the device; (b) the details strictly necessary for a user to identify the device, the contents of the packaging and, where it is not obvious for the user, the intended purpose of the device; (c) the name, registered trade name or registered trade mark of the manufacturer and the address of its registered place of business; (d) if the manufacturer has its registered place of business outside the Union, the name of the authorised representative and address of the registered place of business of the authorised representative; (e) where applicable, an indication that the device contains or incorporates: — a medicinal substance, including a human blood or plasma derivative, or — tissues or cells, or their derivatives, of human origin, or — tissues or cells of animal origin, or their derivatives, as referred to in Regulation (EU) No 722/2012; (f) where applicable, information labelled in accordance with Section 10.4.5.; (g) the lot number or the serial number of the device preceded by the words LOT NUMBER or SERIAL NUMBER or an equivalent symbol, as appropriate; (h) the UDI carrier referred to in Article 27(4) and Part C of Annex VII; (i) an unambiguous indication of t the time limit for using or implanting the device safely, expressed at least in terms of year and month, where this is relevant; (j) where there is no indication of the date until when it may be used safely, the date of manufacture. This date of manufacture may be included as part of the lot number or serial number, provided the date is clearly identifiable; (k) an indication of any special storage and/or handling condition that applies; (l) if the device is supplied sterile, an indication of its sterile state and the sterilisation method; (m) warnings or precautions to be taken that need to be brought to the immediate attention of the user of the device, and to any other person. This information may be kept to a minimum in which case more detailed information shall appear in the instructions for use, taking into account the intended users; (n) if the device is intended for single use, an indication of that fact. A manufacturer's indication of single use shall be consistent across the Union; (o) if the device is a single-use device that has been reprocessed, an indication of that fact, the number of reprocessing cycles already performed, and any limitation as regards the number of reprocessing cycles; (p) if the device is custom-made, the words ‘custom-made device’; (q) an indication that the device is a medical device. If the device is intended for clinical investigation only, the words ‘exclusively for clinical investigation’; (r) in the case of devices that are composed of substances or of combinations of substances that are intended to be introduced into the human body via a body orifice or applied to the skin and that are absorbed by or locally dispersed in the human body, the overall qualitative composition of the device and quantitative information on the main constituent or constituents responsible for achieving the principal intended action; (s) for active implantable devices, the serial number, and for other implantable devices, the serial number or the lot number.

</details>

Human sign-off: [ ] scope  [ ] requirement  [ ] exceptions  [ ] recorded

## 12. EU-CUSTOM-MADE@1.0: The words "custom-made device" on a custom-made device (EU label)

- **File:** `data/curated_rules/proposed/eu-custom-made.yaml`
- **Basis:** regulation  ·  **Authority:** European Union
- **Exact clause:** Regulation (EU) 2017/745 Annex I 23.2(p)
- **Verified:** 2026-12-09 by Claude (AI source check; provisional per ADR-015)
- **Evidence:** `data/sources/eu-mdr-2017-745.json#Annex I 23.2`
- **Applies when:** `{"fact": "custom_made_device", "eq": true}`
- **Requires:**
  - `CUSTOM_MADE_STATEMENT` (phrase): phrase `CUSTOM_MADE_DEVICE`, blocking
- **Fixtures:** REQUIRED: custom-made device; NOT_APPLICABLE: series-produced device; UNKNOWN: not stated
- **Verification notes:** 23.2(p): 'if the device is custom-made, the words custom-made device'. The active EU-CE-MARK rule already exempts custom-made devices from CE marking (custom_made_device = false). The German and French wording is the usual EU term, written by AI and unreviewed; the phrases are drafts, so the release gate blocks a custom-made label until a person approves them.
- **Official text (saved excerpt):**
  > **Annex I 23.2, cited clause:** (p) if the device is custom-made, the words ‘custom-made device’;

<details><summary>Full saved excerpt: Annex I 23.2</summary>

23.2. Information on the label The label shall bear all of the following particulars: (a) the name or trade name of the device; (b) the details strictly necessary for a user to identify the device, the contents of the packaging and, where it is not obvious for the user, the intended purpose of the device; (c) the name, registered trade name or registered trade mark of the manufacturer and the address of its registered place of business; (d) if the manufacturer has its registered place of business outside the Union, the name of the authorised representative and address of the registered place of business of the authorised representative; (e) where applicable, an indication that the device contains or incorporates: — a medicinal substance, including a human blood or plasma derivative, or — tissues or cells, or their derivatives, of human origin, or — tissues or cells of animal origin, or their derivatives, as referred to in Regulation (EU) No 722/2012; (f) where applicable, information labelled in accordance with Section 10.4.5.; (g) the lot number or the serial number of the device preceded by the words LOT NUMBER or SERIAL NUMBER or an equivalent symbol, as appropriate; (h) the UDI carrier referred to in Article 27(4) and Part C of Annex VII; (i) an unambiguous indication of t the time limit for using or implanting the device safely, expressed at least in terms of year and month, where this is relevant; (j) where there is no indication of the date until when it may be used safely, the date of manufacture. This date of manufacture may be included as part of the lot number or serial number, provided the date is clearly identifiable; (k) an indication of any special storage and/or handling condition that applies; (l) if the device is supplied sterile, an indication of its sterile state and the sterilisation method; (m) warnings or precautions to be taken that need to be brought to the immediate attention of the user of the device, and to any other person. This information may be kept to a minimum in which case more detailed information shall appear in the instructions for use, taking into account the intended users; (n) if the device is intended for single use, an indication of that fact. A manufacturer's indication of single use shall be consistent across the Union; (o) if the device is a single-use device that has been reprocessed, an indication of that fact, the number of reprocessing cycles already performed, and any limitation as regards the number of reprocessing cycles; (p) if the device is custom-made, the words ‘custom-made device’; (q) an indication that the device is a medical device. If the device is intended for clinical investigation only, the words ‘exclusively for clinical investigation’; (r) in the case of devices that are composed of substances or of combinations of substances that are intended to be introduced into the human body via a body orifice or applied to the skin and that are absorbed by or locally dispersed in the human body, the overall qualitative composition of the device and quantitative information on the main constituent or constituents responsible for achieving the principal intended action; (s) for active implantable devices, the serial number, and for other implantable devices, the serial number or the lot number.

</details>

Human sign-off: [ ] scope  [ ] requirement  [ ] exceptions  [ ] recorded

## 13. EU-DEVICE-NAME@1.0: Name or trade name of the device (EU label)

- **File:** `data/curated_rules/proposed/eu-device-name.yaml`
- **Basis:** regulation  ·  **Authority:** European Union
- **Exact clause:** Regulation (EU) 2017/745 Annex I 23.2(a)
- **Verified:** 2026-12-09 by Claude (AI source check; provisional per ADR-015)
- **Evidence:** `data/sources/eu-mdr-2017-745.json#Annex I 23.2`
- **Applies when:** `{"fact": "in_package_form", "eq": true}`
- **Requires:**
  - `DEVICE_IDENTIFICATION` (text): value of fact `device_name`, blocking
- **Fixtures:** REQUIRED: packaged device, unit pouch; NOT_APPLICABLE: not in package form (not modelled); UNKNOWN: package form unknown
- **Verification notes:** 23.2(a): 'the name or trade name of the device'. Applies to every label of a packaged device; the rule does not judge whether the name itself is adequate.
- **Official text (saved excerpt):**
  > **Annex I 23.2, cited clause:** (a) the name or trade name of the device;

<details><summary>Full saved excerpt: Annex I 23.2</summary>

23.2. Information on the label The label shall bear all of the following particulars: (a) the name or trade name of the device; (b) the details strictly necessary for a user to identify the device, the contents of the packaging and, where it is not obvious for the user, the intended purpose of the device; (c) the name, registered trade name or registered trade mark of the manufacturer and the address of its registered place of business; (d) if the manufacturer has its registered place of business outside the Union, the name of the authorised representative and address of the registered place of business of the authorised representative; (e) where applicable, an indication that the device contains or incorporates: — a medicinal substance, including a human blood or plasma derivative, or — tissues or cells, or their derivatives, of human origin, or — tissues or cells of animal origin, or their derivatives, as referred to in Regulation (EU) No 722/2012; (f) where applicable, information labelled in accordance with Section 10.4.5.; (g) the lot number or the serial number of the device preceded by the words LOT NUMBER or SERIAL NUMBER or an equivalent symbol, as appropriate; (h) the UDI carrier referred to in Article 27(4) and Part C of Annex VII; (i) an unambiguous indication of t the time limit for using or implanting the device safely, expressed at least in terms of year and month, where this is relevant; (j) where there is no indication of the date until when it may be used safely, the date of manufacture. This date of manufacture may be included as part of the lot number or serial number, provided the date is clearly identifiable; (k) an indication of any special storage and/or handling condition that applies; (l) if the device is supplied sterile, an indication of its sterile state and the sterilisation method; (m) warnings or precautions to be taken that need to be brought to the immediate attention of the user of the device, and to any other person. This information may be kept to a minimum in which case more detailed information shall appear in the instructions for use, taking into account the intended users; (n) if the device is intended for single use, an indication of that fact. A manufacturer's indication of single use shall be consistent across the Union; (o) if the device is a single-use device that has been reprocessed, an indication of that fact, the number of reprocessing cycles already performed, and any limitation as regards the number of reprocessing cycles; (p) if the device is custom-made, the words ‘custom-made device’; (q) an indication that the device is a medical device. If the device is intended for clinical investigation only, the words ‘exclusively for clinical investigation’; (r) in the case of devices that are composed of substances or of combinations of substances that are intended to be introduced into the human body via a body orifice or applied to the skin and that are absorbed by or locally dispersed in the human body, the overall qualitative composition of the device and quantitative information on the main constituent or constituents responsible for achieving the principal intended action; (s) for active implantable devices, the serial number, and for other implantable devices, the serial number or the lot number.

</details>

Human sign-off: [ ] scope  [ ] requirement  [ ] exceptions  [ ] recorded

## 14. EU-MD-INDICATION@1.0: Indication that the device is a medical device (EU label)

- **File:** `data/curated_rules/proposed/eu-md-indication.yaml`
- **Basis:** regulation  ·  **Authority:** European Union
- **Exact clause:** Regulation (EU) 2017/745 Annex I 23.2(q)
- **Verified:** 2026-12-07 by Claude (AI source check; provisional per ADR-015)
- **Evidence:** `data/sources/eu-mdr-2017-745.json#Annex I 23.2`
- **Applies when:** `{"fact": "in_package_form", "eq": true}`
- **Requires:**
  - `MEDICAL_DEVICE_INDICATION` (symbol): symbol `MEDICAL_DEVICE`, blocking
- **Fixtures:** REQUIRED: packaged device, unit pouch; REQUIRED: packaged device, shelf pack; NOT_APPLICABLE: not in package form (not modelled)
- **Verification notes:** 23.2(q): 'an indication that the device is a medical device. If the device is intended for clinical investigation only, the words exclusively for clinical investigation'. Shown with the MD symbol (ISO 15223-1 reference unverified, H-4). Custom-made devices carry 23.2(p) wording instead of CE marking; this rule still applies to them, but neither 23.2(p) nor investigational devices are modelled.
- **Official text (saved excerpt):**
  > **Annex I 23.2, cited clause:** (q) an indication that the device is a medical device. If the device is intended for clinical investigation only, the words ‘exclusively for clinical investigation’;

<details><summary>Full saved excerpt: Annex I 23.2</summary>

23.2. Information on the label The label shall bear all of the following particulars: (a) the name or trade name of the device; (b) the details strictly necessary for a user to identify the device, the contents of the packaging and, where it is not obvious for the user, the intended purpose of the device; (c) the name, registered trade name or registered trade mark of the manufacturer and the address of its registered place of business; (d) if the manufacturer has its registered place of business outside the Union, the name of the authorised representative and address of the registered place of business of the authorised representative; (e) where applicable, an indication that the device contains or incorporates: — a medicinal substance, including a human blood or plasma derivative, or — tissues or cells, or their derivatives, of human origin, or — tissues or cells of animal origin, or their derivatives, as referred to in Regulation (EU) No 722/2012; (f) where applicable, information labelled in accordance with Section 10.4.5.; (g) the lot number or the serial number of the device preceded by the words LOT NUMBER or SERIAL NUMBER or an equivalent symbol, as appropriate; (h) the UDI carrier referred to in Article 27(4) and Part C of Annex VII; (i) an unambiguous indication of t the time limit for using or implanting the device safely, expressed at least in terms of year and month, where this is relevant; (j) where there is no indication of the date until when it may be used safely, the date of manufacture. This date of manufacture may be included as part of the lot number or serial number, provided the date is clearly identifiable; (k) an indication of any special storage and/or handling condition that applies; (l) if the device is supplied sterile, an indication of its sterile state and the sterilisation method; (m) warnings or precautions to be taken that need to be brought to the immediate attention of the user of the device, and to any other person. This information may be kept to a minimum in which case more detailed information shall appear in the instructions for use, taking into account the intended users; (n) if the device is intended for single use, an indication of that fact. A manufacturer's indication of single use shall be consistent across the Union; (o) if the device is a single-use device that has been reprocessed, an indication of that fact, the number of reprocessing cycles already performed, and any limitation as regards the number of reprocessing cycles; (p) if the device is custom-made, the words ‘custom-made device’; (q) an indication that the device is a medical device. If the device is intended for clinical investigation only, the words ‘exclusively for clinical investigation’; (r) in the case of devices that are composed of substances or of combinations of substances that are intended to be introduced into the human body via a body orifice or applied to the skin and that are absorbed by or locally dispersed in the human body, the overall qualitative composition of the device and quantitative information on the main constituent or constituents responsible for achieving the principal intended action; (s) for active implantable devices, the serial number, and for other implantable devices, the serial number or the lot number.

</details>

Human sign-off: [ ] scope  [ ] requirement  [ ] exceptions  [ ] recorded

## 15. EU-MFR-NAME-ADDRESS@1.0: Name and address of the manufacturer (EU label)

- **File:** `data/curated_rules/proposed/eu-mfr-name-address.yaml`
- **Basis:** regulation  ·  **Authority:** European Union
- **Exact clause:** Regulation (EU) 2017/745 Annex I 23.2(c)
- **Verified:** 2026-11-23 by Claude (AI source check; provisional per ADR-015)
- **Evidence:** `data/sources/eu-mdr-2017-745.json#Annex I 23.2`
- **Applies when:** `{"all": [{"context": "market", "eq": "EU"}, {"fact": "in_package_form", "eq": true}]}`
- **Requires:**
  - `MANUFACTURER_NAME` (text): value of fact `manufacturer_name`, blocking
  - `MANUFACTURER_ADDRESS` (text): value of fact `manufacturer_address`, blocking
- **Fixtures:** REQUIRED: packaged device on the EU market; REQUIRED: shelf pack on the EU market; NOT_APPLICABLE: not in package form (not modelled; see limitation)
- **Verification notes:** 23.2(c): 'the name, registered trade name or registered trade mark of the manufacturer and the address of its registered place of business'. The model's quote matched the saved text exactly at [307:440].
- **Official text (saved excerpt):**
  > **Annex I 23.2, cited clause:** (c) the name, registered trade name or registered trade mark of the manufacturer and the address of its registered place of business;

- **Rule notes:** AI-originated (AODCL BL-01, POST-HOC run). The manufacturer here is outside the Union, so 23.2(d) (authorised representative) also applies; it needs facts LabelTwin does not model and is NOT covered by this rule.
<details><summary>Full saved excerpt: Annex I 23.2</summary>

23.2. Information on the label The label shall bear all of the following particulars: (a) the name or trade name of the device; (b) the details strictly necessary for a user to identify the device, the contents of the packaging and, where it is not obvious for the user, the intended purpose of the device; (c) the name, registered trade name or registered trade mark of the manufacturer and the address of its registered place of business; (d) if the manufacturer has its registered place of business outside the Union, the name of the authorised representative and address of the registered place of business of the authorised representative; (e) where applicable, an indication that the device contains or incorporates: — a medicinal substance, including a human blood or plasma derivative, or — tissues or cells, or their derivatives, of human origin, or — tissues or cells of animal origin, or their derivatives, as referred to in Regulation (EU) No 722/2012; (f) where applicable, information labelled in accordance with Section 10.4.5.; (g) the lot number or the serial number of the device preceded by the words LOT NUMBER or SERIAL NUMBER or an equivalent symbol, as appropriate; (h) the UDI carrier referred to in Article 27(4) and Part C of Annex VII; (i) an unambiguous indication of t the time limit for using or implanting the device safely, expressed at least in terms of year and month, where this is relevant; (j) where there is no indication of the date until when it may be used safely, the date of manufacture. This date of manufacture may be included as part of the lot number or serial number, provided the date is clearly identifiable; (k) an indication of any special storage and/or handling condition that applies; (l) if the device is supplied sterile, an indication of its sterile state and the sterilisation method; (m) warnings or precautions to be taken that need to be brought to the immediate attention of the user of the device, and to any other person. This information may be kept to a minimum in which case more detailed information shall appear in the instructions for use, taking into account the intended users; (n) if the device is intended for single use, an indication of that fact. A manufacturer's indication of single use shall be consistent across the Union; (o) if the device is a single-use device that has been reprocessed, an indication of that fact, the number of reprocessing cycles already performed, and any limitation as regards the number of reprocessing cycles; (p) if the device is custom-made, the words ‘custom-made device’; (q) an indication that the device is a medical device. If the device is intended for clinical investigation only, the words ‘exclusively for clinical investigation’; (r) in the case of devices that are composed of substances or of combinations of substances that are intended to be introduced into the human body via a body orifice or applied to the skin and that are absorbed by or locally dispersed in the human body, the overall qualitative composition of the device and quantitative information on the main constituent or constituents responsible for achieving the principal intended action; (s) for active implantable devices, the serial number, and for other implantable devices, the serial number or the lot number.

</details>

Human sign-off: [ ] scope  [ ] requirement  [ ] exceptions  [ ] recorded

## 16. EU-PACKAGE-CONTENTS@1.0: Contents of the packaging, as the number of devices in a shelf pack (EU label)

- **File:** `data/curated_rules/proposed/eu-package-contents.yaml`
- **Basis:** regulation  ·  **Authority:** European Union
- **Exact clause:** Regulation (EU) 2017/745 Annex I 23.2(b)
- **Verified:** 2026-12-09 by Claude (AI source check; provisional per ADR-015)
- **Evidence:** `data/sources/eu-mdr-2017-745.json#Annex I 23.2`
- **Applies when:** `{"all": [{"fact": "in_package_form", "eq": true}, {"context": "pack_level", "eq": "shelf"}]}`
- **Requires:**
  - `PACKAGE_CONTENTS` (text): value of fact `units_per_pack`, blocking
- **Fixtures:** REQUIRED: shelf pack; NOT_APPLICABLE: unit pouch (one device, obvious); UNKNOWN: package form unknown
- **Verification notes:** 23.2(b): 'the details strictly necessary for a user to identify the device, the contents of the packaging and, where it is not obvious for the user, the intended purpose of the device'. INTERPRETATION for a human to confirm: a unit pouch holds one device, which is obvious, so only the shelf pack must state how many it holds. The identification details are covered by the header (name, size, REF) and the intended purpose is taken as obvious for a CVC; neither is encoded here.
- **Official text (saved excerpt):**
  > **Annex I 23.2, cited clause:** (b) the details strictly necessary for a user to identify the device, the contents of the packaging and, where it is not obvious for the user, the intended purpose of the device;

<details><summary>Full saved excerpt: Annex I 23.2</summary>

23.2. Information on the label The label shall bear all of the following particulars: (a) the name or trade name of the device; (b) the details strictly necessary for a user to identify the device, the contents of the packaging and, where it is not obvious for the user, the intended purpose of the device; (c) the name, registered trade name or registered trade mark of the manufacturer and the address of its registered place of business; (d) if the manufacturer has its registered place of business outside the Union, the name of the authorised representative and address of the registered place of business of the authorised representative; (e) where applicable, an indication that the device contains or incorporates: — a medicinal substance, including a human blood or plasma derivative, or — tissues or cells, or their derivatives, of human origin, or — tissues or cells of animal origin, or their derivatives, as referred to in Regulation (EU) No 722/2012; (f) where applicable, information labelled in accordance with Section 10.4.5.; (g) the lot number or the serial number of the device preceded by the words LOT NUMBER or SERIAL NUMBER or an equivalent symbol, as appropriate; (h) the UDI carrier referred to in Article 27(4) and Part C of Annex VII; (i) an unambiguous indication of t the time limit for using or implanting the device safely, expressed at least in terms of year and month, where this is relevant; (j) where there is no indication of the date until when it may be used safely, the date of manufacture. This date of manufacture may be included as part of the lot number or serial number, provided the date is clearly identifiable; (k) an indication of any special storage and/or handling condition that applies; (l) if the device is supplied sterile, an indication of its sterile state and the sterilisation method; (m) warnings or precautions to be taken that need to be brought to the immediate attention of the user of the device, and to any other person. This information may be kept to a minimum in which case more detailed information shall appear in the instructions for use, taking into account the intended users; (n) if the device is intended for single use, an indication of that fact. A manufacturer's indication of single use shall be consistent across the Union; (o) if the device is a single-use device that has been reprocessed, an indication of that fact, the number of reprocessing cycles already performed, and any limitation as regards the number of reprocessing cycles; (p) if the device is custom-made, the words ‘custom-made device’; (q) an indication that the device is a medical device. If the device is intended for clinical investigation only, the words ‘exclusively for clinical investigation’; (r) in the case of devices that are composed of substances or of combinations of substances that are intended to be introduced into the human body via a body orifice or applied to the skin and that are absorbed by or locally dispersed in the human body, the overall qualitative composition of the device and quantitative information on the main constituent or constituents responsible for achieving the principal intended action; (s) for active implantable devices, the serial number, and for other implantable devices, the serial number or the lot number.

</details>

Human sign-off: [ ] scope  [ ] requirement  [ ] exceptions  [ ] recorded

## 17. EU-USE-BY-DATE@1.0: Use-by date (time limit for safe use), EU label

- **File:** `data/curated_rules/proposed/eu-use-by-date.yaml`
- **Basis:** regulation  ·  **Authority:** European Union
- **Exact clause:** Regulation (EU) 2017/745 Annex I 23.2(i)
- **Verified:** 2026-12-07 by Claude (AI source check; provisional per ADR-015)
- **Evidence:** `data/sources/eu-mdr-2017-745.json#Annex I 23.2`
- **Applies when:** `{"all": [{"fact": "has_expiration_date", "eq": true}, {"fact": "in_package_form", "eq": true}]}`
- **Requires:**
  - `USE_BY_DATE` (symbol): symbol `USE_BY`, blocking, constraint `use_by_date_next_to_symbol_yyyy_mm_dd`
- **Fixtures:** REQUIRED: sterile device with a shelf life, unit pouch; REQUIRED: shelf pack with a shelf life; NOT_APPLICABLE: device with no use-by date (not relevant); UNKNOWN: use-by status unknown
- **Verification notes:** 23.2(i): 'an unambiguous indication of the time limit for using or implanting the device safely, expressed at least in terms of year and month, where this is relevant'. Interpretation (engineering, H-5 style): 'where this is relevant' = the device has a use-by date (fact has_expiration_date, GUDID field). The label prints the date in full (YYYY-MM-DD), which also satisfies 'at least year and month'. The saved excerpt contains the source's typo 't the'.
- **Official text (saved excerpt):**
  > **Annex I 23.2, cited clause:** (i) an unambiguous indication of t the time limit for using or implanting the device safely, expressed at least in terms of year and month, where this is relevant;

- **Rule notes:** The date is computed from the production date and shelf_life_months (M-6) and printed next to the use-by symbol (schematic placeholder; ISO 15223-1 reference unverified, H-4). The GS1 barcode already carries AI (17); this rule requires the human-readable indication for users.
<details><summary>Full saved excerpt: Annex I 23.2</summary>

23.2. Information on the label The label shall bear all of the following particulars: (a) the name or trade name of the device; (b) the details strictly necessary for a user to identify the device, the contents of the packaging and, where it is not obvious for the user, the intended purpose of the device; (c) the name, registered trade name or registered trade mark of the manufacturer and the address of its registered place of business; (d) if the manufacturer has its registered place of business outside the Union, the name of the authorised representative and address of the registered place of business of the authorised representative; (e) where applicable, an indication that the device contains or incorporates: — a medicinal substance, including a human blood or plasma derivative, or — tissues or cells, or their derivatives, of human origin, or — tissues or cells of animal origin, or their derivatives, as referred to in Regulation (EU) No 722/2012; (f) where applicable, information labelled in accordance with Section 10.4.5.; (g) the lot number or the serial number of the device preceded by the words LOT NUMBER or SERIAL NUMBER or an equivalent symbol, as appropriate; (h) the UDI carrier referred to in Article 27(4) and Part C of Annex VII; (i) an unambiguous indication of t the time limit for using or implanting the device safely, expressed at least in terms of year and month, where this is relevant; (j) where there is no indication of the date until when it may be used safely, the date of manufacture. This date of manufacture may be included as part of the lot number or serial number, provided the date is clearly identifiable; (k) an indication of any special storage and/or handling condition that applies; (l) if the device is supplied sterile, an indication of its sterile state and the sterilisation method; (m) warnings or precautions to be taken that need to be brought to the immediate attention of the user of the device, and to any other person. This information may be kept to a minimum in which case more detailed information shall appear in the instructions for use, taking into account the intended users; (n) if the device is intended for single use, an indication of that fact. A manufacturer's indication of single use shall be consistent across the Union; (o) if the device is a single-use device that has been reprocessed, an indication of that fact, the number of reprocessing cycles already performed, and any limitation as regards the number of reprocessing cycles; (p) if the device is custom-made, the words ‘custom-made device’; (q) an indication that the device is a medical device. If the device is intended for clinical investigation only, the words ‘exclusively for clinical investigation’; (r) in the case of devices that are composed of substances or of combinations of substances that are intended to be introduced into the human body via a body orifice or applied to the skin and that are absorbed by or locally dispersed in the human body, the overall qualitative composition of the device and quantitative information on the main constituent or constituents responsible for achieving the principal intended action; (s) for active implantable devices, the serial number, and for other implantable devices, the serial number or the lot number.

</details>

Human sign-off: [ ] scope  [ ] requirement  [ ] exceptions  [ ] recorded

## 18. US-DATE-FORMAT@1.0: Printed use-by date in YYYY-MM-DD format (demo policy; format from 21 CFR 801.18)

- **File:** `data/curated_rules/proposed/us-date-format.yaml`
- **Basis:** demo  ·  **Authority:** FDA
- **Exact clause:** 21 CFR 801.18(a); exceptions 801.18(b)(1) NDC combination products, (b)(2) subchapter J electronic products
- **Verified:** 2026-12-07 by Claude (AI source check; provisional per ADR-015)
- **Evidence:** `data/sources/ecfr-21-801-18.json#801.18`
- **Applies when:** `{"all": [{"fact": "has_expiration_date", "eq": true}, {"fact": "in_package_form", "eq": true}]}`
- **Requires:**
  - `USE_BY_DATE` (symbol): symbol `USE_BY`, blocking, constraint `use_by_date_next_to_symbol_yyyy_mm_dd`
- **Fixtures:** REQUIRED: device with an expiration date; NOT_APPLICABLE: device without an expiration date
- **Verification notes:** 801.18(a): 'Whenever the label of a medical device includes a printed expiration date ... the date must be presented ... year, using four digits; followed by the month, using two digits; followed by the day, using two digits; each separated by hyphens.' Exceptions (b)(1)/(b)(2) do not apply to this fictional catheter (no NDC, not a subchapter J electronic product); neither is modelled as a fact.
- **Official text (saved excerpt):**
  > **801.18, cited clause:** (a) In general. Whenever the label of a medical device includes a printed expiration date, date of manufacture, or any other date intended to be brought to the attention of the user of the device, the date must be presented in the following format: The year, using four digits; followed by the month, using two digits; followed by the day, using two digits; each separated by hyphens. For example, January 2, 2014, must be presented as 2014-01-02.
  > **801.18, cited clause:** (b) Exceptions. (1) A combination product that properly bears a National Drug Code (NDC) number is not subject to the requirements of paragraph (a) of this section. (2) If the device is an electronic product to which a standard is applicable under subchapter J of this chapter, Radiological Health, the date of manufacture shall be presented as required by § 1010.3(a)(2)(ii) of this chapter. [78 FR 58818, Sept. 24, 2013]

<details><summary>Full saved excerpt: 801.18</summary>

§ 801.18 Format of dates provided on a medical device label. (a) In general. Whenever the label of a medical device includes a printed expiration date, date of manufacture, or any other date intended to be brought to the attention of the user of the device, the date must be presented in the following format: The year, using four digits; followed by the month, using two digits; followed by the day, using two digits; each separated by hyphens. For example, January 2, 2014, must be presented as 2014-01-02. (b) Exceptions. (1) A combination product that properly bears a National Drug Code (NDC) number is not subject to the requirements of paragraph (a) of this section. (2) If the device is an electronic product to which a standard is applicable under subchapter J of this chapter, Radiological Health, the date of manufacture shall be presented as required by § 1010.3(a)(2)(ii) of this chapter. [78 FR 58818, Sept. 24, 2013]

</details>

Human sign-off: [ ] scope  [ ] requirement  [ ] exceptions  [ ] recorded
