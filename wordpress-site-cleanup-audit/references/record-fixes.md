<!-- Part of the WordPress site cleanup audit skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

# Recording fixes made elsewhere

Fixes often happen outside the spreadsheet: in another chat, by staff, or by the host. This task ticks them off so the Scorecard, re-checks and progress reports know about them. It doesn't check the site, so it is quick and cheap.

1. Find the latest spreadsheet (see `monthly-recheck.md`, Which spreadsheet to start from). `record_fixes.py` refuses a file when a newer audit for the same site is beside it, so fixes don't go into a copy the next re-check won't use. If it refuses, record the fixes in the newer file; use `--not-latest-ok` only if the owner says that file is right.
2. Ask what was fixed, and roughly when. Pasted notes, an email or a summary from another chat all work.
3. List the open rows and match them to what the owner said:

```
python3 -I <skill folder>/scripts/record_fixes.py list "<Site> site cleanup audit YYYY-MM-DD.xlsx" --search "coupon"
```

   It prints one line per open row (tab, row, priority, item, problem). Search a few words at a time. Unused media is left out: tick those with a fresh export and a re-check.
4. Show the owner the matches, with the date fixed for each, and anything you couldn't match. Tick nothing until they agree. If something is only partly fixed, leave it open and say so.
5. Write the approved matches to `fixes.json` (`[{"tab": "Store and media", "row": 7, "date": "YYYY-MM-DD", "note": "Coupon deleted"}]`; use `"tab": "Summary"` for steps) and apply them:

```
python3 -I <skill folder>/scripts/record_fixes.py apply "<Site> site cleanup audit YYYY-MM-DD.xlsx" fixes.json "<Site> site cleanup audit YYYY-MM-DD.xlsx"
```

   Save over the same file: this records fixes in today's spreadsheet rather than starting a new audit. Notes go in the Notes column of Summary steps and are added to Evidence on other rows.
6. Recalculate the file (SKILL.md, section 5) and tell the owner the new grade and work done. Mention that a ticked row that is still found at the next re-check is unticked again, so ticking is safe.

If the spreadsheet was made by an earlier version of the skill, convert it first (`monthly-recheck.md`, Older spreadsheets).
