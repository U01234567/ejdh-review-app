"""The automated checks: one function per `check` name in criteria.toml, pure, with no Django and no network
of their own (the three that look things up ask review.lookup; the plagiarism check reads the Turnitin report the
editorial assistant imported).

Every check gets a Context and the criterion it runs for, and returns {"findings": [...], "notes": [...]}.
A finding is {"text": what the authors need to know, "where": where it is (optional)} and becomes a point
to address (required criteria) or a reminder (optional ones), unless the reviewer dismisses it. Notes are
for the reviewer only: what the app saw, so the manual half of a "both" criterion takes seconds.
"""

from dataclasses import dataclass, field
from pathlib import Path

from review.components import main_text, reference_entries, text_of
from review.manuscript import Manuscript, Para

from . import figures, file, plagiarism, references, text, title_page


@dataclass
class Context:
    manuscript: Manuscript
    title_page: Manuscript | None
    components: dict
    lookup: object = None          # review.lookup.Lookup, or None when a check may not go online
    settings: dict = field(default_factory=dict)
    progress: object = None        # progress(done, total, what) for the slow, online checks; may be None
    supplementary: Manuscript | None = None  # read by the supplementary check only, and only for its labels
    turnitin: Path | None = None   # the Turnitin report (PDF) imported with the version, read by the plagiarism check

    @property
    def source(self) -> Manuscript:
        """Where title-page things live: the separate title page when there is one."""
        return self.title_page or self.manuscript

    @property
    def body(self) -> list[Para]:
        return main_text(self.manuscript, self.components)

    @property
    def references(self) -> list[Para]:
        return reference_entries(self.manuscript, self.components)

    def report_progress(self, done: int, total: int, what: str) -> None:
        if self.progress:
            self.progress(done, total, what)

    def component_text(self, name: str) -> str:
        entry = self.components["components"].get(name, {})
        where = self.title_page if entry.get("on_title_page") and self.title_page else self.manuscript
        return text_of(where, entry)


CHECKS = {
    "components": file.components, "fonts": file.fonts, "tracked_changes": file.tracked_changes,
    "highlighting": file.highlighting, "links": file.links,
    "authors": title_page.authors, "orcid": title_page.orcid, "email": title_page.email,
    "statements": title_page.statements, "anonymisation": title_page.anonymisation,
    "review_links": title_page.review_links,
    "keywords": text.keywords, "title_case": text.title_case, "decimals": text.decimals,
    "p_values": text.p_values, "spelling_variant": text.spelling_variant,
    "capitalisation": text.capitalisation, "basic_slips": text.basic_slips, "placeholders": text.placeholders,
    "citations": references.citations, "reference_format": references.reference_format,
    "doi_format": references.doi_format, "references_lookup": references.references_lookup,
    "figure_refs": figures.figure_refs, "captions": figures.captions, "callouts": figures.callouts,
    "table_borders": figures.table_borders, "figure_images": figures.figure_images,
    "supplementary": figures.supplementary, "plagiarism": plagiarism.plagiarism,
}
ONLINE = {"orcid", "references_lookup", "links"}  # the checks that ask review.lookup
NEEDS_TURNITIN = {"plagiarism"}  # without a Turnitin report these do not apply to a version (docs/decisions.md)


TITLE_PAGE = {"authors", "orcid", "email"}           # read the title page (the manuscript when there is none)
BOTH_FILES = {"anonymisation", "review_links", "links"}  # read the title page and the manuscript


def read_from(name: str, context: Context, criterion: dict) -> list[str]:
    """The file name(s) a check reads, shown with its full result."""
    manuscript = context.manuscript.file.name
    title_page = context.title_page.file.name if context.title_page else None
    if name in TITLE_PAGE:
        return [title_page or manuscript]
    if name in BOTH_FILES:
        return [manuscript] + ([title_page] if title_page else [])
    if name == "statements":
        from review.checks.title_page import STATEMENT_OF
        entry = context.components["components"].get(STATEMENT_OF[criterion["id"]][0], {})
        return [title_page] if entry.get("on_title_page") and title_page else [manuscript]
    if name == "supplementary" and context.supplementary:
        return [manuscript, context.supplementary.file.name]
    if name == "plagiarism" and context.turnitin:
        return [context.turnitin.name, manuscript]
    return [manuscript]


def run(name: str, context: Context, criterion: dict) -> dict:
    """Run one check; a check that crashes becomes a finding for the reviewer, never a silent pass."""
    try:
        result = CHECKS[name](context, criterion)
    except Exception as error:  # noqa: BLE001 - the reviewer must see it, whatever it is
        return {"findings": [], "notes": [f"This check could not run ({type(error).__name__}: {error}). "
                                          "Please check this criterion by hand."], "failed": True}
    result.setdefault("findings", [])
    result.setdefault("notes", [])
    result["read_from"] = read_from(name, context, criterion)
    return result
