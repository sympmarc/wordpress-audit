<!-- Part of WP Audit Skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

![WP Audit Skill, an AI skill: your AI assistant audits the site, and you get a spreadsheet to work through. Beside it, a sample Scorecard with an overall B and graded rows for security, cleanup and accessibility.](brand/banner-strip@2x.png)

# User guide

This guide is for whoever looks after a WordPress site: staff, a volunteer, or a consultant doing it for a client. You don't need to know code. It covers version 1.10.0 and later. To install the skill, see [Install](https://github.com/sympmarc/wp-audit-skill#install) in the README.

**Contents**

1. [Before you start](#1-before-you-start)
2. [Your first audit](#2-your-first-audit)
3. [Working through the spreadsheet](#3-working-through-the-spreadsheet)
4. [Monthly re-checks and progress reports](#4-monthly-re-checks-and-progress-reports)
5. [Fixing things](#5-fixing-things)
6. [Accessibility](#6-accessibility)
7. [What the audit doesn't do](#7-what-the-audit-doesnt-do)
8. [Claude, Copilot Chat and Copilot Cowork](#8-claude-copilot-chat-and-copilot-cowork)
9. [Troubleshooting](#9-troubleshooting)

## 1. Before you start

**How the assistant reaches your site.** The more it can see, the more it can check.

| Access | What it allows |
| --- | --- |
| A connection (WordPress.com, Jetpack, or a plugin such as WPVibe) | Reads content, plugins, users and settings directly. Some connections also show backups, security scans and server health. |
| Your site's export | Everything in your content: pages, posts, media, menus, forms. Not plugins' settings, users' last logins or the server. |
| The public site only | What visitors see: broken links, rendered pages, accessibility on live pages. |

The audit always says what it couldn't check, and marks those rows "Not checked" with the reason. The README's [Connections](https://github.com/sympmarc/wp-audit-skill#connections) table says which connection fits your site.

**Getting the export.** In your site's dashboard, go to **Tools > Export**, choose **All content** and click **Download Export File**. You get a file ending in `.xml`. Attach the `.xml` itself, not a ZIP of it. If the download fails on a big site, export each type of content separately (posts, pages, media and so on) and attach them all. An export more than two weeks old gets a warning, since the site has probably changed since.

**Where files go.** Pick one folder per site and keep every audit spreadsheet for that site in it. The skill looks there for earlier audits, so it can carry your ticks and notes forward. Exports can hold personal details (form responses, order notes, email addresses), so keep them somewhere private and delete them when you're done.

**Where you run it.** The skill works the same everywhere, but the device you use decides which tools the assistant can reach.

- **A phone (or the web app).** Easy for running an audit and reading the results. The assistant works in the cloud, using a cloud browser for live pages. That browser can't make its window narrower than about 500 pixels, can't run Lighthouse or other page scripts, and can't hand what it reads on a page to the skill's scripts. For an outside review that means only the pages it samples get checked.
- **A laptop or desktop with the Claude desktop app.** If the chat is linked to your computer, the assistant can use the app's built-in browser. For an outside review it runs the skill's collector there: one script that reads the site's public page and media lists, the menus on several pages, tests suspect links, and runs automated accessibility checks and a 320-pixel phone-width check on four pages. The result is saved as one file (the app may ask you where to save it), and the skill works from that. Use this for a thorough check, especially before a deadline.
- **PC or Mac.** The spreadsheet comes out the same. A few things differ:
  - The scripts need Python, and Lighthouse needs Node. A Mac usually offers to install Python the first time it's needed; on Windows you install both yourself.
  - Running the skill's scripts on your own Windows computer hasn't been tested yet.
  - For the hand screen-reader check, a Mac has VoiceOver built in. Many blind visitors use Windows with NVDA (free) or JAWS, so NVDA on a PC is closer to what they hear.
  - On a Mac, Tab skips many links and buttons until you turn on two settings: **System Settings > Keyboard > Keyboard navigation**, and in Safari, **Safari > Settings > Advanced > Press Tab to highlight each item on a webpage**. Without them, a keyboard test can fail when the site is fine.

**Time and cost.** Allow about an hour for a first audit, mostly the assistant working while you answer a few questions. Monthly re-checks are quicker. The skill is free; it runs on your assistant's plan, and a full audit uses a fair share of that plan's usage allowance.

## 2. Your first audit

Ask something like "Audit my WordPress site at example.org". The first time, the assistant introduces the skill and its limits, then asks a few questions:

- what you want (the whole audit, or one part such as broken links or unlinked pages)
- what prompted it (a redesign, a new volunteer, a security scare)
- how it can reach the site
- where the spreadsheet should go

It then says what it will check, what it won't, and what it needs from you. Nothing on the site changes during an audit.

**What you get** is one spreadsheet named `<Site> site cleanup audit YYYY-MM-DD.xlsx`:

- **Scorecard:** a grade for each area, an overall score, how much is done, and charts that update as you tick things off. The overall grade leans toward security and money, and stays low while urgent problems are open. If only part of the site could be checked, the score says "Limited".
- **Summary:** numbered steps in the order to do them, starting with backups and security.
- **A tab for each area** (accessibility, unlinked pages, broken links, drafts, users, plugins, store and media, security and server, other checks), with one row per problem: what's wrong, a link, a suggested fix, and space for an owner and a date.
- **People** and **Services:** who looks after what (who edits, who's the administrator, whose name the hosting and domain accounts are in) and the outside companies the site depends on. The assistant asks about this, and you can leave it blank. Once anyone is named, a role or account nobody holds shows up as a finding, because when something breaks, someone has to be able to fix it. Names only ever come from you, never from the site.
- **What was checked:** how far each check reached, and what wasn't checked.

Under the grades, **Site at a glance** says how big the site is (pages, posts and media, how recently it was edited, how many pages were checked live) so you can weigh the rows: 18 problems mean something different on 20 pages than on 2,000.

Findings are leads to check, not proof. Read the Evidence column before acting on a row.

## 3. Working through the spreadsheet

1. Start at the top of the **Summary**.
2. Fix things, or hand them out with the **Owner** column (it offers the names on the People tab).
3. Tick each row's box when it's done and fill in **Date fixed**. The grades and charts update as you go.

**Fixed somewhere else?** If staff, your host or another chat fixed something, tell the assistant: "The broken links on the Events page are fixed." It finds the matching rows, shows you which, and ticks them once you agree.

**Sharing copies.** You can send the spreadsheet to a board member or a colleague. People sometimes keep ticking their own copy long after a newer audit exists. Before a re-check, put any copies you got back in the site's folder (or attach them) and ask the assistant to check them. It looks only at copies saved since it last checked them, brings their ticks and notes into the newest audit, and asks you about anything that doesn't match cleanly, such as a row the newest audit found again. If you keep older audits in a separate folder, say so, and it won't treat them as shared copies.

**Rows that were resolved** move to the **Archive** tab at the next re-check, with how each was resolved.

## 4. Monthly re-checks and progress reports

**Re-check** about once a month: "Re-check the site and update last month's audit spreadsheet." The assistant:

- keeps your ticks, owners and notes, and the priorities it agreed with you last time
- adds anything new, and shows it on the Scorecard as "New since last check"
- leaves closed anything you checked and found fine: when you tick a row because it turned out not to be a problem, say so in its note ("Tested: works"), and it won't come back
- keeps rows the assistant found by hand, and asks you whether each is still true
- moves what was fixed to the Archive
- adds a point to the score history

More often than monthly is rarely worth it. A new version of the skill says in the [changelog](https://github.com/sympmarc/wp-audit-skill/blob/main/CHANGELOG.md) whether re-running sooner is worth it.

**Progress report.** For a board, staff or a funder, ask "Write a progress report on the website for the board." You get a plain-language Word document named `<Site> site progress report YYYY-MM-DD.docx`: what was fixed, what's left and what's new, and, if you've filled in People, who does what. It first checks any older copies of the spreadsheet for ticks people made there, so the report counts every fix. It gives totals for anything personal, so it's safe to forward.

**Several sites?** Ask for a summary across them, and you get one table of every site's grade and open problems.

## 5. Fixing things

The audit only looks. If you ask the assistant to fix something, it:

- confirms there's a recent backup first
- says exactly what will change, one step or one batch at a time, and waits for your OK
- checks the result on the live site
- records the fix in the latest spreadsheet straight away

Some things to know:

- **Published edits go live immediately.** There's no undo button beyond your backup and WordPress's revisions.
- **Updates to PHP, WordPress or big plugins** should be tried on a staging copy first.
- **Unlinked or old pages** are unpublished before they're deleted, with a redirect if the address may be bookmarked or printed.
- **Image descriptions (alt text)** saved in the Media Library don't update images already placed on pages, so those pages need editing too. The assistant works in batches of about 20, and won't guess who is in a photo.
- **When you have to paste a fix yourself** (the connection can't write, or refuses a post), the assistant saves a copy of the post first, tells you where the code view is, gives you the exact text to find and replace, and reads the post back afterwards to check that only the intended lines changed.

## 6. Accessibility

**The standard.** Accessibility findings are tied to **WCAG 2.1 Level AA**, the standard the US ADA Title II web rule names for state and local government sites, which can include public libraries that get public money. Each row on the Accessibility tab starts its Evidence with the criteria it fails, such as "WCAG: 1.1.1 Non-text content (A)". The six checks WCAG 2.2 added are reported as "beyond 2.1" and don't count against a 2.1 target. Other standards may follow, since the skill is used in many countries.

**The Accessibility criteria tab** lists every WCAG 2.1 A and AA criterion and shows each one as:

- **Fails:** an open row on the Accessibility tab names it. It changes as you tick rows done.
- **Partly checked:** something reached it in part: the export (your content, not the theme), Lighthouse (automated rules only) or hand checks (the pages sampled).
- **No failures found:** only when the whole site was checked for it, by hand or with a tool, and the audit says how.
- **Not checked:** the honest default.

**A deadline.** If the site has to meet the standard by a date, tell the assistant. The Scorecard then shows the time left and the A and AA criteria still failing, and the monthly re-check shows the trend. Progress reports include a plain-language accessibility section for boards and funders.

**What it checks:**

- **In your content:** images with no description, linked images with no description, file names or "image of" as descriptions, the same description on different pictures, heading order and empty headings, vague links, links with no text, links showing a raw web address, tables without header cells, lists typed with dashes, colors set on blocks that are too low in contrast, embedded frames without a title, links that open a new window without saying so, and whether there's an accessibility statement.
- **Documents and video:** linked PDFs and Office files are listed. Notice-style ones (flyers, newsletters, schedules, hours) are marked "could be a page": turning them into pages is often easier than fixing the file. Files more than two years old are marked for archive review. Videos and audio are listed to check for captions.
- **On live pages,** where the assistant has a browser: unnamed buttons and links, form labels, contrast, keyboard use and the skip link, overlapping text and phone width, plus Lighthouse scores on a Page scores tab and a fixed list of hand checks (keyboard, focus outline, skip link, zoom, reflow, forms, motion) on a Hand checks tab.

**What it can't tell you.** Please read this if your site has a legal deadline.

- **The audit is evidence, not certification.** It never says a site is compliant or conforms to a standard. At most it says no failures were found in what was checked. It isn't legal advice.
- **Automated checks find only part of the problem.** A Lighthouse score of 100 means no automated check failed, not that the page is accessible. Hand checks cover only the pages sampled.
- **No screen-reader testing**, unless a person does it.
- **Documents and video** are listed, not judged: their tags, reading order and captions need checking by hand.
- **Old content isn't automatically exempt.** Under the ADA Title II rule, an old file is exempt only if it meets every archived-content condition, and even exempt content must be made accessible when someone asks. Which applies is for you, or your counsel, to decide.
- **Before a legal deadline**, get an expert review that includes screen-reader testing.

### Checking a site you don't own

The accessibility checks are useful on their own as a free first look for a neighbor: another library, a town committee, a nonprofit you volunteer with. Tell the assistant the site isn't yours, and it does an **outside review**:

- **Public pages only.** No connection, no export, no sign-in, and nothing that probes security. It doesn't look at user lists or anyone's names.
- **The public lists, where they're open.** Many WordPress sites publish lists of their pages, posts and media. With a desktop browser, the collector reads them (see [Where you run it](#1-before-you-start)), so links, stale pages and images are checked site-wide, not only on a sample. If the site has closed its lists, that's a reasonable setting: the review then checks sampled pages only and gives no grade.
- **A sample of pages** for the live checks. By default the home page and a handful of others. Ask for the ones that matter most to visitors, such as hours, contact, events, the catalog or search, and any donation or sign-up form: forms and menus are where public sites most often fail.
- **What it does on each page:** reads it the way a screen reader sees it (names of buttons, links and pictures, headings, frames), tries the keyboard and the skip link, and checks the page at phone width. Lighthouse runs only where the assistant's browser can run it.
- **The spreadsheet says what it is.** The Scorecard says "Limited: outside review of public pages", and Coverage lists what wasn't checked. The Accessibility criteria tab shows what failed and leaves most criteria "Not checked", which is accurate for an outside look.

**What an outside review can't see:** the rest of the site's content, old posts and documents, the theme's settings, anything behind a sign-in, and anything a screen reader would catch that the page code doesn't show. Contrast taken from a screenshot is an estimate, and the row says so. The owner's own export is the next step if they want the whole picture.

**Handing it over.** Ask the assistant for a short cover note to go with it. Keep it friendly and plain: what you looked at, the one or two things that matter most, and that it's an outside look, not an audit or a compliance check. Don't call the site "non-compliant", and don't offer to fix things unless they ask. Whether a legal deadline applies to them is theirs to decide.

## 7. What the audit doesn't do

The audit looks at your site's structure and at what's broken for visitors. It doesn't judge your writing.

- **In scope:** raw shortcodes left by missing plugins, broken links, unlinked or duplicate pages, menu items that go nowhere, missing image descriptions and vague links, old copies of pages that contradict the current ones, and notices whose dates have passed.
- **Out of scope:** rewording, tone, proofreading, search-engine wording, and whether a page is any good. If you want those, use a tool made for the job; the assistant can point you to one.

It also doesn't decide which of two contradicting pages is right. It tells you that they disagree, and which one visitors can find.

## 8. Claude, Copilot Chat and Copilot Cowork

The skill is built in Claude and tested in Microsoft 365 Copilot Chat ("Copilot" below). Both make the same spreadsheet, but Copilot works differently:

Copilot Cowork is Microsoft's agent that works on longer tasks. It uses the same ZIP and makes the same spreadsheet.

**Both Copilot Chat and Cowork:**

- **They need an export.** Neither can connect to a WordPress site, and their scripts have no internet access, so outside reviews and the update check don't work there.
- **It saves new files in OneDrive**, in **Documents > Copilot > Created**. It can't save a change back into an existing file, so an updated spreadsheet arrives as a new file named `<original name> updated YYYY-MM-DD.xlsx`. Move it into your site's folder afterwards. If a file with that name exists, OneDrive adds " 1", " 2" and so on.
- **It keeps a copy of each export you attach**, in **Microsoft Copilot Chat Files**. Delete those copies when you're done.
- **It should save only the finished file.** If you find an extra copy beside it in Created, delete the one that isn't the newest.
- **It tends to stop between steps.** If it stops, or says an answer is provisional, reply "run the check" or "keep going".
- **It may flatten folders** when it brings files in, so it can't always tell shared copies from older audits. If it asks, say which is which.
- **Its file checker can raise a false alarm** about formulas. If Excel opens the file and the Scorecard shows grades, the file is fine.
- **Excel may open the file read-only** with an **Enable Editing** button. That's normal for downloaded files.

**Copilot Cowork only:**

- **It can save where you say.** Give it a OneDrive or SharePoint folder (a link or a path). Otherwise it saves in **Documents > Cowork > Tasks > *task name* > output**.
- **An updated spreadsheet is a new file** beside the original, named `... updated YYYY-MM-DD.xlsx`. That's normal, not a failure.
- **Keep one copy of the skill.** Uploading the ZIP again adds a second copy (`wp-audit-skill-1`) instead of replacing the first, so remove the old one first, under **Plugins > Cowork > Added**.

## 9. Troubleshooting

**Cowork says the ZIP has too many files.** Versions before 1.10.0 had more than Cowork allows. Download 1.10.0 or later: it's SKILL.md plus 18 files.

**The assistant shows an old version of the skill.** A newly added version is used from your next new chat. Versions up to 1.8.0 were called `wordpress-site-cleanup-audit`; 1.9.0 is `wp-audit-skill`, so remove the old one or you'll have both. Some assistants keep old and new versions side by side with the same name, so remove the old one first, or check which one you're starting. Ask "What version is this skill?" to be sure.

**It can't open my export.** Attach the `.xml` file itself, not a ZIP, and not a link to a copy in cloud storage. If the file fails to parse, re-export; very large sites may need one export per content type.

**My ticks didn't carry over.** Make sure the spreadsheet with your ticks is in the site's folder or attached, and that its name ends in the audit date. Then ask the assistant to check it for ticks.

**A row says something was fixed, but it's still broken.** Untick it and tell the assistant. Re-checks look again, and rows the newest audit finds again are flagged rather than archived.

**The grade went down after I fixed things.** A re-check can find new problems, or reach parts of the site it couldn't before. "New since last check" on the Scorecard shows what was added.

**Something else.** [Open an issue](https://github.com/sympmarc/wp-audit-skill/issues/new). Leave out your site's address and anything personal unless you're happy for it to be public.
