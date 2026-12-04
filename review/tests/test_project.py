"""Project folders, rounds, metadata, status and backups. Plain files, no Django needed."""

import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest import mock

from review import project

TODAY = date(2026, 10, 23)
NOW = datetime(2026, 10, 23, 14, 0)


def docx_like(folder: Path, name: str, content: bytes = b"PK\x03\x04manuscript") -> Path:
    file = folder / name
    file.write_bytes(content)
    return file


class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.projects = Path(self.temp.name) / "projects"
        self.uploads = Path(self.temp.name) / "uploads"
        self.uploads.mkdir()
        self.project = project.create(self.projects, TODAY, "k7q2")

    def tearDown(self):
        self.temp.cleanup()

    def test_create_makes_the_three_folders(self):
        self.assertEqual(self.project.name, "project-20261023-k7q2")
        for folder in ("materials", "about", "reports", "about/backups"):
            self.assertTrue((self.project / folder).is_dir())

    def test_list_projects_ignores_other_folders(self):
        (self.projects / "notes").mkdir()
        self.assertEqual(project.list_projects(self.projects), [self.project])
        self.assertEqual(project.list_projects(self.projects / "missing"), [])

    def test_rounds_are_numbered_from_the_files(self):
        first = project.add_round(self.project, docx_like(self.uploads, "a.docx"), docx_like(self.uploads, "t.docx"))
        second = project.add_round(self.project, docx_like(self.uploads, "b.docx", b"PK\x03\x04v2"), None)
        self.assertEqual((first.number, first.manuscript.name, first.title_page.name), (1, "manuscript-v1.docx", "title-page-v1.docx"))
        self.assertEqual((second.number, second.manuscript.name, second.title_page), (2, "manuscript-v2.docx", None))
        self.assertEqual([r.number for r in project.rounds(self.project)], [1, 2])

    def test_supplementary_materials_and_the_names_the_files_came_with(self):
        round_ = project.add_round(self.project, docx_like(self.uploads, "Study final.docx"), None, docx_like(self.uploads, "Appendix.docx"))
        self.assertEqual((round_.title_page, round_.supplementary.name), (None, "supplementary-v1.docx"))
        self.assertEqual(project.original_names(self.project, round_),
                         [("Study final.docx", "manuscript"), ("Appendix.docx", "supplementary materials")])
        self.assertIn("materials/supplementary-v1.docx", project.fingerprints(self.project))

    def test_metadata_defaults_and_times(self):
        self.assertEqual(project.metadata(self.project)["title"], "")
        project.save_metadata(self.project, {"title": " A study ", "authors": "A. Author"}, NOW)
        later = datetime(2026, 10, 24, 9, 0)
        project.save_metadata(self.project, {"title": "A study", "authors": "A. Author", "reviewer": "J"}, later)
        data = project.metadata(self.project)
        self.assertEqual((data["title"], data["reviewer"], data["imported"], data["updated"]),
                         ("A study", "J", "2026-10-23T14:00", "2026-10-24T09:00"))

    def test_status_follows_the_folder(self):
        self.assertEqual(project.status(self.project), (1, "Imported"))
        project.save_metadata(self.project, {"title": "A study"}, NOW)
        self.assertEqual(project.status(self.project), (2, "Metadata added"))

    def test_sort_key_puts_progress_first_then_recent(self):
        other = project.create(self.projects, TODAY, "zz01")
        project.save_metadata(other, {"title": "Done more"}, NOW)
        self.assertEqual(sorted([self.project, other], key=project.sort_key), [other, self.project])

    def test_changed_files_and_restore(self):
        round_ = project.add_round(self.project, docx_like(self.uploads, "a.docx"), None)
        self.assertEqual(project.changed_files(self.project), [])
        round_.manuscript.write_bytes(b"PK\x03\x04edited in Word")
        self.assertEqual(project.changed_files(self.project), ["materials/manuscript-v1.docx"])
        project.restore_backup(self.project, "materials/manuscript-v1.docx")
        self.assertEqual(round_.manuscript.read_bytes(), b"PK\x03\x04manuscript")
        self.assertEqual(project.changed_files(self.project), [])

    def test_removed_file_counts_as_changed(self):
        round_ = project.add_round(self.project, docx_like(self.uploads, "a.docx"), None)
        round_.manuscript.unlink()
        self.assertEqual(project.changed_files(self.project), ["materials/manuscript-v1.docx"])

    def test_sort_key_puts_the_most_recent_first_within_a_status(self):
        older = project.create(self.projects, TODAY, "aaaa")
        project.save_metadata(older, {"title": "Older"}, NOW)
        project.save_metadata(self.project, {"title": "Newer"}, datetime(2026, 10, 24, 9, 0))
        self.assertEqual(sorted([older, self.project], key=project.sort_key), [self.project, older])

    def test_only_a_fresh_import_is_unsaved_and_can_be_discarded(self):
        project.add_round(self.project, docx_like(self.uploads, "a.docx"), None)
        self.assertTrue(project.is_unsaved(self.project))
        project.save_metadata(self.project, {"title": "A study"}, NOW)
        self.assertFalse(project.is_unsaved(self.project))
        project.discard(self.project)
        self.assertFalse(self.project.exists())

    def test_readable_dates(self):
        self.assertEqual(project.readable("2026-10-03T09:05"), "3 Oct 2026, 09:05")
        self.assertEqual(project.readable(""), "")

    def test_fingerprints_are_written_with_slashes_on_every_system(self):
        """So a project folder moved between Windows and a Mac does not report every file as changed."""
        project.add_round(self.project, docx_like(self.uploads, "a.docx"), None)
        self.assertEqual(list(project.read_json(self.project / "about" / "fingerprints.json")), ["materials/manuscript-v1.docx"])

    def test_the_turnitin_report_is_kept_with_its_version_but_not_listed_as_checked(self):
        pdf = docx_like(self.uploads, "Similarity report.pdf", b"%PDF-1.7 report")
        round_ = project.add_round(self.project, docx_like(self.uploads, "a.docx"), None, None, pdf)
        self.assertEqual(round_.turnitin.name, "turnitin-v1.pdf")
        self.assertTrue((self.project / "about" / "backups" / "turnitin-v1.pdf").exists())
        self.assertIn("materials/turnitin-v1.pdf", project.fingerprints(self.project))
        self.assertEqual(project.read_json(self.project / "about" / "names.json")["turnitin-v1.pdf"], "Similarity report.pdf")
        self.assertEqual(project.original_names(self.project, round_), [("a.docx", "manuscript")])  # "Files checked"
        self.assertIsNone(project.add_round(self.project, docx_like(self.uploads, "b.docx"), None).turnitin)

    def test_importing_a_version_again_replaces_all_its_files(self):
        project.add_round(self.project, docx_like(self.uploads, "a.docx"), docx_like(self.uploads, "t.docx"))
        round_ = project.add_round(self.project, docx_like(self.uploads, "b.docx", b"PK\x03\x04again"), None, None,
                                   docx_like(self.uploads, "r.pdf", b"%PDF-1.7"), number=1)
        self.assertEqual([r.number for r in project.rounds(self.project)], [1])
        self.assertEqual((round_.manuscript.read_bytes(), round_.title_page, round_.turnitin.name),
                         (b"PK\x03\x04again", None, "turnitin-v1.pdf"))
        self.assertFalse((self.project / "about" / "backups" / "title-page-v1.docx").exists())
        self.assertEqual(sorted(project.fingerprints(self.project)), ["materials/manuscript-v1.docx", "materials/turnitin-v1.pdf"])
        self.assertEqual(project.read_json(self.project / "about" / "names.json"),
                         {"manuscript-v1.docx": "b.docx", "turnitin-v1.pdf": "r.pdf"})
        self.assertEqual(project.changed_files(self.project), [])

    def test_a_file_open_in_another_program_is_named(self):
        round_ = project.add_round(self.project, docx_like(self.uploads, "a.docx"), None)
        self.assertEqual(project.locked_files(round_), [])
        with mock.patch.object(Path, "open", side_effect=PermissionError):  # what Windows says while Word has it open
            self.assertEqual(project.locked_files(round_), ["manuscript-v1.docx"])

    def test_reports_with_the_names_of_before_and_after_1_1_0(self):
        (self.project / "reports").mkdir(exist_ok=True)
        for name in ("report-v1-20261023-1000.docx", "EJDH - Doe et al. - version 1 - 2026-12-04 10.36.docx",
                     "EJDH - version 2 - 2026-12-05 09.00.docx", "notes.docx"):
            (self.project / "reports" / name).write_bytes(b"PK")
        found = project.reports(self.project)
        self.assertEqual([r.name[:12] for r in found], ["report-v1-20", "EJDH - Doe e", "EJDH - versi"])  # oldest first
        self.assertEqual([project.report_version(r) for r in found], [1, 1, 2])
        self.assertEqual(len(project.reports(self.project, 1)), 2)
