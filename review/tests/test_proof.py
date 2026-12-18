"""Step 7: the typesetter's proof against the Word file, on an invented manuscript and an invented PDF of it."""

import copy
import tempfile
from pathlib import Path

from django.test import SimpleTestCase

from review import components, proof
from review.manuscript import Manuscript
from review.tests.fixtures import PROOF_LINKS, PROOF_PAGES, add_link, proof_docx, proof_pdf


class ProofTests(SimpleTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.word = Manuscript(proof_docx(self.folder))

    def compare(self, pdf: Path) -> dict:
        return proof.compare(self.word, None, components.find(self.word, None), pdf)

    def test_every_slip_of_the_typesetter_is_found_and_nothing_else(self):
        result = self.compare(proof_pdf(self.folder))
        live = [f["text"] for f in result["findings"] if not f.get("auto_dismiss")]
        self.assertEqual(live, [
            "Insert “This sentence is left out of the proof.” (as in Word), after “…). More is at the survey site.”",
            "Close up: “counters (WS Cs) with” should read “counters (WSCs) with” (as in Word)",
            "Insert a space: “in earlierwork, and” should read “in earlier work, and” (as in Word)",
            "Set as superscript, as in Word: “2”",
            "Make “the survey site” a link to https://www.example.org/survey, as in Word",
            "Quotation marks: opened with “ and closed with \"; use the same kind"])
        # the running heads, page numbers and the hyphen of "Self-" at a line end are no findings; what the journal
        # adds on the first page, the template's placeholder and the dropped colon after a label are expected
        expected = [f["text"] for f in result["findings"] if f.get("auto_dismiss")]
        self.assertEqual(expected, ["Delete “Journal of Testing 2027 DOI: 10.1234/jt.2027.001” (not in Word)",
                                    "Replace “Keywords” with “Keywords:” (as in Word)",
                                    "Insert “[Figure 1 here]” (as in Word), after “…lled it “the gap” in practice.”"])
        space = next(f for f in result["findings"] if f["text"].startswith("Close up"))
        self.assertEqual((space["group"], space["page"], len(space["boxes"])), ("Abstract", 1, 1))
        self.assertEqual(result["dois"], ["10.1234/jt.2027.001"])  # on the first page and not in Word: the article's

    def test_a_proof_without_slips_gives_nothing_to_do(self):
        pages = copy.deepcopy(PROOF_PAGES)
        pages[0][4] = (666, [("We tested wearable step counters (WSCs) with office workers for four weeks.", "r")])
        pages[0][9] = (588, [("This sentence is left out of the proof. The next one stays in. Self-", "r")])
        pages[0][10] = (574, [("report was used in earlier work, and R", "r"), ("2", "s"), (" was high.", "r")])
        pages[1][1] = (740, [("They called it “the gap” in practice.", "r")])
        links = PROOF_LINKS + [(1, (250, 600, 330, 612), "https://www.example.org/survey")]
        result = self.compare(proof_pdf(self.folder, pages, links, "clean.pdf"))
        self.assertEqual([f["text"] for f in result["findings"] if not f.get("auto_dismiss")], [])

    def test_what_the_typesetter_may_do_is_no_finding_and_capitals_in_the_text_are(self):
        pages = copy.deepcopy(PROOF_PAGES)
        pages[0][4] = (666, [("We tested wearable step counters (WSCs) with office workers for four weeks.", "r")])
        pages[0][6] = (630, [("INTRODUCTION", "b")])  # capitals in a heading: the journal's design
        pages[0][9] = (588, [("This sentence is left out of the proof. The next one stays in. Self-", "r")])
        pages[0][10] = (574, [("report was used in ear-", "r")])  # a hyphen the typesetter adds at a line end
        pages[0].insert(11, (560, [("lier work, and R", "r"), ("2", "s"), (" was high.", "r")]))
        pages[1][1] = (740, [("They called it “the gap” in Practice.", "r")])  # capitals in the text: a slip
        links = PROOF_LINKS + [(1, (250, 600, 330, 612), "https://www.example.org/survey")]
        result = self.compare(proof_pdf(self.folder, pages, links, "house-style.pdf"))
        self.assertEqual([f["text"] for f in result["findings"] if not f.get("auto_dismiss")],
                         ["Capitals and small letters as in Word: “practice.”"])

    def test_italic_from_a_style_in_word_counts(self):
        from docx import Document
        document = Document()
        document.add_paragraph("A title for the test")
        document.add_paragraph("Introduction", style="Heading 1")
        document.add_paragraph("Quoted words stand here.", style="Quote")  # italic through the paragraph style
        document.save(self.folder / "styled.docx")
        word = Manuscript(self.folder / "styled.docx")
        pdf = proof_pdf(self.folder, [[(720, [("A title for the test", "b")]), (700, [("Introduction", "b")]),
                                       (680, [("Quoted words stand here.", "i")])]], [], "s.pdf")
        result = proof.compare(word, None, components.find(word, None), pdf)
        self.assertEqual([f["text"] for f in result["findings"] if not f.get("auto_dismiss")], [])

    def test_the_journal_details_links_and_pages_of_the_proof_itself(self):
        pages = copy.deepcopy(PROOF_PAGES)
        pages[0][1] = (740, [("Journal of Testing 2027 DOI: 10.1234/jt.2026.2041", "r")])  # the year before: fine
        found = [f["text"] for f in self.compare(proof_pdf(self.folder, pages, PROOF_LINKS, "near.pdf"))["findings"]]
        self.assertFalse([text for text in found if text.startswith("The article DOI")])
        pages[0][1] = (740, [("Journal of Testing 2027 DOI: 10.1234/jt.2020.001", "r")])  # a year from another issue
        pages.append([(770, [("Step counters at the office", "r")]), (30, [("3", "r")])])  # a page left empty
        links = PROOF_LINKS + [(1, (72, 738, 300, 750), "https://www.example.org/journal)")]  # a bracket too many
        found = [f["text"] for f in self.compare(proof_pdf(self.folder, pages, links, "details.pdf"))["findings"]
                 if not f.get("auto_dismiss")]
        self.assertIn("The article DOI 10.1234/jt.2020.001 contains 2020, but the journal details give 2027: check that "
                      "this DOI belongs to this article", found)
        self.assertIn("The link target https://www.example.org/journal) ends in “)”: correct the target", found)
        self.assertIn("Page 3 is blank apart from the running head and page number: delete it, unless the page count "
                      "needs it", found)
        for page in pages:  # running heads copied from another article
            page[0] = (770, [("Another article entirely", "r")])
        found = [f["text"] for f in self.compare(proof_pdf(self.folder, pages, links, "heads.pdf"))["findings"]]
        self.assertIn("The running heads hold no word of the title or the authors' names: check that they belong to "
                      "this article (“Another article entirely”)", found)

    def test_the_title_page_as_the_journal_sets_it(self):
        from docx import Document
        document = Document()
        document.add_paragraph("Title", style="Heading 2")  # headings of the template
        document.add_paragraph("A title for the test")
        document.add_paragraph("Authors and Affiliations", style="Heading 2")
        add_link(document.add_paragraph("Jane Doe1 (ORCID iD: "), "https://orcid.org/0000-0002-1825-0097",
                 "https://orcid.org/0000-0002-1825-0097)")  # the link target has a bracket too many, in Word already
        document.paragraphs[-1].add_run(")")
        document.add_paragraph("1Department of Health, University of Somewhere")
        document.add_paragraph("Corresponding Author", style="Heading 2")
        document.add_paragraph("Jane Doe, University of Somewhere. Email: jane.doe@example.org")
        document.add_paragraph("Abstract", style="Heading 1")
        document.add_paragraph("A short abstract of the test.")
        document.add_paragraph("Introduction", style="Heading 1")
        document.add_paragraph("The pre- and post-test scores were compared in both groups of the study.")
        document.save(self.folder / "title.docx")
        word = Manuscript(self.folder / "title.docx")
        pdf_pages = [[
            (720, [("A title for the test", "b")]), (700, [("Jane Doe", "b")]),
            (686, [("Department of Health, University of Somewhere", "r")]), (670, [("Abstract", "b")]),
            (656, [("A short abstract of the test.", "r")]), (642, [("Introduction", "b")]),
            (628, [("The pre-", "r")]), (614, [("and post-test scores were compared in both groups of the study.", "r")]),
            (90, [("Corresponding author: Jane Doe, jane.doe@example.org", "r")])]]
        link = [(1, (72, 698, 120, 710), "https://orcid.org/0000-0002-1825-0097)")]
        pdf = proof_pdf(self.folder, pdf_pages, link, "title.pdf")
        result = proof.compare(word, None, components.find(word, None), pdf)
        # the template's heading, the ORCID iD, the affiliation numbers and the corresponding author's block are the
        # journal's way; the hyphen of "pre- and" at a line end is a slip: it reads as "preand"
        self.assertEqual([f["text"] for f in result["findings"] if not f.get("auto_dismiss")],
                         ["Keep “pre- and” on one line: at a line end “pre-” reads as a word broken by a hyphen",
                          "The link target https://orcid.org/0000-0002-1825-0097) ends in “)”: correct the target "
                          "(Word has it too: ask the author)"])
        pages = [[line for line in pdf_pages[0] if "Department" not in line[1][0][0]]]  # an affiliation left out
        result = proof.compare(word, None, components.find(word, None), proof_pdf(self.folder, pages, [], "title2.pdf"))
        live = [f["text"] for f in result["findings"] if not f.get("auto_dismiss")]
        self.assertTrue(any("1Department of Health" in text for text in live), live)

    def test_marks_on_the_title_page(self):
        word = self.word_file([("A title for the test", None),
                               ("Jane Doe1 (ORCID iD: https://orcid.org/0000-0002-1825-0097), John Roe2", None),
                               ("Jane Doe, University of Somewhere. Email: jane.doe@example.org", None),
                               ("Abstract", "Heading 1"), ("A short abstract of the test.", None)], "marks.docx")
        top = [(740, [("A title for the test", "b")])]
        rest = [(670, [("Abstract", "b")]), (656, [("A short abstract of the test.", "r")]),
                (90, [("Corresponding author: Jane Doe, jane.doe@example.org", "r")])]
        # the ORCID iD left out, the marks kept: the journal's way
        self.assertEqual(self.live(word, [top + [(720, [("Jane Doe1, John Roe2", "r")])] + rest], "m1.pdf"), [])
        # one mark dropped while the page sets raised marks: a slip
        dropped = [(720, [("Jane Doe", "r"), ("1", "s"), (", John Roe", "r")]),
                   (700, [("Jane Doe, University of Somewhere. Email: jane.doe@example.org", "r")])]  # only the mark lost
        live = self.live(word, [top + dropped + rest], "m2.pdf")
        self.assertTrue(len(live) == 1 and live[0].startswith("Replace “Roe” with “Roe2"), live)
        # part of the corresponding author's paragraph left out where the rest is printed: a slip
        partly = [(720, [("Jane Doe1, John Roe2", "r")]), (700, [("Jane Doe, jane.doe@example.org", "r")])]
        self.assertEqual(self.live(word, [top + partly + rest], "m3.pdf"),
                         ["Insert “University of Somewhere. Email:” (as in Word), after “…825-0097), John Roe2 Jane Doe,”"])

    def test_crossref_says_when_the_proofs_doi_belongs_to_another_article(self):
        class Crossref:
            def doi(self, doi):
                return {"status": "found", "title": "An older article of another journal", "year": 2020}
        self.assertEqual(proof.doi_owner(Crossref(), "10.1234/jt.2020.001", "Step counters at the office: a pilot study"),
                         ("The proof's DOI 10.1234/jt.2020.001 already belongs to “An older article of another journal” "
                          "(2020) on Crossref", ""))
        self.assertEqual(proof.doi_owner(Crossref(), "10.1234/jt.2020.001", "An older article of another journal"), ("", ""))

    def word_file(self, paragraphs: list, name: str) -> Manuscript:
        """An invented Word file: (text, style or None); a list of (text, italic) pieces makes runs."""
        from docx import Document
        document = Document()
        for text, style in paragraphs:
            p = document.add_paragraph(style=style)
            for piece, italic in (text if isinstance(text, list) else [(text, False)]):
                p.add_run(piece).italic = italic
        document.save(self.folder / name)
        return Manuscript(self.folder / name)

    def live(self, word: Manuscript, pages: list, name: str, links: list = ()) -> list[str]:
        result = proof.compare(word, None, components.find(word, None), proof_pdf(self.folder, pages, list(links), name))
        return [f["text"] for f in result["findings"] if not f.get("auto_dismiss")]

    def test_two_columns_are_read_column_by_column(self):
        word = self.word_file([("A title for the test", None), ("Methods", "Heading 1"),
                               ("First paragraph of the left column of the page goes on here and then ends on its "
                                "second line of text.", None),
                               ("Second paragraph of the left column of the page also runs over two lines of text "
                                "here.", None),
                               ("Third paragraph stands in the right column of the page and it runs over two lines of "
                                "text too.", None)], "c.docx")
        pages = [[(740, [("A title for the test", "b")]), (720, [("Methods", "b")]),
                  (700, [("First paragraph of the left column of the page", "r")], 60),
                  (688, [("goes on here and then ends on its second line of text.", "r")], 60),
                  (660, [("Second paragraph of the left column of the page", "r")], 60),
                  (648, [("also runs over two lines of text here.", "r")], 60),
                  (700, [("Third paragraph stands in the right column of", "r")], 320),
                  (688, [("the page and it runs over two lines of text too.", "r")], 320)]]
        self.assertEqual(self.live(word, pages, "columns.pdf"), [])
        short = pages[0][:4] + [(700, [("Funding: none.", "r")], 320)]  # a right column of one short line
        word = self.word_file([("A title for the test", None), ("Methods", "Heading 1"),
                               ("First paragraph of the left column of the page goes on here and then ends on its "
                                "second line of text.", None), ("Funding: none.", None)], "c2.docx")
        self.assertEqual(self.live(word, [short], "columns2.pdf"), [])

    def test_a_table_beside_a_column_of_text_is_read_after_it(self):
        from docx import Document
        document = Document()
        document.add_paragraph("A title for the test")
        document.add_paragraph("Results", style="Heading 1")
        document.add_paragraph("First paragraph of the left column of the page goes on here and then ends on its "
                               "second line of text.")
        table = document.add_table(rows=2, cols=2)
        for (r, c), text in zip(((0, 0), (0, 1), (1, 0), (1, 1)), ("Mean steps", "6512", "Mean minutes", "38")):
            table.cell(r, c).text = text
        document.save(self.folder / "beside.docx")
        pages = [[(740, [("A title for the test", "b")]), (720, [("Results", "b")]),
                  (700, [("First paragraph of the left column of the page", "r")], 60),
                  (688, [("goes on here and then ends on its second line of text.", "r")], 60),
                  (700, [("Mean steps", "r")], 320), (700, [("6512", "r")], 450),
                  (686, [("Mean minutes", "r")], 320), (686, [("38", "r")], 450)]]
        self.assertEqual(self.live(Manuscript(self.folder / "beside.docx"), pages, "beside.pdf"), [])

    def test_what_the_journal_may_change_never_hides_a_slip(self):
        word = self.word_file([("A title for the test", None), ("Jane Doe1 and John Roe2", None),
                               ("1University of Somewhere", None), ("2University of Elsewhere", None),
                               ("Abstract", "Heading 1"), ("A short abstract of the test.", None),
                               ("Keywords: walking; offices", None), ("Introduction", "Heading 1"),
                               ("Some text of the introduction.", None), ("Limitations", "Heading 1"),
                               ("Some text about the limitations.", None),
                               ("Figure 1. Steps per day in the ", None),
                               ([("Figure 2. Counts of ", False), ("Homo sapiens", True), (" at the office", False)], None)],
                              "hide.docx")
        pages = [[(740, [("A title for the test", "b")]), (720, [("Jane Doe2 and John Roe1", "r")]),
                  (706, [("1University of Somewhere", "r")]), (692, [("2University of Elsewhere", "r")]),
                  (670, [("Abstract", "b")]), (656, [("A short abstract of the test.", "r")]),
                  (642, [("Keywords: walking, offices", "r")]), (620, [("Introduction", "b")]),
                  (606, [("Some text of the introduction.", "r")]), (584, [("Some text about the limitations.", "r")]),
                  (560, [("Figure 1. Steps per day in the", "i")]), (546, [("Figure 2. Counts of Homo sapiens at the office", "r")])]]
        self.assertEqual(self.live(word, pages, "hide.pdf"), [
            "Replace “Doe2” with “Doe1” (as in Word)", "Replace “Roe1” with “Roe2” (as in Word)",  # numbers swapped
            "Replace “walking,” with “walking;” (as in Word)",                      # after the label, not in it
            "Insert “Limitations” (as in Word), after “…Some text of the introduction.”",  # a heading left out
            "Set in italic, as in Word: “Homo sapiens”"])                           # a word inside a caption

    def test_minus_signs_pictures_footnote_numbers_and_moved_captions(self):
        from review.tests.fixtures import add_tiny_png
        from docx import Document
        document = Document()
        document.add_paragraph("A title for the test")
        document.add_paragraph("Results", style="Heading 1")
        document.add_paragraph("The change was −0.5 points, as Figure 1 shows.")
        add_tiny_png(document.add_paragraph(), self.folder)
        document.add_paragraph("Figure captions", style="Heading 1")
        document.add_paragraph("Figure 1. The change in points over the weeks of the trial")
        document.save(self.folder / "minus.docx")
        word = Manuscript(self.folder / "minus.docx")
        pages = [[(740, [("A title for the test", "b")]), (720, [("Results", "b")]),
                  (706, [("The change was -0.5 points,", "r"), ("1", "s"), (" as Figure 1 shows.", "r")]),
                  (690, [("Figure 1. The change in points over the weeks of the trial", "r")])]]
        self.assertEqual(self.live(word, pages, "minus.pdf"), [
            "Set a minus sign (−), not a hyphen (-), in 1 place, as in Word",
            "Pictures: 1 in Word, 0 found in the proof"])  # the caption moved and the footnote number are expected

    def test_crossref_could_not_be_reached_or_does_not_know_the_doi(self):
        class Crossref:
            def __init__(self, status):
                self.status = status

            def doi(self, doi):
                return {"status": self.status}
        self.assertEqual(proof.doi_owner(Crossref("not found"), "10.1234/jt.1", "A title"), ("", ""))  # not registered yet
        self.assertEqual(proof.doi_owner(Crossref("could not check"), "10.1234/jt.1", "A title"),
                         ("", "Crossref could not be reached, so the DOI 10.1234/jt.1 was not checked there."))

    def test_layouts_a_typesetter_uses_give_no_findings(self):
        word = self.word_file([("A title for the test", None), ("Methods", "Heading 1"),
                               ("The earlier work on this was short.", None), ("Results", "Heading 1"),
                               ("The results came in late.", None), ("Discussion", "Heading 1"),
                               ("We discuss them here.", None), ("Conclusion", "Heading 1"), ("We end here.", None),
                               ("Coda", "Heading 1"), ("One more page.", None), ("Appendix", "Heading 1"),
                               ("A last page.", None)],
                              "layouts.docx")
        pages = [[(640, [("A title for the test", "b")]), (620, [("2.1 Methods", "b")]),  # a section number
                  (606, [("The ear-", "r")]), (592, [("lier work on this was short.", "r")]), (30, [("1", "r")])]]
        for n, (heading, text) in enumerate((("Results", "The results came in late."), ("Discussion", "We discuss them here."),
                                             ("Conclusion", "We end here."), ("Coda", "One more page."),
                                             ("Appendix", "A last page.")), 2):
            head = "J. Doe and J. Roe" if n % 2 == 0 else "A title for the test"  # alternating running heads
            pages.append([(770, [(head, "r")]), (720, [(heading, "b")]), (706, [("12", "r")], 50),
                          (706, [(text, "r")], 72), (30, [(str(n), "r")])])  # a line number close to the text
        self.assertEqual(self.live(word, pages, "layouts.pdf"), [])
        pages[0][1] = (620, [("Methods", "b")])
        pages[0].insert(1, (634, [("7", "r")]))  # a stray number above the heading, on a line of its own
        self.assertEqual(self.live(word, pages, "stray.pdf"), ["Delete “7” (not in Word)"])

    def test_a_table_is_read_row_by_row_and_a_caption_title_on_its_own_line(self):
        from docx import Document
        document = Document()
        document.add_paragraph("A title for the test")
        document.add_paragraph("Results", style="Heading 1")
        table = document.add_table(rows=2, cols=2)
        for (r, c), text in zip(((0, 0), (0, 1), (1, 0), (1, 1)), ("Mean steps", "6512", "Mean minutes", "38")):
            table.cell(r, c).text = text
        document.add_paragraph("Figure 1")
        document.add_paragraph().add_run("Steps per day in the trial").italic = True  # APA: the title on its own line
        document.save(self.folder / "table.docx")
        word = Manuscript(self.folder / "table.docx")
        pages = [[(740, [("A title for the test", "b")]), (720, [("Results", "b")]),
                  (700, [("Mean steps", "r")], 72), (700, [("6512", "r")], 300),
                  (686, [("Mean minutes", "r")], 72), (686, [("38", "r")], 300),
                  (660, [("Figure 1", "b")]), (646, [("Steps per day in the trial", "r")])]]
        self.assertEqual(self.live(word, pages, "table.pdf"), [])  # numbers at the top of a page are no page numbers
        pages[0][3] = (701, [("6512", "r")], 300)  # a cell set a little off the row's line
        self.assertEqual(self.live(word, pages, "table1.pdf"), [])
        pages[0][5] = (686, [("83", "r")], 300)
        self.assertEqual(self.live(word, pages, "table2.pdf"), ["Replace “83” with “38” (as in Word)"])

    def test_a_table_with_wrapped_cells_at_the_foot_of_a_page(self):
        from docx import Document
        document = Document()
        document.add_paragraph("A title for the test")
        document.add_paragraph("Results", style="Heading 1")
        table = document.add_table(rows=2, cols=3)
        cells = ("Mean number of steps per day", "6512", "Measured by the counter worn on the hip",
                 "Mean minutes of activity", "38", "Self-reported in the diary")
        for (r, c), text in zip([(r, c) for r in range(2) for c in range(3)], cells):
            table.cell(r, c).text = text
        document.save(self.folder / "wrapped.docx")
        word = Manuscript(self.folder / "wrapped.docx")
        pages = [[(770, [("1", "r")], 300), (740, [("A title for the test", "b")]), (720, [("Results", "b")]),
                  (100, [("Mean number of steps", "r")], 72), (88, [("per day", "r")], 72), (100, [("6512", "r")], 250),
                  (100, [("Measured by the counter", "r")], 380), (88, [("worn on the hip", "r")], 380),
                  (74, [("Mean minutes of", "r")], 72), (62, [("activity", "r")], 72), (74, [("38", "r")], 250),
                  (74, [("Self-reported in the", "r")], 380), (62, [("diary", "r")], 380)]]
        # the page number at the top: the last row's number at the foot of the page is the table's
        self.assertEqual(self.live(word, pages, "wrapped.pdf"), [])

    def test_a_table_under_a_wide_caption_is_read_row_by_row(self):
        from docx import Document
        document = Document()
        document.add_paragraph("A title for the test")
        document.add_paragraph("Results", style="Heading 1")
        document.add_paragraph("Table 1. Steps and minutes per day by group")
        table = document.add_table(rows=3, cols=4)
        cells = ("Group", "Steps", "Minutes", "Errors", "Walking", "6512", "41.2", "0.38", "Sitting", "5120", "39.8", "0.41")
        for (r, c), text in zip([(r, c) for r in range(3) for c in range(4)], cells):
            table.cell(r, c).text = text
        document.save(self.folder / "grid.docx")
        word = Manuscript(self.folder / "grid.docx")
        rows = [cells[k:k + 4] for k in (0, 4, 8)]
        pages = [[(740, [("A title for the test", "b")]), (720, [("Results", "b")]),
                  (700, [("Table 1. Steps and minutes per day by group", "r")])]
                 + [(680 - 14 * r, [(text, "r")], x) for r, row in enumerate(rows) for text, x in zip(row, (72, 160, 330, 450))]]
        self.assertEqual(self.live(word, pages, "grid.pdf"), [])  # the caption is no column of text beside the table
        pages[0][9], pages[0][13] = (666, [("39.8", "r")], 330), (652, [("41.2", "r")], 330)
        self.assertEqual(len(self.live(word, pages, "grid2.pdf")), 2)  # two cells swapped

    def test_tight_tables_with_long_labels_and_an_empty_cell(self):
        from docx import Document
        long = [(f"Site number {k} in the north of the region", str(5000 + 37 * k), f"{k}.5") for k in range(10)]
        ragged = [(f"Site {k} in the north" + " of the old region" * (k % 2),
                   f"Counted {k} by the nurse" + " at night" * (k % 2), f"{k}.5") for k in range(10)]
        empty = [("Walking", "6512", "41.2"), ("Sitting", "5120", ""), ("Standing", "5800", "39.0")]
        for rows, name in ((long, "long"), (ragged, "ragged"), (empty, "empty")):
            document = Document()
            document.add_paragraph("A title for the test")
            document.add_paragraph("Table 1. Steps per day by site")
            table = document.add_table(rows=len(rows), cols=3)
            for r, row in enumerate(rows):
                for c, text in enumerate(row):
                    table.cell(r, c).text = text
            document.save(self.folder / f"{name}.docx")
            pages = [[(740, [("A title for the test", "b")]), (700, [("Table 1. Steps per day by site", "r")])]
                     + [(680 - 12 * r, [(text, "r")], x) for r, row in enumerate(rows) for text, x in zip(row, (72, 330, 520))
                        if text]]
            self.assertEqual(self.live(Manuscript(self.folder / f"{name}.docx"), pages, f"{name}.pdf"), [], name)

    def test_two_narrow_columns_are_read_column_by_column(self):
        left = [f"Line {k} of the left column reads on" for k in range(1, 11)]
        right = [f"Line {k} of the right column reads on" for k in range(1, 11)]
        word = self.word_file([("A title for the test", None), (" ".join(left), None), (" ".join(right), None)],
                              "narrow.docx")
        pages = [[(740, [("A title for the test", "b")])] + [(700 - 12 * k, [(text, "r")], 125) for k, text in enumerate(left)]
                 + [(700 - 12 * k, [(text, "r")], 317) for k, text in enumerate(right)]]
        self.assertEqual(self.live(word, pages, "narrow.pdf"), [])

    def test_a_page_number_on_the_running_heads_line_is_left_out(self):
        body = ["Some text on the first page of the test.", "Some text on the second page of the test.",
                "Some text on the third page of the test."]
        word = self.word_file([("A title for the test", None)] + [(text, None) for text in body], "heads.docx")
        pages = [[(740, [("A title for the test", "b")]), (700, [(body[0], "r")])]]
        pages += [[(765, [("Short title of the test", "i")]), (765, [(str(n), "r")], 540), (700, [(text, "r")])]
                  for n, text in ((2, body[1]), (3, body[2]))]
        self.assertEqual(self.live(word, pages, "heads.pdf"), [])

    def test_raised_marks_elsewhere_on_the_first_page_and_a_footnote_mark(self):
        from docx import Document
        document = Document()
        document.add_paragraph("A title for the test")
        authors = document.add_paragraph("Jane Doe")
        authors.add_run("1").font.superscript = True
        authors.add_run(", John Roe")
        authors.add_run("2").font.superscript = True
        document.add_paragraph().add_run("1University of Somewhere")
        document.add_paragraph().add_run("2University of Elsewhere")
        document.add_paragraph("Abstract", style="Heading 1")
        fit = document.add_paragraph("The fit was good (R")
        fit.add_run("2").font.superscript = True
        fit.add_run(" = 0.81).")
        document.add_paragraph("The trial ran for six weeks.")
        document.save(self.folder / "raised.docx")
        word = Manuscript(self.folder / "raised.docx")
        pages = [[(740, [("A title for the test", "b")]), (720, [("Jane Doe, John Roe", "r")]),
                  (706, [("University of Somewhere", "r")]), (692, [("University of Elsewhere", "r")]),
                  (670, [("Abstract", "b")]), (656, [("The fit was good (R", "r"), ("2", "s"), (" = 0.81).", "r")]),
                  (642, [("The trial ran for six weeks.", "r"), ("*", "s")])]]  # marks left out; a note marked *
        self.assertEqual(self.live(word, pages, "raised.pdf"), [])

    def test_a_title_word_holding_an_affiliation_word_is_still_the_title(self):
        word = self.word_file([("Chronic enteritis at the office", None), ("Jane Doe1 and John Roe2", None),
                               ("1University of Somewhere", None), ("Abstract", "Heading 1"),
                               ("A short abstract of the test.", None), ("Some text of the test.", None),
                               ("More text of the test.", None)], "enteritis.docx")
        pages = [[(740, [("Chronic enteritis at the office", "b")]), (720, [("Jane Doe1 and John Roe2", "r")]),
                  (706, [("1University of Somewhere", "r")]), (670, [("Abstract", "b")]),
                  (656, [("A short abstract of the test.", "r")])],
                 [(765, [("Chronic enteritis", "i")]), (700, [("Some text of the test.", "r")])],
                 [(765, [("Chronic enteritis", "i")]), (700, [("More text of the test.", "r")])]]
        self.assertEqual(self.live(word, pages, "enteritis.pdf"), [])  # "chronicenteritis" holds "center"

    def test_an_orcid_id_at_the_end_and_an_affiliation_with_the_corresponding_author(self):
        word = self.word_file([("A title for the test", None),
                               ("Jane Jansen1, John Roebuck2 (ORCID iD: https://orcid.org/0000-0002-1825-0097)", None),
                               ("1University of Somewhere", None),
                               ("2University of Elsewhere. Corresponding author: john.roebuck@example.org", None),
                               ("Abstract", "Heading 1"), ("A short abstract of the test.", None),
                               ("Some text of the test.", None), ("More text of the test.", None)], "orcid.docx")
        first = [(740, [("A title for the test", "b")]), (720, [("Jane Jansen1, John Roebuck2", "r")]),
                 (706, [("1University of Somewhere", "r")]), (692, [("2University of Elsewhere. Corresponding author: "
                                                                     "john.roebuck@example.org", "r")]),
                 (670, [("Abstract", "b")]), (656, [("A short abstract of the test.", "r")])]
        later = [[(765, [("Jansen et al.", "i")]), (700, [("Some text of the test.", "r")])], [(765, [("Jansen et al.", "i")]), (700, [("More text of the test.", "r")])]]
        # the iD left out at the end of its line; the running heads hold the first author's name
        self.assertEqual(self.live(word, [first] + later, "orcid.pdf"), [])
        dropped = first[:3] + first[4:] + [(90, [("Contact: john.roebuck@example.org", "r")])]
        self.assertEqual(self.live(word, [dropped] + later, "orcid2.pdf"),  # an affiliation is more than the e-mail
                         ["Insert “2University of Elsewhere. Corresponding author: john.roebuck@example.org” (as in "
                          "Word), after “…0097) 1University of Somewhere”"])

    def test_footnotes_are_compared_too(self):
        from review.manuscript import W
        self.word.parts["word/footnotes.xml"] = (f'<w:footnotes xmlns:w="{W}"><w:footnote><w:p><w:r><w:t>A note at the foot '
                                                 f'of the page.</w:t></w:r></w:p></w:footnote></w:footnotes>').encode()
        pages = copy.deepcopy(PROOF_PAGES)
        result = self.compare(proof_pdf(self.folder, pages, name="no-note.pdf"))
        self.assertIn(("Footnotes", "Insert “A note at the foot of the page.” (as in Word), after “…://doi.org/10.5555/work.2020.1”"),
                      [(f["group"], f["text"]) for f in result["findings"]])
        pages[1].insert(5, (110, [("A note at the foot of the page.", "r")]))
        result = self.compare(proof_pdf(self.folder, pages, name="note.pdf"))
        self.assertNotIn("Footnotes", [f["group"] for f in result["findings"]])

    def test_the_proof_with_comments_has_one_highlight_per_place_and_a_summary(self):
        from pypdf import PdfReader
        pdf = proof_pdf(self.folder)
        live = [f for f in self.compare(pdf)["findings"] if not f.get("auto_dismiss")]
        target = self.folder / "commented.pdf"
        proof.annotate(pdf, live, "The Editorial Team", "Six points", target)
        notes = [a.get_object() for page in PdfReader(target).pages for a in page.get("/Annots", [])]
        highlights = [n for n in notes if n["/Subtype"] == "/Highlight"]
        self.assertEqual(len(highlights), len(live))  # the lost link is marked on its text
        self.assertEqual({str(n["/T"]) for n in highlights}, {"The Editorial Team"})
        self.assertTrue(str(highlights[0]["/Contents"]).startswith("1/6 Insert “This sentence"))
        self.assertIn("Six points", [str(n["/Contents"]) for n in notes if n["/Subtype"] == "/Text"])
        self.assertEqual(len([n for n in notes if n["/Subtype"] == "/Link"]), 1)  # the proof's own link stays

    def test_a_comment_on_a_landscape_page_stands_on_its_text(self):
        from pypdf import PdfReader
        word = self.word_file([("A title for the test", None), ("Some text here.", None)], "landscape.docx")
        pages = [[(540, [("A title for the test", "b")]), (500, [("Some text hare.", "r")])]]
        link = (1, [100, 60, 112, 140], "https://example.org/steps)")  # the page's own space: across the turned page
        pdf = proof_pdf(self.folder, pages, [link], "landscape.pdf", landscape=True)
        findings = proof.compare(word, None, components.find(word, None), pdf)["findings"]
        live = [f for f in findings if not f.get("auto_dismiss")]
        self.assertEqual([f["text"] for f in live], [
            "Replace “hare.” with “here.” (as in Word)",
            "The link target https://example.org/steps) ends in “)”: correct the target"])
        proof.annotate(pdf, live, "The Editorial Team", "Two points", self.folder / "landscape-commented.pdf")
        page = PdfReader(self.folder / "landscape-commented.pdf").pages[0]
        text, target = [[float(v) for v in a.get_object()["/Rect"]] for a in page["/Annots"]
                        if a.get_object()["/Subtype"] == "/Highlight"]
        x0, y0, x1, y1 = text
        self.assertTrue(x0 < 612 - 500 < x1 and y0 > 72 and y1 < 200, text)  # the page's own space
        self.assertEqual([round(v) for v in target], link[1])  # the link's comment stands on the link

    def test_the_register_says_when_another_manuscript_has_the_same_doi(self):
        register = self.folder / "dois.json"
        self.assertEqual(proof.remember_dois(register, ["10.1234/jt.1"], "project-a", "First", 1, "2026-12-18T10:00"), [])
        self.assertEqual(proof.remember_dois(register, ["10.1234/jt.1"], "project-b", "", 2, "2026-12-18T11:00"),
                         ["The proof's DOI 10.1234/jt.1 is also on the proof of “First” (version 1, project-a)"])
        proof.remember_dois(register, ["10.1234/jt.2"], "project-a", "First", 1, "2026-12-18T12:00")  # a corrected proof
        self.assertEqual(proof.remember_dois(register, ["10.1234/jt.1"], "project-c", "", 1, "2026-12-18T13:00"),
                         ["The proof's DOI 10.1234/jt.1 is also on the proof of “project-b” (version 2, project-b)"])
