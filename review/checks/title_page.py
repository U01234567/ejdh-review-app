"""Checks on the title page and the statements, and on de-anonymisation."""

import re
from difflib import SequenceMatcher

from review.lookup import DOI, REVIEW_ONLY, orcid_checksum_ok
from review.manuscript import PLAIN_MARKERS, without_markers

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
ORCID = re.compile(r"\d{4}-\d{4}-\d{4}-\d{3}[\dX]")
CREDIT_ROLES = ["conceptuali", "methodology", "software", "validation", "formal analysis", "investigation",
                "resources", "data curation", "writing", "original draft", "review & editing", "review and editing",
                "visuali", "supervision", "project administration", "funding acquisition"]
STAND_INS = [r"\bXXX+\b", r"\bxxx+\b", r"\bxyz\b", r"\[REDACTED\]", r"\[blinded\]", r"\[anonymi[sz]ed\]",
             r"\[removed for (?:blind |peer )?review\]", r"\[details omitted\]", r"\bName of (?:the )?Ethics (?:Board|Committee)\b",
             r"\b(?:the )?first author's (?:institution|university)\b", r"\bAuthor \((?:year|\d{4})\)",
             r"\bAnonymous \(\d{4}\)", r"\bUniversity X\b", r"\bInstitution X\b", r"\[University\]", r"\[City\]",
             r"\[Country\]", r"\bBLINDED\b", r"\bANONYMI[SZ]ED\b"]
IDENTITY_PASSAGES = ["ethical approval", "funding", "acknowledgements", "author contributions", "data availability"]


def author_lines(context) -> tuple[list[str], list[str]]:
    """(authors, affiliations): the names from the author line, and the lines that look like affiliations."""
    paragraphs = context.source.paragraphs[:20]
    title = next((p for p in paragraphs if p.words >= 3 and not p.text.rstrip(":").lower() in
                  ("title page", "title", "authors")), None)
    line = next((p for p in paragraphs if title and p.index > title.index and not p.caps and p.words >= 2
                 and (any(raised for _, raised in p.runs) or PLAIN_MARKERS.search(p.text) or "," in p.text)
                 and all(looks_like_name(n) for n in split_names(without_markers(p)))), None)
    if line is None:
        return [], []
    names = split_names(without_markers(line))
    affiliations = [p.text for p in paragraphs if p.index > line.index and p.index < line.index + 12
                    and re.search(r"universit|institut|school|department|faculty|hospital|college|centre|center", p.text, re.I)]
    return names, affiliations


def split_names(text: str) -> list[str]:
    return [n.strip() for n in re.split(r",|;| and |&", text) if n.strip() and len(n.strip()) > 2]


def looks_like_name(text: str) -> bool:
    """A name: two to six words, each starting with a capital (particles such as "van" or "de" allowed)."""
    words = text.replace(".", ". ").split()
    return 2 <= len(words) <= 6 and all(w[0].isupper() or w in ("van", "de", "der", "den", "von", "da", "di", "le", "la")
                                        for w in words)


def markers_per_author(line_text: str, runs: list) -> list[list[int]]:
    """The affiliation numbers after each name, from superscripts or plain-text markers ([] when a name has none)."""
    if any(raised for _, raised in runs):
        text = "".join(("§" + t + "§") if raised else t for t, raised in runs)
    else:
        text = PLAIN_MARKERS.sub(lambda m: "§" + m.group(0) + "§", line_text)
    found = []
    for name, mark in re.findall(r"([^§]+)§([^§]*)§", text):
        if re.sub(r"^[\s,;&]*(and\s+)?", "", name).strip():
            found.append([int(m) for m in re.split(r"[,\s]+", mark) if m.strip("*†‡§ ,").isdigit()])
    rest = re.sub(r"^[\s,;&]*(and\s+)?", "", text.rsplit("§", 1)[-1]).strip()
    found += [[] for n in re.split(r",|;| and |&", rest) if n.strip()]
    return found


def numbered_affiliations(context, after: int) -> dict[int, str]:
    """The affiliation lines under the author line, by their number ("1School of …" or a superscript 1)."""
    found = {}
    for p in context.source.paragraphs[after + 1:after + 15]:
        if not re.search(r"universit|institut|school|department|faculty|hospital|college|centre|center", p.text, re.I):
            continue
        match = re.match(r"^\s*(\d{1,2})\s*[.)]?\s*(.+)$", p.text)
        if match:
            found[int(match.group(1))] = match.group(2).strip()
        else:
            found[len(found) + 1] = p.text.strip()
    return found


def authors(context, criterion) -> dict:
    """G08: every author's name and affiliation, at most two affiliations each: one table, author by author."""
    names, _ = author_lines(context)
    if not names:
        return {"findings": [{"text": "No author line was found on the title page."}],
                "notes": ["Check the title page by hand: names, affiliations (department, university, country)."]}
    line = next((p for p in context.source.paragraphs[:20] if all(n in without_markers(p) for n in names[:1])
                 and p.words >= 2), None)
    markers = markers_per_author(line.text, line.runs) if line else []
    affiliations = numbered_affiliations(context, line.index) if line else {}
    rows, findings = [], []
    for i, name in enumerate(names):
        numbers = markers[i] if i < len(markers) else []
        if not numbers and len(affiliations) == 1:
            numbers = [next(iter(affiliations))]  # one affiliation for everyone often has no marker
        rows.append({"name": name, "count": len(numbers), "bad": len(numbers) == 0 or len(numbers) > 2,
                     "items": [{"n": n, "text": affiliations.get(n, "(no affiliation with this number)"),
                                "missing": n not in affiliations} for n in numbers]})
        if len(numbers) > 2:
            findings.append({"text": f"{name} has {len(numbers)} affiliations; the guidelines allow at most two."})
        if not numbers:
            findings.append({"text": f"No affiliation was found for {name}."})
        for n in numbers:
            if n not in affiliations:
                findings.append({"text": f"{name} refers to affiliation {n}, which is not listed under the authors."})
    if not affiliations:
        findings.append({"text": "No affiliations were found under the authors (department, university, country)."})
    return {"findings": findings, "notes": [f"{len(names)} authors read from the author line, {len(affiliations)} affiliations under it. "
                                            f"Author line: “{line.text if line else ''}”",
                                            {"kind": "affiliations", "authors": rows, "you": True}]}


def orcid(context, criterion) -> dict:
    """G31: an ORCID iD for every author, and each iD works (optional: a reminder)."""
    names, _ = author_lines(context)
    text = context.source.text
    ids = list(dict.fromkeys(ORCID.findall(text)))
    findings, rows = [], {}
    for done, iid in enumerate(ids):
        context.report_progress(done, len(ids), "ORCID iDs looked up")
        line = next((p.text for p in context.source.paragraphs if iid in p.text), "")
        next_to = re.sub(r"\s*[–\-:]?\s*(https?://orcid\.org/)?" + iid + r".*$", "", line).strip(" –-:") or "(no name on the line)"
        row = rows.setdefault(iid, [next_to, iid, "", ""])
        if not orcid_checksum_ok(iid):
            findings.append({"text": f"The ORCID iD {iid} is not a valid iD (its check digit is wrong)."})
            row[2] = "invalid check digit"
            continue
        if context.lookup is None:
            row[2] = "not looked up (offline)"
            continue
        answer = context.lookup.orcid(iid)
        if answer["status"] == "not found":
            findings.append({"text": f"The ORCID iD {iid} does not exist on orcid.org."})
            row[2] = "does not exist"
        elif answer["status"] == "found":
            row[2], row[3] = "exists", answer.get("name", "")
        else:
            row[2] = "could not be checked"
    for name in names:
        surname = name.split()[-1]
        line = next((p.text for p in context.source.paragraphs if surname in p.text and ORCID.search(p.text)), None)
        if line is None and ids and len(ids) < len(names):
            findings.append({"text": f"If {name} has an ORCID iD, please add it to the title page."})
        if line is None:
            rows.setdefault(name, [name, "–", "no iD on the title page", ""])
    if not ids:
        findings.append({"text": "No ORCID iDs were found on the title page; if the authors have one, please add it."})
    notes = [f"{len(ids)} ORCID iDs found for {len(names)} authors. Compare the name next to the iD with the name registered on orcid.org.",
             {"head": ["Next to the iD in the manuscript", "ORCID iD", "On orcid.org", "Registered to"], "rows": list(rows.values())}]
    return {"findings": findings, "notes": notes}


def email(context, criterion) -> dict:
    """G09: an e-mail address for the corresponding author."""
    found = EMAIL.findall(context.source.text)
    if not found:
        return {"findings": [{"text": "No e-mail address for the corresponding author was found on the title page."}],
                "notes": []}
    return {"findings": [], "notes": [{"head": ["E-mail addresses on the title page"], "rows": [[e] for e in dict.fromkeys(found)]}]}


STATEMENT_OF = {"G10": ("author contributions", ["contribut", "conceptuali", "methodology", "writing"]),
                "G11": ("ai use", ["artificial intelligence", " ai ", "chatgpt", "large language model", "generative"]),
                "G12": ("conflict of interest", ["conflict", "competing interest", "declaration of interest"]),
                "G13": ("funding", ["fund", "grant", "financial support", "sponsor"]),
                "G14": ("ethical approval", ["ethic", "institutional review board", "irb", "approved by"])}


def same_person(a: str, b: str) -> float:
    """How alike two names are, 0 to 1: surname first, then the given names or their initials."""
    def parts(name):
        return [w for w in re.sub(r"[^\w\s-]", " ", name.lower()).split() if w]
    pa, pb = parts(a), parts(b)
    if not pa or not pb:
        return 0.0
    surname = SequenceMatcher(None, pa[-1], pb[-1]).ratio()
    given = SequenceMatcher(None, " ".join(pa[:-1]), " ".join(pb[:-1])).ratio() if pa[:-1] and pb[:-1] else 1.0
    initials = all(x[0] == y[0] for x, y in zip(pa[:-1], pb[:-1]))
    return surname * (0.6 + 0.4 * max(given, 1.0 if initials else 0.0))


def contribution_names(statement: str) -> list[str]:
    """The names that start a contribution ("Peter A Hollis – Conceptualisation …", "Jane Doe: Methodology …"),
    also as initials ("JD: Conceptualisation …", "J.A.D. – Methodology …")."""
    pattern = r"(?:^|[.;\n]\s*)([A-Z][\w.'’-]*(?:\s+[A-Z][\w.'’-]*){1,4}|(?:[A-Z]\.?\s?){2,4})\s*[–:—-]\s"
    return [m.group(1).strip() for m in re.finditer(pattern, statement)]


def is_initials(person: str) -> bool:
    return bool(re.fullmatch(r"(?:[A-Z]\.?\s?){2,4}", person.strip()))


def same_author(person: str, author: str) -> bool:
    """A name or initials in the contributions that stand for this author: "JD" and "JAD" for Jane A. Doe."""
    if is_initials(person):
        words = re.sub(r"[^\w\s-]", " ", author).split()
        return re.sub(r"[^A-Z]", "", person) in {"".join(w[0] for w in words).upper(), (words[0][0] + words[-1][0]).upper()}
    return same_person(person, author) >= 0.75


def statements(context, criterion) -> dict:
    """G10 to G14: the statement is found by its heading and shown in full; checked at submission, so presence only.

    G10 also matches every name in the section to the author list (G08).
    """
    name, keywords = STATEMENT_OF[criterion["id"]]
    entry = context.components["components"].get(name, {})
    statement = context.component_text(name).strip()
    findings, notes = [], []
    if name in context.components.get("absent", []):  # decided in step 3; G32 carries it into the report
        return {"findings": [], "notes": [f"Marked as missing in report in step 3: the report asks for the {name} statement under G32."]}
    if statement:
        where = (f"on its own line, starting “{entry.get('heading', '').split(':')[0]}:”" if entry.get("inline")
                 else f"under the heading “{entry.get('heading', '')}”")
        notes.append(f"Found {where}" + (" on the title page." if entry.get("on_title_page") else "."))
        notes.append({"text": statement[:4000], "marks": []})
    else:
        everything = (context.source.text + "\n" + context.manuscript.text).split("\n")
        sentences = [line[:300] for line in everything if any(k in f" {line.lower()} " for k in keywords)][:5]
        if sentences:
            notes.append({"head": ["Lines elsewhere with the statement's keywords"], "rows": [[s] for s in sentences]})
        findings.append({"text": f"No {name} statement was found under its own heading" +
                                 ("; lines with its keywords are shown in the full result. If one of them is the statement, "
                                  "dismiss this with where it is." if sentences else ".")})
    if criterion["id"] == "G10" and statement:
        roles = [r for r in CREDIT_ROLES if r in statement.lower()]
        authors_ = author_lines(context)[0]
        named = contribution_names(statement)
        rows, marks = [], []
        for person in named:
            best = max(authors_, key=lambda a: same_person(person, a), default="")
            score = same_person(person, best) if best else 0
            exact = best and re.sub(r"[^a-z]", "", person.lower()) == re.sub(r"[^a-z]", "", best.lower())
            if is_initials(person):  # initials match an author exactly, or not at all
                best = next((a for a in authors_ if same_author(person, a)), "")
                exact, score = bool(best), 0
            status = "matched" if exact else "close match" if score >= 0.75 else "not an author"
            rows.append([person, best if status != "not an author" else "–", status])
            marks.append([person, {"matched": "ok", "close match": "near", "not an author": "bad"}[status]])
            if status == "not an author":
                findings.append({"text": f"“{person}” is named in the author contributions but is not in the author list.",
                                 "group": "Names in the author contributions that are not in the author list", "short": f"“{person}”"})
            elif status == "close match":
                findings.append({"text": f"“{person}” in the author contributions is spelled differently from “{best}” in the author list.",
                                 "group": "Names spelled differently from the author list", "short": f"“{person}” (author list: “{best}”)"})
        for author in authors_ if len(authors_) > 1 else []:  # a sole author's statement is all theirs
            if not any(same_author(person, author) for person in named):
                findings.append({"text": f"{author} is in the author list but has no contribution.",
                                 "group": "Authors without a contribution", "short": author})
                rows.append(["–", author, "no contribution"])
        notes[-1]["marks"] = roles
        notes[-1]["names"] = marks
        notes[-1]["legend"] = (f"Purple: the template's roles ({len(roles)} recognised). Names: blue matched to the author list, "
                               "orange spelled differently, red not an author.")
        notes.append({"head": ["Name in the contributions", "Author list (G08)", "Result"], "rows": rows})
        if len(roles) < 2:
            findings.append({"text": "The author contributions do not use the journal's template roles "
                                     "(Conceptualization, Methodology, Writing – original draft, and so on)."})
    if criterion["id"] in ("G13", "G14") and statement:
        for pattern in STAND_INS:
            if re.search(pattern, statement):
                findings.append({"text": f"The {name} statement still contains a stand-in from the anonymised version: "
                                         f"“{re.search(pattern, statement).group(0)}”."})
    return {"findings": findings, "notes": notes}


def anonymisation(context, criterion) -> dict:
    """X01: everything anonymised for review is restored; the usual stand-ins are listed in their sentence."""
    findings, notes = [], []
    sources = [("manuscript", context.manuscript.text + "\n" + context.manuscript.hidden_text)]
    if context.title_page:
        sources.append(("title page", context.title_page.text))
    initials = {"".join(w[0] for w in a.replace("-", " ").split() if w[0].isalpha()).upper() for a in author_lines(context)[0]}
    initials = {i for i in initials if len(i) >= 2}
    patterns = STAND_INS + ([r"\((?:" + "|".join(sorted(initials)) + r")\)"] if initials else [])
    initials_pattern = patterns[-1] if initials else None
    rows = []
    for where, text in sources:
        for pattern in patterns:
            for match in re.finditer(pattern, text):
                start = text.rfind(".", 0, match.start()) + 1
                end = text.find(".", match.end())
                sentence = text[start:end if end > 0 else match.end() + 80].strip()
                group = ("Author initials in brackets, used as a code during review" if pattern == initials_pattern
                         else "Stand-ins from the anonymised version")
                findings.append({"text": f"“{match.group(0)}” in the {where}: “{sentence[:200]}”", "group": group,
                                 "short": f"“{match.group(0)}” in the {where}: “{sentence[:160]}”"})
                rows.append([match.group(0), where, sentence[:200]])
    notes.append(f"Searched for {len(STAND_INS)} kinds of stand-in" + (f" and the initials {', '.join(sorted(initials))}" if initials
                                                                       else "") + f": {len(rows)} found.")
    if rows:
        notes.append({"head": ["Stand-in", "Where", "Sentence"], "rows": rows})
    passages = [n for n in IDENTITY_PASSAGES if context.components["components"].get(n, {}).get("found")]
    notes.append({"you": True, "head": ["Passage", "Text"], "rows": [[n.capitalize(), context.component_text(n)[:3000]] for n in passages]}
                 if passages else {"you": True, "text": "None of these passages was found: ethical approval, funding, acknowledgements, "
                                                       "author contributions, data availability."})
    return {"findings": findings, "notes": notes}


def review_links(context, criterion) -> dict:
    """X11: no review-only links (OSF view-only, anonymous.4open.science) left."""
    addresses = context.manuscript.hyperlinks + (context.title_page.hyperlinks if context.title_page else [])
    findings = [{"text": f"A review-only link is still in the manuscript: {url}"} for url in dict.fromkeys(addresses)
                if REVIEW_ONLY.search(url)]
    rows = [[url, "review-only" if REVIEW_ONLY.search(url) else "public"] for url in dict.fromkeys(addresses)]
    return {"findings": findings, "notes": [f"{len(rows)} web addresses in the manuscript and title page.",
                                            {"head": ["Address", "Kind"], "rows": rows}]}


__all__ = ["authors", "orcid", "email", "statements", "anonymisation", "review_links", "DOI"]
