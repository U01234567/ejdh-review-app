"""Reading the title and authors from the top of a Word file."""

import tempfile
import unittest
from pathlib import Path

from docx import Document

from review import manuscript

NAMES = "Peter A Hollis, Daniel J A Rowan, Vicky L Grant-Taylor, David W Mercer"


def title_page(folder: Path, authors: list[tuple[str, bool]], title: str = "A feasibility trial") -> Path:
    """A title page whose authors line is made of (text, superscript) runs."""
    document = Document()
    document.add_paragraph(title)
    line = document.add_paragraph()
    for text, raised in authors:
        line.add_run(text).font.superscript = raised
    file = folder / "t.docx"
    document.save(file)
    return file


class GuessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)

    def guess(self, authors: list[tuple[str, bool]]) -> str:
        return manuscript.guess_title_and_authors(title_page(self.folder, authors))[1]

    def test_superscript_markers_are_left_out(self):
        runs = [("Peter A Hollis,", False), ("1,3", True), (" Daniel J A Rowan", False), ("1", True),
                (", Vicky L Grant-Taylor", False), ("1,2", True), (", David W Mercer", False), ("1*", True)]
        self.assertEqual(self.guess(runs), NAMES)

    def test_plain_markers_are_left_out(self):
        for line in ("Peter A Hollis,1,3 Daniel J A Rowan1, Vicky L Grant-Taylor1,2, David W Mercer1",
                     "Peter A Hollis1,3, Daniel J A Rowan1, Vicky L Grant-Taylor1,2, David W Mercer1*",
                     "Peter A Hollis†, Daniel J A Rowan, Vicky L Grant-Taylor, David W Mercer"):
            self.assertEqual(self.guess([(line, False)]), NAMES, line)

    def test_names_without_markers_stay_as_they_are(self):
        self.assertEqual(self.guess([("Jane A. Doe and John Smith", False)]), "Jane A. Doe and John Smith")

    def test_a_section_name_is_not_offered_as_the_authors(self):
        self.assertEqual(self.guess([("ABSTRACT", False)]), "")


class CitedAsTests(unittest.TestCase):
    def test_the_authors_as_apa_cites_them(self):
        for names, cited in ((NAMES, "Hollis et al."), ("Jane A Doe, John Smith", "Doe & Smith"),
                             ("Jane A Doe and John Smith", "Doe & Smith"), ("Jane A Doe", "Doe"),
                             ("Doe, J. A., Smith, K.", "Doe & Smith"), ("Doe et al.", "Doe et al."),
                             ("Doe & Smith", "Doe & Smith"), ("Anna M. de Vries", "de Vries"), ("", "")):
            self.assertEqual(manuscript.cited_as(names), cited, names)
