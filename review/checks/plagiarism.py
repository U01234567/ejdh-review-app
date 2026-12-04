"""X02, plagiarism: the Turnitin report the editorial assistant imported, turned into one list of passages.

Every match becomes a finding, in the order of the manuscript, with the sentence it stands in (from the Word file,
the matched words marked), the kind of match and its sources. Matches of a few words, and matches that are quoted
and cited, are marked "not a problem" by the app (auto_dismiss); the reviewer sees them all and can undo any mark.
Without a Turnitin report the check does not apply to the version (docs/decisions.md).
"""

import re

from review import turnitin

LIST = "Every passage Turnitin marked, in the order of the manuscript"  # the one list on the slide
SAYS = {  # per kind of match: what the passage lacks, what to do about it, and the heading of their list in the report
    "not cited or quoted": ("closely matches {source}, without quotation marks or a citation",
                            "Please put it in quotation marks with a citation, or put it in your own words.",
                            "Passages that closely match another source, without quotation marks or a citation: "
                            "please put each in quotation marks with a citation, or in your own words"),
    "missing quotations": ("is very close to the wording of {source}, but has no quotation marks",
                           "Please put it in quotation marks, or put it in your own words.",
                           "Passages very close to the wording of another source, without quotation marks: "
                           "please put each in quotation marks, or in your own words"),
    "missing citation": ("is in quotation marks, but has no citation for {source}", "Please add the citation.",
                         "Passages in quotation marks without a citation: please add the citation"),
    "cited and quoted": ("is quoted from {source} and cited", "", "Passages quoted from another source and cited"),
}
SOURCE_TYPES = {"internet": "the web page {name}", "publication": "the publication {name}",
                "submitted works": "a paper submitted to {name}", "crossref": "the publication {name}",
                "crossref posted content": "the posted work {name}"}
EXPECTED = (("Bibliography", True), ("Quoted Text", True), ("Cited Text", False), ("Small Matches", False))  # the team's settings


def plagiarism(context, criterion) -> dict:
    """X02: every passage the Turnitin report marks, in one list; short ones and quoted-and-cited ones marked by the app."""
    if context.turnitin is None:
        return {"findings": [], "notes": ["No plagiarism report imported for this version, so this check does not apply."]}
    try:
        report = turnitin.read(context.turnitin)
    except turnitin.NotRecognised as error:
        return {"findings": [], "turnitin": True, "failed": True, "notes": [
            {"you": True, "text": f"This Turnitin report was not recognised: {error}. The app read nothing from it. "
                                  "Open the report in Turnitin and go through the matches there."}]}
    limit = int(context.settings.get("plagiarism", {}).get("not_a_problem_up_to", 15))
    findings, rows = [], []
    for match in report["matches"]:
        where, passage, marks = locate(match, context)
        source = " and ".join(describe(report["sources"][n]) for n in match["sources"] if n in report["sources"]) or "another source"
        lacks, advice, group = SAYS[match["kind"]]
        prefix = f"{where[0].upper()}{where[1:]}: “"
        stop = "" if passage.endswith((".", "?", "!")) else "."  # the sentence already ends inside the quotation marks
        finding = {"text": f"This passage {where} {lacks.format(source=source)}: “{passage}”{stop} {advice}".strip(),
                   "group": group, "short": f"{prefix}{passage}” (matches {source})", "kind": match["kind"],
                   "marks": [[start + len(prefix), end + len(prefix)] for start, end in marks], "words": match["words"]}
        if match["kind"] == "cited and quoted":
            finding["auto_dismiss"] = "quoted and cited, marked by the app"
        elif match["words"] <= limit:
            finding["auto_dismiss"] = f"{match['words']} words, {limit} or fewer: marked by the app"
        findings.append(finding)
        rows.append([where, str(match["words"]), match["kind"], source, f"page {match['page']}"])
    notes = [f"Turnitin report about “{report['file']}”: overall similarity {report['overall']} "
             f"(left out by Turnitin: {', '.join(report['filtered']) or 'nothing'}). {len(findings)} matches; the app "
             f"marked {sum(bool(f.get('auto_dismiss')) for f in findings)} of them “not a problem” ({limit} words or "
             "fewer, or quoted and cited).",
             {"head": ["Where", "Words", "Kind of match", "Source", "In the Turnitin report"], "rows": rows}]
    warnings = [f"Turnitin {'did not leave out' if wanted else 'left out'} “{name}”: the team's settings "
                f"{'leave it out' if wanted else 'keep it in'} (About the checks, X02)."
                for name, wanted in EXPECTED if wanted != any(f.lower().startswith(name.lower()) for f in report["filtered"])]
    if warnings:
        notes.append({"you": True, "text": " ".join(warnings) + " Run Turnitin again with those settings, or go through this "
                                                                "list knowing it differs."})
    return {"findings": findings, "notes": notes, "turnitin": True, "in_order": LIST}


def describe(source: dict) -> str:
    """A source in words: "the web page www.example.org", "a paper submitted to <the institution Turnitin names>"."""
    return SOURCE_TYPES.get(source["type"].lower(), "{name}").format(name=source["name"])


def locate(match: dict, context) -> tuple[str, str, list[list[int]]]:
    """(where, the sentence(s) of the Word file the match stands in, the matched words as [start, end] in that text).

    The words from the first to the last highlighted one are looked for in the manuscript, then the title page; when
    they are not found (a word split differently, a table), the passage is given as Turnitin printed it (its page in the
    report is in the full result).
    """
    wanted = [(w.lower(), marked) for word, marked in match["tokens"] for w in re.findall(r"\w+", word)]
    for document, label in ((context.manuscript, ""), (context.title_page, "on the title page")):
        for paragraph in document.paragraphs if document else []:
            spans = [(m.group(0).lower(), m.start(), m.end()) for m in re.finditer(r"\w+", paragraph.text)]
            start = find(spans, [w for w, _ in wanted])
            if start is None:
                continue
            found = spans[start:start + len(wanted)]
            begin, end = sentence(paragraph.text, found[0][1], found[-1][2])
            marks = [[s - begin, e - begin] for (_, s, e), (_, marked) in zip(found, wanted) if marked]
            return label or heading_of(paragraph.index, context), paragraph.text[begin:end], merge(marks, paragraph.text[begin:end])
    return "in the manuscript", " ".join(word for word, _ in match["tokens"]), []


def find(spans: list, words: list[str]) -> int | None:
    """Where a run of words starts among a paragraph's words, or None."""
    n = len(words)
    return next((i for i in range(len(spans) - n + 1) if [s[0] for s in spans[i:i + n]] == words), None) if n else None


def sentence(text: str, start: int, end: int) -> tuple[int, int]:
    """The start and end of the whole sentence(s) around text[start:end]."""
    before = max(text.rfind(". ", 0, start), text.rfind("? ", 0, start), text.rfind("! ", 0, start))
    after = [i for i in (text.find(". ", end), text.find("? ", end), text.find("! ", end)) if i >= 0]
    return (before + 2 if before >= 0 else 0), (min(after) + 1 if after else len(text))


def merge(marks: list[list[int]], text: str) -> list[list[int]]:
    """Marks next to each other (only spaces or punctuation between them) become one mark."""
    merged = []
    for start, end in marks:
        if merged and not re.search(r"\w", text[merged[-1][1]:start]):
            merged[-1][1] = end
        else:
            merged.append([start, end])
    return merged


def heading_of(index: int, context) -> str:
    """Where a paragraph of the manuscript is, for the author(s): under which heading."""
    heading = next((h["text"] for h in reversed(context.components.get("headings", [])) if h["index"] <= index), "")
    return f"in the section “{heading}”" if heading else "at the start of the manuscript"
