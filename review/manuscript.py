"""Reading a manuscript (.docx): paragraphs with their formatting, tables, images, fonts, and what Word hides.

python-docx gives the paragraphs and tables; the parts python-docx does not expose (footnotes, headers,
text boxes, tracked changes, comments, table styles) are read from the file's XML through lxml.
Nothing here knows about criteria: the checks ask this module questions and judge the answers.
"""

import re
import struct
import zipfile
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from docx.text.run import Run
from lxml import etree

DOCX_SIGNATURE = b"PK\x03\x04"
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS = {"w": W, "a": A}
# Lines that open a section rather than give a title or names; never offered as either.
SECTION_WORDS = {"abstract", "keywords", "key words", "introduction", "background", "summary", "highlights",
                 "title page", "title", "authors", "manuscript"}
# Affiliation markers typed as plain text: digits and symbols right after a letter, full stop or comma,
# as in "Hollis1,3" or "Hollis,1,3" (names never contain digits).
PLAIN_MARKERS = re.compile(r"(?<=[^\W\d_]|[.,])[\d*†‡§]+(?:,[\d*†‡§]+)*")
TEXT_PARTS = re.compile(r"^word/(document|footnotes|endnotes|header\d*|footer\d*)\.xml$")
URL = re.compile(r"https?://[^\s<>\"'\]\)]+[^\s<>\"'\]\).,;:]")


def is_docx(file: Path) -> bool:
    """True when the file is a Word document: a zip with the Word part in it."""
    if file.read_bytes()[:4] != DOCX_SIGNATURE:
        return False
    with zipfile.ZipFile(file) as archive:
        return "word/document.xml" in archive.namelist()


@dataclass
class Para:
    """One body paragraph, as the checks see it. index counts non-empty body paragraphs from 0."""

    index: int
    text: str
    style: str
    bold: bool
    italic: bool
    size: float | None
    centred: bool
    caps: bool
    has_drawing: bool
    position: int  # place among the body's paragraphs and tables, for "is it after the references?"
    runs: list[tuple[str, bool]] = field(default_factory=list)  # (text, superscript)
    styled: list[tuple[str, bool, bool]] = field(default_factory=list)  # (text, italic, bold), to show it as in Word

    @property
    def words(self) -> int:
        return len(self.text.split())


@dataclass
class Table:
    index: int
    position: int
    rows: list[list[str]]
    vertical_borders: bool

    @property
    def text(self) -> str:
        return "\n".join("\t".join(row) for row in self.rows)


@dataclass
class Image:
    name: str
    kind: str
    width: int | None
    height: int | None
    bytes: int


class Manuscript:
    """A .docx opened once; every property is read when first asked for and then kept."""

    def __init__(self, file: Path):
        self.file = file
        self.document = Document(file)
        with zipfile.ZipFile(file) as archive:
            self.parts = {name: archive.read(name) for name in archive.namelist()}
        self.styles = Styles(self.xml("word/styles.xml"), self.xml("word/theme/theme1.xml"))

    def xml(self, name: str) -> etree._Element | None:
        return etree.fromstring(self.parts[name]) if name in self.parts else None

    @cached_property
    def paragraphs(self) -> list[Para]:
        """The non-empty paragraphs of the body, in order, with the formatting the checks need."""
        found = []
        for position, element in enumerate(self.document.element.body.iterchildren()):
            if element.tag != qn("w:p"):
                continue
            paragraph = Paragraph(element, self.document)
            text = paragraph.text.strip()
            if not text:
                continue
            runs = [Run(r, paragraph) for r in element.iter(qn("w:r"))]
            visible = [r for r in runs if r.text.strip()]
            found.append(Para(
                index=len(found), text=text, style=paragraph.style.name if paragraph.style else "",
                bold=bool(visible) and all(is_bold(r) for r in visible),
                italic=bool(visible) and all(bool(r.italic) for r in visible),
                size=max((r.font.size.pt for r in visible if r.font.size), default=None),
                centred=paragraph.alignment is not None and "CENTER" in str(paragraph.alignment),
                caps=text.isupper(), has_drawing=element.find(".//" + qn("w:drawing")) is not None,
                position=position, runs=[(r.text, is_superscript(r)) for r in runs],
                styled=[(r.text, is_italic(r, paragraph), is_bold(r)) for r in runs if r.text]))
        return found

    @cached_property
    def tables(self) -> list[Table]:
        """The body's tables: their text by row, and whether any vertical line would print."""
        found = []
        for position, element in enumerate(self.document.element.body.iterchildren()):
            if element.tag != qn("w:tbl"):
                continue
            rows = [[" ".join(p.text.strip() for p in cell.iter(qn("w:p")) if p.text).strip()
                     for cell in row.iter(qn("w:tc"))] for row in element.iter(qn("w:tr"))]
            found.append(Table(len(found), position, rows, self.styles.vertical_borders(element)))
        return found

    @cached_property
    def images(self) -> list[Image]:
        """The pictures in the file in the order they appear in the text, with their type and size in pixels."""
        found = []
        for name, data in sorted(self.parts.items(), key=lambda item: self.picture_order.get(item[0], 10_000)):
            if name.startswith("word/media/"):
                kind = name.rsplit(".", 1)[-1].lower()
                width, height = image_size(data, kind)
                found.append(Image(name.split("/")[-1], kind, width, height, len(data)))
        return found

    @cached_property
    def picture_order(self) -> dict[str, int]:
        """{"word/media/image3.png": 0, ...}: where each picture first appears in the main text."""
        rels, order = self.xml("word/_rels/document.xml.rels"), {}
        targets = {r.get("Id"): "word/" + r.get("Target", "").lstrip("/").removeprefix("word/") for r in rels} if rels is not None else {}
        document = self.xml("word/document.xml")
        for blip in document.iter(f"{{{A}}}blip") if document is not None else []:
            target = targets.get(blip.get(f"{{{R}}}embed"))
            if target and target not in order:
                order[target] = len(order)
        return order

    @cached_property
    def hyperlinks(self) -> list[str]:
        """Every web address: the targets of Word's hyperlinks, plus addresses typed as plain text."""
        found = []
        for name, data in self.parts.items():
            if name.endswith(".rels") and name.startswith("word/"):
                for element in etree.fromstring(data).iter():
                    target = element.get("Target", "")
                    if element.get("TargetMode") == "External" and target.startswith("http"):
                        found.append(target)
        text = "\n".join(p.text for p in self.paragraphs) + "\n" + "\n".join(t.text for t in self.tables)
        # An address typed in the text often runs into the next word; Word's own target is the clean one.
        found += [url for url in URL.findall(text) if not any(url.startswith(known) for known in found)]
        return list(dict.fromkeys(found))  # unique, in order

    @cached_property
    def link_texts(self) -> list[tuple[str, str]]:
        """(the text a reader sees, the address it leads to) for every Word hyperlink in the main text."""
        rels, document = self.xml("word/_rels/document.xml.rels"), self.xml("word/document.xml")
        targets = {r.get("Id"): r.get("Target", "") for r in rels} if rels is not None else {}
        return [("".join(t.text or "" for t in link.iter(f"{{{W}}}t")).strip(), targets[link.get(f"{{{R}}}id")])
                for link in document.iter(f"{{{W}}}hyperlink") if link.get(f"{{{R}}}id") in targets]

    @cached_property
    def fonts(self) -> dict[str, dict[tuple[str, float | None], int]]:
        """Characters per (font, size), per place text lives: body, tables, footnotes, headers and text boxes."""
        counts: dict[str, dict] = {}
        for name, data in self.parts.items():
            if not TEXT_PARTS.match(name):
                continue
            root = etree.fromstring(data)
            for run in root.iter(f"{{{W}}}r"):
                text = "".join(t.text or "" for t in run.iter(f"{{{W}}}t")).strip()
                if not text:
                    continue
                place = self.place_of(run, name)
                key = self.styles.font_of(run)
                counts.setdefault(place, {})
                counts[place][key] = counts[place].get(key, 0) + len(text)
        return counts

    def place_of(self, run: etree._Element, part: str) -> str:
        if "footnote" in part or "endnote" in part:
            return "footnotes"
        if "header" in part or "footer" in part:
            return "headers and footers"
        for ancestor in run.iterancestors():
            if ancestor.tag == f"{{{W}}}txbxContent":
                return "text boxes"
            if ancestor.tag == f"{{{W}}}tbl":
                return "tables"
            if ancestor.tag == f"{{{W}}}p":
                style = ancestor.find(f"{{{W}}}pPr/{{{W}}}pStyle")
                if style is not None and style.get(f"{{{W}}}val", "").lower().startswith(("heading", "title")):
                    return "headings"
        return "body"

    @cached_property
    def marked_text(self) -> list[tuple[str, str]]:
        """Runs with highlighting, shading or a colour, as (how, text); links and their styles are left out."""
        found = []
        for name, data in self.parts.items():
            if not TEXT_PARTS.match(name):
                continue
            for run in etree.fromstring(data).iter(f"{{{W}}}r"):
                text = "".join(t.text or "" for t in run.iter(f"{{{W}}}t")).strip()
                props = run.find(f"{{{W}}}rPr")
                if not text or props is None or any(a.tag == f"{{{W}}}hyperlink" for a in run.iterancestors()):
                    continue
                style = props.find(f"{{{W}}}rStyle")
                if style is not None and "hyperlink" in style.get(f"{{{W}}}val", "").lower():
                    continue
                highlight = props.find(f"{{{W}}}highlight")
                shading = props.find(f"{{{W}}}shd")
                colour = props.find(f"{{{W}}}color")
                if highlight is not None and highlight.get(f"{{{W}}}val", "none") != "none":
                    found.append((f"highlighted ({highlight.get(f'{{{W}}}val')})", text))
                elif shading is not None and shading.get(f"{{{W}}}fill", "auto").lower() not in ("auto", "ffffff"):
                    found.append(("shaded", text))
                elif colour is not None and colour.get(f"{{{W}}}val", "auto").lower() not in ("auto", "000000"):
                    found.append((f"coloured (#{colour.get(f'{{{W}}}val')})", text))
        return found

    @cached_property
    def tracked_changes(self) -> dict[str, int]:
        """Counts of insertions, deletions, moves, formatting changes and comments, in every part of the file."""
        counts = {"insertions": 0, "deletions": 0, "moves": 0, "formatting changes": 0, "comments": 0}
        tags = {"ins": "insertions", "del": "deletions", "moveFrom": "moves", "moveTo": "moves",
                "rPrChange": "formatting changes", "pPrChange": "formatting changes"}
        for name, data in self.parts.items():
            if TEXT_PARTS.match(name):
                for element in etree.fromstring(data).iter():
                    tag = etree.QName(element).localname if isinstance(element.tag, str) else ""
                    if tag in tags:
                        counts[tags[tag]] += 1
            elif name == "word/comments.xml":
                counts["comments"] = len(etree.fromstring(data).findall(f"{{{W}}}comment"))
        return counts

    @cached_property
    def hidden_text(self) -> str:
        """The text of footnotes, headers and footers, which the body paragraphs do not include."""
        pieces = []
        for name, data in self.parts.items():
            if TEXT_PARTS.match(name) and name != "word/document.xml":
                pieces += [t.text or "" for t in etree.fromstring(data).iter(f"{{{W}}}t")]
        return " ".join(pieces)

    @property
    def text(self) -> str:
        """All body text, paragraphs and tables, one paragraph per line."""
        return "\n".join([p.text for p in self.paragraphs] + [t.text for t in self.tables])


class Styles:
    """Resolves the font and size of a run the way Word does: run, character style, paragraph style chain,
    table style, document defaults, and theme fonts."""

    def __init__(self, styles: etree._Element | None, theme: etree._Element | None):
        self.theme = {"minor": "Calibri", "major": "Calibri Light"}
        if theme is not None:
            for kind in ("minor", "major"):
                latin = theme.find(f".//{{{A}}}{kind}Font/{{{A}}}latin")
                if latin is not None and latin.get("typeface"):
                    self.theme[kind] = latin.get("typeface")
        self.by_id = {}
        self.default_font, self.default_size = "Calibri", None
        if styles is not None:
            for style in styles.iter(f"{{{W}}}style"):
                self.by_id[style.get(f"{{{W}}}styleId")] = style
            defaults = styles.find(f"{{{W}}}docDefaults/{{{W}}}rPrDefault/{{{W}}}rPr")
            if defaults is not None:
                self.default_font = self.font_in(defaults) or self.default_font
                self.default_size = self.size_in(defaults) or self.default_size

    def font_in(self, props: etree._Element | None) -> str | None:
        fonts = props.find(f"{{{W}}}rFonts") if props is not None else None
        if fonts is None:
            return None
        theme_font = fonts.get(f"{{{W}}}asciiTheme") or fonts.get(f"{{{W}}}hAnsiTheme")
        if theme_font:
            return self.theme["major" if theme_font.startswith("major") else "minor"]
        return fonts.get(f"{{{W}}}ascii") or fonts.get(f"{{{W}}}hAnsi")

    @staticmethod
    def size_in(props: etree._Element | None) -> float | None:
        size = props.find(f"{{{W}}}sz") if props is not None else None
        return int(size.get(f"{{{W}}}val")) / 2 if size is not None and size.get(f"{{{W}}}val") else None

    def chain(self, style_id: str | None) -> list[etree._Element]:
        """A style and everything it is based on, nearest first."""
        found = []
        while style_id and style_id in self.by_id and self.by_id[style_id] not in found:
            found.append(self.by_id[style_id])
            based = self.by_id[style_id].find(f"{{{W}}}basedOn")
            style_id = based.get(f"{{{W}}}val") if based is not None else None
        return found

    def font_of(self, run: etree._Element) -> tuple[str, float | None]:
        """(font, size in points) of a run, following every step Word uses."""
        props = run.find(f"{{{W}}}rPr")
        layers = [props]
        style = props.find(f"{{{W}}}rStyle") if props is not None else None
        layers += [s.find(f"{{{W}}}rPr") for s in self.chain(style.get(f"{{{W}}}val") if style is not None else None)]
        paragraph = next((a for a in run.iterancestors() if a.tag == f"{{{W}}}p"), None)
        p_style = paragraph.find(f"{{{W}}}pPr/{{{W}}}pStyle") if paragraph is not None else None
        p_chain = self.chain(p_style.get(f"{{{W}}}val") if p_style is not None else "Normal")
        if not p_chain:
            p_chain = self.chain("Normal")
        layers += [s.find(f"{{{W}}}rPr") for s in p_chain]
        table = next((a for a in run.iterancestors() if a.tag == f"{{{W}}}tbl"), None)
        t_style = table.find(f"{{{W}}}tblPr/{{{W}}}tblStyle") if table is not None else None
        layers += [s.find(f"{{{W}}}rPr") for s in self.chain(t_style.get(f"{{{W}}}val") if t_style is not None else None)]
        font = next((f for f in (self.font_in(layer) for layer in layers) if f), self.default_font)
        size = next((s for s in (self.size_in(layer) for layer in layers) if s), self.default_size)
        return font, size

    def vertical_borders(self, table: etree._Element) -> bool:
        """True when a left, right or inside-vertical border is set on the table, its style, or any cell."""
        vertical = {f"{{{W}}}left", f"{{{W}}}right", f"{{{W}}}insideV", f"{{{W}}}start", f"{{{W}}}end"}
        table_props = table.find(f"{{{W}}}tblPr")
        own = table_props.find(f"{{{W}}}tblBorders") if table_props is not None else None
        decided = {}
        for borders in [own] + [s.find(f"{{{W}}}tblPr/{{{W}}}tblBorders") for s in self.chain(
                table_props.find(f"{{{W}}}tblStyle").get(f"{{{W}}}val")
                if table_props is not None and table_props.find(f"{{{W}}}tblStyle") is not None else None)]:
            if borders is None:
                continue
            for border in borders:
                if border.tag in vertical and border.tag not in decided:
                    decided[border.tag] = border.get(f"{{{W}}}val", "none") not in ("none", "nil")
        if any(decided.values()):
            return True
        for cell_borders in table.iter(f"{{{W}}}tcBorders"):
            for border in cell_borders:
                if border.tag in vertical and border.get(f"{{{W}}}val", "none") not in ("none", "nil"):
                    return True
        return False


def is_bold(run: Run) -> bool:
    return bool(run.bold or (run.style is not None and run.style.font.bold))


def is_italic(run: Run, paragraph: Paragraph) -> bool:
    """Italic directly, or, when the run says nothing, through its character style or the paragraph's style."""
    for setting in (run.italic, run.style.font.italic if run.style is not None else None,
                    paragraph.style.font.italic if paragraph.style is not None else None):
        if setting is not None:
            return setting
    return False


def is_superscript(run: Run) -> bool:
    """True when the run is raised as superscript, directly or through its character style."""
    return bool(run.font.superscript or (run.style is not None and run.style.font.superscript))


def image_size(data: bytes, kind: str) -> tuple[int | None, int | None]:
    """Width and height in pixels for PNG, GIF and JPEG; (None, None) for other formats."""
    try:
        if kind == "png" and data[:8] == b"\x89PNG\r\n\x1a\n":
            return struct.unpack(">II", data[16:24])
        if kind == "gif":
            return struct.unpack("<HH", data[6:10])
        if kind in ("jpeg", "jpg"):
            offset = 2
            while offset < len(data):
                marker, length = data[offset + 1], struct.unpack(">H", data[offset + 2:offset + 4])[0]
                if marker in (0xC0, 0xC1, 0xC2):
                    height, width = struct.unpack(">HH", data[offset + 5:offset + 9])
                    return width, height
                offset += 2 + length
    except (struct.error, IndexError):
        pass
    return None, None


def paragraphs(file: Path) -> list[str]:
    """The non-empty paragraphs of the document, in order."""
    return [p.text for p in Manuscript(file).paragraphs]


def guess_title_and_authors(file: Path) -> tuple[str, str]:
    """The first line after any labels such as "Title page", and the line after it; empty when not found.

    Only a suggestion: the details page shows it next to the fields, and the person decides.
    The second line is not offered when it is a section name ("ABSTRACT") or in capitals,
    which names on a title page never are. Affiliation markers are left out of the authors.
    """
    lines = Manuscript(file).paragraphs[:8]
    while lines and is_section_name(lines[0].text):
        lines.pop(0)
    title = lines[0].text if lines else ""
    following = lines[1] if len(lines) > 1 else None
    if following is None or is_section_name(following.text) or following.caps:
        return title, ""
    return title, without_markers(following)


def cited_as(names: str) -> str:
    """The authors as APA cites them in the text: "Doe", "Doe & Smith" or "Doe et al."; empty without names.

    Names are split at commas, semicolons, "&" and "and"; a part without two letters in a row ("J. A.") is no name,
    so "Doe, J. A., Smith, K." works too. A last name keeps its particles: "Anna M. de Vries" is "de Vries".
    """
    more = bool(re.search(r"\bet al\b", names))
    last = []
    for part in re.split(r",|;|&|\band\b", re.sub(r"\bet al\b\.?", "", names)):
        words = part.split()
        if not re.search(r"[^\W\d_]{2}", part):
            continue
        start = len(words) - 1
        while start > 0 and words[start - 1].islower():
            start -= 1
        last.append(" ".join(words[start:]))
    if not last:
        return ""
    if more or len(last) > 2:
        return f"{last[0]} et al."
    return " & ".join(last)


def without_markers(paragraph: Para) -> str:
    """The text of a line of names without affiliation markers: "Hollis,1,3 Rowan1" becomes "Hollis, Rowan".

    Markers in superscript (as Word and the journal's template set them) are left out by their
    formatting, which is exact; markers typed as plain text are recognised by PLAIN_MARKERS.
    """
    text = "".join(text for text, raised in paragraph.runs if not raised)
    text = PLAIN_MARKERS.sub("", text)
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s+,", ",", text)
    text = re.sub(r",(?=\S)", ", ", text)
    return re.sub(r",(\s*,)+", ",", text).strip(" ,")


def is_section_name(line: str) -> bool:
    """True for a line such as "Abstract", "KEYWORDS:" or "Title page"."""
    return line.rstrip(":").strip().lower() in SECTION_WORDS
