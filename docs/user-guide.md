# User guide

For the editorial assistants of EJDH. The app runs on your own computer and nothing you import leaves it.
The one step outside the app is the plagiarism check in Turnitin (see Import).

## Starting the app

Double-click the start file for your system in the app folder. A terminal window opens and shows what
it does, step by step: Python, updates, packages, the projects folder. It installs nothing outside the
app's own `.venv` folder. After ten seconds (Ctrl+C cancels) it opens the app in your browser at
`http://127.0.0.1:8765/`. Leave the terminal window open while you work; closing it stops the app.

The start page is the **Overview**: a button to start a new review, and the table of all manuscripts, the
earliest step first (a new import on top, an exported report at the bottom), then the most recently
updated. The logo and **Overview** always bring you back here. **About** has the full list of checks
(with, per check, a fold-out that explains how the app checks it, step by step) and information about the
app.

## The seven steps of a review

The status of every manuscript is one of seven steps, in four phases (Preparation, Review, Export,
Typesetting), shown in the **Progress** panel on the left of its page and in the overview. A blue dot is
a step that is done, a half dot one that was started; the gold dot is the step the workspace shows now,
and its gold button is the action. The **Files** panel opens the manuscript's folder or any file in Word;
the app keeps working while you look, and the screen stays exactly where it was. The left panel stays in
view on every screen of a manuscript, so the card at the top always shows the current title and authors.

### 1. Import

Choose **Start a new review** and pick the manuscript (.docx). If the title page came as a separate
file, add it in the second box. If there are supplementary materials, add them in the third box: the app
only checks that every item in them ("Table S1", "Appendix A") is referred to in the manuscript and that
every such reference exists, never their content, and the report says so. The app reads Word files only: if the authors sent another format, open
it in Word or LibreOffice, choose Save as → .docx, and import that.

The fourth box takes the **plagiarism report from Turnitin** (.pdf). Upload the manuscript to Turnitin
yourself, with the team's settings: compare against all source types; exclude bibliography on; exclude
quoted text on; exclude cited text off; exclude small matches off; and do not store the manuscript.
Download Turnitin's report as PDF and add it here. The app reads it on your computer; the report for the
author(s) then says that the manuscript was uploaded to Turnitin and not stored. Without a Turnitin
report, the plagiarism check (X02) does not apply to this version and the report says nothing about
plagiarism.

### 2. Details

Fill in the details. The fields are in two groups: **On the review report** (the title, and your name
if you like) and **For your own reference** (authors, submission number, article type), which help you
find the review back. Note the authors as APA cites them and as the journal platform shows them: "Doe",
"Doe & Smith" or "Doe et al."; they also go in the name of the report's file, for instance
`EJDH - Doe et al. - version 1 - 2026-12-04 10.36.docx`. Change them here at any time, also after an
export (the next report gets the new name). Under the title and the authors, a purple pill shows what the
app read at the top of the file, the authors already in that short form; **Insert** copies it into the
field, and you correct it there. The
header of a step and its buttons stay in view; only the middle scrolls. **Cancel** at this point discards the import and returns to the overview; your own copy of the
file is not touched.

### 3. Components

Choose **Verify and link**. The components are the parts the checks work on: abstract, keywords, main
text, references, figure and table captions, acknowledgements and the statements (author contributions,
AI use, conflict of interest, funding, ethical approval, data availability). On the left are the
headings of the manuscript as a folded table of contents; on the right the components as labelled
spaces. **Autofill** places the headings where the app thinks they belong; drag a heading to another
space to correct it (its subheadings come along, and the order of the document is kept). A space the app
could not fill gets **Add from document** or **Mark as missing in report**. In Add from document, click
the paragraph the component starts at, or click the first and Shift-click the last of a stretch, then
**Add**: every paragraph of the stretch is added. Three or more that follow each other, headings
included, show as the first, a line "(…)" that shows or hides the ones in between, and the last; they
move as one. A statement written on one line ("Funding: none.") is found and placed by the app itself,
like a heading. Under Main text, a grey line says which paragraphs the checks read as main text
(everything up to the references, listed or not), and a gold note marks any other component linked
between two parts of the main text: check that link, and leave it if the manuscript has it there; the
note does not stop Confirm.
The two ways of leaving a space without a heading differ:

- **Mark as missing in report**: the manuscript really lacks this part. The report asks the author(s) to
  add it (under G32, "Every component the manuscript needs is present"). Click again to undo.
- **Left empty**: the app does not know where the part is. The checks that read it skip it, and the
  report says nothing about it. Use this only when the part is there but cannot be linked.

Statements on a separate title page need no linking. Then **Confirm the components**.

If you change the components after the checks have run, the app marks the results as outdated and asks
you to run the checks again. Your dismissals and points are kept.

### 4. Automated checks

Choose **Run checks**. The screen shows the checks as Waiting, Running and Finished, in the order they
run (first everything that reads the file, then the online lookups), with a count for the lookups. The app checks the file against every automated criterion (see
**About the checks**) and shows its progress. Most checks take seconds; the online lookups take longest,
because links, references and ORCID iDs are looked up one at a time with a pause in between, so that
no service ever blocks the university's address. A manuscript with sixty references takes a minute or
two. The manuscript itself stays on your computer: only web addresses, DOIs, references and ORCID iDs
go online. The answers are kept in the manuscript's folder, so running again is quick.

If your computer is offline, the online checks say so; run the checks again once it is online.

The page also shows how the review goes from here: (1) the app runs the automated checks; (2) you go
through every check, one by one, looking at what the app found and doing your part where a check has
one; (3) the last check is a quick skim of the whole manuscript for what no rule can find; (4) you
export the report. When the run is done, **Go through the checks ›** is the next step (Run again stays
available next to it).

### 5. Go through the checks

From here on the left panel shows the **Checks**: the areas, each opening (▸) to its criteria, with a dot
per check (purple: the app, orange-red: you, split: both; filled once you are done with it; a number is
the points for the author(s)). The manuscript card and the progress panel fold to one line to make room;
the + button opens them again.

The workspace shows one check at a time: its number ("Submission guideline #07" or "Additional check
#01"), who checks it (auto, you), required or optional, a line that says whether anything is still needed
from you, a short description per role, then **Possible problems found by the app** (purple) and **Your
check** (orange-red). The row of circles at the top is every check: a number, or a ✓ once you are done
with it, red when there are points for the author(s), orange-red when your answer is still missing, gold
for the one on screen; click a circle, use Previous and Next (also at the bottom of each check), the
arrow keys, or the tree. You are done with a check once you answer it or, when there is nothing to
answer, once you move on from it (Next, Previous, a circle, the arrow keys or the tree; leaving the page
does not count). The app remembers that, also when you run the checks again, unless the run finds
something new there; the page opens at the first check you are not done with. The (i) opens the full
description of the check in a new tab, with the check highlighted.

- **Possible problems found by the app** lists its findings, grouped by kind under a heading with a
  count ("In-text citations that are not in the reference list", "References in the reference list that
  are not cited in the text"). Links that do not work are described in plain words (the page does not
  exist, the DOI does not exist, the site's security certificate is not valid), never as error codes. A
  finding that is not a problem (a highlighted callout, a heading the authors capitalise deliberately, a
  name with unusual spelling) gets **Not a problem**, with an optional reason. Dismissed findings fold
  away, can be restored, and are not in the report at all. **Full result of this check** folds out everything the
  app read: every p-value with where it stands, every in-text citation with the reference it matches
  and every reference with how often it is cited, every number with decimals, every heading with its
  Title Case form, every typo with its passage, and so on.
- **Your check** shows what you need for your part, not folded away: the table of authors and
  affiliations (G08), the passages where identities are usually hidden (X01), the tables and the p
  columns the app could and could not read (G20), the reference list as in Word (G21), the links to open
  yourself (X05: data, materials and preregistration links, and links the app could not check), the
  figures (X06), and for some checks a short list of what to **look for** and what was **already
  checked**. Then two choices: **All in order**, or **Points for the author(s)**, where every point
  is one line that goes into the report as you write it. Choosing "All in order" while points are
  written asks first; so does removing a point with text in it. The ⓘ reminds you to check your own
  text for spelling: your browser underlines mistakes in red, if its English (UK) spellcheck is on
  (see Interface → Language checker).
- For **figures** (X06), every picture is shown under Your check, in the order of the file. Click one
  to enlarge it; zoom with the buttons or the scroll wheel (towards the mouse), drag to move, and Esc or
  ✕ closes it.
- The **statements** (author contributions, AI use, conflict of interest, funding, ethical approval) are
  checked for presence only: their content was checked at submission. The full text is shown, with the
  template's roles marked and every name matched to the author list (blue: matched, orange: spelled
  differently, red: not an author).
- Under **References in APA 7** the reference list is shown as it looks in the Word file, italics and
  bold kept. Checking it against APA 7 by eye is optional.
- Every full result says which file it was read from (manuscript or title page).
- **Plagiarism** (X02) lists every passage Turnitin marked, in the order of the manuscript: the sentence
  from the Word file with the matched words marked, the section, the kind of match, the number of words.
  Matches of 15 words or fewer, and passages that are quoted and cited, are already marked "not a
  problem" by the app and shown struck through; **Restore** makes one a point again, and the app
  remembers that after Run again and in the next version. Go through the whole list, also the matches the
  app marked, and dismiss what is not a problem (a standard phrase, the authors' own preregistration).
  The full result has Turnitin's overall figures and every match with its page in Turnitin's report;
  Your check says when Turnitin's settings differed from the team's. Without a Turnitin report, the
  check only shows "No plagiarism report imported for this version".
- The last check is the **final skim** (G28): skim the whole manuscript and the title page. It is not
  a deep read: the check lists what to look for (stand-ins and placeholders anywhere in the text,
  something missing or garbled, text that does not belong in the article) and what the checks before it
  already covered, so you can skip it. Put anything that belongs to a specific check under that check
  (use the Checks tree), so it lands in the right place in the report; general remarks go here.
- Within an area, the checks are grouped by subject, the automated ones first and the ones with a task
  for you last, so all figure checks follow each other and end with looking at the figures.

Everything is saved a moment after every change; the bar at the bottom shows "Saving…" and then
"Saved". Ctrl+S (Cmd+S on a Mac) saves at once, Ctrl+Z undoes and Ctrl+Y or Cmd+Shift+Z redoes a
change in the lists and choices.

Drag the dotted divider to change the split between the panels. The **Interface** menu at the top
right sets the size of the interface, shows one panel or both, and has help for the browser's language
check (Language checker). A hidden panel leaves a coloured strip; click it to bring the panel back. These settings live in
your browser only.

### 6. Report

Choose **Reports** in the progress panel. If manual checks are still unanswered, the page lists them
(click one to answer it), with a button to mark all of them "All in order", which asks first. Then
**Generate report**; **Save & close** returns to the overview. The report is a Word file, saved
in the manuscript's folder under `reports/`; the page lists every report with **Open** (in Word) and
**Open file location** (the folder). It contains only what the author(s) need to know: the sender and
the date, the version checked and the files checked (under the names they came with) at the top, the verdict in a coloured box, an "At a glance" table of
the areas, the points to address and the reminders per area under coloured Word headings (with lists,
tables for suggested corrections, and clickable links), the areas in order, a short "About this check",
and the signature of the editorial team. The first report is titled "Final check before typesetting";
from the second version on, "Final check of your revised version", with a table of the previous points
marked resolved or still open. Attach it to the e-mail to the author(s).

A check that finds nothing required still gets a report, which says the manuscript is ready for
typesetting. The manuscript is then "6/7 · Report exported".

### 7. The typesetter's proof

When the typesetter sends the proof (a PDF), choose **Check the proof** in the progress panel, from step 6
on. Pick the PDF and **Import and compare**: the app holds it against the Word file(s) of the version
(the manuscript, the separate title page, the footnotes) and lists, per part of the manuscript, what to
correct, in the words of the Word file:

- **Insert**, **Delete** or **Replace** text, and text that **moved**;
- **Close up** a space inside a word ("WS Cs" for "WSCs"), **Insert a space** where words run together,
  a word **broken over two lines without a hyphen**, and **Keep "pre- and" on one line** where a line
  ends in the hyphen of "pre- and post-", so that it reads as one broken word (a break after a hyphen or
  a slash, in a web address, or with the typesetter's own hyphen is fine);
- **Set in italic**, in bold or as superscript as in Word (or not), **capitals and small letters** as in
  Word, and **a minus sign** (−) printed as a hyphen, in the text;
- a link in Word that is **not a link in the proof**, a **link target** that ends in a bracket, full stop
  or comma or holds a space (also when Word has it: then ask the author), fewer **pictures** than in Word,
  a **blank page**, **running heads** without a word of the title page (copied from another article), and
  **quotations** that do not open and close with the same kind of mark (“…”, ‘…’ or "…");
- the proof's **DOI**: when it holds a year more than one year from the one in the journal's details on
  the first page, when Crossref already knows it as another article's (the only thing step 7 looks up
  online), and when the proof of another manuscript has the same DOI (the app keeps every proof's DOI in
  `projects/dois.json`).

Headings and the title page are the journal's design: they are compared in small letters, so Title Case
or capitals are the journal's choice, and their italic and bold are not compared; a wrong or missing word
there is still found. Running heads (also on every other page), page numbers and line numbers are left
out; two columns (narrow ones too) are read column by column, and a table row by row (a cell that wraps
onto a second line is kept together; a row whose every cell wraps may show its lines as moved). Quote
marks and dashes count as the same in both files: the journal's style may change them.

Some differences are the journal's doing; the app marks them "not a problem", with the reason, and you
can restore any of them: what the journal adds (its details on the first page, outside the text; dates,
the licence and "(continued)" on the first or last page), the headings and notes of the manuscript
template ("Title", "Authors and Affiliations", "[Figure 1 here]", "Word count"), ORCID iDs on the title
page and affiliation marks when the proof sets no raised marks above the text of its first page (a mark
that differs, or one dropped while others stay, is a point), the corresponding author's block when its
e-mail address is elsewhere on the proof (only that whole block, and not when it shares a paragraph with
an affiliation), a section number on a heading's line, a footnote number or sign (*, †), a table or
caption that moved, punctuation in a heading or in the label of a label line or caption ("Keywords:",
"Figure 1."), and the style of a label, of a caption's whole title or of a caption the proof sets in one
style (a word inside a caption that lost its italic, such as a species name, stays a point). Click **Not
a problem** for what is fine; it is saved at once, and stays when you import a corrected proof (which
replaces the earlier one). A PDF without text (a scan) cannot be compared: the page says so, and no proof
with comments can be made of it. Footnotes are compared, but one printed at the foot of an early page may
show as text that moved; equations are compared as text only.

**Generate the proof with comments** writes a copy of the proof to `reports/` (`EJDH - Doe et al. -
version 1 - <date and time> - proof.pdf`) with every point that is still a problem as a numbered,
highlighted comment at its place, signed with your name or else the team's signature, and a note in the
corner of the first page with the total and the points that have no place (the pictures, a DOI on another
manuscript's proof or on Crossref, the running heads, a link whose text is not in the proof). Send it to
the typesetter. The manuscript is then "7/7 · Proof checked" (until a corrected proof is imported), and
the version is closed, as after a report. After step 6 or 7 you can still import a revised version; a
proof of an earlier version stays under **Files**.

## When the authors send a new version

In the progress panel, choose **Import revised version**. The new file becomes version 2
(3, 4, …) of the same manuscript; earlier versions stay as they were, with their reports. Confirm the
components and run the checks again. The workspace then shows, for every automated finding, whether it
is **new** or **still there**, lists the findings that are no longer found, and asks you to mark each of
the manual points of the previous check **Resolved** or **Still open**. The report has "Points from our
previous check: x resolved, y still open" (the automated findings that were found again count as still
open; the table shows the first fifteen) and lists only what is left or new.

Is the new version the final one, only to hold against the typesetter's proof? Tick **For the proof
only** when you import it. Confirm the components and run the checks as usual; step 5 then shows only
the points of the previous version (mark each one resolved or still open), there is no report for the
author(s) ("6/7 · Review skipped"), and step 7 holds this version against the proof. Marking the
points is optional. Imported again, the version stays one for the proof only.

## Importing a version again

Forgot the Turnitin report, or imported the wrong file? **Import this version again**, next to Import
revised version, takes the same boxes and keeps the version number. It replaces everything of this
version: its files, the linked components, the results of the checks, your dismissals and your points.
The details of the manuscript, earlier versions and the looked-up references stay. A large warning says
so first, and it only goes ahead once you tick that you understand. Close the version's files in Word
first: if one is still open, the app names it and changes nothing.

Once a report or a proof with comments of the version exists, the version is closed: the button is grey
and says why.
Import the new files as the next version with **Import revised version**.

## Files changed outside the app

If an imported file was edited or removed outside the app (for example in Word), the manuscript page
says so. You can restore the app's backup, or keep the changed version; nothing is overwritten unless
you choose to restore.

## Where everything is

`projects/` in the app folder, one folder per manuscript: `materials/` (the files as received, the
Turnitin reports and the typesetter's proofs),
`about/` (the details, what was found, your input per version, the online answers, and backups) and
`reports/`. Keep this folder out of OneDrive or similar services, because manuscripts are confidential.
Apart from the files themselves and the reports, everything the app keeps is a readable text file
(JSON), so a folder can be copied, backed up or opened without the app.

## Settings

`review.toml` holds the journal's name, website and signature, the article types, the projects folder,
the number of words up to which the app marks a Turnitin match "not a problem" (`not_a_problem_up_to`),
the pauses between online lookups (and `online = false` to switch lookups off), and the texts of the
report, with `link_to_criteria` to switch the report's link to the published criteria on or off. `brand/brand.toml` holds the two colours. `criteria.toml` holds every criterion; the app, the
About page and `docs/criteria.md` all come from it.
