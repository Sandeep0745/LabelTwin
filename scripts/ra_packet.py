# ruff: noqa: E501  (long prose strings for the packet)
"""Build the regulatory-affairs review packet (scorecard step: outside review of the rules).

Usage:  uv run python scripts/ra_packet.py            # writes docs/ra-review/ and RA_REVIEW_PACKET.pdf

The packet lets one outside reader check every rule against the official text in about two to
three hours and sign for it by name. It is generated from the rule files, the saved official
excerpts (docs/citation-review.md, from scripts/citation_checklist.py) and the phrase library, so
it cannot drift from what the app does. Nothing in it claims a review that has not happened.
"""

import html
import re
from pathlib import Path

import pymupdf

from labeltwin.market_extension import GREEK, load_extension
from labeltwin.rules.loader import DATA_DIR, PROPOSED_DIR, load_dataset, load_proposed_rule

ROOT = DATA_DIR.parent
OUT = ROOT / "docs" / "ra-review"
CHECKLIST = ROOT / "docs" / "citation-review.md"

README = """# Review of label-compliance rules: request and instructions

Thank you for considering this. **What this is:** a student prototype ("LabelTwin" / VariantSafe) that
checks medical-device labels against rules and shows what a product change does to them. Everything in it is
**synthetic** (a fictional catheter family); it is not for clinical use and nothing here touches a real device.

**What we ask of you:** read each rule next to the official text quoted under it, and tell us whether the
rule says what the law says. About **{n} rules**, 5 to 10 minutes each, **2 to 3 hours** in total. You may stop
after any rule; a partial review is still useful, and you may review only the part you know (EU or US).

**What we do not ask:** to review software, to certify anything, or to agree the prototype is good.

## How to do it

1. Read `02-OPEN-QUESTIONS.md` first (about 10 minutes): the interpretations we are least sure of.
2. Open `05-RULES-WITH-OFFICIAL-TEXT.md`. For each rule, check four things: **scope** (when it applies),
   **requirement** (what must be on the label), **exceptions**, and that the **clause cited is the clause quoted**.
3. Record your answer for each rule on `01-ANSWER-SHEET.md`: approve, change (say what), or reject (say why).
   "I am not sure" is a valid and useful answer.
4. Check the wording on `03-WORDING-TO-CHECK.md`. Some of it was written by an AI and has never been reviewed.
5. Fill `04-SIGN-OFF.md` (your role and experience, and whether you are independent) and send us back the
   answer sheet and the sign-off. Handwritten and scanned is fine.

## What happens with your answers

Each rule file gets a `review` block with your name (or "anonymous reviewer, role") and the date. A rule you
reject or change is fixed or removed, and your corrections are kept in a short review record, so the next reader
can see what changed and why. We will describe your role exactly as you give it; we will not call you more than
you are. You may stay anonymous; we will still record role and years of experience.

## Please note

- The text quoted is saved from official sources (EUR-Lex, eCFR); it was fetched and checked by an AI
  assistant, and the project's own author is not an independent RA. This is the first review by someone outside.
- Symbols are the project's own simple drawings, not the licensed ISO 15223-1 artwork. We ask you nothing about them.
- US-DATE-FORMAT, the MR rules and the symbol choices are marked **demo policy** in the rule text: tell us if
  you think a demo-policy rule overstates what the law requires.
"""

QUESTIONS = """# Open questions: where we most need your judgment

These are the interpretations the author is least sure of. Each is also in the rule it concerns.

| # | Rule | The question |
|---|---|---|
| 1 | EU-PACKAGE-CONTENTS (MDR Annex I 23.2(b)) | We read "the contents of the packaging" as: a **shelf pack** must say how many devices it holds ("5 x <device name>"); a single-device unit pouch need not, because one device is obvious. Is that a fair reading? |
| 2 | EU-DEVICE-NAME (23.2(a)) | We treat the header line that already prints the device name as meeting 23.2(a), and require that the name appear on every EU label. Is anything more needed (for example, a trade name as well as a generic name)? |
| 3 | EU-CUSTOM-MADE (23.2(p)) | The words "custom-made device" are required on a custom-made device. Our German ("Sonderanfertigung") and French ("dispositif sur mesure") are the usual EU terms but unreviewed. Is the English wording right, and do the other two match the official language versions? |
| 4 | EU-USE-BY-DATE (23.2(i)) | We require a use-by date only where the product has an expiry date, and print it as YYYY-MM-DD. Does "where relevant" mean exactly that? Is ISO format acceptable on an EU label? |
| 5 | US-DATE-FORMAT (21 CFR 801.18(a)) | 801.18 is a **format** rule; we also demand the date is present (demo policy). Is it right to keep a presence demand under that citation? |
| 6 | EU-AUTHORISED-REP (23.2(d)) | We require the authorised representative's name and address when the manufacturer is outside the EU (the fictional manufacturer is in India). Anything missing, such as the symbol? |
| 7 | EU-MD-INDICATION (23.2(q)) | We require the medical-device indication shown with the MD symbol. For devices for clinical investigation only the words differ; we do not model that. Acceptable for a prototype? |
| 8 | EU-CE-MARK (Article 20, Annex V) | CE marking with the notified body number next to it, except for custom-made devices. Are there other exceptions we have missed? |
| 9 | US-RX-ONLY (21 CFR 801.109) | We require the words "Rx only". Anything else the clause asks for? |
| 10 | EU-STERILE-INDICATION (23.2(l)) | We tie the sterile indication to the sterilisation method. Is any other wording needed (for example for sterile packaging that is damaged)? |
| 11 | Electronic IFU (Implementing Regulation (EU) 2025/1234) | Our check only encodes: electronic IFU for professional users, paper where lay use is reasonably foreseeable, and the web address given to the UDI database. Have we misread any of those three? (Regulation 2021/2226 itself is not saved here.) |
| 12 | General | Is there a requirement you would expect on a catheter label that none of these rules asks for? That is the most valuable answer you can give. |

If you have time for only one section, answer **12** and **1 to 4**.
"""

SIGN_OFF = """# Reviewer sign-off

Please fill in and return with the answer sheet. Everything except the last two lines may be left blank if you
prefer to stay anonymous; we will then record only your role and experience.

| | |
|---|---|
| Name (optional) | |
| Role and organisation (as you would describe it yourself) | |
| Years in regulatory affairs / quality for medical devices | |
| Markets you know well (EU / US / other) | |
| Are you independent of the project team? (never worked on or seen the code) | yes / no |
| How long did the review take you? | |
| Which rules did you review? (all / list) | |

I read each rule I have marked on the answer sheet next to the official text, and my answers are my own opinion.
This is a review of a student prototype with synthetic data; it is not a certification of any device or label.

Signature or typed name: ______________________   Date: ______________
"""


def rules_all() -> list[tuple[str, str, str, str]]:
    """(rule key, title, jurisdiction, kind) for the active and the proposed rules."""
    ds = load_dataset()
    rows = [(r.key, r.title, r.jurisdiction.value, "active") for r in ds.rules]
    for p in sorted((ds.root / PROPOSED_DIR).glob("*.yaml")):
        r = load_proposed_rule(p.name)
        rows.append((r.key, r.title, r.jurisdiction.value, "proposed (not active)"))
    return rows


def answer_sheet(rows: list[tuple[str, str, str, str]]) -> str:
    out = [
        "# Answer sheet",
        "",
        "Mark each box **Y** (yes, fine), **N** (no, see comment) or **?** (not sure). Decision: A = approve, "
        "C = change (say what), R = reject (say why).",
        "",
        "| # | Rule | Where | Scope ok | Requirement ok | Exceptions ok | Clause cited is clause quoted | Decision | Comment |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for i, (key, title, juris, kind) in enumerate(rows, 1):
        out.append(f"| {i} | {key}: {title} | {juris}, {kind} | | | | | | |")
    out += [
        "",
        "Anything a catheter label needs that none of these rules asks for (the most useful answer):",
        "",
        "",
        "",
    ]
    return "\n".join(out) + "\n"


def wording() -> str:
    ds = load_dataset()
    greek = load_extension(GREEK)
    out = [
        "# Wording to check",
        "",
        "Every phrase the app can print, in every language, with its status. **Who wrote and reviewed it** is "
        "stated exactly. A language you can read well is worth a look; one you cannot, leave blank.",
        "",
        "| Phrase | Language | Printed text | Status | Written / reviewed by |",
        "|---|---|---|---|---|",
    ]
    for p in ds.library.phrases:
        for lang, tr in sorted(p.translations.items()):
            who = tr.reviewed_by or "AI-written, no human review"
            out.append(f"| {p.key} | {lang} | {tr.text} | {tr.status} | {who} |")
    for key, text in greek["phrases"].items():
        out.append(
            f"| {key} | el (Greek, extension) | {text} | DRAFT_PENDING_REVIEW | AI-written, no human review |"
        )
    out += [
        "",
        "Please say if any wording is wrong, unnatural, or not what a manufacturer would print. A native or "
        "professional translator is the ideal reader of the German, French and Greek lines.",
    ]
    return "\n".join(out) + "\n"


def rules_text() -> str:
    text = CHECKLIST.read_text(encoding="utf-8")
    i = text.index("## 1. ")
    return "# Rules with the official text\n\n" + text[i:]


# ---- minimal markdown -> PDF (headings, tables, bullets, numbered lists, code, paragraphs) ----

CSS = (
    "body{font-family:sans-serif;font-size:9pt;} h1{font-size:15pt;margin-top:10pt;} "
    "h2{font-size:12pt;margin-top:9pt;} h3{font-size:10pt;} "
    "table{border-collapse:collapse;width:100%;} td,th{border:0.5pt solid #444;padding:2pt;font-size:8pt;vertical-align:top;} "
    "th{background:#e6e6e6;} pre{font-size:7.5pt;background:#f2f2f2;padding:3pt;} code{font-size:8pt;}"
)


def inline(s: str) -> str:
    s = html.escape(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    return re.sub(r"`(.+?)`", r"<code>\1</code>", s)


def to_html(md: str) -> str:
    out: list[str] = []
    md = re.sub(r"</?details>", "", md)
    md = re.sub(r"<summary>(.*?)</summary>", r"**\1**", md)
    lines = md.replace("\r\n", "\n").split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            out.append("<pre>" + html.escape("\n".join(lines[i + 1 : j])) + "</pre>")
            i = j + 1
        elif line.startswith("|"):
            j = i
            while j < len(lines) and lines[j].startswith("|"):
                j += 1
            rows = [[c.strip() for c in r.strip().strip("|").split("|")] for r in lines[i:j]]
            body = [r for r in rows if not all(set(c) <= set("-: ") for c in r)]
            tag = "th"
            out.append("<table>")
            for r in body:
                out.append("<tr>" + "".join(f"<{tag}>{inline(c)}</{tag}>" for c in r) + "</tr>")
                tag = "td"
            out.append("</table>")
            i = j
        elif m := re.match(r"(#{1,3}) (.*)", line):
            out.append(f"<h{len(m[1])}>{inline(m[2])}</h{len(m[1])}>")
            i += 1
        elif re.match(r"\s*(?:[-*]|\d+\.) ", line):
            out.append("<p>" + inline(line.strip()) + "</p>")
            i += 1
        elif line.lstrip().startswith(">"):
            out.append("<p><i>" + inline(line.lstrip()[1:].strip()) + "</i></p>")
            i += 1
        elif line.strip():
            out.append("<p>" + inline(line.strip()) + "</p>")
            i += 1
        else:
            i += 1
    return "\n".join(out)


def pdf(parts: list[str], path: Path) -> int:
    body = "\n<hr/>\n".join(to_html(p) for p in parts)
    story = pymupdf.Story(html=f"<html><body>{body}</body></html>", user_css=CSS)
    writer = pymupdf.DocumentWriter(str(path))
    mediabox = pymupdf.paper_rect("a4-l")
    where = mediabox + (30, 30, -30, -30)
    more = True
    while more:
        device = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(device)
        writer.end_page()
    writer.close()
    return len(pymupdf.open(str(path)))


def main() -> int:
    rows = rules_all()
    OUT.mkdir(parents=True, exist_ok=True)
    files = {
        "00-README-for-the-reviewer.md": README.format(n=len(rows)),
        "01-ANSWER-SHEET.md": answer_sheet(rows),
        "02-OPEN-QUESTIONS.md": QUESTIONS,
        "03-WORDING-TO-CHECK.md": wording(),
        "04-SIGN-OFF.md": SIGN_OFF,
        "05-RULES-WITH-OFFICIAL-TEXT.md": rules_text(),
    }
    for name, text in files.items():
        (OUT / name).write_text(text, encoding="utf-8", newline="\n")
    pages = pdf(list(files.values()), OUT / "RA_REVIEW_PACKET.pdf")
    print(
        f"wrote {len(files)} files and RA_REVIEW_PACKET.pdf ({pages} pages) for {len(rows)} rules"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
