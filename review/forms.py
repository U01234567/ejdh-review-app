from django import forms

from review.project import METADATA_FIELDS


class ImportForm(forms.Form):
    manuscript = forms.FileField(label="Manuscript (.docx)")
    title_page = forms.FileField(label="Title page, if it is a separate file (.docx)", required=False)
    supplementary = forms.FileField(label="Supplementary materials, if there are any (.docx)", required=False)
    turnitin = forms.FileField(label="Plagiarism report from Turnitin, if you ran it (.pdf)", required=False)

    def clean_turnitin(self):
        """Only a PDF: the first bytes say so, whatever the file is called."""
        upload = self.cleaned_data["turnitin"]
        if upload:
            start = upload.read(5)
            upload.seek(0)
            if start != b"%PDF-":
                raise forms.ValidationError("This is not a PDF. In Turnitin, download the report as PDF and import that.")
        return upload


class ReimportForm(ImportForm):
    """The same files again, for the same version: everything of that version is replaced."""

    confirm = forms.BooleanField(
        label="I understand that this replaces the version and everything done for it, and that it cannot be undone.")


def text(placeholder: str, rows: int = 0) -> forms.Widget:
    """A text box with an example in it; rows > 0 gives a box of several lines."""
    if rows:
        return forms.Textarea(attrs={"rows": rows, "placeholder": placeholder})
    return forms.TextInput(attrs={"placeholder": placeholder})


class MetadataForm(forms.Form):
    """The help text of every field says how to fill it; the template adds "Required." or "Optional."."""

    ON_REPORT = ("title", "reviewer")  # printed on the review report
    OWN_REFERENCE = ("authors", "submission_number", "article_type")  # only for the overview in this app

    title = forms.CharField(
        label="Title", widget=text("Wearable sensors and wellbeing in older adults: a scoping review", 2),
        help_text="As on the title page. At the top of the report, so the author(s) see which manuscript it is about.")
    reviewer = forms.CharField(label="Your name", required=False, widget=text("Jane Doe"))
    authors = forms.CharField(
        label="Authors", required=False, widget=text("Doe et al."),
        help_text="As APA cites them, as on the journal platform: “Doe”, “Doe & Smith” or “Doe et al.”. They go in "
                  "the report's file name and in the overview; change them here at any time.")
    submission_number = forms.CharField(
        label="Submission number", required=False, widget=text("1234"),
        help_text="The number on the journal platform.")
    article_type = forms.ChoiceField(label="Article type", required=False, help_text="As chosen on the journal platform.")

    def __init__(self, article_types: list[str], signature: str, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["article_type"].choices = [("", "—")] + [(t, t) for t in article_types]
        self.fields["reviewer"].help_text = (
            f"Shown small at the top of the report, next to the date. The report is always signed "
            f"“{signature}”; if you leave this empty, only that signature is shown.")

    def on_report(self) -> list:
        return [self[name] for name in self.ON_REPORT]

    def own_reference(self) -> list:
        return [self[name] for name in self.OWN_REFERENCE]

    def as_metadata(self) -> dict:
        return {field: self.cleaned_data[field] for field in METADATA_FIELDS}
