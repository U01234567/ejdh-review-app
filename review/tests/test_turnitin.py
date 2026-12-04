"""The plagiarism check: reading a Turnitin report (a PDF written by hand in its layout) and the list it becomes."""

import tempfile
import unittest
from pathlib import Path

from review import checks, components, turnitin
from review.manuscript import Manuscript
from review.templatetags.readable import marked
from review.tests.fixtures import TURNITIN_LINES, manuscript_docx, title_page_docx, turnitin_pdf


class ReaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.folder = Path(cls.temp.name)
        cls.report = turnitin.read(turnitin_pdf(cls.folder, TURNITIN_LINES))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_the_overview(self):
        self.assertEqual((self.report["file"], self.report["overall"]), ("manuscript.docx", "10%"))
        self.assertEqual(self.report["filtered"], ["Bibliography", "Quoted Text"])
        self.assertEqual(self.report["sources"], {1: {"type": "Internet", "name": "www.example.org"},
                                                  2: {"type": "Publication", "name": "Smith and Jones 2020"}})

    def test_every_match_with_its_kind_words_and_sources(self):
        found = [(m["kind"], m["words"], m["sources"], m["page"]) for m in self.report["matches"]]
        self.assertEqual(found, [("not cited or quoted", 8, [1], 4),
                                 ("missing quotations", 18, [2], 4),  # over two lines, and "=" is no word
                                 ("cited and quoted", 7, [1], 4),
                                 ("missing citation", 11, [2], 4)])
        first = self.report["matches"][0]["tokens"]
        self.assertEqual(first[0], ("Among", True))
        self.assertNotIn("(Adler,", [word for word, _ in first])  # not highlighted, and after the match

    def test_a_pdf_that_is_not_a_turnitin_report_is_not_recognised(self):
        broken = self.folder / "broken.pdf"
        broken.write_bytes(b"%PDF-1.4\nnot really\n%%EOF\n")
        with self.assertRaises(turnitin.NotRecognised):
            turnitin.read(broken)
        with self.assertRaises(turnitin.NotRecognised):
            turnitin.read(manuscript_docx(self.folder))


class PlagiarismCheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.folder = Path(cls.temp.name)
        cls.manuscript = Manuscript(manuscript_docx(cls.folder))
        cls.title_page = Manuscript(title_page_docx(cls.folder))
        cls.found = components.find(cls.manuscript, cls.title_page)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def run_check(self, report=None, settings=None) -> dict:
        context = checks.Context(self.manuscript, self.title_page, self.found, settings=settings or {}, turnitin=report)
        return checks.run("plagiarism", context, {"id": "X02"})

    def test_one_list_in_the_order_of_the_manuscript(self):
        result = self.run_check(turnitin_pdf(self.folder, TURNITIN_LINES))
        self.assertTrue(result["turnitin"])
        self.assertTrue(result["in_order"])
        self.assertEqual(result["read_from"], ["turnitin.pdf", "manuscript.docx"])
        first, second, third, fourth = result["findings"]
        self.assertEqual(first["auto_dismiss"], "8 words, 15 or fewer: marked by the app")
        self.assertEqual(third["auto_dismiss"], "quoted and cited, marked by the app")
        self.assertNotIn("auto_dismiss", second)  # 18 words, not quoted: a point unless the reviewer dismisses it
        self.assertEqual(second["text"], "This passage in the section “Study design and procedure” is very close to the "
                                         "wording of the publication Smith and Jones 2020, but has no quotation marks: "
                                         "“Participants were randomised (M = 3.456, SD = 1.2) and the result was p = 0.05, "
                                         "p = .0001 and p = .003.” Please put it in quotation marks, or put it in your own words.")
        self.assertIn("Introduction", first["short"])
        start, end = first["marks"][0]
        self.assertEqual(first["short"][start:end], "Among older adults, physical activity is often low")
        self.assertEqual(fourth["short"][:20], "In the manuscript: “")  # not found in the Word file: as Turnitin printed it
        self.assertEqual(fourth["marks"], [])
        self.assertIn("4 matches; the app marked 3 of them", result["notes"][0])
        self.assertEqual(result["notes"][1]["rows"][1][:3], ["in the section “Study design and procedure”", "18",
                                                             "missing quotations"])
        self.assertEqual(len(result["notes"]), 2)  # Turnitin's settings are the team's: no warning

    def test_the_limit_comes_from_review_toml(self):
        result = self.run_check(turnitin_pdf(self.folder, TURNITIN_LINES), {"plagiarism": {"not_a_problem_up_to": 5}})
        self.assertNotIn("auto_dismiss", result["findings"][0])

    def test_other_turnitin_settings_are_pointed_out(self):
        result = self.run_check(turnitin_pdf(self.folder, TURNITIN_LINES, filtered=("Bibliography", "Small Matches")))
        warning = result["notes"][-1]
        self.assertTrue(warning["you"])
        self.assertIn("did not leave out “Quoted Text”", warning["text"])
        self.assertIn("left out “Small Matches”", warning["text"])

    def test_without_a_report_the_check_does_not_apply(self):
        result = self.run_check()
        self.assertEqual(result["findings"], [])
        self.assertNotIn("turnitin", result)

    def test_a_report_that_is_not_recognised_is_said_never_passed(self):
        broken = self.folder / "other.pdf"
        broken.write_bytes(b"%PDF-1.4\nnot really\n%%EOF\n")
        result = self.run_check(broken)
        self.assertTrue(result["turnitin"] and result["failed"])
        self.assertIn("not recognised", result["notes"][0]["text"])


class MarkedTests(unittest.TestCase):
    def test_the_marked_words_and_nothing_else_unescaped(self):
        self.assertEqual(marked("a <b> c d", [[0, 1], [6, 7]]), "<mark>a</mark> &lt;b&gt; <mark>c</mark> d")
        self.assertEqual(marked("abc", []), "abc")
