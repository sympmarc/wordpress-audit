<!-- Part of the WordPress site cleanup audit skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

# Monthly re-check


The goal is one spreadsheet that stays current: same tabs, ticks and notes kept, new problems added, fixed ones cleared away.

1. Get the latest audit spreadsheet and a fresh export. Save the new one as `<Site> site cleanup audit YYYY-MM-DD.xlsx`, dated today (see SKILL.md, section 5, File names). Never overwrite a file from another day.
2. Ask, if not already answered, what to do with resolved items:
   - **Archive** (default): move them to an Archive tab, with the date and how each was resolved. Keeps a record of the work done.
   - **Purge:** delete them. Shorter file, no history.
   - **Keep:** leave them on their tab, ticked. Useful when the owner wants to see this month's fixes before they go.
3. Run the checks again with the same scope, unless the owner wants changes. Write the new results to `findings.json` as in SKILL.md, section 5. Include every rechecked tab, even with no rows (`"Plugins": []`): a tab left out is treated as not rechecked, and its open rows stay as they were.
4. Merge, then build:

```
python3 -I <skill folder>/scripts/update_workbook.py "LATEST AUDIT.xlsx" findings.json merged.json --resolved archive
python3 -I <skill folder>/scripts/build_workbook.py merged.json "<Site> site cleanup audit YYYY-MM-DD.xlsx"
```

   Then recalculate the new file as described in SKILL.md, section 5 before sending it.

   The merge keeps Done, Owner, Date fixed, Notes and First found for anything found again. It treats rows that are ticked, or no longer found on a rechecked tab, as resolved. If a row was ticked but the problem is still there, it unticks it and says so in Evidence.
5. Rewrite the Summary for this month: drop steps that are finished, add new ones, and re-order by priority. Steps whose wording is unchanged keep their ticks and notes.
6. Before finishing, follow SKILL.md, section 6, then tell the owner what changed since last month: the grade and work-done change, how many items are new, still open and resolved, and which were ticked but are still found. Point out anything that has been open for several months. Offer a progress report (references/progress-report.md) if the owner reports to anyone.

**Older spreadsheets.** If last month's file has no Scorecard, or its tabs lack Priority and Item columns, the merge script stops. Convert it: read each tab, write every finding into `findings.json` with a priority, kind and Done state (ticked or marked done becomes `"done": true`), carry Summary steps over the same way, and mark notes and passes as Info. Then build a fresh spreadsheet as in SKILL.md, section 5; this month's results are merged into that. Tell the owner the file was converted, and that its grades start from this check. If last month's file is current but has no Kind column, give its rows kinds in `findings.json` the same way, and treat last month's grades as approximate.

"No longer found" is not proof of a fix. A page can drop out of the results because the check changed or the export was incomplete. If the export or access is narrower than last month, say so and keep those rows instead of resolving them (leave the tab out of `findings.json`).
