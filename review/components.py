"""Finding the components of a manuscript: title, abstract, keywords, main text, references, captions, statements.

Three steps (docs/decisions.md): Word's own headings; then paragraphs that look exactly like a heading
already found (the "style fingerprint": bold, italic, size, centred, capitals, style); then the person
links by hand what is still missing. The result is saved per version as about/components-vN.json, so the
checks and the report all read the same picture.
"""

import re
from dataclasses import dataclass

from review.manuscript import Manuscript, Para

# Component names, in the order the app shows them, with the heading words that identify each one.
COMPONENTS = {
    "title": [],
    "abstract": ["abstract", "summary"],
    "keywords": ["keywords", "key words"],
    "main text": ["introduction", "background"],
    "references": ["references", "reference list", "bibliography", "literature"],
    "figure captions": ["figure captions", "figure legends", "figures", "list of figures"],
    "table captions": ["table captions", "tables", "list of tables"],
    "acknowledgements": ["acknowledgements", "acknowledgments"],
}
STATEMENTS = {
    "author contributions": ["author contributions", "contributions", "credit"],
    "ai use": ["ai use", "use of ai", "artificial intelligence", "generative ai", "declaration of ai"],
    "conflict of interest": ["conflict", "competing interest", "declaration of interest", "disclosure"],
    "funding": ["funding", "financial support", "grant"],
    "ethical approval": ["ethic", "institutional review board", "irb"],
    "data availability": ["data availability", "data access", "availability of data"],
}
SECTION_NAMES = [word for words in list(COMPONENTS.values()) + list(STATEMENTS.values()) for word in words] + [
    "methods", "method", "materials and methods", "results", "discussion", "conclusion", "conclusions",
    "supplementary material", "appendix", "orcid", "consent", "running title"]  # not "corresponding author": a note, no heading
CAPTION = re.compile(r"^(figure|fig\.|table)\s*(\d+)[a-z]?\s*[.:]?\s*(.*)$", re.I)
ANSWERS = {"na", "n/a", "n.a.", "none", "nil", "not applicable"}  # a short answer under a heading, never a heading itself
LABEL = re.compile(r"^\s*([A-Za-z][A-Za-z '’/-]{2,60}?)\s*:\s*\S")  # "Funding: none …"


@dataclass
class Heading:
    index: int        # paragraph index in Manuscript.paragraphs
    text: str
    level: int
    source: str       # "word" (a Word heading style) or "styling" (looks like one)


def headings(manuscript: Manuscript) -> list[Heading]:
    """Every heading: Word's own, plus short bold or capitalised lines and known section names.

    A heading found by its styling gets its level from how strong its look is (centred capitals first,
    then bold, then bold italics), so the same look always means the same level, and it never outranks
    Word's own headings: with only Heading 2 in the file, the strongest look is level 2 too.
    """
    word = {p.index: word_level(p.style) for p in manuscript.paragraphs if word_level(p.style)}
    styled = [p for p in manuscript.paragraphs if p.index not in word and looks_like_heading(p)
              and (p.bold or p.caps or is_known_name(p.text)) and p.text.strip().lower() not in ANSWERS]
    looks = sorted({look(p) for p in styled}, reverse=True)
    top = min(word.values(), default=1)
    level_of = {key: min(3, rank) + top - 1 for rank, key in enumerate(looks, start=1)}
    found = [Heading(i, manuscript.paragraphs[i].text, level, "word") for i, level in word.items()]
    found += [Heading(p.index, p.text, level_of[look(p)], "styling") for p in styled]
    return sorted(found, key=lambda h: h.index)


def look(p: Para) -> tuple:
    """How strong a heading looks, strongest first when sorted in reverse: centred capitals, bold, bold italics."""
    return (p.centred, p.caps, p.bold, not p.italic)


def word_level(style: str) -> int:
    match = re.match(r"heading (\d)", style.lower())
    return int(match.group(1)) if match else (1 if style.lower() == "title" else 0)


def looks_like_heading(p: Para) -> bool:
    """Short, no sentence end, not a caption, not a callout, not a reference entry."""
    text = p.text
    return (p.words <= 12 and len(text) <= 100 and not text.endswith((".", ";", ",")) and not CAPTION.match(text)
            and not text.startswith("[") and not re.search(r"\(\d{4}[a-z]?\)", text)
            and not re.search(r":\s*\S", text))  # "Keywords: …" and "Word count: 7416" are labels, not headings


def is_known_name(text: str) -> bool:
    clean = re.sub(r"^\d+(\.\d+)*\.?\s*", "", text.rstrip(":").strip().lower())
    return any(clean == name or clean.startswith(name + " ") or clean.endswith(" " + name) for name in SECTION_NAMES)


def tree(manuscript: Manuscript) -> list[dict]:
    """The headings as the reviewer sees them, in order, plus every label line that names the keywords or a
    statement ("Keywords: …", "Funding: …"); a label sits one level under the item above it."""
    items = sorted((dict(vars(h), kind="heading") for h in headings(manuscript)), key=lambda i: i["index"])
    for p in manuscript.paragraphs:
        name = label_of(p.text)
        if name and all(i["index"] != p.index for i in items):
            above = [i["level"] for i in items if i["index"] < p.index and i["kind"] == "heading"]
            items.append({"index": p.index, "text": p.text[:60], "level": (above[-1] if above else 0) + 1,
                          "source": "label", "kind": "label", "names": name})
            items.sort(key=lambda i: i["index"])
    return items


def label_of(text: str) -> str:
    """The component a label line names ("Disclosure about AI use: …" is the AI use statement), or ""."""
    match = LABEL.match(text)
    label = f" {match.group(1).lower()} " if match and len(match.group(1).split()) <= 6 else ""
    candidates = {"keywords": COMPONENTS["keywords"], **STATEMENTS}
    return next((name for name, words in candidates.items() if label and any(f" {w}" in label for w in words)), "")


def autofill(manuscript: Manuscript, items: list[dict]) -> dict[str, list[int]]:
    """Which headings start which component, as the app would assign them: {component: [heading indexes]}.

    A component gets the heading or label line whose words name it. The main text gets every heading between
    the abstract (or keywords) and the references that names no other component (Introduction, Methods, …),
    at the highest level found there, whatever its number.
    """
    assigned: dict[str, list[int]] = {}
    taken: set[int] = set()
    for item in items:
        if item["kind"] == "label":
            if item["names"] not in assigned:
                assigned[item["names"]] = [item["index"]]
                taken.add(item["index"])
            continue
        clean = re.sub(r"^\d+(\.\d+)*\.?\s*", "", item["text"].rstrip(":").strip().lower())
        for name, words in {**COMPONENTS, **STATEMENTS}.items():
            if name != "title" and name not in assigned and any(clean == w or clean.startswith(w) for w in words):
                assigned[name] = [item["index"]]
                taken.add(item["index"])
                break
    first = min((assigned[n][0] for n in ("abstract", "keywords") if n in assigned), default=-1)
    last = assigned.get("references", [len(manuscript.paragraphs)])[0]
    between = [i for i in items if i["kind"] == "heading" and first < i["index"] < last and i["index"] not in taken]
    body = [i["index"] for i in between if i["level"] == min(i["level"] for i in between)]
    if body:
        assigned["main text"] = sorted(set(assigned.get("main text", []) + body))
    return assigned


def find(manuscript: Manuscript, title_page: Manuscript | None, links: dict | None = None,
         absent: list[str] | None = None) -> dict:
    """The components as {name: {"start", "end", "found", "how", "heading"}}, plus the tree and the assignment.

    links is the reviewer's assignment {component: [heading indexes]}; without it the app's own is used.
    A component runs from its first heading to the end of the section of its last heading, and never
    into a heading assigned to another component. absent lists components the manuscript does not have.
    """
    absent = absent or []
    items = tree(manuscript)
    heads = headings(manuscript)
    automatic = autofill(manuscript, items)
    assigned = {name: [i for i in (v if isinstance(v, list) else [v]) if i is not None] for name, v in (links or {}).items()
                if v is not None} if links is not None else automatic
    owned = {index: name for name, indexes in assigned.items() for index in indexes}
    result = {"headings": [vars(h) for h in heads], "tree": items, "assigned": assigned, "absent": absent,
              "automatic": automatic, "components": {}, "title_page": title_page is not None}
    last = len(manuscript.paragraphs)
    for name in list(COMPONENTS) + list(STATEMENTS):
        entry = {"start": None, "end": None, "found": False, "how": "not found", "heading": ""}
        if name == "title":
            start = title_index(manuscript)
            if start is not None:
                entry.update(start=start, end=start, found=True, how="first line", heading=manuscript.paragraphs[start].text)
        elif name in absent:
            entry["how"] = "marked as missing in report"
        elif assigned.get(name):
            indexes = sorted(assigned[name])
            start, final = indexes[0], indexes[-1]
            end = end_of(final, heads, last) if any(h.index == final for h in heads) else final
            foreign = [i for i, owner in owned.items() if owner != name and i > start]
            end = min([end] + [i - 1 for i in foreign if i - 1 >= start])
            how = "found automatically" if automatic.get(name) == indexes else "linked by you"
            entry.update(start=start, end=end, found=True, how=how, heading=manuscript.paragraphs[start].text,
                         inline=all(h.index != start for h in heads))  # a label line or an added paragraph: it is text
        if name in STATEMENTS and not entry["found"] and name not in absent and title_page is not None:
            entry.update(statement_on_title_page(name, title_page))
        result["components"][name] = entry
    # Figures and tables: what is actually in the file, and the captions.
    captions = []
    after_references = result["components"]["references"]["end"] or 0
    for p in manuscript.paragraphs:
        match = CAPTION.match(p.text)
        if not match or p.text.endswith("here]") or (p.index <= after_references and p.words > 4):
            continue  # "Figure 2 shows …" in the main text is a mention, not a caption
        text = match.group(3) or (manuscript.paragraphs[p.index + 1].text if p.index + 1 < last else "")
        captions.append((p.index, match.group(1).lower().startswith("f"), int(match.group(2)), text))
    result["figures"] = {"drawings": sum(1 for p in manuscript.paragraphs if p.has_drawing) or len(manuscript.images),
                         "captions": [{"index": i, "number": n, "text": t} for i, f, n, t in captions if f]}
    result["tables"] = {"count": len(manuscript.tables),
                        "captions": [{"index": i, "number": n, "text": t} for i, f, n, t in captions if not f]}
    return result


def title_index(manuscript: Manuscript) -> int | None:
    for p in manuscript.paragraphs[:6]:
        if not is_known_name(p.text) and p.words >= 3:
            return p.index
    return None


def end_of(start: int, heads: list[Heading], last: int) -> int:
    level = next((h.level for h in heads if h.index == start), 1)
    return next((h.index - 1 for h in heads if h.index > start and h.level <= level), last - 1)


def statement_on_title_page(name: str, title_page: Manuscript) -> dict:
    """A statement under its own heading on the separate title page, by the heading words."""
    paragraphs = title_page.paragraphs
    for p in paragraphs:
        clean = p.text.rstrip(":").strip().lower()
        if p.words <= 8 and any(clean.startswith(w) or w in clean for w in STATEMENTS[name]):
            # the statement runs to the next line that looks like a heading (short, bold or in capitals)
            end = next((q.index - 1 for q in paragraphs[p.index + 1:] if (q.bold or q.caps) and looks_like_heading(q)),
                       len(paragraphs) - 1)
            return {"start": p.index, "end": max(end, p.index + 1), "found": True, "how": "heading (title page)",
                    "heading": p.text, "on_title_page": True}
    return {}


def text_of(manuscript: Manuscript, entry: dict) -> str:
    """The text of a component, heading excluded."""
    if not entry.get("found") or entry["start"] is None:
        return ""
    start = entry["start"] + (0 if entry["how"] == "first line" or entry.get("inline")
                              or entry.get("heading", "").lower().startswith("key") else 1)
    return "\n".join(p.text for p in manuscript.paragraphs[start:entry["end"] + 1])


def main_text(manuscript: Manuscript, components: dict) -> list[Para]:
    """The paragraphs of the main text: from right after the keywords (or abstract), or from its own start when
    that comes first, up to the references; text without a heading after the keywords is main text too."""
    comps = components["components"]
    after = comps["keywords"]["end"] if comps["keywords"]["end"] is not None else comps["abstract"]["end"]
    starts = ([comps["main text"]["start"]] if comps["main text"]["found"] else []) + ([after + 1] if after is not None else [])
    start = min(starts, default=0)
    end = comps["references"]["start"] if comps["references"]["found"] else len(manuscript.paragraphs)
    return [p for p in manuscript.paragraphs[start:end]]


def reference_entries(manuscript: Manuscript, components: dict) -> list[Para]:
    """The entries of the reference list: the paragraphs after its heading, up to the captions."""
    entry = components["components"]["references"]
    if not entry["found"]:
        return []
    end = entry["end"] if entry["end"] is not None else len(manuscript.paragraphs) - 1
    return [p for p in manuscript.paragraphs[entry["start"] + 1:end + 1] if not CAPTION.match(p.text)]
