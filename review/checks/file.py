"""Checks on the file as a whole: the components, fonts, tracked changes, highlighting, links."""

import re

LABELS = {"references": "reference list", "author contributions": "author contributions statement",
          "ai use": "declaration of AI use", "conflict of interest": "conflict of interest statement",
          "funding": "funding statement", "ethical approval": "ethical approval statement",
          "data availability": "data availability statement"}


def components(context, criterion) -> dict:
    """G32: every component marked as missing in report in step 3 is a point; left empty is not reported."""
    absent = context.components.get("absent", [])
    findings, rows = [], []
    for name, entry in context.components["components"].items():
        label = LABELS.get(name, name)
        if name in absent:
            rows.append([label.capitalize(), "missing: marked in step 3, so the report asks for it"])
            findings.append({"text": f"The manuscript has no {label}; please add it.",
                             "group": "Parts missing from the manuscript", "short": label.capitalize()})
        elif entry.get("found"):
            rows.append([label.capitalize(), "on the title page" if entry.get("on_title_page") else
                         f"found: “{entry.get('heading', '')[:60]}” ({entry.get('how', '')})"])
        else:
            rows.append([label.capitalize(), "left empty in step 3: the checks that read it skip it, the report says nothing"])
    return {"findings": findings, "notes": [f"{len(absent)} components marked as missing in report.",
                                            {"head": ["Component", "In step 3"], "rows": rows}]}


PERMITTED = {("Calibri", 11.0), ("Arial", 11.0), ("Times New Roman", 12.0), ("Georgia", 11.0)}


def fonts(context, criterion) -> dict:
    """G02: one of the four permitted fonts at its size, everywhere text lives; headings may be larger.

    One finding, written as a sentence: the dominant font, and the exceptions with where and how much.
    """
    counts = context.manuscript.fonts
    total = sum(n for place in counts.values() for n in place.values()) or 1
    by_font: dict[tuple, int] = {}
    for place, fonts_here in counts.items():
        for key, n in fonts_here.items():
            by_font[key] = by_font.get(key, 0) + n
    (main_font, main_size), main_count = max(by_font.items(), key=lambda item: item[1])
    rows = [[place.capitalize(), font, f"{size:g} pt" if size else "–", f"{100 * n / sum(fonts_here.values()):.0f}%"]
            for place, fonts_here in counts.items() for (font, size), n in sorted(fonts_here.items(), key=lambda i: -i[1])]
    notes = [{"head": ["Where", "Font", "Size", "Share of that text"], "rows": rows}]
    exceptions = []
    for place, fonts_here in counts.items():
        share = sum(fonts_here.values())
        for (font, size), n in sorted(fonts_here.items(), key=lambda i: -i[1]):
            permitted_size = next((s for f, s in PERMITTED if f == font), None)
            wrong_font = permitted_size is None
            wrong_size = (permitted_size is not None and size and size != permitted_size and place == "body"
                          and n / share > 0.02)  # tables may be smaller; headings may be larger
            if wrong_font or wrong_size:
                exceptions.append(f"{font}{f' {size:g} pt' if size else ''} in the {place} ({100 * n / share:.0f}% of that text)")
    main = f"{main_font} {main_size:g} pt" if main_size else main_font
    permitted = (main_font, main_size) in PERMITTED
    findings = []
    if permitted and exceptions:
        findings.append({"text": f"The manuscript is set in {main} ({100 * main_count / total:.0f}% of the text), which is "
                                 f"permitted, with these exceptions: {'; '.join(exceptions)}. Please set everything in {main}."})
    elif not permitted:
        findings.append({"text": f"The manuscript is set in {main} ({100 * main_count / total:.0f}% of the text); the permitted "
                                 "fonts are 11-point Calibri, Arial or Georgia, or 12-point Times New Roman."
                                 + (f" Also: {'; '.join(e for e in exceptions if not e.startswith(main_font))}." if
                                    [e for e in exceptions if not e.startswith(main_font)] else "")})
    notes.insert(0, f"Dominant: {main} ({100 * main_count / total:.0f}% of all text). Headings may be larger.")
    return {"findings": findings, "notes": notes}


def tracked_changes(context, criterion) -> dict:
    """X08: no tracked changes or comments anywhere in the file."""
    counts = context.manuscript.tracked_changes
    findings = [{"text": f"The file still contains {n} {kind}; please accept or remove them."}
                for kind, n in counts.items() if n and kind != "comments"]
    if counts["comments"]:
        findings.append({"text": f"The file still contains {counts['comments']} comments; please remove them."})
    return {"findings": findings, "notes": [{"head": ["Kind", "Count"], "rows": [[k.capitalize(), str(n)] for k, n in counts.items()]}]}


def highlighting(context, criterion) -> dict:
    """X09: no highlighted, shaded or coloured text; links are left out."""
    marked = context.manuscript.marked_text
    findings = [{"text": f"Text is {how}: “{snippet[:80]}”", "group": "Highlighted, shaded or coloured text to remove",
                 "short": f"“{snippet[:60]}” ({how})"} for how, snippet in marked[:40]]
    notes = [f"{len(marked)} marked passages{'; the first 40 are findings' if len(marked) > 40 else ''}." if marked
             else "No highlighted, shaded or coloured text."]
    if marked:
        notes.append({"head": ["How", "Text"], "rows": [[how, snippet[:200]] for how, snippet in marked]})
    return {"findings": findings, "notes": notes}


ADDRESS = re.compile(r"https?://|www\.|doi\.org/|10\.\d{4,9}/", re.I)  # a link text that is itself an address
AI_TAG = re.compile(r"utm_source=(chatgpt|openai|perplexity|copilot|gemini|claude)[\w.\-]*", re.I)
AI_TOOLS = {"chatgpt": "ChatGPT", "openai": "ChatGPT", "perplexity": "Perplexity", "copilot": "Copilot", "gemini": "Gemini",
            "claude": "Claude"}
DATA_HOSTS = ("osf.io", "zenodo", "figshare", "dataverse", "github", "dryad", "aspredicted", "clinicaltrials", "isrctn",
              "prospero", "researchbox", "data")


def plain_reason(answer: dict, url: str) -> str:
    """Why a link does not work, in words an author understands (no HTTP codes, no error messages)."""
    code, error = answer.get("code") or 0, (answer.get("error") or "").lower()
    if answer["status"] == "login page":
        return "ends on a login page, so readers cannot see it"
    if answer.get("doi") == "does not exist":
        return "is a DOI that does not exist (check it for a typo or a missing part)"
    if code in (404, 410):
        return "leads to a page that does not exist (anymore)"
    if code >= 500:
        return "leads to a site that gives an error"
    if code >= 400:
        return "is refused by the site"
    if "certificate" in error or "ssl" in error:
        return "leads to a site whose security certificate is not valid, so browsers warn readers away"
    if "timed out" in error or "timeout" in error:
        return "leads to a site that does not answer"
    if any(w in error for w in ("name or service", "getaddrinfo", "nodename", "no address", "name resolution")):
        return "leads to a site that does not exist"
    return "does not open"


def bare(address: str) -> str:
    """An address as it is compared: without http(s)://, capitals in the domain and a closing slash."""
    domain, slash, rest = re.sub(r"^https?://", "", address.strip(), flags=re.I).rstrip("/").partition("/")
    return domain.lower() + slash + rest


def written_slips(context) -> list[dict]:
    """Findings that need no lookup: a link whose text is another address than its target, and tags left by AI tools."""
    findings = []
    for shown, target in context.manuscript.link_texts + (context.title_page.link_texts if context.title_page else []):
        if ADDRESS.match(shown) and bare(shown) not in (bare(target), bare(target).removeprefix("doi.org/")):
            findings.append({"text": f"The link text {shown} leads to {target}.",
                             "group": "Links whose text is a different address from where they lead", "short": f"{shown} leads to {target}"})
    for url in context.manuscript.hyperlinks + (context.title_page.hyperlinks if context.title_page else []):
        tag = AI_TAG.search(url)
        if tag:
            findings.append({"text": f"The address {url} contains a tag added by {AI_TOOLS[tag.group(1).lower()]} ({tag.group(0)}); please remove it.",
                             "group": "Web addresses with a tag added by an AI tool (please remove the tag)",
                             "short": f"{url} ({AI_TOOLS[tag.group(1).lower()]}: {tag.group(0)})"})
    return list({f["text"]: f for f in findings}.values())  # a link used twice is one finding


def links(context, criterion) -> dict:
    """X05: every web address works (opened one at a time, politely), in plain words when it does not; a link's text
    is the address it leads to; and no address carries a tag added by an AI tool.

    What only a person can judge goes under Your check: the data, materials and preregistration links (do they lead to
    the right thing?) and the links the app could not check (sites that refuse automated visits).
    """
    addresses = [url for url in context.manuscript.hyperlinks if "orcid.org" not in url]
    if context.title_page:
        addresses += [url for url in context.title_page.hyperlinks if "orcid.org" not in url and url not in addresses]
    slips, findings, rows, to_open, answered = written_slips(context), [], [], [], 0
    if context.lookup is None:
        return {"findings": slips, "notes": [f"{len(addresses)} addresses found; the app was not allowed online."]}
    for done, url in enumerate(addresses):
        context.report_progress(done, len(addresses), "web addresses looked up")
        answer = context.lookup.link(url)
        answered += bool(answer.get("code"))
        is_data = any(w in url.lower() for w in DATA_HOSTS)
        if answer["status"] == "works":
            rows.append([url, "works"])
            if is_data:
                to_open.append([url, "data, materials or preregistration: does it lead to the right thing?", "works"])
        elif answer["status"] == "could not check":
            rows.append([url, "could not check (the site refuses automated visits)"])
            to_open.append([url, "the app could not check it: does it open?" + (" Does it lead to the right thing?" if is_data else ""),
                            "could not check"])
        else:
            reason = plain_reason(answer, url)
            rows.append([url, reason])
            findings.append({"text": f"The link {url} {reason}.", "group": "Links that do not work", "short": f"{url}: {reason}"})
    if addresses and not answered:
        return {"findings": slips, "notes": [f"None of the {len(addresses)} addresses answered: is this computer online? "
                                          "Run the checks again once it is."]}
    notes = [f"{len(addresses)} web addresses checked: {sum(r[1] == 'works' for r in rows)} work, {len(findings)} do not, "
             f"{sum(r[1].startswith('could not') for r in rows)} could not be checked.",
             {"head": ["Web address", "Result"], "rows": rows}]
    notes.append({"you": True, "head": ["Link to open yourself", "Why", "The app's result"], "rows": to_open} if to_open else
                 {"you": True, "text": "No data, materials or preregistration links, and every other link was checked by the app."})
    return {"findings": findings + slips, "notes": notes}
