"""Checks on citations and the reference list (APA 7, author–date)."""

import re
import unicodedata
from difflib import SequenceMatcher

from review.lookup import DOI

YEAR = r"(?:\d{4}[a-z]?|n\.d\.|in press)"
# "(Smith, 2020)", "(Smith & Jones, 2020; Brown et al., 2019a)", "Smith et al. (2020)", "Smith and Jones (2020)"
PARENTHETICAL = re.compile(r"\(([^()]*?\b" + YEAR + r"[^()]*)\)")
NARRATIVE = re.compile(r"\b([A-Z][\w'’\-]+(?:,? (?:&|and) [A-Z][\w'’\-]+| et al\.?| and (?:colleagues|co-workers|coworkers))?) \(("
                       + YEAR + r"(?:[,;] ?" + YEAR + r")*)\)")
ENTRY = re.compile(r"^(?P<authors>.+?)\s*\(\s*(?P<year>" + YEAR + r")(?:,[^()]*)?\s*\)\.?\s*(?P<rest>.*)$", re.S)  # (2026, May 4) too
PARTICLES = ("van", "von", "de", "der", "den", "del", "da", "di", "le", "la", "du", "dos", "das", "ter", "ten")


def surname_key(name: str) -> str:
    """Lower-case surname with particles kept ('van der Berg'), spaces and diacritics simplified."""
    name = unicodedata.normalize("NFKD", re.sub(r"[’'`´]", "", name.strip())).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9 ]", "", name.lower()).replace("  ", " ").strip()


def cut(text: str, length: int) -> str:
    """The text, or its first words up to the length with " …", so a shortened list of authors shows it is shortened."""
    return text if len(text) <= length else text[:length].rsplit(" ", 1)[0].rstrip(",") + " …"


def parse_entry(text: str) -> dict | None:
    """Surname of the first author (or the group author), year, and the rest, for one list entry."""
    match = ENTRY.match(text.strip())
    if not match:
        return None
    authors = match.group("authors").strip().rstrip(",")
    first = re.split(r",|\s&\s|\sand\s", authors)[0].strip()
    first = first if first.lower().split()[0] not in PARTICLES or " " in first else first
    count = len(re.findall(r",\s*[^\W\d_]\.", authors)) or len(re.findall(r"\s&\s|\sand\s", authors)) + 1
    return {"first": surname_key(first), "surname": first.rstrip("."), "authors": authors, "year": match.group("year"),
            "year_plain": match.group("year")[:4], "rest": match.group("rest").strip(), "count": count,
            "group": "," not in authors}


def citations_in(paragraphs) -> list[tuple[str, str, str]]:
    """(surname key, year, as written) for every in-text citation recognised."""
    found = []
    for p in paragraphs:
        text = p.text
        for match in PARENTHETICAL.finditer(text):
            for part in re.split(r";", match.group(1)):
                part = re.sub(r"^(?:see|e\.g\.,?|cf\.|as cited in|also|but see)\s+", "", part.strip(), flags=re.I)
                years = re.findall(YEAR, part)
                names = re.split(YEAR, part)[0].strip(" ,")
                names = re.sub(r"\bet al\.?|&|\band\b", ",", names)
                first = names.split(",")[0].strip()
                if first and years and re.match(r"^[A-Z]", first):
                    for year in years:
                        found.append((surname_key(first), year, part.strip()))
        for match in NARRATIVE.finditer(text):
            first = re.split(r",? (?:&|and) | et al", match.group(1))[0]
            for year in re.findall(YEAR, match.group(2)):
                found.append((surname_key(first), year, match.group(0)))
    return found


def matching_entry(citation: tuple, entries: list[dict]) -> dict | None:
    """The reference an in-text citation points to, or None."""
    key, year, _ = citation
    for entry in entries:
        if entry["year"] != year and (entry["year_plain"] != year[:4] or (year[4:] and entry["year"][4:])):
            continue  # 2016a never matches 2016b; 2016 matches 2016a when the citation leaves the letter out
        if same_name(key.split(), entry["first"].split()):
            return entry
    return None


def same_name(cited: list[str], listed: list[str]) -> bool:
    """Whether a cited name (in words) is the first author in the list: the same, the same apart from particles ('Berg' for
    'van der Berg', 'van der Berg' for 'Berg, A. van der'), or its first words (a double surname or a group author).
    One shared word is never enough: 'Surney Research Office' is not 'Survey Research Office'."""
    def particles(words):
        return all(word in PARTICLES for word in words)
    return bool(cited and listed) and (
        cited == listed[-len(cited):] and particles(listed[:-len(cited)])
        or listed == cited[-len(listed):] and particles(cited[:-len(listed)])
        or cited == listed[:len(cited)] or listed == cited[:len(listed)])


def plain(name: str) -> str:
    """A name as it is compared letter by letter: accents kept, capitals and the kind of apostrophe ignored."""
    return unicodedata.normalize("NFC", name).replace("’", "'").casefold()


def apa_slips(written: str, entry: dict) -> list[tuple[str, str]]:
    """(group, what is wrong) for each APA 7 rule an in-text citation breaks, given the reference it points to."""
    narrative = written.endswith(")")  # "Smith et al. (2020)"; inside brackets it is "Smith et al., 2020"
    names = re.split(YEAR, written)[0].rstrip(" (")
    people = 0 if entry["group"] else entry["count"]
    et_al = bool(re.search(r"et al|colleagues|workers", names))
    first = re.split(r",|\s(?:&|and|et al)", names)[0].strip()
    slips = []
    if not narrative and not names.endswith(","):
        slips.append(("In-text citations without a comma between author and year (APA 7: “(Hollis, 2023)”)", ""))
    if people and et_al != (people >= 3) or people == 2 and not re.search(r"&|\band\b", names):
        slips.append(("In-text citations where “et al.” is not as in APA 7 (one or two authors are all named; three or more are "
                      "the first author and “et al.”)", f"the reference has {people} author{'s' if people > 1 else ''}"))
    if people and (narrative and "&" in names or not narrative and re.search(r"\band\b", names)):
        slips.append(("In-text citations with “and” inside brackets or “&” in running text (APA 7: “&” inside brackets, "
                      "“and” in running text)", ""))
    if surname_key(first) == entry["first"] and plain(first) != plain(entry["surname"]):
        slips.append(("In-text citations with a name spelled differently from the reference list",
                      f"the reference list has “{entry['surname']}”"))
    return slips


def citations(context, criterion) -> dict:
    """X04: every in-text citation is in the reference list, every reference is cited, and the citations are written as APA 7."""
    entries = [e for e in (parse_entry(p.text) for p in context.references) if e]
    read = context.body + [p for p in context.manuscript.paragraphs
                           if context.components["components"]["references"]["found"]
                           and p.index > (context.components["components"]["references"]["end"] or 0)]
    read += context.manuscript.paragraphs[:context.components["components"]["main text"]["start"] or 0]
    read += context.manuscript.tables  # tables and their notes cite too
    cited = citations_in(read)
    findings, seen, citation_rows, slips = [], set(), [], {}
    times = {id(e): 0 for e in entries}
    for key, year, written in cited:
        entry = matching_entry((key, year, written), entries)
        if entry is not None:
            times[id(entry)] += 1
            # Two references can share a first author and year: the one the citation fits best counts.
            same = [e for e in entries if matching_entry((key, year, written), [e])]
            for group, detail in min((apa_slips(written, e) for e in same), key=len):
                short = f"“{written[:60]}”" + (f": {detail}" if detail else "")
                slips[(group, written)] = {"text": f"{group}: {short}.", "group": group, "short": short}
        if (key, year) in seen:
            continue
        seen.add((key, year))
        citation_rows.append([written[:80], f"{entry['authors'][:50]} ({entry['year']})" if entry else "not in the reference list"])
        if entry is None:
            findings.append({"text": f"The in-text citation “{written[:60]}” is not in the reference list.",
                             "group": "In-text citations that are not in the reference list", "short": f"“{written[:60]}”"})
    uncited = 0
    for entry in entries:
        if not times[id(entry)]:
            uncited += 1
            findings.append({"text": f"The reference “{cut(entry['authors'], 50)} ({entry['year']})” is in the reference list but not cited in the text.",
                             "group": "References in the reference list that are not cited in the text",
                             "short": f"{cut(entry['authors'], 50)} ({entry['year']})"})
    for p in read:
        for match in re.finditer(r"\(([^()]*)\)\s*\(([^()]*)\)", p.text):
            if re.search(YEAR, match.group(1) + match.group(2)):
                group = "Two sets of brackets in a row (APA 7 puts them in one: “(QL-12; Green & Whitfield, 1992)”)"
                slips[(group, match.group(0))] = {"text": f"Two sets of brackets in a row: “{match.group(0)[:80]}”. APA 7 puts them in "
                                                          "one, with a semicolon.", "group": group, "short": f"“{match.group(0)[:80]}”"}
    findings += slips.values()
    notes = [f"{len(seen)} different in-text citations ({len(cited)} in all) and {len(entries)} references in the reference list: "
             f"{sum(r[1] == 'not in the reference list' for r in citation_rows)} citations without a reference, "
             f"{uncited} references never cited, {len(slips)} citations not written as APA 7.",
             {"head": ["In-text citation (first time written)", "Reference it matches"], "rows": citation_rows},
             {"head": ["Reference in the reference list", "Cited in the text"],
              "rows": [[f"{e['authors'][:60]} ({e['year']})", f"{times[id(e)]}x" if times[id(e)] else "never"] for e in entries]}]
    if not entries:
        notes.append("No references could be read; is the reference list under its own heading (step 3)?")
    return {"findings": findings, "notes": notes}


def reference_format(context, criterion) -> dict:
    """G21: the structural slips in APA 7 — missing parts, entries run together, order, '&' before the last author,
    an author list shortened with an ellipsis, titles in Title Case."""
    findings = []
    previous, before = "", None

    def flag(group, text, short):
        findings.append({"text": text, "group": group, "short": short})
    for p in context.references:
        entry = parse_entry(p.text)
        if not entry:
            flag("No year in brackets after the authors", f"No year in brackets after the authors: “{p.text[:70]}…”", f"“{p.text[:70]}…”")
            continue
        if len(entry["rest"]) < 15:
            flag("Title or source missing", f"Title or source missing: “{p.text[:70]}…”", f"“{p.text[:70]}…”")
        if len(re.findall(r"\(\d{4}[a-z]?\)\.", p.text)) > 1:
            flag("Two references that seem to run together", f"Two references seem to run together: “{p.text[:70]}…”", f"“{p.text[:70]}…”")
        listed = re.split(r"\.\s?\.\s?\.|…", entry["authors"])  # before and after an ellipsis: "...", ". . ." (APA's own) or "…"
        if len(listed) == 1 and entry["count"] > 1 and not entry["group"] and "&" not in entry["authors"]:
            flag("No '&' before the last author", f"No '&' before the last author: “{cut(entry['authors'], 70)}”", f"“{cut(entry['authors'], 70)}”")
        if len(listed) > 1 and (len(re.findall(r",\s*[^\W\d_]\.", listed[0])) != 19 or "&" in listed[1]):  # "Åberg, Å." counts too
            flag("Author lists shortened with “…” (APA 7 names all authors up to 20; with 21 or more, the first 19, “. . .” and the "
                 "last author, without “&”)", f"Author list shortened with “…”: “{cut(entry['authors'], 70)}”",
                 f"“{cut(entry['authors'], 70)}”")
        if previous and entry["first"] < previous and previous[:3] != entry["first"][:3]:
            flag("Out of alphabetical order", f"Out of alphabetical order: “{cut(entry['authors'], 50)}” comes after “{cut(previous, 30)}”",
                 f"“{cut(entry['authors'], 50)}” after “{cut(previous, 30)}”")
        if before and same_authors(entry, before) and year_order(entry["year"]) < year_order(before["year"]):
            label, earlier = f"{cut(entry['authors'], 40)} ({entry['year']})", f"{cut(before['authors'], 40)} ({before['year']})"
            flag("The same authors not ordered by year (APA 7: oldest first)", f"Not ordered by year: “{label}” comes after “{earlier}”",
                 f"“{label}” after “{earlier}”")
        previous, before = entry["first"], entry
        words = title_of(entry).split()
        long = [w.strip("“”\"'(),;:") for i, w in enumerate(words) if i and not words[i - 1].endswith(":")]
        long = [w for w in long if len(w) >= 4 and not w.isupper()]
        if len(long) >= 3 and all(w[0].isupper() for w in long):
            flag("Titles in Title Case (APA 7 uses sentence case: a capital only for the first word, the first word after a "
                 "colon, and names)", f"Title in Title Case: “{cut(title_of(entry), 70)}”", f"“{cut(title_of(entry), 70)}”")
    listing = [[{"text": t, "i": i, "b": b} for t, i, b in p.styled] for p in context.references]
    return {"findings": findings[:30], "notes": [f"{len(context.references)} references read.",
                                                 {"you": True, "kind": "references", "entries": listing,
                                                  "text": f"{len(context.references)} references, shown as in the Word file (italics and bold kept)."}]}


def same_authors(one: dict, other: dict) -> bool:
    """The same author(s) in the same order, whatever the spaces and punctuation."""
    return re.sub(r"\W", "", one["authors"].casefold()) == re.sub(r"\W", "", other["authors"].casefold())


def year_order(year: str) -> str:
    """A year as APA 7 orders works by the same authors: 'n.d.' first, then by year and letter, 'in press' last."""
    return {"n.d.": "0", "in press": "9999"}.get(year, year)


def doi_format(context, criterion) -> dict:
    """G22: DOIs as https://doi.org/… links; 'doi:', 'dx.doi.org' and bare DOIs are flagged."""
    findings, rows = [], []
    for p in context.references:
        text = p.text
        doi = DOI.search(text)
        if not doi:
            continue
        written = re.search(r"(?:https?://(?:dx\.)?doi\.org/|doi:\s*)?" + re.escape(doi.group(0)), text, re.I).group(0)
        if re.search(r"\bdoi:\s*10\.", text, re.I):
            problem = "written as 'doi:' instead of https://doi.org/…"
        elif "dx.doi.org" in text:
            problem = "dx.doi.org instead of https://doi.org/…"
        elif "http://doi.org" in text:
            problem = "http instead of https"
        elif "doi.org/" not in text:
            problem = "a bare DOI without https://doi.org/"
        else:
            problem = ""
        label = cut((parse_entry(text) or {}).get("authors", text), 40)
        rows.append([label, written, problem or "✓"])
        if problem:
            findings.append({"text": f"DOI {problem}: “{text[:60]}…”", "group": "DOIs not written as https://doi.org/ links",
                             "short": f"{label}: {written} ({problem})"})
    return {"findings": findings, "notes": [f"{len(rows)} of {len(context.references)} references give a DOI.",
                                            {"head": ["Reference", "DOI as written", "Result"], "rows": rows}]}


def title_of(entry: dict) -> str:
    """The title of a reference: what follows "(year). " up to the first full stop or question mark."""
    return re.split(r"[.?!]\s", entry["rest"], maxsplit=1)[0]


def title_match(title: str, answer: dict) -> float:
    """How alike a reference's title and Crossref's are. Crossref often keeps what follows the colon as a separate
    subtitle, so the best of three counts: title with title, title with title and subtitle, and the part before the
    colon with title."""
    return max(similar(title, answer["title"]), similar(title, f"{answer['title']} {answer.get('subtitle', '')}"),
               similar(title.split(":")[0], answer["title"]))


def similar(a: str, b: str) -> float:
    return SequenceMatcher(None, re.sub(r"\W+", " ", a.lower()), re.sub(r"\W+", " ", b.lower())).ratio()


def same_work(entry: dict, answer: dict) -> bool:
    """Crossref's match is the same work: the same first author and the same year, not only a similar title."""
    first = (answer.get("authors") or [""])[0]
    return bool(first) and surname_key(first).split()[-1] in entry["first"].split() and str(answer.get("year")) == entry["year_plain"]


def references_lookup(context, criterion) -> dict:
    """X03: every reference can be found online, by DOI through Crossref or by title; flags are questions."""
    if context.lookup is None:
        return {"findings": [], "notes": ["The app was not allowed online, so references were not looked up."]}
    findings, notes, rows, confirmed = [], [], [], 0
    for done, p in enumerate(context.references):
        context.report_progress(done, len(context.references), "references looked up")
        entry = parse_entry(p.text)
        if not entry:
            continue
        doi = DOI.search(p.text)
        title = title_of(entry)
        label = f"{cut(entry['authors'], 40)} ({entry['year']})"
        rows.append([label, ""])
        if doi:
            answer = context.lookup.doi(doi.group(0).rstrip(".,;)"))
            if answer["status"] == "not found":
                findings.append({"text": f"The DOI {doi.group(0)} does not exist: “{label}”.", "group": "DOIs that do not exist",
                                 "short": f"{label}: {doi.group(0)}"})
                rows[-1][1] = "DOI does not exist"
            elif answer["status"] == "could not check":
                rows[-1][1] = "could not be checked online"
            elif title_match(title, answer) < 0.5 and answer["title"]:
                findings.append({"text": f"The DOI {doi.group(0)} leads to a different work: “{answer['title'][:80]}” "
                                         f"({', '.join(answer['authors'][:2])}, {answer['year']}), not “{title[:60]}”.",
                                 "group": "DOIs that lead to a different work",
                                 "short": f"{label}: {doi.group(0)} leads to “{answer['title'][:60]}”"})
                rows[-1][1] = f"DOI leads to “{answer['title'][:50]}”"
            else:
                confirmed += 1
                rows[-1][1] = "confirmed by DOI"
        else:
            answer = context.lookup.reference(f"{entry['authors']} {entry['year_plain']} {title}")
            if answer["status"] == "could not check":
                rows[-1][1] = "could not be checked online"
            elif answer["status"] == "found" and title_match(title, answer) >= 0.6:
                confirmed += 1
                rows[-1][1] = "confirmed by title"
                if answer.get("doi") and same_work(entry, answer):
                    rows[-1][1] += f"; Crossref lists DOI {answer['doi']}"
                    findings.append({"text": f"“{label}” does not give its DOI, which Crossref lists for the same title, first author "
                                             f"and year: https://doi.org/{answer['doi']}. APA 7 asks for the DOI whenever there is one.",
                                     "group": "References that do not give their DOI (Crossref lists one for the same title, first author and year)",
                                     "short": f"{label}: https://doi.org/{answer['doi']}"})
            else:
                best = f" (closest match: “{answer['title'][:60]}”)" if answer.get("title") else ""
                rows[-1][1] = "not confirmed" + best
                findings.append({"text": f"Could not confirm “{label}. {title[:60]}”"
                                         f" in Crossref{best}; please check that it exists as written.",
                                 "group": "References that could not be confirmed online; please check that they exist as written",
                                 "short": label})
    notes.insert(0, f"{confirmed} of {len(context.references)} references confirmed online. A flag is a question, not a verdict: "
                    "books, reports and non-English sources are often not in Crossref.")
    notes.append({"head": ["Reference", "Result"], "rows": rows})
    return {"findings": findings, "notes": notes}
