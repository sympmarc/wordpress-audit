<!-- Part of the WordPress site cleanup audit skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

# Progress report


A short report that people who aren't technical can read: what has improved, what is next, and what is needed from them. It can be made at any time, from the latest spreadsheet. It does not change the spreadsheet.

**Ask first** (skip what is already known; defaults in brackets):
1. Who will read it? A board or trustees / a director or manager / staff or volunteers / funders or members. [a board]
2. What period? Since the first audit / since the last report (ask its date) / a date range. [since the first audit]
3. How long? A one-page summary, or a fuller report with a section for each area. [one page]
4. Should it say what is needed from the readers, such as a decision, budget or volunteer time? [yes, if anything is]
5. Should it credit the people who did the work? Use the Owner column only with permission.

**Gather the facts.** Use the latest spreadsheet, with this month's ticks. If there are several, pick it as in `spreadsheets.md` (Which spreadsheet to start from).

**Always run `progress_report.py` on the latest spreadsheet (picked with `find_audits.py`), and always deliver the report as a file.** Never write it from search results or as a chat summary: its numbers must come from the script.

```
python3 -I <skill folder>/scripts/progress_report.py "<Site> site cleanup audit YYYY-MM-DD.xlsx" --out progress.json [--since YYYY-MM-DD] [--chart trend.png]
```

It gives the overall score and grade now (from today's ticks, and whether it is capped), work done, high-priority problems fixed out of those found, the grade at the start of the period, each area's grade then and now, the history of checks, every fix in the period, the open high-priority items, and the next Summary steps. Only checks scored with the current rules are compared (`checks_with_earlier_scoring` says how many older ones were left out). With fewer than two such checks, lead with work done and fixes rather than a trend. If `fixed_without_date_left_out` is not zero, say that some fixes had no date and were left out of the period.

If `lighthouse.pages` is not zero, give the median and lowest page score in one line, and explain that Lighthouse scores each live page with automated checks while the Accessibility grade counts open problems, so the two can differ.

If `nothing_changed` is true, nothing was ticked, no Summary step was done and no re-check ran in the period. Say so, and suggest recording any fixes first (`record-fixes.md`) or skipping this report; write it only if the owner still wants it. `new_in_period` counts problems first found during the period (by area, how many High, how many still open): mention them plainly in "What's next", naming new user accounts or plugins, so readers see the site changing as well as the fixes. It is empty for a first audit.

**Accessibility** (`accessibility`, when the Accessibility area was checked): add a short section in plain words. Say how many WCAG 2.1 AA criteria are failing at level A and AA, which ones in everyday terms ("some pictures have no description"), how many were only partly checked or not checked, how many documents could become pages or need an archive review, and, with a deadline, how long is left. Always include `not_a_conformance_claim` in your own words: never say the site is compliant or meets the standard.

Weekly reports work from ticks alone: new problems, and confirmation that fixes worked on the site, come only from a re-check.

Use `score_now` as the one score in the report. If `score_note` is not empty, the spreadsheet itself shows a different number (`spreadsheet_shows`): say so in one plain sentence based on the note, so a reader who opens the spreadsheet isn't confused, and suggest converting older spreadsheets (see `spreadsheets.md`).

**Write it for the reader.**
- Open with one or two sentences: how much of the work is done, how many urgent problems were fixed, and the grade now. For example: "Since September, just over half of the work the audit found is done, including 9 of the 12 most urgent problems. The site's grade is a C, held there until the last two urgent problems are fixed."
- **What's better:** 3 to 6 points grouped by what changed for visitors or the organization, not by spreadsheet tab. For example: "Visitors no longer reach dead links from the menu"; "Forty photos now have descriptions for people who use screen readers"; "Old test pages that anyone could find have been removed."
- **What's next:** the top three open items in plain words, with why each matters.
- **What we need from you:** decisions, budget or time, if any, with a rough size.
- **How this is measured:** one or two sentences. The grade reflects the most serious open problems in the areas checked, and work done is the share of everything found that has been fixed, weighted by importance. Neither is a security guarantee, and some areas were not checked (name them).
- If a grade went down, explain it plainly: new problems were found, checks were added, or a fix did not hold. Do not hide it.
- Add a small chart of work done, or of the overall score, over time when there are three or more checks.
- **Pages to check:** end with a list of every page, post, event or product that changed in the period, each as a link with a few plain words on what changed, so a reader can open it and see for themselves. Use `changed_pages` from `progress.json`:
  - `public` links: list them all. One line per page, even if several fixes touched it.
  - A page that was removed or unpublished: still list it, and say the link should now lead nowhere or to its replacement. That is the check.
  - `admin` links (they need a login): leave them out of a report going beyond the people who run the site. For those readers, add them in a separate "For the web team" section if the owner wants it.
  - `file` links, and anything to do with an open security problem: never include them.
  - If a fix has no link (`fixes_without_link`), describe it without one. If the list is long, group it by area and keep the one-page version to the 10 most important, with a note that the full list is in the spreadsheet.
  - Test the public links before saving, and mark any that no longer open as expected.
- Use plain words, and explain any term you must keep:

| Instead of | Say |
|---|---|
| plugin | add-on |
| PHP, WordPress version | the software the site runs on |
| unlinked or orphaned page | a page visitors can't find from the menus or other pages |
| broken link, 404 | a link that leads nowhere |
| alt text | image descriptions for people who use screen readers |
| http / SSL | secure connection |
| card testing | fraudsters testing stolen card numbers through the shop |
| 5xx errors, fatal errors | times the site failed to load |

**Keep it safe to forward.** Reports get passed around. Do not name a security weakness that is still open, or the add-on or version it is in: say "an urgent security update is pending". Leave out staff account names and roles, customer or member details, links to private files, and admin links. Describe fixed security problems in general terms only.

**Visuals.** Readers take in a picture faster than a table of numbers, so open with three, from `visuals` in `progress.json`:
- **Grade tiles:** a small table with one cell per area, each holding the area name, its grade now and, if it changed, the grade at the start of the period ("C, was D"). Shade each cell by grade (A and B green, C amber, D and F red, not checked gray), and always show the letter, so the tiles still read in black and white and to someone who can't tell the colors apart.
- **Work done:** `work_done_bar`, a line of blocks with the percentage, under the headline sentence. Keep its font, so the blocks line up.
- **Score over time:** rerun the script with `--chart trend.png` and insert the image, with `trend_alt` as its alt text. If the chart can't be drawn (`chart` is empty: fewer than two checks, or no drawing library), give `trend_text` as a line instead ("55 (D) → 62 (C) → 69 (C)").
Put the visuals near the top, before the lists of fixes. They show only numbers already in the report: never let a chart suggest a trend the numbers don't support, and with a single check, show the tiles and the bar but no trend.

**Format.** Make a Word file the reader can open without the spreadsheet (use the Word or docx skill if one is available), or a PDF if the owner prefers. Offer slides if it will be presented at a meeting. Keep the one-page version to one page. Before saving, check every number against `progress.json`.

**Credit.** End the report with a small footer line: "Prepared with the WordPress site cleanup audit skill v<skill_version> by Marc D. Anderson, Sympraxis Consulting.", using `skill_version` from the script's output. Leave it out only if the owner asks.

**Save it with the audit reports.**
- Name the file with the date the report was run, and nothing else that varies: `<Site> site progress report YYYY-MM-DD.docx` (or `.pdf`), with the same site name as the audit spreadsheets. Use today's date in the owner's time zone, not the start or end of the period it covers; put the period in the report itself.
- Save it in the same folder as the audit spreadsheets. If that folder is not known, look where the latest spreadsheet came from; if it is still unclear, ask. If the spreadsheets are in Google Drive or another connected app, save it there beside them.
- If a progress report with today's date is already there, overwrite it: one report per day, the latest version. Never overwrite a report from another day, and never overwrite an audit spreadsheet.
- If no folder on the owner's computer or in a connected app can be reached, send the file and say where it belongs, with its name.
- Tell the owner where it was saved, whether it replaced an earlier report from today, and which period and baseline were used.

**Limited scores.** If the script's `limited` field isn't empty, say so beside the score in plain words, for example "This score covers only part of the site: security wasn't checked." Never present a limited score as a clean bill of health.
