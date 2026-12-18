"""The screens. Guards first, then the work; all state lives in the project folders."""

import json
import os
import secrets
import subprocess
import sys
import tempfile
import zipfile
from datetime import date, datetime
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404, HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from review import checks, components, criteria, manuscript, project, proof, report, workflow
from review.forms import ImportForm, MetadataForm, ProofForm, ReimportForm, RevisedForm
from review.settings_files import load_review, projects_dir

NOT_WORD = "This is not a Word document. Open the file in Word or LibreOffice, choose Save as → .docx, and import that."


def overview(request: HttpRequest) -> HttpResponse:
    """The start page: start a new review, or open one from the table of all manuscripts."""
    rows = [{"id": p.name, "metadata": project.metadata(p), "status": workflow.status(p), "rounds": project.rounds(p)}
            for p in project.list_projects(projects_dir())]
    rows.sort(key=lambda r: (r["status"][0], -(datetime.fromisoformat(r["metadata"]["updated"]).timestamp()
                                                 if r["metadata"]["updated"] else 0), r["id"]))
    return render(request, "review/start.html", {"rows": rows})


def new_review(request: HttpRequest) -> HttpResponse:
    form = ImportForm(request.POST or None, request.FILES or None)
    if request.method != "POST" or not form.is_valid():
        return render(request, "review/import.html", {"form": form, "heading": "Start a new review"})
    with tempfile.TemporaryDirectory() as folder:
        files = save_uploads(form, Path(folder))
        if files is None:
            form.add_error("manuscript", NOT_WORD)
            return render(request, "review/import.html", {"form": form, "heading": "Start a new review"})
        folder_path = project.create(projects_dir(), date.today(), secrets.token_hex(2))
        project.add_round(folder_path, *files)
    project.save_metadata(folder_path, {}, datetime.now())
    return redirect(f"/p/{folder_path.name}/details/")


def new_round(request: HttpRequest, project_id: str) -> HttpResponse:
    folder_path = project_path(project_id)
    form = RevisedForm(request.POST or None, request.FILES or None)
    context = {"form": form, "heading": f"Import the revised version (version {len(project.rounds(folder_path)) + 1})"}
    if request.method != "POST" or not form.is_valid():
        return render(request, "review/import.html", context)
    with tempfile.TemporaryDirectory() as folder:
        files = save_uploads(form, Path(folder))
        if files is None:
            form.add_error("manuscript", NOT_WORD)
            return render(request, "review/import.html", context)
        round_ = project.add_round(folder_path, *files)
    if form.cleaned_data["proof_only"]:
        data = workflow.load_round(folder_path, round_.number)
        data["proof_only"] = True
        workflow.save_round(folder_path, round_.number, data, datetime.now())
    project.save_metadata(folder_path, project.metadata(folder_path), datetime.now())
    return redirect(f"/p/{project_id}/")


def reimport(request: HttpRequest, project_id: str) -> HttpResponse:
    """Import this version again: new files under the same number, and everything done for the version starts over.

    Only while no report of the version was exported; never while its checks run or while one of its files is open.
    """
    folder_path = project_path(project_id)
    number = len(project.rounds(folder_path))
    form = ReimportForm(request.POST or None, request.FILES or None)
    context = {"form": form, "heading": f"Import version {number} again", "number": number, "reimport": True,
               "closed": bool(project.reports(folder_path, number) or project.proofs(folder_path, number))}
    if context["closed"] or request.method != "POST" or not form.is_valid():
        return render(request, "review/import.html", context)
    if workflow.is_running(folder_path, number):
        form.add_error(None, "The checks of this version are running. Wait until they are finished, then import again.")
        return render(request, "review/import.html", context)
    locked = project.locked_files(project.rounds(folder_path)[-1])
    if locked:
        form.add_error(None, f"{' and '.join(locked)} is open in another program, so nothing was changed. "
                             "Close it there and import again.")
        return render(request, "review/import.html", context)
    with tempfile.TemporaryDirectory() as folder:
        files = save_uploads(form, Path(folder))
        if files is None:
            form.add_error("manuscript", NOT_WORD)
            return render(request, "review/import.html", context)
        project.add_round(folder_path, *files, number=number)
    proof_only = workflow.load_round(folder_path, number)["proof_only"]
    workflow.forget(folder_path, number)
    if proof_only:  # the version stays one for the proof only
        data = workflow.load_round(folder_path, number)
        data["proof_only"] = True
        workflow.save_round(folder_path, number, data, datetime.now())
    project.save_metadata(folder_path, project.metadata(folder_path), datetime.now())
    return redirect(f"/p/{project_id}/")


def screen(folder_path: Path, request: HttpRequest) -> dict:
    """What the left panel shows on every screen of a manuscript: the card, the progress with its actions, the files."""
    number = len(project.rounds(folder_path))
    step, label = workflow.status(folder_path)
    data = workflow.load_round(folder_path, number)
    found = workflow.load_components(folder_path, number)
    reports = project.reports(folder_path, number)
    running = workflow.is_running(folder_path, number)
    view = request.resolver_match.url_name or "workspace"
    showing = {"details": 2, "components": 3, "run": 4, "workspace": 5, "export": 6, "proof": 7}[view]
    if view == "workspace" and not data["automated"]["results"]:
        showing = 4 if found.get("confirmed") else (3 if step >= 2 else 2)
    started = {3: bool(found) and not found.get("confirmed"), 4: bool(data["automated"]["started"]) and not data["automated"]["finished"],
               5: bool(data["manual"]) and step < 5, 7: bool(data["proof"]) and step < 7}
    phases = [("Preparation", (1, 2, 3)), ("Review", (4, 5)), ("Export", (6,)), ("Typesetting", (7,))]
    labels = {5: "Previous points marked", 6: "Review skipped"} if data["proof_only"] else {}
    steps = [{"number": n, "label": labels.get(n, name), "done": n <= step, "showing": n == showing, "started": started.get(n, False),
              "phase": next(p for p, ns in phases if n in ns)} for n, name in enumerate(project.STEPS, start=1)]
    rounds = project.rounds(folder_path)
    imported = [{"name": file.name, "path": f"materials/{file.name}"}
                for role in ("manuscript", "title_page", "supplementary", "turnitin", "proof") for r in rounds
                if (file := getattr(r, role))]
    files = {"Imported": imported, "Reports": [{"name": r.name, "path": f"reports/{r.name}"}
                                               for r in project.reports(folder_path) + project.proofs(folder_path)]}
    return {"id": folder_path.name, "metadata": project.metadata(folder_path), "step": step, "label": label,
            "steps": steps, "phases": phases, "rounds": rounds, "number": number, "files": files,
            "changed": project.changed_files(folder_path), "reports": reports, "running": running,
            "closed": bool(reports or project.proofs(folder_path, number)),
            "latest_report": reports[-1].name if reports else "", "showing": showing,
            "automated": data["automated"], "data": data, "confirmed": found.get("confirmed", False),
            "outdated": workflow.outdated(folder_path, number), "proof_only": data["proof_only"],
            "areas": workflow.areas(data) if data["automated"]["results"] else [],
            "minimised": step >= 4 and view in ("workspace", "run"),
            "just_made": request.GET.get("report", ""), "view": view}


def show(request: HttpRequest, project_id: str) -> HttpResponse:
    """The manuscript screen: the manuscript and its progress on the left, the work of the current step on the right."""
    folder_path = project_path(project_id)
    context = screen(folder_path, request)
    number, data = context["number"], context["data"]
    found = workflow.load_components(folder_path, number)
    previous = workflow.previous_round(folder_path, number)
    comparison = workflow.compare(data, previous)
    old_points = workflow.previous_points(previous)
    for point in old_points:
        point["verdict"] = data["previous"].get(point["key"], "")
    if data["proof_only"] and data["automated"]["results"]:  # no review: only the previous version's points
        context.update({"resolved": comparison["resolved"], "old_points": old_points,
                        "still_there": sum(v == "still there" for v in comparison["status"].values())})
        return render(request, "review/previous.html", context)
    areas = workflow.areas(data)
    slides = []
    for area in areas:
        for entry in area["criteria"]:
            cid = entry["criterion"]["id"]
            result = data["automated"]["results"].get(cid)
            entry["result"] = result
            entry["dismissed"] = [dict(f, reason=reason(f, data)) for f in (result or {}).get("findings", [])
                                  if workflow.is_dismissed(f, data)]
            groups: dict[str, list] = {}
            for finding in entry["findings"]:
                finding["change"] = comparison["status"].get(finding["key"], "")
                groups.setdefault(finding.get("group", ""), []).append(finding)
            if (result or {}).get("in_order"):  # one list of every finding, the dismissed ones in their place (X02)
                groups = {result["in_order"]: []}
                for finding in result["findings"]:
                    item = dict(finding, change=comparison["status"].get(finding["key"], ""))
                    if workflow.is_dismissed(finding, data):
                        item.update(dismissed=True, reason=reason(finding, data), by_app=finding["key"] not in data["dismissed"])
                    groups[result["in_order"]].append(item)
                groups = {title: items for title, items in groups.items() if items}
                entry["dismissed"] = []
            entry["finding_groups"] = [{"title": g, "items": items} for g, items in groups.items()]
            notes = (result or {}).get("notes", [])
            entry["you_notes"] = [n for n in notes if isinstance(n, dict) and n.get("you")]
            entry["full_notes"] = [n for n in notes if not (isinstance(n, dict) and n.get("you"))]
            if entry["criterion"]["checked"] == "automated":  # no Your check on this slide: everything in the full result
                entry["full_notes"], entry["you_notes"] = notes, []
            entry["manual"] = data["manual"].get(cid, {"outcome": "", "points": []})
            entry["old_points"] = [p for p in old_points if p["criterion"] == cid]
            entry["area"] = area["name"]
            entry["number"] = len(slides) + 1
            entry["needs_you"] = entry["criterion"]["checked"] != "automated" and not entry["manual_done"]
            slides.append(entry)
    context.update({
        "components": found.get("components", {}), "all_areas": areas, "slides": slides, "seen_json": json.dumps(data["seen"]),
        "resolved": comparison["resolved"], "old_points": old_points,
        "images": workflow.open_manuscripts(folder_path, number)[0].images if found else [],
        "spellcheck_note": load_review()["report"].get("spellcheck_note", ""),
        "criteria_todo": [c for c in workflow.active_criteria() if c["checked"] != "manual"]})
    return render(request, "review/project.html", context)


def reason(finding: dict, data: dict) -> str:
    """Why a finding is dismissed: the reviewer's reason, or the app's mark."""
    if finding["key"] in data["dismissed"]:
        return data["dismissed"][finding["key"]].get("reason", "")
    return finding.get("auto_dismiss", "")


def link_components(request: HttpRequest, project_id: str) -> HttpResponse:
    """Step 3: the headings as a tree on the left, the components as labelled spaces on the right."""
    folder_path = project_path(project_id)
    number = len(project.rounds(folder_path))
    names = [n for n in list(components.COMPONENTS) + list(components.STATEMENTS) if n != "title"]
    if request.method == "POST":
        try:
            incoming = json.loads(request.body)
        except ValueError:
            return JsonResponse({"saved": False}, status=400)
        links = {name: [int(i) for i in indexes] for name, indexes in incoming.get("assigned", {}).items() if name in names}
        absent = [name for name in incoming.get("absent", []) if name in names]
        workflow.find_components(folder_path, number, links, absent, confirmed=True)
        project.save_metadata(folder_path, project.metadata(folder_path), datetime.now())
        return JsonResponse({"saved": True})
    found = workflow.load_components(folder_path, number) or workflow.find_components(folder_path, number)
    ms = workflow.open_manuscripts(folder_path, number)[0]
    context = screen(folder_path, request)
    context.update({"found": found, "names": names, "tree_json": json.dumps(found["tree"]),
                    "assigned_json": json.dumps(found["assigned"] if found.get("confirmed") else {}),
                    "automatic_json": json.dumps(found["automatic"]), "absent_json": json.dumps(found.get("absent", [])),
                    "title_page_json": json.dumps({n: e.get("on_title_page", False) for n, e in found["components"].items()}),
                    "paragraphs_json": json.dumps([[p.index, p.text[:120]] for p in ms.paragraphs])})
    return render(request, "review/components.html", context)


def run_view(request: HttpRequest, project_id: str) -> HttpResponse:
    """Step 4 on the screen: the list of checks and how far the run is."""
    folder_path = project_path(project_id)
    context = screen(folder_path, request)
    todo = [c for c in workflow.active_criteria() if c["checked"] != "manual"]
    todo.sort(key=lambda c: c["check"] in checks.ONLINE)  # the order the run uses: offline first, then the lookups
    results = context["automated"]["results"]
    current = context["automated"].get("current", "")
    context["groups"] = [("Finished", [c for c in todo if c["id"] in results]),
                         ("Running", [c for c in todo if c["id"] == current and c["id"] not in results]),
                         ("Waiting", [c for c in todo if c["id"] not in results and c["id"] != current])]
    context["online"] = checks.ONLINE
    return render(request, "review/run.html", context)


def export_view(request: HttpRequest, project_id: str) -> HttpResponse:
    """Step 6 on the screen: the reports of every round, and the button for a new one."""
    folder_path = project_path(project_id)
    context = screen(folder_path, request)
    context["all_reports"] = [{"name": r.name, "version": project.report_version(r)}
                              for r in reversed(project.reports(folder_path))]
    context["unanswered"] = [c for c in workflow.active_criteria() if c["checked"] != "automated"
                             and not workflow.outcome(c, context["data"])["manual_done"]]  # optional tasks never count
    context["no_plagiarism_report"] = any(not workflow.applies(c, context["data"]) for c in workflow.active_criteria())
    return render(request, "review/export.html", context)


def proof_view(request: HttpRequest, project_id: str) -> HttpResponse:
    """Step 7: the typesetter's proof against the Word file(s) of the version, for the editors and the typesetter."""
    folder_path = project_path(project_id)
    context = screen(folder_path, request)
    number = context["number"]
    form = ProofForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and context["step"] >= 6 and form.is_valid():
        upload = form.cleaned_data["proof"]
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / Path(upload.name).name
            with source.open("wb") as handle:
                for chunk in upload.chunks():
                    handle.write(chunk)
            project.add_proof(folder_path, number, source)
        workflow.check_proof(folder_path, number, projects_dir() / "dois.json", datetime.now())
        project.save_metadata(folder_path, project.metadata(folder_path), datetime.now())
        return redirect(f"/p/{project_id}/proof/")
    data = context["data"]["proof"]
    groups: dict[str, list] = {}
    for finding in data.get("findings", []):
        dismissed = workflow.is_dismissed(finding, data)
        groups.setdefault(finding["group"], []).append(dict(finding, dismissed=dismissed, reason=reason(finding, data) if dismissed else "",
                                                             by_app=dismissed and finding["key"] not in data["dismissed"]))
    context.update({"form": form, "proof": data, "groups": groups, "proofs": [p.name for p in reversed(project.proofs(folder_path, number))],
                    "live": sum(not f["dismissed"] for items in groups.values() for f in items),
                    "signature": load_review()["journal"]["signature"]})
    return render(request, "review/proof.html", context)


@require_POST
def proof_save(request: HttpRequest, project_id: str) -> JsonResponse:
    """Autosave on the proof page: which findings are not a problem, and which the app's marks were restored."""
    folder_path = project_path(project_id)
    number = len(project.rounds(folder_path))
    try:
        incoming = json.loads(request.body)
    except ValueError:
        return JsonResponse({"saved": False}, status=400)
    with workflow.LOCK:
        data = workflow.load_round(folder_path, number)
        data["proof"]["dismissed"] = {key: {"reason": ""} for key in incoming.get("dismissed", []) if isinstance(key, str)}
        data["proof"]["kept"] = [key for key in incoming.get("kept", []) if isinstance(key, str)]
        workflow.save_round(folder_path, number, data, datetime.now())
    project.save_metadata(folder_path, project.metadata(folder_path), datetime.now())
    return JsonResponse({"saved": True, "when": datetime.now().isoformat(timespec="minutes")})


@require_POST
def proof_report(request: HttpRequest, project_id: str) -> HttpResponse:
    """The proof with every finding that is still a problem as a comment at its place, saved in reports/."""
    folder_path = project_path(project_id)
    number = len(project.rounds(folder_path))
    data, metadata, now = workflow.load_round(folder_path, number)["proof"], project.metadata(folder_path), datetime.now()
    if not project.rounds(folder_path)[-1].proof or not data.get("checked") or data.get("failed"):
        return redirect(f"/p/{project_id}/proof/")
    live = [f for f in data.get("findings", []) if not workflow.is_dismissed(f, data)]
    author = metadata["reviewer"] or load_review()["journal"]["signature"]
    unplaced = "".join(f"\n• {f['text']}" for f in live if not f["boxes"])
    summary = (f"Proof checked against the Word file(s) of version {number} by {author}, {now.day} {now:%B %Y}: "
               f"{len(live)} point{'s' if len(live) != 1 else ''}, each highlighted where it is." + unplaced)
    name = report.file_name(load_review()["journal"]["short_name"], metadata["authors"], number, now)[:-5] + " - proof.pdf"
    target = folder_path / "reports" / name
    proof.annotate(project.rounds(folder_path)[number - 1].proof, live, author, summary, target)
    with workflow.LOCK:
        data = workflow.load_round(folder_path, number)
        data["proof"]["commented"] = True
        workflow.save_round(folder_path, number, data, now)
    project.record_fingerprint(folder_path, target)
    project.save_metadata(folder_path, metadata, now)
    return redirect(f"/p/{project_id}/proof/?report={name}")


@require_POST
def complete(request: HttpRequest, project_id: str) -> HttpResponse:
    """Mark every manual check that has no answer yet as 'All in order' (the page asks first)."""
    folder_path = project_path(project_id)
    number = len(project.rounds(folder_path))
    with workflow.LOCK:
        data = workflow.load_round(folder_path, number)
        for criterion in workflow.active_criteria():
            if criterion["checked"] != "automated" and not workflow.outcome(criterion, data)["manual_done"]:
                data["manual"][criterion["id"]] = {"outcome": "ok", "points": []}
        workflow.save_round(folder_path, number, data, datetime.now())
    return redirect(f"/p/{project_id}/export/")


@require_POST
def run_checks(request: HttpRequest, project_id: str) -> HttpResponse:
    folder_path = project_path(project_id)
    number = len(project.rounds(folder_path))
    if not workflow.load_components(folder_path, number).get("confirmed"):
        return redirect(f"/p/{project_id}/components/")
    workflow.start_checks(folder_path, number, datetime.now())
    project.save_metadata(folder_path, project.metadata(folder_path), datetime.now())
    return redirect(f"/p/{project_id}/run/")


def progress(request: HttpRequest, project_id: str) -> JsonResponse:
    """Polled every second while the checks run: which criteria have a result, and whether it is finished."""
    folder_path = project_path(project_id)
    number = len(project.rounds(folder_path))
    data = workflow.load_round(folder_path, number)
    total = len([c for c in workflow.active_criteria() if c["checked"] != "manual"])
    return JsonResponse({"done": len(data["automated"]["results"]), "total": total,
                         "finished": bool(data["automated"]["finished"]), "current": data["automated"].get("current", ""),
                         "results": list(data["automated"]["results"]), "progress": data["automated"].get("progress", {}),
                         "running": workflow.is_running(folder_path, number)})


@require_POST
def save(request: HttpRequest, project_id: str) -> JsonResponse:
    """Autosave and Ctrl+S: the manual outcomes and points, the dismissals, and the verdicts on last round's points."""
    folder_path = project_path(project_id)
    number = len(project.rounds(folder_path))
    try:
        incoming = json.loads(request.body)
    except ValueError:
        return JsonResponse({"saved": False}, status=400)
    with workflow.LOCK:
        data = workflow.load_round(folder_path, number)
        now = datetime.now().isoformat(timespec="minutes")
        data["manual"] = {cid: {"outcome": e.get("outcome", ""), "points": [p.strip() for p in e.get("points", []) if p.strip()]}
                          for cid, e in incoming.get("manual", {}).items()}
        old = data["dismissed"]
        data["dismissed"] = {key: {"reason": e.get("reason", ""), "when": old.get(key, {}).get("when", now)}
                             for key, e in incoming.get("dismissed", {}).items()}
        data["previous"] = {key: v for key, v in incoming.get("previous", {}).items() if v in ("resolved", "open")}
        data["kept"] = [key for key in incoming.get("kept", []) if isinstance(key, str)]
        data["seen"] = {cid: [key for key in keys if isinstance(key, str)] for cid, keys in incoming.get("seen", {}).items()
                        if isinstance(keys, list)}
        workflow.save_round(folder_path, number, data, datetime.now())
    project.save_metadata(folder_path, project.metadata(folder_path), datetime.now())
    step, label = workflow.status(folder_path)
    return JsonResponse({"saved": True, "when": now, "step": step, "label": label,
                         "areas": [{"name": a["name"], "points": a["points"], "reminders": a["reminders"],
                                    "done": a["done"], "started": a["started"],
                                    "criteria": [{"id": c["criterion"]["id"], "done": c["done"], "automated_done": c["automated_done"],
                                                  "manual_done": c["manual_done"],
                                                  "points": len(c["points"])} for c in a["criteria"]]}
                                   for a in workflow.areas(data)]})


@require_POST
def make_report(request: HttpRequest, project_id: str) -> HttpResponse:
    folder_path = project_path(project_id)
    number = len(project.rounds(folder_path))
    target = report.write(folder_path, number, project.metadata(folder_path), datetime.now())
    project.record_fingerprint(folder_path, target)
    project.save_metadata(folder_path, project.metadata(folder_path), datetime.now())
    return redirect(f"/p/{project_id}/export/?report={target.name}")


@require_POST
def open_file(request: HttpRequest, project_id: str) -> HttpResponse:
    """'Open' and 'Open folder': hand a file of the manuscript, or its folder, to the computer's own programs."""
    folder_path = project_path(project_id)
    name = request.POST.get("name", "")
    target = folder_path
    if name:
        parts = name.replace("\\", "/").split("/")
        if len(parts) != 2 or parts[0] not in ("materials", "reports", "about") or ".." in name:
            raise Http404("No such file")
        target = folder_path / parts[0] / parts[1]
        if not target.exists():
            raise Http404("No such file")
    if request.POST.get("what") == "folder" and target.is_file():
        target = target.parent
    if sys.platform == "win32":
        os.startfile(target)  # noqa: S606 - this is what the button is for, on the person's own computer
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(target)])
    if request.headers.get("X-Requested-With") == "fetch":  # the page stays exactly where it was
        return HttpResponse(status=204)
    return redirect(request.POST.get("back") or f"/p/{project_id}/")


def media(request: HttpRequest, project_id: str, name: str) -> HttpResponse:
    """A picture out of the manuscript, for looking at the figures one by one."""
    folder_path = project_path(project_id)
    round_ = project.rounds(folder_path)[-1]
    with zipfile.ZipFile(round_.manuscript) as archive:
        member = f"word/media/{name}"
        if member not in archive.namelist() or "/" in name:
            raise Http404("No such picture")
        data = archive.read(member)
    kind = name.rsplit(".", 1)[-1].lower()
    types = {"png": "image/png", "jpeg": "image/jpeg", "jpg": "image/jpeg", "gif": "image/gif", "svg": "image/svg+xml",
             "bmp": "image/bmp", "tif": "image/tiff", "tiff": "image/tiff", "emf": "image/emf", "wmf": "image/wmf"}
    return HttpResponse(data, content_type=types.get(kind, "application/octet-stream"))


def details(request: HttpRequest, project_id: str) -> HttpResponse:
    folder_path = project_path(project_id)
    journal = load_review()["journal"]
    saved = project.metadata(folder_path)
    form = MetadataForm(journal["article_types"], journal["signature"], request.POST or None, initial=saved)
    if request.method == "POST" and form.is_valid():
        project.save_metadata(folder_path, form.as_metadata(), datetime.now())
        return redirect(f"/p/{project_id}/" if request.POST.get("then") == "next" else f"/p/{project_id}/details/?saved=1")
    source = found_in(folder_path)
    title, authors = manuscript.guess_title_and_authors(source) if source else ("", "")
    authors = manuscript.cited_as(authors)  # offered as APA cites them: "Doe et al."
    context = screen(folder_path, request)
    context.update({"form": form, "unsaved": project.is_unsaved(folder_path), "source": source.name if source else "",
                    "found": {"title": title, "authors": authors}, "saved": request.GET.get("saved", "")})
    return render(request, "review/details.html", context)


@require_POST
def discard(request: HttpRequest, project_id: str) -> HttpResponse:
    """Cancel on the details page right after an import: remove the project and go back to the start."""
    folder_path = project_path(project_id)
    if not project.is_unsaved(folder_path):
        raise Http404("Only a manuscript whose details were never saved can be discarded")
    project.discard(folder_path)
    return redirect("/")


@require_POST
def restore(request: HttpRequest, project_id: str) -> HttpResponse:
    folder_path = project_path(project_id)
    name = request.POST.get("name", "")
    if name not in project.changed_files(folder_path):
        raise Http404("Nothing to restore")
    project.restore_backup(folder_path, name)
    return redirect(f"/p/{project_id}/")


def about_checks(request: HttpRequest) -> HttpResponse:
    data = criteria.load(settings.BASE_DIR / "criteria.toml")
    for c in data["criterion"]:
        c["checked_label"] = criteria.LABELS[c["checked"]]
    return render(request, "review/about.html", {"header": data["criteria"], "areas": criteria.by_area(data["criterion"])})


def about_app(request: HttpRequest) -> HttpResponse:
    return render(request, "review/about_app.html")


def favicon(request: HttpRequest, name: str) -> FileResponse:
    """brand/favicon.svg for browsers that show it, brand/favicon.ico for the rest."""
    kind = "image/svg+xml" if name.endswith(".svg") else "image/x-icon"
    return FileResponse((settings.BASE_DIR / "brand" / name).open("rb"), content_type=kind)


def project_path(project_id: str) -> Path:
    """The folder of a project, or 404 when the id is not one of ours or the folder is gone."""
    folder_path = projects_dir() / project_id
    if not project.ID_PATTERN.match(project_id) or not folder_path.is_dir():
        raise Http404("No such project")
    return folder_path


def found_in(folder_path: Path) -> Path | None:
    """The file the title and authors are read from: the latest title page, else the latest manuscript.

    None when that file is gone or is no longer a Word file (the manuscript page then offers to restore it).
    """
    all_rounds = project.rounds(folder_path)
    if not all_rounds:
        return None
    source = all_rounds[-1].title_page or all_rounds[-1].manuscript
    return source if source.is_file() and manuscript.is_docx(source) else None


def save_uploads(form: ImportForm, folder: Path) -> list[Path | None] | None:
    """Write the uploaded files to a folder under the names they came with, and return their paths
    (manuscript, title page, supplementary materials, Turnitin report), or None when a .docx box holds no Word file.
    The form already checked that the Turnitin report is a PDF."""
    paths = []
    for field in ("manuscript", "title_page", "supplementary", "turnitin"):
        upload = form.cleaned_data[field]
        if not upload:
            paths.append(None)
            continue
        target = folder / field / Path(upload.name).name
        target.parent.mkdir()
        with target.open("wb") as handle:
            for chunk in upload.chunks():
                handle.write(chunk)
        if field != "turnitin" and not manuscript.is_docx(target):
            return None
        paths.append(target)
    return paths
