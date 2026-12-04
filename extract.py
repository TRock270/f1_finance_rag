"""Step 1 of Reg-Change Radar: turn one FIA Section D PDF into clean articles.

What it does, in plain words:
  1. Reads every character of the PDF together with its colour and position.
  2. Throws away characters that are crossed out (the FIA draws a thin line
     through deleted words). Without this step, deleted words would look
     like live rules.
  3. Notes which lines are pink (the FIA's own "this changed" colour) and wraps
     green text (FIA comments that are not rules) in [NON-BINDING FIA COMMENT: ...].
  4. Splits the text into articles (D5.1.1, D6.1.1, ...) and definitions.
  5. Saves the result as out/issue_XX.json.

Run:  python extract.py            (does all four issues in data/)
"""
import json
import re
from pathlib import Path

import pdfplumber

DATA = Path("data")
OUT = Path("out")

HEADER_BOTTOM = 70   # points from the top: everything above is the page header
FOOTER_TOP = 775     # everything below is the page footer


def is_pink(color):
    """The FIA's change colour is magenta/pink: lots of red and blue, little green."""
    if not color or len(color) != 3:
        return False
    r, g, b = color
    return r > 0.9 and g < 0.3 and b > 0.9


def is_green(color):
    """The FIA's colour for comments that are not rules ("non-binding and non-regulatory")."""
    if not color or len(color) != 3:
        return False
    r, g, b = color
    return r < 0.1 and 0.55 < g < 0.8 and 0.2 < b < 0.45


# Green text gets these markers, so the AI (which cannot see colours) knows it is not a rule.
GREEN_START, GREEN_END = "[NON-BINDING FIA COMMENT: ", "]"


def mark_green(line):
    """Return the line's text with every run of green characters wrapped in markers.

    pdfplumber's line text has extra spaces that are not in the character list,
    so we walk through both side by side. A space takes the colour of the letter before it.
    """
    chars = line["chars"]
    out, j, in_green = [], 0, False
    for ch in line["text"]:
        if j < len(chars) and ch == chars[j]["text"]:
            green = is_green(chars[j].get("non_stroking_color"))
            j += 1
        else:
            green = in_green
        if green and not in_green:
            out.append("\u27e6")  # temporary start marker
        if in_green and not green:
            out.append("\u27e7")  # temporary end marker
        in_green = green
        out.append(ch)
    if in_green:
        out.append("\u27e7")
    return "".join(out).strip()


def finish_markers(text):
    """Join green runs that continue over a line break, then use readable markers."""
    text = re.sub("\u27e7\\s*\u27e6", " ", text)
    text = re.sub("\u27e6\\s+", "\u27e6", text)
    text = re.sub("\\s+\u27e7", "\u27e7", text)
    return text.replace("\u27e6", GREEN_START).replace("\u27e7", GREEN_END)


def strike_bars(page):
    """Thin, flat shapes (lines or rectangles) that could be strike-through marks."""
    bars = []
    for obj in page.lines + page.rects:
        height = obj["bottom"] - obj["top"]
        width = obj["x1"] - obj["x0"]
        if height < 1.5 and width > 2:
            bars.append(obj)
    return bars


def is_struck(char, bars):
    """True if a bar runs through the middle of this character. Underlines (links) sit lower, at about 75% of the height, and are ignored."""
    x_mid = (char["x0"] + char["x1"]) / 2
    h = char["bottom"] - char["top"]
    for bar in bars:
        y_mid = (bar["top"] + bar["bottom"]) / 2
        if bar["x0"] <= x_mid <= bar["x1"] and char["top"] + 0.2 * h < y_mid < char["top"] + 0.65 * h:
            return True
    return False


def read_lines(pdf_path):
    """Return a list of (pdf_page, text, is_pink, x_left) for the body of the PDF."""
    lines = []
    struck_total = 0
    with pdfplumber.open(pdf_path) as pdf:
        started = False
        for page_no, page in enumerate(pdf.pages, start=1):
            body = page.crop((0, HEADER_BOTTOM, page.width, FOOTER_TOP))
            bars = strike_bars(body)
            struck = [c for c in body.chars if is_struck(c, bars)]
            struck_total += len(struck)
            struck_ids = {id(c) for c in struck}
            clean = body.filter(lambda o: o.get("object_type") != "char" or id(o) not in struck_ids)
            for line in clean.extract_text_lines(return_chars=True):
                text = mark_green(line)
                if not started:
                    # Skip the cover page and the table of contents.
                    started = line["text"].strip() == "ARTICLE D1: GENERAL PRINCIPLES"
                    if not started:
                        continue
                pink = any(is_pink(c.get("non_stroking_color")) for c in line["chars"])
                lines.append((page_no, text, pink, line["x0"]))
    return lines, struck_total


ARTICLE_RE = re.compile(r"^(ARTICLE D\d+|D\d+(?:\.\d+)+)(?=\s|:|$)")
DEFINITION_RE = re.compile(r"^[\"“”]([^\"“”]+?)\s*[\"“”]\s*(means|has|shall)")


def split_articles(lines):
    """Group lines into articles. Each article gets an id such as 'D5.1.1'.

    The document has four parts. Appendix D2 repeats ids like 'D6.1' for rules
    that start in 2027 or 2028, so ids outside the main body get a prefix.
    """
    part = ""
    articles = {}
    current = None
    for page_no, text, pink, x_left in lines:
        if text.startswith("APPENDIX D1: DEFINITIONS AND INTERPRETATION"):
            part = "Definitions"
        elif text.startswith("Approved Changes") and "2027" in text:
            part = "From 2027"
        elif text.startswith("Approved Changes") and "2028" in text:
            part = "From 2028"

        # Real article numbers sit in the left margin. A number further right is
        # just a cross-reference that happens to start a wrapped line.
        match = ARTICLE_RE.match(text) if x_left < 60 else None
        definition = DEFINITION_RE.match(text)
        new_id = None
        if match:
            new_id = match.group(1)
        elif definition and part != "":
            new_id = f'Def "{definition.group(1).strip()}"'
        if new_id:
            if part and part != "Definitions":
                new_id = f"{part} | {new_id}"
            elif part == "Definitions" and not new_id.startswith("Def"):
                new_id = f"Definitions | {new_id}"
            # The same id can appear twice (e.g. a heading repeated); keep them apart.
            base, n = new_id, 2
            while new_id in articles:
                new_id = f"{base} ({n})"
                n += 1
            current = articles[new_id] = {"page": page_no, "lines": [], "pink_lines": []}
        if current is None:
            continue
        current["lines"].append(text)
        current["last_page"] = page_no  # long articles run over several pages
        if pink:
            current["pink_lines"].append(text)

    result = {}
    for art_id, a in articles.items():
        result[art_id] = {
            "page": a["page"],
            "last_page": a.get("last_page", a["page"]),
            "text": finish_markers(" ".join(a["lines"])),
            "has_pink": bool(a["pink_lines"]),
            "pink_text": finish_markers(" ".join(a["pink_lines"])),
        }
    return result


def main():
    OUT.mkdir(exist_ok=True)
    for pdf_path in sorted(DATA.glob("FIA_2026_SectionD_Iss*.pdf")):
        issue = pdf_path.stem[-2:]
        lines, struck = read_lines(pdf_path)
        articles = split_articles(lines)
        out = {"issue": issue, "source": pdf_path.name, "struck_chars_removed": struck, "articles": articles}
        (OUT / f"issue_{issue}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
        pink = sum(a["has_pink"] for a in articles.values())
        print(f"Issue {issue}: {len(articles)} articles, {pink} with pink text, {struck} crossed-out characters removed")


if __name__ == "__main__":
    main()
