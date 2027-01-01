<!-- Part of WP Audit Skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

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
6. Before finishing, follow SKILL.md, section 6, then tell the owner what changed since last month: the grade and work-done change, how many items are new, still open and resolved (the build prints "New since last check", which is also on the Scorecard: name new user accounts, plugins and High rows first, since they may mean someone changed the site), and which were ticked but are still found. Point out anything that has been open for several months. Offer a progress report (references/progress-report.md) if the owner reports to anyone.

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
