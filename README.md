# EJDH Review App

A small app that editorial assistants of the European Journal of Digital Health run on their own
computer for the last check of an accepted manuscript before typesetting. It runs fixed, documented
checks, leaves room for what only a person can judge, and writes one clear report for the authors,
version after version until the manuscript is ready.

Everything happens on your computer. The app never uploads the manuscript anywhere; only web addresses,
DOIs, references and ORCID iDs are looked up online, to check that they exist and work. No generative
AI is used. The plagiarism check is the one step outside the app: you run Turnitin yourself, with storing
turned off, and import its report.

## Getting started

You need Python 3.12 or newer. Nothing else is installed on your computer: the app keeps its own
packages in a `.venv` folder inside the app folder.

1. Install Python from <https://www.python.org/downloads/> if you don't have it. On Windows, tick
   "Add python.exe to PATH" in the installer.
2. Get the app: on GitHub, choose Code → Download ZIP and unpack it, or clone the repository with Git.
   Put the folder somewhere that OneDrive or similar services do **not** synchronise to the cloud.
3. Double-click the start file for your system:
   `start_EJDH-Review_Windows.bat`, `start_EJDH-Review_Mac.command` or `start_EJDH-Review_Linux.sh`.
   The first time, it installs the packages (a minute or so) and creates a `projects/` folder.
   Then it opens the app in your browser, at `http://127.0.0.1:8765/`. Closing the terminal window stops it.

On a Mac, a downloaded script may be refused the first time ("unidentified developer"): right-click
the file and choose Open, or allow it under System Settings → Privacy & Security.

## How it works

One review takes about 15 minutes, 30 at most. It has seven steps, and the app shows which one you are at:

1. **Import** the manuscript (.docx), optionally with a separate title page, the supplementary
   materials (of those, only the labels are read, to see that they match the manuscript) and Turnitin's
   plagiarism report (.pdf). If the authors sent another format, open it in Word or LibreOffice, choose
   Save as → .docx, and import that.
2. **Details**: the title (for the report) and, for your own reference, the authors as APA cites them
   ("Doe et al.", also in the report's file name) and the submission number.
3. **Components**: the app finds the title, abstract, keywords, main text, references, captions and
   statements; you confirm the overview, link by hand what it missed, and mark a part the manuscript
   lacks as missing, so the report asks the authors to add it.
4. **Automated checks**: fonts, statements, citations against the reference list, DOIs, links, figures
   and tables, revision leftovers, the passages Turnitin marked, and more. Links, references and ORCID
   iDs are looked up online, one at a time; the manuscript stays on your computer.
5. **Manual checks**: in the workspace, area by area, you dismiss what is not a problem, read what only
   a person can judge, and write points for the authors. Everything is saved as you type.
6. **Report**: a Word file for the authors, with only what they need to know, saved in the manuscript's
   folder as `EJDH - Doe et al. - version 1 - <date and time>.docx`. Every reviewed version gets a report,
   also one that finds nothing; a version for the proof only gets none.
7. **Proof**: the typesetter's PDF against the Word file(s): missing or changed text, spaces, italic,
   bold and superscript, links, pictures and quote marks. The result is a copy of the proof with every
   point as a comment at its place, for the typesetter (never for the authors).

Every revised version the authors send is checked again as a new **version** of the same manuscript:
the points of the previous check are marked resolved or still open, and the report says so. A final
version only to hold against the proof can skip the review ("for the proof only").

Each manuscript has its own folder in `projects/`: `materials/` (the files as received), `about/`
(details, what was found, your input, backups) and `reports/`. The app keeps a backup of every imported
file and tells you when a file was changed outside the app.

**About the checks** in the app lists every criterion, where it comes from, and whether the app or a
person checks it. The same list is in [docs/criteria.md](docs/criteria.md); both come from `criteria.toml`.

## Settings

`review.toml` holds the journal's name, website and signature, the article types, where the projects
folder is, up to how many words a Turnitin match counts as "not a problem", the pauses between online
lookups, and the texts of the report. `brand/brand.toml` holds the
two colours. Both can be edited with any text editor.

## Updates and versions

The start script checks GitHub for a newer version and asks before updating; `projects/` is never
touched. Every package in `requirements.txt` may only move to a newer patch version (`~=X.Y.0`), or is
pinned exactly.

## More

- [docs/user-guide.md](docs/user-guide.md): the app step by step, for editorial assistants.
- [docs/decisions.md](docs/decisions.md): why the app works the way it does.
- Tests: `python manage.py test` (they also run on GitHub for every change).
- Licence: GPL-3.0.
