# What the EJDH Review App checks (criteria 1.0, 2026-12-03)

This page is generated from `criteria.toml`, the file the app itself runs on, so the two cannot differ.
Criteria marked **G** come from the journal's [submission guidelines](https://platform.openjournals.nl/EJDH/submission-guidelines); criteria marked **X** were added by the editorial team.

The submission guidelines are written for submission. At this last stage, some rules no longer
apply (word limits, line spacing, the cover letter), and anonymisation is reversed: everything
removed for review has to be back. Criteria marked "none" stay listed so the picture is complete.

## Components

### G32 · Every component the manuscript needs is present

*Automated · required.* Source: Every submission must include a title page and the manuscript; the first page of the manuscript must include the title, the abstract, the word count and keywords.

**The app:** Reports every component the editorial assistant marked as missing in report in step 3 (verify and link the components), so the author(s) are asked to add it. A component left empty in step 3 is not reported: the checks that read it skip it. Also shows, for every component, where it was found. Figures and tables against their captions: X07.

**How the app checks this, step by step:**

- Reads the decision you made in step 3: every component you marked as 'missing in report' becomes one point for the author(s), such as 'The manuscript has no abstract; please add it.'
- A component you left empty in step 3 is not reported, because the app cannot know whether it is missing or only not linked.
- Shows every component with where it was found: under which heading, whether the app found it or you linked it, or on the separate title page.

**Why this way:** Whether a part is really missing is decided by a person in step 3, where the whole manuscript is in view; this check only carries that decision into the report.

## Title page and statements

### G07 · A title

*Not checked at this stage · required.* Source: Title

**Why not:** Settled in step 2 of the app: the title is read from the file, confirmed by the editorial assistant, and shown on the manuscript card and the report.

### G09 · An e-mail address for the corresponding author

*Automated · required.* Source: Please provide the following information for the corresponding author: E-Mail address

**The app:** Checks that at least one e-mail address appears on the title page.

**How the app checks this, step by step:**

- Looks for an e-mail address in the title page (or, without a separate title page, in the manuscript).
- An e-mail address is recognised by its shape: letters, digits, dots, plus signs or hyphens, then '@', then a domain with at least one dot (name@university.nl). Capitals make no difference.
- Any address counts; the app does not check which author it belongs to. Every address found is shown.

**Why this way:** An e-mail address is a fixed pattern, so its absence is found with certainty.

### G31 · An ORCID iD for every author, and each iD works

*Automated · optional.* Source: ORCID iD (if available)

**The app:** Lists which authors have an ORCID iD. Checks each iD's check digit, then looks it up on orcid.org to see that it exists. Whether the iD belongs to that person is not checked.

**How the app checks this, step by step:**

- Finds every ORCID iD in the title page: four groups of four characters separated by hyphens, digits only except that the last character may be an X (0000-0002-1825-0097). A web address around it (https://orcid.org/…) is fine.
- Checks the last character of each iD with ORCID's own check-digit rule, so a typing error is found without going online.
- Looks each iD up on orcid.org (public data only) and shows the name registered to it, so you can compare it with the name next to the iD.
- When the title page has fewer iDs than authors, every author whose surname is on no line with an iD gets a reminder; without any iD there is one reminder. ORCID iDs are optional, so these are reminders, not points.

**Why this way:** Whether an iD works is certain. Whether every author has one depends on reading the author list right, and a rare miss only means one reminder too few.

### G08 · Every author's name and affiliation, at most two affiliations each

*Automated, then checked by a person · required.* Source: Name; Affiliation (Department, University, Country); no more than two affiliations per author.

**The app:** Lists the authors it read on the title page, with the number of affiliations per author, and flags more than two.

**The editorial assistant:** Check in the table under Your check that each affiliation gives a department, a university and a country.

**How the app checks this, step by step:**

- Finds the title: the first of the first 20 paragraphs with at least three words that is not a label such as 'Title page'.
- Finds the author line: the first paragraph after the title that is not in capitals, has at least two words, has affiliation numbers (in superscript or typed as digits after a name) or commas, and consists only of names. A name has two to six words, each starting with a capital letter; 'van', 'de', 'der', 'den', 'von', 'da', 'di', 'le' and 'la' are allowed in lower case.
- Splits the line into names at commas, semicolons, 'and' and '&', and reads the affiliation numbers after each name.
- Finds the affiliations in the 14 paragraphs after the author line: lines containing 'universit', 'institut', 'school', 'department', 'faculty', 'hospital', 'college', 'centre' or 'center' (capitals make no difference), numbered by the digits they start with.
- Flags an author with no affiliation or more than two, and a number that does not match any affiliation. Whether each affiliation names a department, university and country is your check.

**Why this way:** Author lines are free text (superscripts, symbols, affiliations on the same line or below). Rules read most of them right, but not 999 in 1000.

### G10 · Author contributions, using the journal's template

*Automated · required.* Source: Specify the contribution of each author to the manuscript by using the following template (only authors should be listed in the author contributions).

**The app:** Shows the whole section, up to the next heading, with the template's roles marked. Matches every name in it to the author list (G08): an author without a contribution, or a name that is not an author, is a finding.

**How the app checks this, step by step:**

- Takes the whole author contributions section, from its heading to the next heading, or the one line 'Author contributions: …' (step 3 decides where it is).
- Recognises a name where a contribution starts: two to five words starting with a capital, at the start of a line or after a full stop or semicolon, followed by a dash (–, — or -) or a colon. 'Jane A. Doe: Methodology' and 'Peter A Hollis – Conceptualisation' both work. So do initials, two to four capitals with or without dots: 'JD: Conceptualisation', 'J.A.D. – Methodology'.
- Compares every name with every author in the author line (G08). Exactly the same letters (ignoring dots, spaces and capitals) is 'matched'. Otherwise the app scores how alike they are: mostly the surname, then the given names or their initials; 75% or more is 'spelled differently', less is 'not an author'. Initials match an author when they are the first letters of all the author's names ('JAD' for Jane A. Doe) or of the first and last name ('JD'), and nobody otherwise.
- Marks the CRediT roles it recognises (16 terms, capitals ignored, and 'conceptuali' also counts 'conceptualisation' and 'conceptualization'). Fewer than two roles is a finding: the journal's template is probably not used.
- An author with no contribution is a finding too, unless the manuscript has one author: then the statement is theirs.

**Why this way:** Statements were checked at submission, so this stage only needs the section to be there and to name the authors and nobody else. A name the app cannot match (a typo, initials of nobody in the author line) shows as a finding, which the editorial assistant keeps or dismisses.

### G11 · A declaration of AI use

*Automated · required.* Source: Explicitly declare if and how AI was used (e.g., copy-editing, coding support).

**The app:** Finds the statement by its heading and shows it in full.

**How the app checks this, step by step:**

- Finds the statement by its heading in step 3: 'AI use', 'use of AI', 'artificial intelligence', 'generative AI' or 'declaration of AI' (capitals ignored). On a separate title page, a line of at most eight words containing one of these, up to the next short line in bold or capitals.
- Shows the statement in full. The content is not judged: it was checked at submission.
- Without a heading, shows up to five lines anywhere that contain 'artificial intelligence', ' AI ', 'ChatGPT', 'large language model' or 'generative', and reports that no statement was found under its own heading.
- A statement you marked as missing in report in step 3 is reported once, under G32.

**Why this way:** The statements were checked at submission; at this stage the question is only whether the statement is still there. A missing statement is a finding; if it sits elsewhere, the editorial assistant dismisses the finding with where it is.

### G12 · A conflict of interest statement

*Automated · required.* Source: Explicitly declare whether there are any conflicts of interests associated with your manuscript. Also explicitly state if you think that there are no conflicts of interest.

**The app:** Finds the statement by its heading and shows it in full.

**How the app checks this, step by step:**

- Finds the statement by its heading: 'conflict', 'competing interest', 'declaration of interest' or 'disclosure' (capitals ignored); on a separate title page as for G11.
- Shows the statement in full; the content was checked at submission.
- Without a heading, shows lines anywhere containing 'conflict', 'competing interest' or 'declaration of interest', and reports that no statement was found under its own heading.

**Why this way:** The statements were checked at submission; at this stage the question is only whether the statement is still there. A missing statement is a finding; if it sits elsewhere, the editorial assistant dismisses the finding with where it is.

### G13 · A funding statement

*Automated · required.* Source: Explicitly mention who (institution, sponsor, funding) provided the necessary funding for the research presented in your submission.

**The app:** Finds the statement by its heading and shows it in full. Flags stand-ins left from the anonymised version (see X01).

**How the app checks this, step by step:**

- Finds the statement by its heading: 'funding', 'financial support' or 'grant' (capitals ignored); on a separate title page as for G11.
- Shows the statement in full, and flags any stand-in left from the anonymised version (the same list as X01, such as '[REDACTED]' or 'XXX').
- Without a heading, shows lines anywhere containing 'fund', 'grant', 'financial support' or 'sponsor'.

**Why this way:** The statements were checked at submission; at this stage the question is whether the statement is still there and de-anonymised. A missing statement is a finding; if it sits elsewhere, the editorial assistant dismisses the finding with where it is.

### G14 · Ethical approval: the body's name and the approval number

*Automated · required.* Source: Indicate whether the research project was approved by an ethics committee or an institutional review board and provide the name of this body as well as the approval number (if available).

**The app:** Finds the statement by its heading and shows it in full. Flags '[REDACTED]', 'Name of Ethics Board' and other stand-ins (see X01).

**How the app checks this, step by step:**

- Finds the statement by its heading: 'ethic', 'institutional review board' or 'IRB' (capitals ignored); on a separate title page as for G11.
- Shows the statement in full, and flags any stand-in left from the anonymised version, such as 'Name of Ethics Board'.
- Without a heading, shows lines anywhere containing 'ethic', 'institutional review board', 'IRB' or 'approved by'.

**Why this way:** The statements were checked at submission; at this stage the question is whether the statement is still there and de-anonymised. A missing statement is a finding; if it sits elsewhere, the editorial assistant dismisses the finding with where it is.

## First page

### G15 · Abstract of at most 250 words

*Not checked at this stage.* Source: the abstract (max. 250 words)

**Why not:** Word limits were approved in an earlier phase.

### G16 · Word count stated on the first page

*Not checked at this stage.* Source: the wordcount (only main text, without tables and reference list)

**Why not:** Approved in an earlier phase, like G15.

### G17 · At least three keywords

*Automated · required.* Source: suitable keywords for your article (min. 3)

**The app:** Reads the keywords as linked in step 3 and counts them. If there are none, that is reported, never passed silently.

**How the app checks this, step by step:**

- Reads the keywords component from step 3: a line 'Keywords: …' (found by the app anywhere before the references), or a heading 'Keywords' with the list under it. Marked as missing in report: no finding here, the report asks for them under G32.
- Leaves out the label 'Keywords' or 'Key words', splits the rest into keywords at commas, semicolons and line breaks, and counts them. Fewer than three is a finding.

**Why this way:** 'Keywords:' is a fixed label, and counting is certain.

## De-anonymisation

### X11 · No review-only links left

*Automated · required.* Source: Added by the app's developer.

**The app:** Finds links that only exist for anonymous review, such as OSF links with 'view_only=' and anonymous.4open.science, which should become the normal public links.

**How the app checks this, step by step:**

- Looks at every web address in the manuscript and the title page (Word's links and addresses typed in the text).
- An address is review-only when it contains 'view_only=' (OSF view-only links), 'anonymous.4open.science', '/anonymous/' or 'blind'; capitals make no difference.

**Why this way:** For the known services the address itself shows it. A rarer service is still caught when the person opens every data link (X05).

### X01 · Everything anonymised for review is restored

*Automated, then checked by a person · required.* Source: Added by the editorial team: manuscripts are anonymised for review, and everything removed must be back in the final version.

**The app:** Searches the manuscript and the title page, references included, for the usual stand-ins: XXX, xxx, xyz, [REDACTED], [blinded], [anonymised], 'Name of Ethics Board', 'first author', 'Author (year)', 'Anonymous (year)', 'University X', and the authors' initials in brackets, such as '(JHB)'. Shows every hit in its sentence, and shows in full the passages where identities are usually hidden: ethical approval, funding, acknowledgements, author contributions and data availability.

**The editorial assistant:** Read the passages shown under Your check: does any of them still hide a name or a place?

**Look for:**

- A body or place without its name: 'the local ethics committee', 'a large university in the Netherlands', 'our institution', 'a hospital in [city]'.
- Funders, grant numbers or people thanked that are still left out: 'Grant number removed', 'we thank [names]'.
- Initials or a code where a name belongs, a row of asterisks, or an empty space where a name was.

**How the app checks this, step by step:**

- Searches the whole manuscript (body, tables, footnotes, endnotes, headers and footers) and the title page for these stand-ins: 'XXX' (three or more X's), 'xxx', 'xyz', '[REDACTED]', '[blinded]', '[anonymised]' or '[anonymized]', '[removed for review]' (also 'blind review' or 'peer review'), '[details omitted]', 'Name of (the) Ethics Board' or 'Committee', 'first author's institution' or 'university', 'Author (2020)' or 'Author (year)', 'Anonymous (2020)', 'University X', 'Institution X', '[University]', '[City]', '[Country]', 'BLINDED' and 'ANONYMISED'.
- Capitals matter: 'XXX' and 'xxx' are both on the list, but 'Xxx' is not; '[REDACTED]' is found, '[redacted]' is not. The bracketed forms need their square brackets.
- Also searches for the authors' initials in round brackets, such as '(JHB)', built from the names in the author line (two letters or more).
- Shows every hit with its sentence, and shows in full the passages where identities are usually hidden: ethical approval, funding, acknowledgements, author contributions and data availability. Reading those for stand-ins no list can know is your check.

**Why this way:** The standard stand-ins are found with certainty. Authors also invent their own, which no list foresees.

## Revision leftovers

### X08 · No tracked changes or comments left in the file

*Automated · required.* Source: Added by the app's developer.

**The app:** Counts tracked changes and comments anywhere in the file, including footnotes and headers.

**How the app checks this, step by step:**

- Counts what Word records as tracked changes in the body, footnotes, endnotes, headers and footers: insertions, deletions, moved text and formatting changes.
- Counts the comments in the file's comment list.
- Every kind that occurs is one finding with its number. This is exact: Word stores each change as a separate marked piece of text.

**Why this way:** Word stores them in fixed places, so nothing slips through.

### X09 · No highlighted or coloured text

*Automated · required.* Source: Added by the app's developer.

**The app:** Finds highlighting, shading and coloured text, which authors use to mark changes for reviewers. Links are left out; deliberately coloured headings show up, and the editorial assistant dismisses those.

**How the app checks this, step by step:**

- Looks at every piece of text in the body, footnotes, endnotes, headers and footers for three kinds of marking: highlighting in any colour, shading in any colour except white, and a font colour other than automatic or black.
- Links are left out, because their blue colour is normal.
- Every marked piece is shown with how it is marked; the first 40 are findings.

**Why this way:** Word records this formatting exactly, so nothing slips through.

### X10 · No broken cross-references or placeholders

*Automated · required.* Source: Added by the app's developer.

**The app:** Finds Word's own 'Error! Reference source not found.' and typed placeholders such as '??', 'TBD', 'TODO' and '[citation]'.

**How the app checks this, step by step:**

- Searches the text, footnotes, headers and footers for: 'Error! Reference source not found', 'Error! Bookmark not defined', '??' or more question marks, 'TBD', 'TODO', 'TBA', '[citation]' or '[citation needed]', '[ref]', '[insert …]', '[add …]', 'Lorem ipsum' and '[?]'.
- Capitals matter: 'TODO' is found, 'todo' is not. TBD, TODO and TBA must stand as a separate word.

**Why this way:** Word's error text is fixed, so it is found with certainty. Invented placeholders fall under the read for X01.

## Formatting

### G01 · Word, OpenOffice or RTF file

*Not checked at this stage.* Source: The title page and the manuscript are to be submitted in Microsoft Word, OpenOffice, or RTF document file format.

**Why not:** The import decides it: the app reads .docx, and the editorial assistant converts other formats before importing.

### G02 · One of the four permitted fonts, at its size

*Automated · required.* Source: Font: 11-point Calibri, 11-point Arial, 12-point Times New Roman or 11-point Georgia

**The app:** Lists every font and size the text is set in, following every step Word uses (text, style, table style, document default, theme) and every place text lives (body, tables, footnotes, headers, text boxes). Flags any font other than the four, mixing, and body text at the wrong size. Headings may be larger. Text inside images is not covered (see G25).

**How the app checks this, step by step:**

- Works out the font and size of every piece of text the way Word does: the text itself, its character style, the paragraph style and the styles it is based on, the table style, the document's defaults, and the theme fonts (so 'body font' becomes Calibri, for example).
- Counts characters per font and size, separately for the body, headings, tables, footnotes, headers and footers, and text boxes.
- Permitted: Calibri 11, Arial 11, Georgia 11 and Times New Roman 12. Any other font anywhere is an exception. A permitted font at another size is an exception only in the body, and only when it is more than 2% of the body text: headings may be larger and tables smaller.
- Gives one sentence: the font most of the text is set in, and the exceptions with where they are and how much of that text they are.

**Why this way:** Word records the font of every piece of text exactly. The check is proven with test files for each variant Word allows.

### G03 · Double line spacing

*Not checked at this stage.* Source: Line-spacing: double-space

**Why not:** For reviewers' reading comfort. Typesetting replaces it.

### G04 · Page numbers top right

*Not checked at this stage.* Source: Insert page numbers in the top right corner.

**Why not:** Typesetting replaces it.

### G05 · Headings in Title Case

*Automated · required.* Source: Use Title Case for Headings.

**The app:** Lists every heading with a suggested Title Case version (capitalise major words and every word of four letters or more). Headings set entirely in capitals are accepted as a styling choice.

**How the app checks this, step by step:**

- Takes every heading from step 3, except the title, 'Abstract', 'Keywords' and 'References'. Headings written entirely in capitals are left alone: capitals are a style.
- Builds the Title Case form of each heading: every word gets a capital, except short joining words (a, an, the, and, but, or, nor, for, so, yet, as, at, by, in, of, on, to, up, via, vs, per, if, is, are, be) when they are not the first word. Parts after a hyphen or slash get a capital too (Post-Intervention).
- Words such as 'mHealth' or 'eHealth' (a small letter followed by a capital) and words in capitals such as 'RCT' or 'COVID-19' are kept as written.
- A heading that differs from its Title Case form is a finding, with the suggested form.

**Why this way:** Most of the rule is mechanical. Where the rule is wrong (a name such as mHealth, a short word whose role decides), the editorial assistant dismisses that suggestion.

## Statistics

### G18 · Non-breaking spaces around = and <

*Still to decide · required.* Source: Include non-breaking spaces around mathematical operators (e.g., “M = 2”, “p = .05”, “p < .01”).

**The app:** Would find normal spaces around =, < and > in statistics, since a non-breaking space is a different character.

**Why not:** Still to decide with the editors whether this matters after typesetting. If it does, automated alone is certain.

### G19 · Means and SDs to one or two decimals

*Automated · required.* Source: Round means and SDs for data measured on integer scales to one decimal; round other statistics to two decimals (also in tables and figures).

**The app:** Flags statistics with three or more decimals (p-values excepted), in the text and in tables. Shows every number with decimals it read, per paragraph and table.

**How the app checks this, step by step:**

- Reads every number with a decimal point in the main text and in the tables.
- Leaves out p-values (a number right after 'p =', 'p <' and so on), numbers in DOIs, and numbers right after a slash.
- A number with three or more decimals (3.456) is a finding. Whether a number comes from an integer scale is not judged.

**Why this way:** Counting decimals is certain. Whether a number comes from an integer scale (one decimal) is not judged at this stage; a flag the editorial assistant knows is fine is dismissed.

### G20 · p-values to three decimals

*Automated, then checked by a person · required.* Source: Report p-values to three decimals (e.g., “p = .005”, “p < .001”).

**The app:** Flags 'p = …' with two or four decimals, a leading zero ('0.05') and 'p = .000' in the text, and reads the p column of every table the same way. Shows every p-value it read, with where it stands.

**The editorial assistant:** Look at the tables listed under Your check for p-values the app could not read (in another column, or in a table note): are they given to three decimals?

**How the app checks this, step by step:**

- Finds every p-value written as 'p', then =, <, >, ≤ or ≥, then the value, in the main text and in table text. Capitals and spaces do not matter: 'P=.05', 'p = .05' and 'p< .05' are all found.
- Also reads the p column of every table: a column whose heading, in one of the first three rows, is 'p', 'p-value' or 'p value' (in brackets or with a footnote mark is fine). Every cell below that is a number is read as a p-value.
- A p-value is wrong when it has a leading zero (0.05), is written as 0 or 1, is '.000' (should be '< .001'), or does not have three decimals. '< .05', '< .01' and '< .001' are accepted as thresholds.
- Shows every p-value it read with where it stands, and every table with what it read, so you can see which tables it could not read.

**Why this way:** In running text the pattern is fixed. In tables, p-values stand without 'p =' next to them, and tables vary too much for a rule.

## References

### X04 · Every in-text citation is in the reference list, every reference is cited, and citations are written as APA 7


*Automated · required.* Source: Added by the editorial team.

**The app:** Matches every in-text citation ('Surname, 2020', 'Surname et al. (2020)', 2020a/b, group authors) against the reference list, in both directions: in-text citations that are not in the reference list, and references that are never cited in the text. Also flags five points where a citation is not written as APA 7: no comma between author and year, 'et al.' used wrongly, 'and' inside brackets or '&' in running text, a name spelled differently from the reference list, and two sets of brackets in a row. Shows every in-text citation and every reference with what it matched.

**How the app checks this, step by step:**

- Finds in-text citations in brackets: anything in round brackets that contains a year (four digits, optionally with a letter such as 2016a), 'n.d.' or 'in press'. Several citations in one bracket are split at semicolons, and words such as 'see', 'e.g.', 'cf.', 'as cited in', 'also' and 'but see' are skipped. The first author must start with a capital letter.
- Finds citations in the sentence: 'Surname (2020)', 'Surname and Other (2020)', 'Surname & Other (2020)', 'Surname et al. (2020)' and 'Surname and colleagues (2020)', also with more years '(2019, 2020)'.
- Reads citations in the main text, the abstract, the parts after the reference list, and the tables.
- Compares surnames without capitals, apostrophes and accents (Lefèvre = Lefevre). A citation matches a reference with the same year, or the same four digits when the citation leaves out the letter; 2016a never matches 2016b. Particles are allowed for ('Berg' matches 'van der Berg'), and a double surname or a group author may be cited by its first words ('Statistics' for 'Statistics Agency'). One shared word is never enough: 'Surney Research Office' does not match 'Survey Research Office'.
- Reads the reference list as one reference per paragraph: the authors, the year in brackets, then the rest. A date after the year counts as that year: '(2026, May 4)' and '(2025a, May 4)'.
- In-text citations without a reference, and references that are never cited, are findings, each in its own group.
- The APA 7 rules below are only applied to a citation that matches a reference, each rule in its own group. When two references share a first author and year, the one the citation fits best counts.
- Comma: inside brackets, a comma stands between the author and the year. '(Hollis 2023, 2025)' is flagged.
- 'et al.': the number of authors is counted in the reference (every 'Surname, I.'). With one or two authors all are named; with three or more it is the first author and 'et al.', always. '(Miller et al., 2021)' for a reference by two authors is flagged, and so is one name for two authors, or all names for three. Group authors are left out.
- '&' and 'and': '&' between names inside brackets, 'and' in running text. '(Green and Whitfield, 1992)' and 'Green & Whitfield (1992)' are flagged.
- Spelling: the first author's name is compared letter by letter with the reference list, accents included: 'Garcia' for 'García' is flagged. Capitals and the kind of apostrophe are ignored; the other names are not compared.
- Two sets of brackets in a row, of which at least one holds a year, are flagged: '(QL-12) (Green & Whitfield, 1992)' should be '(QL-12; Green & Whitfield, 1992)'.

**Why this way:** APA citations come in many forms. A citation the app could not match is shown as a finding, and the editorial assistant dismisses the false ones; that is the person's part.

### X03 · Every reference can be found

*Automated · required.* Source: Added by the editorial team: no ghost references.

**The app:** Looks every reference up on Crossref: by its DOI when it gives one, otherwise by its authors, year and title. Compares the title (with and without its subtitle), the first author and the year. Flags references it could not confirm, and DOIs that do not exist or lead to a different work. When Crossref finds the reference with the same title, first author and year, and it has a DOI that the reference does not give, that is a finding too (APA 7 asks for the DOI whenever there is one).

**How the app checks this, step by step:**

- Goes online for this check only, one request at a time, with a pause between requests (review.toml), and remembers every answer in the manuscript's folder.
- For a reference with a DOI: asks Crossref what the DOI is. Unknown to Crossref is a finding ('does not exist'). When the title Crossref gives is less than 50% alike to the title in the reference, the DOI leads to a different work.
- For a reference without a DOI: asks Crossref for the best match to its authors, year and title. 60% or more alike in title confirms it. If that match has a DOI and also the same first author and year, the reference does not give a DOI it has: a finding, with the DOI.
- How alike two titles are is measured on the words, ignoring capitals and punctuation. Crossref often keeps what follows the colon as a separate subtitle, so three comparisons are made and the best counts: the reference's title with Crossref's title, with Crossref's title and subtitle together, and the reference's title up to the colon with Crossref's title.
- A reference Crossref does not know is a question, not a verdict: books, reports and non-English sources are often missing.

**Why this way:** Even the best tools wrongly flag about half of the genuine references, and books, reports and non-English sources are often not in the databases. The wording is 'could not confirm', never 'fake'; the editorial assistant dismisses the flags that are fine.

### G22 · DOIs as https://doi.org/ links

*Automated · required.* Source: Include DOIs as hyperlinks in the reference list in the following format: https://doi.org/[doi]

**The app:** Flags 'doi:', 'dx.doi.org', 'http://doi.org' and DOIs that are not links. Shows every DOI as written. Whether a DOI leads to the right work is X03.

**How the app checks this, step by step:**

- Finds every DOI in the reference list: '10.', four to nine digits, a slash, and the rest up to a space.
- Flags a DOI written as 'doi:' or 'DOI:' (capitals ignored), via dx.doi.org, with http instead of https, or without any https://doi.org/ in front.

**Why this way:** A DOI has a fixed form, so a wrong format is found with certainty.

### G21 · References in APA 7

*Automated, then checked by a person · required.* Source: Format your references according to the APA (7th edition) standard.

**The app:** Flags entries missing authors, year, title or source; two entries run together; entries out of alphabetical order, or works by the same authors not ordered by year; a missing '&' before the last author; an author list shortened with an ellipsis other than APA 7 allows; and titles in Title Case. Shows the reference list as it looks in the Word file.

**The editorial assistant:** Optionally, check in the reference list under Your check whether the references follow APA 7 (italics, capitals, editions, issue numbers).

**How the app checks this, step by step:**

- Reads each paragraph of the reference list as one reference: the authors, the year in round brackets (four digits with an optional letter, 'n.d.' or 'in press'), then the rest.
- Flags a reference without a year in brackets after the authors, one where the part after the year is shorter than 15 characters (title or source missing), and one with two '(year).' in it (two references run together).
- With more than one author ('Surname, I.', the initial in any alphabet) and no '&' in the authors, flags the missing '&' before the last author. Group authors (no commas) and author lists shortened with an ellipsis are left out.
- An author list shortened with an ellipsis ('...', '. . .' as APA 7 writes it, or '…') is flagged unless it is what APA 7 asks for with 21 or more authors: exactly 19 authors ('Surname, I.', the initial in any alphabet, such as 'Å.') before it and the last author after it, without '&'. 'Doe, J., Lee, K., ... & Smith, B.' is flagged.
- Flags a reference that comes before the one above it in the alphabet, by the first author's surname; when the first three letters are the same, the order is not judged.
- Works by exactly the same author(s) one after the other are ordered by year, oldest first ('n.d.' first, 'in press' last); 'Doe, J. (2026)' above 'Doe, J. (2025)' is flagged. Works with other co-authors are not judged.
- Title Case: the title is what follows '(year). ' up to the first full stop or question mark. Of its words of four letters or more, the first word, the word after a colon and words in capitals (COVID) are left out. When three or more remain and every one starts with a capital, the title is flagged: APA 7 uses sentence case.
- Shows the list as it looks in the Word file, with italics and bold, for the optional look at APA 7.

**Why this way:** The structural points are found reliably, and they are what typesetting needs. The rest of APA is the author(s)' responsibility (not copy-editing); the optional look is there for the editorial assistant who wants it.

## Links and data

### X05 · Links to data, materials and preregistrations work

*Automated, then checked by a person · required.* Source: Added by the editorial team: links to data repositories and similar must lead somewhere.

**The app:** Opens every web address in the manuscript and the title page, one at a time and politely. A link that does not work is a finding, in plain words: the page does not exist, the DOI does not exist, the site's security certificate is not valid, the site does not answer, or the link ends on a login page. DOI links are checked with the DOI registry. Two more findings need no visit: a link whose text is itself an address but leads to another address, and an address with a tag added by an AI tool (utm_source=chatgpt.com). The links the app could not check (sites that refuse automated visits) and the data, materials and preregistration links are listed under Your check.

**The editorial assistant:** Open the links listed under Your check: does each data, materials and preregistration link lead to the right thing, and does each link the app could not check work?

**How the app checks this, step by step:**

- Collects every web address: the targets of Word's links in the whole file, and addresses typed as text in the paragraphs and tables (starting with http:// or https://, up to a space; a full stop or comma at the end is left off). ORCID addresses are left to G31.
- Opens each address once, one at a time, with two seconds between visits to the same site; nothing of the manuscript is sent.
- DOI links (doi.org/…) are checked with the DOI registry instead, because publishers often refuse automated visits.
- Works: the page opened. Does not work: the page or DOI does not exist, the site gives an error, its security certificate is not valid, it does not answer within 15 seconds, or the link ends on a login page when it did not ask for one. Could not check: the site refused an automated visit (codes 401, 403, 405, 429 and 503).
- Link text: for every link Word records in the main text, the text a reader sees is compared with the address it leads to, when that text is itself an address (it starts with http, www., doi.org or a DOI). 'http://' or 'https://', capitals in the domain and a closing slash are ignored, and a DOI may stand for its doi.org address. Any other difference is a finding: 'The link text … leads to …'.
- Tags from AI tools: an address (a link, typed text or in the reference list) that contains 'utm_source=' followed by chatgpt, openai, perplexity, copilot, gemini or claude is a finding that asks to remove the tag. It says nothing else about the manuscript.
- Data, materials and preregistration links are recognised by 'osf.io', 'zenodo', 'figshare', 'dataverse', 'github', 'dryad', 'aspredicted', 'clinicaltrials', 'isrctn', 'prospero', 'researchbox' or 'data' in the address; they and the links that could not be checked go under Your check.

**Why this way:** A dead link is found with certainty. A link can work and still show the wrong dataset.

## Figures and tables

### X07 · Every figure and table is referred to in the text, and nothing else is

*Automated · required.* Source: Added by the editorial team.

**The app:** Matches 'Figure 3', 'Fig. 3', 'Figures 1–3', '2a' and 'Table 2' in the text against the actual figures and tables, and flags gaps in numbering. Supplementary items ('Table S1', 'Figure S2') are not counted here; X14 checks those.

**How the app checks this, step by step:**

- Knows which figures and tables exist from their captions ('Figure 1.', 'Table 2:'), or, without captions, from the number of pictures and tables in the file.
- Finds every mention in the main text: 'Figure', 'Figures', 'Fig.', 'Figs.', 'Table' or 'Tables', then a number; capitals do not matter. Ranges count every number in them: 'Tables 1–3', 'Figures 1 to 3', 'Figures 1 and 2', 'Tables 2 & 3'.
- Callout lines ('[Figure 1 here]') are not mentions, and neither is a number with an S ('Table S1'): supplementary items are checked in X14.
- Flags a figure or table that is never mentioned, a mention of one that does not exist, gaps in the numbering, and more captions than pictures or tables.

**Why this way:** These references are fixed patterns, covered by test files. A figure only called 'the figure below' is flagged as unreferenced: a false alarm, not a miss.

### G23 · Figures and tables at the end, in order, with a callout

*Automated · required.* Source: Tables and figures must be placed at the end of the manuscript file and numbered in the order they appear in the text. An in-text callout (example: “[Figure 1 here]”) must be inserted on a separate line just after the paragraph where each figure or table should appear.

**The app:** Checks that every figure and table has a callout on its own line, that they are numbered in the order of first mention, and that they sit after the references.

**How the app checks this, step by step:**

- A callout is a paragraph that consists only of 'Figure 1 here', 'Fig. 1 here' or 'Table 1 here', with or without square brackets, 'about here' or a full stop; capitals do not matter.
- Every figure and table without a callout is a finding.
- Takes the order of first mention in the main text; when figures (or tables) are first mentioned out of numerical order, that is a finding.
- Flags tables and pictures that sit before the reference list: they belong at the end of the file.

**Why this way:** The callout is fixed text, and order and position are counted exactly.

### G26 · Figures and tables follow APA

*Automated · required.* Source: Generally, tables and figures should be formatted according to the APA standards.

**The app:** Checks that every figure and table has a numbered caption with a title.

**How the app checks this, step by step:**

- A caption is a paragraph starting with 'Figure', 'Fig.' or 'Table' and a number (capitals ignored), with or without a full stop or colon after the number.
- The text after the number is the caption title; when it is empty, the next paragraph is taken as the title.
- Callout lines ('… here]') and sentences in the main text that start with 'Figure 2 shows …' are not captions.
- Flags a figure or table without a numbered caption, and a caption with a number but no title.

**Why this way:** A caption with a number and a title is fixed structure. The finer APA style of figures and tables is the author(s)' responsibility at this stage.

### G24 · Tables: same font as the text, horizontal lines only

*Automated · required.* Source: Use the same font in tables as in the rest of the manuscript. Only use horizontal lines.

**The app:** Flags tables with vertical borders, including borders that come from a table style. The font is covered by G02.

**How the app checks this, step by step:**

- Looks at every table's borders the way Word does: the table's own borders, the table style and the styles it is based on, and the borders of every cell.
- A left, right or inside vertical border that is set (anything but 'none') is a finding.

**Why this way:** Word records every table border exactly, proven with test files. A table pasted as an image falls under X06.

### G25 · Figures: sans-serif text, readable size, high resolution

*Automated · required.* Source: Use a non-serif font in figures. Font size should be equivalent to the font size of the text. Make sure that your figures have a high resolution. If possible, provide them in .svg format.

**The app:** Reports each figure's file type and pixel size, and flags small images. SVG is a reminder only ('if possible'). The readability of the text inside a figure is part of X06.

**How the app checks this, step by step:**

- Reads the width and height in pixels of every PNG, GIF and JPEG picture from the file itself; other formats (such as EMF or SVG) are listed without a size.
- A PNG, JPEG or GIF picture less than 1000 pixels wide is a finding: too small to print sharply.
- Pictures are numbered in the order they appear in the text.

**Why this way:** File type and size are certain. What is inside the image is looked at once, in X06.

### X06 · Figures free of typos and other errors

*Checked by a person · required.* Source: Added by the editorial team.

**The editorial assistant:** Look at every figure under Your check (click one to enlarge and zoom): any typo, a mirrored or cut-off label, or text too small to read at page size?

**Why this way:** Text and errors inside images need image recognition, which this app does not use.

## Supplementary materials

### X14 · Supplementary materials: every item is referred to, and every reference to one exists

*Automated · required.* Source: Added by the editorial team.

**The app:** Matches the labels in the supplementary file ('Table S1', 'Figure S2', 'Appendix A') against the mentions in the manuscript, in both directions. When the manuscript refers to supplementary materials and no file was imported, that is one finding. Only the labels are read: the content of the supplementary materials is not checked.

**How the app checks this, step by step:**

- Recognises an item by a word from a fixed list (Table, Figure, Fig., File, Appendix, Video, Audio, Text, Data, Dataset, Material, Method, Note; singular or plural, capitals do not matter) followed by a capital S and a number: 'Table S1', 'Figure S2'. 'Supplementary Table 1' counts as 'Table S1'.
- Lists and ranges count every number in them: 'Tables S1–S3', 'Figures S1, S2 and S4', 'Supplementary Tables 1–3'.
- 'Appendix A' and 'Appendix 1' are items too. Such an appendix may also sit in the manuscript itself: it exists when a paragraph of the manuscript starts with its label.
- An item exists when a paragraph of the supplementary file starts with its label ('Table S1. Baseline scores').
- A mention is the label anywhere in the manuscript: main text, tables and statements.
- Flags an item that is never mentioned, and a mention of an item that does not exist, each in its own group. Without a supplementary file, the mentions together are one finding.
- The supplementary file is read for these labels only. The report says so: the content was not checked.

**Why this way:** Labels are fixed patterns, covered by test files. A label written in another way ('Additional file 1', or a title that does not start its paragraph) is not recognised and shows up as a finding the editorial assistant dismisses: a false alarm, not a miss.

## Language

### G27 · British or American spelling, not both

*Automated · required.* Source: Make sure that British English spelling or American English spelling (no combination) is consistently used throughout the manuscript.

**The app:** Checks a list of clear word pairs (colour/color, behaviour/behavior, centre/center, analyse/analyze, and so on) and counts both sides when both occur, in the authors' own words only: in-text citations and web addresses are left out. '-ize' is not counted, because British English allows it too; nor are pairs where one form is British for one meaning (practice/practise, licence/license, programme/program).

**How the app checks this, step by step:**

- Counts word pairs in the main text, whole words only and ignoring capitals: colour/color, behaviour/behavior, centre/center, analyse/analyze, favour/favor, labour/labor, defence/defense, travelled/traveled, modelling/modeling, counselling/counseling, ageing/aging, judgement/judgment, grey/gray, catalogue/catalog, paediatric/pediatric, anaemia/anemia, oestrogen/estrogen, haemo-/hemo-, foetal/fetal, tumour/tumor, enrol/enroll, fulfil/fulfill, skilful/skillful, artefact/artifact.
- Left out before counting: in-text citations (as X04 recognises them), so that an author called Gray is not American spelling, and web and e-mail addresses.
- Each word also counts with its usual endings (colours, coloured, behavioural), but never inside another word: 'laboratory' is not 'labor'.
- Not counted: -ise/-ize (both are British), practice/practise and licence/license (the noun is the same in both), programme/program (British computing uses 'program').
- When both British and American forms occur, that is one finding with a few examples and their counts.

**Why this way:** A word list only catches mixing in the words on the list. In the report this is one sentence with a few examples, never a list.

### X12 · Names and terms spelled the same way throughout

*Automated · optional.* Source: Added by the editorial team, from experience: 'Plos One' and 'PloS One' in one manuscript.

**The app:** Flags words that appear with different capitalisation (mHealth / Mhealth), ignoring the start of sentences and web and e-mail addresses; every term is its own reminder, with how often each form occurs. The manuscript itself is the reference, so no word list is needed.

**How the app checks this, step by step:**

- Reads every word of four letters or more in the main text, except the first word of each sentence (which always has a capital) and anything inside a web or e-mail address.
- Groups the words that are the same apart from capitals. A group is a finding when the forms differ in more than the first letter: 'mHealth' and 'Mhealth' are, 'Exercise' and 'exercise' are not.
- Every term is its own reminder, with how often each form occurs.

**Why this way:** Finds exactly this and nothing else, which is acceptable for a reminder.

### X13 · Typos: repeated words, unmatched brackets and quotation marks

*Automated · optional.* Source: Added by the editorial team: basic typos, if possible.

**The app:** Finds a word typed twice ('the the') and brackets or quotation marks opened but never closed, and quotations that open with a curly mark and close with a straight one; shows each with its passage, so it is quick to find.

**How the app checks this, step by step:**

- Finds a word typed twice in a row ('the the'), ignoring capitals; 'that that' and 'had had' are left out, because they can be correct.
- In each paragraph of the main text, pairs round brackets, square brackets and curly quotation marks (“ ”). The first one without its partner is a finding, with the passage after an opening mark or before a closing one. A straight mark (") closes an open curly “, and a curly ” closes an open straight mark: that quotation counts as closed, with one reminder that its two marks do not match. A straight mark on its own is left alone, because the same mark opens and closes. Single quotation marks are not checked (apostrophes).

**Why this way:** Finds these two kinds of typo with certainty and nothing else; they are optional reminders. A real spellchecker would come close to copy-editing, which this review is not.

## Integrity

### X02 · Plagiarism: text taken from other sources is quoted and cited

*Automated, then checked by a person · required.* Source: Added by the editorial team.

**The app:** Reads the plagiarism report from Turnitin that the editorial assistant imported with the version, and lists every passage it marks, in the order of the manuscript: the sentence from the Word file with the matched words marked, the section, the kind of match, the sources and the number of words. Matches of 15 words or fewer, and passages that are quoted and cited, are marked 'not a problem' by the app; the editorial assistant sees them all and can restore any of them. Without a Turnitin report this check does not apply to the version, and the report for the author(s) says nothing about plagiarism.

**The editorial assistant:** Did you go through the whole list, also the matches marked by the app? Dismiss what is not a problem, such as a standard phrase, a name or the authors' own preregistration; what stays becomes a point for the author(s).

**Look for:**

- A passage that is the authors' own earlier text (a preregistration, a preprint, an earlier paper of theirs): usually fine, if it is cited.
- Standard phrases and names that any paper in the field would use: 'in accordance with the Declaration of Helsinki', a scale's full name.
- A short match marked by the app that is still copied, for instance one sentence of a definition without its source: restore it.

**How the app checks this, step by step:**

- The editorial assistant uploads the manuscript to Turnitin (Tilburg University's licence) with fixed settings: compare against all source types; leave out the bibliography and quoted text; keep cited text and small matches; do not store the manuscript. Turnitin's report, downloaded as PDF, is imported with the version (materials/turnitin-vN.pdf).
- The app reads that PDF on this computer: the overall similarity, the settings Turnitin used, the list of sources, and every highlighted passage with its kind of match (not cited or quoted, missing quotations, missing citation, cited and quoted) and the numbers of its sources. A PDF it does not recognise is reported, and nothing is read from it.
- Each passage is looked for in the manuscript and then the title page, word for word (capitals and punctuation ignored), and shown in its whole sentence with the matched words marked, under the nearest heading. A passage that cannot be found is shown as Turnitin printed it.
- Passages of 15 words or fewer (the setting not_a_problem_up_to in review.toml), and passages that are quoted and cited, are marked 'not a problem' by the app. A passage the editorial assistant restores stays restored after Run again and in the next version.
- What stays becomes a point for the author(s), worded per kind of match: put it in quotation marks with a citation or in your own words; add quotation marks; or add the citation. The report gives no percentage and does not attach Turnitin's report.
- When Turnitin's settings differ from the fixed ones above, the full result says which, under Your check.

**Why this way:** Turnitin finds the matches; whether a match is a problem takes a person (a standard phrase, the authors' own preregistration). So every match is shown, and the editorial assistant goes through all of them, also those the app marked.

## Submission stage only

### G06 · Cover letter

*Not checked at this stage.* Source: The cover letter must describe the article type and provide a brief explanation why the topic of the paper falls within the scope of the journal.

**Why not:** Written for the editor's decision at submission. It does not go to the typesetters.

### G29 · Anonymised for double-blind review

*Not checked at this stage.* Source: Make sure that the manuscript is anonymised to ensure a double-blind review process.

**Why not:** Reversed at this stage: everything has to be restored (X01).

### G30 · Supplemental material: at most 10 files and 10 MB

*Not checked at this stage.* Source: Supplements will be published online as received from the author(s) without any conversion, testing, or reformatting.

**Why not:** The journal does not check supplements.

## Final read-through

### G28 · Free of textual errors

*Checked by a person · required.* Source: No language-editing is performed by the journal after acceptance, so make sure your manuscript is free from textual errors.

**The editorial assistant:** Skim the whole manuscript, and the title page, from start to finish. You do not need to read every sentence: the checks before this one covered most of it (see 'Already checked' under Your check). Look only for what no rule can find. Anything about a specific check goes under that check (use the Checks panel), so it lands in the right place in the report; anything else goes here.

**Look for:**

- Stand-ins the app could not know, anywhere in the text: 'our university', 'the X region', 'a hospital in [city]', '[Author's institution]', 'Author (2020)', 'Anonymous (2021)', '[reference removed for review]', '***'.
- Placeholders and notes left behind: 'add ref', 'check this', '(?)', 'Table X', 'n = ??', a remark to a co-author typed into the text.
- Something missing or garbled: a sentence that stops halfway, a paragraph that appears twice, a heading without text, an empty cell that should hold a number.
- Text that does not belong in the article: replies to the reviewers, 'as requested by Reviewer 2', a changed passage written out twice.

**Already checked, so no need to look again:**

- Language, style and spelling: this review is not copy-editing.
- Citations, the reference list, DOIs and links (X04, X03, G22, G21, X05).
- Figures and tables: numbering, mentions, callouts, captions, resolution and the figures themselves (X07, G23, G26, G24, G25, X06).
- Fonts, heading capitals, decimals and p-values (G02, G05, G19, G20).
- The title page, the statements and the usual stand-ins (G08 to G14, X01, X11).
- Tracked changes, comments, highlighting and broken cross-references (X08, X09, X10).

**Why this way:** Only a person skimming the whole text can spot what no rule foresees. Knowing what the checks already covered makes it a skim, not a deep read. Spelling and language remain the authors' responsibility.
