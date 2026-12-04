"""The only module that goes online. It looks up DOIs, references, ORCID iDs and web addresses; never the manuscript.

Politeness (docs/decisions.md): one request at a time, a pause between two requests to the same service
(review.toml, [lookups]), a User-Agent that says who is asking, waiting as asked on "429 Too Many
Requests" and giving up after three tries. Every answer is cached in the project (about/lookups.json),
so a second run or a later round does not ask again. A test can check that no other module imports
urllib: `grep -l urllib review/*.py review/checks/*.py` should list only this file.
"""

import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from django.conf import settings

DOI = re.compile(r"10\.\d{4,9}/[^\s\"<>]+")
REVIEW_ONLY = re.compile(r"view_only=|anonymous\.4open\.science|/anonymous/|blind", re.I)
LOGIN = re.compile(r"login|signin|sign-in|authenticate|sso", re.I)


class Lookup:
    """One instance per run of the checks; it holds the cache, the pacing and the budget of tries."""

    def __init__(self, cache_file: Path, pauses: dict, mailto: str = "", fetch=None):
        self.cache_file = cache_file
        self.cache = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file.exists() else {}
        self.pause_service = float(pauses.get("service_seconds", 1))
        self.pause_site = float(pauses.get("site_seconds", 2))
        self.timeout = float(pauses.get("timeout_seconds", 15))
        self.agent = f"EJDH-Review-App/{settings.APP_VERSION} ({settings.REPOSITORY_URL}"
        self.agent += f"; mailto:{mailto})" if mailto else ")"
        self.last: dict[str, float] = {}
        self.lock = threading.Lock()
        self.fetch = fetch or self.fetch_online

    # --- the questions the checks ask ------------------------------------------------------------

    def doi(self, doi: str) -> dict:
        """What Crossref knows about a DOI: {"status": "found"|"not found"|"could not check", title, authors, year, type}."""
        return self.cached(f"doi:{doi.lower()}", lambda: crossref_work(
            self.get(f"https://api.crossref.org/works/{urllib.parse.quote(doi, safe='')}", "api.crossref.org")))

    def reference(self, text: str) -> dict:
        """The best match on Crossref for a reference typed as text, with its title, authors, year and DOI."""
        query = urllib.parse.urlencode({"query.bibliographic": text[:300], "rows": "1"})
        return self.cached(f"ref:{text[:200].lower()}", lambda: crossref_search(
            self.get(f"https://api.crossref.org/works?{query}", "api.crossref.org")))

    def orcid(self, iid: str) -> dict:
        """Whether an ORCID iD exists on orcid.org, and the name recorded for it."""
        return self.cached(f"orcid:{iid}", lambda: orcid_record(
            self.get(f"https://pub.orcid.org/v3.0/{iid}/person", "pub.orcid.org", accept="application/json")))

    def link(self, url: str) -> dict:
        """Whether a web address works: {"status": "works"|"fails"|"login page"|"could not check", "code", "final"}."""
        match = DOI.search(url) if "doi.org/" in url else None
        if match:  # publishers block automated visits; the DOI registry says whether the DOI resolves
            return self.cached(f"link:{url}", lambda: handle_result(
                self.get(f"https://doi.org/api/handles/{urllib.parse.quote(match.group(0), safe='')}", "doi.org")))
        return self.cached(f"link:{url}", lambda: link_result(
            self.get(url, urllib.parse.urlsplit(url).netloc, site=True), url))

    # --- plumbing ----------------------------------------------------------------------------------

    def cached(self, key: str, ask) -> dict:
        if key in self.cache and self.cache[key].get("status") != "could not check":
            return self.cache[key]
        answer = ask()
        with self.lock:
            self.cache[key] = answer
            self.cache_file.parent.mkdir(parents=True, exist_ok=True)
            self.cache_file.write_text(json.dumps(self.cache, indent=1, ensure_ascii=False), encoding="utf-8")
        return answer

    def get(self, url: str, host: str, accept: str = "*/*", site: bool = False) -> dict:
        """One paced request, {"code": int, "body": str, "final": url}; three tries on 429, then "code": 0."""
        pause = self.pause_site if site else self.pause_service
        for attempt in range(3):
            with self.lock:
                wait = self.last.get(host, 0) + pause - time.monotonic()
                if wait > 0:
                    time.sleep(wait)
                self.last[host] = time.monotonic()
            answer = self.fetch(url, {"User-Agent": self.agent, "Accept": accept}, self.timeout)
            if answer["code"] != 429:
                return answer
            time.sleep(min(float(answer.get("retry_after") or (30 if attempt == 0 else 60)), 120))
        return {"code": 0, "body": "", "final": url, "error": "too many requests, three times"}

    @staticmethod
    def fetch_online(url: str, headers: dict, timeout: float) -> dict:
        request = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                body = response.read(200_000).decode("utf-8", errors="replace")
                return {"code": response.status, "body": body, "final": response.geturl()}
        except urllib.error.HTTPError as error:
            return {"code": error.code, "body": "", "final": url, "retry_after": error.headers.get("Retry-After")}
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
            return {"code": 0, "body": "", "final": url, "error": str(error)[:120]}


# --- turning answers into plain results ----------------------------------------------------------------

def crossref_work(answer: dict) -> dict:
    if answer["code"] == 404:
        return {"status": "not found"}
    if answer["code"] != 200:
        return {"status": "could not check", "code": answer["code"]}
    try:
        return describe(json.loads(answer["body"])["message"])
    except (ValueError, KeyError, TypeError):
        return {"status": "could not check", "code": answer["code"]}


def crossref_search(answer: dict) -> dict:
    if answer["code"] != 200:
        return {"status": "could not check", "code": answer["code"]}
    try:
        items = json.loads(answer["body"])["message"]["items"]
    except (ValueError, KeyError, TypeError):
        return {"status": "could not check", "code": answer["code"]}
    return describe(items[0]) if items else {"status": "not found"}


def describe(work: dict) -> dict:
    """The fields the checks compare: title, subtitle, first authors' surnames, year, DOI and type."""
    date = work.get("issued", {}).get("date-parts", [[None]])[0]
    return {"status": "found", "title": " ".join(work.get("title") or [""]).strip(),
            "subtitle": " ".join(work.get("subtitle") or [""]).strip(),
            "authors": [a.get("family") or a.get("name", "") for a in work.get("author", [])][:6],
            "year": date[0] if date else None, "doi": work.get("DOI", ""), "type": work.get("type", "")}


def orcid_record(answer: dict) -> dict:
    if answer["code"] == 404:
        return {"status": "not found"}
    if answer["code"] != 200:
        return {"status": "could not check", "code": answer["code"]}
    try:
        name = json.loads(answer["body"])["name"]
        given, family = name.get("given-names") or {}, name.get("family-name") or {}
        return {"status": "found", "name": f"{given.get('value', '')} {family.get('value', '')}".strip()}
    except (ValueError, KeyError, TypeError, AttributeError):
        return {"status": "found", "name": ""}


def handle_result(answer: dict) -> dict:
    """The DOI registry answers 200 for a DOI that exists and 404 for one that does not (responseCode 100)."""
    if answer["code"] == 404:
        return {"status": "fails", "code": 404, "doi": "does not exist"}
    if answer["code"] != 200:
        return {"status": "could not check", "code": answer["code"]}
    try:
        code = json.loads(answer["body"]).get("responseCode")
    except ValueError:
        return {"status": "could not check", "code": answer["code"]}
    return {"status": "works", "code": 200} if code == 1 else {"status": "fails", "code": 200, "doi": "does not exist"}


def link_result(answer: dict, requested: str) -> dict:
    code, final = answer["code"], answer.get("final", "")
    if code in (401, 403, 405, 429, 503):
        return {"status": "could not check", "code": code, "final": final}
    if code == 0 or code >= 400:
        return {"status": "fails", "code": code, "final": final, "error": answer.get("error", "")}
    if LOGIN.search(final) and not LOGIN.search(requested):
        return {"status": "login page", "code": code, "final": final}
    return {"status": "works", "code": code, "final": final}


def orcid_checksum_ok(iid: str) -> bool:
    """ISO 7064 MOD 11-2, the check digit at the end of every ORCID iD."""
    digits = iid.replace("-", "")
    total = 0
    for digit in digits[:-1]:
        total = (total + int(digit)) * 2
    check = (12 - total % 11) % 11
    return digits[-1] == ("X" if check == 10 else str(check))
