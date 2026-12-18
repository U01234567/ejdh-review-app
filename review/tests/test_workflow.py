"""A whole review, through the screens: components, the automated run, the reviewer's input, the report, a second round,
the plagiarism check with and without a Turnitin report, and importing a version again."""

import json
import tempfile
from datetime import date, datetime
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase
from docx import Document

from review import project, report, workflow
from review.tests.fixtures import TURNITIN_LINES, manuscript_docx, proof_docx, proof_pdf, title_page_docx, turnitin_pdf

OFFLINE = {"lookups": {"online": False}}


class WorkflowTests(SimpleTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.projects = root / "projects"
        for target in ("review.views.projects_dir",):
            patcher = mock.patch(target, return_value=self.projects)
            patcher.start()
            self.addCleanup(patcher.stop)
        real = workflow.load_review()
        offline = {**real, "lookups": {**real.get("lookups", {}), "online": False}}
        patcher = mock.patch("review.workflow.load_review", return_value=offline)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.folder = project.create(self.projects, date.today(), "wf01")
        project.add_round(self.folder, manuscript_docx(root), title_page_docx(root))
        project.save_metadata(self.folder, {"title": "A feasibility trial", "reviewer": "Jane"}, datetime(2026, 10, 23, 10, 0))
        self.url = f"/p/{self.folder.name}/"

    def automatic(self, number=1):
        return workflow.find_components(self.folder, number)["automatic"]

    def confirm(self, assigned=None, absent=None):
        return self.client.post(self.url + "components/", json.dumps({"assigned": assigned or {}, "absent": absent or []}),
                                content_type="application/json")

    def test_linking_the_components_and_starting_the_checks_count_as_an_update(self):
        self.confirm(self.automatic())
        self.assertNotEqual(project.metadata(self.folder)["updated"], "2026-10-23T10:00")
        project.save_metadata(self.folder, project.metadata(self.folder), datetime(2026, 10, 23, 10, 0))
        with mock.patch("review.workflow.start_checks"):
            self.assertRedirects(self.client.post(self.url + "run/start/"), self.url + "run/", fetch_redirect_response=False)
        self.assertNotEqual(project.metadata(self.folder)["updated"], "2026-10-23T10:00")

    def test_a_check_is_done_once_dealt_with_and_open_again_when_a_run_finds_something_new(self):
        by_id = {c["id"]: c for c in workflow.active_criteria()}
        auto, both = by_id["G09"], by_id["G08"]  # automated only; automated plus Your check
        data = workflow.load_round(self.folder, 1)
        data["automated"]["results"] = {"G09": {"findings": []}, "G08": {"findings": [{"text": "One", "key": "G08:one"}]}}
        data["manual"]["G08"] = {"outcome": "ok", "points": []}
        self.assertFalse(workflow.outcome(auto, data)["done"])  # it ran, but you have not been past it yet
        self.assertTrue(workflow.outcome(both, data)["done"])  # answered
        data["seen"] = {"G09": [], "G08": ["G08:one"]}
        self.assertTrue(workflow.outcome(auto, data)["done"])
        data["automated"]["results"]["G08"]["findings"].append({"text": "Two", "key": "G08:two"})  # a run again finds more
        self.assertFalse(workflow.outcome(both, data)["done"])
        self.assertTrue(workflow.outcome(both, data)["new"])  # the slide says so
        self.assertTrue(workflow.outcome(both, data)["manual_done"])  # your answer stays, and so does the status

    def test_save_keeps_the_checks_you_have_been_past(self):
        self.client.post(self.url + "save/", json.dumps({"seen": {"G09": [], "G08": ["G08:one"], "G10": "not a list"}}),
                         content_type="application/json")
        self.assertEqual(workflow.load_round(self.folder, 1)["seen"], {"G09": [], "G08": ["G08:one"]})

    def test_components_page_confirms_and_links(self):
        page = self.client.get(self.url + "components/")
        self.assertContains(page, "Headings found in the manuscript")
        self.assertContains(page, "Autofill")
        automatic = self.automatic()
        self.assertIn("references", automatic)
        assigned = dict(automatic)
        assigned["acknowledgements"] = assigned.pop("references")  # the reviewer drags the References heading elsewhere
        self.assertEqual(self.confirm(assigned, ["abstract"]).json(), {"saved": True})
        found = workflow.load_components(self.folder, 1)
        self.assertTrue(found["confirmed"])
        self.assertEqual(found["absent"], ["abstract"])
        self.assertEqual(found["components"]["acknowledgements"]["how"], "linked by you")
        self.assertFalse(found["components"]["references"]["found"])
        self.assertEqual(found["components"]["abstract"]["how"], "marked as missing in report")
        self.assertEqual(workflow.status(self.folder), (3, "Components linked"))
        self.assertContains(self.client.get(self.url), "Run the checks")

    def test_changing_the_components_makes_the_results_outdated(self):
        self.confirm(self.automatic())
        workflow.start_checks(self.folder, 1, datetime.now())
        workflow.RUNNING[f"{self.folder.name}:1"].join(timeout=60)
        self.assertFalse(workflow.outdated(self.folder, 1))
        self.assertContains(self.client.get(self.url + "run/"), "All checks done")
        self.confirm(self.automatic(), ["acknowledgements"])
        self.assertTrue(workflow.outdated(self.folder, 1))
        self.assertContains(self.client.get(self.url), "components changed since the checks ran")
        self.assertContains(self.client.get(self.url + "export/"), "Run the checks again")

    def test_run_checks_save_input_and_write_the_report(self):
        self.confirm(self.automatic())
        workflow.run_checks(self.folder, 1)  # what the background thread does
        data = workflow.load_round(self.folder, 1)
        self.assertTrue(data["automated"]["finished"])
        self.assertIn("G02", data["automated"]["results"])
        self.assertEqual(workflow.status(self.folder)[0], 4)
        page = self.client.get(self.url)
        self.assertContains(page, 'class="slide crit" id="G08"')
        self.assertContains(page, "Not a problem")
        self.assertContains(page, "with these exceptions: Times 12 pt in the body")
        progress = self.client.get(self.url + "progress/").json()
        self.assertTrue(progress["finished"])
        # the reviewer dismisses a finding, answers every manual task, and adds one point
        key = data["automated"]["results"]["X09"]["findings"][0]["key"]
        manual = {c["id"]: {"outcome": "ok", "points": []} for c in workflow.active_criteria() if c["checked"] != "automated"}
        manual["G28"] = {"outcome": "points", "points": ["Please proofread the Discussion."]}
        saved = self.client.post(self.url + "save/", json.dumps({"manual": manual, "dismissed": {key: {"reason": "callouts"}}}),
                                 content_type="application/json").json()
        self.assertTrue(saved["saved"])
        self.assertEqual(saved["step"], 5)
        response = self.client.post(self.url + "report/")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(workflow.status(self.folder), (6, "Report exported"))
        report_file = next((self.folder / "reports").glob("EJDH - version 1 - *.docx"))
        made = Document(report_file)
        text = "\n".join(p.text for p in made.paragraphs) + "\n" + "\n".join(c.text for t in made.tables for r in t.rows for c in r.cells)
        self.assertIn("The Editorial Team of EJDH (reviewer: Jane)", text)
        self.assertIn("Formatting", text)  # the summary table names every area
        self.assertIn("Please proofread the Discussion.", text)
        self.assertNotIn("callouts", text)  # a dismissed finding is not in the report at all, nor the reviewer's reason
        self.assertIn("manuscript.docx (manuscript)\ntitle-page.docx (title page)", text)  # the files as they came in
        self.assertIn("Their content was not checked", text)  # of the supplementary materials
        self.assertIn("Final check before typesetting", text)
        self.assertNotIn("revised", text.split("About this check")[0])  # the first check names no version
        self.assertIn("“XXX” in the manuscript", text)
        self.assertNotIn("[Table 1 here]”  [Additional check, X09]", text)  # dismissed, so not a point
        self.assertIn("EJDH Review App v", Document(report_file).sections[0].footer.paragraphs[0].text)
        self.assertContains(self.client.get(self.url + f"export/?report={report_file.name}"), "Open file location")
        self.assertEqual(Document(report_file).core_properties.author, "The Editorial Team of EJDH")
        self.assertIn("Heading 1", {p.style.name for p in Document(report_file).paragraphs})

    def test_second_round_compares_with_the_first(self):
        self.confirm(self.automatic())
        workflow.run_checks(self.folder, 1)
        data = workflow.load_round(self.folder, 1)
        data["manual"] = {"G28": {"outcome": "points", "points": ["Please proofread the Discussion."]}}
        workflow.save_round(self.folder, 1, data, datetime.now())
        report.write(self.folder, 1, project.metadata(self.folder), datetime(2026, 10, 23, 11, 0))
        project.add_round(self.folder, manuscript_docx(Path(self.temp.name), "v2.docx"), None)  # no title page this time
        self.assertEqual(workflow.status(self.folder)[0], 2)
        self.confirm(self.automatic(2))
        workflow.run_checks(self.folder, 2)
        page = self.client.get(self.url)
        self.assertContains(page, "Points from the check of version 1")
        self.assertContains(page, "Please proofread the Discussion.")
        self.assertContains(page, 'class="change still there"')
        self.assertContains(page, 'class="change new"')  # the title-page findings are new without the title page
        key = workflow.previous_points(workflow.previous_round(self.folder, 2))[0]["key"]
        self.client.post(self.url + "save/", json.dumps({"manual": {}, "dismissed": {}, "previous": {key: "resolved"}}),
                         content_type="application/json")
        report.write(self.folder, 2, project.metadata(self.folder), datetime(2026, 10, 24, 11, 0))
        made = Document(next((self.folder / "reports").glob("EJDH - version 2 - *.docx")))
        text = "\n".join(p.text for p in made.paragraphs) + "\n" + "\n".join(c.text for t in made.tables for r in t.rows for c in r.cells)
        self.assertIn("Final check of your revised version", text)
        self.assertIn("Points from our previous check", text)
        self.assertIn("✓ resolved", text)
        self.assertIn("“XXX” in the manuscript: “Color was also used, and the the trial was approved by XXX”\nstill open", text)
        self.assertIn("7 resolved, 28 still open", text)  # resolved: 1 manual point + 6 title-page findings; open: found again

    def test_step_7_holds_the_proof_against_the_word_file(self):
        root = Path(self.temp.name)
        project.add_round(self.folder, proof_docx(root), None, number=1)  # the version as it was accepted
        workflow.forget(self.folder, 1)
        self.confirm(self.automatic())
        workflow.run_checks(self.folder, 1)
        self.client.post(self.url + "export/complete/")
        self.client.post(self.url + "report/")
        self.assertEqual(workflow.status(self.folder), (6, "Report exported"))
        self.assertContains(self.client.get(self.url + "proof/"), "Import and compare")
        not_a_pdf = root / "proof.docx"
        not_a_pdf.write_bytes(b"PK\x03\x04")
        with not_a_pdf.open("rb") as handle:
            self.assertContains(self.client.post(self.url + "proof/", {"proof": handle}), "This is not a PDF")
        with proof_pdf(root).open("rb") as handle:
            self.assertRedirects(self.client.post(self.url + "proof/", {"proof": handle}), self.url + "proof/")
        findings = workflow.load_round(self.folder, 1)["proof"]["findings"]
        live = [f for f in findings if not f.get("auto_dismiss")]
        self.assertEqual(len(live), 6)  # the six slips of the invented proof (test_proof)
        page = self.client.get(self.url + "proof/")
        self.assertContains(page, "6 points for the typesetter")
        self.assertContains(page, "Close up: “counters (WS Cs) with”")
        self.assertContains(page, "The proof&#x27;s DOI: 10.1234/jt.2027.001")
        quote = next(f["key"] for f in live if f["text"].startswith("Quotation"))
        self.client.post(self.url + "proof/save/", json.dumps({"dismissed": [quote], "kept": []}), content_type="application/json")
        self.assertContains(self.client.get(self.url + "proof/"), "5 points for the typesetter")
        self.assertEqual(self.client.post(self.url + "proof/report/").status_code, 302)
        self.assertEqual(workflow.status(self.folder), (7, "Proof checked"))
        made = next((self.folder / "reports").glob("EJDH - version 1 - * - proof.pdf"))
        self.assertContains(self.client.get(self.url + f"proof/?report={made.name}"), "Open file location")
        self.assertIn("10.1234/jt.2027.001", (self.projects / "dois.json").read_text(encoding="utf-8"))
        with proof_pdf(root, name="corrected.pdf").open("rb") as handle:  # a corrected proof: step 7 is open again
            self.client.post(self.url + "proof/", {"proof": handle})
        self.assertEqual(workflow.status(self.folder)[0], 6)

    def test_a_proof_that_cannot_be_compared_is_never_a_clean_proof(self):
        self.confirm(self.automatic())
        workflow.run_checks(self.folder, 1)
        self.client.post(self.url + "export/complete/")
        self.client.post(self.url + "report/")
        with proof_pdf(Path(self.temp.name), [[]], [], "scan.pdf").open("rb") as handle:  # a page without text
            self.client.post(self.url + "proof/", {"proof": handle})
        page = self.client.get(self.url + "proof/")
        self.assertContains(page, "The proof could not be compared")
        self.assertNotContains(page, "Nothing found")
        self.assertContains(page, 'class="now" disabled>Generate the proof with comments')
        self.client.post(self.url + "proof/report/")
        self.assertEqual(list((self.folder / "reports").glob("*proof.pdf")), [])
        self.assertEqual(workflow.status(self.folder)[0], 6)
        # a readable proof next: the failure is gone; a broken DOI register and an unreachable Crossref become notes
        (self.projects / "dois.json").write_text("not a register", encoding="utf-8")
        online = {**workflow.load_review(), "lookups": {"online": True}}
        no_answer = ("", "Crossref could not be reached, so the DOI 10.1234/jt.2027.001 was not checked there.")
        with mock.patch("review.workflow.load_review", return_value=online), \
                mock.patch("review.proof.doi_owner", return_value=no_answer), proof_pdf(Path(self.temp.name)).open("rb") as handle:
            self.client.post(self.url + "proof/", {"proof": handle})
        page = self.client.get(self.url + "proof/")
        self.assertNotContains(page, "The proof could not be compared")
        self.assertContains(page, "The DOI register (dois.json) could not be read")
        self.assertContains(page, "Crossref could not be reached")

    def test_a_version_for_the_proof_only_has_no_review(self):
        self.confirm(self.automatic())
        workflow.run_checks(self.folder, 1)
        data = workflow.load_round(self.folder, 1)
        data["manual"] = {"G28": {"outcome": "points", "points": ["Please proofread the Discussion."]}}
        workflow.save_round(self.folder, 1, data, datetime.now())
        report.write(self.folder, 1, project.metadata(self.folder), datetime(2026, 10, 23, 11, 0))
        with manuscript_docx(Path(self.temp.name), "v2.docx").open("rb") as handle:
            self.client.post(self.url + "new-round/", {"manuscript": handle, "proof_only": "on"})
        self.assertTrue(workflow.load_round(self.folder, 2)["proof_only"])
        self.confirm(self.automatic(2))
        workflow.run_checks(self.folder, 2)
        self.assertEqual(workflow.status(self.folder), (6, "Review skipped"))  # no manual checks, no report
        page = self.client.get(self.url)
        self.assertContains(page, "Step 5 · Points of version 1")
        self.assertContains(page, "Please proofread the Discussion.")
        self.assertNotContains(page, 'class="slide crit"')
        self.assertContains(page, "6 · Review skipped")
        self.assertContains(self.client.get(self.url + "proof/"), "Import and compare")
        with manuscript_docx(Path(self.temp.name), "v2b.docx").open("rb") as handle:
            self.client.post(self.url + "reimport/", {"manuscript": handle, "confirm": "on"})
        self.assertTrue(workflow.load_round(self.folder, 2)["proof_only"])  # imported again, it stays for the proof only

    def test_the_checks_screen_groups_findings_and_shows_your_part(self):
        self.confirm(self.automatic())
        workflow.run_checks(self.folder, 1)
        page = self.client.get(self.url)
        self.assertContains(page, '<li class="group-title">In-text citations that are not in the reference list')
        self.assertContains(page, "Already checked, so no need to look again")  # the final skim says what to skip
        self.assertContains(page, 'class="zoomable"')                           # the figures, to enlarge
        self.assertContains(page, "<title>EJDH Review | Checks</title>", html=False)
        self.assertContains(self.client.get(self.url + "run/"), "Go through the checks ›")

    def test_open_keeps_the_page_where_it_is(self):
        with mock.patch("review.views.subprocess.Popen") as popen, mock.patch("review.views.os.startfile", create=True) as startfile:
            answer = self.client.post(self.url + "open/", {"name": "materials/manuscript-v1.docx"}, HTTP_X_REQUESTED_WITH="fetch")
        self.assertEqual(answer.status_code, 204)  # no redirect, so the slide on screen stays
        self.assertEqual(popen.call_count + startfile.call_count, 1)  # os.startfile on Windows, open or xdg-open elsewhere

    def test_media_serves_the_pictures_only(self):
        self.assertEqual(self.client.get(self.url + "media/image1.png").status_code, 200)
        self.assertEqual(self.client.post(self.url + "open/", {"name": "../x"}).status_code, 404)
        self.assertEqual(self.client.get(self.url + "media/nothing.png").status_code, 404)

    def with_turnitin(self, number=1, name="manuscript.docx"):
        """The version imported again, now with a Turnitin report, and its checks run."""
        root = Path(self.temp.name)
        project.add_round(self.folder, manuscript_docx(root, name), title_page_docx(root), None,
                          turnitin_pdf(root, TURNITIN_LINES), number=number)
        workflow.forget(self.folder, number)
        self.confirm(self.automatic(number))
        workflow.run_checks(self.folder, number)
        return workflow.load_round(self.folder, number)

    def text_of(self, report_file):
        made = Document(report_file)
        cells = (c.text for t in made.tables for r in t.rows for c in r.cells)
        return "\n".join(p.text for p in made.paragraphs) + "\n" + "\n".join(cells)

    def test_the_plagiarism_check_lists_every_match_and_the_reviewer_can_restore_one(self):
        data = self.with_turnitin()
        findings = data["automated"]["results"]["X02"]["findings"]
        x02 = next(c for c in workflow.active_criteria() if c["id"] == "X02")
        self.assertEqual(len(workflow.outcome(x02, data)["points"]), 1)  # the 18 words; the others marked by the app
        page = self.client.get(self.url)
        self.assertContains(page, "Every passage Turnitin marked, in the order of the manuscript")
        self.assertContains(page, "8 words, 15 or fewer: marked by the app")
        self.assertContains(page, 'data-by-app="1"', count=3)
        self.assertContains(page, "<mark>Among older adults, physical activity is often low</mark>", html=False)
        self.assertContains(page, "Did you go through the whole list, also the matches marked by the app?")
        short = findings[0]["key"]  # the reviewer restores the match of 8 words
        self.client.post(self.url + "save/", json.dumps({"manual": {}, "dismissed": {}, "kept": [short]}),
                         content_type="application/json")
        data = workflow.load_round(self.folder, 1)
        self.assertEqual(data["kept"], [short])
        self.assertEqual(len(workflow.outcome(x02, data)["points"]), 2)
        made = self.text_of(report.write(self.folder, 1, project.metadata(self.folder), datetime(2026, 12, 3, 10, 0)))
        self.assertIn("Plagiarism: text taken from other sources is quoted and cited", made)
        self.assertIn("closely matches the web page www.example.org, without quotation marks or a citation", made)
        self.assertNotIn("Brandt and Clay (2006) describe", made)  # quoted and cited: marked by the app
        self.assertIn("uploaded to Turnitin under Tilburg University's licence, with storing turned off", made)
        self.assertNotIn("turnitin", made.split("At a glance")[0].lower())  # not among the files checked
        self.assertNotIn("10%", made)  # no similarity percentage for the author(s)
        project.add_round(self.folder, manuscript_docx(Path(self.temp.name), "v2.docx"), None)
        data = self.with_turnitin(2, "v2.docx")  # the restore is remembered in the next version
        self.assertEqual(data["kept"], [short])
        self.assertEqual(len(workflow.outcome(x02, data)["points"]), 2)

    def test_without_a_turnitin_report_nothing_is_said_about_plagiarism(self):
        self.confirm(self.automatic())
        workflow.run_checks(self.folder, 1)
        data = workflow.load_round(self.folder, 1)
        x02 = next(c for c in workflow.active_criteria() if c["id"] == "X02")
        self.assertFalse(workflow.applies(x02, data))
        self.assertTrue(workflow.outcome(x02, data)["done"])  # holds nothing back, never "not run"
        self.assertContains(self.client.get(self.url), "No plagiarism report imported for this version")
        self.assertContains(self.client.get(self.url + "export/"), "No plagiarism report imported for this version")
        made = self.text_of(report.write(self.folder, 1, project.metadata(self.folder), datetime(2026, 12, 3, 10, 0)))
        for word in ("lagiaris", "Integrity", "Turnitin"):
            self.assertNotIn(word, made)

    def test_a_version_checked_before_the_plagiarism_check_keeps_its_status(self):
        self.confirm(self.automatic())
        workflow.run_checks(self.folder, 1)
        data = workflow.load_round(self.folder, 1)
        del data["automated"]["results"]["X02"]  # as 0.2.1 saved it
        data["manual"] = {c["id"]: {"outcome": "ok", "points": []} for c in workflow.active_criteria()
                          if c["checked"] != "automated" and c["id"] != "X02"}
        workflow.save_round(self.folder, 1, data, datetime.now())
        self.assertEqual(workflow.status(self.folder), (5, "Manual checks done"))
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_the_report_links_to_the_criteria_only_when_switched_on(self):
        self.confirm(self.automatic())
        workflow.run_checks(self.folder, 1)
        made = self.text_of(report.write(self.folder, 1, project.metadata(self.folder), datetime(2026, 12, 3, 10, 0)))
        self.assertIn("follow fixed rules and ran on the reviewer's computer", made)
        real = report.load_review()
        on = {**real, "report": {**real["report"], "link_to_criteria": True}}
        with mock.patch("review.report.load_review", return_value=on):
            made = self.text_of(report.write(self.folder, 1, project.metadata(self.folder), datetime(2026, 12, 3, 11, 0)))
        self.assertIn("follow fixed rules, published in full at https://", made)

    def test_import_this_version_again_starts_the_version_over(self):
        self.confirm(self.automatic())
        workflow.run_checks(self.folder, 1)
        self.assertContains(self.client.get(self.url), "Import this version again")
        form = self.client.get(self.url + "reimport/")
        self.assertContains(form, "This replaces version 1: its files, the linked components, the results of the checks, "
                                  "your dismissals and your points. It cannot be undone.")
        root = Path(self.temp.name)
        with manuscript_docx(root, "again.docx").open("rb") as m:
            refused = self.client.post(self.url + "reimport/", {"manuscript": m})  # the confirmation is not ticked
        self.assertContains(refused, "This field is required")
        self.assertTrue(workflow.review_file(self.folder, 1).exists())
        with manuscript_docx(root, "again.docx").open("rb") as m, turnitin_pdf(root, TURNITIN_LINES).open("rb") as t:
            done = self.client.post(self.url + "reimport/", {"manuscript": m, "turnitin": t, "confirm": "on"})
        self.assertEqual(done.status_code, 302)
        round_ = project.rounds(self.folder)[0]
        self.assertEqual((len(project.rounds(self.folder)), round_.title_page, round_.turnitin.name),
                         (1, None, "turnitin-v1.pdf"))
        self.assertFalse(workflow.review_file(self.folder, 1).exists())
        self.assertFalse(workflow.components_file(self.folder, 1).exists())
        self.assertEqual(project.metadata(self.folder)["title"], "A feasibility trial")  # the details stay
        self.assertEqual(workflow.status(self.folder)[0], 2)

    def test_a_version_with_an_exported_report_is_closed(self):
        self.confirm(self.automatic())
        workflow.run_checks(self.folder, 1)
        report.write(self.folder, 1, project.metadata(self.folder), datetime(2026, 12, 3, 10, 0))
        closed = ("A report or a proof with comments of version 1 exists, so this version is closed. "
                  "Import the new files as version 2 with Import revised version.")
        self.assertContains(self.client.get(self.url), closed)  # the greyed-out pill says why
        self.assertContains(self.client.get(self.url + "reimport/"), "A report or a proof with comments of version 1 exists")
        with manuscript_docx(Path(self.temp.name), "again.docx").open("rb") as m:
            self.client.post(self.url + "reimport/", {"manuscript": m, "confirm": "on"})
        self.assertTrue(workflow.review_file(self.folder, 1).exists())  # nothing changed

    def test_import_again_changes_nothing_while_a_file_is_open_elsewhere(self):
        with mock.patch("review.project.locked_files", return_value=["manuscript-v1.docx"]), \
                manuscript_docx(Path(self.temp.name), "again.docx").open("rb") as m:
            answer = self.client.post(self.url + "reimport/", {"manuscript": m, "confirm": "on"})
        self.assertContains(answer, "manuscript-v1.docx is open in another program, so nothing was changed.")
        self.assertEqual(project.read_json(self.folder / "about" / "names.json")["manuscript-v1.docx"], "manuscript.docx")

    def test_the_report_file_is_named_after_the_journal_the_authors_and_the_version(self):
        project.save_metadata(self.folder, {**project.metadata(self.folder), "authors": "Doe et al."}, datetime.now())
        self.confirm(self.automatic())
        workflow.run_checks(self.folder, 1)
        made = report.write(self.folder, 1, project.metadata(self.folder), datetime(2026, 12, 4, 10, 36))
        self.assertEqual(made.name, "EJDH - Doe et al. - version 1 - 2026-12-04 10.36.docx")
        self.assertEqual(project.reports(self.folder, 1), [made])
        self.assertContains(self.client.get(self.url + "export/"), "EJDH - Doe et al. - version 1 - 2026-12-04 10.36.docx")
        self.assertEqual(report.file_name("EJDH", 'Doe: "x"/y.. et al.', 2, datetime(2026, 12, 4, 9, 5)),
                         "EJDH - Doe xy. et al. - version 2 - 2026-12-04 09.05.docx")  # nothing Windows refuses
