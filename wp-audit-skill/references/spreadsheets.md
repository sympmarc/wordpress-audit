<!-- Part of WP Audit Skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

# Audit spreadsheets: naming, finding, converting, delivering

Every task that reads or writes an audit spreadsheet (a new audit, a re-check, a progress report, fixing, recording fixes) follows this file.

## Filling in findings.json

Add the results of the other checks to `findings.json`, then fill in:

- `tabs`: each row has `priority`, `item`, `link`, `problem`, `fix`, `evidence` and `kind`, and optional `owner`. Tab names: Accessibility, Unlinked pages, Broken links, Drafts and private, User accounts, Plugins, Store and media, Unused media, Security and server, Other checks.
- `summary`: numbered steps in priority order, each with `priority`, `action`, `why`, `tab` (where the details are), and optional `kinds` (the kinds of row it covers), `owner` and `notes`. A step has the same priority as the most serious open rows it covers. Group related rows into one step; aim for 10 to 20. Usual order: confirm backup; security; privacy; money; server errors; legal pages; things visitors see broken; housekeeping. Move up whatever prompted the audit.
- `kind` names the problem in a few words, the same on every row with that problem ("Images missing alt text"). Rows of one kind are scored once, however many pages it affects. The script sets kinds; give your own rows one too.
- `priorities_reviewed`: true once you have reviewed the priorities (below); while it is false, the grades are marked provisional.
- `area_status`: for each tab, Checked, Partly checked, Not checked, Not applicable or Handled by host (only the first two are graded). Tabs left out count as Checked if they appear in `tabs`, otherwise Not checked. An area that was not checked must not get an A.
- **A check you could not do is not a row.** "Security scan: not checked" belongs in `coverage` with status Not checked, not as a High row.
- `coverage`: one row for every check in `references/checks.md`, with `check`, `status` (Checked, Partly checked, Not checked, Not applicable, Handled by host) and `note`.
- Checks that passed go in `coverage` with a short note, never as rows on a problem tab.
- `outside_review` (optional): true for someone else's site, reviewed from outside.
- `site_size` (optional): `{"pages": 223, "posts": 41, "media": 312, "other": {"event": 12}, "source": "the public page list", "not_counted": "media", "sampled": 7}`, any of them. Without it, the build counts from the export. Either way the What was checked tab starts with a Site size row.
- `site_notes` (optional): one or two short lines shown beside the grade, such as "Dormant: the grade says little about this site" or "Private site: priorities reflect harm now".
- `lighthouse` (optional): Lighthouse accessibility scores for live pages, each with `page`, `link`, `score` (0-100), `date` and `issues`. They go on a Page scores tab, with the median and lowest beside the grades.
- `accessibility_deadline`, `hand_checks` and `wcag_checked` (optional): a legal or other deadline, the hand checks on live pages, and criteria checked fully. See `accessibility.md`. A row may also carry `wcag` (a list of criteria) to name what it fails.
- `first` on a summary step (optional): lets that one step lead whatever its priority. Only for the dormant-site decision in `checks.md`.

**In Microsoft 365 Copilot Chat** a changed file can't be saved over its original. Deliver each result as a new file in Documents > Copilot > Created, named `<original name> updated YYYY-MM-DD.xlsx` (a rebuild: the audit's name and today's date) unless that name is taken, with its link, never a `sandbox://` one. Save only the finished, verified file: build and recalculate in your working space, and never save the untidied first build or another copy beside it.

## Naming and saving

**File names.** Every audit spreadsheet, first or later, is named `<Site> site cleanup audit YYYY-MM-DD.xlsx`:
- `<Site>` is the name earlier audits of that site already use (`Brownell Library`, `LCHS`), the same every time. For a first audit, use the site's address without `www.` and without `.wordpress.com` (`sympmarc.com`, `teamsthursdayne`), unless the owner gives a name. Progress reports use the same `<Site>`. The folder, if you make one, is named for the full address (`teamsthursdayne.wordpress.com`).
- The date is the day the audit was run, in the owner's time zone.
- Save it once, in the folder from question 5. If that day's file already exists, ask before replacing it, and never replace it with a run that checked less: add what is different to the new name (`... YYYY-MM-DD export only.xlsx`). Never overwrite a file from another day, and never save numbered copies (" 1", " 2").
- Older files keep their names. To pick the file to work from, compare them by content with `find_audits.py` (see Which spreadsheet to start from, below), never by name.

## Starting fresh

When the owner picks Start fresh for a site with earlier audits:
1. Ask, then move the earlier spreadsheets and progress reports into an `Earlier audits` subfolder of the same folder. Never delete them. If you can't move files, ask the owner to. `find_audits.py` skips that subfolder, so later re-checks only see the new audit.
2. Ask whether to keep the score history. If yes, add `--keep-history "OLD.xlsx"` (the latest earlier audit) when building: its History rows are copied, and the new row is marked "Fresh start", so the score-over-time chart carries on. If no, the new audit starts as a first check.
3. Run a full audit as usual. If an audit already exists from today, ask before replacing it; never save a second file for the same day.

## Recalculating and delivering

On a big site (over 100 possibly unused files), the Unused media tab has one row per upload folder, and the build script saves the full list as `<Site> unused media YYYY-MM-DD.csv` beside the spreadsheet. Deliver both. At the first re-check after the switch, the old one-per-file rows are combined into the folder rows, not counted as fixed.


**Recalculate the file before sending it.** openpyxl saves formulas without results, so previews show every score as 0 until the file is opened in Excel. Recalculate with LibreOffice into a separate folder, and send that copy:

```
soffice --headless --convert-to xlsx --outdir recalculated "<Site> site cleanup audit YYYY-MM-DD.xlsx"
```

Then run `build_workbook.py --tidy-recalculated recalculated/<file>.xlsx`: LibreOffice writes a chart ID that Excel's file checks reject, and this fixes it in place. Check that it worked: opened with openpyxl and `data_only=True`, the Scorecard's Overall score (B4) holds a number, not None. If LibreOffice is not available, say so: Excel works the scores out on opening, but previews may be blank until then. Take the grade from what `build_workbook.py` prints.

**Deliver that file itself.** First run `python3 -I <skill folder>/scripts/build_workbook.py --verify findings.json FILE.xlsx`. Never rebuild, shorten or edit it afterwards; ticks and scores depend on its exact symbols. If something is wrong, fix `findings.json` and build again. When it says a tab's High rows have no High step, or the steps are out of order, run `build_workbook.py --suggest-steps findings.json SUGGESTED.json`: it adds the missing High steps and puts the open steps in priority order. Reword the added steps so they say what to do, then build from that file and verify again. Name the rebuilt file with today's date, so it isn't mistaken for the file it came from. To check a spreadsheet that already exists (asked whether it's ready to deliver, with no new export), first turn it back into findings with `convert_workbook.py AUDIT.xlsx findings.json`, then run the same check. Always run these scripts on the file itself; never judge readiness from what search shows of it. In Copilot Chat every save makes another copy (" 1", " 2"), so build and recalculate in a temporary folder, save only the final file, and name any extra copies to delete. Never give a partial file the audit's name. If it can't be saved where the owner asked, use this assistant's normal save location or a download, and say where to move it. If it can't be delivered, say so; the audit isn't finished. Microsoft 365 Copilot Chat may run its own file check afterwards and report `XLSX_FORMULA_INVALID` on the Scorecard or Summary without naming a cell. Those formulas use only functions Excel has had since 2007 (IF, SUMIFS, COUNTIF, IFERROR, SUMPRODUCT), so when `--verify` has passed, say the skill's check passed and the warning names no formula; don't call the file unready because of it. Suggest opening it in Excel to confirm, and never accepting an offer from Excel to repair it.

**openpyxl.** The build script needs it; if it isn't installed, the scripts use the copy bundled in the release ZIPs. If `build_workbook.py` can't run at all, see Without the build script, below. For Google Sheets, upload the Excel file; don't write cells one by one. If the owner has an audit spreadsheet already, update it and keep their ticks, owners and notes.

## Which spreadsheet to start from

Copies pile up: renamed files, a copy in another folder, an older audit beside a newer one. Before a re-check, a progress report, recording fixes or working through fixes, find the right one by what's inside it, not by its name or modified date.

1. Gather every audit spreadsheet in the owner's audit folder, and any other folder they mention. Copilot Chat saves its own in OneDrive Documents > Copilot > Created, so look there too. With a cloud drive connector, list the folder and download each one.
2. Run `python3 -I <skill folder>/scripts/find_audits.py FOLDER` (or the files themselves). It searches the folder, and skips anything in an `Earlier audits` subfolder and Excel's `~$` lock files. If the folder holds audits of more than one site, it gives the file to work from for each site: use the one for the site being audited, ask if that isn't clear, and don't mention the others. It lists each file's site, recorded date, steps done, rows ticked and layout, newest first, and says which to work from.
3. Act on its warnings. If two files for the same site record the same date, show the owner both and ask which to use. Point out mistyped names (`.xlsx.xlsx`, `..xlsx`) and stray copies, and suggest renaming or deleting them, but never do either yourself.
4. Then check the older copies for ticks the chosen file lacks (next section).

## Ticks in older copies

A shared audit can keep being ticked after a newer one exists: people keep using the copy they were sent. So **every time** you work from an audit (a re-check, fixes, recording fixes, a progress report, or a new audit when there are earlier ones), check all the older audits of the same site first, including those in `Earlier audits`:

```
python3 -I <skill folder>/scripts/merge_ticks.py check NEWEST.xlsx FOLDER [FOLDER ...] --out changes.json
```

If bringing the files into your working space lost their folders (Microsoft 365 Copilot Chat copies them into one flat folder), add `--set-aside` with the name of each file that was in `Earlier audits`, here and for `find_audits.py`; check the owner's folder listing for which ones they were. Never say a file was outside `Earlier audits` because the copies sit side by side.

It reads only. For each older file it says whether it was skipped (not saved since the last check: every `.xlsx` records when it was saved, and the newest audit remembers each older file's saved time on a hidden tab), checked with nothing new, or has changes: rows ticked done, fixed dates, owners and notes that the newest lacks. Rows are matched by what they say, not their row number, so an older file with the same number of ticks on different rows is still caught.

- Say in a line which older files were checked, skipped or had changes.
- Show the changes and ask before merging. Changes marked **ask** (the newest audit found that problem again) or **set aside** (from `Earlier audits`, after Start fresh) need the owner's word for each. An owner that differs is never replaced; mention it. Changes with no matching row in the newest audit can't be merged; list them so the owner can check whether they still apply.
- Remove from `changes.json` any change the owner doesn't want (keep its `files` list whole), then `python3 -I <skill folder>/scripts/merge_ticks.py apply NEWEST.xlsx changes.json NEWEST.xlsx`. It fills in only blanks in the newest file, records every file listed as checked, and never changes an older file. Recalculate and deliver as above.
- Run it even when nothing seems to have changed: a quick check costs little, and only it knows which files were saved since. Then suggest telling everyone which file is current, so the older copies stop being used.

## Older spreadsheets

The merge script and `record_fixes.py` stop if the file was made by an earlier version of the skill, and the progress report says so.
- If it has a Scorecard and its tabs have Item and Priority columns (no Kind column, or a points-based Scorecard), run `python3 -I <skill folder>/scripts/convert_workbook.py OLD.xlsx findings.json`. Add `--info "Item prefix|..."` for notes and passed checks that should not count as problems. It keeps ticks, owners, dates, Summary steps, Archive and History, gives rows a kind, and moves "Not yet checked" rows to What was checked. Show the owner what it reports, build with `build_workbook.py`, then merge this month's results into the new file.
- If it has no Scorecard, or its tabs lack Item and Priority columns, convert it by hand: read each tab, write every finding into `findings.json` with a priority, kind and Done state (ticked or marked done becomes `"done": true`), carry Summary steps over the same way, and mark notes and passes as Info. Then build as in SKILL.md, section 5, and name, recalculate and deliver it as above.
- Either way, tell the owner the file was converted, and that its grades start from this check.

## Without the build script

Only when `build_workbook.py` can't run at all (no openpyxl, installed or bundled). A problem saving or sending a finished file is not a reason to do this.

Build the same tabs and columns with your own spreadsheet tools, including every row in `findings.json`. Take the grades from `scripts/scoring.py`, write them as values, and replace the line under the Scorecard title with "Grades as of YYYY-MM-DD; they won't change as items are ticked until the file is rebuilt with build_workbook.py". Tell the owner.

# How the Scorecard grades a site

The first tab is a **Scorecard** (rules in `scripts/scoring.py`, explained on the tab):
- **Area grades** come from the worst open problems, counting each kind once: F for two or more kinds of high-priority problem, D for one, C for three or more kinds of medium problem, B for one or two, A for only low ones. Info rows never count. Areas not checked show a dash.
- **Overall score** averages the area grades (A 95, B 85, C 72, D 55, F 35), with Security and server counted double, Store and media 1.5 times, and Drafts and private and Unused media half. While urgent security, money or privacy problems are open (high-priority kinds in User accounts, Store and media, Security and server or Other checks), it is held at 69 (C) for one or two and 54 (D) for three or more. Overall grade: A 90+, B 78+, C 63+, D 45+, F below.
- **Work done** is the share of all problems found, weighted by importance, that has been fixed or archived. Archived rows count with the same kind of problem on their original tab, so moving fixed rows to the Archive at a re-check doesn't change it. It moves with every fix, even on a long list, so use it to show progress; use the grade to show where the site stands.
- It also shows how many areas and checks were covered, the open problems, and the urgent count. After a monthly re-check it shows last month's grades.

Everything is a formula, so grades and work done update as the owner ticks items Done. Do not describe the grade as a security rating or a guarantee: it only reflects what was checked.

**Visuals.** Grades are shaded (A and B green, C amber, D and F red). A bar beside Work done fills one block per 5% fixed. Under the area table, one chart shows the share of each area's problems fixed and still open, weighted by importance like Work done (its figures are in hidden columns L to N; an area with no bar is labelled "nothing to fix" or "not checked"), and another plots the overall score at each check from the History tab (it appears after the second check). The bar and the progress chart change as items are ticked; the trend changes at each re-check. Describe them from the same numbers when asked.

**Page scores.** If Lighthouse accessibility scores were recorded, a Page scores tab lists each live page's score, and the Scorecard shows the median and lowest under the area table. Lighthouse scores each page with automated pass-or-fail checks; the Accessibility grade counts open problems across the site, including low-priority ones on pages waiting to be unpublished. So a site can have high page scores and a low Accessibility grade. Neither is a compliance review.

**Limited.** When Security and server wasn't checked (Handled by host is fine), fewer than half the areas that apply were graded, or it's an outside review of public pages, a "Limited" line appears beside the score saying why. The score itself is worked out the same way, so audits stay comparable; Limited only says how much to read into it. The summary across sites and the progress report say so too. Set `outside_review: true` in findings.json for an outside review. When an outside review couldn't read the site's content (its public lists are closed), set `content_checked: false` (or give `site_size` with no pages or posts): the Scorecard then shows no score or grade, only the findings, because a few sampled pages can't carry one.

# Monthly re-check

The goal is one spreadsheet that stays current: same tabs, ticks and notes kept, new problems added, fixed ones cleared away.

Start from the latest spreadsheet: see `spreadsheets.md`, Which spreadsheet to start from. If the merge says the file was made by an earlier version, convert it first (`spreadsheets.md`, Older spreadsheets).

## Steps

1. Get the latest audit spreadsheet and a fresh export. Check the older copies for ticks it lacks and merge the approved ones first (`spreadsheets.md`, Ticks in older copies), so the re-check starts from every fix anyone recorded. Save the new one as `<Site> site cleanup audit YYYY-MM-DD.xlsx`, dated today (see `spreadsheets.md`, Naming and saving). Never overwrite a file from another day.
2. Ask, if not already answered, what to do with resolved items:
   - **Archive** (default): move them to an Archive tab, with the date and how each was resolved. Keeps a record of the work done.
   - **Purge:** delete them. Shorter file, no history.
   - **Keep:** leave them on their tab, ticked. Useful when the owner wants to see this month's fixes before they go.
3. Run the checks again with the same scope, unless the owner wants changes. Write the new results to `findings.json` as in SKILL.md, section 5. Include every rechecked tab, even with no rows (`"Plugins": []`): a tab left out is treated as not rechecked, and its open rows stay as they were. For a partial re-check, `findings.json` needs only the rechecked tabs and their What was checked rows: the merge keeps the Summary steps, What was checked rows and area statuses it isn't given, marking kept checks with the date they were last done. Pass a new `summary` only when the steps should change, and include every step that still applies (the merge says how many it would drop).
4. Merge, then build:

```
python3 -I <skill folder>/scripts/update_workbook.py "LATEST AUDIT.xlsx" findings.json merged.json --resolved archive
python3 -I <skill folder>/scripts/build_workbook.py merged.json "<Site> site cleanup audit YYYY-MM-DD.xlsx"
```

   `http://` links are now one row for the whole site. Rows for single pages in an older file are combined into it, not counted as resolved.

   Then recalculate and deliver the new file as `spreadsheets.md` describes.

   The merge keeps Done, Owner, Date fixed, Notes and First found for anything found again. It treats rows that are ticked, or no longer found on a rechecked tab, as resolved. If a row was ticked but the problem is still there, it unticks it and says so in Evidence.
5. Rewrite the Summary for this month: drop steps that are finished, add new ones, and re-order by priority. Steps whose wording is unchanged keep their ticks and notes.
6. Before finishing, follow SKILL.md, section 6, then tell the owner what changed since last month: the grade and work-done change, how many items are new, still open and resolved (the build prints "New since last check", which is also on the Scorecard: name new user accounts, plugins and High rows first, since they may mean someone changed the site), and which were ticked but are still found. Point out anything that has been open for several months. Offer a progress report ("Progress report" in `references/reports.md`) if the owner reports to anyone.

"No longer found" is not proof of a fix. A page can drop out of the results because the check changed or the export was incomplete. If the export or access is narrower than last month, say so and keep those rows instead of resolving them (leave the tab out of `findings.json`).

What the merge keeps for you (read its counts before building):
- **Priorities:** a row found again keeps the priority it was reviewed to, unless the new one is High ("priorities kept", "priorities raised"). New rows of a kind already in the spreadsheet start at that kind's usual reviewed priority and say so in Evidence. The priority review then only needs to cover new kinds and rows that changed.
- **Checked and found fine:** a row ticked Done with evidence starting "Tested ... works" (or saying "not a problem") stays closed when the script finds it again, and goes to the Archive as "Checked, not a problem". Use that wording when a lead turns out to be a false result, rather than deleting the row.
- **Found by hand:** open rows on Accessibility, Broken links, Unlinked pages, Unused media or Drafts that the script couldn't have made are kept open and listed. Confirm each with the owner: still true, fixed, or gone.
- **Rule changes:** when the spreadsheet came from an earlier version and a check changed since, rows that check no longer finds go to the Archive as "No longer found (the check changed since ...)", not counted as resolved.
- **History:** the last check's row is updated to the score it ended at, with the fixes ticked since it was built.

## When to re-check

Monthly suits most sites: plugins go out of date, links break, and new pages go up unlinked. Suggest a re-check sooner after a big change: a PHP or WordPress upgrade, a redesign, a move to a new host, or several plugins added or removed; a security scare or edits nobody recognizes; or before a launch, fundraising drive or event that brings more visitors. On a busy store, failed orders and coupons can be checked weekly while the rest stays monthly.

More frequent full runs rarely help a small site: little changes in a week, fixes take time, each run costs usage and a fresh export (so an unattended run can only redo checks that use connected tools), and urgent problems such as downtime or malware need the host's or Jetpack's monitoring rather than an audit.

**Accessibility:** the merge keeps the accessibility deadline and the last hand checks unless this check sets new ones. Redo the hand checks on pages that changed, and tell the owner which criteria changed since the last check.

# Fixing things


Start from the latest spreadsheet (if there are several, see `spreadsheets.md`, Which spreadsheet to start from). Ask which steps to work on, then go one step or one batch at a time: say exactly what will change, get approval, make the change, check the live page.

- Confirm a recent backup before the first change and before any bulk deletion. Published edits go live immediately.
- **PHP, WordPress or major plugin updates:** try them on a staging site first. If staging breaks after a PHP update, deactivate plugins one at a time there to find the cause, then update, replace or remove that plugin before changing the live site. After a live change, confirm the version, load key pages, reread the error log, and ask the owner to test checkout and forms.
- **Unlinked or old pages:** unpublish before deleting, and add a redirect if the address may be bookmarked or printed.
- **Alt text:** saving it in the Media Library does not update most images already placed in content. Edit those pages too. Work in approved batches of about 20, and do not guess who is in a photo.
- **Unused media and plugins:** remove in small batches and check the site after each.
- **Saving a post can change its web address.** WordPress gives a post a new slug when another item, even a draft copy, already has the same one ("-2" is added), and may rewrite slugs with encoded characters (`%e2%80%93`). Note each post's slug before saving, compare it with the one returned, and put it back if it changed: rename the other item's slug first if they clash. Say in the note if an address changed and whether the old one still redirects.
- **Theme-level fixes:** don't edit the theme's own files, which updates overwrite. Read the template to see what it already does, then use a child theme, the Site Editor or a small must-use plugin, and tell the owner the file's name so it can be removed if the theme changes.
- **Record every fix on the Summary tab:** tick Done, fill in Date fixed and add a short note. If a fix was not on the list, add a step for it. Tick the matching rows on the detail tab as well.
- **Adding a row or step, or changing a priority, mid-session:** edit the findings, then rebuild today's file with `build_workbook.py findings.json "SAME.xlsx" --keep-ticks "SAME.xlsx"`. It carries over Done, Date fixed, Owners and notes by what each row says, not its row number, so ticks made earlier in the session aren't lost.

## When the owner has to paste a fix

Some fixes can't go through a connection (no write access, or the connector refuses the post: a link that looks like a key or password, such as a Power BI embed, can be blocked; tell the owner and give the steps below, never try to get around the block). Pasting HTML is where posts get damaged: pasted into the visual view, the markup is saved as text that visitors see, and saving a classic post from the visual view can rewrite the rest of it (code samples in `[sourcecode]` shortcodes get wrapped in `<pre>` tags). An old post may have no earlier revision to go back to.

1. **Save a copy of the post's raw content first** (from the connection or the export), so it can be compared and put back.
2. **Say how to reach the code view:** in the block editor, Options (⋮, top right) > Code editor; in the classic editor, the Code tab above the text box (Text on older versions). Say to use the menu or tab rather than a keyboard shortcut.
3. **Give the exact text to find and the exact replacement.** For a post with shortcodes or code samples, give the whole corrected post as a file to paste over everything in the code view.
4. **Warn:** paste only in the code view, save (Update) before switching back, and don't switch to the visual view on a classic post with code samples.
5. **Read it back:** fetch the post again, compare it with the saved copy (only the intended lines should differ), and check the live page.

At the end of a fix session, record what was done in the latest spreadsheet straight away with `record_fixes.py` (see `record-fixes.md`), so the next re-check and progress report know about it.

# Recording fixes made elsewhere

Fixes often happen outside the spreadsheet: in another chat, by staff, or by the host. This task ticks them off so the Scorecard, re-checks and progress reports know about them. It doesn't check the site, so it is quick and cheap.

1. Find the latest spreadsheet (see `spreadsheets.md`, Which spreadsheet to start from). `record_fixes.py` refuses a file when a newer audit for the same site is beside it, so fixes don't go into a copy the next re-check won't use. If it refuses, record the fixes in the newer file; use `--not-latest-ok` only if the owner says that file is right.
2. Ask what was fixed, and roughly when. Pasted notes, an email or a summary from another chat all work.
3. List the open rows with the script, and match them to what the owner said. Run it before showing any row, even when the owner names one ("the first broken link"): don't read rows from the file yourself, because the script leaves out rows already ticked and merged:

```
python3 -I <skill folder>/scripts/record_fixes.py list "<Site> site cleanup audit YYYY-MM-DD.xlsx" --search "coupon"
```

   It prints one line per open row (tab, row, priority, item, problem). Search a few words at a time. Unused media is left out: tick those with a fresh export and a re-check.
4. Show the owner the matches, with the date fixed for each, and anything you couldn't match. Tick nothing until they agree. If something is only partly fixed, leave it open and say so.
5. Write the approved matches to `fixes.json` (`[{"tab": "Store and media", "row": 7, "date": "YYYY-MM-DD", "note": "Coupon deleted"}]`; use `"tab": "Summary"` for steps) and apply them:

```
python3 -I <skill folder>/scripts/record_fixes.py apply "<Site> site cleanup audit YYYY-MM-DD.xlsx" fixes.json "<Site> site cleanup audit YYYY-MM-DD.xlsx"
```

   Save over the same file: this records fixes in today's spreadsheet rather than starting a new audit. **In Microsoft 365 Copilot Chat** a file can't be saved over: name the output `<original name> updated YYYY-MM-DD.xlsx` and keep that name when you save it to Documents > Copilot > Created (see "Recalculating and delivering" above). Don't move or rename it back to the original name.

   Notes go in the Notes column of Summary steps and are added to Evidence on other rows. Use only what the owner said (how it was fixed, who did it); if they said nothing, leave `note` out rather than writing one.
6. Recalculate the file (SKILL.md, section 5) and tell the owner the new grade and work done. If recalculating isn't possible, say the Scorecard updates when the file is opened in Excel, not that the scores are out of date. The original file is meant to stay as it was. Mention that a ticked row that is still found at the next re-check is unticked again, so ticking is safe.

If the spreadsheet was made by an earlier version of the skill, convert it first (`spreadsheets.md`, Older spreadsheets).
