"""criteria.toml: every criterion, read once, grouped by area, and written out as docs/criteria.md."""

import tomllib
from itertools import groupby
from pathlib import Path

CHECKED = ("automated", "manual", "both", "none", "undecided")
LABELS = {"automated": "Automated", "manual": "Checked by a person", "both": "Automated, then checked by a person",
          "none": "Not checked at this stage", "undecided": "Still to decide"}


def load(file: Path) -> dict:
    """The file as a dict with 'criteria' (the header) and 'criterion' (the list), checked for mistakes."""
    with file.open("rb") as handle:
        data = tomllib.load(handle)
    ids = [c["id"] for c in data["criterion"]]
    if len(ids) != len(set(ids)):
        raise ValueError("criteria.toml: an id is used twice")
    for c in data["criterion"]:
        if c["checked"] not in CHECKED:
            raise ValueError(f"criteria.toml: {c['id']} has an unknown 'checked'")
        if c["checked"] in ("automated", "both") and not c.get("automated"):
            raise ValueError(f"criteria.toml: {c['id']} is automated but says nothing about how")
        if c["checked"] in ("manual", "both") and not c.get("manual"):
            raise ValueError(f"criteria.toml: {c['id']} is manual but says nothing about how")
        if c["checked"] in ("none", "undecided") and not c.get("reason"):
            raise ValueError(f"criteria.toml: {c['id']} is not checked but gives no reason")
    return data


def by_area(criteria: list[dict]) -> list[tuple[str, list[dict]]]:
    """The criteria grouped by area, in the file's order."""
    return [(area, list(items)) for area, items in groupby(criteria, key=lambda c: c["area"])]


def as_markdown(data: dict) -> str:
    """The public document: what is checked, how, by whom, and why."""
    header, lines = data["criteria"], []
    lines += [f"# What the EJDH Review App checks (criteria {header['version']}, {header['date']})", "",
              "This page is generated from `criteria.toml`, the file the app itself runs on, so the two cannot differ.",
              f"Criteria marked **G** come from the journal's [submission guidelines]({header['guidelines']}); "
              "criteria marked **X** were added by the editorial team.", "", header["note"].strip(), ""]
    for area, items in by_area(data["criterion"]):
        lines += [f"## {area}", ""]
        for c in items:
            weight = f" · {c['weight']}" if c.get("weight") else ""
            lines += [f"### {c['id']} · {c['title']}", "", f"*{LABELS[c['checked']]}{weight}.* Source: {c['quote'].strip()}", ""]
            for field, label in (("automated", "The app"), ("manual", "The editorial assistant"), ("look_for", "Look for"),
                                 ("skip", "Already checked, so no need to look again"),
                                 ("method", "How the app checks this, step by step"), ("why", "Why this way"),
                                 ("reason", "Why not")):
                if isinstance(c.get(field), list):
                    lines += [f"**{label}:**", ""] + [f"- {item}" for item in c[field]] + [""]
                elif c.get(field):
                    lines += [f"**{label}:** {c[field].strip()}", ""]
    return "\n".join(lines)
