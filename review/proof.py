"""The typesetter's proof (a PDF) against the Word file(s) of a version, for the editors and the typesetter. No Django.

Both files become one stream of characters, each with its italic, bold and superscript. The words are lined up first,
each file split at its own spaces and line ends, ignoring capitals; every stretch that differs is then compared without
spaces. Equal there, only the spacing differs (a space inside a word, words run together); different, the text itself
differs. A line end in the proof is no space: a word may break after a hyphen or a slash, and a hyphen at a line end
between two letters is the typesetter's own when Word has none there. Lines that come back at the top or bottom of most
pages or on every other page (running heads, page numbers) and line numbers are left out; two columns are read
column by column, and a table row by row. Quote marks and dashes count as the
same character in both files, as the journal's style may change them; but every quotation must open and close with the
same kind of mark, and a minus sign must stay a minus sign.

The findings say what to do, in the words of the Word file, and carry where they are in the proof, so annotate() can
write each one as a comment at its place.
"""

import json
import re
import statistics
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path
from typing import NamedTuple

from pdfminer.high_level import extract_pages
from pdfminer.layout import LTChar, LTFigure, LTImage, LTTextContainer, LTTextLine
from pdfminer.pdfdocument import PDFDocument
from pdfminer.pdfpage import PDFPage
from pdfminer.pdfparser import PDFParser
from pdfminer.pdftypes import resolve1

from review.checks.references import cut
from review.components import CAPTION, LABEL
from review.manuscript import W, Manuscript, Table

SAME = str.maketrans({**{q: "'" for q in "‘’‚‛′“”„″\""}, **{d: "-" for d in "‐‑‒–—−"}, "\u00ad": ""})
ITALIC = re.compile(r"italic|oblique|ital$|slant|cmti|cmmi|cmsl|-it$|-bi$|bdit|boldit")
BOLD = re.compile(r"bold|black|heavy|semibold|demi|cmbx|-bd$|-bi$|bdit")
TEMPLATE = re.compile(r"^(\[[^\]]*\]|word count\b.*|figures?|tables?|figure captions|figure legends|table captions|title|"
                      r"authors?|affiliations?|authors? and affiliations?|corresponding author|running (head|title)|"
                      r"short title)$", re.I)  # headings and notes of a manuscript template, never printed as such
SECTION_NUMBER = re.compile(r"^(\d+(\.\d+)*|[IVXL]+|[A-Z])\.?$")  # "2.1", "IV", "B": what a journal puts before a heading
JOURNAL = re.compile(r"^(received|accepted|published|revised|copyright|©|this is an open access)|\(continued\)$", re.I)
DOI = re.compile(r"10\.\d{4,9}/[^\s\"<>]+")
LINK = re.compile(r"https?://|doi\.org|www\.")
ORCID = re.compile(r"\(?(orcid(id)?:?)?(https?://orcid\.org/)?\d{4}-\d{4}-\d{4}-\d{3}[\dx]\)?")  # in a text without spaces
AFFILIATION = re.compile(r"universit|department|institut|hospital|school|faculty|centre|center|college|@|https?:")
NOTE_MARKS = "0123456789*†‡§¶"  # raised after a word: a footnote's number or sign
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
YEAR = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")
JOURNAL_DETAILS = "Journal details"
EDGE = (0.12, 0.85)       # below and above these parts of the page height: the running heads and page numbers
MARGIN = 60               # points from the paper's edge: line numbers stand there
GUTTER = 15               # points a box may reach past the middle of the page and still be one column
WIDE = 0.3                # a text box at least this part of the page wide is a column of text, not a table cell
CELL = 2                  # points two lines of one table cell may start apart
NARROW = (8, 0.2)         # a narrower text box of this many lines, at least this part of the page wide and mostly
                          # full lines, is a column of text too (three columns)
FULL = (0.7, 0.75)        # a line at least this part of its box wide is full; in a column of text, this part of them is
LOGO = (100, 50)          # a picture at least this wide and high (points) counts as a figure, not a logo
RAISED = (0.85, 0.2)      # smaller than this part of the line's size and this much above its baseline: superscript
NEAR = 4                  # matched characters further apart than this in the proof belong to different places


class Char(NamedTuple):
    ch: str              # as compared: small letters, quote marks, dashes and ligatures made the same in both files
    italic: bool | None  # None: not known (text in a Word table or footnote), so not compared
    bold: bool | None
    sup: bool | None
    place: tuple | None  # Word: (file, index, "" or "table" or "footnote"); proof: (page, x0, y0, x1, y1)
    raw: str = ""        # the character as printed (on the first of the characters it becomes)
    soft: bool = False   # a hyphen at the end of a proof line, between two letters


def add(out: list, ch: str, italic, bold, sup, place, soft: bool = False) -> None:
    if sup is not None:
        sup = sup or any(unicodedata.decomposition(c).startswith("<super>") for c in ch)
    for k, c in enumerate(unicodedata.normalize("NFKC", ch).translate(SAME).lower()):
        out.append(Char(" " if c.isspace() else c, italic, bold, sup, place, "" if k else ch, soft))


# --- reading the two files ----------------------------------------------------------------------------------------

def word_chars(files: list[tuple[str, Manuscript]]) -> list[Char]:
    """The text of the Word file(s), paragraphs and tables in their order, then the footnotes; a line end after each."""
    out: list[Char] = []
    for name, document in files:
        for block in sorted(document.paragraphs + document.tables, key=lambda b: b.position):
            if isinstance(block, Table):
                pieces, kind = [(cell + " ", None, None, None) for row in block.rows for cell in row], "table"
            else:
                sups = [sup for text, sup in block.runs if text]
                pieces, kind = [(text, i, b, s) for (text, i, b), s in zip(block.styled, sups)], ""
            line(out, pieces, (name, block.index, kind))
        notes = document.xml("word/footnotes.xml")
        texts = ["".join(t.text or "" for t in p.iter(f"{{{W}}}t")) for p in (notes.iter(f"{{{W}}}p") if notes is not None else [])]
        for k, text in enumerate(t for t in texts if t.strip()):
            line(out, [(text, None, None, None)], (name, k, "footnote"))
    return out


def line(out: list, pieces: list, place: tuple) -> None:
    for text, italic, bold, sup in pieces:
        for ch in text:
            add(out, ch, italic, bold, sup, place)
    out.append(Char("\n", None, None, None, place))


class Printed(NamedTuple):
    chars: list[Char]       # the text without running heads, page numbers and line numbers
    pages: list[str]        # the whole text of every page
    pictures: int           # pictures larger than a logo
    empty: dict[int, list]  # pages with neither text nor a picture of their own, with where their running head stands
    heads: set[str]         # the running heads (digits as "#")


def proof_chars(file: Path) -> Printed:
    """What the proof holds, read with pdfminer.six.
    Raises ValueError for a PDF without text (a scan)."""
    pages = list(extract_pages(file))
    lines = [(n, page, item) for n, page in enumerate(pages, 1) for box in reading_order(page)
             for item in box if isinstance(item, LTTextLine)]
    if not lines:
        raise ValueError("there is no text in it")
    furniture = repeated_edges(lines, len(pages))
    on_page: dict[int, list] = {}
    for n, _, item in lines:
        on_page.setdefault(n, []).append(item)
    top = {n: max(item.y1 for item in items) for n, items in on_page.items()}
    low = {n: min(item.y0 for item in items) for n, items in on_page.items()}
    out: list[Char] = []
    texts = ["" for _ in pages]
    filled, head = set(), {}
    for n, page, item in lines:
        texts[n - 1] += item.get_text()
        head.setdefault(n, [n, item.x0, item.y0, item.x1, item.y1])
        text = item.get_text().strip()
        outermost = ((item.y1 >= top[n] - 1 or item.y0 <= low[n] + 1)  # 1 point: rounding
                     and alone(item, [o for o in on_page[n] if key(o) not in furniture - {"#"}]))  # beside a running head
        if ((at_edge(page, item) and key(item) in furniture and (key(item) != "#" or outermost))
                or (text.isdigit() and (item.x1 < MARGIN or item.x0 > page.width - MARGIN))):
            continue
        glyphs = [c for c in item if isinstance(c, LTChar) and c.get_text().strip()]
        if glyphs:
            read_line(out, n, glyphs, item)
            filled.add(n)
    figures = [n for n, page in enumerate(pages, 1) for item in page
               if isinstance(item, (LTFigure, LTImage)) and item.width > LOGO[0] and item.height > LOGO[1]]
    empty = {n: head.get(n) for n in range(1, len(pages) + 1) if n not in filled | set(figures)}
    return Printed(out, texts, len(figures), empty, furniture - {"#"})


def alone(item, others: list) -> bool:
    """A page number is the page's first or last line, with nothing beside it but the running head (a table's last
    row has more cells)."""
    middle = (item.y0 + item.y1) / 2
    return not any(o is not item and o.y0 <= middle <= o.y1 for o in others)


def reading_order(page) -> list:
    """The text boxes of a page as a reader takes them: top to bottom, and between two boxes that span the page the
    left column before the right one (pdfminer's own order can take the top of one column before the end of the other)."""
    middle = page.width / 2

    def column(box) -> int:  # -1: across the middle (a heading, a wide table); else the half it stands in
        if box.x0 < middle - GUTTER and box.x1 > middle + GUTTER:
            return -1
        return 0 if box.x0 + box.x1 < 2 * middle else 1

    def wide(box) -> bool:
        return box.width >= WIDE * page.width

    def text(box) -> bool:  # a column of text: as wide as one, or a narrower one of many full lines (three columns)
        lines = [line for line in box if isinstance(line, LTTextLine)]
        full = [line for line in lines if line.width > FULL[0] * box.width]
        return wide(box) or (box.width >= NARROW[1] * page.width and len(lines) >= NARROW[0]
                             and len(full) >= FULL[1] * len(lines))

    def order(band: list) -> list:
        columns = [b for b in band if text(b)]  # beside a narrow one stands text too, not a table's numbers
        if not any(column(o) != column(b) and o.y0 < b.y1 and o.y1 > b.y0 and (wide(b) or text(o))
                   for b in columns for o in band):
            return cells(band)  # nothing beside a column of text (a table, also under a wide caption): row by row
        found = []
        for half in (0, 1):  # a column with no text of its own (one short line, a table): row by row
            boxes = [b for b in band if column(b) == half]
            found += sorted(boxes, key=lambda b: -b.y1) if any(text(b) for b in boxes) else cells(boxes)
        return found

    found, band = [], []
    for box in sorted((b for b in page if isinstance(b, LTTextContainer)), key=lambda b: -b.y1):
        if column(box) < 0:
            found += order(band) + [box]
            band = []
        else:
            band.append(box)
    return found + order(band)


def cells(boxes: list) -> list:
    """The lines of a table row by row, left to right, each cell's lines together: a line belongs to the row of the
    lines it stands level with, and a row with fewer lines than the one above, each right under one of its lines,
    holds what those cells wrap onto (a cell whose every line wraps reads as rows of its own)."""
    rows: list[list] = []
    for line in sorted((line for b in boxes for line in b if isinstance(line, LTTextLine)), key=lambda line: -line.y1):
        middle = (line.y0 + line.y1) / 2
        if rows and min(o.y0 for o in rows[-1]) <= middle <= max(o.y1 for o in rows[-1]):
            rows[-1].append(line)
        else:
            rows.append([line])
    found: list[list] = []  # the cells, each a list of lines
    above: list[list] = []  # the cells of the last row that was not a wrap
    for row in rows:
        row.sort(key=lambda line: line.x0)
        under = [next((c for c in above if abs(c[-1].x0 - line.x0) <= CELL  # right under: less than half a line apart
                       and c[-1].y0 - line.y1 < (line.y1 - line.y0) / 2
                       and " " in c[-1].get_text().strip()), None) for line in row]  # a single word never wraps
        if above and len(row) < len(above) and all(under):
            for cell, line in zip(under, row):
                cell.append(line)
        else:
            above = [[line] for line in row]
            found += above
    return [[line] for cell in found for line in cell]


def key(item) -> str:
    return re.sub(r"\d+", "#", " ".join(item.get_text().split()))


def at_edge(page, item) -> bool:
    return item.y0 > EDGE[1] * page.height or item.y1 < EDGE[0] * page.height


def repeated_edges(lines: list, count: int) -> set[str]:
    """Lines at the top or bottom that come back on most pages, digits aside, and bare page numbers."""
    on_pages: dict[str, set] = {}
    for n, page, item in lines:
        if at_edge(page, item):
            on_pages.setdefault(key(item), set()).add(n)
    return {k for k, found in on_pages.items() if k == "#" or len(found) >= max(2, (count - 1) // 2)}  # odd or even pages


def read_line(out: list, n: int, glyphs: list, item) -> None:
    size = statistics.mode(round(c.size, 1) for c in glyphs)
    base = statistics.median(c.y0 for c in glyphs if round(c.size, 1) == size)
    k = 0
    while k < len(glyphs) and glyphs[k].get_text().isdigit():
        k += 1
    number = set(map(id, glyphs[:k])) if 0 < k < len(glyphs) and glyphs[k].x0 - glyphs[k - 1].x1 > 0.8 * size else set()
    for c in item:  # a line number set close to the text (a wide gap after it) is left out too
        if id(c) in number:
            continue
        if isinstance(c, LTChar) and c.get_text().strip():
            font = c.fontname.split("+")[-1].lower()
            raised = c.size < RAISED[0] * size and c.y0 > base + RAISED[1] * size
            text = "-" if c.get_text() == "\u00ad" else c.get_text()  # a line-end hyphen some PDFs keep as a soft one
            add(out, text, bool(ITALIC.search(font)), bool(BOLD.search(font)), raised, (n, c.x0, c.y0, c.x1, c.y1))
        elif c.get_text() == " ":
            out.append(Char(" ", None, None, None, None))
    last = next(i for i in range(len(out) - 1, -1, -1) if out[i].ch != " ")
    if out[last].ch == "-" and last > 0 and out[last - 1].ch.isalpha():
        out[last] = out[last]._replace(soft=True)
    out.append(Char("\n", None, None, None, None))


def proof_links(file: Path) -> dict[str, list]:
    """The web addresses the proof's links lead to, each with where its first link is: [page, x0, y0, x1, y1]
    (an annotation the reader cannot make sense of is skipped)."""
    found: dict[str, list] = {}
    with file.open("rb") as handle:
        for n, page in enumerate(PDFPage.create_pages(PDFDocument(PDFParser(handle))), 1):
            for annotation in resolve1(page.annots) or []:
                try:
                    link = resolve1(annotation)
                    uri = resolve1(resolve1(link.get("A")).get("URI"))
                    rect = [float(v) for v in resolve1(link.get("Rect"))]
                except (AttributeError, TypeError, ValueError):
                    continue
                if isinstance(uri, bytes):
                    found.setdefault(uri.decode("latin-1"), [n, *shown(turn(page.rotate, page.mediabox), rect)])
    return found


def turn(rotate: int, mediabox) -> tuple:
    """From the page's own space to the space the reader sees, in which pdfminer.six gives every place (as it does)."""
    x0, y0, x1, y1 = (float(v) for v in mediabox)
    return {90: (0, -1, 1, 0, -y0, x1), 180: (-1, 0, 0, -1, x1, y1), 270: (0, 1, -1, 0, y1, -x0)}.get(
        rotate % 360, (1, 0, 0, 1, -x0, -y0))


def shown(matrix: tuple, rect: list, back: bool = False) -> list:
    """A rectangle in the space the reader sees, or (back) in the page's own space again."""
    a, b, c, d, e, f = matrix
    if back:
        points = [(a * (x - e) + b * (y - f), c * (x - e) + d * (y - f)) for x, y in ((rect[0], rect[1]), (rect[2], rect[3]))]
    else:
        points = [(a * x + c * y + e, b * x + d * y + f) for x, y in ((rect[0], rect[1]), (rect[2], rect[3]))]
    (u0, v0), (u1, v1) = points
    return [min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1)]


def same_address(a: str, b: str) -> bool:
    def plain(address: str) -> str:
        return re.sub(r"^https?://", "", address.lower()).rstrip("/")
    return plain(a) == plain(b)


# --- lining up ----------------------------------------------------------------------------------------------------

def near(chars: list[Char], i: int, j: int) -> list[int]:
    """From the start of the word before character i to the end of the word after character j."""
    def walk(k, step, words):
        while 0 <= k + step < len(chars) and words:
            k += step
            if chars[k].ch in " \n" and chars[k - step].ch not in " \n":
                words -= 1
        return k if words == 0 else max(0, min(len(chars) - 1, k))
    return [walk(i, -1, 2), walk(j, 1, 2)]


def text_of(chars: list[Char], indexes: list[int]) -> str:
    """The text from the first to the last of the indexes as printed, spaces and line ends as one space."""
    if not indexes:
        return ""
    return " ".join("".join(c.raw or (c.ch if c.ch in " \n" else "") for c in chars[indexes[0]:indexes[-1] + 1]
                            if not c.soft).split())


def words(chars: list[Char], indexes: list[int]) -> list[tuple[str, list[int]]]:
    """The words among the indexes, split at the stream's own spaces and line ends, and where the indexes skip
    (a stretch of characters without them): (text, [indexes])."""
    found, current = [], []
    for i in indexes + [None]:
        if current and (i is None or chars[i].ch in " \n" or i != current[-1] + 1):
            found.append(("".join(chars[j].ch for j in current), current))
            current = []
        if i is not None and chars[i].ch not in " \n":
            current.append(i)
    return found


def solid(chars: list[Char], indexes: list[int]) -> str:
    return "".join(chars[i].ch for i in indexes)


def align(word: list[Char], proof: list[Char], wi: list[int], pi: list[int]) -> tuple[list, list]:
    """Line the two streams up: matched character pairs, and the stretches that differ as
    {"w": word indexes, "p": proof indexes, "w_at": the Word character before, "p_at": the proof character at}."""
    ww, pw = words(word, wi), words(proof, pi)
    matcher = SequenceMatcher(None, [w for w, _ in ww], [w for w, _ in pw], autojunk=False)
    pairs, diffs = [], []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        w = [i for _, ix in ww[i1:i2] for i in ix]
        p = [j for _, ix in pw[j1:j2] for j in ix]
        hard = [j for j in p if not proof[j].soft]  # the hyphens the typesetter added at line ends
        if tag == "equal" or solid(word, w) == solid(proof, p):
            pairs += zip(w, p)
        elif solid(word, w) == solid(proof, hard):
            pairs += zip(w, hard)
        else:
            at = {"w_at": ww[i1 - 1][1][-1] if i1 else (w or [None])[0],
                  "p_at": pw[j1][1][0] if j1 < len(pw) else (pw[-1][1][-1] if pw else None)}
            a, b = solid(word, w), solid(proof, p)
            short, long = sorted((len(a), len(b)))
            held = SequenceMatcher(None, a, b, autojunk=False).find_longest_match().size >= 0.6 * short  # one holds the other
            if a and b and long >= 20 and not held and (common(a, b) < 0.5 * short or short < 0.2 * long):
                diffs += [{"w": w, "p": [], **at}, {"w": [], "p": p, **at}]  # two unrelated things side by side
            else:
                diffs.append({"w": w, "p": p, **at})
    return pairs, diffs


def moves(word: list[Char], proof: list[Char], pairs: list, diffs: list) -> list[dict]:
    """Text that is missing in one place and extra in another (a caption placed in the text, say): compared where it
    is, and returned as moves. The diffs and pairs are updated in place."""
    found = []
    for a in diffs:
        text = solid(word, a["w"])
        if len(text) < 20:
            continue
        for b in diffs:
            other = solid(proof, b["p"])
            if b is not a and b["p"] and SequenceMatcher(None, text, other, autojunk=False).ratio() >= 0.8:
                inner_pairs, inner_diffs = align(word, proof, a["w"], b["p"])
                pairs += inner_pairs
                found.append({"w": a["w"], "p": b["p"], "diffs": inner_diffs})
                a["w"], b["p"] = [], []
                break
    diffs[:] = [d for d in diffs if d["w"] or d["p"]] + [d for move in found for d in move["diffs"]]
    return found


def starts(text: str) -> set[str]:
    """The first four letters of every word of three letters or more, "et al." aside: how a running head is matched."""
    return {w[:4] for w in re.findall(r"[^\W\d_]{3,}", text.lower()) if w not in ("al", "and", "the")}


def label_length(paragraph: str) -> int:
    """How many characters (spaces aside) the label of a caption ("Figure 1.") or label line ("Keywords:") has, 0 for
    other paragraphs."""
    caption, label = CAPTION.match(paragraph), LABEL.match(paragraph)
    end = caption.end(2) if caption else label.end(1) if label else 0
    if end and paragraph[end:end + 1] in (".", ":"):
        end += 1
    return len("".join(paragraph[:end].split()))


def common(a: str, b: str) -> int:
    """How many characters two texts have in common, in order."""
    return sum(block.size for block in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks())


def changed(a: str, b: str) -> str:
    """The characters that differ between two texts."""
    matcher = SequenceMatcher(None, a, b, autojunk=False)
    return "".join(a[i1:i2] + b[j1:j2] for tag, i1, i2, j1, j2 in matcher.get_opcodes() if tag != "equal")


def boxes(proof: list[Char], indexes: list[int]) -> list[list]:
    """Where characters stand in the proof, one box per line: [page, x0, y0, x1, y1]."""
    lines: dict[tuple, list] = {}
    for i in indexes:
        place = proof[i].place
        if place:
            box = lines.setdefault((place[0], round(place[2])), list(place))
            box[1:] = [min(box[1], place[1]), min(box[2], place[2]), max(box[3], place[3]), max(box[4], place[4])]
    return list(lines.values())


# --- the findings -------------------------------------------------------------------------------------------------

class Comparison:
    """One proof against the Word file(s): the two streams lined up, and the findings as they are made."""

    def __init__(self, files: list[tuple[str, Manuscript]], found: dict, proof: Path):
        self.files, self.file = files, proof
        self.word = word_chars(files)
        self.proof, self.pages, self.pictures, self.empty, self.running_heads = proof_chars(proof)
        self.pairs, self.diffs = align(self.word, self.proof, list(range(len(self.word))), list(range(len(self.proof))))
        self.moved = moves(self.word, self.proof, self.pairs, self.diffs)
        self.pairs.sort()
        self.comps = found.get("components", {})
        title = self.comps.get("title", {}).get("start") if len(files) == 1 else None  # with a title page file, the
        self.heads = {i["index"] for i in found.get("tree", []) if i.get("kind") != "label"} | {title}  # "title" is a guess
        self.paragraphs = {(name, p.index): p.text for name, document in files for p in document.paragraphs}
        self.matched_lines = {(self.proof[p].place[0], round(self.proof[p].place[2])) for _, p in self.pairs}
        heights = [self.proof[p].place[2] for _, p in self.pairs if self.proof[p].place[0] == 1]
        self.body = (min(heights), max(heights)) if heights else (0, 0)  # where page 1 has text of the Word file
        self.size: dict = {}
        for c in self.word:
            if c.ch not in " \n":
                self.size[c.place] = self.size.get(c.place, 0) + 1
        self.findings: list[dict] = []
        self.to_proof = dict(self.pairs)  # where a matched Word character stands in the proof
        text = [self.proof[p].place[4] for w, p in self.pairs if self.proof[p].place[0] == 1
                and self.part(self.word[w].place) != "Title page"]  # the abstract or the text: R², a note's number
        self.raised = any(c.sup and c.ch.isalnum() and c.place[0] == 1 and c.place[2] > max(text, default=0)
                          for c in self.proof if c.place)  # the journal sets the title page's marks raised

    def part(self, place) -> str:
        """The part of the manuscript a Word character is in, as the findings are grouped."""
        if not place or place[0] == "title page":
            return "Title page"
        if place[2]:
            return {"table": "Tables", "footnote": "Footnotes"}[place[2]]
        for name, entry in self.comps.items():
            if (name not in ("title", "main text") and entry.get("found") and not entry.get("on_title_page")
                    and entry["start"] is not None and entry["start"] <= place[1] <= entry["end"]):
                return name[0].upper() + name[1:].replace("ai use", "AI use")
        starts = [self.comps[n]["start"] for n in ("abstract", "keywords", "main text") if self.comps.get(n, {}).get("found")]
        return "Title page" if starts and place[1] < min(starts) else "Main text"

    def para(self, place) -> str:
        return self.paragraphs.get(place[:2], "") if place and not place[2] else ""

    def heading(self, place) -> bool:
        return bool(place) and place[0] == "manuscript" and not place[2] and place[1] in self.heads

    def caption(self, place) -> bool:
        """In a caption: its label line, or the title on its own line after a label line (APA)."""
        if self.part(place) in ("Figure captions", "Table captions") or CAPTION.match(self.para(place)):
            return True
        label = CAPTION.match(self.para((place[0], place[1] - 1, place[2]))) if place else None
        return bool(label and not label.group(3))

    def design(self, place) -> bool:
        """The typesetter sets the title page and the headings in the journal's own style."""
        return not place or self.part(place) == "Title page" or self.heading(place)

    def note(self, text: str, place, at: list[int], expected: str = "", group: str = "", where: list | None = None) -> None:
        where = where or boxes(self.proof, at)
        finding = {"text": text, "group": group or self.part(place), "page": where[0][0] if where else None, "boxes": where}
        if expected:
            finding["auto_dismiss"] = expected
        self.findings.append(finding)

    def text(self) -> None:
        """Text missing, added or changed in the proof, and text that moved."""
        for d in self.diffs:
            w, p = text_of(self.word, d["w"]), text_of(self.proof, d["p"])
            place = self.word[d["w"][0]].place if d["w"] else (self.word[d["w_at"]].place if d["w_at"] is not None else None)
            at = d["p"] or ([d["p_at"]] if d["p_at"] is not None else [])
            if w and p:
                self.note(f"Replace “{cut(p, 160)}” with “{cut(w, 160)}” (as in Word)", place, at, self.expected(d, place))
            elif w:
                before = text_of(self.word, list(range(max(0, d["w"][0] - 40), d["w"][0])))
                self.note(f"Insert “{cut(w, 200)}” (as in Word)" + (f", after “…{before[-30:]}”" if before else ""),
                          place, at, self.expected(d, place))
            else:
                why = self.expected(d, place)
                self.note(f"Delete “{cut(p, 200)}” (not in Word)", place, at, why,
                          JOURNAL_DETAILS if why.startswith("Added by the journal") else "")
        for m in self.moved:
            places = {self.word[i].place for i in m["w"]}
            captions = all(place[2] == "table" or self.caption(place) or TEMPLATE.match(self.para(place).strip())
                           for place in places)
            notes = all(place[2] == "footnote" for place in places)
            self.note(f"Moved: “{cut(text_of(self.word, m['w']), 80)}” stands elsewhere in the proof than in Word",
                      self.word[m["w"][0]].place, m["p"][:1],
                      "Figures, tables and their captions move to where they are printed" if captions else
                      "Footnotes stand at the foot of the page where they are printed" if notes else
                      self.corresponding(m["w"]))

    def expected(self, d: dict, place) -> str:
        """Why a difference is the journal's doing, not a slip; "" when it may be a slip."""
        w, p = solid(self.word, d["w"]), solid(self.proof, d["p"])
        places = {self.word[i].place for i in d["w"]}
        if w and not p and self.whole(d["w"]) and all(TEMPLATE.match(self.para(pl).strip()) for pl in places):
            return "A heading or note of the manuscript template, which the journal does not print"
        if self.part(place) == "Title page" and (self.affiliation_numbers(d) or (not p and self.corresponding(d["w"]))):
            return self.affiliation_numbers(d) or self.corresponding(d["w"])
        if p and not w:
            printed = [self.proof[j].place for j in d["p"] if self.proof[j].place]
            outside = all(pl[0] == 1 and (pl[0], round(pl[2])) not in self.matched_lines
                          and not self.body[0] <= pl[2] <= self.body[1] for pl in printed)
            ends = all(pl[0] in (1, len(self.pages)) for pl in printed)
            if outside or (ends and JOURNAL.search(text_of(self.proof, d["p"]))):
                return "Added by the journal: its details, dates or licence"
            if SECTION_NUMBER.match(text_of(self.proof, d["p"])) and self.before_heading(d):
                return "A section number the journal puts before a heading"
        if p and w == "".join(self.proof[j].ch for j in d["p"] if not (self.proof[j].sup and self.proof[j].ch in NOTE_MARKS)):
            return "A footnote number"
        if not re.search(r"\w", changed(w, p)) and place and self.label_part(d, place):
            return "Punctuation of a heading, label or caption: the journal's design"
        return ""

    def affiliation_numbers(self, d: dict) -> str:
        """On the title page: the same text once the ORCID iD is left out and, when the proof's first page sets no
        raised numbers above its text, the affiliation marks too (raised, or stuck to a word: "Doe1", "1Department").
        Marks that differ, a number of its own (a postcode, "10000 steps") and another iD stay a finding."""
        p = solid(self.proof, d["p"])
        w = ORCID.sub("", solid(self.word, d["w"]))
        marks = "".join(c.ch for k, c in enumerate(self.word[i] for i in d["w"]) if not self.mark(d["w"], k))
        if (p or w != solid(self.word, d["w"])) and (w == p or (not self.raised and ORCID.sub("", marks) == p)):
            return "ORCID iDs and affiliation marks: the journal sets these its own way"
        return ""

    def mark(self, indexes: list[int], k: int) -> bool:
        """A raised character, or a digit stuck to a letter: an affiliation mark."""
        c = self.word[indexes[k]]
        near = [self.word[j].ch for j in (indexes[k] - 1, indexes[k] + 1) if 0 <= j < len(self.word)]
        return bool(c.sup) or (c.ch.isdigit() and any(n.isalpha() for n in near))

    def before_heading(self, d: dict) -> bool:
        """The stretch stands on the same proof line as the heading that follows it in Word."""
        nxt = d["w_at"] + 1 if d["w_at"] is not None else len(self.word)
        while nxt < len(self.word) and self.word[nxt].ch in " \n":
            nxt += 1
        at = self.to_proof.get(nxt)
        here = self.proof[d["p"][0]].place
        return (nxt < len(self.word) and self.heading(self.word[nxt].place) and at is not None and here is not None
                and self.proof[at].place[0] == here[0] and abs(self.proof[at].place[2] - here[2]) < 3)

    def corresponding(self, indexes: list[int]) -> str:
        """Every paragraph of the stretch is the corresponding author's heading or holds an e-mail address that the
        proof prints elsewhere: the journal's way of setting that block."""
        paragraphs = list(dict.fromkeys(self.para(self.word[i].place) for i in indexes))
        emails = [m.group(0).lower() for text in paragraphs for m in EMAIL.finditer(text)]
        printed = "".join(self.pages).lower()
        starts = [k for k, i in enumerate(indexes)  # where each paragraph starts
                  if k == 0 or self.word[i].place != self.word[indexes[k - 1]].place]
        if (indexes and self.whole(indexes) and emails and all(e in printed for e in emails)
                and all(EMAIL.search(text) or text.strip().lower() == "corresponding author" for text in paragraphs)
                and not any(self.mark(indexes, k) for k in starts)):  # an affiliation line ("2Institute of …") is more
            return "The corresponding author: the journal prints the name and e-mail address elsewhere on the proof"
        return ""

    def label_part(self, d: dict, place) -> bool:
        """The difference is in a heading, or in the label of a label line or caption ("Keywords:", "Figure 1.")."""
        if self.heading(place):
            return True
        at = d["w"][0] if d["w"] else d["w_at"]
        before = sum(1 for c in self.word[:at] if c.place == place and c.ch not in " \n")
        return before < label_length(self.para(place))

    def whole(self, indexes: list[int]) -> bool:
        """True when the characters are every character of their paragraphs."""
        count: dict = {}
        for i in indexes:
            count[self.word[i].place] = count.get(self.word[i].place, 0) + 1
        return all(self.size[place] == n for place, n in count.items())

    def spacing(self) -> None:
        """A space inside a word, words run together, a word broken over two lines without a hyphen."""
        for (wa, pa), (wb, pb) in zip(self.pairs, self.pairs[1:]):
            if pb <= pa or pb - pa > NEAR or any(c.soft for c in self.proof[pa + 1:pb]):
                continue  # far apart (a move), or the typesetter's hyphen at a line end
            w_gap = {c.ch for c in self.word[wa + 1:wb]}
            p_gap = {c.ch for c in self.proof[pa + 1:pb]} | ({"\n"} if self.proof[pa].soft else set())
            if not (w_gap <= {" ", "\n"} and p_gap <= {" ", "\n"}):
                continue  # text that differs lies between: reported as such
            around, printed = text_of(self.word, near(self.word, wa, wb)), text_of(self.proof, near(self.proof, pa, pb))
            if self.word[wa].raw in ("-", "‐", "‑") and wa and self.word[wa - 1].ch.isalpha() and " " in w_gap and "\n" in p_gap:
                self.note(f"Keep “{self.word_around(wa)} {self.word_around(wb)}” on one line: at a line end "
                          f"“{self.word_around(wa)}” reads as a word broken by a hyphen", self.word[wa].place, [pa, pb])
            elif not w_gap and " " in p_gap and "\n" not in p_gap:
                self.note(f"Close up: “{printed}” should read “{around}” (as in Word)", self.word[wa].place, [pa, pb])
            elif (not w_gap and "\n" in p_gap and self.word[wa].ch.isalnum() and self.word[wb].ch.isalnum()
                  and not LINK.search(self.word_around(wa))):
                self.note(f"Word broken over two lines without a hyphen: “{around}”", self.word[wa].place, [pa, pb])
            elif w_gap and not p_gap:
                self.note(f"Insert a space: “{printed}” should read “{around}” (as in Word)", self.word[wa].place, [pa, pb])

    def word_around(self, i: int) -> str:
        """The whole Word word a character is in, so a web address is known as one however long it is."""
        start, end = i, i
        while start > 0 and self.word[start - 1].ch not in " \n":
            start -= 1
        while end < len(self.word) - 1 and self.word[end + 1].ch not in " \n":
            end += 1
        return text_of(self.word, [start, end])

    def styles(self) -> None:
        """Italic, bold, superscript and capitals that differ, in runs; never on the title page or in headings."""
        checks = (("italic", "Set in italic, as in Word", "Set in roman, not italic, as in Word"),
                  ("bold", "Set in bold, as in Word", "Set not in bold, as in Word"),
                  ("sup", "Set as superscript, as in Word", "Set on the line, not as superscript, as in Word"),
                  ("case", "Capitals and small letters as in Word", ""))
        for style, on, off in checks:
            runs: list[list] = []
            for k, (wa, pa) in enumerate(self.pairs):
                mine = self.differs(style, self.word[wa], self.proof[pa])
                if mine is None:
                    continue
                if runs and runs[-1][-1][0] == k - 1 and runs[-1][-1][3] == mine:
                    runs[-1].append((k, wa, pa, mine))
                else:
                    runs.append([(k, wa, pa, mine)])
            for run in runs:
                text = self.word_around(run[0][1]) if style == "case" else text_of(self.word, [run[0][1], run[-1][1]])
                why = "Only punctuation" if not re.search(r"\w", text) else (
                    "In a caption or label: the journal's style" if self.caption_style(run, style) else "")
                self.note(f"{on if run[0][3] else off}: “{cut(text, 120)}”", self.word[run[0][1]].place,
                          [pa for _, _, pa, _ in run], why)

    def caption_style(self, run: list, style: str) -> bool:
        """A style difference over the label of a caption or label line ("Figure 1", "Keywords:"), over nearly all of
        a caption's title, or added where the proof sets the whole caption in that style: the journal's style. A word
        inside a caption that lost its italic (a species name) is not."""
        place = self.word[run[0][1]].place
        before = sum(1 for c in self.word[:run[0][1]] if c.place == place and c.ch not in " \n")
        if before + len(run) <= label_length(self.para(place)):
            return True
        if not self.caption(place):
            return False
        letters = sum(1 for c in self.word if c.place == place and c.ch.isalnum())
        printed = {getattr(self.proof[pa], style) for wa, pa in self.pairs if self.word[wa].place == place}
        return len(run) >= 0.8 * letters or (len(printed) == 1 and not run[0][3])  # set wholly in it; never one lost

    def differs(self, style: str, w: Char, p: Char) -> bool | None:
        """Word's value of the style where the proof differs from it; None where it does not, or does not matter."""
        if self.design(w.place):
            return None
        if style == "case":
            return True if w.raw != p.raw and w.raw.lower() == p.raw.lower() else None  # not "ﬁ" against "f"
        mine = getattr(w, style)
        return None if mine is None or mine == getattr(p, style) else mine

    def whole_proof(self) -> None:
        """What concerns the proof as a whole: minus signs, links, pages and running heads, quote marks."""
        minus = [pa for wa, pa in self.pairs if self.word[wa].raw == "−" and self.proof[pa].raw in ("-", "‐", "‑")]
        if minus:
            self.note(f"Set a minus sign (−), not a hyphen (-), in {len(minus)} place{'s' if len(minus) > 1 else ''}, "
                      "as in Word", None, minus, group="Whole proof")
        self.links()
        self.pages_and_heads()
        for i, message in quote_marks(self.proof):
            self.note(message, None, [i], group="Whole proof")

    def links(self) -> None:
        """Word's links that are no link in the proof, and link targets in the proof that cannot work as written."""
        printed = proof_links(self.file)
        in_word = {a for _, d in self.files for _, a in d.link_texts}
        for text, address in dict.fromkeys((t, a) for _, d in self.files for t, a in d.link_texts if a.startswith("http")):
            if not any(same_address(address, other) for other in printed):
                self.note(f"Make “{cut(text, 60)}” a link to {address}, as in Word", None, self.find(text), group="Whole proof")
        for address, where in printed.items():
            wrong = f"ends in “{address[-1]}”" if address[-1] in ").,;]" else "holds a space" if " " in address.strip() else ""
            if wrong:
                also = " (Word has it too: ask the author)" if address in in_word else ""
                self.note(f"The link target {address} {wrong}: correct the target{also}", None, [], group="Whole proof",
                          where=[where])

    def pages_and_heads(self) -> None:
        """Blank pages, fewer pictures than in Word, and running heads that belong to another article."""
        for n, where in self.empty.items():
            self.note(f"Page {n} is blank apart from the running head and page number: delete it, unless the page count "
                      f"needs it", None, [], group="Whole proof", where=[where] if where else None)
        in_word = len(self.files[-1][1].picture_order)
        if self.pictures < in_word:
            self.note(f"Pictures: {in_word} in Word, {self.pictures} found in the proof", None, [], group="Whole proof")
        front = " ".join(text for (name, index), text in self.paragraphs.items()  # the title and the authors' names
                         if self.part((name, index, "")) == "Title page"
                         and not (AFFILIATION.search(text.lower())  # an ORCID iD's address is no affiliation
                                  and AFFILIATION.search(ORCID.sub("", text.lower().replace(" ", "")))))
        words = starts(front)
        if self.running_heads and words and not any(words & starts(head) for head in self.running_heads):
            self.note(f"The running heads hold no word of the title or the authors' names: check that they belong to "
                      f"this article (“{cut(sorted(self.running_heads)[0], 60)}”)", None, [], group="Whole proof")

    def find(self, text: str) -> list[int]:
        """Where a text from Word first stands in the proof, as proof indexes (none when it is not there)."""
        target: list[Char] = []
        add(target, text, None, None, None, None)
        wanted = "".join(c.ch for c in target if c.ch not in " \n")
        letters = [i for i, c in enumerate(self.proof) if c.ch not in " \n" and not c.soft]
        at = "".join(self.proof[i].ch for i in letters).find(wanted) if wanted else -1
        return letters[at:at + len(wanted)] if at >= 0 else []


def compare(manuscript: Manuscript, title_page: Manuscript | None, found: dict, proof: Path) -> dict:
    """{"findings": [...], "notes": [...], "dois": the DOIs on the proof's first page that are not in Word}.

    A finding is {"text", "group", "page", "boxes", "auto_dismiss" (optional)}; a finding the app marks "not a
    problem" itself is an expected difference, such as a label of the manuscript template.
    """
    files = ([("title page", title_page)] if title_page else []) + [("manuscript", manuscript)]
    c = Comparison(files, found, proof)
    c.text()
    c.spacing()
    c.styles()
    c.whole_proof()
    known = dois("".join(ch.ch for ch in c.word)) | dois(" ".join(a for _, d in files for _, a in d.link_texts))
    on_first = sorted(dois(c.pages[0].lower()) - known)
    details = " ".join(f["text"] for f in c.findings if f["group"] == JOURNAL_DETAILS)  # what the journal added
    years = set(YEAR.findall(DOI.sub("", details.lower())))
    for doi in on_first:
        in_doi = YEAR.findall(doi)
        odd = in_doi if years and in_doi and all(abs(int(y) - int(x)) > 1 for y in in_doi for x in years) else []
        if odd:  # one year either side: a DOI often holds the year of acceptance; "2041" may be an article number
            c.note(f"The article DOI {doi} contains {odd[0]}, but the journal details give {', '.join(sorted(years))}: "
                   f"check that this DOI belongs to this article", None, c.find(doi), group=JOURNAL_DETAILS)
    notes = [f"Compared {len(c.pairs):,} characters of Word with {len(c.pages)} pages of the proof; "
             f"running heads, page numbers and line numbers were left out.",
             f"The proof's DOI: {', '.join(on_first)}" if on_first else "No DOI of the article on the proof's first page."]
    return {"findings": c.findings, "notes": notes, "dois": on_first}


def dois(text: str) -> set[str]:
    """The DOIs in a text, also when a line end breaks one after a slash, dot or hyphen."""
    text = re.sub(r"(?<=[/.\-])\n", "", text)
    return {m.rstrip(".,;)]").lower() for m in DOI.findall(text)}


def quote_marks(proof: list[Char]) -> list[tuple[int, str]]:
    """Quotations that do not open and close with the same kind of mark: “…” or ‘…’, and "…" when straight."""
    found, double, single = [], None, None
    for i, c in enumerate(proof):
        mark = c.raw
        if mark == "“" or (mark == '"' and double is None):
            if double is not None:
                found.append((double, "Quotation marks: opened and never closed"))
            double = i
        elif mark in ("”", '"'):
            if double is None:
                found.append((i, "Quotation marks: closed but never opened"))
            elif (proof[double].raw == "“") != (mark == "”"):
                found.append((i, f"Quotation marks: opened with {proof[double].raw} and closed with {mark}; use the same kind"))
            double = None
        elif mark == "‘":
            if single is not None:
                found.append((single, "Quotation marks: opened and never closed"))
            single = i
        elif mark in ("’", "'") and single is not None and not (0 < i < len(proof) - 1 and proof[i - 1].ch.isalpha()
                                                                and proof[i + 1].ch.isalpha()):
            if mark == "'":
                found.append((i, "Quotation marks: opened with ‘ and closed with '; use the same kind"))
            single = None
    found += [(i, "Quotation marks: opened and never closed") for i in (double, single) if i is not None]
    return found


def doi_owner(lookup, doi: str, title: str) -> tuple[str, str]:
    """(finding, note): the finding when Crossref already knows the proof's DOI as another work's, the note when
    Crossref could not be reached; ("", "") otherwise, also when the DOI is not registered yet, as is usual before
    publication, or when the manuscript has no title noted."""
    work = lookup.doi(doi)
    if work.get("status") == "could not check":
        return "", f"Crossref could not be reached, so the DOI {doi} was not checked there."
    if (not title or work.get("status") != "found" or not work.get("title")
            or SequenceMatcher(None, work["title"].lower(), title.lower()).ratio() >= 0.8):
        return "", ""
    return f"The proof's DOI {doi} already belongs to “{cut(work['title'], 100)}” ({work.get('year') or 'no year'}) on Crossref", ""


def remember_dois(register: Path, found: list[str], project_id: str, title: str, number: int, when: str) -> list[str]:
    """Write the proof's DOIs in the register of every manuscript, and say which another manuscript's proof has too."""
    data = json.loads(register.read_text(encoding="utf-8")) if register.exists() else {}
    for entries in data.values():
        entries.pop(project_id, None)  # a proof imported again replaces what its first import found
    clashes = []
    for doi in found:
        clashes += [f"The proof's DOI {doi} is also on the proof of “{other['title'] or other_id}” "
                    f"(version {other['version']}, {other_id})" for other_id, other in data.get(doi, {}).items()]
        data.setdefault(doi, {})[project_id] = {"title": title, "version": number, "when": when}
    draft = register.with_suffix(".tmp")  # written whole first, so a crash never leaves half a register
    draft.write_text(json.dumps({k: v for k, v in data.items() if v}, indent=2, ensure_ascii=False), encoding="utf-8")
    draft.replace(register)
    return clashes


def annotate(proof: Path, findings: list[dict], author: str, summary: str, target: Path) -> None:
    """A copy of the proof with every finding as a numbered, highlighted comment at its place, and the summary as a
    note in the corner of the first page (with the findings that have no place, such as the number of pictures)."""
    from pypdf import PdfWriter
    from pypdf.annotations import Highlight, Text
    from pypdf.generic import ArrayObject, FloatObject, NameObject, TextStringObject

    writer = PdfWriter(clone_from=str(proof))
    for number, finding in enumerate(findings, 1):
        by_page: dict[int, list] = {}
        for page, *rect in finding["boxes"]:  # back from what the reader sees to the page's own space
            matrix = turn(writer.pages[page - 1].rotation, writer.pages[page - 1].mediabox)
            by_page.setdefault(page, []).append(shown(matrix, rect, back=True))
        for page, rects in by_page.items():
            quads = ArrayObject(FloatObject(v) for x0, y0, x1, y1 in rects for v in (x0, y1, x1, y1, x0, y0, x1, y0))
            rect = (min(r[0] for r in rects), min(r[1] for r in rects), max(r[2] for r in rects), max(r[3] for r in rects))
            mark = Highlight(rect=rect, quad_points=quads, highlight_color="ffd54f", printing=True)
            mark[NameObject("/Contents")] = TextStringObject(f"{number}/{len(findings)} {finding['text']}")
            mark[NameObject("/T")], mark[NameObject("/Subj")] = TextStringObject(author), TextStringObject(finding["group"])
            writer.add_annotation(page_number=page - 1, annotation=mark)
    box = writer.pages[0].mediabox
    sticky = Text(rect=(float(box.left) + 4, float(box.top) - 28, float(box.left) + 24, float(box.top) - 8), text=summary)
    sticky[NameObject("/T")] = TextStringObject(author)
    writer.add_annotation(page_number=0, annotation=sticky)
    with target.open("wb") as handle:
        writer.write(handle)
