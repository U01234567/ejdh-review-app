"""A small manuscript built with python-docx, with one deliberate problem per check, so every check is proven on a file."""

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.text import WD_COLOR_INDEX
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt

REFERENCES = [
    "Adler, W. C. (2015). Conducting semi-structured interviews. Handbook of Program Studies, 492–505. https://doi.org/10.1234/handbook.ch19",
    "Brandt, V., & Clay, V. (2006). Using thematic analysis in health. Qualitative Health Studies, 3(2), 77–101. doi:10.5555/qhs.2006.063",
    "Jones, M., Morris, J., & Dekker, F. (2018). Mobile health for daily care. Care Studies, 4(2), 25.",
    "Smith, B., & McLeod, K. R. (2018). Developing rigor in interview research. International Review of Health Studies, 11(1), 101–121. 10.5555/rhs.2017.1317357",
    "Statistics Agency. (2017). Active adults survey. https://research.example.org/statistics-agency",
]


def heading(document, text, level):
    return document.add_paragraph(text, style=f"Heading {level}")


def manuscript_docx(folder: Path, name: str = "manuscript.docx") -> Path:
    """Title, abstract, keywords, four sections, references, callouts, captions, two tables and a picture."""
    document = Document()
    document.styles["Normal"].font.name = "Times New Roman"
    document.styles["Normal"].font.size = Pt(12)
    document.add_paragraph("A feasibility trial of a mobile health application in adults").runs[0].bold = True
    heading(document, "Abstract", 1)
    document.add_paragraph("This study assessed the feasibility of an app. Colour and behaviour were measured.")
    document.add_paragraph("Keywords: Ageing; Exercise; Feasibility; mHealth")
    heading(document, "Introduction", 1)
    p = document.add_paragraph("Among older adults, physical activity is often low (Adler, 2015; Jones et al., 2018). "
                               "Brandt and Clay (2006) describe thematic analysis. Color was also used, and the the trial "
                               "was approved by XXX. A Mhealth app was tested; the mHealth app worked (Unknown, 2001).")
    run = p.add_run(" This sentence is in another font.")
    run.font.name = "Times"
    run.font.size = Pt(12)
    heading(document, "Methods", 1)
    heading(document, "Study design and procedure", 2)
    document.add_paragraph("Participants were randomised (M = 3.456, SD = 1.2) and the result was p = 0.05, p = .0001 and p = .003. "
                           "See Table 1 and Figure 1. Data are at https://osf.io/abcde/?view_only=12345.")
    document.add_paragraph("[Table 1 here]").runs[0].font.highlight_color = WD_COLOR_INDEX.YELLOW
    document.add_paragraph("[Figure 1 here]")
    heading(document, "Results", 1)
    document.add_paragraph("Nothing changed, as Table 3 shows. Error! Reference source not found.")
    heading(document, "Discussion", 1)
    document.add_paragraph("We discuss the behaviour seen in the laboratory (see Smith & McLeod, 2018).")
    add_link(document.add_paragraph("The scale (QL-12) (Smith & McLeod, 2018) is described at "),
             "https://www.example.org/scale", "https://www.example.org/other?utm_source=chatgpt.com")
    heading(document, "References", 1)
    for entry in REFERENCES:
        document.add_paragraph(entry)
    heading(document, "Figure captions", 1)
    document.add_paragraph("Figure 1. A picture.")
    heading(document, "Table captions", 1)
    document.add_paragraph("Table 1. A table.")
    document.add_paragraph("Table 2. Another table, never mentioned.")
    table = document.add_table(rows=2, cols=2)
    table.style = "Table Grid"
    table.cell(0, 0).text, table.cell(0, 1).text, table.cell(1, 0).text, table.cell(1, 1).text = "Mean", "p", "3.45", ".123"
    second = document.add_table(rows=1, cols=2)
    second.cell(0, 0).text = "plain"
    picture = document.add_paragraph()
    add_tiny_png(picture, folder)
    add_tracked_insertion(document)
    file = folder / name
    document.save(file)
    return file


def title_page_docx(folder: Path, name: str = "title-page.docx", orcid: str = "0000-0002-1825-0097") -> Path:
    document = Document()
    document.add_paragraph("A feasibility trial of a mobile health application in adults").runs[0].bold = True
    line = document.add_paragraph()
    line.add_run("Jane A. Doe")
    line.add_run("1,2,3").font.superscript = True
    line.add_run(", John Smith")
    line.add_run("2").font.superscript = True
    document.add_paragraph("1 Department of Psychology, University of Somewhere, Netherlands")
    document.add_paragraph("2 School of Health, Another University, Belgium")
    document.add_paragraph("3 Institute of Things, Third University, Germany")
    document.add_paragraph("Corresponding author: Jane A. Doe, jane.doe@example.org")
    document.add_paragraph("ORCID").runs[0].bold = True
    document.add_paragraph(f"Jane A. Doe – https://orcid.org/{orcid}")
    document.add_paragraph("Author contributions").runs[0].bold = True
    document.add_paragraph("Jane A. Doe: Conceptualization, Methodology, Writing – original draft. John Smith: Supervision.")
    document.add_paragraph("Conflict of interest").runs[0].bold = True
    document.add_paragraph("The authors declare no conflict of interest.")
    document.add_paragraph("Funding").runs[0].bold = True
    document.add_paragraph("Grant 12345 from [REDACTED].")
    document.add_paragraph("Ethical approval").runs[0].bold = True
    document.add_paragraph("Approved by Name of Ethics Board, number 2024-01.")
    file = folder / name
    document.save(file)
    return file


def add_link(paragraph, text: str, target: str) -> None:
    """A hyperlink the way Word records it: the text in the document, the address in the relationships."""
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), paragraph.part.relate_to(target, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
                                                   is_external=True))
    run = OxmlElement("w:r")
    shown = OxmlElement("w:t")
    shown.text = text
    run.append(shown)
    link.append(run)
    paragraph._p.append(link)


def add_tiny_png(paragraph, folder: Path) -> None:
    """A 2 × 2 pixel PNG, so the file has a picture that is far too small."""
    import base64
    data = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAYAAABytg0kAAAAD0lEQVR42mNk+M9QzwAEAAcGAgAC4D0lAAAAAElFTkSuQmCC")
    png = folder / "tiny.png"
    png.write_bytes(data)
    paragraph.add_run().add_picture(str(png))


def add_tracked_insertion(document) -> None:
    """One tracked insertion, the way Word records it."""
    paragraph = document.add_paragraph()
    ins = OxmlElement("w:ins")
    ins.set(qn("w:id"), "1")
    ins.set(qn("w:author"), "Author")
    run = OxmlElement("w:r")
    text = OxmlElement("w:t")
    text.text = "inserted text"
    run.append(text)
    ins.append(run)
    paragraph._p.append(ins)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT


# --- a Turnitin report, written by hand as a PDF with the layout of the real thing (never a real report) ---------------

TURNITIN_COLOURS = {"not cited or quoted": (0.86, 0.2, 0.2), "missing quotations": (0.9, 0.6, 0.1),
                    "missing citation": (0.5, 0.3, 0.8), "cited and quoted": (0.2, 0.6, 0.3)}
TURNITIN_LABELS = {"not cited or quoted": "Not Cited or Quoted", "missing quotations": "Missing Quotations",
                   "missing citation": "Missing Citation", "cited and quoted": "Cited and Quoted"}


def turnitin_pdf(folder: Path, lines: list, filtered: tuple = ("Bibliography", "Quoted Text"),
                 name: str = "turnitin.pdf") -> Path:
    """A four-page Turnitin-like report: cover, overview with legend, sources, and one page of the manuscript.

    lines: [(source number or None, [(text, kind or None), ...])], one per printed line of the manuscript page; a
    segment with a kind gets a highlight in that kind's colour, a number is printed in the margin of its line.
    """
    from pdfminer.fontmetrics import FONT_METRICS
    widths = FONT_METRICS["Helvetica"][1]

    def text(x, y, words, size=10):
        escaped = words.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        return f"BT /F1 {size} Tf {x} {y} Td ({escaped}) Tj ET\n"

    def box(x, y, width, height, colour):
        return f"{colour[0]} {colour[1]} {colour[2]} rg {x:.2f} {y:.2f} {width:.2f} {height:.2f} re f 0 0 0 rg\n"

    def footer(number, kind):
        return text(72, 30, f"Page {number} of 4 - Integrity {kind}", 8) + text(300, 30, "Submission ID trn:oid:::1:1", 8)

    cover = text(72, 700, "File Name") + text(72, 686, "manuscript.docx")
    overview = text(72, 720, "10% Overall Similarity") + text(72, 690, "Filtered from the Report")
    for i, item in enumerate(filtered):
        overview += text(72, 676 - 14 * i, item)
    overview += text(72, 600, "Match Groups")
    for i, (kind, label) in enumerate(TURNITIN_LABELS.items()):
        y = 580 - 20 * i
        overview += box(72, y - 1, 8, 8, TURNITIN_COLOURS[kind]) + text(90, y, f"{i + 1} {label} {i + 1}%")
    sources = (text(72, 700, "1 Internet") + text(72, 686, "www.example.org <1%")
               + text(72, 660, "2 Publication") + text(72, 646, "Smith and Jones 2020 <1%"))
    manuscript = ""
    for row, (label, segments) in enumerate(lines):
        y, x = 740 - 14 * row, 72.0
        if label:
            manuscript += text(20, y, str(label))
        for words, kind in segments:
            width = sum(widths.get(ch, 500) for ch in words) * 10 / 1000
            if kind:
                manuscript += box(x, y - 3, width, 13, TURNITIN_COLOURS[kind])
            manuscript += text(f"{x:.2f}", y, words)
            x += width
    streams = [cover + footer(1, "Cover"), overview + footer(2, "Overview"), sources + footer(3, "Overview"),
               manuscript + footer(4, "Submission")]
    objects = ["<< /Type /Catalog /Pages 2 0 R >>",
               f"<< /Type /Pages /Kids [{' '.join(f'{4 + 2 * i} 0 R' for i in range(4))}] /Count 4 >>",
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    for i, stream in enumerate(streams):
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> "
                       f"/Contents {5 + 2 * i} 0 R >>")
        objects.append(f"<< /Length {len(stream.encode('latin-1'))} >>\nstream\n{stream}endstream")
    out, offsets = "%PDF-1.4\n", []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out.encode("latin-1")))
        out += f"{number} 0 obj\n{body}\nendobj\n"
    start = len(out.encode("latin-1"))
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n" + "".join(f"{o:010d} 00000 n \n" for o in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n"
    file = folder / name
    file.write_bytes(out.encode("latin-1"))
    return file


TURNITIN_LINES = [  # passages of manuscript_docx, as Turnitin would print and mark them
    (1, [("Among older adults, physical activity is often low", "not cited or quoted"),
         (" (Adler, 2015; Jones et al., 2018).", None)]),
    (2, [("Participants were randomised (M = 3.456, SD = 1.2) and the result", "missing quotations")]),
    (None, [("was p = 0.05, p = .0001 and p = .003.", "missing quotations"), (" See Table 1.", None)]),
    (1, [("Brandt and Clay (2006) describe thematic analysis.", "cited and quoted")]),
    (2, [("A sentence that is not in the manuscript at all, copied", "missing citation"),
         (" from a source.", None)]),
]


# --- two other shapes manuscripts come in (invented): the title page inside the manuscript ---------------------------

def inline_title_page_docx(folder: Path, name: str = "inline.docx") -> Path:
    """The title page in the manuscript, every heading a Heading 2, a statement answered "NA" in capitals,
    "Keywords:" after the abstract, and a first paragraph of main text without a heading."""
    document = Document()
    document.add_paragraph("Wearable sensors and sleep in older adults: a short commentary").runs[0].bold = True
    document.add_paragraph("Jane A. Doe*")
    document.add_paragraph("Department of Health, University of Somewhere, Netherlands")
    document.add_paragraph("* Corresponding author")
    document.add_paragraph("Email: jane.doe@example.org")
    for heading_text, text in (("Author Contributions", "JD: Conceptualization, Writing – review & editing"),
                               ("Conflicts of Interest", "There are no competing interests."),
                               ("Declaration of AI use", "The author wrote this without AI tools."),
                               ("Funding Statement", "This commentary had no funding."),
                               ("Ethical Approval", "NA"), ("Abstract", "Sleep changes with age. This commentary asks what wearables add.")):
        heading(document, heading_text, 2)
        document.add_paragraph(text)
    document.add_paragraph("Keywords: sleep, wearables, ageing, sensors")
    document.add_paragraph("Word count: 800")
    document.add_paragraph("Sleep changes with age, and wearables promise to measure it at home.")
    for heading_text in ("What Wearables Can Measure", "What Comes Next"):
        heading(document, heading_text, 2)
        document.add_paragraph("Some text about it, long enough to be a paragraph of the main text.")
    heading(document, "References", 2)
    document.add_paragraph("Doe, J. A. (2024). A study of sleep. Journal of Sleep, 1(1), 1–10.")
    file = folder / name
    document.save(file)
    return file


def label_statements_docx(folder: Path, name: str = "labels.docx") -> Path:
    """Bold lines as headings, and every statement on one line: "Funding statement: …"."""
    document = Document()
    document.add_paragraph("Bicycle helmets and city cycling: a position paper").runs[0].bold = True
    document.add_paragraph("Jane A. Doe 1")
    document.add_paragraph("1 Department of Health, University of Somewhere, Netherlands")
    for line in ("Author contributions: JD did the conceptualization and the writing – review & editing.",
                 "Disclosure about AI use: The author wrote this without AI tools.",
                 "Statement on conflicts of interest: There are no competing interests.",
                 "Funding: This paper had no funding.",
                 "Ethics statement: No people or animals took part."):
        document.add_paragraph(line)
    for heading_text, text in (("Abstract", "Helmets protect cyclists, but rules about them differ by city."),
                               ("Keywords", "Cycling, Helmets, Road safety"),
                               ("Introduction", "More people cycle in cities than ten years ago."),
                               ("Helmet Rules", "Some cities require helmets, others advise them."), ("Conclusion", "Advise, do not require."),
                               ("References", "Doe, J. A. (2024). A study of cycling. Journal of Streets, 1(1), 1–10.")):
        document.add_paragraph(heading_text).runs[0].bold = True
        document.add_paragraph(text)
    file = folder / name
    document.save(file)
    return file


# --- the typesetter's proof (step 7), invented: a short manuscript and a typeset PDF of it with known slips -------

def proof_docx(folder: Path, name: str = "final.docx") -> Path:
    """The final Word file: title, abstract, keywords, three paragraphs with italics, a link, a superscript and
    quotation marks, a figure placeholder and one reference."""
    document = Document()
    document.add_paragraph("Step counters at the office: a pilot study").runs[0].bold = True
    heading(document, "Abstract", 2)
    document.add_paragraph("We tested wearable step counters (WSCs) with office workers for four weeks.")
    document.add_paragraph("Keywords: walking; offices")
    heading(document, "Introduction", 1)
    p = document.add_paragraph("Sitting is common at work, as the ")
    p.add_run("Office Health Survey").italic = True
    p.add_run(" shows (Doe, 2020). More is at ")
    add_link(p, "the survey site", "https://www.example.org/survey")
    p.add_run(".")
    document.add_paragraph("This sentence is left out of the proof. The next one stays in.")
    p = document.add_paragraph("Self-report was used in earlier work, and R")
    p.add_run("2").font.superscript = True
    p.add_run(" was high.")
    document.add_paragraph("They called it “the gap” in practice.")
    document.add_paragraph("[Figure 1 here]")
    heading(document, "References", 1)
    p = document.add_paragraph("Doe, J. (2020). Office health. ")
    p.add_run("Journal of Work, 1").italic = True
    p.add_run("(2), 3–4. https://doi.org/10.5555/work.2020.1")
    file = folder / name
    document.save(file)
    return file


PROOF_PAGES = [  # proof_docx as a typesetter might set it, with six slips: a space in "WSCs", a sentence left out,
    [            # "earlier work" run together, the superscript lost, the link lost, and a quotation closed with "
        (770, [("Step counters at the office", "r")]),
        (740, [("Journal of Testing 2027 DOI: 10.1234/jt.2027.001", "r")]),
        (700, [("Step counters at the office: a pilot study", "b")]),
        (680, [("Abstract", "b")]),
        (666, [("We tested wearable step counters (WS Cs) with office workers for four weeks.", "r")]),
        (652, [("Keywords", "b"), (" walking; offices", "r")]),
        (630, [("Introduction", "b")]),
        (616, [("Sitting is common at work, as the ", "r"), ("Office Health Survey", "i"), (" shows (Doe,", "r")]),
        (602, [("2020). More is at the survey site.", "r")]),
        (588, [("The next one stays in. Self-", "r")]),
        (574, [("report was used in earlierwork, and R2 was high.", "r")]),
        (30, [("1", "r")]),
    ],
    [
        (770, [("Step counters at the office", "r")]),
        (740, [("They called it “the gap\" in practice.", "r")]),
        (720, [("References", "b")]),
        (706, [("Doe, J. (2020). Office health. ", "r"), ("Journal of Work, 1", "i"), ("(2), 3–4.", "r")]),
        (692, [("https://doi.org/10.5555/work.2020.1", "r")]),
        (30, [("2", "r")]),
    ],
]
PROOF_LINKS = [(2, (72, 690, 250, 700), "https://doi.org/10.5555/work.2020.1")]


def escape(text: str) -> str:
    """Text as a PDF string between brackets: backslashes and brackets escaped."""
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def proof_pdf(folder: Path, pages: list = PROOF_PAGES, links: list = PROOF_LINKS, name: str = "proof.pdf",
              landscape: bool = False) -> Path:
    """A typeset-like PDF: per page, lines as (height, [(text, "r" regular, "i" italic, "b" bold or "s" superscript)],
    optionally where the line starts),
    in Helvetica with Windows encoding (for the curly quotes and the dash); links as (page, rectangle, address).
    Landscape: a portrait page turned a quarter (/Rotate 90), the text set across it, heights as the reader sees them."""
    from pdfminer.fontmetrics import FONT_METRICS
    fonts = {"r": ("F1", "Helvetica"), "i": ("F2", "Helvetica-Oblique"), "b": ("F3", "Helvetica-Bold"), "s": ("F1", "Helvetica")}
    streams = []
    for lines in pages:
        stream = ""
        for y, segments, *start in lines:
            x = float(start[0]) if start else 72.0  # a third value: where the line starts (a second column)
            for text, kind in segments:
                tag, base = fonts[kind]
                size, rise = (6, 4) if kind == "s" else (10, 0)
                place = f"0 1 -1 0 {612 - y} {x:.2f} Tm" if landscape else f"{x:.2f} {y} Td"
                stream += f"BT /{tag} {size} Tf {rise} Ts {place} ({escape(text)}) Tj ET\n"
                x += sum(FONT_METRICS[base][1].get(ch, 500) for ch in text) * size / 1000
        streams.append(stream.encode("cp1252"))
    count = len(pages)
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
               f"<< /Type /Pages /Kids [{' '.join(f'{6 + 2 * i} 0 R' for i in range(count))}] /Count {count} >>".encode()]
    objects += [f"<< /Type /Font /Subtype /Type1 /BaseFont /{base} /Encoding /WinAnsiEncoding >>".encode()
                for base in ("Helvetica", "Helvetica-Oblique", "Helvetica-Bold")]
    first_link = 6 + 2 * count
    for i, stream in enumerate(streams):
        annots = " ".join(f"{first_link + k} 0 R" for k, link in enumerate(links) if link[0] == i + 1)
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792]{' /Rotate 90' * landscape} /Annots [{annots}] /Resources << /Font << "
                       f"/F1 3 0 R /F2 4 0 R /F3 5 0 R >> >> /Contents {7 + 2 * i} 0 R >>".encode())
        objects.append(f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"endstream")
    objects += [f"<< /Type /Annot /Subtype /Link /Rect [{' '.join(map(str, rect))}] /Border [0 0 0] /A << /S /URI "
                f"/URI ({escape(address)}) >> >>".encode() for _, rect, address in links]
    out, offsets = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    start = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode() + "".join(f"{o:010d} 00000 n \n" for o in offsets).encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()
    file = folder / name
    file.write_bytes(out)
    return file
