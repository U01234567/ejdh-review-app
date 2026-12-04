"""The report for the author(s), as a Word file: only what they need to know, as clear as the app itself.

Logo in the page header, the verdict in a coloured banner, an overview table of every area, then per area a
coloured heading (a real Word heading, so Word's navigation pane and a PDF show it), per check its title with
small coloured tags, and the points as lists or tables with clickable links. The texts come from review.toml
([report]); the colours from brand/brand.toml, with the app's colour for the reviewer's points.
"""

import re
from datetime import datetime
from pathlib import Path

from django.conf import settings
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from review import project, workflow
from review.settings_files import load_brand, load_review

GREY = RGBColor(0x5D, 0x63, 0x6B)
POINT = RGBColor(0xC4, 0x51, 0x2B)   # points to address: the app's orange-red
POINT_SOFT = "FAE6DE"
BLUE_SOFT = "E3EBF0"
GOLD_SOFT = "F8ECDC"
SOURCE = {"guidelines": "Submission guideline", "additional": "Additional check"}
URL = re.compile(r"https?://[^\s<>\"']+[^\s<>\"'.,;:)”]")


def write(folder: Path, number: int, metadata: dict, now: datetime) -> Path:
    """Write the report for the version to reports/ (see file_name) and return its path."""
    review = load_review()
    texts, journal = review["report"], review["journal"]
    brand = load_brand()
    blue, gold = colour(brand["blue"]), colour(brand["gold"])
    data = workflow.load_round(folder, number)
    previous = workflow.previous_round(folder, number)
    areas = [a for a in workflow.areas(data) if any(e["applies"] for e in a["criteria"])]  # no plagiarism report: not a word
    title = texts["title"] if number == 1 else texts["title_revised"]
    document = Document()
    styles(document, blue, brand["blue"].lstrip("#"))
    page_frame(document, title, journal, blue)

    # --- top: title, manuscript, facts --------------------------------------------------------------
    document.add_paragraph(title, style="Title")
    document.add_paragraph(metadata.get("title") or "(untitled manuscript)", style="Subtitle")
    round_ = next(r for r in project.rounds(folder) if r.number == number)
    received = project.received(round_)
    facts = [("From", journal["signature"] + (f" (reviewer: {metadata['reviewer']})" if metadata.get("reviewer") else "")),
             ("Date", f"{now.day} {now:%B %Y}"),
             ("Version checked", f"received {received.day} {received:%B %Y}" + (" (revised version)" if number > 1 else ""))]
    if metadata.get("submission_number"):
        facts.append(("Submission", metadata["submission_number"]))
    facts.append(("Files checked", "\n".join(f"{name} ({role})" for name, role in project.original_names(folder, round_))))
    facts_table(document, facts)

    # --- the verdict, in a coloured banner ------------------------------------------------------------
    total_points = sum(a["points"] for a in areas)
    total_reminders = sum(a["reminders"] for a in areas)
    if total_points:
        headline = texts["points"].format(points=plural(total_points, "point"))
        headline += f" · {plural(total_reminders, 'reminder')}" if total_reminders else ""
        banner(document, headline, texts["points_detail"], POINT, POINT_SOFT)
    else:
        headline = texts["ready"] + (f" ({plural(total_reminders, 'optional reminder')})" if total_reminders else "")
        banner(document, headline, texts["ready_detail"], blue, BLUE_SOFT)

    # --- at a glance ------------------------------------------------------------------------------------
    document.add_heading("At a glance", level=1)
    glance_table(document, areas, blue, gold)
    note = document.add_paragraph()
    note.paragraph_format.space_before = Pt(5)
    tag(note.add_run(" Point to address "), POINT_SOFT, POINT)
    note.add_run("  ")
    tag(note.add_run(" Reminder, optional "), GOLD_SOFT, gold)
    note.add_run("  " + texts["legend"]).font.size = Pt(8.5)

    # --- the previous check -------------------------------------------------------------------------------
    old_points = workflow.previous_points(previous)
    comparison = workflow.compare(data, previous)
    if previous:
        verdicts = data.get("previous", {})
        document.add_heading("Points from our previous check", level=1)
        resolved = len([p for p in old_points if verdicts.get(p["key"]) == "resolved"]) + len(comparison["resolved"])
        open_ = [p for p in old_points if verdicts.get(p["key"]) != "resolved"]
        found_again = [f["text"] for result in data["automated"]["results"].values() for f in result["findings"]
                       if comparison["status"].get(f["key"]) == "still there"
                       and not workflow.is_dismissed(f, data) and not workflow.is_dismissed(f, previous)]
        document.add_paragraph(f"{resolved} resolved, {len(open_) + len(found_again)} still open. Points still open are listed again below, "
                               "with anything new in this version.")
        if old_points or comparison["resolved"] or found_again:
            rows = [(p["text"], "resolved" if verdicts.get(p["key"]) == "resolved" else "still open") for p in old_points]
            rows += [(text, "resolved") for text in comparison["resolved"][:15]]
            rows += [(text, "still open") for text in found_again[:15]]
            status_table(document, rows, blue)

    # --- per area: the points -------------------------------------------------------------------------------
    quiet = []
    for area in areas:
        if not area["points"] and not area["reminders"]:
            quiet.append(area["name"])
            continue
        document.add_heading(area["name"], level=1)
        for entry in area["criteria"]:
            if not entry["points"] and not entry["reminders"]:
                continue
            criterion = entry["criterion"]
            document.add_heading(criterion["title"], level=2)
            line = document.add_paragraph()
            line.paragraph_format.space_after = Pt(4)
            tag(line.add_run(f" {SOURCE[criterion['source']]} #{criterion['id'][1:]} "), BLUE_SOFT, blue)
            line.add_run("  ")
            if entry["points"]:
                tag(line.add_run(f" {plural(len(entry['points']), 'point')} to address "), POINT_SOFT, POINT)
            if entry["reminders"]:
                tag(line.add_run(f" {plural(len(entry['reminders']), 'reminder')}, optional "), GOLD_SOFT, gold)
            for kind, items in (("points", entry["points"]), ("reminders", entry["reminders"])):
                for item in grouped(items):
                    findings(document, item, kind, gold)
    if quiet:
        document.add_heading("All in order", level=1)
        for name in quiet:
            paragraph = document.add_paragraph(style="List Bullet")
            mark = paragraph.add_run("✓  ")
            mark.bold, mark.font.color.rgb = True, blue
            paragraph.add_run(name)

    # --- about this check, and the signature ----------------------------------------------------------------------
    document.add_heading("About this check", level=1)
    intro = texts["intro"].strip().split("\n\n")
    if any(result.get("turnitin") for result in data["automated"]["results"].values()):
        intro.insert(2, texts["turnitin"])  # a Turnitin report was imported: say it was not stored
    for text in intro:
        paragraph = document.add_paragraph()
        with_links(paragraph, text.replace("{criteria_link}", criteria_link(texts)))
    document.add_paragraph()
    document.add_paragraph(texts["closing"])
    sign = document.add_paragraph()
    run = sign.add_run(journal["signature"])
    run.bold, run.font.color.rgb = True, blue
    sign.add_run("\n")
    hyperlink(sign, journal["website"], journal["website"], blue)

    clean_properties(document, journal, title, metadata)
    (folder / "reports").mkdir(exist_ok=True)
    target = folder / "reports" / file_name(journal["short_name"], metadata.get("authors", ""), number, now)
    document.save(target)
    return target


# --- the parts of the page -----------------------------------------------------------------------------------------------

def styles(document: Document, blue: RGBColor, blue_hex: str) -> None:
    """Calibri throughout; Heading 1 as a blue band with white text, Heading 2 in blue: Word's own heading styles."""
    section = document.sections[0]
    section.left_margin = section.right_margin = Cm(1.9)
    section.top_margin, section.bottom_margin = Cm(1.5), Cm(1.5)
    section.header_distance = section.footer_distance = Cm(0.6)
    normal = document.styles["Normal"]
    normal.font.name, normal.font.size = "Calibri", Pt(10.5)
    normal.paragraph_format.space_after = Pt(5)
    for name, size, before, after in (("Title", 22, 0, 2), ("Subtitle", 12.5, 0, 8), ("Heading 1", 13, 16, 6),
                                      ("Heading 2", 11.5, 10, 2)):
        style = document.styles[name]
        style.font.name, style.font.size, style.font.bold = "Calibri", Pt(size), name != "Subtitle"
        style.font.color.rgb = blue
        style.paragraph_format.space_before, style.paragraph_format.space_after = Pt(before), Pt(after)
        fonts = style.element.get_or_add_rPr().find(qn("w:rFonts"))
        if fonts is not None:
            for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
                fonts.attrib.pop(qn(attr), None)
    document.styles["Subtitle"].font.color.rgb = GREY
    document.styles["Subtitle"].font.italic = False
    heading = document.styles["Heading 1"]
    heading.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    properties = heading.element.get_or_add_pPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:val"), "clear")
    shading.set(qn("w:fill"), blue_hex)
    borders = OxmlElement("w:pBdr")
    for side in ("top", "left", "bottom", "right"):  # same colour as the band: it works as padding
        border = OxmlElement(f"w:{side}")
        border.set(qn("w:val"), "single")
        border.set(qn("w:sz"), "4")
        border.set(qn("w:space"), "4")
        border.set(qn("w:color"), blue_hex)
        borders.append(border)
    properties.append(borders)
    properties.append(shading)
    title = document.styles["Title"]
    title_borders = title.element.get_or_add_pPr().find(qn("w:pBdr"))
    if title_borders is not None:  # Word's Title has a rule under it; ours is in the journal's gold
        for border in title_borders:
            border.set(qn("w:color"), load_brand()["gold"].lstrip("#"))


def page_frame(document: Document, title: str, journal: dict, blue: RGBColor) -> None:
    """Page header: the logo left, the report's name right. Footer: one line, with the page number."""
    section = document.sections[0]
    header = section.header
    header.paragraphs[0].text = ""
    strip = header.add_table(rows=1, cols=2, width=Cm(17.2))
    strip.autofit = False
    left, right = strip.rows[0].cells
    left.paragraphs[0].add_run().add_picture(str(settings.BASE_DIR / "brand" / "logo-ejdh.png"), width=Cm(5))
    paragraph = right.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run(title)
    run.font.size, run.font.color.rgb, run.bold = Pt(8.5), blue, True
    widths(strip, (8.6, 8.6))
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    small(footer.add_run(f"{journal['name']} · "), 7.5)
    hyperlink(footer, journal["website"], journal["website"].replace("https://", ""), GREY, size=7.5)
    small(footer.add_run(f" · checked with the EJDH Review App v{settings.APP_VERSION} · page "), 7.5)
    page_number(footer)


def facts_table(document: Document, facts: list[tuple[str, str]]) -> None:
    table = document.add_table(rows=0, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    for label, value in facts:
        cells = table.add_row().cells
        run = cells[0].paragraphs[0].add_run(label.upper())
        run.font.size, run.font.color.rgb, run.bold = Pt(7.5), GREY, True
        cells[1].paragraphs[0].add_run(value).font.size = Pt(10)
        for cell in cells:
            cell.paragraphs[0].paragraph_format.space_after = Pt(0)
    widths(table, (3.4, 13.8))
    document.add_paragraph().paragraph_format.space_after = Pt(2)


def banner(document: Document, headline: str, detail: str, ink: RGBColor, fill: str) -> None:
    """The verdict in one coloured box, the first thing the author(s) read."""
    table = document.add_table(rows=1, cols=1)
    cell = table.rows[0].cells[0]
    shade(cell, fill)
    run = cell.paragraphs[0].add_run(headline)
    run.bold, run.font.size, run.font.color.rgb = True, Pt(13), ink
    cell.paragraphs[0].paragraph_format.space_before = Pt(4)
    second = cell.add_paragraph()
    second.add_run(detail).font.size = Pt(10)
    second.paragraph_format.space_after = Pt(4)
    widths(table, (17.2,))
    document.add_paragraph().paragraph_format.space_after = Pt(0)


def glance_table(document: Document, areas: list[dict], blue: RGBColor, gold: RGBColor) -> None:
    """One row per area, coloured like the Checks panel of the app."""
    table = document.add_table(rows=1, cols=3)
    table.style = "Table Grid"
    header_row(table, ("Area", "Result", "Reminders"), blue)
    for area in areas:
        cells = table.add_row().cells
        cells[0].paragraphs[0].add_run(area["name"]).font.size = Pt(10)
        if area["points"]:
            shade(cells[1], POINT_SOFT)
            run = cells[1].paragraphs[0].add_run(f"{plural(area['points'], 'point')} to address")
            run.bold, run.font.color.rgb = True, POINT
        else:
            shade(cells[1], BLUE_SOFT)
            run = cells[1].paragraphs[0].add_run("✓  All in order")
            run.font.color.rgb = blue
        run.font.size = Pt(10)
        if area["reminders"]:
            shade(cells[2], GOLD_SOFT)
            reminder = cells[2].paragraphs[0].add_run(str(area["reminders"]))
            reminder.font.color.rgb, reminder.bold = gold, True
        else:
            reminder = cells[2].paragraphs[0].add_run("–")
            reminder.font.color.rgb = GREY
        reminder.font.size = Pt(10)
        for cell in cells:
            cell.paragraphs[0].paragraph_format.space_after = Pt(1)
    widths(table, (8.2, 6, 3))


def status_table(document: Document, rows: list[tuple[str, str]], blue: RGBColor) -> None:
    table = document.add_table(rows=1, cols=2)
    table.style = "Table Grid"
    header_row(table, ("Point from the previous check", "Status"), blue)
    for text, status in rows:
        cells = table.add_row().cells
        with_links(cells[0].paragraphs[0], text, size=9.5)
        shade(cells[1], BLUE_SOFT if status == "resolved" else POINT_SOFT)
        run = cells[1].paragraphs[0].add_run("✓ resolved" if status == "resolved" else "still open")
        run.font.size, run.bold = Pt(9.5), True
        run.font.color.rgb = blue if status == "resolved" else POINT
    widths(table, (13.7, 3.5))


def findings(document: Document, item: dict, kind: str, gold: RGBColor) -> None:
    """One point: a bullet; a group of the same kind: a sentence and a list, or a table for suggestions (a → b)."""
    if "items" not in item:
        paragraph = document.add_paragraph(style="List Bullet")
        if kind == "reminders":
            tag(paragraph.add_run(" Reminder "), GOLD_SOFT, gold)
            paragraph.add_run(" ")
        with_links(paragraph, item["text"])
        return
    lead = document.add_paragraph(style="List Bullet")
    if kind == "reminders":
        tag(lead.add_run(" Reminder "), GOLD_SOFT, gold)
        lead.add_run(" ")
    lead.add_run(f"{item['group']} ({len(item['items'])}):")
    if all(" → " in s for s in item["items"]):
        table = document.add_table(rows=1, cols=2)
        table.style = "Table Grid"
        header_row(table, ("In the manuscript", "Suggested"), GREY)
        for s in item["items"]:
            before, after = s.split(" → ", 1)
            cells = table.add_row().cells
            cells[0].paragraphs[0].add_run(before.strip("“”")).font.size = Pt(9.5)
            run = cells[1].paragraphs[0].add_run(after.strip("“”"))
            run.font.size, run.bold = Pt(9.5), True
        widths(table, (8.4, 8.4))
        document.add_paragraph().paragraph_format.space_after = Pt(0)
        return
    for s in item["items"]:
        paragraph = document.add_paragraph(style="List Bullet 2")
        with_links(paragraph, s, size=10)


def grouped(items: list[dict]) -> list[dict]:
    """Findings of one kind become one point with a list, not the same sentence repeated."""
    out, groups = [], {}
    for item in items:
        if item.get("group") and item.get("short"):
            groups.setdefault(item["group"], []).append(item)
        else:
            out.append(item)
    for group, members in groups.items():
        out.append(members[0] if len(members) == 1 else {"group": group, "items": [m["short"] for m in members]})
    return out


# --- small helpers --------------------------------------------------------------------------------------------------------

def header_row(table, labels: tuple, ink: RGBColor) -> None:
    for cell, label in zip(table.rows[0].cells, labels):
        shade(cell, BLUE_SOFT)
        run = cell.paragraphs[0].add_run(label.upper())
        run.font.size, run.font.color.rgb, run.bold = Pt(7.5), ink, True
        cell.paragraphs[0].paragraph_format.space_after = Pt(1)


def widths(table, centimetres: tuple) -> None:
    """Fixed column widths, set on the grid as well as the cells, so Word and LibreOffice agree."""
    table.autofit = False
    for column, width in zip(table._tbl.tblGrid.findall(qn("w:gridCol")), centimetres):
        column.set(qn("w:w"), str(int(width * 567)))
    for row in table.rows:
        for cell, width in zip(row.cells, centimetres):
            cell.width = Cm(width)


def with_links(paragraph, text: str, size: float | None = None) -> None:
    """A text whose web addresses are real, clickable links."""
    last = 0
    for match in URL.finditer(text):
        run = paragraph.add_run(text[last:match.start()])
        if size:
            run.font.size = Pt(size)
        hyperlink(paragraph, match.group(0), match.group(0), RGBColor(0x0E, 0x49, 0x6B), size=size)
        last = match.end()
    run = paragraph.add_run(text[last:])
    if size:
        run.font.size = Pt(size)


def hyperlink(paragraph, url: str, text: str, ink: RGBColor, size: float | None = None) -> None:
    part = paragraph.part
    rel = part.relate_to(url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), rel)
    run = OxmlElement("w:r")
    properties = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), str(ink))
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    properties.append(color)
    properties.append(underline)
    if size:
        size_el = OxmlElement("w:sz")
        size_el.set(qn("w:val"), str(int(size * 2)))
        properties.append(size_el)
    run.append(properties)
    text_el = OxmlElement("w:t")
    text_el.text = text
    text_el.set(qn("xml:space"), "preserve")
    run.append(text_el)
    link.append(run)
    paragraph._p.append(link)


def tag(run, fill: str, ink: RGBColor) -> None:
    """A small coloured label, like the tags in the app."""
    run.font.size, run.font.color.rgb, run.bold = Pt(8), ink, True
    shading = OxmlElement("w:shd")
    shading.set(qn("w:val"), "clear")
    shading.set(qn("w:fill"), fill)
    run._r.get_or_add_rPr().append(shading)


def shade(cell, fill: str) -> None:
    shading = OxmlElement("w:shd")
    shading.set(qn("w:val"), "clear")
    shading.set(qn("w:fill"), fill)
    cell._tc.get_or_add_tcPr().append(shading)


def page_number(paragraph) -> None:
    run = paragraph.add_run()
    for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
        if kind:
            element = OxmlElement("w:fldChar")
            element.set(qn("w:fldCharType"), kind)
        else:
            element = OxmlElement("w:instrText")
            element.set(qn("xml:space"), "preserve")
            element.text = text
        run._r.append(element)
    small(run, 7.5)


def small(run, size: float = 8) -> None:
    run.font.size, run.font.color.rgb = Pt(size), GREY


def clean_properties(document: Document, journal: dict, title: str, metadata: dict) -> None:
    """The file says it comes from the editorial team, and nothing else."""
    properties = document.core_properties
    properties.author = properties.last_modified_by = journal["signature"]
    properties.title = f"{title}: {metadata.get('title') or ''}"[:250]
    properties.subject = properties.keywords = properties.comments = properties.category = ""
    properties.revision = 1


def plural(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


def colour(hex_code: str) -> RGBColor:
    return RGBColor.from_string(hex_code.lstrip("#").upper())


def file_name(journal: str, authors: str, number: int, now: datetime) -> str:
    """"EJDH - Doe et al. - version 1 - 2026-12-04 10.36.docx"; the authors as noted in the details, when noted.

    Characters Windows does not allow in a file name go, and so do repeated dots (the Open button refuses "..").
    """
    authors = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", authors)
    authors = re.sub(r"\.{2,}", ".", " ".join(authors.split()))[:60].strip()
    return " - ".join(part for part in (journal, authors, f"version {number}", f"{now:%Y-%m-%d %H.%M}") if part) + ".docx"


def criteria_link(texts: dict) -> str:
    """", published in full at <the criteria in the repository>," while review.toml links to it; else nothing."""
    if not texts.get("link_to_criteria", True):
        return ""
    return f", published in full at {settings.REPOSITORY_URL}/blob/HEAD/docs/criteria.md,"
