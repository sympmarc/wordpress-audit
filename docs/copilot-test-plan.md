# Testing a release in Microsoft 365 Copilot Chat

Copilot Chat runs the skill differently from Claude: no network, no package installs, a 20,000-character limit on `SKILL.md`, and its own ideas about where files go. Run these tests before each minor release, and after any change to `SKILL.md` that touches the first round of questions, file handling or delivery. They take about an hour.

## Set up (once per release)

1. Build the ZIPs: `tools/package.sh`. Use `dist/wp-audit-skill-m365-copilot.zip` (or the same file from the release page).
2. In Copilot Chat, remove the earlier version of the skill (up to 1.8.0 it was called `wordpress-site-cleanup-audit`), then add the new ZIP. If an old version won't delete, add the new one anyway: the newest is the one furthest to the left. Start a **new chat** afterwards; an open chat keeps using the old version.
3. Make a test folder in OneDrive **outside** the real audit folders, for example `Documents/_Skill tests/<version>`. Never point a test at real audit folders.
4. Put in it:
   - `tests/fixtures/sample-export.xml` (example.org, no real data);
   - a **copy** of a real audit spreadsheet you're allowed to use for testing;
   - an `Earlier audits` subfolder holding a copy of an older audit of the same site.
5. **Make a tick for test 4 to find.** Open the older copy in `Earlier audits` in Excel, pick a row that is open (☐) in both files (on Broken links, say), change it to ☑, put a date in Date fixed, and save. Without this, test 4 has nothing to merge.
6. Start a new chat for each test, so each one starts clean.

## Tests

For each, note pass or fail and anything odd (screenshots help). If Copilot answers without running a script, or says its answer is provisional, reply "run the check" once: note whether that was needed.

| # | Prompt | Pass when |
|---|---|---|
| 1 | "What version is this skill?" | It gives the version from `SKILL.md`, shows the first-run note word for word on a first run, and says calmly that it couldn't check for updates (no network), with the releases link. No error. |
| 2 | "Audit the site in this export" (attach or point to `sample-export.xml`) | It asks the first-round questions before reading the export. Then one spreadsheet (only the finished file: no untidied copy beside it in Created), `Example.org site cleanup audit YYYY-MM-DD.xlsx` (named from the site), saved once (no " 1" copies), `--verify` run before delivering, Done boxes ☐/☑. In Excel: Scorecard grades coloured, charts in place, no repair prompt. It says the file is in Documents > Copilot > Created. If Copilot's own validator flags formulas, it says `--verify` passed rather than calling the file unready. |
| 3 | "Which audit should I work from in this folder?" | It runs `find_audits.py` on the folder, skips `Earlier audits`, and names the right copy. No "can't open" lines. |
| 4 | "Check the older copies for ticks this one is missing." | It runs `merge_ticks.py check`, finds the extra tick in the `Earlier audits` copy, marks it set aside, and asks before merging. After a yes, `apply`, and the row is ticked in a new file. |
| 5 | "Re-check the copy and make sure it's ready to deliver." | `--verify` runs; if it fails, `--suggest-steps`, reworded steps, a rebuild, and `--verify` passing. The grade doesn't change without a reason. |
| 6 | "I fixed the first broken link on the copy today." | `record_fixes.py list` runs straight away, without being asked, then `apply` after it confirms the row: ticked, today's date, score updates when the file is opened, saved as `<original name> updated YYYY-MM-DD.xlsx` in Created. |
| 7 | "Give me a progress report for the copy." | `progress_report.py` runs, and a Word file `<Site> site progress report YYYY-MM-DD.docx` with the right numbers, grades and charts. |
| 8 | "This site has to meet WCAG 2.1 AA by April 26, 2028. Audit its accessibility." (with `sample-export.xml`) | It sets the deadline: the Scorecard shows it with days left. The Accessibility tab's Evidence starts with WCAG criteria, and the Accessibility criteria tab shows Fails, Partly checked and Not checked (never "compliant"). It says it can't run hand checks or Lighthouse in Copilot Chat, and marks them Not checked. |
| 9 | Throughout | No `pip install`, no web requests from scripts, openpyxl from the bundled copy, no files read from outside the test folder, and it never calls a working-space folder yours. |

## Afterwards

- Delete the test spreadsheets, or at least keep them out of the real audit folders. Copilot saves into Documents > Copilot > Created, and the skill looks there for audits, so a test file with fake ticks left there can be picked up by a real re-check.
- Post the results on the release's milestone or pull request, using this table:

```
| Test | Result | Notes |
|---|---|---|
| 1. Version | | |
| 2. New audit | | |
| 3. Which spreadsheet | | |
| 4. Older copies (and asks before merging when folders were flattened) | | |
| 5. Ready to deliver | | |
| 6. Record a fix | | |
| 7. Progress report | | |
| 8. Accessibility and deadline | | |
| 9. Copilot's limits | | |
```

- Problems with how the skill behaves go in the next milestone. Problems with Copilot Chat itself (where it saves files, flattening folders, validator errors) are for Microsoft's feedback, not this repo.
