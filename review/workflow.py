"""One version of a manuscript from components to report: its files, the background run of the checks, and the
comparison with the previous version. (In the code a version is called a round.)

Per version the app writes two files in about/: components-vN.json (what was found and confirmed) and review-vN.json
(the automated results, the reviewer's dismissals and manual points, and the verdicts on the previous version's points).
A finding the app marks "not a problem" itself (auto_dismiss) counts as dismissed unless the reviewer restored it: its
key is then in "kept", which the next version takes over when its checks run.
"""

import hashlib
import json
import threading
from datetime import datetime
from pathlib import Path

from django.conf import settings

from review import checks, components, criteria, project
from review.lookup import Lookup
from review.manuscript import Manuscript
from review.settings_files import load_review

RUNNING: dict[str, threading.Thread] = {}
LOCK = threading.RLock()  # re-entrant: a step may load, change and save under one hold


def components_file(folder: Path, number: int) -> Path:
    return folder / "about" / f"components-v{number}.json"


def review_file(folder: Path, number: int) -> Path:
    return folder / "about" / f"review-v{number}.json"


def load_components(folder: Path, number: int) -> dict:
    return project.read_json(components_file(folder, number))


def load_round(folder: Path, number: int) -> dict:
    data = {"automated": {"started": "", "finished": "", "results": {}}, "dismissed": {}, "kept": [], "manual": {},
            "previous": {}, "seen": {}, "updated": ""}
    data.update(project.read_json(review_file(folder, number)))
    return data


def save_round(folder: Path, number: int, data: dict, now: datetime) -> None:
    data["updated"] = now.isoformat(timespec="minutes")
    with LOCK:
        project.write_json(review_file(folder, number), data)


def open_manuscripts(folder: Path, number: int) -> list[Manuscript | None]:
    """The manuscript, the title page and the supplementary materials of a version (None for a file that was not imported)."""
    round_ = project.rounds(folder)[number - 1]
    return [Manuscript(file) if file else None for file in (round_.manuscript, round_.title_page, round_.supplementary)]


def find_components(folder: Path, number: int, links: dict | None = None, absent: list[str] | None = None,
                    confirmed: bool = False) -> dict:
    """Find the components, with the reviewer's assignment when given, and save them for the round."""
    manuscript, title_page, _ = open_manuscripts(folder, number)
    previous = load_components(folder, number)
    if links is None and "assigned" in previous and previous.get("confirmed"):
        links, absent = previous["assigned"], previous.get("absent", [])
    found = components.find(manuscript, title_page, links, absent)
    found["confirmed"] = confirmed
    project.write_json(components_file(folder, number), found)
    return found


def forget(folder: Path, number: int) -> None:
    """Remove what the app wrote for a version (its components and its review), for importing that version again."""
    with LOCK:
        for path in (components_file(folder, number), review_file(folder, number)):
            path.unlink(missing_ok=True)


def components_signature(found: dict) -> str:
    """What the checks depend on: which headings start which component; changes mean the results are outdated."""
    key = json.dumps({"assigned": found.get("assigned", {}), "absent": found.get("absent", [])}, sort_keys=True)
    return hashlib.sha1(key.encode()).hexdigest()[:12]


def outdated(folder: Path, number: int) -> bool:
    """True when the automated checks ran on a different assignment of components than the one confirmed now."""
    data, found = load_round(folder, number), load_components(folder, number)
    signature = data["automated"].get("signature")
    return bool(signature) and found.get("confirmed", False) and signature != components_signature(found)


def active_criteria() -> list[dict]:
    """The criteria that are checked at this stage, in the order of criteria.toml."""
    data = criteria.load(settings.BASE_DIR / "criteria.toml")
    return [c for c in data["criterion"] if c["checked"] in ("automated", "manual", "both")]


def finding_key(criterion_id: str, text: str) -> str:
    """A key that survives re-runs and rounds: the criterion plus the finding's words, without any numbers."""
    words = "".join(ch for ch in text.lower() if ch.isalpha() or ch == " ")
    return f"{criterion_id}:{hashlib.sha1(words.encode()).hexdigest()[:10]}"


def start_checks(folder: Path, number: int, now: datetime) -> bool:
    """Run the automated checks in a background thread; False when a run is already going."""
    key = f"{folder.name}:{number}"
    if key in RUNNING and RUNNING[key].is_alive():
        return False
    data = load_round(folder, number)
    data["automated"] = {"started": now.isoformat(timespec="minutes"), "finished": "", "results": {}, "current": "",
                         "progress": {}, "signature": components_signature(load_components(folder, number))}
    save_round(folder, number, data, now)
    thread = threading.Thread(target=run_checks, args=(folder, number), daemon=True)
    RUNNING[key] = thread
    thread.start()
    return True


def run_checks(folder: Path, number: int) -> None:
    """Every automated check in turn, offline ones first, each result saved as soon as it is there."""
    manuscript, title_page, supplementary = open_manuscripts(folder, number)
    found = load_components(folder, number) or find_components(folder, number)
    review_settings = load_review()
    lookups = review_settings.get("lookups", {})
    lookup = Lookup(folder / "about" / "lookups.json", lookups, lookups.get("mailto", "")) if lookups.get("online", True) else None
    def progress(done: int, total: int, what: str) -> None:
        with LOCK:
            data = load_round(folder, number)
            data["automated"]["progress"] = {"done": done, "total": total, "what": what}
            save_round(folder, number, data, datetime.now())

    turnitin = project.rounds(folder)[number - 1].turnitin
    context = checks.Context(manuscript, title_page, found, lookup, review_settings, progress, supplementary, turnitin)
    previous = previous_round(folder, number)
    if previous and previous["kept"]:  # what the reviewer restored in the previous version stays restored
        with LOCK:
            data = load_round(folder, number)
            data["kept"] = sorted(set(data["kept"]) | set(previous["kept"]))
            save_round(folder, number, data, datetime.now())
    todo = [c for c in active_criteria() if c.get("check") and c["checked"] != "manual"]
    todo.sort(key=lambda c: c["check"] in checks.ONLINE)
    for criterion in todo:
        with LOCK:
            data = load_round(folder, number)
            data["automated"]["current"], data["automated"]["progress"] = criterion["id"], {}
            save_round(folder, number, data, datetime.now())
        result = checks.run(criterion["check"], context, criterion)
        for finding in result["findings"]:
            finding["key"] = finding_key(criterion["id"], finding["text"])
        with LOCK:  # the reviewer may be saving a dismissal at the same moment
            data = load_round(folder, number)
            data["automated"]["results"][criterion["id"]] = result
            save_round(folder, number, data, datetime.now())
    with LOCK:
        data = load_round(folder, number)
        data["automated"]["finished"] = datetime.now().isoformat(timespec="minutes")
        data["automated"]["current"], data["automated"]["progress"] = "", {}
        save_round(folder, number, data, datetime.now())


def is_running(folder: Path, number: int) -> bool:
    thread = RUNNING.get(f"{folder.name}:{number}")
    return bool(thread and thread.is_alive())


def previous_round(folder: Path, number: int) -> dict | None:
    return load_round(folder, number - 1) if number > 1 and review_file(folder, number - 1).exists() else None


def compare(data: dict, previous: dict | None) -> dict:
    """How this round's automated findings relate to last round's: {"key": "new"|"still there"}, plus the resolved ones."""
    if not previous:
        return {"status": {}, "resolved": []}
    old = {f["key"]: f for r in previous["automated"]["results"].values() for f in r["findings"]}
    new = {f["key"] for r in data["automated"]["results"].values() for f in r["findings"]}
    status = {key: ("still there" if key in old else "new") for key in new}
    resolved = [f["text"] for key, f in old.items() if key not in new and not is_dismissed(f, previous)]
    return {"status": status, "resolved": resolved}


def previous_points(previous: dict | None) -> list[dict]:
    """Last round's manual points, each with a key, so this round can mark them resolved or still open."""
    if not previous:
        return []
    points = []
    for criterion_id, entry in previous.get("manual", {}).items():
        for text in entry.get("points", []):
            points.append({"key": finding_key(criterion_id, text), "criterion": criterion_id, "text": text})
    return points


def is_dismissed(finding: dict, data: dict) -> bool:
    """Dismissed by the reviewer, or marked "not a problem" by the app and not restored."""
    return finding["key"] in data["dismissed"] or (bool(finding.get("auto_dismiss")) and finding["key"] not in data["kept"])


def applies(criterion: dict, data: dict) -> bool:
    """False for the plagiarism check of a version without a Turnitin report, also one that ran before the check existed.
    A check that crashed applies: the reviewer must see that (checks.run)."""
    if criterion.get("check") not in checks.NEEDS_TURNITIN:
        return True
    automated = data["automated"]["results"].get(criterion["id"])
    if automated is None:
        return not data["automated"]["finished"]
    return bool(automated.get("turnitin") or automated.get("failed"))


def outcome(criterion: dict, data: dict) -> dict:
    """What a criterion amounts to in this round: its live findings, reminders, whether its manual part is done, and
    whether you are done with it: answered, or moved on from (when there is nothing to answer), with no finding since."""
    if not applies(criterion, data):
        return {"findings": [], "points": [], "reminders": [], "automated_done": True, "manual_done": True, "done": True,
                "applies": False}
    automated = data["automated"]["results"].get(criterion["id"])
    findings = [f for f in (automated or {}).get("findings", []) if not is_dismissed(f, data)]
    manual = data["manual"].get(criterion["id"], {})
    to_answer = criterion["checked"] != "automated" and not criterion.get("manual_optional", False)
    manual_done = not to_answer or manual.get("outcome") in ("ok", "points")
    seen = data["seen"].get(criterion["id"])  # the findings there were when you moved on from it
    new = seen is not None and not {f["key"] for f in (automated or {}).get("findings", [])} <= set(seen)
    dealt_with = (manual_done if to_answer else seen is not None) and not new
    points = findings + [{"text": p, "key": finding_key(criterion["id"], p), "manual": True} for p in manual.get("points", [])]
    required = criterion["weight"] == "required"
    return {"findings": findings, "points": points if required else [], "reminders": points if not required else [],
            "automated_done": automated is not None or criterion["checked"] == "manual",
            "manual_done": manual_done, "done": dealt_with and (automated is not None or criterion["checked"] == "manual"), "new": new,
            "applies": True}


def round_status(folder: Path, number: int) -> int:
    """The step of a round: 3 components confirmed, 4 checks run, 5 manual checks done, 6 report exported."""
    found = load_components(folder, number)
    if not found.get("confirmed"):
        return 2
    data = load_round(folder, number)
    if not data["automated"]["finished"]:
        return 3
    if not all(outcome(c, data)["manual_done"] for c in active_criteria()):
        return 4
    return 6 if project.reports(folder, number) else 5


def status(folder: Path) -> tuple[int, str]:
    """The step the manuscript has reached, 1 to 6, with its label; steps 3 to 6 come from the latest round's files."""
    step, label = project.status(folder)
    if step >= 2 and project.rounds(folder):
        step = max(step, round_status(folder, len(project.rounds(folder))))
    return step, project.STEPS[step - 1]


def areas(data: dict) -> list[dict]:
    """The areas in order, each with its criteria and their outcomes, for the to-do list and the report."""
    result = []
    for area, items in criteria.by_area(active_criteria()):
        entries = [{"criterion": c, **outcome(c, data)} for c in items]
        result.append({"name": area, "criteria": entries,
                       "points": sum(len(e["points"]) for e in entries),
                       "reminders": sum(len(e["reminders"]) for e in entries),
                       "done": all(e["done"] for e in entries),
                       "started": any(e["automated_done"] or e["manual_done"] for e in entries)})
    return result
