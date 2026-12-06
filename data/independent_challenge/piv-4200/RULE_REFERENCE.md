Snapshot of the project rule definitions supplied to explain the worked answers. Applicability here describes the implemented subset.
The outside preparer can consult the same rule definitions and saved source text when devising fresh cases.

## EU-CE-MARK@1.0

Market: EU
Citation: Regulation (EU) 2017/745 Article 20; Annex V (custom-made devices do not bear CE marking)
Saved source: data/sources/eu-mdr-2017-745.json#Article 20
Applicability: {"fact": "custom_made_device", "eq": false}

| Required element | Type | Value reference |
|---|---|---|
| CE_MARK | symbol | {'symbol': 'CE_MARK'} |
| CE_NOTIFIED_BODY_ID | text | {'fact': 'eu_notified_body_id'} |

## EU-LOT-NUMBER@1.0

Market: EU
Citation: Regulation (EU) 2017/745 Annex I, Chapter III, Section 23.2(g)
Saved source: data/sources/eu-mdr-2017-745.json#Annex I 23.2
Applicability: {"fact": "has_lot_or_batch_number", "eq": true}

| Required element | Type | Value reference |
|---|---|---|
| LOT_NUMBER | symbol | {'symbol': 'LOT'} |

## EU-SINGLE-USE@1.0

Market: EU
Citation: Regulation (EU) 2017/745 Annex I, Chapter III, Section 23.2(n) (symbol: company policy)
Saved source: data/sources/eu-mdr-2017-745.json#Annex I 23.2
Applicability: {"fact": "single_use", "eq": true}

| Required element | Type | Value reference |
|---|---|---|
| SINGLE_USE_STATEMENT | phrase | {'phrase': 'SINGLE_USE'} |
| DO_NOT_REUSE_SYMBOL | symbol | {'symbol': 'DO_NOT_REUSE'} |

## EU-STERILE-INDICATION@1.0

Market: EU
Citation: Regulation (EU) 2017/745 Annex I, Chapter III, Section 23.2(l)
Saved source: data/sources/eu-mdr-2017-745.json#Annex I 23.2
Applicability: {"fact": "sterile", "eq": true}

| Required element | Type | Value reference |
|---|---|---|
| STERILE_INDICATION | symbol | {'fact': 'sterilization_method'} |

## EU-UDI-CARRIER@1.0

Market: EU
Citation: Regulation (EU) 2017/745 Article 27(4); Annex VI Part C (custom-made devices excluded)
Saved source: data/sources/eu-mdr-2017-745.json#Article 27(1)-(4)
Applicability: {"all": [{"context": "pack_level", "in": ["unit", "shelf"]}, {"fact": "custom_made_device", "eq": false}]}

| Required element | Type | Value reference |
|---|---|---|
| UDI_DI | machine_readable_and_hri | {'fact': 'approved_gtin'} |

## US-MFR-NAME-PLACE@1.0

Market: US
Citation: 21 CFR 801.1 (name and place of business on the label of a device in package form)
Saved source: data/sources/ecfr-21-801.json#801.1
Applicability: {"fact": "in_package_form", "eq": true}

| Required element | Type | Value reference |
|---|---|---|
| MANUFACTURER_NAME | text | {'fact': 'manufacturer_name'} |
| MANUFACTURER_ADDRESS | text | {'fact': 'manufacturer_address'} |

## US-MR-CONDITIONAL-DEMO@1.0

Market: US
Citation: FDA MR guidance (Oct 2023) - MRI Safety Labeling, MR Conditional
Saved source: data/sources/fda-mr-guidance-2023.json#MR Conditional
Applicability: {"fact": "mri_safety", "eq": "MR Conditional"}

| Required element | Type | Value reference |
|---|---|---|
| MR_CONDITIONAL_SYMBOL | symbol | {'symbol': 'MR_CONDITIONAL'} |
| MR_CONDITIONS_STATEMENT | phrase | {'phrase': 'MR_CONDITIONAL_STATEMENT'} |

## US-MR-UNSAFE-DEMO@1.0

Market: US
Citation: FDA MR guidance (Oct 2023) - MRI Safety Labeling, MR Unsafe
Saved source: data/sources/fda-mr-guidance-2023.json#MR Unsafe
Applicability: {"fact": "mri_safety", "eq": "MR Unsafe"}

| Required element | Type | Value reference |
|---|---|---|
| MR_UNSAFE_SYMBOL | symbol | {'symbol': 'MR_UNSAFE'} |

## US-RX-ONLY@1.0

Market: US
Citation: 21 CFR 801.109(b)(1) ('Rx only' or the caution statement)
Saved source: data/sources/ecfr-21-801.json#801.109
Applicability: {"fact": "rx_device", "eq": true}

| Required element | Type | Value reference |
|---|---|---|
| RX_STATEMENT | phrase | {'phrase': 'RX_ONLY'} |

## US-UDI-LABEL@1.0

Market: US
Citation: 21 CFR 801.20(a) (label and every device package bear a UDI); 801.40 (plain-text + AIDC; production identifier when lot/expiry on label); exceptions per 801.20(b)
Saved source: data/sources/ecfr-21-801.json#801.20,801.40,801.30
Applicability: {"context": "pack_level", "in": ["unit", "shelf"]}

| Required element | Type | Value reference |
|---|---|---|
| UDI_DI | machine_readable_and_hri | {'fact': 'approved_gtin'} |

