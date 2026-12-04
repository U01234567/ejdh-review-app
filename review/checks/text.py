"""Checks on the text: keywords, headings, statistics, spelling variants, capitalisation, slips, placeholders."""

import re
from collections import Counter, defaultdict

from review.manuscript import URL

from .references import NARRATIVE, PARENTHETICAL

ADDRESS = re.compile(URL.pattern + r"|\bwww\.\S+|\S+@\S+")  # web and e-mail addresses: not the authors' own words

SMALL_WORDS = {"a", "an", "the", "and", "but", "or", "nor", "for", "so", "yet", "as", "at", "by", "in", "of",
               "on", "to", "up", "via", "vs", "per", "if", "is", "are", "be", "from", "into", "onto", "than", "with"}
# (British, American, British pattern, American pattern): whole words only, with the endings each form takes, so
# "labor" never matches "laboratory". Left out on purpose: -ise/-ize (both British), practice/practise and
# licence/license (the noun is the same in both), programme/program (British computing uses "program").
SPELLING_PAIRS = [
    ("colour", "color", r"colour(?:s|ed|ing|ful|less)?", r"color(?:s|ed|ing|ful|less)?"),
    ("behaviour", "behavior", r"behaviour(?:s|al|ally)?", r"behavior(?:s|al|ally)?"),
    ("centre", "center", r"centre(?:s|d)?", r"center(?:s|ed)?"),
    ("analyse", "analyze", r"analys(?:e|es|ed|ing)", r"analyz(?:e|es|ed|ing)"),
    ("favour", "favor", r"favour(?:s|ed|ing|able|ably|ite|ites)?", r"favor(?:s|ed|ing|able|ably|ite|ites)?"),
    ("labour", "labor", r"labour(?:s|ed|ing|er|ers)?", r"labor(?:s|ed|ing|er|ers)?"),
    ("defence", "defense", r"defences?", r"defenses?"),
    ("travelled", "traveled", r"travell(?:ed|ing|er|ers)", r"travel(?:ed|ing|er|ers)"),
    ("modelling", "modeling", r"modell(?:ed|ing)", r"model(?:ed|ing)"),
    ("counselling", "counseling", r"counsell(?:ed|ing|or|ors)", r"counsel(?:ed|ing|or|ors)"),
    ("ageing", "aging", r"ageing", r"aging"),
    ("judgement", "judgment", r"judgements?", r"judgments?"),
    ("grey", "gray", r"greys?", r"grays?"),
    ("catalogue", "catalog", r"catalogues?", r"catalogs?"),
    ("paediatric", "pediatric", r"paediatric(?:s|ian|ians)?", r"pediatric(?:s|ian|ians)?"),
    ("anaemia", "anemia", r"anaemi(?:a|c)", r"anemi(?:a|c)"),
    ("oestrogen", "estrogen", r"oestrogens?", r"estrogens?"),
    ("haemo-", "hemo-", r"haemo[a-z]*", r"hemo[a-z]*"),
    ("foetal", "fetal", r"foet(?:al|us|uses)", r"fet(?:al|us|uses)"),
    ("tumour", "tumor", r"tumours?", r"tumors?"),
    ("enrol", "enroll", r"enrol(?:s|ment|ments)?", r"enroll(?:s|ment|ments)?"),
    ("fulfil", "fulfill", r"fulfil(?:s|ment)?", r"fulfill(?:s|ment)?"),
    ("skilful", "skillful", r"skilful(?:ly)?", r"skillful(?:ly)?"),
    ("artefact", "artifact", r"artefacts?", r"artifacts?"),
]
PLACEHOLDERS = [r"Error! Reference source not found", r"Error! Bookmark not defined", r"\?\?\?*", r"\bTBD\b",
                r"\bTODO\b", r"\bTBA\b", r"\[citation(?: needed)?\]", r"\[ref\]", r"\[insert [^\]]*\]", r"\[add [^\]]*\]",
                r"\bLorem ipsum\b", r"\[\?\]"]


def keywords(context, criterion) -> dict:
    """G17: at least three keywords, read from the keywords as linked in step 3 ("Keywords: a; b; c", or a heading
    "Keywords" with the list under it)."""
    if "keywords" in context.components.get("absent", []):  # decided in step 3; G32 carries it into the report
        return {"findings": [], "notes": ["Marked as missing in report in step 3: the report asks for the keywords under G32."]}
    text = context.component_text("keywords").strip()
    if not text:
        return {"findings": [{"text": "No keywords were found: no 'Keywords:' line, and no keywords linked in step 3."}], "notes": []}
    listed = re.sub(r"^\s*key\s*words\s*[:.]?\s*", "", text, flags=re.I)
    items = [k.strip(" .") for k in re.split(r"[;,\n]", listed) if k.strip(" .")]
    findings = [{"text": f"Only {len(items)} keywords; the guidelines ask for at least three."}] if len(items) < 3 else []
    return {"findings": findings, "notes": [f"{len(items)} keywords.", {"head": ["Keyword"], "rows": [[k] for k in items]}]}


def title_case_of(text: str) -> str:
    words = text.split()
    out = []
    for i, word in enumerate(words):
        bare = word.strip("()[]:,.;")
        if bare.isupper() and len(bare) >= 2:  # RCT, COVID-19: an abbreviation stays as it is
            out.append(word)
        elif i and bare.lower() in SMALL_WORDS and len(bare) < 4:
            out.append(word.lower())
        elif re.match(r"^[a-z][A-Z]", bare):  # mHealth, eHealth: a name, left alone
            out.append(word)
        else:
            out.append(re.sub(r"(^|[-/])([a-z])", lambda m: m.group(1) + m.group(2).upper(),
                              word if not word.isupper() else word.lower()))
    return " ".join(out)


def title_case(context, criterion) -> dict:
    """G05: every heading in Title Case; the differences are findings, every heading is in the full result."""
    findings, rows = [], []
    title = context.components["components"]["title"].get("start")
    for heading in context.components["headings"]:
        text = heading["text"]
        if heading["index"] == title or re.match(r"^(references|abstract|keywords)$", text.strip().lower()):
            continue
        suggested = title_case_of(text)
        if text.isupper():  # capitals are a styling choice, not a case
            rows.append([text, "–", "✓ capitals"])
            continue
        if suggested != text:
            findings.append({"text": f"“{text}” → “{suggested}”", "where": f"paragraph {heading['index'] + 1}",
                             "group": "Headings not in Title Case, with the suggested form", "short": f"“{text}” → “{suggested}”"})
        rows.append([text, suggested if suggested != text else "–", "✓" if suggested == text else "not Title Case"])
    return {"findings": findings, "notes": [f"{len(rows)} headings read, {len(findings)} not in Title Case.",
                                            {"head": ["Heading", "Suggested", "Result"], "rows": rows}]}


def numbers_in(context) -> list[tuple[str, str]]:
    """(where, text) for every body paragraph and table cell with digits in it."""
    found = [(f"paragraph {p.index + 1}", p.text) for p in context.body if re.search(r"\d", p.text)]
    found += [(f"table {t.index + 1}", t.text) for t in context.manuscript.tables]
    return found


def decimals(context, criterion) -> dict:
    """G19: means and SDs to one or two decimals; three or more decimals are flagged (p-values excepted)."""
    findings, rows = [], []
    for where, text in numbers_in(context):
        read = []
        for match in re.finditer(r"(?<![\d.])\d+\.\d+(?!\d)", text):
            before = text[max(0, match.start() - 12):match.start()].lower()
            if re.search(r"\bp\s*[=<>≤≥]\s*$|\bp\s*$|doi|10\.\d", before) or "/" in text[match.start() - 15:match.start()]:
                continue
            places = len(match.group(0).split(".")[1])
            read.append(match.group(0) if places < 3 else f"{match.group(0)} ⚠")
            if places >= 3:
                findings.append({"text": f"“{match.group(0)}” has {places} decimals "
                                         f"({where}); means and SDs take one decimal on integer scales, otherwise two.",
                                 "group": "Statistics with three or more decimals (one decimal on integer scales, otherwise two)",
                                 "short": f"{match.group(0)} ({where})"})
        if read:
            rows.append([where, ", ".join(read[:60]) + (" …" if len(read) > 60 else ""), "✓" if "⚠" not in "".join(read) else "three or more decimals"])
    return {"findings": findings[:30], "notes": [f"{sum(len(r[1].split(', ')) for r in rows)} numbers with decimals read in "
                                                 f"{len(rows)} paragraphs and tables (p-values and DOIs left out); ⚠ marks three or more decimals.",
                                                 {"head": ["Where", "Numbers with decimals", "Result"], "rows": rows}]}


P_HEADER = re.compile(r"^\s*\(?\s*p\s*(?:-?\s*values?)?\s*\)?\s*[a-z*]?\s*$", re.I)
P_VALUE = re.compile(r"^\s*([<>≤≥=]?)\s*(0?\.\d+|0|1(?:\.0+)?)\s*[*†a-z]{0,3}\s*$")


def p_problem(sign: str, value: str) -> str:
    """What is wrong with one p-value, or '' when it is right."""
    if value.startswith("0.") or value in ("0", "1") or value.startswith("1."):
        return "leading zero, or not a decimal"
    if value == ".000":
        return "should be 'p < .001'"
    if len(value) != 4 and not (sign in "<>≤≥" and sign and value in (".001", ".01", ".05")):
        return f"{len(value) - 1} decimals instead of three"
    return ""


def p_columns(table) -> tuple[int, int] | None:
    """(header row, column) of a column headed 'p' or 'p-value' in the first three rows, or None."""
    for r, row in enumerate(table.rows[:3]):
        for c, cell in enumerate(row):
            if P_HEADER.match(cell):
                return r, c
    return None


def p_values(context, criterion) -> dict:
    """G20: p-values to three decimals, without a leading zero, never 'p = .000'; in the text and in p columns of tables."""
    findings, rows, tables = [], [], []
    for where, text in numbers_in(context):
        for match in re.finditer(r"\bp\s*([=<>≤≥])\s*(0?\.\d+|0|1)\b", text, re.I):
            sign, value = match.group(1), match.group(2)
            problem = p_problem(sign, value)
            rows.append([where, f"p {sign} {value}", problem or "✓"])
            if problem:
                findings.append({"text": f"“p {sign} {value}”: {problem} ({where}).", "group": "p-values not reported to three decimals",
                                 "short": f"p {sign} {value} ({where}): {problem}"})
    for table in context.manuscript.tables:
        where = f"table {table.index + 1}"
        column = p_columns(table)
        if column is None:
            tables.append([where.capitalize(), (table.rows[0][0] if table.rows and table.rows[0] else "")[:50],
                           "no p column recognised" + ("; it mentions p" if re.search(r"\bp\b", table.text) else "")])
            continue
        header, c = column
        read = 0
        for row in table.rows[header + 1:]:
            cell = row[c].strip() if c < len(row) else ""
            match = P_VALUE.match(cell)
            if not match:
                continue
            read += 1
            problem = p_problem(match.group(1), match.group(2))
            rows.append([f"{where}, p column", cell, problem or "✓"])
            if problem:
                findings.append({"text": f"“{cell}” in the p column of {where}: {problem}.", "group": "p-values not reported to three decimals",
                                 "short": f"{cell} ({where}): {problem}"})
        tables.append([where.capitalize(), (table.rows[0][0] if table.rows and table.rows[0] else "")[:50], f"p column read: {read} values"])
    notes = [f"{len(rows)} p-values read, {len(findings)} not to three decimals.",
             {"head": ["Where", "As written", "Result"], "rows": rows} if rows else "No p-values found.",
             {"you": True, "head": ["Table", "First cell", "What the app read"], "rows": tables} if tables else
             {"you": True, "text": "The manuscript has no tables."}]
    return {"findings": findings[:40], "notes": notes}


def spelling_variant(context, criterion) -> dict:
    """G27: British or American spelling, not both; one general finding with examples (no locations)."""
    text = "\n".join(p.text for p in context.body)
    text = ADDRESS.sub(" ", PARENTHETICAL.sub(" ", NARRATIVE.sub(" ", text))).lower()  # names and addresses are not the authors' spelling
    british, american, rows = [], [], []
    for uk, us, uk_pattern, us_pattern in SPELLING_PAIRS:
        n_uk, n_us = len(re.findall(r"\b" + uk_pattern + r"\b", text)), len(re.findall(r"\b" + us_pattern + r"\b", text))
        if n_uk:
            british.append(f"{uk} ({n_uk}x)")
        if n_us:
            american.append(f"{us} ({n_us}x)")
        if n_uk or n_us:
            rows.append([uk, f"{n_uk}x" if n_uk else "–", us, f"{n_us}x" if n_us else "–"])
    findings = []
    if british and american:
        findings.append({"text": "British and American spelling are mixed, for example " +
                                 ", ".join(british[:3]) + " next to " + ", ".join(american[:3]) + "."})
    return {"findings": findings, "notes": [f"{len(SPELLING_PAIRS)} word pairs looked for in the main text, whole words only, with their "
                                            "usual endings (colour, colours, coloured); in-text citations and web addresses left out.",
                                            {"head": ["British", "Found", "American", "Found"], "rows": rows}]}


def capitalisation(context, criterion) -> dict:
    """X12: names and terms spelled the same way throughout (mHealth / Mhealth), ignoring sentence starts."""
    variants = defaultdict(Counter)
    for p in context.body:
        for sentence in re.split(r"(?<=[.!?])\s+", ADDRESS.sub(" ", p.text)):
            rest = re.sub(r"^\W*[A-Za-z][A-Za-z-]*", "", sentence)  # the first word, which is capitalised anyway
            for word in re.findall(r"[A-Za-z][A-Za-z-]{3,}", rest):
                variants[word.lower()][word] += 1
    findings, rows = [], []
    for forms in variants.values():
        if len(forms) > 1 and any(a[1:] != b[1:] for a in forms for b in forms):
            counted = ", ".join(f"{form} ({n}x)" for form, n in forms.most_common())
            findings.append({"text": f"“{forms.most_common(1)[0][0]}” is written in more than one way: {counted}.",
                             "group": "Terms written in more than one way", "short": counted})
            rows.append([counted])
    return {"findings": findings, "notes": [f"{len(rows)} terms written in more than one way (sentence starts left out).",
                                            {"head": ["Forms found"], "rows": rows} if rows else "Every term is written the same way."]}


PAIRS = {"(": ")", "[": "]", "“": "”"}
CLOSES = {")": "(", "]": "[", "”": "“\"", '"': "“\""}  # a straight " also closes a curly “, and a curly ” a straight "


def unmatched_at(text: str) -> tuple[int | None, list[tuple[int, int]]]:
    """The position of the first bracket or quotation mark that is opened and never closed (or closed, never opened),
    and the (start, end) of every quotation that opens with a curly mark and closes with a straight one, or the reverse."""
    stack, mixed = [], []
    for i, char in enumerate(text):
        opener = next((j for j in reversed(stack) if text[j] in CLOSES.get(char, "")), None)
        if opener is not None:
            stack.remove(opener)
            if text[opener] + char in ('“"', '"”'):
                mixed.append((opener, i))
        elif char in PAIRS or char == '"':
            stack.append(i)
        elif char in CLOSES:
            return i, mixed
    stack = [j for j in stack if text[j] != '"']  # a lone straight mark is left alone: it may be an inch sign
    return (stack[0] if stack else None), mixed


def basic_slips(context, criterion) -> dict:
    """X13: repeated words and unmatched brackets or quotation marks, each with its passage."""
    findings, rows = [], []
    for p in context.body:
        where = f"paragraph {p.index + 1}"
        for m in re.finditer(r"\b([A-Za-z]+)\s+\1\b", p.text, re.I):
            if m.group(1).lower() in ("that", "had"):
                continue
            passage = p.text[max(0, m.start() - 50):m.end() + 50]
            findings.append({"text": f"A word typed twice, “{m.group(0)}”, in: …{passage}…", "where": where,
                             "group": "Words typed twice", "short": f"“{m.group(0)}” in: …{passage}…"})
            rows.append([where, f"“{m.group(0)}”", passage])
        at, mixed = unmatched_at(p.text)
        for start, end in mixed:
            what = f"opened with {p.text[start]} and closed with {p.text[end]}"
            passage = p.text[start:end + 1] if end - start < 90 else p.text[start:start + 45] + " … " + p.text[end - 40:end + 1]
            findings.append({"text": f"Quotation marks that do not match ({what}), at: {passage}", "where": where,
                             "group": "Quotation marks that do not match: one curly, one straight", "short": f"{what}, at: {passage}"})
            rows.append([where, f"quotation marks that do not match: {what}", passage])
        if at is not None:
            char = p.text[at]
            if char in PAIRS:  # an opener: show what follows it; a closer: show what comes before it
                what = "an opening quotation mark that is never closed" if char == "“" else f"a bracket “{char}” that is never closed"
                passage = p.text[at:at + 90].rstrip() + ("…" if len(p.text) > at + 90 else "")
            else:
                what = "a closing quotation mark that was never opened" if char == "”" else f"a bracket “{char}” that was never opened"
                passage = ("…" if at > 90 else "") + p.text[max(0, at - 90):at + 1].lstrip()
            findings.append({"text": f"{what.capitalize()}, at: {passage}", "where": where,
                             "group": "Brackets or quotation marks without their pair", "short": f"{what}, at: {passage}"})
            rows.append([where, what, passage])
    return {"findings": findings, "notes": [f"{len(context.body)} paragraphs of the main text read; {len(rows)} typos found.",
                                            {"head": ["Where", "Typo", "Passage"], "rows": rows} if rows else "No typos found."]}


def placeholders(context, criterion) -> dict:
    """X10: no broken cross-references ('Error! Reference source not found.') or typed placeholders."""
    text = context.manuscript.text + "\n" + context.manuscript.hidden_text
    findings = []
    for pattern in PLACEHOLDERS:
        for match in re.finditer(pattern, text):
            snippet = text[max(0, match.start() - 40):match.end() + 40].replace("\n", " ")
            findings.append({"text": f"“{match.group(0)}”: …{snippet}…", "group": "Placeholders or broken references left in the text",
                             "short": f"“{match.group(0)}” (…{snippet[:50]}…)"})
    notes = [f"{len(PLACEHOLDERS)} kinds of placeholder looked for, in the text and in hidden text: {len(findings)} found."]
    if findings:
        notes.append({"head": ["Placeholder or broken reference", "Passage"], "rows": [[f["short"].split(" (")[0], f["text"].split(": ", 1)[1]]
                                                                                    for f in findings]})
    return {"findings": findings[:30], "notes": notes}
