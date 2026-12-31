# WP Audit Skill

![WP Audit Skill, an AI skill: your AI assistant audits the site, and you get a spreadsheet to work through. Beside it, a sample Scorecard with an overall B and graded rows for security, cleanup and accessibility.](docs/brand/banner-strip@2x.png)

A cleanup audit for WordPress sites, run by your AI assistant. (The skill itself is still called `wordpress-site-cleanup-audit` until version 1.9.0.)

[![Latest release](https://img.shields.io/github/v/release/sympmarc/wp-audit-skill)](https://github.com/sympmarc/wp-audit-skill/releases/latest) [![Downloads](https://img.shields.io/github/downloads/sympmarc/wp-audit-skill/total)](https://github.com/sympmarc/wp-audit-skill/releases) [![Tests](https://github.com/sympmarc/wp-audit-skill/actions/workflows/ci.yml/badge.svg)](https://github.com/sympmarc/wp-audit-skill/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/github/license/sympmarc/wp-audit-skill)](LICENSE)

Most WordPress sites collect clutter: pages nobody links to anymore, broken links, old plugins, forgotten user accounts, images nobody uses. This skill has your AI assistant go through the site, find that sort of thing, and hand you a spreadsheet you can work through: what to fix first, why, and a box to tick when it's done. Next month, it checks again and updates the same spreadsheet.

Created by Marc D. Anderson, [Sympraxis Consulting](https://sympraxisconsulting.com). Free to use under the [MIT License](LICENSE).

The **[user guide](docs/user-guide.md)** covers running audits, working through the spreadsheet, re-checks, fixing things and what the audit can't tell you.

## Is this for me?

It's meant for whoever looks after a WordPress site, whether that's your job or you're the volunteer who got handed the nonprofit's website. You don't need to know code.

You need:

- **An AI assistant that can use skills.** A skill is a set of instructions you add to your assistant once; after that, it knows how to do the audit. Claude works best (it's where the skill is built). ChatGPT works too. Microsoft 365 Copilot Chat and GitHub Copilot are being tested.
- **Your WordPress site**, and one of these:
  - a **connection**, which lets the assistant read the site directly (see [Connections](#connections) below), or
  - an **export**, a file of your site's content that WordPress makes for you (see [Getting your site's export](#getting-your-sites-export)).
- **About an hour for the first audit**, mostly the assistant working while you answer a few questions. Monthly re-checks are quicker.

**It won't change your site.** The audit only looks. If you later ask it to fix something, it shows you each change and waits for your OK.

| Assistant | Status |
| --- | --- |
| Claude (web, desktop, Claude Code) | Built and tested here |
| ChatGPT | Tested ([notes](https://github.com/sympmarc/wp-audit-skill/issues/2)) |
| Microsoft 365 Copilot Chat | Being tested ([issue #1](https://github.com/sympmarc/wp-audit-skill/issues/1)) |
| GitHub Copilot | Being tested ([issue #4](https://github.com/sympmarc/wp-audit-skill/issues/4)) |

## What you get

A spreadsheet named `<Site> site cleanup audit YYYY-MM-DD.xlsx`. The **Scorecard** comes first: a grade for each area, an overall score, how much is done, and charts that update as you tick things off.

![The Scorecard tab: an overall score of 85 (B), a grade for each area, a work-done bar, and charts of fixed and still-open problems by area and the score at each check](docs/scorecard.png)

Next is the **Summary**: numbered steps in the order to do them, starting with the urgent ones. Then a tab for each area, with one row per problem: what's wrong, a link to it, a suggested fix, and space for who's doing it and when.

![The Accessibility tab: rows such as images missing alt text and vague links, two of them ticked as fixed](docs/detail-tab.png)

Both pictures come from an invented test site (example.org), not a real one.

### What it checks

- **Pages and links:** pages nobody links to, broken links, menu items that go nowhere, drafts and private pages, stale content (past events, "coming soon" pages, old years in titles).
- **People and access:** user accounts, their roles, and logins nobody uses.
- **Plugins and themes:** what each one does on your site, which are unused, and what content still depends on them.
- **Store** (if you have one): failed orders, stale orders, risky coupons.
- **Media:** images and files nothing uses, and files anyone with the address can open.
- **Forms:** every form on the site, where it sends, and what's piling up in form responses.
- **Accessibility:** missing image descriptions, headings, link text, labels, contrast and keyboard use, plus optional Google Lighthouse scores for live pages.
- **Security and health:** backups, security scans, PHP and WordPress versions, domain renewal, privacy and legal pages, email settings.

### How grading works

Each area gets a grade from its worst open problems, counting each kind of problem once, however many pages it affects. The overall grade leans toward security and money, and it stays low while urgent problems are open. A separate "work done" figure shows progress as you tick things off. If only part of the site could be checked, the score says "Limited", so a good grade doesn't claim more than it should.

## Install

Download the ZIP for your assistant from the [latest release](https://github.com/sympmarc/wp-audit-skill/releases/latest). Don't unzip it, unless the steps below say to.

### Claude (web and desktop)

1. **Turn on code execution**, which skills need:
   - Free, Pro, Max and Ultra: go to **Settings > Capabilities** and turn on **Code execution and file creation** (called **Create and edit files** in the updated layout).
   - Team and Enterprise: in **Organization settings > Plugins & skills**, on the **Policy** tab, turn on **Cloud code execution and file creation** and **Skills**. Team has them on by default; on Enterprise, an owner turns them on.
2. Click **Plugins** in the sidebar, or go to [claude.ai/plugins](https://claude.ai/plugins).
3. Click **Add**, then **Upload plugin**, and choose `wordpress-site-cleanup-audit-claude.zip`.

If your sidebar shows **Customize** instead of Plugins, go to **Customize > Skills**, click **+**, choose **+ Create skill**, then **Upload a skill**. Either way, check that the skill is switched on in your list of skills. Anthropic's [Use skills in Claude](https://support.claude.com/en/articles/12512180-use-skills-in-claude) has the latest steps.

<details>
<summary><strong>ChatGPT</strong></summary>

Skills are available on ChatGPT Business, Enterprise, Healthcare and Edu, depending on your workspace settings.

1. In the sidebar, select **Plugins** and open the **Skills** tab.
2. Select **Add > Upload from your computer** and choose `wordpress-site-cleanup-audit-claude.zip` (ChatGPT uses the same file as Claude).

Skills added on the desktop app and on the web or phone don't sync, so add it on each one you use. From testing:
- If ChatGPT can't open a file you attached, put the ZIP and your site's export in its working folder; it can read them there.
- Its scripts may not reach the internet. Links it suspects are broken then stay unconfirmed unless it checks them in its browser, and it says which.

</details>

<details>
<summary><strong>Microsoft 365 Copilot Chat</strong> (being tested)</summary>

This is the Copilot in Microsoft 365, not GitHub Copilot, and it needs a Microsoft Copilot Premium license. Use `wordpress-site-cleanup-audit-m365-copilot.zip`, which is laid out the way Microsoft requires.

1. In Microsoft 365 Copilot, select **Plugins > Add > Upload** and choose the ZIP.
2. Attach your site's export to the chat (the `.xml` file, not a ZIP). Copilot may find a copy in OneDrive but not be able to open it.

Copilot saves the spreadsheet in OneDrive, in **Documents > Copilot > Created**; move it to your audit folder afterwards. It also keeps a copy of each export you attach, in **Microsoft Copilot Chat Files**. Exports can hold personal details, so delete those copies when you're done. Copilot Chat has no way to connect to a WordPress site, so it always works from an export. For a plain question, such as "Which audit should I work from?", Copilot Chat may answer from search without running the skill's checks. If it says its answer is provisional or not verified, reply "run the check": in testing, that was enough for it to run the skill's checks and answer from them. See Microsoft's [Build skills for Microsoft 365 Copilot Chat](https://learn.microsoft.com/en-us/plugins/build-copilot-chat-skills).

</details>

<details>
<summary><strong>GitHub Copilot and Claude Code</strong> (for developers)</summary>

**GitHub Copilot** (being tested; VS Code agent mode, the Copilot CLI or the Copilot cloud agent): unzip `wordpress-site-cleanup-audit-claude.zip` into your personal skills folder, `~/.copilot/skills/` (Copilot also reads `~/.claude/skills/` and `~/.agents/skills/`), so that the path is `~/.copilot/skills/wordpress-site-cleanup-audit/SKILL.md`. In VS Code, use Copilot Chat in agent mode; in the CLI, check it with `copilot skill list` and `/skills info wordpress-site-cleanup-audit`. To call it directly, start your prompt with `/wordpress-site-cleanup-audit`. Install Python 3 first; the ZIP includes openpyxl. To connect Copilot to the site, add a WordPress MCP server in VS Code; on Copilot Business or Enterprise, an admin may need to turn on MCP servers.

**Claude Code:** unzip into `~/.claude/skills/` so that the path is `~/.claude/skills/wordpress-site-cleanup-audit/SKILL.md`, or into `.claude/skills/` inside a project.

The skill follows the open [Agent Skills](https://agentskills.io) format.

</details>

### Updating

Each time it starts, the skill checks for a newer release, when your assistant can reach the internet, and tells you if there is one. To update, download the new ZIP from the [latest release](https://github.com/sympmarc/wp-audit-skill/releases/latest) and add it the same way as the first time, removing the old one first if your assistant keeps both. A newly added version is used from your next new chat. To see which version you have, ask "What version is this skill?"

Your spreadsheets keep working across updates. Each one records which version made it.

## Use

### Getting your site's export

Skip this if your assistant has a [connection](#connections) to the site.

1. Sign in to your site's dashboard (usually `yoursite.org/wp-admin`).
2. Go to **Tools > Export**.
3. Choose **All content** and click **Download Export File**. You get a file ending in `.xml`.
4. Attach that file to the chat when the assistant asks for it.

If the download fails on a big site, export each type of content separately (posts, pages, media and so on) and attach them all.

### Your first audit

Ask something like:

- "Audit my WordPress site at example.org"
- "Do a quick check of my site's backups, security and broken links"

Not sure what to ask? "Audit my site" is fine: it asks what it needs to know. The first time, it introduces itself and explains its limits, then asks about five questions: what you want, what prompted it, how it can reach the site, and where the spreadsheet should go.

### After the audit

1. Open the spreadsheet and start at the top of the **Summary**.
2. Fix things, or hand them out using the Owner column. Tick each row's box when it's done; the grades and charts update as you go.
3. If something got fixed in another chat, by staff or by your host, tell the assistant ("Brenda fixed the broken links on the Events page"). It finds the matching rows and ticks them once you agree.
4. **Next month**, ask "Re-check the site and update last month's audit spreadsheet." It keeps your ticks and notes, adds anything new, and moves what was fixed to an archive.
5. For a board, staff or a funder, ask "Write a progress report on the website for the board." You get a plain-language summary that's safe to forward.

### Connections

A connection lets the assistant read your site directly, which means less for you to do and more it can check.

| Your site | Connection | What you need |
| --- | --- | --- |
| On WordPress.com | WordPress.com | Add the WordPress.com connector in Claude or ChatGPT (an "MCP server" in other assistants) |
| Self-hosted, with Jetpack | WordPress.com, through Jetpack | Any Jetpack plan, including Free, with MCP access turned on under **Jetpack > Jetpack AI > Settings** |
| Self-hosted, no Jetpack | A connection plugin | A plugin such as WPVibe, or the WordPress MCP Adapter |
| Any site | None | A site export (above). The audit also looks at the public site, and says what it couldn't check. |

## Questions

**Will it break my site?** No. The audit only reads. Fixes happen only if you ask, one approved change at a time.

**Do I need to know code?** No. The assistant runs everything. You answer questions and read the spreadsheet.

**Where does my site's data go?** Only to your AI assistant. The spreadsheet gives totals for anything personal (orders, comments, form responses) and never copies names, emails or messages. Exports themselves can hold personal details, so keep them somewhere safe, and delete them when you're done.

**What does it cost?** The skill is free. It runs on your assistant's plan, and a full audit uses a fair share of that plan's usage allowance.

**Is the grade official?** No. Findings are leads to check, not proof, and the grade covers only what was checked. It isn't a security assessment, an accessibility compliance review (such as WCAG or ADA), or legal advice.

## Limits

The skill is shared as-is, with no warranty or support, and is not made or endorsed by WordPress.com, Automattic, Jetpack, WPVibe, Anthropic, Microsoft, GitHub or OpenAI.

## For developers

### What's in the skill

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

### Tests and releases

```
pip install openpyxl pytest
pytest tests
tools/package.sh          # writes both ZIPs to dist/
```

The tests run the scripts against a small sample export in `tests/fixtures` (example.org, no real data). `python3 tools/readme_images.py` remakes the README pictures from the same sample; run it after changing the spreadsheet's layout. If LibreOffice is installed, the tests also check that the spreadsheet's formulas give the same grades as `scoring.py`.

To release, pick the version by the rules at the top of `CHANGELOG.md`, update the changelog and merge it, then publish a release on GitHub with a new tag such as `v1.0.1`. The release workflow runs the tests at that tag, builds both ZIPs and attaches them to the release. If the release has no description, it fills one in from the changelog. Afterwards, add a spreadsheet made by the new release to `tests/fixtures/releases/` (built from the sample export, with the FREE100 coupon ticked), so later releases are tested against it.

Contributions are welcome. Please keep findings read-only by default, keep personal data out of the spreadsheet, and add a test for any new check.

`SKILL.md` must stay under 20,000 characters for Microsoft 365 Copilot Chat, and the tests fail above 18,500 to leave room. Run `python3 tools/skill_size.py` to see how much each section uses. Put new instructions in `references/` unless every run needs them. Before a minor release, run the tests in [`docs/copilot-test-plan.md`](docs/copilot-test-plan.md) in Microsoft 365 Copilot Chat.
