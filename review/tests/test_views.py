"""The screens, clicked through with Django's test client, against a temporary projects folder."""

import tempfile
from datetime import date, datetime
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase
from docx import Document

from review import manuscript, project


def make_docx(folder: Path, name: str, lines: tuple[str, ...]) -> Path:
    document = Document()
    for line in lines:
        document.add_paragraph(line)
    file = folder / name
    document.save(file)
    return file


class ViewTests(SimpleTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.projects = Path(self.temp.name) / "projects"
        patcher = mock.patch("review.views.projects_dir", return_value=self.projects)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.temp.cleanup)

    def test_overview_about_and_import_render(self):
        for url in ("/", "/about/checks/", "/about/app/", "/new/"):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertEqual(self.client.get("/favicon.ico").status_code, 200)
        self.assertEqual(self.client.get("/favicon.svg").status_code, 200)

    def test_overview_lists_the_earliest_step_first_then_the_most_recent(self):
        project.save_metadata(project.create(self.projects, date(2026, 10, 20), "aaaa"), {}, datetime(2026, 10, 20, 9, 0))
        project.save_metadata(project.create(self.projects, date(2026, 10, 20), "bbbb"), {"title": "Details added earlier"},
                              datetime(2026, 10, 23, 9, 0))
        project.save_metadata(project.create(self.projects, date(2026, 10, 20), "cccc"), {"title": "Details added later"},
                              datetime(2026, 10, 24, 9, 0))
        page = self.client.get("/").content.decode()
        self.assertLess(page.index("(no title yet)"), page.index("Details added later"))  # step 1 on top
        self.assertLess(page.index("Details added later"), page.index("Details added earlier"))

    def test_import_creates_a_project_and_shows_what_was_found(self):
        file = make_docx(Path(self.temp.name), "m.docx", ("Wearables and wellbeing", "A. Author, B. Author", "Abstract"))
        with file.open("rb") as handle:
            response = self.client.post("/new/", {"manuscript": handle})
        self.assertEqual(response.status_code, 302)
        folder = project.list_projects(self.projects)[0]
        self.assertEqual(project.rounds(folder)[0].manuscript.name, "manuscript-v1.docx")
        details = self.client.get(response.url)
        self.assertContains(details, "Automatically found “Wearables and wellbeing” in the imported document(s)")
        self.assertContains(details, 'data-value="Wearables and wellbeing"')
        self.assertContains(details, 'data-value="Author &amp; Author"')  # offered as APA cites them
        self.assertNotContains(details, ">Wearables and wellbeing</textarea>")  # offered, not filled in
        self.assertContains(details, "The Editorial Team of EJDH")  # the signature, from review.toml
        self.assertContains(details, "On the review report")
        self.assertContains(details, "For your own reference")
        self.assertContains(details, '<span class="req">Required.</span>')
        self.assertContains(self.client.get("/"), "(no title yet)")  # the overview lists it

    def test_import_with_a_separate_title_page(self):
        manuscript = make_docx(Path(self.temp.name), "m.docx", ("Body text",))
        title_page = make_docx(Path(self.temp.name), "t.docx", ("The title", "Jane A Doe, John Smith, Ann Lee"))
        with manuscript.open("rb") as m, title_page.open("rb") as t:
            response = self.client.post("/new/", {"manuscript": m, "title_page": t})
        details = self.client.get(response.url)
        self.assertContains(details, 'data-value="The title"')
        self.assertContains(details, 'data-value="Doe et al."')  # offered as APA cites them
        folder = project.list_projects(self.projects)[0]
        self.assertEqual(project.original_names(folder, project.rounds(folder)[0]), [("m.docx", "manuscript"), ("t.docx", "title page")])

    def test_a_file_that_is_not_word_is_refused(self):
        file = Path(self.temp.name) / "m.docx"
        file.write_bytes(b"%PDF-1.7 not a word file")
        with file.open("rb") as handle:
            response = self.client.post("/new/", {"manuscript": handle})
        self.assertContains(response, "not a Word document")
        self.assertEqual(project.list_projects(self.projects), [])

    def test_the_turnitin_report_is_imported_as_a_pdf_only(self):
        manuscript = make_docx(Path(self.temp.name), "m.docx", ("Body text",))
        fake = make_docx(Path(self.temp.name), "report.pdf", ("A Word file called .pdf",))
        with manuscript.open("rb") as m, fake.open("rb") as t:
            refused = self.client.post("/new/", {"manuscript": m, "turnitin": t})
        self.assertContains(refused, "This is not a PDF.")
        self.assertEqual(project.list_projects(self.projects), [])
        report = Path(self.temp.name) / "Similarity report.pdf"
        report.write_bytes(b"%PDF-1.7 a report")
        with manuscript.open("rb") as m, report.open("rb") as t:
            self.client.post("/new/", {"manuscript": m, "turnitin": t})
        folder = project.list_projects(self.projects)[0]
        self.assertEqual(project.rounds(folder)[0].turnitin.read_bytes(), b"%PDF-1.7 a report")
        self.assertContains(self.client.get(f"/p/{folder.name}/details/"), "turnitin-v1.pdf")  # among the files

    def test_details_save_and_project_page(self):
        folder = project.create(self.projects, date.today(), "ab12")
        project.add_round(folder, make_docx(Path(self.temp.name), "m.docx", ("T",)), None)
        response = self.client.post(f"/p/{folder.name}/details/", {"title": "A study", "authors": "A. Author",
                                                                   "article_type": "Research report"})
        self.assertEqual(response.status_code, 302)
        page = self.client.get(f"/p/{folder.name}/")
        self.assertContains(page, "A study")
        self.assertContains(page, "2/6 · Metadata added")
        self.assertContains(page, "Research report")

    def test_a_section_name_is_not_offered_as_the_authors(self):
        file = make_docx(Path(self.temp.name), "m.docx", ("Title page", "A study", "ABSTRACT", "Text"))
        self.assertEqual(manuscript.guess_title_and_authors(file), ("A study", ""))

    def test_dates_are_readable(self):
        folder = project.create(self.projects, date.today(), "ef56")
        project.add_round(folder, make_docx(Path(self.temp.name), "m.docx", ("T",)), None)
        project.save_metadata(folder, {"title": "T"}, datetime(2026, 10, 23, 17, 36))
        self.assertContains(self.client.get(f"/p/{folder.name}/"), "23 Oct 2026, 17:36")

    def test_cancel_right_after_an_import_discards_it(self):
        file = make_docx(Path(self.temp.name), "m.docx", ("A title",))
        with file.open("rb") as handle:
            details = self.client.get(self.client.post("/new/", {"manuscript": handle}).url)
        self.assertContains(details, 'form="discard"')
        folder = project.list_projects(self.projects)[0]
        response = self.client.post(f"/p/{folder.name}/discard/")
        self.assertEqual(response.url, "/")
        self.assertFalse(folder.exists())

    def test_a_saved_manuscript_cannot_be_discarded(self):
        folder = project.create(self.projects, date.today(), "gh78")
        project.add_round(folder, make_docx(Path(self.temp.name), "m.docx", ("T",)), None)
        project.save_metadata(folder, {"title": "T"}, datetime(2026, 10, 23, 17, 36))
        self.assertNotContains(self.client.get(f"/p/{folder.name}/details/"), 'form="discard"')
        self.assertEqual(self.client.post(f"/p/{folder.name}/discard/").status_code, 404)
        self.assertTrue(folder.exists())

    def test_unknown_project_is_404(self):
        self.assertEqual(self.client.get("/p/project-20261023-zzzz/").status_code, 404)
        self.assertEqual(self.client.get("/p/not-ours/").status_code, 404)

    def test_changed_file_is_reported_and_can_be_restored(self):
        folder = project.create(self.projects, date.today(), "cd34")
        round_ = project.add_round(folder, make_docx(Path(self.temp.name), "m.docx", ("T",)), None)
        original = round_.manuscript.read_bytes()
        round_.manuscript.write_bytes(original + b"edited")
        self.assertContains(self.client.get(f"/p/{folder.name}/"), "Changed outside the app")
        self.client.post(f"/p/{folder.name}/restore/", {"name": "materials/manuscript-v1.docx"})
        self.assertEqual(round_.manuscript.read_bytes(), original)
