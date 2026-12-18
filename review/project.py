"""Project folders: one per manuscript, with a review round per version received. No Django here.

projects/project-20261023-k7q2/
    materials/   manuscript-v1.docx, title-page-v1.docx, supplementary-v1.docx, turnitin-v1.pdf and proof-v1.pdf (the
                 typesetter's proof, step 7) when there are any, manuscript-v2.docx, ...
    about/       metadata.json, names.json (the names the files came with), fingerprints.json, backups/
    reports/     the exported reports, and the proofs with the app's comments (step 7)

The status of a round is worked out from what is in the folder, never saved (docs/decisions.md), apart from
whether the proof with comments was made for the proof now in the folder (step 7).
"""

import hashlib
import json
import re
import shutil
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

STEPS = ("Imported", "Metadata added", "Components linked", "Automated checks run", "Manual checks done",
         "Report exported", "Proof checked")
ID_PATTERN = re.compile(r"^project-\d{8}-[a-z0-9]{4}$")
ROUND_PATTERN = re.compile(r"^manuscript-v(\d+)\.docx$")
METADATA_FIELDS = ("title", "authors", "submission_number", "article_type", "reviewer")
REPORT_NAME = re.compile(r"^(?:report-v(?P<old>\d+)-(?P<old_time>\d{8}-\d{4})"  # before 1.1.0
                         r"|.+ - version (?P<number>\d+) - (?P<time>\d{4}-\d{2}-\d{2} \d{2}\.\d{2}))\.docx$")
PROOF_NAME = re.compile(r"^.+ - version (?P<number>\d+) - (?P<time>\d{4}-\d{2}-\d{2} \d{2}\.\d{2}) - proof\.pdf$")
ROLES = (("manuscript", ".docx"), ("title-page", ".docx"), ("supplementary", ".docx"), ("turnitin", ".pdf"),
         ("proof", ".pdf"))  # the proof is imported in step 7, never with the Word files


@dataclass(frozen=True)
class Round:
    number: int
    manuscript: Path
    title_page: Path | None
    supplementary: Path | None
    turnitin: Path | None = None  # the plagiarism report from Turnitin (PDF), when it was imported
    proof: Path | None = None     # the typesetter's proof (PDF), when it was imported (step 7)


def create(projects: Path, today: date, token: str) -> Path:
    """Make the folders of a new project and return its path; token is four random characters."""
    project = projects / f"project-{today:%Y%m%d}-{token}"
    for folder in ("materials", "about/backups", "reports"):
        (project / folder).mkdir(parents=True)
    return project


def list_projects(projects: Path) -> list[Path]:
    """Every project folder, by name."""
    if not projects.is_dir():
        return []
    return sorted(p for p in projects.iterdir() if p.is_dir() and ID_PATTERN.match(p.name))


def rounds(project: Path) -> list[Round]:
    """The rounds of a project, from the manuscript files, in order."""
    found = []
    for file in (project / "materials").iterdir():
        match = ROUND_PATTERN.match(file.name)
        if not match:
            continue
        number = int(match.group(1))
        others = [file.with_name(f"{role}-v{number}{kind}") for role, kind in ROLES[1:]]
        found.append(Round(number, file, *(other if other.exists() else None for other in others)))
    return sorted(found, key=lambda r: r.number)


def add_round(project: Path, manuscript: Path, title_page: Path | None = None, supplementary: Path | None = None,
              turnitin: Path | None = None, number: int | None = None) -> Round:
    """Copy the files in as the next round, with a backup, a fingerprint and the name each file came with.

    With a number, the files replace those of that round ("Import this version again"): every file of the round,
    its backup, fingerprint and original name go first, also of a role that is not imported again.
    """
    number = number or len(rounds(project)) + 1
    names = read_json(project / "about" / "names.json")
    prints = fingerprints(project)
    for role, kind in ROLES:
        name = f"{role}-v{number}{kind}"
        for old in (project / "materials" / name, project / "about" / "backups" / name):
            old.unlink(missing_ok=True)
        names.pop(name, None)
        prints.pop(f"materials/{name}", None)
    write_json(project / "about" / "fingerprints.json", prints)
    for source, (role, kind) in zip((manuscript, title_page, supplementary, turnitin), ROLES):
        if source is not None:
            copy_in(project, source, f"{role}-v{number}{kind}", names)
    write_json(project / "about" / "names.json", names)
    return rounds(project)[number - 1]


def add_proof(project: Path, number: int, source: Path) -> Path:
    """Copy the typesetter's proof in for a version, replacing an earlier proof of that version."""
    names = read_json(project / "about" / "names.json")
    target = copy_in(project, source, f"proof-v{number}.pdf", names)
    write_json(project / "about" / "names.json", names)
    return target


def copy_in(project: Path, source: Path, name: str, names: dict) -> Path:
    """A file into materials/, with a backup, a fingerprint and the name it came with (noted in names)."""
    target = project / "materials" / name
    shutil.copyfile(source, target)
    shutil.copyfile(source, project / "about" / "backups" / name)
    record_fingerprint(project, target)
    names[name] = source.name
    return target


def locked_files(round_: Round) -> list[str]:
    """The files of a round another program holds open (Word on Windows locks a document it has open)."""
    locked = []
    for file in (round_.manuscript, round_.title_page, round_.supplementary, round_.turnitin):
        try:
            if file and file.exists():
                file.open("r+b").close()
        except PermissionError:
            locked.append(file.name)
    return locked


def original_names(project: Path, round_: Round) -> list[tuple[str, str]]:
    """(the name the file came with, what it is) for every file of a round, for the report."""
    names = read_json(project / "about" / "names.json")
    files = ((round_.manuscript, "manuscript"), (round_.title_page, "title page"), (round_.supplementary, "supplementary materials"))
    return [(names[file.name], role) for file, role in files if file]


def reports(project: Path, number: int | None = None) -> list[Path]:
    """The reports in reports/, oldest first; with a number, only those of that version.

    "EJDH - Doe et al. - version 1 - 2026-12-04 10.36.docx", and "report-v1-20261204-1036.docx" from before 1.1.0.
    """
    found = [(re.sub(r"\D", "", m["time"] or m["old_time"]), p) for p in (project / "reports").glob("*.docx")
             if (m := REPORT_NAME.match(p.name)) and (number is None or int(m["number"] or m["old"]) == number)]
    return [p for _, p in sorted(found)]


def proofs(project: Path, number: int | None = None) -> list[Path]:
    """The proofs with the app's comments in reports/, oldest first; with a number, only those of that version."""
    found = [(m["time"], p) for p in (project / "reports").glob("*.pdf")
             if (m := PROOF_NAME.match(p.name)) and (number is None or int(m["number"]) == number)]
    return [p for _, p in sorted(found)]


def report_version(report: Path) -> int:
    """The version a report in reports/ is about."""
    match = REPORT_NAME.match(report.name)
    return int(match["number"] or match["old"])


def received(round_: Round) -> datetime:
    """When a version was imported: the time its backup was written (never changed afterwards)."""
    backup = round_.manuscript.parent.parent / "about" / "backups" / round_.manuscript.name
    return datetime.fromtimestamp((backup if backup.exists() else round_.manuscript).stat().st_mtime)


def fingerprint(file: Path) -> str:
    return hashlib.sha256(file.read_bytes()).hexdigest()


def record_fingerprint(project: Path, file: Path) -> None:
    """Remember what a file looked like when the app last wrote or imported it."""
    prints = fingerprints(project)
    prints[file.relative_to(project).as_posix()] = fingerprint(file)  # always "/", so folders move between systems
    write_json(project / "about" / "fingerprints.json", prints)


def fingerprints(project: Path) -> dict:
    """The recorded fingerprints, by path relative to the project (always written with "/")."""
    return read_json(project / "about" / "fingerprints.json")


def changed_files(project: Path) -> list[str]:
    """Files that were changed or removed outside the app since their fingerprint was taken."""
    prints = fingerprints(project)
    return [name for name, digest in prints.items()
            if not (project / name).exists() or fingerprint(project / name) != digest]


def restore_backup(project: Path, name: str) -> None:
    """Put the app's backup of a materials file back, and refresh its fingerprint."""
    target = project / name
    shutil.copyfile(project / "about" / "backups" / target.name, target)
    record_fingerprint(project, target)


def metadata(project: Path) -> dict:
    """The metadata, with every field present (empty when not filled in)."""
    data = {field: "" for field in METADATA_FIELDS}
    data.update(read_json(project / "about" / "metadata.json"))
    return data


def save_metadata(project: Path, data: dict, now: datetime) -> None:
    """Write the metadata fields, keeping the import time and setting the update time."""
    current = metadata(project)
    current.update({field: data.get(field, "").strip() for field in METADATA_FIELDS})
    current.setdefault("imported", now.isoformat(timespec="minutes"))
    current["updated"] = now.isoformat(timespec="minutes")
    write_json(project / "about" / "metadata.json", current)


def readable(moment: str) -> str:
    """An ISO time such as 2026-10-23T17:36 as people write it: 23 Oct 2026, 17:36. Anything else as it is."""
    try:
        parsed = datetime.fromisoformat(moment)
    except (TypeError, ValueError):
        return moment
    return f"{parsed.day} {parsed:%b %Y, %H:%M}"


def status(project: Path) -> tuple[int, str]:
    """Imported (1) or Metadata added (2); review.workflow.status adds the steps of the round itself."""
    step = 2 if metadata(project)["title"] else 1
    return step, STEPS[step - 1]


def is_unsaved(project: Path) -> bool:
    """True right after an import: one round and no details saved yet, so cancelling may discard it."""
    return status(project)[0] == 1 and len(rounds(project)) == 1


def discard(project: Path) -> None:
    """Remove a project folder and everything in it (the files the person imported from stay where they were)."""
    shutil.rmtree(project)


def read_json(file: Path) -> dict:
    if not file.exists():
        return {}
    return json.loads(file.read_text(encoding="utf-8"))


def write_json(file: Path, data: dict) -> None:
    file.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
