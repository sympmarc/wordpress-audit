<!-- Part of the WordPress site cleanup audit skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

# Monthly re-check


The goal is one spreadsheet that stays current: same tabs, ticks and notes kept, new problems added, fixed ones cleared away.

## Which spreadsheet to start from

Copies pile up: renamed files, a copy in another folder, an older audit beside a newer one. Before a re-check, a progress report, recording fixes or working through fixes, find the right one by what's inside it, not by its name or modified date.

1. Gather every audit spreadsheet in the owner's audit folder, and any other folder they mention. Copilot Chat saves its own in OneDrive Documents > Copilot > Created, so look there too. With a cloud drive connector, list the folder and download each one.
2. Run `python3 -I <skill folder>/scripts/find_audits.py FILE.xlsx [FILE.xlsx ...]`. It lists each file's site, recorded date, steps done, rows ticked and layout, newest first, and says which to work from.
3. Act on its warnings. If two files for the same site look current (same date, or an older one with more ticks), show the owner both and ask which to use, or offer to copy the missing ticks and notes across with `record_fixes.py`. Point out mistyped names (`.xlsx.xlsx`, `..xlsx`) and stray copies, and suggest renaming or deleting them, but never do either yourself.

## Steps

1. Get the latest audit spreadsheet and a fresh export. Save the new one as `<Site> site cleanup audit YYYY-MM-DD.xlsx`, dated today (see SKILL.md, section 5, File names). Never overwrite a file from another day.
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

   Then recalculate the new file as described in SKILL.md, section 5 before sending it.

   The merge keeps Done, Owner, Date fixed, Notes and First found for anything found again. It treats rows that are ticked, or no longer found on a rechecked tab, as resolved. If a row was ticked but the problem is still there, it unticks it and says so in Evidence.
5. Rewrite the Summary for this month: drop steps that are finished, add new ones, and re-order by priority. Steps whose wording is unchanged keep their ticks and notes.
6. Before finishing, follow SKILL.md, section 6, then tell the owner what changed since last month: the grade and work-done change, how many items are new, still open and resolved, and which were ticked but are still found. Point out anything that has been open for several months. Offer a progress report (references/progress-report.md) if the owner reports to anyone.

**Older spreadsheets.** The merge script stops if the latest file was made by an earlier version of the skill.
- If it has a Scorecard and its tabs have Item and Priority columns (no Kind column, or a points-based Scorecard), run `python3 -I <skill folder>/scripts/convert_workbook.py OLD.xlsx findings.json`. Add `--info "Item prefix|..."` for notes and passed checks that should not count as problems. It keeps ticks, owners, dates, Summary steps, Archive and History, gives rows a kind, and moves "Not yet checked" rows to What was checked. Show the owner what it reports, build with `build_workbook.py`, then merge this month's results into the new file.
- If it has no Scorecard, or its tabs lack Item and Priority columns, convert it by hand: read each tab, write every finding into `findings.json` with a priority, kind and Done state (ticked or marked done becomes `"done": true`), carry Summary steps over the same way, and mark notes and passes as Info. Then build as in SKILL.md, section 5.
- Either way, tell the owner the file was converted, and that its grades start from this check.

"No longer found" is not proof of a fix. A page can drop out of the results because the check changed or the export was incomplete. If the export or access is narrower than last month, say so and keep those rows instead of resolving them (leave the tab out of `findings.json`).

## When to re-check

Monthly suits most sites: plugins go out of date, links break, and new pages go up unlinked. Suggest a re-check sooner after a big change: a PHP or WordPress upgrade, a redesign, a move to a new host, or several plugins added or removed; a security scare or edits nobody recognizes; or before a launch, fundraising drive or event that brings more visitors. On a busy store, failed orders and coupons can be checked weekly while the rest stays monthly.

More frequent full runs rarely help a small site: little changes in a week, fixes take time, each run costs usage and a fresh export (so an unattended run can only redo checks that use connected tools), and urgent problems such as downtime or malware need the host's or Jetpack's monitoring rather than an audit.
