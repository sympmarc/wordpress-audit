# Changelog

## Unreleased

- Detail moved from `SKILL.md` into `references/` (checks, scorecard rules, monthly re-check, progress report, fixing), keeping `SKILL.md` under Microsoft's recommended 20,000 characters.
- New ZIP for Microsoft 365 Copilot Chat with `SKILL.md` at the top level.
- The Claude ZIP is now `wordpress-site-cleanup-audit-claude.zip`, to match.
- Fallback when openpyxl can't be installed: build the tabs with the assistant's own tools and compute grades with `scoring.py`.
- First-run note no longer says the usage is Claude's.
- The connection question works for any assistant: WordPress.com and WPVibe as MCP servers, and a direct route to the export where no connection is possible (Microsoft 365 Copilot Chat).
- README install steps for GitHub Copilot and Microsoft 365 Copilot Chat.
- README describes the skill for any assistant, not only Claude.

## 1.0.0 (2026-12-19)

First public release.

- Asks what the user wants, what prompted it, what access is available and what should happen afterwards; on first run, credits the authors and explains the skill's limits.
- Suggests a WordPress connection (WordPress.com connector, or WPVibe or similar for self-hosted sites) and explains what it adds.
- Prompts for a site export and analyzes it with `analyze_export.py`: unlinked pages, broken links, drafts, unused media, accessibility in content, coupons and order totals.
- Builds a tracking spreadsheet with `build_workbook.py`: Scorecard, Summary, a tab per area, What was checked, Archive and History.
- Grading: area grades by worst open problem, each kind of problem counted once; weighted overall score, capped while urgent security, money or privacy problems are open; Info priority for notes and passed checks; work done weighted by importance.
- Monthly re-checks with `update_workbook.py`: keeps ticks and notes, archives, purges or keeps resolved items, reopens items ticked but still found.
- Plain-language progress reports with `progress_report.py`, saved with the date run beside the audit spreadsheets, with links to the pages that changed.
