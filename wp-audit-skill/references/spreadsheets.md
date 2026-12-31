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
