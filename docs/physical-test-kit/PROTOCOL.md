# Physical label test: protocol (prepared 10 Dec 2026, NOT yet carried out)

**Status: kit ready, no physical test done.** Every photo-based result in the deck so far uses simulated pictures. This kit lets a
person print real labels, photograph them with a phone and record what the application reports, without our team touching the photos.

## What is in the kit
- `test-sheet.pdf`: four labels drawn by the application at true size (100 x 70 mm), from the recorded radiation run
  (`artifacts/e2e/`): **A** the released label; **B** the same label with a corrupted barcode check digit; **C** with a required
  text line removed; **D** with a wrong symbol image. B-D come from the application's fault sandbox, so each differs from A by one fault.
  Every label says "Prototype - synthetic data - not for clinical use".
- `results-template.csv`: one row per photo.

## Equipment
A4 printer (laser preferred), plain white paper, a phone with a camera, the application running locally (Docker or `uv run`).

## Steps
1. Print `test-sheet.pdf` on A4 landscape at **100%** (turn off "fit to page"). Measure label A with a ruler: it should be 100 mm wide.
2. For each label A-D take five photos: (1) flat, good light; (2) turned about 5 degrees; (3) dim light; (4) a finger covering about
   10% of the label, not the barcode; (5) slightly out of focus. 20 photos in total. Do not edit or crop them.
3. In the application open **Line Check -> Live scan** (or upload in the artwork check) and submit each photo against the released
   revision of label A.
4. Write in `results-template.csv` what the application reports: barcode decoded (yes/no), blocking findings, verdict.
5. Also scan each printed barcode with any phone barcode app and write what it reads.

## What counts as a pass (set before testing)
- Label A: no blocking finding in photos 1-3; photos 4-5 may ask for a re-take but must not report a wrong identity.
- Label B: never accepted; the barcode must be reported invalid or unreadable.
- Label C and D: never accepted in photos 1-3.
- Any photo of B, C or D that is accepted is a **failure** and is reported as one.

## Who should run it
Someone other than the developers. Record name, role, date, printer, phone model. Do not send photos to any outside service.
