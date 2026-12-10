# Blind symbol finder on damaged pictures

Run 2026-12-10T00:14:42+00:00. 8 labels of one SKU, 26 placed symbols per condition, threshold 0.88. The pictures are simulated damage of our own exports.

| Damage | Placed | Found | Wrong symbol | False hits / label | Recall | s / label |
|---|---|---|---|---|---|---|
| clean | 26 | 26 | 0 | 0.0 | 100% | 9.1 |
| blur 1.5 px | 26 | 26 | 0 | 0.12 | 100% | 8.1 |
| noise (sd 25) | 26 | 26 | 0 | 0.0 | 100% | 3.9 |
| turned 3 degrees | 26 | 17 | 0 | 0.0 | 65% | 4.2 |
| turned -5 degrees | 26 | 17 | 0 | 0.0 | 65% | 4.5 |
| turned 8 degrees | 26 | 11 | 0 | 0.0 | 42% | 3.2 |
| shrunk to 40% | 26 | 26 | 0 | 0.0 | 100% | 3.8 |
| JPEG quality 30 | 26 | 26 | 0 | 0.0 | 100% | 4.3 |
| all together | 26 | 20 | 0 | 0.0 | 77% | 6.5 |

Control: with a symbol painted out, it was still reported 0 of 9 times.

Not shown: real photos, a creased pouch, perspective, glare, or the licensed ISO symbol artwork. The finder knows only this project's own schematic drawings.
