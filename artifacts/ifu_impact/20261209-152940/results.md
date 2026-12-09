# IFU impact of the 22 frozen change events

Run 2026-12-09T15:29:40+00:00. Sections `data\ifu\sections.yaml`, approved IFU `data\ifu\baseline_ifu.yaml`, key `data\ifu\expected_impact_v1.yaml` (hand-written by the same author before the first run). **22 of 22 events match the key**; 12 events change at least one IFU.

| Event | Change | IFUs affected | Sections | Matches key |
|---|---|---|---|---|
| CE-01 | Demo A: mri_safety MR Unsafe -> MR Conditional, whole family | EU-de, EU-en, EU-fr, US-en | MR_CONDITIONS, MR_UNSAFE_WARNING | yes |
| CE-02 | mri_safety -> MR Conditional for one SKU only | EU-de, EU-en, EU-fr, US-en | MR_CONDITIONS, MR_UNSAFE_WARNING | yes |
| CE-03 | mri_safety -> 'Labeling does not contain MRI Safety Information' | EU-de, EU-en, EU-fr, US-en | MR_UNSAFE_WARNING | yes |
| CE-04 | rx_device true -> false | - | - | yes |
| CE-05 | rx_device becomes unknown (null) | - | - | yes |
| CE-06 | A UDI labeling exception is claimed (exemption -> RA judgment) | - | - | yes |
| CE-07 | Device becomes custom-made | - | - | yes |
| CE-08 | Sterilisation method EO -> RADIATION | EU-de, EU-en, EU-fr, US-en | STERILE_BARRIER_DAMAGED | yes |
| CE-09 | Device no longer supplied sterile | EU-de, EU-en, EU-fr, US-en | STERILE_BARRIER_DAMAGED | yes |
| CE-10 | Device becomes reusable | EU-de, EU-en, EU-fr | SINGLE_USE_REUSE_RISKS | yes |
| CE-11 | Device no longer lot-controlled (pre-existing EU shelf gap disappears) | - | - | yes |
| CE-12 | Manufacturer address changes (no EU rule encodes the address: coverage gap M-11) | EU-de, EU-en, EU-fr, US-en | MANUFACTURER_DETAILS | yes |
| CE-13 | Notified body changes | - | - | yes |
| CE-14 | Device no longer in package form | - | - | yes |
| CE-15 | New GTIN for the CVC-7020-15-1L unit pouch only | - | - | yes |
| CE-16 | One SKU: MR Conditional AND becomes OTC (two facts at once) | EU-de, EU-en, EU-fr, US-en | MR_CONDITIONS, MR_UNSAFE_WARNING | yes |
| CE-17 | Length changes in both PLM and ERP (no rule uses length): false-positive probe | EU-de, EU-en, EU-fr, US-en | DEVICE_DESCRIPTION | yes |
| CE-18 | PLM and ERP disagree on length for one SKU (CONFLICT blocks all its variants) | EU-de, EU-en, EU-fr, US-en | DEVICE_DESCRIPTION | yes |
| CE-19 | Sterility becomes unknown (null) | EU-de, EU-en, EU-fr, US-en | STERILE_BARRIER_DAMAGED | yes |
| CE-20 | Rule version change with no change in meaning: US-RX-ONLY 1.0 -> 1.1 (justification drift, artwork unchanged) | - | - | yes |
| CE-21 | EU-SINGLE-USE 1.0 -> 1.1 drops the policy-only DO_NOT_REUSE symbol | - | - | yes |
| CE-22 | No longer has a use-by date (no encoded rule uses it: coverage gap M-11) | EU-de, EU-en, EU-fr, US-en | STORAGE_SHELF_LIFE | yes |

A synthetic family and a section list written by an AI; not reviewed by a regulatory professional. 'Not affected' means not affected under this list.
