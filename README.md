# WordPress site cleanup audit

[![Latest release](https://img.shields.io/github/v/release/sympmarc/wordpress-audit)](https://github.com/sympmarc/wordpress-audit/releases/latest) [![Downloads](https://img.shields.io/github/downloads/sympmarc/wordpress-audit/total)](https://github.com/sympmarc/wordpress-audit/releases) [![Tests](https://github.com/sympmarc/wordpress-audit/actions/workflows/ci.yml/badge.svg)](https://github.com/sympmarc/wordpress-audit/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/github/license/sympmarc/wordpress-audit)](LICENSE)

A skill for AI assistants that audits a WordPress site and turns the results into a prioritized tracking spreadsheet that a site owner can work through, check off and re-check each month.

It follows the open [Agent Skills](https://agentskills.io) format. It is built and tested with Claude, and tested in ChatGPT; Microsoft 365 Copilot Chat and GitHub Copilot are being tested (see the [issues](../../issues)).

Created by Marc D. Anderson, [Sympraxis Consulting](https://sympraxisconsulting.com). Released under the [MIT License](LICENSE).

## What it does

- **Asks first.** What you want (full audit, quick check, specific areas, monthly re-check, fixes, recording fixes made elsewhere, or a progress report), what prompted it, what access you can give, and what should happen afterwards.
- **Checks the site.** Unlinked pages, broken links, drafts and private items, user accounts, plugins, store and coupons, media, forms and form responses, accessibility, security and server health, plus domain, legal pages and other housekeeping.
- **Builds a spreadsheet.** A Scorecard first, then a Summary of numbered steps in priority order, then a tab for each area, with checkboxes, owners and dates.
- **Grades fairly.** Each area is graded by its worst open problems, counting each kind of problem once, however many pages it affects. The overall grade is weighted towards security and money, and it is held down while urgent problems are open. A separate "work done" figure shows progress as items are ticked.
- **Keeps going.** Monthly re-checks merge new findings into the latest file, keep your ticks and notes, and archive what was fixed. Each run is saved as `<Site> site cleanup audit YYYY-MM-DD.xlsx`. With several copies around, it works out which is latest from what's inside them. Spreadsheets from earlier versions are converted, keeping your ticks and notes.
- **Records fixes made elsewhere.** Tell it what was fixed in another chat, by staff or by your host; it finds the matching rows and ticks them once you agree.
- **Shows page scores.** Optional Google Lighthouse accessibility scores for live pages, on their own tab, with the median and lowest beside the grades.
- **Reports.** Plain-language progress reports for a board, staff, volunteers or funders, with links to the pages that changed and nothing that would be unsafe to forward.
- **Stays read-only.** It changes nothing on the site without your approval of each specific change.

### What you get

The Scorecard comes first: a grade for each area, the overall score, work done, and charts of progress by area and the score at each check. It all updates as you tick items Done.

![The Scorecard tab: an overall score of 85 (B), a grade for each area, a work-done bar, and charts of fixed and still-open problems by area and the score at each check](docs/scorecard.png)

Each area has its own tab, one row per problem, with a checkbox, priority, link, suggested fix, owner and dates. Ticked rows are struck through.

![The Accessibility tab: rows such as images missing alt text and vague links, two of them ticked as fixed](docs/detail-tab.png)

Both pictures come from the invented test site (example.org), not a real one.

## Install

Download the ZIP for your assistant from the [latest release](../../releases/latest): `wordpress-site-cleanup-audit-claude.zip` for Claude (also used for GitHub Copilot and OpenAI, which take the same layout), or `wordpress-site-cleanup-audit-m365-copilot.zip` for Microsoft 365 Copilot Chat.

**Claude app (web, desktop):**

1. Make sure code execution is on. Free, Pro, Max and Ultra: **Settings > Capabilities**, turn on **Code execution and file creation** (called **Create and edit files** in the updated layout). Team and Enterprise: an owner enables it in **Organization settings > Plugins & skills**, on the **Policy** tab.
2. Click **Plugins** in the sidebar, or go to [claude.ai/plugins](https://claude.ai/plugins).
3. Click **Add**, then **Upload plugin**, and choose the ZIP file.

If your sidebar still shows **Customize**, go to **Customize > Skills**, click **+**, choose **+ Create skill**, then **Upload a skill**.

**Microsoft 365 Copilot Chat** (testing; this is the Copilot in Microsoft 365, not GitHub Copilot; needs a Microsoft Copilot Premium license): download `wordpress-site-cleanup-audit-m365-copilot.zip` instead. It has `SKILL.md` at the top level, which Microsoft requires. In Microsoft 365 Copilot, select **Plugins > Add > Upload** and choose the ZIP. Attach the site export to the chat (the `.xml`, not a ZIP): Copilot may find a copy in OneDrive but not be able to open it. It saves the spreadsheet in OneDrive, in **Documents > Copilot > Created**; move it to your audit folder afterwards. Copilot also keeps a copy of each export you attach, in **Microsoft Copilot Chat Files**. Exports can hold personal details, so delete the extra copies when you're done. See Microsoft's [Build skills for Microsoft 365 Copilot Chat](https://learn.microsoft.com/en-us/plugins/build-copilot-chat-skills).

**GitHub Copilot** (testing; VS Code agent mode, the Copilot CLI or the Copilot cloud agent): unzip `wordpress-site-cleanup-audit-claude.zip` into your personal skills folder, `~/.copilot/skills/` (Copilot also reads `~/.claude/skills/` and `~/.agents/skills/`), so that the path is `~/.copilot/skills/wordpress-site-cleanup-audit/SKILL.md`. In VS Code, use Copilot Chat in agent mode; in the CLI, check it with `copilot skill list` and `/skills info wordpress-site-cleanup-audit`. To call it directly, start your prompt with `/wordpress-site-cleanup-audit`. Install Python 3 first; the ZIP includes openpyxl. To connect Copilot to the site, add a WordPress MCP server in VS Code; on Copilot Business or Enterprise, an admin may need to turn on MCP servers.

**OpenAI (ChatGPT, Codex):** tested in ChatGPT ([issue #2](../../issues/2)). Skills are available on ChatGPT Business, Enterprise, Healthcare and Edu, subject to workspace settings. To install: in the sidebar, select **Plugins**, open the **Skills** tab, then **Add > Upload from your computer**, and choose `wordpress-site-cleanup-audit-claude.zip`. Skills added on the desktop app and on the web or mobile don't sync, so add it on each. Notes from testing:
- If ChatGPT can't open a file you attached, put the ZIP (or the installed skill) and the site export in its working folder; it can read them there.
- Its scripts may have no internet access. Suspect links then stay unconfirmed unless ChatGPT checks them in its browser, and the skill says which.

Testing is tracked in the issues for [Microsoft 365 Copilot Chat](../../issues/1), [OpenAI](../../issues/2) and [GitHub Copilot](../../issues/4).

**Claude Code:** unzip into `~/.claude/skills/` so that the path is `~/.claude/skills/wordpress-site-cleanup-audit/SKILL.md`, or into `.claude/skills/` inside a project.

See Anthropic's [Use skills in Claude](https://support.claude.com/en/articles/12512180-use-skills-in-claude) for the latest steps.

### Updating

At the start of each run, the skill checks for a newer release where the assistant can reach the internet. If one exists, it says so and links to it. To update, download the new ZIP from [the latest release](https://github.com/sympmarc/wordpress-audit/releases/latest) and install it the same way as the first time, removing the old copy first if your assistant keeps both. Spreadsheets record which version made them, on the History tab and in the file properties.

## Use

Ask your assistant something like:

- "Audit my WordPress site at example.org"
- "Do a quick check of my site's backups, security and broken links"
- "Re-check the site and update last month's audit spreadsheet"
- "Write a progress report on the website for the board"

The first time, the skill introduces itself and explains its limits, then asks a few questions.

**Works best with** a connection to the site: WordPress.com (WordPress.com sites, or self-hosted sites connected through Jetpack; Jetpack's documentation says any plan, including Free, with MCP access turned on under **Jetpack > Jetpack AI > Settings**), built in as a connector in Claude and ChatGPT or added as an MCP server elsewhere; or, for other self-hosted sites, a plugin that connects the site over MCP, such as WPVibe, or the WordPress MCP Adapter. Microsoft 365 Copilot Chat has no WordPress connection. Without one, it works from a site export (wp-admin > **Tools > Export**) and the public site, and marks what it could not check.

## What's in the skill

```
wordpress-site-cleanup-audit/
├── SKILL.md                 instructions the assistant follows
├── LICENSE
├── assets/
│   └── audit-template.xlsx  blank spreadsheet
├── references/              detail loaded only when needed: checks, scorecard rules,
│                            connections, audit spreadsheets (names, finding the latest,
│                            converting, delivering), monthly re-check, progress report,
│                            fixing, recording fixes
└── scripts/                 Python 3, standard library plus openpyxl (bundled in the release ZIPs)
    ├── analyze_export.py    reads a WordPress export (WXR) and finds problems
    ├── connection_to_export.py  turns content read through a connection into an export file
    ├── build_workbook.py    builds the spreadsheet and Scorecard
    ├── update_workbook.py   merges a monthly re-check into last month's file
    ├── progress_report.py   gathers the facts for a progress report
    ├── convert_workbook.py  converts spreadsheets made by earlier versions
    ├── find_audits.py       compares audit spreadsheets to find the latest
    ├── sites_summary.py     one summary across several audited sites
    ├── record_fixes.py      ticks off fixes made elsewhere
    ├── privacy.py           keeps email addresses out of the spreadsheet
    ├── check_version.py     checks GitHub for a newer release
    └── scoring.py           grading rules shared by the scripts
```

## Limits

Findings are leads to check, not proof. The grade covers only what was checked. It is not a security assessment, an accessibility compliance review (such as WCAG or ADA), or legal advice. Exports, logs and email can contain personal details about staff, members and customers: the skill reports totals only, but keeping those files safe is up to you. A full audit uses a fair share of your assistant's usage allowance.

The skill is shared as-is, with no warranty or support, and is not made or endorsed by WordPress.com, Automattic, Jetpack, WPVibe, Anthropic, Microsoft, GitHub or OpenAI.

## Development

```
pip install openpyxl pytest
pytest tests
tools/package.sh          # writes both ZIPs to dist/
```

The tests run the scripts against a small sample export in `tests/fixtures` (example.org, no real data). `python3 tools/readme_images.py` remakes the README pictures from the same sample; run it after changing the spreadsheet's layout. If LibreOffice is installed, they also check that the spreadsheet's formulas give the same grades as `scoring.py`.

To release, pick the version by the rules at the top of `CHANGELOG.md`, update the changelog and merge it, then publish a release on GitHub with a new tag such as `v1.0.1`. The release workflow runs the tests at that tag, builds both ZIPs and attaches them to the release. If the release has no description, it fills one in from the changelog. Afterwards, add a spreadsheet made by the new release to `tests/fixtures/releases/` (built from the sample export, with the FREE100 coupon ticked), so later releases are tested against it.

Contributions are welcome. Please keep findings read-only by default, keep personal data out of the spreadsheet, and add a test for any new check.
