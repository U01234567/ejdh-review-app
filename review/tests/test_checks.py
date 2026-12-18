"""Every automated check, proven on the fixture manuscript: each deliberate problem is found, and nothing else breaks."""

import tempfile
from pathlib import Path

from django.test import SimpleTestCase

from review import checks, components
from review.lookup import Lookup
from review.manuscript import Manuscript
from review.tests.fixtures import inline_title_page_docx, label_statements_docx, manuscript_docx, title_page_docx


def fake_fetch(url: str, headers: dict, timeout: float) -> dict:
    """Stands in for the internet: Crossref knows one DOI, ORCID knows one iD, one link is dead."""
    if "api.crossref.org/works/10.1234" in url:
        return {"code": 200, "final": url, "body": '{"message": {"title": ["Conducting semi-structured interviews"], '
                                                 '"author": [{"family": "Adler"}], "issued": {"date-parts": [[2015]]}, "DOI": "10.1234/x"}}'}
    if "api.crossref.org/works?" in url:
        return {"code": 200, "final": url, "body": '{"message": {"items": []}}'}
    if "pub.orcid.org" in url:
        return {"code": 200, "final": url, "body": '{"name": {"given-names": {"value": "Jane"}, "family-name": {"value": "Doe"}}}'}
    if "doi.org/api/handles" in url:
        return {"code": 200, "final": url, "body": '{"responseCode": 1}'}
    if "statistics-agency" in url:
        return {"code": 404, "final": url, "body": ""}
    return {"code": 200, "final": url, "body": "<html>ok</html>"}


class CheckTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.temp = tempfile.TemporaryDirectory()
        folder = Path(cls.temp.name)
        cls.manuscript = Manuscript(manuscript_docx(folder))
        cls.title_page = Manuscript(title_page_docx(folder))
        cls.found = components.find(cls.manuscript, cls.title_page)
        lookup = Lookup(folder / "lookups.json", {"service_seconds": 0, "site_seconds": 0}, fetch=fake_fetch)
        cls.context = checks.Context(cls.manuscript, cls.title_page, cls.found, lookup)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()
        super().tearDownClass()

    def run_check(self, name: str, criterion_id: str = "") -> dict:
        return checks.run(name, self.context, {"id": criterion_id})

    def texts(self, name: str, criterion_id: str = "") -> str:
        return "\n".join(f["text"] for f in self.run_check(name, criterion_id)["findings"])

    def test_components_are_found_from_word_headings(self):
        comps = self.found["components"]
        for name in ("title", "abstract", "keywords", "main text", "references", "figure captions", "table captions"):
            self.assertTrue(comps[name]["found"], name)
        self.assertEqual(comps["references"]["how"], "found automatically")
        self.assertTrue(comps["funding"]["on_title_page"])

    def test_headings_by_styling_when_word_styles_are_missing(self):
        with tempfile.TemporaryDirectory() as temp:
            from docx import Document
            document = Document()
            document.add_paragraph("A title of a manuscript here")
            document.add_paragraph("ABSTRACT").runs[0].bold = True
            document.add_paragraph("Some abstract text.")
            document.add_paragraph("Participants").runs[0].bold = True
            document.add_paragraph("Twenty people. (Doe, 2020)")
            document.add_paragraph("References").runs[0].bold = True
            document.add_paragraph("Doe, J. (2020). A paper. Journal, 1(1), 1–2.")
            file = Path(temp) / "plain.docx"
            document.save(file)
            found = components.find(Manuscript(file), None)
        self.assertEqual([h["text"] for h in found["headings"]], ["ABSTRACT", "Participants", "References"])
        self.assertEqual([h["level"] for h in found["headings"]], [1, 2, 2])
        self.assertTrue(found["components"]["references"]["found"])

    def test_the_reviewers_assignment_overrides_the_automatic_one(self):
        references = self.found["assigned"]["references"][0]
        found = components.find(self.manuscript, self.title_page, {"acknowledgements": [references]}, ["abstract"])
        self.assertFalse(found["components"]["abstract"]["found"])
        self.assertEqual(found["components"]["abstract"]["how"], "marked as missing in report")
        self.assertEqual(found["components"]["acknowledgements"]["how"], "linked by you")
        self.assertFalse(found["components"]["references"]["found"])  # its heading now belongs to the acknowledgements


    def test_missing_in_report_is_a_point_and_empty_is_not(self):
        found = components.find(self.manuscript, self.title_page, {}, ["abstract", "funding"])  # everything else left empty
        context = checks.Context(self.manuscript, self.title_page, found)
        result = checks.run("components", context, {"id": "G32"})
        self.assertEqual([f["text"] for f in result["findings"]],
                         ["The manuscript has no abstract; please add it.", "The manuscript has no funding statement; please add it."])
        self.assertIn(["Main text", "left empty in step 3: the checks that read it skip it, the report says nothing"],
                      result["notes"][1]["rows"])
        self.assertEqual(checks.run("statements", context, {"id": "G13"})["findings"], [])  # reported once, under G32

    def test_main_text_runs_up_to_the_next_component(self):
        main = self.found["components"]["main text"]
        self.assertEqual(sorted(self.found["assigned"]["main text"]), self.found["assigned"]["main text"])
        self.assertEqual(main["end"], self.found["assigned"]["references"][0] - 1)

    def test_authors_and_affiliations(self):
        self.assertIn("Jane A. Doe has 3 affiliations", self.texts("authors"))
        table = self.run_check("authors")["notes"][-1]
        self.assertEqual([(a["name"], a["count"], a["bad"]) for a in table["authors"]], [("Jane A. Doe", 3, True), ("John Smith", 1, False)])
        self.assertEqual(table["authors"][1]["items"][0]["text"], "School of Health, Another University, Belgium")
        without = checks.Context(self.manuscript, None, self.found, self.context.lookup)  # an anonymised file alone
        self.assertEqual([f["text"] for f in checks.run("authors", without, {"id": "G08"})["findings"]],
                         ["No author line was found on the title page."])  # not every sentence with a comma as a name

    def test_contributions_are_matched_to_the_author_list(self):
        result = self.run_check("statements", "G10")
        self.assertEqual(result["notes"][-1]["rows"], [["Jane A. Doe", "Jane A. Doe", "matched"], ["John Smith", "John Smith", "matched"]])
        self.assertEqual(result["read_from"], ["title-page.docx"])
        from review.checks.title_page import same_person
        self.assertGreater(same_person("Daiel J A Rowan", "Daniel J A Rowan"), 0.75)  # a typo in a name
        self.assertLess(same_person("Jane Roe", "John Smith"), 0.75)

    def test_orcid_checksum_lookup_and_missing(self):
        result = self.run_check("orcid")
        self.assertIn(["Jane A. Doe", "0000-0002-1825-0097", "exists", "Jane Doe"], result["notes"][1]["rows"])
        self.assertIn("If John Smith has an ORCID iD", self.texts("orcid"))
        from review.lookup import orcid_checksum_ok
        self.assertTrue(orcid_checksum_ok("0000-0002-1825-0097"))
        self.assertFalse(orcid_checksum_ok("0000-0002-1825-0098"))

    def test_email(self):
        self.assertEqual(self.run_check("email")["findings"], [])
        self.assertEqual(self.run_check("email")["notes"][0]["rows"], [["jane.doe@example.org"]])

    def test_statements(self):
        self.assertEqual(self.texts("statements", "G10"), "")
        self.assertIn("No ai use statement", self.texts("statements", "G11"))
        self.assertEqual(self.texts("statements", "G12"), "")
        self.assertIn("[REDACTED]", self.texts("statements", "G13"))
        self.assertIn("Name of Ethics Board", self.texts("statements", "G14"))

    def test_anonymisation_and_review_links(self):
        self.assertIn("“XXX” in the manuscript", self.texts("anonymisation"))
        self.assertIn("view_only", self.texts("review_links"))

    def test_keywords(self):
        self.assertEqual(self.texts("keywords"), "")
        self.assertIn("4 keywords", self.run_check("keywords")["notes"][0])

    def test_fonts(self):
        text = self.texts("fonts")
        self.assertIn("with these exceptions: Times 12 pt in the body", text)
        self.assertNotIn("Times New Roman” is used", text)

    def test_title_case(self):
        self.assertIn("“Study design and procedure” → “Study Design and Procedure”", self.texts("title_case"))
        self.assertNotIn("feasibility trial", self.texts("title_case"))  # the title is not a heading
        self.assertNotIn("Introduction", self.texts("title_case"))

    def test_decimals_and_p_values(self):
        self.assertIn("“3.456” has 3 decimals", self.texts("decimals"))
        p_text = self.texts("p_values")
        self.assertIn("“p = 0.05”: leading zero", p_text)
        self.assertIn("“p = .0001”: 4 decimals", p_text)
        self.assertNotIn(".003", p_text)
        result = self.run_check("p_values", "G20")
        read = result["notes"][1]["rows"]
        self.assertIn(["table 1, p column", ".123", "✓"], read)  # the p column of a table is read too
        self.assertIn(["paragraph 9", "p = .003", "✓"], read)   # every p-value is shown, right or not
        self.assertEqual(result["notes"][2]["you"], True)        # the tables go under Your check
        decimals = self.run_check("decimals", "G19")["notes"][1]["rows"]
        self.assertTrue(any("3.456 ⚠" in row[1] for row in decimals))

    def test_citations_both_directions(self):
        text = self.texts("citations")
        self.assertIn("The in-text citation “Unknown, 2001” is not in the reference list", text)
        result = self.run_check("citations", "X04")
        self.assertEqual({f["group"] for f in result["findings"]},
                         {"In-text citations that are not in the reference list",
                          "References in the reference list that are not cited in the text",
                          "Two sets of brackets in a row (APA 7 puts them in one: “(QL-12; Green & Whitfield, 1992)”)"})
        self.assertIn(["Statistics Agency. (2017)", "never"], result["notes"][2]["rows"])
        self.assertIn("Statistics Agency", text)  # in the list, never cited
        self.assertNotIn("Adler", text)
        self.assertNotIn("Brandt", text)

    def test_reference_format_and_doi_format(self):
        self.assertEqual(self.texts("reference_format"), "")
        doi_text = self.texts("doi_format")
        self.assertIn("written as 'doi:'", doi_text)
        self.assertIn("bare DOI", doi_text)

    def test_references_lookup(self):
        text = self.texts("references_lookup")
        self.assertIn("Could not confirm “Jones", text)
        self.assertNotIn("Adler", text)

    def test_links(self):
        text = self.texts("links")
        self.assertIn("https://research.example.org/statistics-agency leads to a page that does not exist", text)
        self.assertNotIn("HTTP", text)  # plain words, no codes
        self.assertIn("The link text https://www.example.org/scale leads to https://www.example.org/other?utm_source=chatgpt.com.", text)
        self.assertIn("contains a tag added by ChatGPT (utm_source=chatgpt.com); please remove it.", text)
        you = self.run_check("links", "X05")["notes"][-1]
        self.assertTrue(you["you"])
        self.assertIn("https://osf.io/abcde/?view_only=12345", [row[0] for row in you["rows"]])  # a data link to open yourself

    def test_figures_and_tables(self):
        refs = self.texts("figure_refs")
        self.assertIn("Table 2 is not referred to", refs)
        self.assertIn("refers to table 3, which does not exist", refs)
        callouts = self.texts("callouts")
        self.assertIn("No callout line “[Table 2 here]”", callouts)
        self.assertNotIn("sit before the references", callouts)  # they are at the end, as they should be
        self.assertIn("Table 1 has vertical lines", self.texts("table_borders"))
        self.assertIn("only 2 pixels wide", self.texts("figure_images"))

    def test_language(self):
        spelling = self.texts("spelling_variant")
        self.assertIn("behaviour (1x) next to color (1x)", spelling)
        self.assertNotIn("labor", spelling)       # "laboratory" is not American "labor"
        self.assertNotIn("randomised", spelling)  # -ise and -ize are both British
        self.assertIn("Mhealth", self.texts("capitalisation"))
        slips = self.run_check("basic_slips", "X13")["findings"]
        self.assertEqual(slips[0]["group"], "Words typed twice")
        self.assertIn("“the the” in: …", slips[0]["short"])  # with its passage, so the author can find it

    def test_revision_leftovers(self):
        self.assertIn("1 insertions", self.texts("tracked_changes"))
        self.assertIn("highlighted (yellow): “[Table 1 here]”", self.texts("highlighting"))
        self.assertIn("Error! Reference source not found", self.texts("placeholders"))

    def test_a_crashing_check_is_reported_not_hidden(self):
        checks.CHECKS["broken"] = lambda context, criterion: 1 / 0
        try:
            result = checks.run("broken", self.context, {"id": "T00"})
        finally:
            del checks.CHECKS["broken"]
        self.assertTrue(result["failed"])
        self.assertIn("could not run", result["notes"][0])

    def test_lookup_paces_caches_and_backs_off(self):
        calls = []

        def counting(url, headers, timeout):
            calls.append(url)
            if len(calls) == 1:
                return {"code": 429, "final": url, "body": "", "retry_after": "0"}
            return {"code": 200, "final": url, "body": '{"responseCode": 1}'}

        with tempfile.TemporaryDirectory() as temp:
            lookup = Lookup(Path(temp) / "cache.json", {"service_seconds": 0, "site_seconds": 0}, "x@y.org", fetch=counting)
            self.assertEqual(lookup.link("https://doi.org/10.1/abc")["status"], "works")
            self.assertEqual(lookup.link("https://doi.org/10.1/abc")["status"], "works")
            self.assertEqual(len(calls), 2)  # one 429 and one answer; the second question came from the cache
            self.assertIn("mailto:x@y.org", lookup.agent)
            self.assertTrue((Path(temp) / "cache.json").exists())


class PlainWordsTests(SimpleTestCase):
    def test_link_failures_in_plain_words(self):
        from review.checks.file import plain_reason
        self.assertEqual(plain_reason({"status": "fails", "code": 0, "error": "<urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] "
                                       "certificate verify failed: certificate has expired>"}, "https://x.org"),
                         "leads to a site whose security certificate is not valid, so browsers warn readers away")
        self.assertIn("DOI that does not exist", plain_reason({"status": "fails", "code": 404, "doi": "does not exist"},
                                                              "https://doi.org/10.5555/0000000000"))

    def test_a_doi_unknown_to_the_registry_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            lookup = Lookup(Path(temp) / "cache.json", {"service_seconds": 0, "site_seconds": 0},
                            fetch=lambda url, headers, timeout: {"code": 404, "final": url, "body": ""})
            self.assertEqual(lookup.link("https://doi.org/10.5555/0000000000")["status"], "fails")

    def test_a_missing_doi_needs_the_same_first_author_and_year(self):
        from review.checks.references import parse_entry, same_work
        entry = parse_entry("Adler, W. C. (2015). Conducting semi-structured interviews. Handbook, 492–505.")
        self.assertTrue(same_work(entry, {"authors": ["Adler"], "year": 2015}))
        self.assertFalse(same_work(entry, {"authors": ["Adler"], "year": 2019}))
        self.assertFalse(same_work(entry, {"authors": ["Smith"], "year": 2015}))

    def test_narrative_citations_and_year_letters(self):
        from types import SimpleNamespace
        from review.checks.references import citations_in, matching_entry, parse_entry
        cited = citations_in([SimpleNamespace(text="As Hill and colleagues (2021) showed, and as in (Evans et al., 2016b).")])
        self.assertIn(("hill", "2021"), [(k, y) for k, y, _ in cited])
        entries = [parse_entry("Evans, S. M., & Chen, C. L. (2016a). One. Journal, 1, 1."),
                   parse_entry("Evans, S. M., & Lund, G. A. (2016b). Two. Journal, 2, 2.")]
        self.assertEqual(matching_entry(("evans", "2016b", ""), entries)["year"], "2016b")
        office = [parse_entry("Survey Research Office. (2022). A web page. https://www.example.org")]
        for key, matches in (("survey research office", True), ("survey", True), ("surney research office", False),
                             ("research office", False), ("office", False)):
            self.assertEqual(bool(matching_entry((key, "2022", ""), office)), matches, key)
        self.assertTrue(matching_entry(("berg", "2020", ""), [parse_entry("van der Berg, A. (2020). One. Journal, 1, 1.")]))
        self.assertTrue(matching_entry(("van der berg", "2020", ""), [parse_entry("Berg, A. van der (2020). One. Journal, 1, 1.")]))

    def test_a_reference_with_a_full_date_and_a_shortened_author_list(self):
        from review.checks.references import cut, parse_entry
        for text, first, year in (("Statistics Agency (2026, May 4). A web page. https://www.example.org", "statistics agency", "2026"),
                                  ("Evans, S. M., & Lund, G. A. (2025a, May 4). A preprint. https://doi.org/10.5555/x", "evans", "2025a")):
            entry = parse_entry(text)
            self.assertEqual((entry["first"], entry["year"], entry["rest"][:2]), (first, year, "A "))
        self.assertEqual(cut("Evans, S. M., Lund, G. A., Chen, C. L., & Hill, P. Q.", 40), "Evans, S. M., Lund, G. A., Chen, C. L. …")
        self.assertEqual(cut("Evans, S. M.", 40), "Evans, S. M.")

    def test_in_text_citations_written_as_apa_7(self):
        from review.checks.references import apa_slips, parse_entry
        hollis = parse_entry("Hollis, J. A. (2023). One study. Journal, 1, 1.")
        two = parse_entry("Miller, A. B., & van Dijk, C. (2021). Two authors. Journal, 2, 2.")
        three = parse_entry("Jones, M., Morris, J., & Dekker, F. (2018). Three authors. Journal, 3, 3.")
        garcia = parse_entry("García, P. (2020). An accent. Journal, 4, 4.")

        def slips(written, entry):
            return " | ".join(f"{group}: {detail}" for group, detail in apa_slips(written, entry))
        self.assertIn("without a comma between author and year", slips("Hollis 2023, 2025", hollis))
        self.assertIn("the reference has 2 authors", slips("Miller et al., 2021", two))
        self.assertIn("the reference has 2 authors", slips("Miller, 2021", two))
        self.assertIn("the reference has 3 authors", slips("Jones, Morris, & Dekker, 2018", three))
        self.assertIn("“and” inside brackets", slips("Miller and van Dijk, 2021", two))
        self.assertIn("“&” in running text", slips("Miller & van Dijk (2021)", two))
        self.assertIn("the reference list has “García”", slips("Garcia, 2020", garcia))
        for written, entry in (("Hollis, 2023", hollis), ("Hollis (2023, 2025)", hollis), ("Miller & van Dijk, 2021", two),
                               ("Miller and van Dijk (2021)", two), ("Jones et al., 2018", three),
                               ("Jones and colleagues (2018)", three), ("García, 2020", garcia)):
            self.assertEqual(apa_slips(written, entry), [], written)

    def test_reference_titles_in_title_case_and_crossref_subtitles(self):
        from types import SimpleNamespace
        from review.checks.references import reference_format, title_match
        from review.lookup import describe
        entries = ["Adler, W. C. (2015). Conducting Semi-Structured Interviews With Older Adults. Handbook, 492–505.",
                   "Brandt, V., & Clay, V. (2006). Using thematic analysis in health: A practical guide for COVID research. Journal, 3(2), 77–101."]
        found = reference_format(SimpleNamespace(references=[SimpleNamespace(text=e, styled=[]) for e in entries]), {})["findings"]
        self.assertEqual([f["short"] for f in found], ["“Conducting Semi-Structured Interviews With Older Adults”"])
        nineteen = ", ".join(f"Author{chr(65 + i)}, J." for i in range(19))
        entries = ["Doe, J., Lee, K., Hill, P., ... & Smith, B. (2026). One study. Journal, 1, 1.",
                   f"{nineteen}, ... Smith, B. (2026). Two studies. Journal, 1, 1.",
                   "Lee, K. (2026). An Unusually Long Title That Keeps On Going Well Past Seventy Characters In Title Case. Journal, 1, 1."]
        found = reference_format(SimpleNamespace(references=[SimpleNamespace(text=e, styled=[]) for e in entries]), {})["findings"]
        self.assertEqual([f["group"][:31] for f in found], ["Author lists shortened with “…”", "Out of alphabetical order",
                                                            "Titles in Title Case (APA 7 use"])
        self.assertTrue(found[2]["short"].endswith(" …”"))  # cut between words, never inside one
        accented = f"{nineteen[:-len('AuthorS, J.')]}Åberg, Å."  # 19 authors, the last of them with an accented initial
        entries = [f"{accented}, {mark} Smith, B. (2026). Study {n}. Journal, 1, 1." for n, mark in enumerate(("...", ". . .", "…"))]
        self.assertEqual(reference_format(SimpleNamespace(references=[SimpleNamespace(text=e, styled=[]) for e in entries]), {})["findings"], [])
        found = reference_format(SimpleNamespace(references=[SimpleNamespace(text="Åberg, Å., Øst, Ø. (2026). Study. Journal, 1, 1.", styled=[])]), {})["findings"]
        self.assertEqual([f["group"][:28] for f in found], ["No '&' before the last autho"])  # two authors, both with an accented initial
        same = [f"Statistics Agency. ({year}). A page about a survey. https://www.example.org"
                for year in ("2026, May 4", "2025", "2025", "in press")]
        found = reference_format(SimpleNamespace(references=[SimpleNamespace(text=e, styled=[]) for e in same]), {})["findings"]
        self.assertEqual([f["short"] for f in found], ["“Statistics Agency. (2025)” after “Statistics Agency. (2026)”"])
        # Crossref keeps the part after the colon as a subtitle: the same work, however the reference writes it
        for written, title, subtitle in (
                ("Reaching the quiet participant: Ways of recruiting quiet, hard-to-reach, and isolated groups",
                 "Reaching the Quiet Participant", "Ways of Recruiting Quiet, Hard-to-Reach, and Isolated Groups"),
                ("The daily energy scale", "The Daily Energy Scale",
                 "Use With Patients With Long-Term Fatigue and Chronic Pain")):
            answer = describe({"title": [title], "subtitle": [subtitle]})
            self.assertGreaterEqual(title_match(written, answer), 0.6, written)
        self.assertLess(title_match("Using thematic analysis in health", describe({"title": ["Notes on reflexive analysis"]})), 0.5)

    def test_supplementary_materials_match_their_mentions(self):
        from types import SimpleNamespace
        from review.checks.figures import supplementary, supplementary_labels
        self.assertEqual([name for name, _ in supplementary_labels("see Tables S1–S3, Supplementary Figure 2, Appendix A and Table 4")],
                         ["Appendix A", "Table S1", "Table S2", "Table S3", "Figure S2"])
        manuscript = SimpleNamespace(text="Scores are in Supplementary Materials Table S1 and Table S3.\nSee Appendix A.\nAppendix A\nThe items.")
        files = SimpleNamespace(text="Table S1. Scores\nAll scores, see Table S9.\nTable S2. Never mentioned")
        result = supplementary(SimpleNamespace(manuscript=manuscript, supplementary=files), {})
        self.assertEqual([f["text"] for f in result["findings"]],
                         ["Table S2 is in the supplementary materials but is not referred to in the manuscript.",
                          "The manuscript refers to Table S3, which is not in the supplementary materials."])
        without = supplementary(SimpleNamespace(manuscript=manuscript, supplementary=None), {})["findings"]
        self.assertEqual([f["text"] for f in without], ["The manuscript refers to supplementary materials (Table S1, Table S3), "
                                                       "but we received no file with supplementary materials."])

    def test_language_reads_the_authors_own_words_only(self):
        from types import SimpleNamespace
        from review.checks.text import basic_slips, capitalisation, spelling_variant, unmatched_at
        body = [SimpleNamespace(index=0, text="The colour was noted (Ellis-Gray et al., 2015), as Gray (2019) found. Visit "
                                              "https://www.stepwell.example.org and StepWell, or mail info@Stepwell.example.org today.")]
        context = SimpleNamespace(body=body)
        self.assertEqual(spelling_variant(context, {})["findings"], [])   # "Gray" is a name, not American spelling
        self.assertEqual(capitalisation(context, {})["findings"], [])     # "stepwell" is in an address
        self.assertEqual(unmatched_at('He called it “feasible" and (see below'), (28, [(13, 22)]))
        quote = basic_slips(SimpleNamespace(body=[SimpleNamespace(index=0, text='He called it “feasible" today.')]), {})["findings"]
        self.assertEqual([f["text"] for f in quote], ['Quotation marks that do not match (opened with “ and closed with "), at: “feasible"'])

    def test_abbreviations_in_headings_and_bracketed_stand_ins(self):
        import re
        from review.checks.text import title_case_of
        from review.checks.title_page import STAND_INS
        self.assertEqual(title_case_of("Results of the RCT during COVID-19"), "Results of the RCT During COVID-19")
        self.assertTrue(any(re.search(p, "recruited in [City], [Country]") for p in STAND_INS))


class ShapesTests(SimpleTestCase):
    """Two other shapes manuscripts come in: the title page inside the manuscript, and statements on one line."""

    def shape(self, build) -> tuple:
        with tempfile.TemporaryDirectory() as temp:
            manuscript = Manuscript(build(Path(temp)))
        found = components.find(manuscript, None)
        context = checks.Context(manuscript, None, found, None)
        texts = {i: [f["text"] for f in checks.run(check, context, {"id": i})["findings"]]
                 for i, check in (("G10", "statements"), ("G11", "statements"), ("G12", "statements"), ("G13", "statements"),
                                  ("G14", "statements"), ("G17", "keywords"))}
        return manuscript, found, context, texts

    def test_the_title_page_inside_the_manuscript(self):
        manuscript, found, context, texts = self.shape(inline_title_page_docx)
        at = {p.text: p.index for p in manuscript.paragraphs}
        self.assertEqual([h for h in found["headings"] if h["text"] in ("NA", "* Corresponding author")], [])  # no headings
        self.assertEqual(found["automatic"]["main text"], [at["What Wearables Can Measure"], at["What Comes Next"]])  # Heading 2 only
        self.assertEqual(found["automatic"]["keywords"], [at["Keywords: sleep, wearables, ageing, sensors"]])  # after the abstract
        self.assertEqual(context.component_text("ethical approval"), "NA")
        self.assertEqual(texts, {i: [] for i in texts})  # every statement found, "JD" is Jane A. Doe, four keywords
        main = [p.text for p in components.main_text(manuscript, found)]
        self.assertIn("Sleep changes with age, and wearables promise to measure it at home.", main)  # no heading, still main text

    def test_statements_on_one_line_and_bold_headings(self):
        manuscript, found, context, texts = self.shape(label_statements_docx)
        at = {p.text.split(":")[0]: p.index for p in manuscript.paragraphs}
        for name, label in (("author contributions", "Author contributions"), ("ai use", "Disclosure about AI use"),
                            ("conflict of interest", "Statement on conflicts of interest"),
                            ("funding", "Funding"), ("ethical approval", "Ethics statement")):
            self.assertEqual(found["automatic"][name], [at[label]], name)
        self.assertEqual(context.component_text("funding"), "Funding: This paper had no funding.")
        self.assertEqual(checks.run("statements", context, {"id": "G13"})["notes"][0], "Found on its own line, starting “Funding:”.")
        self.assertEqual(found["automatic"]["main text"], [at["Introduction"], at["Helmet Rules"], at["Conclusion"]])
        self.assertEqual(texts, {i: [] for i in texts})  # a sole author, three keywords under a Keywords heading
