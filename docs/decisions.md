# Decisions

Why the app works the way it does: what we chose, why, and what we turned down. Smaller choices are
explained where they are made, in a comment.

## Shape

- **One computer, one person.** The app runs on the editorial assistant's own laptop and listens
  only on `127.0.0.1`. The app never sends the manuscript anywhere; the plagiarism check is the one step
  outside the app (see Checks). Turned down: a server for the whole team, which would mean accounts,
  hosting and uploading confidential manuscripts.
- **Django, stripped down.** Templates, forms, CSRF protection and management commands; no database,
  admin or accounts. Django brings the security a web app needs, already built. Turned down: a single
  HTML file (it cannot save anything without a server) and Flask (the same things assembled by hand).
- **No database: readable files.** What the app writes is JSON in the project folder; what people
  write is TOML (`review.toml`, `criteria.toml`, `brand/brand.toml`). A project can be copied, backed
  up or opened without the app. Turned down: SQLite, which is one opaque file with migrations, for a
  journal that handles dozens of manuscripts, not thousands.
- **One flat package.** `review/` holds a module per concern (projects, manuscript, criteria, views),
  like kb-builder. Turned down: separate top-level packages, more layers than the code needs.
- **Status is worked out, never saved.** The step a round has reached follows from what is in the
  project folder, so it can never be wrong. One flag is saved with it: that the proof with comments was
  made for the proof now in the folder (step 7).
- **Nothing in this repository refers to future plans.** Ideas live in the project's context, not in
  the code or the docs.

## Screens

- **Every field says how to fill it.** An example in the box and a short note in italics under the
  label, so nobody has to guess the format (for instance how to separate the authors).
- **What the app read from a file is offered, never filled in silently.** It appears next to the
  fields under "Found in the file", with an arrow that copies it into a field; replacing text that is
  already there asks first. Turned down: filling the fields in advance, which hid a wrong guess such as
  "ABSTRACT" as the authors.
- **Report or own reference.** The details form keeps what the authors will see on the report apart
  from what only helps the editorial assistant find a review back.
- **The authors as APA cites them** ("Doe", "Doe & Smith", "Doe et al."), as on the journal platform, so
  every reviewer notes them the same way. The app offers that form from the title page. They go in the
  overview and in the report's file name: `EJDH - Doe et al. - version 1 - 2026-12-04 10.36.docx` (the
  journal's short name, the authors when noted, the version, the time of export; characters Windows does
  not allow are left out). Reports named `report-v1-….docx` before 1.1.0 are still found, and not renamed.
  Turned down: the full list of names, which every reviewer wrote differently.
- **Nothing half-imported stays behind.** Cancel right after an import removes it; once the details are
  saved, nothing is ever removed by the app.
- **Words people use.** "Manuscripts", not "projects"; the folder on disk is still `projects/`.
- **Texts that depend on the journal come from `review.toml`,** such as the signature of the report,
  never from the code.

## Files

- **Word (.docx) only, plus Turnitin's report as PDF.** python-docx reads the manuscript, so no
  converter is needed on every laptop. The guidelines also allow OpenOffice and RTF; the editorial
  assistant converts those to .docx before importing (Save as in Word or LibreOffice). Turned down:
  converting inside the app, which needs LibreOffice installed on every computer.
- **One to four files per version.** The manuscript, and optionally a separate title page, the
  supplementary materials and the plagiarism report from Turnitin (`turnitin-vN.pdf`), because that is
  how submissions arrive. Nothing is asked of the authors. The names the files came with are kept
  (`about/names.json`); those of the Word files stand at the top of the report, the Turnitin report's
  does not (it is not a file of the authors).
- **A version can be imported again, until its report is exported.** "Import this version again"
  replaces the files of the version, with their backups, fingerprints and names, and removes what was
  done for it (`components-vN.json`, `review-vN.json`); the details, earlier versions and the cache of
  lookups stay, and so does the number. It is how a forgotten Turnitin report gets in. It asks first, in
  a large warning, and needs a ticked box: one click less than the usual "Click again", because a
  checkbox reads the warning back. Once a report of the version was exported, the version is closed and
  the new files are the next version. A file open in another program (Word on Windows locks it) is
  named, and nothing changes.
- **The app never writes into an existing file.** Every report is a new file, and the manuscript is
  only read, so a file open in Word cannot make the app crash. The app keeps a backup and a fingerprint
  of every imported file, and says when one was changed outside the app, never silently overwriting it.
- **Project IDs are the date plus four random characters** (`project-20261023-k7q2`), so they never
  clash, even across laptops. The submission number lives in the metadata.

## Dependencies

Each package is pinned in `requirements.txt` to patch updates only (`~=X.Y.0`; a package with dated
versions exactly), with the packages it pulls in. A minor or major upgrade is a deliberate change with a
line here.

- **Django 5.2 (LTS):** long-term support, so patch updates for years.
- **python-docx:** reads the manuscript and writes the report, so one package does
  both jobs. It brings lxml, which the app also uses to read the parts of a Word file python-docx does
  not expose (footnotes, text boxes, tracked changes). Turned down: reading the .docx zip by hand
  (a hand-rolled standard format) and heavier document libraries.
- **pdfminer.six:** reads Turnitin's report, which is a picture of the manuscript rather than data: it
  says where every character and every coloured rectangle sits, so the app can tell which words are
  highlighted in which colour. It brings charset-normalizer and cryptography (with cffi and pycparser).
  Turned down: pypdf (it gives whole lines of text, not where each word sits, so highlights cannot be
  matched to words) and pdfplumber (pdfminer.six plus Pillow and pypdfium2, for nothing the app needs).
- Everything else (TOML, JSON, hashing, the set-up script) is Python's standard library.
- **0.1.1, October 2026:** lxml 5.3 → 6.1 (and asgiref, sqlparse, typing_extensions to their current minor
  versions), because lxml 5.3 has no ready-made installer for Python 3.14, so pip tried to compile it on
  Windows and failed. Every pinned package must have installers for Python 3.12 to 3.14 on all three systems.
- **1.0.0, December 2026:** pdfminer.six and the packages it pulls in, for the plagiarism check.
- **pypdf (1.6.0):** writes the app's comments into a copy of the typesetter's proof, as highlights a PDF
  reader shows and the typesetter can answer. Pure Python and nothing else to install. pdfminer.six still
  reads the proof, because it says where each character sits and in which font. Turned down: writing the
  PDF update by hand (a standard format to hand-roll) and PyMuPDF (a large compiled package with a
  copyleft licence).

## Start files

- **Double-click start files** for Windows, macOS and Linux, which find Python and run
  `scripts/start.py` (standard library only). The Mac and Linux files are committed as executable
  (`git update-index --chmod=+x`), `.gitattributes` keeps their line endings, and a test fails when
  either is lost.

## Checks

- **Criteria are data.** `criteria.toml` feeds the app and is the public documentation. Each criterion
  says where it comes from (G: the submission guidelines; X: added by the editorial team), how it is
  checked, by whom, and why. `docs/criteria.md` is generated from it, and a test fails when it is stale.
- **Automated only where it misses fewer than 1 in 1000 problems:** where Word records the thing
  exactly (fonts, borders, tracked changes, highlighting) or the text is fixed (a DOI, "[Figure 1 here]"),
  proven with test files for every variant. Anything people write freely (names, statements, citations)
  is also checked by a person, with the app turning it into a short list.
- **Every example and test file is invented.** Submissions are confidential, so no name, title,
  reference, DOI or sentence in the code, the criteria or the tests comes from a real manuscript; a real
  case is rewritten with invented names before it goes in (in 1.1.1 every earlier trace was replaced).
  Test DOIs use the test prefixes 10.1234 and 10.5555.
- **No generative AI and no language model.** The report can say so, and nothing needs to be installed
  on every laptop. To be looked at again after the first manuscripts.
- **Only public pieces go online**, one request at a time with pauses, identifying the app and the
  journal, never asking twice: links, DOIs (doi.org), references (Crossref), ORCID iDs.
- **Plagiarism: Turnitin outside the app, its report read inside.** A plagiarism checker needs the
  whole manuscript, so the editorial assistant uploads it to Turnitin (Tilburg University's licence)
  with fixed settings: compare against all source types; leave out the bibliography and quoted text;
  keep cited text and small matches; do not store the manuscript. The report's "About this check" tells
  the authors it was not stored. Turnitin has no API for us, so its PDF is imported with the version and
  the app reads it (`review/turnitin.py`); a PDF it does not recognise is said, never passed silently.
  Turned down: typing the numbers in by hand (slow, error-prone, and a percentage tells the authors
  nothing to do) and saving Turnitin's web page (a format that changes without notice).
- **Every match in one list, in the order of the manuscript** (X02): its sentence from the Word file
  with the matched words marked, the section, the kind of match, the sources and the number of words.
  Matches of 15 words or fewer (`review.toml`) and passages that are quoted and cited are marked "not a
  problem" by the app, visibly, and the reviewer can restore any of them; a restore is remembered after
  Run again and in the next version. What stays becomes a point worded for its kind of match. The
  reviewer's part is one question: did you go through the whole list, also the matches the app marked?
  Turned down: a threshold that hides short matches (the reviewer must see everything), a similarity
  percentage and attaching Turnitin's report (neither tells the authors what to change).
- **Without a Turnitin report the plagiarism check does not apply to that version:** it holds nothing
  back, has no task for the reviewer, and the report says nothing about plagiarism. One gold line on its
  slide and on the Reports screen says so.
- **Not copy-editing.** Language findings are general remarks, never a list of errors with locations.
- **One module goes online.** Only `review/lookup.py` makes network connections, and a test fails when
  any other module imports `urllib`. That is how the promise in the report's intro is kept. Answers are
  cached per manuscript (`about/lookups.json`), "429 Too Many Requests" is honoured, and after three
  tries a lookup gives up with "could not check" rather than hammering the service.
- **A check that crashes becomes a note, never a silent pass.** The reviewer reads "this check could not
  run" and checks by hand.
- **Findings are small and separate**, one per problem, so the reviewer can dismiss exactly the one that
  is not a problem. The report groups more than three findings of one criterion into one point with a
  list, so the authors get a readable page.

## Components

- **Three steps to find them:** Word's own heading styles; then lines that look like a heading (short,
  bold or capitals, not ending in a full stop), with their level taken from how strong the look is, so
  the same look always means the same level; then the reviewer links by hand. Most manuscripts arrive
  without Word heading styles, so the second step does most of the work, and the reviewer confirms the
  overview once per round (seconds, and G32 asks for it anyway).
- **Statements can live on the title page or at the end of the manuscript**; both are searched.

## Workspace and report

- **Status is still worked out from the folder:** components confirmed (`components-vN.json`), checks
  run (`review-vN.json` finished), manual tasks done (every manual criterion that applies has an
  outcome), report exported (a file in `reports/` for the round). Nothing is stored twice.
- **The Overview lists the earliest step first** (1.4.0), then the most recently updated: what still
  needs work is on top, and a review with its report exported sinks to the bottom. Saving input, linking
  the components, starting the checks and writing a report all count as an update. The unused
  `project.sort_key` and its two tests went: the app never called it, and it knew only steps 1 and 2;
  a view test checks the order the Overview really shows.
- **The checks run in a background thread** of the one server process, saving each result as it is
  ready, while the page asks every second how far it is. Closing the browser loses nothing. Turned down:
  a task queue (a package and a second process on every laptop).
- **Everything the reviewer types is saved a moment after every change**, and Ctrl+S saves at once;
  undo and redo work on the lists and choices, and the browser's own undo works inside a text box.
- **A ✓ means you are done with a check** (1.5.0), not that the app found nothing: you answered it, or,
  when there is nothing to answer, you moved on from it (Next, Previous, a circle, the arrow keys, the
  tree). The round remembers per check which findings were there then (`seen`), so after relinking and
  running again only a check with a new finding needs you again; the page opens at the first check you
  are not done with. It is only for finding your way: the status and the report still go by the answers
  alone. A review from before 1.5.0 has no such record: its automated checks get their ✓ once you go past
  them. Turned down: a Done button per check (one more click, every time).
- **Step 7 holds the typesetter's proof against the Word file(s)** (1.6.0), for the editors and the
  typesetter, never the authors. Both files become characters with their italic, bold and superscript;
  the words are lined up first, each file split at its own spaces and line ends, then every stretch that
  differs is compared without spaces, so a line break, a hyphen the typesetter added at a line end, or a
  ligature is never a finding, while a space inside a word is. Quote marks, dashes and capitals count as
  the same for lining up (house style), but every quotation must open and close with the same kind, a
  minus sign must stay one, and capitals that differ in the text are reported. Headings and the title
  page are the journal's design, so their styles are not compared. A finding says what to do ("Insert",
  "Close up", "Set in italic") in the characters of the Word file, so the typesetter can copy them; its
  key is its whole text, numbers included, plus which time that text occurs, as a "120" printed for "210"
  is exactly the slip to catch. Expected on the title page: ORCID iDs and affiliation numbers set another
  way, and the corresponding author's block when its e-mail address is elsewhere on the proof; a name
  spelled differently is still a finding. The proof itself is checked too, as the typesetter copies what
  Word has: a link that ends in a bracket or full stop, an empty page, a line ending in the hyphen of
  "pre- and", running heads without a word of the title page, and the proof's DOI (a year more than one
  from the journal's details, or one Crossref already knows as another article's; the DOI is the only thing
  step 7 looks up online, through review.lookup). Every rule that marks a difference "not a problem" is as
  narrow as a real slip allows: a heading the proof leaves out, swapped affiliation numbers, punctuation
  after a label and a word set in italic inside a caption stay points, and a test says so. The proof is
  read as a reader takes it: two columns column by column, a table row by row with a wrapped cell's lines
  together (pdfminer's own order can take the top of one column, or a table's columns, first), and a
  comment is placed back in the page's own space, so it stands on its text on a landscape page too. "Proof checked" is a flag set when the proof
  with comments is made and cleared when a corrected proof comes in, not file times (which a synced or
  FAT-formatted disk rounds). Turned down for now: placing footnotes on their page.
  Expected differences (the journal's details on the first page, template labels, moved captions) are
  marked "not a problem" by the app, visibly and restorably, never hidden. The DOIs on the first page go
  in `projects/dois.json` with the project, so a DOI on two manuscripts' proofs is found. The result is
  the proof with comments at their places. Turned down: a report in Word (the typesetter works in the
  PDF), a fixed DOI pattern (not known yet), and a separate section beside the steps (a seventh step
  keeps one order: review, report, proof).
- **A version can be for the proof only** (1.6.0): the final Word file after the review, to hold
  against the proof. Its checks still run, so step 5 can show what became of the previous version's
  points, but there are no manual checks and no report ("Review skipped"); step 7 follows. After step 6
  a new version or step 7 are both open, in any order.
- **The report contains only what the authors need to know:** per area the points to address and the
  reminders, one line for all other areas, and language as general remarks. A dismissed finding is not
  in the report at all: it was not a problem, so the authors have nothing to do with it. Version 2 opens
  with the verdict on the points of version 1, where an automated finding that is found again counts as
  still open.
- **The report links to the published criteria only when `review.toml` says so** (`link_to_criteria`),
  so the line can stay off while the repository is not public.
- **Reports open through the computer's own programs** ("Open now", "Open file location"), because
  the app runs on that computer; the browser cannot open a local file itself.
- **The layout** (divider, hidden side) is a preference and lives in the browser, not in the project.

## The screens, after the first real use

- **One screen, three parts that never move.** The header of a step and its buttons (Save, Cancel,
  Confirm, Generate) stay in view; only the middle scrolls, with a shadow at the edge that has more.
  A save is shown as a short "Saving…" and then a filled dot, deliberately slow enough to be seen.
- **The progress panel shows what the workspace shows:** the gold dot and pill are the step on the
  screen now, not the next step in line; a half dot is a step that was started but not finished.
- **Components as a tree and labelled spaces.** The headings of the manuscript as a folded table of
  contents on the left, the components as empty spaces on the right, Autofill to place the app's own
  assignment heading by heading, and drag and drop to correct it; subheadings travel with their heading
  and the document order is kept. "Add from document" shows every paragraph of the manuscript, numbered,
  and lets the reviewer pick the one a component starts at, or a whole stretch at once (click the first,
  Shift-click the last). Turned down: asking for Word's line numbers (they count lines, not paragraphs,
  and change with the view, so they cannot be matched to the file).
- **The app reads the shapes manuscripts really have** (1.2.0): a statement on one line ("Funding: …")
  is a component of its own, wherever it stands; a heading found by its look never outranks Word's own
  headings; a short answer such as "NA" or "None", or the note "* Corresponding author", is never a
  heading; the main text gets every remaining heading between the keywords and the references at the
  highest level found there, and text without a heading right after the keywords is main text too.
- **Step 3 says where the main text runs** (1.3.0): the checks read everything from the main text's
  first paragraph (or from right after the keywords) up to the references, listed or not, so a gap in the
  list changes nothing and gets no warning. A component linked between two parts of the main text gets a
  gold note, as that is often a wrong link; statements between the last part and the references, and
  captions, are usual and get none. The note never stops Confirm. The page works it out itself on every
  change, without asking the server.
- **Changing the components after the checks ran makes the results outdated,** and the app says so on
  the run, checks and report screens: the findings belong to the old components. Nothing is deleted:
  dismissals are kept by finding, and the points the reviewer wrote are kept by criterion, so running
  again only replaces the automated results. Turned down: deleting the round's input on relink.
- **One check per slide.** The workspace shows one criterion at a time, with its number ("Submission
  guideline #07"), who checks it, what the app found (purple) and the reviewer's part (orange-red),
  and the Checks tree on the left follows. Turned down: all criteria on one long page, which hid the
  structure below the fold.
- **Hard work is protected.** "All in order" on a criterion with points written asks first; removing
  a point with text asks first; Cancel after an import asks first.
- **The report looks like the app:** logo and title in the page header, the sender at the top, a
  summary table of the areas, Word's own heading styles (so the navigation pane and a PDF show them),
  the criterion as a small grey line under each heading, and the findings of one kind as one point
  with a list rather than the same sentence repeated. The file's author is the editorial team.
- **G32 and G07 are settled by the app's own steps** (components in step 3, the title in step 2), so
  they are no longer checks (G32 later came back to carry "missing in report" into the report, see below);
  the figure-and-caption counts moved to X07. **G28, the read-through, is the
  last check**, in its own area, so the review ends with reading the manuscript as a whole.
- **Every check shows its full result, folded,** under the possible problems: what the app saw, in the
  form that fits the check (a statement with its template roles marked, a table of ORCID iDs with the
  registered names, every link with its result). The possible problems come first; the full result is
  there for transparency.
- **The Interface menu** holds what is about the screen, not the review: size, which panels to show,
  and help with the browser's language check. A hidden panel leaves a slim coloured strip, so it can
  never be lost.
- **What this check is for.** At this stage three questions are asked: is everything there, is
  everything back (anonymisation restored, revision leftovers gone), and does it hold together
  (citations, numbering, links). The content was judged in peer review and the statements at
  submission; this check does not judge content and is not copy-editing.
- **A manual task is one concrete yes/no question,** and only where the app cannot be sure itself
  (affiliations complete, passages that may still hide a name, p-values in tables, links to data,
  figures, the final read-through). Everything else is automated, and the reviewer's part there is to
  dismiss what is not a problem.
- **"Version", not "round".** The app counts the versions the authors sent. The first report names no
  version ("Final check before typesetting"); from the second on it is "Final check of your revised
  version", with the points of the previous check marked resolved or still open.
- **The statements are checked for presence only** (G10–G14): their content was checked at
  submission. The full text is shown, and the names in the author contributions are matched to the
  author list.
- **The formatting checks stay** (fonts G02, Title Case G24, figure files G17): they are quick and
  automatic.
- **References: the automated checks, plus an optional look.** The reference list is shown as it looks
  in the Word file (italics and bold kept), and checking it against APA 7 by eye is optional.
- **The report is as clear as the app:** the verdict in a coloured box, an "At a glance" table in the
  app's colours, coloured area headings (real Word headings), tags per check, lists and tables for the
  points, and clickable links. "About this check" comes after the points, since the points are what
  the author(s) read first.
- **What you need for your check is under Your check, not folded away.** "Possible problems found by the
  app" holds the findings, grouped by kind under a heading with a count; "Full result" holds everything
  the app read, for transparency; "Your check" holds the material for the person's task (the table, the
  passages, the links to open, the figures) and, where it helps, what to look for and what was already
  checked. A check that gave a single line of result now shows what it read (every p-value, every
  citation and reference, every number with decimals, every typo with its passage).
- **The last check is a skim, not a deep read.** It says what to look for (stand-ins and placeholders
  anywhere, something missing or garbled, text that does not belong) and what the earlier checks
  already covered. The step-4 page explains the four parts of the review once.
- **Plain words for authors.** Link failures say what is wrong (the page or the DOI does not exist, the
  site's certificate is not valid), never an HTTP code or an error message. Typos are shown with their
  passage, so they can be found; British and American counts read "3x".
- **A DOI the reference does not give is a finding only when Crossref has the same title, first author
  and year,** so a similar title alone never adds a DOI.
- **Checks in order of subject, automated first.** Within an area, checks on one subject follow each
  other, the automated ones first and the ones with a task for you last; the areas follow the three
  questions (is it there, is it back, does it hold together).
- **No personal data in the app's own texts,** not even as an example (initials as "(JHB)").
- **From 1.0.0 the app is in use, so project folders of earlier versions open and look as before.**
  A check added later applies to the versions still to come, also in existing projects: a version whose
  checks ran before the plagiarism check existed keeps its status. File names and data use "v" for
  version only.
- **Missing or left empty are two different answers in step 3.** "Mark as missing in report" means the
  manuscript lacks the part: G32 carries it into the report as a point for the author(s), and a statement
  marked missing is not reported a second time by its own check. A component left empty means the app
  does not know where it is: the checks that read it skip it, and the report says nothing. This
  replaces the earlier choice that G32 needs no check of its own.
- **About the checks explains every rule.** Each automated criterion has a "method" list in
  `criteria.toml`: the exact rules, in plain words, including what capitals, spaces and word endings
  do. It folds out on the About page and is in `docs/criteria.md`, but never on the review screens.
- **Word pairs for British and American spelling are whole words with their usual endings,** so
  "laboratory" is never "labor"; pairs where one form is British for one meaning (practice/practise,
  licence/license, programme/program) and -ise/-ize are not counted.
- **Supplementary materials are matched, not read.** The app checks that every labelled item
  ("Table S1", "Appendix A") is referred to in the manuscript and that every such reference exists, from
  a fixed list of words, and the report says that the content was not checked. Turned down: reading the
  content, which is the authors' responsibility.
- **In-text citations are held to five APA 7 rules** (comma before the year, "et al." from three
  authors, "&" inside brackets and "and" outside, the name as in the reference list, no two brackets in a
  row), each its own group, and only for a citation that matches a reference. Reference titles in Title
  Case are flagged from three capitalised words of four letters or more.
- **Names and addresses are not the authors' wording.** The spelling check leaves out in-text citations
  and web addresses, and the check on terms leaves out web and e-mail addresses.
- **A link says where it leads.** A link whose text is itself an address but leads elsewhere is a
  finding, and so is an address with a tag an AI tool added (utm_source=chatgpt.com): the report asks to
  remove the tag and says nothing more.
- **The repository holds only what the app and its users need:** no WSGI file (the app runs with
  Django's own server on this computer only), no separate testing document (the tests themselves run on
  GitHub for every change).
