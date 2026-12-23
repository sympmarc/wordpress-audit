# Changelog

## Unreleased

- The accessibility checks mention Google Lighthouse: what it is, how to use it for live pages, and its limits, with links to Google's overview and scoring pages.

## 1.0.2 (2026-12-21)

- One file-name pattern for every audit: `<Site> site cleanup audit YYYY-MM-DD.xlsx`, with the site and the day it ran. The first audit had no date and re-checks had only the month, so two runs in one month got the same name. Progress reports follow suit: `<Site> site progress report YYYY-MM-DD.docx`. Existing files keep their names.

## 1.0.1 (2026-12-20)

- The skill has a version number. It gives it when asked and in the first-run note, and records it in spreadsheets (credit line, History tab, file properties) and progress reports.
- At the start of each run, checks GitHub for a newer release (`check_version.py`, or a web tool where scripts have no network) and suggests updating. It never installs anything itself.
- The release workflow stops if the release tag doesn't match the skill's version.
- Credit reads "Sympraxis Consulting" (not an LLC) in the skill, scripts, spreadsheets, licenses and README.

## 1.0.0 (2026-12-20)

First public release.

**Audit**
- Asks what the user wants, what prompted it, what access is available and what should happen afterwards. On first run, credits the authors and explains the skill's limits.
- Asks whether the assistant is connected to the site: WordPress.com (a built-in connector in Claude and ChatGPT, or an MCP server elsewhere), or WPVibe or another WordPress MCP server for self-hosted sites. Where no connection is possible, as in Microsoft 365 Copilot Chat, it works from the export and the public site.
- Prompts for a site export and analyzes it with `analyze_export.py`: unlinked pages, broken links, drafts, unused media, accessibility in content, coupons and order totals.

**Spreadsheet**
- `build_workbook.py` builds the tracking spreadsheet: Scorecard, Summary, a tab per area, What was checked, Archive and History. Falls back to the assistant's own spreadsheet tools, with grades from `scoring.py`, where openpyxl can't be installed.
- Grading: area grades by worst open problem, counting each kind of problem once. The overall score is weighted towards security and money and capped while urgent security, money or privacy problems are open. Info priority for notes and passed checks. Work done is weighted by importance.

**Over time**
- Monthly re-checks with `update_workbook.py`: keeps ticks and notes; archives, purges or keeps resolved items; reopens items ticked but still found.
- Plain-language progress reports with `progress_report.py`, saved with the date run beside the audit spreadsheets, with links to the pages that changed.

**Packaging**
- `SKILL.md` stays under Microsoft's recommended 20,000 characters; the detail is in `references/`.
- Two ZIPs: `wordpress-site-cleanup-audit-claude.zip` (skill folder at the top level; also for GitHub Copilot and OpenAI) and `wordpress-site-cleanup-audit-m365-copilot.zip` (`SKILL.md` at the top level, for Microsoft 365 Copilot Chat).
- Tested with Claude. Testing with Microsoft 365 Copilot Chat, OpenAI and GitHub Copilot is tracked in issues #1, #2 and #4.
