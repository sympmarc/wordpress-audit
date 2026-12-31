<!-- Part of WP Audit Skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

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

   Save over the same file: this records fixes in today's spreadsheet rather than starting a new audit. **In Microsoft 365 Copilot Chat** a file can't be saved over: name the output `<original name> updated YYYY-MM-DD.xlsx` and keep that name when you save it to Documents > Copilot > Created (`spreadsheets.md`). Don't move or rename it back to the original name.

   Notes go in the Notes column of Summary steps and are added to Evidence on other rows. Use only what the owner said (how it was fixed, who did it); if they said nothing, leave `note` out rather than writing one.
6. Recalculate the file (SKILL.md, section 5) and tell the owner the new grade and work done. If recalculating isn't possible, say the Scorecard updates when the file is opened in Excel, not that the scores are out of date. The original file is meant to stay as it was. Mention that a ticked row that is still found at the next re-check is unticked again, so ticking is safe.

If the spreadsheet was made by an earlier version of the skill, convert it first (`spreadsheets.md`, Older spreadsheets).
