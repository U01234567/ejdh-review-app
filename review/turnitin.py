"""Reading a Turnitin similarity report (PDF): which passages of the manuscript match which sources, and how.

The editorial assistant runs Turnitin outside the app and imports the report as a PDF (docs/decisions.md). The PDF is
a picture of the manuscript, not data: a match is a run of highlighted words, the colour of the highlight is the kind
of match (Turnitin's "match groups", named in the legend on the overview page), and a number in the left margin names
its source in the list at the front. pdfminer.six says where every character and rectangle sits; this module turns
that into matches. When the layout is not the one described here, read() raises NotRecognised: it never guesses.
"""

import re
from pathlib import Path

from pdfminer.high_level import extract_pages
from pdfminer.layout import LTChar, LTCurve, LTTextLine

KINDS = {"Not Cited or Quoted": "not cited or quoted", "Missing Quotations": "missing quotations",
         "Missing Citation": "missing citation", "Cited and Quoted": "cited and quoted"}
SOURCE = re.compile(r"^(\d+)\s+([A-Za-z][A-Za-z ]*)$")  # "12 Internet", "3 Submitted works"
MARGIN = 45   # source numbers stand left of this, the text right of it (in points)
GAP = 3       # at most this many unhighlighted words inside one match
FRAME = re.compile(r"^Page \d+ of \d+|Submission ID")  # Turnitin's own header and footer lines


class NotRecognised(ValueError):
    """The file is not a Turnitin similarity report the way this module knows it."""


def read(file: Path) -> dict:
    """{"file", "overall", "filtered", "sources": {n: {"type", "name"}}, "matches": [...]} for a Turnitin PDF.

    A match is {"kind", "page", "words": the number of highlighted words, "tokens": the words from its first to its last
    highlighted word, with "marked" flags, "sources": [n]}, in the order of the manuscript.
    """
    try:
        pages = list(extract_pages(file))
    except Exception as error:  # noqa: BLE001 - whatever pdfminer chokes on, the answer is the same
        raise NotRecognised(f"the file could not be read as a PDF ({type(error).__name__})") from None
    lines = [page_lines(page) for page in pages]
    overview = next((i for i, page in enumerate(lines) if any(t.startswith("Match Groups") for _, t, _ in page)), None)
    if overview is None or not any("Overall Similarity" in t for _, t, _ in lines[overview]):
        raise NotRecognised("there is no overview page with “Overall Similarity” and “Match Groups”")
    colours = legend(pages[overview], lines[overview])
    if not colours:
        raise NotRecognised("the colours of the match groups were not found in the legend")
    report = {"file": value_after(lines[0], "File Name"), "overall": overall(lines[overview]),
              "filtered": filtered(lines[overview]), "sources": {}, "matches": []}
    for page, page_text in zip(pages, lines):
        footer = " ".join(t for _, t, _ in page_text)
        if "Integrity Overview" in footer:
            report["sources"].update(sources(page_text))
        elif "Integrity Submission" in footer:
            report["matches"] += matches(page, page_text, colours)
    return report


# --- the overview pages ------------------------------------------------------------------------------------------

def page_lines(page) -> list[tuple[float, str, list]]:
    """(height on the page, text, [(char or None for a space, text)]) for every line of text, top to bottom."""
    found = []
    for line in walk(page, LTTextLine):
        parts = [(c if isinstance(c, LTChar) else None, c.get_text()) for c in line]
        found.append(((line.y0 + line.y1) / 2, line.get_text().strip(), parts))
    return sorted(found, key=lambda item: -item[0])


def rows(page_text) -> list[str]:
    """The printed rows of a page, left to right: pdfminer splits a row such as "3  Internet" into separate boxes."""
    found = []
    for height, text, parts in page_text:
        x = next((char.x0 for char, _ in parts if char), 0)
        if found and abs(found[-1][0] - height) <= 2:
            found[-1][1].append((x, text))
        else:
            found.append((height, [(x, text)]))
    return [" ".join(text for _, text in sorted(pieces) if text) for _, pieces in found]


def walk(element, kind):
    """Every object of a kind inside a page, however deeply pdfminer nested it."""
    for child in element:
        if isinstance(child, kind):
            yield child
        elif hasattr(child, "__iter__") and not isinstance(child, LTChar):
            yield from walk(child, kind)


def legend(page, page_text) -> dict[tuple, str]:
    """{colour: kind}: the coloured icon next to each match group's name on the overview page."""
    shapes = [s for s in walk(page, LTCurve) if isinstance(s.non_stroking_color, (tuple, list)) and len(s.non_stroking_color) == 3]
    colours = {}
    for height, text, _ in page_text:
        label = next((name for name in KINDS if name in text), None)
        if label is None or KINDS[label] in colours.values():
            continue
        icon = min(shapes, key=lambda s: abs((s.y0 + s.y1) / 2 - height), default=None)
        if icon is not None and abs((icon.y0 + icon.y1) / 2 - height) < 12:
            colours[colour_key(icon.non_stroking_color)] = KINDS[label]
    return colours


def colour_key(colour) -> tuple:
    return tuple(round(float(c), 2) for c in colour)


def value_after(page_text, label: str) -> str:
    """The row after a label on the cover page ("File Name" → "manuscript-v1.docx")."""
    texts = rows(page_text)
    return texts[texts.index(label) + 1] if label in texts[:-1] else ""


def overall(page_text) -> str:
    return next((t.split()[0] for _, t, _ in page_text if "Overall Similarity" in t), "")


def filtered(page_text) -> list[str]:
    """What Turnitin left out of this report ("Bibliography", "Quoted Text", …): the lines under "Filtered from the Report"."""
    texts = rows(page_text)
    if "Filtered from the Report" not in texts:
        return []
    found = []
    for text in texts[texts.index("Filtered from the Report") + 1:]:
        if text.startswith("Match Groups"):
            break
        found.append(text)
    return found


def sources(page_text) -> dict[int, dict]:
    """{number: {"type", "name"}} from the list of top sources ("3 Internet" over "www.example.org <1%")."""
    texts = rows(page_text)
    found = {}
    for i, text in enumerate(texts[:-1]):
        match = SOURCE.match(text)
        if match and texts[i + 1].endswith("%"):
            found[int(match.group(1))] = {"type": match.group(2).strip(),
                                          "name": re.sub(r"\s*<?\d*%$", "", texts[i + 1]).strip()}
    return found


# --- the pages of the manuscript -----------------------------------------------------------------------------------

def matches(page, page_text, colours: dict) -> list[dict]:
    """The highlighted runs on one page of the manuscript. A source number in the margin starts a match on its line."""
    boxes = [(r, colours[colour_key(r.non_stroking_color)]) for r in walk(page, LTCurve)
             if isinstance(r.non_stroking_color, (tuple, list)) and colour_key(r.non_stroking_color) in colours]
    printed = re.search(r"Page (\d+) of", " ".join(t for _, t, _ in page_text))
    number = int(printed.group(1)) if printed else 0
    lines = [(h, parts) for h, t, parts in page_text if parts[0][0] and parts[0][0].x0 >= MARGIN and not FRAME.search(t)]
    labels = {}
    for height, text, parts in page_text:
        line = min(lines, key=lambda item: abs(item[0] - height), default=None)
        if text.isdigit() and parts[0][0] and parts[0][0].x1 < MARGIN and line and abs(line[0] - height) < 10:
            labels.setdefault(line[0], []).append(int(text))
    found, current, gap, pending = [], None, 0, []
    for height, parts in lines:
        fresh = labels.get(height, [])
        for word, chars in words(parts):
            kind = kind_of(chars, boxes)
            if kind and current and kind == current["kind"] and gap <= GAP and not fresh:
                current["tokens"] += [(text, False) for text in pending] + [(word, True)]
                current["words"] += counts(word)
            elif kind:
                current = {"kind": kind, "page": number, "tokens": [(word, True)], "words": counts(word),
                           "sources": sorted(fresh)}
                found.append(current)
                fresh = []
            pending = [] if kind else pending + [word]
            gap = 0 if kind else gap + 1
    return found


def counts(word: str) -> int:
    """1 for a word, 0 for a sign on its own ("=", "–"), which is no word to count."""
    return 1 if re.search(r"\w", word) else 0


def words(parts) -> list[tuple[str, list]]:
    """The words of a line, each with its characters."""
    found, text, chars = [], "", []
    for char, piece in parts + [(None, " ")]:
        if piece.isspace():
            if text:
                found.append((text, chars))
            text, chars = "", []
        else:
            text += piece
            chars.append(char)
    return found


def kind_of(chars: list, boxes: list) -> str | None:
    """The kind of match a word is highlighted as: most of its characters lie in a box of that colour; else None."""
    votes = {}
    for char in chars:
        if char is None:
            continue
        x, y = (char.x0 + char.x1) / 2, (char.y0 + char.y1) / 2
        kind = next((k for box, k in boxes if box.x0 - 1 <= x <= box.x1 + 1 and box.y0 - 3 <= y <= box.y1 + 3), None)
        votes[kind] = votes.get(kind, 0) + 1
    best = max(votes, key=votes.get, default=None)
    return best if best and votes[best] * 2 > len(chars) else None
