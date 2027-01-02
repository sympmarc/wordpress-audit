<!-- Part of WP Audit Skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

# Progress report

A short report for people who aren't technical: what has improved, what's next, and what's needed from them. It can be made at any time from the latest spreadsheet, and changes it only to merge ticks the owner approves.

**Ask first** (skip what's known; defaults in brackets):
1. Who will read it? A board or trustees / a director or manager / staff or volunteers / funders or members. [a board]
2. What period? Since the first audit / since the last report (ask its date) / a date range. [since the first audit]
3. How long? One page, or a fuller report with a section per area. [one page]
4. Should it say what's needed from the readers (a decision, budget, volunteer time)? [yes, if anything is]
5. Credit the people who did the work? Use the Owner column only with permission.

**First, the ticks in older copies** (staff often tick the copy they were sent): pick the latest with `find_audits.py`, then run `find_audits.py ticks check` on every copy of the site ("Ticks in older copies" in `references/spreadsheets.md`). If it finds changes, show them and ask; merge the approved ones with `find_audits.py ticks apply`, deliver that file too, and build the report from it. Say in the report, in one line, which copies ticks came from, and suggest telling everyone which file is current. `progress_report.py` warns (`older_copies_not_checked`) when copies beside the file haven't been checked since they were saved.

**Always run `progress_report.py` on that spreadsheet, and deliver the report as a file.** Its numbers come only from the script, never from search results or a chat summary.

```
python3 -I <skill folder>/scripts/progress_report.py "<Site> site cleanup audit YYYY-MM-DD.xlsx" --out progress.json [--since YYYY-MM-DD] [--chart trend.png] [--banner banner.png]
```

It gives the score and grade now (from today's ticks; whether capped), work done, High problems fixed out of those found, the grade and each area's grade at the start of the period and now, the check history, every fix in the period, open High items and the next Summary steps. Reading it:
- Only checks scored with the current rules are compared (`checks_with_earlier_scoring` counts the rest). With fewer than two, lead with work done and fixes, not a trend.
- `fixed_without_date_left_out` not zero: say some fixes had no date and were left out.
- `nothing_changed` true (nothing ticked, no step done, no re-check in the period): say so and suggest recording fixes first ("Recording fixes made elsewhere" in `references/spreadsheets.md`) or skipping the report; write it only if the owner still wants it.
- `new_in_period` (problems first found in the period, by area, with High and still-open counts): mention them in "What's next", naming new user accounts or plugins, so readers see the site changing as well as the fixes. Empty for a first audit.
- `lighthouse.pages` not zero: give the median and lowest page score in one line, and say Lighthouse scores live pages with automated checks while the Accessibility grade counts open problems, so they can differ.
- `score_now` is the one score in the report. If `score_note` isn't empty, the spreadsheet shows another number (`spreadsheet_shows`): say so in one plain sentence from the note, and suggest converting older spreadsheets ("Older spreadsheets" in `references/spreadsheets.md`).
- `limited` not empty: say so beside the score ("This score covers only part of the site: security wasn't checked."). Never present a limited score as a clean bill of health.
- **Accessibility** (`accessibility`, when the area was checked): a short section saying how many WCAG 2.1 AA criteria fail at A and AA, which ones in everyday terms ("some pictures have no description"), how many were partly or not checked, how many documents could become pages or need an archive review, and, with a deadline, how long is left. Always give `not_a_conformance_claim` in your own words: never say the site is compliant.

Weekly reports work from ticks alone: new problems, and proof that fixes worked on the site, come only from a re-check.

**Write it for the reader.**
- Open with one or two sentences: how much is done, how many urgent problems were fixed, and the grade now. "Since September, just over half of the work the audit found is done, including 9 of the 12 most urgent problems. The site's grade is a C, held there until the last two urgent problems are fixed."
- **What's better:** 3 to 6 points by what changed for visitors or the organization, not by tab. "Visitors no longer reach dead links from the menu"; "Forty photos now have descriptions for people who use screen readers".
- **What's next:** the top three open items in plain words, with why each matters.
- **What we need from you:** decisions, budget or time, if any, with a rough size.
- **How this is measured:** one or two sentences. The grade reflects the most serious open problems in the areas checked; work done is the share of everything found that's fixed, weighted by importance. Neither is a security guarantee, and some areas weren't checked (name them).
- A grade that went down: explain it (new problems found, checks added, a fix that didn't hold). Don't hide it.
- **Who does what** (`who_does_what`): unless `empty`, a short section: who holds each role (as of its last confirmation), the roles nobody holds in plain words ("Nobody is named for the hosting account. If something goes wrong with the server or backups, it isn't clear who can fix it."), for each person the steps done and still open, the services nobody holds the account for, and renewals in the next 60 days. If `empty`, one line suggesting the owner fill in the People tab. Leave out "How to reach" and notes for readers beyond the people who run the site.
- **Pages to check:** end with every page, post, event or product that changed in the period (`changed_pages`), each as a link with a few words on what changed:
  - `public` links: all of them, one line per page. A removed or unpublished page is still listed, saying the link should now lead nowhere or to its replacement.
  - `admin` links need a login: leave them out for readers beyond the people who run the site, or put them in a "For the web team" section if the owner wants.
  - `file` links, and anything about an open security problem: never.
  - A fix with no link (`fixes_without_link`): describe it. A long list: group it by area, and keep the one-page version to the 10 most important, noting the full list is in the spreadsheet.
  - Test the public links before saving and mark any that don't open as expected.
- Plain words, and explain any term you must keep:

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

**Keep it safe to forward.** Never name an open security weakness or the add-on or version it's in ("an urgent security update is pending"). Leave out staff account names and roles, customer or member details, links to private files and admin links. Describe fixed security problems in general terms.

**Visuals,** near the top, before the lists, from `visuals`:
- **Grade tiles:** a small table, one cell per area with its name, grade now and, if changed, the grade at the start ("C, was D"). Shade by grade (A and B green, C amber, D and F red, not checked gray) and always show the letter, so it reads in black and white and without color vision.
- **Work done:** `work_done_bar`, under the headline sentence, in its own font so the blocks line up.
- **Score over time** (three or more checks): rerun with `--chart trend.png` and insert it with `trend_alt` as alt text; if `chart` is empty, give `trend_text` as a line ("55 (D) → 62 (C) → 69 (C)").
Show only numbers already in the report: never a trend the numbers don't support, and with a single check, tiles and bar only.

**Banner.** Run the script with `--banner banner.png` too, and put the image at the very top, above the title, full width, with `banner.alt` as its alt text.

**Format.** A Word file that opens without the spreadsheet (use the Word or docx skill if there is one), or a PDF if the owner prefers; offer slides for a meeting. Keep the one-page version to one page. Check every number against `progress.json` before saving. End with the footer "Prepared with WP Audit Skill v<skill_version> by Marc D. Anderson, Sympraxis Consulting." (`skill_version` from the script), unless the owner asks to leave it out.

**Save it with the audit spreadsheets.**
- Name: `<Site> site progress report YYYY-MM-DD.docx` (or `.pdf`), with the spreadsheets' site name and today's date in the owner's time zone; the period goes in the report.
- In the spreadsheets' folder (or where the latest one came from; if unclear, ask), in Google Drive or another connected app if they're there.
- A report from today is overwritten: one per day. Never overwrite another day's report or an audit spreadsheet.
- If no folder can be reached, send the file and say where it belongs.
- Tell the owner where it went, whether it replaced one from today, and the period and baseline used.
