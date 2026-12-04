"""Checks on figures and tables: references in the text, callouts and order, borders, image files; and the
labels of the supplementary materials."""

import re

MENTION = re.compile(r"\b(Figures?|Figs?\.|Tables?)\s*(\d+)([A-Za-z]?)(?:\s*(?:[–\-]|to|and|&)\s*(\d+))?", re.I)
CALLOUT = re.compile(r"^\[?\s*(Figure|Fig\.|Table)\s*(\d+)[A-Za-z]?(?:\s*[–\-]\s*\d+[A-Za-z]?)?\s*(?:about\s+)?here\s*\]?\.?$", re.I)
# Supplementary items: "Table S1", "Figures S1–S3", "Supplementary Table 1", for a fixed list of words.
KINDS = {"tab": "Table", "fig": "Figure", "fil": "File", "app": "Appendix", "vid": "Video", "aud": "Audio", "tex": "Text",
         "dat": "Data", "mat": "Material", "met": "Method", "not": "Note"}
S_ITEM = re.compile(r"\b(?:(Supplementa(?:ry|l))\s+)?(Tables?|Figures?|Figs?\.|Files?|Appendi(?:x|ces)|Videos?|Audios?|Texts?|"
                    r"Data(?:sets?)?|Materials?|Methods?|Notes?)\s*(?-i:(S?))(\d+)"
                    r"(\s*(?:[–\-]|to)\s*\d+|(?:\s*(?:,|[–\-]|to|and|&)\s*(?-i:S)\d+)*)", re.I)
APPENDIX = re.compile(r"(?<!Supplementary )(?<!Supplemental )\bAppendi(?:x|ces) ([A-Z]|\d+)\b")


def numbered(context) -> tuple[list[int], list[int]]:
    """The figure and table numbers that exist, from the captions, else from the count of pictures and tables."""
    figs = sorted({c["number"] for c in context.components["figures"]["captions"]}) or \
        list(range(1, context.components["figures"]["drawings"] + 1))
    tabs = sorted({c["number"] for c in context.components["tables"]["captions"]}) or \
        list(range(1, context.components["tables"]["count"] + 1))
    return figs, tabs


def mentions(paragraphs) -> dict[str, list[tuple[int, int]]]:
    """{"figure": [(number, paragraph index)], "table": [...]} for every mention in running text, callouts excluded."""
    found = {"figure": [], "table": []}
    for p in paragraphs:
        if CALLOUT.match(p.text.strip()):
            continue
        for match in MENTION.finditer(p.text):
            kind = "table" if match.group(1).lower().startswith("t") else "figure"
            first, last = int(match.group(2)), int(match.group(4) or match.group(2))
            for n in range(first, min(last, first + 20) + 1):
                found[kind].append((n, p.index))
    return found


def figure_refs(context, criterion) -> dict:
    """X07: every figure and table is referred to in the text, and nothing is referred to that does not exist."""
    figs, tabs = numbered(context)
    seen = mentions(context.body)
    findings = []
    figures, tables = context.components["figures"], context.components["tables"]
    if figures["captions"] and figures["drawings"] < len(figures["captions"]):
        findings.append({"text": f"{len(figures['captions'])} figure captions, but only {figures['drawings']} pictures in the file."})
    if tables["captions"] and tables["count"] < len(tables["captions"]):
        findings.append({"text": f"{len(tables['captions'])} table captions, but only {tables['count']} tables in the file."})
    for kind, existing in (("figure", figs), ("table", tabs)):
        mentioned = {n for n, _ in seen[kind]}
        for n in existing:
            if n not in mentioned:
                findings.append({"text": f"{kind.capitalize()} {n} is not referred to in the text.",
                                 "group": "Figures and tables not referred to in the text", "short": f"{kind.capitalize()} {n}"})
        for n in sorted(mentioned - set(existing)):
            findings.append({"text": f"The text refers to {kind} {n}, which does not exist.",
                             "group": "References in the text to figures or tables that do not exist", "short": f"{kind.capitalize()} {n}"})
        if existing and existing != list(range(1, len(existing) + 1)):
            findings.append({"text": f"The {kind} numbering has gaps: {', '.join(map(str, existing))}."})
    rows = []
    for kind, existing in (("Figure", figs), ("Table", tabs)):
        for n in existing:
            where = sorted({p + 1 for m, p in seen[kind.lower()] if m == n})
            rows.append([f"{kind} {n}", "✓" if where else "–", f"{len(where)}x (paragraph {', '.join(map(str, where))})" if where else "not mentioned"])
        for n in sorted({m for m, _ in seen[kind.lower()]} - set(existing)):
            rows.append([f"{kind} {n}", "does not exist", f"mentioned {len([1 for m, _ in seen[kind.lower()] if m == n])}x"])
    notes = [f"{figures['drawings']} pictures and {len(figures['captions'])} figure captions; {tables['count']} tables and "
             f"{len(tables['captions'])} table captions. Numbering from the captions, else from the count.",
             {"head": ["", "In the file", "Mentioned in the text"], "rows": rows}]
    return {"findings": findings, "notes": notes}


def callouts(context, criterion) -> dict:
    """G23: figures and tables at the end of the file, numbered in order of first mention, each with a callout."""
    figs, tabs = numbered(context)
    seen = mentions(context.body)
    called = {"figure": {}, "table": {}}
    for p in context.manuscript.paragraphs:
        match = CALLOUT.match(p.text.strip())
        if match:
            called["table" if match.group(1).lower().startswith("t") else "figure"].setdefault(int(match.group(2)), p.index + 1)
    findings, rows = [], []
    for kind, existing in (("figure", figs), ("table", tabs)):
        first_seen = {}
        for n, index in sorted(seen[kind], key=lambda m: m[1]):
            first_seen.setdefault(n, index + 1)
        for n in existing:
            rows.append([f"{kind.capitalize()} {n}", f"paragraph {called[kind][n]}" if n in called[kind] else "none",
                         f"paragraph {first_seen[n]}" if n in first_seen else "not mentioned"])
            if n not in called[kind]:
                findings.append({"text": f"No callout line “[{kind.capitalize()} {n} here]” for {kind} {n}.",
                                 "group": "Figures and tables without a callout line", "short": f"[{kind.capitalize()} {n} here]"})
        order = []
        for n, _ in sorted(seen[kind], key=lambda m: m[1]):
            if n not in order:
                order.append(n)
        if order and order != sorted(order):
            findings.append({"text": f"{kind.capitalize()}s are first mentioned in the order {', '.join(map(str, order))}; "
                                     "they should be numbered in the order they appear in the text."})
    references = context.components["components"]["references"]
    if references["found"]:
        ref_position = context.manuscript.paragraphs[references["start"]].position
        early_tables = [t.index + 1 for t in context.manuscript.tables if t.position < ref_position]
        early_figures = [p.index + 1 for p in context.manuscript.paragraphs if p.has_drawing and p.position < ref_position]
        if early_tables:
            findings.append({"text": f"Table{'s' if len(early_tables) > 1 else ''} {', '.join(map(str, early_tables))} "
                                     "sit before the references; tables belong at the end of the file."})
        if early_figures:
            findings.append({"text": f"{len(early_figures)} picture(s) sit before the references (paragraph "
                                     f"{', '.join(map(str, early_figures))}); figures belong at the end of the file."})
    return {"findings": findings, "notes": [f"{sum(len(c) for c in called.values())} callout lines found.",
                                            {"head": ["", "Callout line", "First mentioned"], "rows": rows}]}


def table_borders(context, criterion) -> dict:
    """G24: tables with horizontal lines only (vertical borders from the table, its style or any cell are flagged)."""
    findings = [{"text": f"Table {t.index + 1} has vertical lines; please use horizontal lines only."}
                for t in context.manuscript.tables if t.vertical_borders]
    rows = [[f"Table {t.index + 1}", f"{len(t.rows)} × {len(t.rows[0]) if t.rows else 0}", "yes" if t.vertical_borders else "no",
             (t.rows[0][0] if t.rows and t.rows[0] else "")[:40]] for t in context.manuscript.tables]
    return {"findings": findings, "notes": [{"head": ["Table", "Rows × columns", "Vertical lines", "First cell"], "rows": rows}]}


def figure_images(context, criterion) -> dict:
    """G25: each picture's type and size; small raster images are flagged, SVG is a reminder only."""
    findings, rows = [], []
    for number, image in enumerate(context.manuscript.images, start=1):
        size = f"{image.width} × {image.height} px" if image.width else "size not recorded"
        small = image.width and image.width < 1000 and image.kind in ("png", "jpeg", "jpg", "gif", "bmp")
        rows.append([f"Picture {number}", image.kind, size, f"{image.bytes // 1024} KB", "low resolution" if small else "✓"])
        if small:
            findings.append({"text": f"Picture {number} in the file is only {image.width} pixels wide; please provide a higher "
                                     "resolution (or an .svg).", "group": "Pictures with a low resolution (please provide a higher resolution or an .svg)",
                             "short": f"Picture {number}: {image.width} pixels wide"})
    notes = [f"{len(rows)} pictures in the file; under 1000 pixels wide is flagged.",
             {"head": ["", "Type", "Size", "File size", "Result"], "rows": rows}] if rows else ["No pictures in the file."]
    return {"findings": findings, "notes": notes}


def captions(context, criterion) -> dict:
    """G26: every figure and table has a numbered caption with a title."""
    figs, tabs = numbered(context)
    found = {"figure": {c["number"]: c["text"] for c in context.components["figures"]["captions"]},
             "table": {c["number"]: c["text"] for c in context.components["tables"]["captions"]}}
    findings, rows = [], []
    for kind, existing in (("figure", figs), ("table", tabs)):
        for n in existing:
            title = (found[kind].get(n) or "").strip()
            rows.append([f"{kind.capitalize()} {n}", title or "–"])
            if n not in found[kind]:
                findings.append({"text": f"{kind.capitalize()} {n} has no caption with its number."})
            elif not title:
                findings.append({"text": f"The caption of {kind} {n} has a number but no title."})
    return {"findings": findings, "notes": [{"head": ["", "Caption title"], "rows": rows}]}


def supplementary_labels(line: str) -> list[tuple[str, int]]:
    """(name, where it starts in the line) for every supplementary item named: "Table S2", "Appendix A"."""
    found = [(f"Appendix {m.group(1)}", m.start()) for m in APPENDIX.finditer(line)]
    for m in S_ITEM.finditer(line):
        if not m.group(1) and not m.group(3):
            continue  # "Table 1": an ordinary table
        numbers = [int(m.group(4))]
        for separator, number in re.findall(r"(,|[–\-]|to|and|&)\s*S?(\d+)", m.group(5)):
            first = numbers[-1] + 1 if separator in ("–", "-", "to") else int(number)
            numbers += range(first, min(int(number), first + 20) + 1)
        found += [(f"{KINDS[m.group(2)[:3].lower()]} S{n}", m.start()) for n in numbers]
    return found


def supplementary(context, criterion) -> dict:
    """X14: every item in the supplementary materials is referred to in the manuscript, and every reference to one exists.

    An item exists when a paragraph of the supplementary file starts with its label ("Table S1. …"). An appendix
    without an S ("Appendix A") may also sit in the manuscript itself, under a line that starts with its label.
    Only the labels of the supplementary file are read, never its content.
    """
    mentioned, existing = {}, []
    for line in context.manuscript.text.splitlines():
        for name, start in supplementary_labels(line):
            if start == 0 and " S" not in name:
                existing.append(name)
            else:
                mentioned[name] = mentioned.get(name, 0) + 1
    if context.supplementary is None:
        missing = [name for name in mentioned if name not in existing]
        findings = [{"text": f"The manuscript refers to supplementary materials ({', '.join(missing)}), but we received no file "
                             "with supplementary materials."}] if missing else []
        return {"findings": findings, "notes": ["No supplementary materials were imported." +
                                                (f" The manuscript refers to: {', '.join(missing)}." if missing else "")]}
    for line in context.supplementary.text.splitlines():
        existing += [name for name, start in supplementary_labels(line) if start == 0]
    existing = list(dict.fromkeys(existing))
    findings = [{"text": f"{name} is in the supplementary materials but is not referred to in the manuscript.",
                 "group": "Supplementary materials not referred to in the manuscript", "short": name}
                for name in existing if name not in mentioned]
    findings += [{"text": f"The manuscript refers to {name}, which is not in the supplementary materials.",
                  "group": "References in the manuscript to supplementary materials that do not exist", "short": name}
                 for name in mentioned if name not in existing]
    rows = [[name, "✓" if name in existing else "does not exist", f"{mentioned[name]}x" if name in mentioned else "not mentioned"]
            for name in dict.fromkeys(existing + list(mentioned))]
    return {"findings": findings, "notes": [f"{len(existing)} labelled items found (a paragraph that starts with the label, such as "
                                            "“Table S1.”). Only the labels were read, not the content.",
                                            {"head": ["", "In the supplementary materials", "Mentioned in the manuscript"], "rows": rows}]}
