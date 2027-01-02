# Changelog

Versions follow [semantic versioning](https://semver.org), read for a skill whose output is a spreadsheet:

- **Patch** (1.3.1): fixes only. Nothing new to learn, and no need to re-run audits.
- **Minor** (1.4.0): new checks or features. Spreadsheets from earlier 1.x versions keep working, and the next monthly re-check picks up the changes. Each entry says whether re-running an audit is worth it sooner.
- **Major** (2.0.0): spreadsheets from earlier versions need converting before a re-check, or the way an audit is run changes enough to relearn. The entry says what to do.

## 1.10.0 (not yet released)

Outside reviews from a browser collector, People and Services, re-checks that keep your review work, one package for every assistant (including Copilot Cowork), and less for the assistant to read on each run.

**Re-run?** Not sooner than your next monthly re-check: it picks all of this up, keeps your priorities and the rows you checked and found fine, and adds the People and Services tabs. Outside reviews are worth re-doing with the collector, which checks the whole site's public content instead of a sample. Remove 1.9.1 before adding 1.10.0 if your assistant keeps both.

- **Restore tests** (#226): a backup service's "copy finished" isn't treated as proof. Fixing now checks the copy loads, compares WordPress core on live and staging, reads the restore log (and explains the harmless WooCommerce warning), and records a test that ran but failed as "Started, not passed". After any DNS change, the records it touched are looked up again before the row is ticked.
- **Docs** (#155, #217): the user guide covers 1.10.0 (People and Services, Site at a glance, what re-checks now keep, the collector for outside reviews, and Copilot Cowork), and a new case study follows sympmarc.com through four checks.
- **Less to read on each run** (#225): the assistant reads only the reference section a step points to, not the whole file, and never opens the scripts. `analyze_export.py` prints counts instead of long lists (on the sympmarc.com fixture, 3,900 characters down to 2,600; far more on big sites), and `convert_workbook.py` prints at most 10 lines per list. Worth it: an audit uses less of your assistant's allowance.
- **Fewer scripts** (#203): `merge_ticks.py` and `sites_summary.py` are now commands of `find_audits.py`: `find_audits.py ticks check|apply` and `find_audits.py summary`. The skill is SKILL.md plus 18 files, leaving room for two more.
- **Branding** (#207): the Scorecard has the WP Audit Skill logo on a navy band beside the title (when Pillow is installed; otherwise it's built as before), and its grey text now meets 4.5:1 contrast. `progress_report.py --banner banner.png` writes the banner for the top of the report. Square logos and a style guide are in `docs/brand/`.
- **Size budgets** (#225): a test keeps SKILL.md under 18,500 characters, the references under 85,000, and the skill within Cowork's 20 files and 5 MB a file.
- **One package for every assistant** (#203): the release has one ZIP, `wp-audit-skill.zip`, with SKILL.md plus 20 files, which is what Copilot Cowork allows. The shared helper scripts are now one file (`wp_audit_common.py`), the blank spreadsheet is attached to the release instead of packed in the skill, and the bundled openpyxl's licences are at the end of `references/setup.md`. The old ZIP names are copies of the same file for this release. A new "Where you're running" section says where Claude, Copilot Chat and Cowork save files, and what to expect without a network. Worth it: the skill installs in Cowork, and there's one file to download.
- **People and Services** (#202): two new tabs after Summary record who holds each role (content editor, site administrator, hosting account, domain and billing, consultant or volunteer) and the outside organizations the site depends on, with whose account each one is. The Owner column on every tab offers the names as a drop-down. Once anyone is named, roles and accounts nobody holds become findings (hosting, domain and DNS: High). Re-checks, conversion and the progress report's new "Who does what" section keep them. Names come only from you, never from the site. Worth it: when something breaks, it's clear who can fix it.
- **Plugin install files** : ZIP packages that "Upload Plugin" left in the media library are their own kind (Medium), not data files.
- **Stray database copies** (#224): with file access, the audit looks for old database dumps and backup archives in the home folder, web root and `wp-content` (names, sizes and dates only; never opened). One the web can serve is High; an old one outside the web root is Medium. Fixing now reminds you to delete any database copy made for a change. Worth it: these files hold years of user and form data that nobody remembers is there.
- **Outside reviews: data files as a count** : spreadsheets, CSV files and archives in another site's public media list are one row with a count by type, with no file names.
- **Outside-review collector** (#178, #187, #179, #186, #190): `collect_public_lists.js` runs in a browser tab on the site and saves one file with the public lists, the menus on the home page and one page per section, live tests of suspect links, axe-core and 320-pixel checks on four pages, and file sizes from the media list. When the lists are closed it reads the site map instead. `analyze_export.py` takes that file in place of an export. Worth it: an outside review is one script and one command, and the broken-links tab lists only links that really fail.
- **Site at a glance** (#169): the Scorecard shows how big the site is (published pages, posts and media, the oldest and newest edit, posts in the last 12 months, pages checked live, storage where known, and where the counts came from), so readers can weigh the rows.
- **Shorter instructions, fewer files** (#203, first step): SKILL.md is 15,600 characters instead of 18,500 and the references 69,400 instead of 85,500 (#225), with the same rules, and the 12 reference files are now 4: `checks.md` (checks, accessibility, plugin replacements), `spreadsheets.md` (spreadsheets, Scorecard, re-checks, fixing, recording fixes), `reports.md` (progress report) and `setup.md` (connections, versions). The old file names are section headings. Worth it: room for People, Services and the new checks, and closer to Cowork's 20-file limit.
- **Re-checks** (#194, #195, #209, #210, #222): reviewed priorities carry over; rows checked and found fine stay closed; rows found by hand stay open and are listed to confirm; rows a changed check no longer finds aren't counted as fixed; and the History row for the last check shows the score it ended at, not the one it was built at. Worth it: the next re-check keeps your earlier review work.
- **Plugin pages** (#197): the events calendar's own pages (/events/month/, ?ical=1) and a store's cart and checkout pages are no longer reported as broken links.
- **Links to drafts** (#198): start at Medium with "test it live first", and say when a published page with the same ending may be where it redirects.
- **Blocks from removed plugins** (#211): WordPress's own old embed blocks (core-embed/) aren't reported, common plugins are named (jetpack/ is Jetpack), and without the full installed-plugin list (`"all_installed": true` in plugins.json) a missing match is only a Low lead.
- **Scorecard** (#221): the "New since last check" line stays on one line, so the table and charts keep their places, and reads "New since last check: 72 (3 Plugins, 60 Accessibility, 9 Broken links)".
- **First step** (#177, #212): a site that doesn't run WordPress stops with one line, naming the platform when it's plain (Drupal, Wix, Squarespace and others). And a WordPress site now has to be the organization's own: a lapsed domain now showing a parked, for-sale or spam site stops the audit with one High finding about the domain.
- **Spam pages** (#173): published pages whose title or text reads like pharmacy, gambling, loan or essay spam are reported as High on Security and server. Place names such as "Casino" alone don't count.
- **Test-page check** (#174): "old" now counts only as a version marker ("(old)", "-old", "old version"), so titles like "Old Town Hall" are no longer flagged. "Mockup", "staging" and "... Beta" are.
- **Page-builder links** (#219): Divi and similar shortcodes in the public lists carry their quotes as `&#8221;`, which made every button look like a broken link ending in "&". Those are read correctly now, and a button holding a bare domain with no https:// gets its own "Links missing https://" row.
- **No grade without content** (#220): when an outside review can't read a site's content lists, the Scorecard shows no score or grade, and says why.

## 1.9.1 (2026-12-31)

Fixes from testing 1.9.0 in Microsoft 365 Copilot Chat (#170). No re-run needed: these change only the layout and the instructions, and the next re-check builds the spreadsheet with them.

- **Accessibility deadline row:** the Scorecard showed only "2028-04-26: 482 d", because the "Kinds of open problem" caption sat in the same row and stopped the sentence. The deadline now has its own row, above the headline numbers, so the days left and the failing and unchecked criteria all show.
- **Criteria counts:** the Accessibility criteria tab counted its six WCAG 2.2 rows as "Not checked" (49 rather than 43), so it disagreed with the Scorecard. It now counts the 50 WCAG 2.1 criteria and says the later ones are listed but not counted.
- **Row heights:** on the detail tabs, a second line of wrapped text was cut off in Excel for the web. Rows are now sized to fit.
- **Recording fixes in Copilot Chat:** the updated file is saved as `<original name> updated YYYY-MM-DD.xlsx`. The example said to save over the same file, so Copilot renamed the result back and OneDrive added " 1". The script now runs before any row is shown, and a note is left out when the owner gave none.
- **What prompted this?** now offers "accessibility deadline or complaint".

## 1.9.0 (2026-12-31)

**Renamed:** the skill is now `wp-audit-skill` (it was `wordpress-site-cleanup-audit`), and the project is WP Audit Skill, at github.com/sympmarc/wp-audit-skill. Your assistant treats it as a new skill: **remove the old one before adding this one**, or both will be listed. The release ZIPs are `wp-audit-skill-claude.zip` and `wp-audit-skill-m365-copilot.zip`. Audit spreadsheets keep their names and keep working.

**Re-running audits:** worth doing sooner for any site with an accessibility deadline, to get the criteria tab and the new content checks. Otherwise the next monthly re-check picks it up.

- **Site size:** the What was checked tab now starts with a Site size row: published pages, posts, other items, media files and drafts from the export, or the counts from the public lists on an outside review (`site_size` in findings), with how many pages were sampled. The full Site at a glance block on the Scorecard is planned for 1.10.0 (#169).
- **WCAG 2.1 AA** (#151): every Accessibility row's Evidence starts with the criteria it fails, worked out by the new `wcag.py` from the row's kind, or named with `wcag` on the row. The checks WCAG 2.2 added are marked "beyond 2.1" and don't count against a 2.1 target. The audit never says a site is compliant; `references/accessibility.md` sets out the standard, the limits and what never to claim.
- **Accessibility criteria tab** (#152): one row per WCAG 2.1 A and AA criterion (and the six from 2.2), shown as Fails (while an open row names it, updating as rows are ticked), Partly checked, No failures found (only when the run says it checked the criterion fully) or Not checked.
- **New content checks** (#153, #123): links with no text, empty headings, lists typed with dashes, low-contrast colors set on blocks, alt text that starts "image of", very long alt text, the same alt text on different pictures, links that open a new window without saying so (one row for the site), video and audio to check for captions, linked documents (notice-style ones marked "Documents that could be pages", older ones as archive-review candidates), and a missing accessibility statement (Info).
- **Hand checks** (#154): a fixed list for live pages (keyboard, focus visible, skip link, zoom, reflow, forms, motion, and beyond 2.1 focus not hidden and target size) on a Hand checks tab, from `hand_checks` in `findings.json`. Where a browser can run it, axe-core alongside Lighthouse.
- **Accessibility deadline** (#157): `accessibility_deadline` shows on the Scorecard with the days left and the A and AA criteria failing. Re-checks keep it, and the last hand checks.
- **Progress reports** (#158): an `accessibility` section with criteria by level, failing criteria, documents to convert or review, the deadline, and a reminder that it isn't a conformance claim.
- **Structure, not the writing** (#150): the skill says it looks at structure and what's broken for visitors, never wording, tone or search-engine copy.
- **Pictures that don't load** (#122): pictures from a server visitors can't reach, or from an old platform's paths on the site's own address, are reported on Broken links.
- **Dormant-site step** (#121): a summary step with `"first": true` can lead whatever its priority, so "decide whether to keep this site" passes `--verify` as the first step.
- **Passed notes** (#120): rows recording a check that passed are dropped at a re-check instead of being counted as resolved.
- **Copilot Chat** (#159, #160): save only the finished file, never an untidied copy beside it; the Scorecard's site note no longer gets cut off in desktop Excel.
- **Docs** (#155): the user guide covers the accessibility work; the README points to the guide; a logo, banners, a tab icon and a history page are on the docs site.
- **Logo and banners** (#155): the mark (four area tiles and a green tick), banners in two sizes and a tab icon, in `docs/brand/`, shown on the docs site and the README.
- **History**: `docs/history.md`, a timeline of the project from the first audits to now, linked from the docs home page.
- **New name** (#161): the project is now WP Audit Skill, at github.com/sympmarc/wp-audit-skill, with the docs at sympmarc.github.io/wp-audit-skill. Old repo links redirect. The skill's own name changes in 1.9.0.
- **User guide** (#155): `docs/user-guide.md`, with a home page for GitHub Pages. Covers audits, the spreadsheet, re-checks, fixing, accessibility limits and Copilot Chat differences.
- **Replacement list**: two rows from real audits. XRDS-Simple (closed on WordPress.org; delete, nothing replaces it) and PuSHPress (not updated in about five years; WebSub is the maintained alternative).

## 1.8.0 (2026-12-30)

**Re-running audits:** not needed sooner. The next monthly re-check picks up the new checks. Before it, check older shared copies for ticks (`merge_ticks.py`), especially where an audit spreadsheet was sent to other people.

- **Plugin and theme cleanup** (#109, #110, #111, #112, #114, #115, #116): `plugin_checks.py` turns what the audit looked up into rows with consistent priorities: stale plugins and themes (closed on WordPress.org, two years without an update, not tested with recent WordPress, expired license), updates held back by the site's PHP, PHP upgrade leads (no release since the target PHP came out, or a stated maximum below it), a verdict for each inactive plugin (safe to delete, or check first, with what still uses it), blocks whose plugin isn't active, and settings, drop-ins and scheduled jobs left by removed plugins. `analyze_export.py` lists every non-core block namespace in published content. `references/plugin-replacements.md` is a maintained list of replacement leads, starting with old Gravity Forms copies; a test warns when a row is over a year old.

- **Copilot test plan** (#143): `docs/copilot-test-plan.md` holds the Microsoft 365 Copilot Chat tests, with prompts, what counts as a pass, and a results table. The README points to it.

- **Check the export first** (#140): `analyze_export.py` warns when the export is more than two weeks old, and, with `--expect-site`, when it's from a different site than the earlier audits. The instructions say to act on these and the missing-content warnings before building.

- **Pasting a fix by hand** (#136): `references/fixing.md` says how to reach the code view in both editors, to save a copy of the post first, to give the exact find-and-replace (or the whole post as a file when it has code samples), and to read the post back and compare it afterwards.

- **Logo, icon and header images** (#137): unused-looking files named the way WordPress names those crops (`cropped-…`, `…_site_icon.png`) are Info rows that say to check the site's settings before deleting, since exports don't include them. They stay out of the grouped folder rows.

- **Ticks in older copies** (#128): `merge_ticks.py` checks every older audit of the same site, including those in `Earlier audits`, for rows ticked, dates, owners and notes the newest lacks, matching rows by what they say. It skips files not saved since the last check (each file's own saved time, remembered on a hidden "Older files checked" tab), marks rows the newest found again and set-aside files as needing the owner's word, and merges only approved changes into a copy of the newest. Re-checks record last month's file as checked.
- **Delivering in Copilot Chat:** a changed spreadsheet is delivered as a new, uniquely named file in Created (it can't be saved back over the original), never as a `sandbox://` link. Checking an existing spreadsheet makes its own `findings.json` and carries verify, suggested steps, the rebuild and verify again through without stopping.
- **Set-aside files without their folders:** `find_audits.py` and `merge_ticks.py` take `--set-aside FILE` for files that were in `Earlier audits`, since Microsoft 365 Copilot Chat copies files into one flat folder.
- **New since last check** (#139): a re-check lists what appeared since the last audit on the Scorecard (user accounts, plugins and security first), and the progress report counts new problems in the period.

- **Room in the instructions** (#144): `tools/skill_size.py` reports SKILL.md's size by section, CI prints it, and the tests fail above 18,500 characters. The access table and the `findings.json` field list moved to `references/connections.md` and `references/spreadsheets.md`, taking SKILL.md from 19,493 to about 17,100 characters.

- **Forms and form responses** (#95): every form on the site is listed (Jetpack shortcodes and blocks, forms in synced patterns, and other form plugins), with where it sends by domain only. Shortcode forms, which don't show in Jetpack's Forms list, are Low. Stored responses are counted by status, year (real or spam) and page: responses from a page with no form are Medium, responses over two years old and a recent spam spike are Low. No names, emails or message text are kept.

## 1.7.1 (2026-12-29)

Fixes for the January re-checks.

- **Missing Summary steps** (#113): when `--verify` fails because a tab's High rows have no High step, or the steps are out of priority order, `build_workbook.py --suggest-steps findings.json SUGGESTED.json` adds a step for each such tab and puts the open steps in order (done steps stay where they are). The assistant rewords the added steps, builds from that file and verifies again. Nothing is changed in the spreadsheet by itself. For a spreadsheet that already exists, `convert_workbook.py` turns it back into findings first.
- **Folders in `find_audits.py`** (#117): give it a folder and it searches it for spreadsheets, skipping `Earlier audits` and Excel's `~$` lock files, instead of reporting the folder as a file it can't open. Paths that don't exist or aren't spreadsheets are named plainly. A folder holding several sites' audits gets one file to work from per site, instead of one across all of them.

- **Last check kept when converting** (#129): `convert_workbook.py` now carries the Scorecard's Last check line, each area's grade at that check, and Resolved since last check, so a rebuilt spreadsheet no longer says "First check".

- **Chart IDs after recalculating** (#130): LibreOffice writes the first chart's ID as 0, which Excel's file checks reject (Copilot Chat's validator flagged it). `build_workbook.py --tidy-recalculated FILE.xlsx` fixes the IDs in the recalculated copy before it's delivered.

- **Recording fixes in older spreadsheets** (#131): `record_fixes.py` put today's Scorecard charts back into every file it saved, so a spreadsheet made by an earlier version (which has no charts) got empty charts over its notes. It now puts back only charts the file had, and says how to rebuild one to get them.

- **Work from the files** (#127): the assistant answers about an export or spreadsheet only by running the skill's scripts on the file itself, never from search results, copies files in with their folders, and always delivers a progress report as a file. Found in Microsoft 365 Copilot Chat, which otherwise answered from search.
- **The right site** (#125): the site address comes from the export when there is one, only audits of the same site count as earlier audits, and other sites' audits are never named.
- **Where the file is** (#126): in Copilot Chat, the assistant says the file is in Documents > Copilot > Created and never calls a folder in its own working space the owner's.
- **Version check when asked** (#124): always run, and when it can't connect, say so and link the latest release.

**Re-running:** not needed.

## 1.7.0 (2026-12-28)

From a monthly re-check and fixing session on sympmarc.com with 1.6.0: a large, old blog moved from WordPress.com, re-checked against a spreadsheet made by 1.1.0.

- **Re-checks match reworded rows** (#97): rows whose wording changed between checks or skill versions now match on the same tab and page, so they keep their First found date instead of being archived as fixed and added again as new. Old one-per-file unused media rows and per-page http:// rows from earlier versions combine into the new grouped rows. On sympmarc.com this took "resolved" from 689 to 24.
- **Work done stays put when fixed rows are archived** (#99): archived rows count with the same kind of problem on their original tab, so a re-check that archives fixes no longer lowers the figure.
- **Hidden but focusable links** (#98): the live accessibility check now looks for `aria-hidden` before calling a link unnamed, and reports hidden links that keyboard users can still reach as a keyboard problem (usually Medium), with `tabindex="-1"` as the fix.
- **Links the export script couldn't read** (#96): a link with a placeholder host such as `http://[your blog URL]/` no longer stops the analysis; it's listed as "Links whose address can't be read" (Low).
- **Mistyped and example hosts** (#105): `http://twitter/name` and the like are "Mistyped links to well-known sites" (Medium); `servername`, `localhost`, `intranet` and other placeholder hosts in tutorials are "Example server names in links" (Low).
- **Fewer false leads on old posts** (#104): "coming soon", template placeholders and form mentions in posts over a year old start at Low, with a note that they may be about the topic.
- **Live Writer codes** (#101): file names like `…<hex code>@live.com_SThumb.jpg` are listed as Info ("Live Writer codes in file names"), not as email addresses.
- **Must-use leftovers are leads** (#100): confirm a deleted plugin's must-use file is still listed before reporting it.
- **Fixing guidance** (#102): check each post's web address after saving (a draft with the same slug, or encoded characters, can change it), and make theme-level fixes in a child theme, the Site Editor or a must-use plugin, not the theme's files.
- **Keep ticks when rebuilding** (#103): `build_workbook.py findings.json SAME.xlsx --keep-ticks SAME.xlsx` rebuilds today's file during a fixing session and carries over Done, Date fixed, Owners and notes by what each row says.

**Re-running:** not needed. The next monthly re-check picks up the changes; if the last spreadsheet was made by an earlier version, expect fewer rows to be archived as fixed than before, which is the point.

## 1.6.0 (2026-12-28)

From ten real audits: sites of different types, some checked from their public address only, and some not the asker's.

- **Limited scores** (#86): when Security and server wasn't checked, fewer than half the areas that apply were graded, or it's an outside review, a "Limited" line appears beside the score saying why. The score itself is unchanged, so audits stay comparable. The summary across sites and the progress report say so too.
- **Whose site is it?** (#89): the first round asks whether it's the asker's site, one they look after, or someone else's. Someone else's gets an outside review: public pages only, no connection, export or sign-in, nothing that probes security, no offers to fix, and Summary steps written as suggestions for the owner.
- **Is it WordPress?** (#88): before the questions, the audit confirms the site runs WordPress. If it doesn't, it says so and stops, with no spreadsheet or grade.
- **Public content lists** (#84): with only a public address, the audit uses WordPress's public page and post lists, or the sitemap if those are closed, for a partial check of unlinked pages, broken links, dormancy and comments. `connection_to_export.py` accepts the lists' own fields. It never reads the public users list.
- **Links left from an old platform or server** (#85): links to hosts no visitor can reach (`server01:8080`, `localhost`, private addresses) are Medium, and links to this site with another platform's paths (`.aspx`, `/Lists/`) are grouped as leads to test.
- **More stale content** (#87): template placeholders left in the text, links and buttons with no address, seasonal sale pages, past years in SEO titles, pages that mention a form but have none, links to services that have closed (Google+ and the like) and the same paragraph under two headings.
- **Stricter final check** (#90): `build_workbook.py --verify` now fails when a tab has High rows but no High Summary step points to it, or when Summary steps are out of priority order. Building still only warns, so a draft can be made.
- **Passed checks** (#91): rows that record a passed check are warned about; they belong on What was checked.
- **Grouped unused media** (#92): on sites with more than 100 possibly unused files, the Unused media tab has one row per upload folder, and the full list is saved as `<Site> unused media YYYY-MM-DD.csv` beside the spreadsheet. At the first re-check after the switch, the old one-per-file rows are combined into the folder rows, not counted as fixed. This also fixes grouped rows being counted more than once.
- **Site names** (#93): the summary across sites shows every site as "Title (address)", whatever form the file stored.
- SKILL.md is shorter: the version-check details moved to the new `references/versions.md`.

**Re-running:** not needed. At the next re-check, audits whose Summary disagrees with their priorities will have to fix the Summary before the file is delivered.

## 1.5.0 (2026-12-26)

New checks, a summary across sites, and tests against earlier releases' spreadsheets.

- **Outside links** (#64): `facts.outside_links` lists every address on another site once, most used first, with the pages that use it. The instructions say to test them (all of them on a small site) and how to read the results: a redirect to a home page is a dead link, and a 403 may only mean automated checks are blocked.
- **Comments and spam** (#51): comment counts by status (names, emails and text are never copied), rows for comments open on posts over two years old and comments waiting for review, plus checks for a spam filter and who gets notifications.
- **Stale content** (#52): rows for "coming soon" or "under construction" pages, events that have ended but are still published, pages titled with a past year, and menu pages not edited in over three years.
- **Themes** (#49): checked alongside plugins (active theme, block or classic, child theme, updates, unused themes, edits made straight in the theme). They go on the Plugins tab, which keeps its name so older spreadsheets still match.
- **Email delivery** (#50): SPF, DKIM and DMARC records for sites with their own domain, and how the site sends mail.
- **Search visibility** (#53): the "discourage search engines" setting, sitemap, robots.txt, and missing page titles and descriptions on the main pages. A full SEO audit is suggested for more.
- **Live pages** (#65): on small sites, every post and page is opened at desktop and phone width; on larger ones, the home page, each main type, the most visited pages and pages likely to break.
- **Visits** (#66): yearly views, top pages and subscribers, read before opening live pages, used for priorities and to spot dormant sites.
- **Summary across sites** (#70): `sites_summary.py` reads the latest audit in each site's folder (skipping Earlier audits) and shows each site's score, grade, urgent problems, work done, any note and whether a re-check is due, optionally as a spreadsheet.
- **Tests** (#81): spreadsheets made by 1.2.0, 1.3.0 and 1.4.0 are kept in the tests and put through a re-check, recording fixes, finding the latest audit, a progress report and the summary across sites, so later releases can't break them. A test also checks that every script and reference is mentioned in the instructions, and warns when SKILL.md nears Copilot's limit.

**Re-running:** worth it at the next monthly re-check, which picks up the new checks. There's no need to run audits sooner unless you want the new checks now.

## 1.4.0 (2026-12-26)

How an audit runs, from first audits of WordPress.com sites.

- **Question 1** (#60, #69): where the assistant has tappable questions, it asks in two steps (New audit, Monthly re-check, Fixes or Progress report, then the choices under the one picked), so every choice fits. It says what it found in text first, and puts the default or its recommendation first. Without an earlier audit, it says the last three need one.
- **Start fresh** (#69): a new choice for sites with earlier audits. Earlier spreadsheets and reports move to an `Earlier audits` subfolder, which `find_audits.py` and the monthly reminder skip. `build_workbook.py --keep-history EARLIER.xlsx` carries the score history on, marking the new check "Fresh start". An audit from the same day is replaced only after asking.
- **No export needed on small sites** (#57): when a connection can read all the content of a site with about 25 posts and pages or fewer, the audit reads it through the connection, turns it into an export-format file with the new `connection_to_export.py`, and runs the usual analysis. Larger sites still need the export.
- **Logo, icon and header image** (#74): `analyze_export.py --used-media 84,86` counts media the site settings use, so they aren't listed as unused.
- **Is the site still needed?** (#55, #75): before the detailed checks, the audit looks for signs a site is dormant, nearly empty or replaced by a newer one, and tries the matching domain. If so, it says so before going on, makes "keep, make private, retire or point to the new site" the first Summary step, and adds a note beside the grade.
- **Site notes** (#55, #56): `site_notes` lines appear beside the score and grade, for example "Dormant or nearly empty: the grade says little about this site". Private and Coming Soon sites are rated by the harm problems do now, with the public priority in the evidence.
- **File names** (#76): one rule for `<Site>`: the name earlier audits use, or for a first audit the address without `www.` and `.wordpress.com`.
- **Leftover sites** (#71): sites the connection marks disconnected are mentioned in one line and never audited.
- SKILL.md is shorter: the export script's options moved to `references/checks.md`.

**Re-running:** not needed. On dormant or replaced sites, the next re-check adds the note and the first Summary step.

## 1.3.0 (2026-12-26)

Fixes and small changes, mostly from testing on WordPress.com sites.

- **Version check** (#54, #59): `check_version.py` falls back to the repository's version tags with git when the GitHub API is refused, and says why each try failed ("HTTP 403", "git exit 128"). The skill also checks when asked for its version, says a newly saved version takes effect in a new chat, and trusts a fetched release page only when it shows a newer version (a stored copy can be out of date).
- **Handled by host** (#58, #61): a new area status for checks the host runs, such as backups, scans and server on WordPress.com plans without plugins. Like Not applicable, it isn't graded. The access table now splits Users from Plugins (plugins need a paid plan on WordPress.com), and statuses are plain words, never "Probably".
- **WordPress.com uploads** (#62): addresses on `<site>.files.wordpress.com` are read as the site's own uploads, so sidebar images and old post settings no longer show as unused or broken.
- **File names as alt text** (#63): alt text such as `IMG_1276` or `cliff-walk-2` is reported as a Medium accessibility problem. A real word that matches the file name ("Lighthouse") isn't.
- **Serialized settings** (#67): counts and sizes inside serialized post settings are no longer read as image IDs, so unused images with low IDs are found. IDs stored under an ID key still count.
- **Progress chart labels** (#68): areas say "not applicable", "handled by host", "not checked" or "nothing to fix", and the labels have room for one line.
- **Plan renewal** (#72): Other checks includes the site's WordPress.com or Jetpack plan, its renewal date and auto-renew.

**Re-running:** not needed. The fixes apply from the next monthly re-check. On WordPress.com sites the re-check may find a few more unused images or alt-text problems.


## 1.2.0 (2026-12-25)

Visuals for the Scorecard and the progress report, plus everything listed under 1.1.5, which wasn't published on its own.

- **Scorecard visuals:** grades are shaded green, amber or red (now in a form Excel shows, not only LibreOffice). A bar beside Work done shows the share fixed. Under the area table, a chart shows each area's problems fixed and still open, weighted by importance like Work done, with "nothing to fix" or "not checked" beside areas that have no bar, and a second chart plots the score at each check (after the second check). The "How grades work" note and the credit follow the charts. The charts update as items are ticked, and `record_fixes.py` keeps them.
- **Progress report visuals:** `progress_report.py` gives grade tiles by area, the work-done bar and the score trend, and `--chart trend.png` draws the trend as a picture, with alt text.
- **Partial re-checks** (fix to #25 in 1.1.5): area statuses for areas that weren't re-checked are now kept.

**Re-running:** not needed. The visuals appear the next time each spreadsheet is built, at the monthly re-check.


## 1.1.5 (2026-12-25)

- **Partial re-checks keep their context** (#25): when `findings.json` has no Summary, What was checked rows or area statuses, the merge keeps the spreadsheet's, marking checks that weren't redone with the date they were last done. It says how many Summary steps a new Summary would drop.
- **Connection options** (#31): Jetpack's documentation now says agents can connect on every Jetpack site, including the Free plan, once MCP access is turned on under Jetpack > Jetpack AI > Settings. The skill says so (noting that some connector listings still mention Jetpack AI or Complete), suggests Read permissions only for an audit, warns that one WordPress.com connection reaches every site on the account, and adds the WordPress MCP Adapter for self-hosted sites without Jetpack.
- **Navigation blocks** (#23): pages reached only through a navigation block (a Site Editor menu) are no longer counted as linked. They're reported as a Low check, or as unlinked (Medium) with `--classic-theme` or when the live header and footer were checked.
- **Block settings** (#24): addresses inside block settings (`<!-- wp:... -->` comments) are no longer treated as links, so they don't hide unlinked pages or show up as broken links. Images named there still count as used.
- **Ticking the wrong file** (#26): `record_fixes.py` refuses a spreadsheet when a newer audit for the same site is in the same folder.
- **Quiet periods** (#45): the progress report notices when nothing was ticked and no re-check ran in the period, and suggests recording fixes or skipping the report.
- **Tidier instructions:** the rules for audit spreadsheets (names and saving, recalculating and delivering, which file to start from, converting older ones, building without the script) are now in one file, `references/spreadsheets.md`, instead of spread across SKILL.md, the re-check guide and the Scorecard notes. SKILL.md keeps a short summary and drops from 19,961 to about 18,000 characters, leaving room under Copilot's 20,000 limit. `connections.md` is headed "Connecting to the site", since it covers every option. Jetpack backups and scans are noted as needing those services active.
- **Release builds** (#15, #47): the LibreOffice install step in the test and release workflows stops after 5 minutes, so a slow package server fails quickly and the run can be retried.
- **ChatGPT** (#32): README install steps for ChatGPT (Plugins > Skills > Add > Upload from your computer) and notes from testing. A test checks that every file in the ZIPs is readable, which ChatGPT needs.

**Re-running:** not needed. The navigation-block and block-settings fixes can move a few pages between Unlinked pages and Broken links at the next monthly re-check.

## 1.1.4 (2026-12-23)

Fixes from the first complete audits in Microsoft 365 Copilot Chat (#1) and the ChatGPT test (#2).

**How a run starts**
- **First-run note** (#33): shown word for word, including the line with the credit.
- **All seven task choices** (#34): offered as written, with the re-check first when there is an earlier audit.
- **What can't be checked** (#35): named before the owner agrees to go ahead, with what would fill the gap.
- **Defaults and folders** (#36): the skill's own defaults are shown beside the questions, and earlier audits are looked for before asking.
- **An audit from today** (#38): asks whether to continue from it, re-check it or run a new one, and never replaces it with a run that checked less. If something found later changes the plan, the skill stops and asks.
- **Exports in storage** (#43): offered only if they can be opened; otherwise the skill asks for the file to be attached.

**What you get**
- **The real spreadsheet, or a plain "it couldn't be delivered"** (#37): never a shortened or rebuilt copy. `build_workbook.py --verify` checks a file for every tab and row, and that the Done boxes still work. In Copilot Chat, files go to OneDrive, Documents > Copilot > Created, and only the final one should be saved, because each save there makes another copy. Links between tabs are now stored as links inside the workbook, not as outside addresses. `find_audits.py` no longer suggests working from an incomplete file.
- **`http://` links in one row** (#39): counted apart from links that may be broken. Re-checks combine the old rows for each page without counting them as fixed.
- **Series, category and tag pages** (#40): recognized from the terms in the export, so working listing pages aren't reported as broken.
- **Email addresses** (#41): replaced wherever they appear in file names, titles and links, except on the User accounts tab. Files with an address in their name get their own row, because the public web address shows it.
- **Priorities** (#42): reviewing the script's starting priorities is a required step. Until it is done, the grades are marked provisional. The build warns when the Summary and the detail tabs disagree.

`SKILL.md` stays under Copilot's 20,000 characters: advice on connecting a site moved to `references/connections.md`, and building without the script to `references/scorecard.md`.

## 1.1.3 (2026-12-23)

- Microsoft 365 Copilot Chat refused the 1.1.2 ZIP too: it accepts only script files (`.py`, `.js`, `.sh` and similar) in `scripts/`. openpyxl and et_xmlfile now ship inside `scripts/openpyxl_bundle.py`, written to a temporary folder on first use, and their licences are in `references/third-party-licenses.md`. The packaging script and a test now check Copilot's file-type and folder-depth rules.

## 1.1.2 (2026-12-23)

- Microsoft 365 Copilot Chat refused the 1.1.1 ZIP: files may be nested no more than three folders deep, and the bundled openpyxl went deeper. The library now ships as one file, `scripts/vendor.zip`, which Python imports from directly, with the licences in `scripts/vendor-licenses.txt`. A test keeps every file within two folders.

## 1.1.1 (2026-12-23)

Fixes from the first test in Microsoft 365 Copilot Chat (#1).

- **Ask first** (#27): a rule at the top of the instructions says to show the first-run note and ask the questions before reading an export or running anything, and that an attached export isn't a go-ahead. The first-run note keeps all five points. A first run is one with no earlier audit attached, mentioned or found in a connected drive. "Where should the spreadsheet go?" is now asked up front, files are saved once, and numbered copies (" 1", " 2") are never made.
- **Spreadsheets that update in Copilot** (#28): the release ZIPs include openpyxl 3.1.5 and et_xmlfile 2.0.0 (pure Python, MIT; notices in `scripts/vendor/licenses`), used only when openpyxl isn't installed. Spreadsheets ask Excel to work the formulas out on opening, so the Scorecard shows grades even where the file couldn't be recalculated. If a spreadsheet still has to be built by hand, its Scorecard says the grades are fixed as of that date.

## 1.1.0 (2026-12-23)

- **Converting older spreadsheets** (#12): `convert_workbook.py` turns a spreadsheet made by an earlier version into the current layout, keeping ticks, owners, dates, Summary steps, Archive and History. It adds kinds, marks notes as Info on request, and moves "Not yet checked" rows to What was checked. The re-check script, progress report and fix recording now point to it instead of failing.
- **Finding the latest spreadsheet** (#11): `find_audits.py` compares audit files by the site, date and ticks inside them, says which to work from, and warns about duplicates, an older copy with more ticks, and mistyped names such as `.xlsx.xlsx`. It never renames or deletes anything.
- **Recording fixes made elsewhere** (#13): a new task in the first question. `record_fixes.py` lists open rows to match against what the owner says, then ticks only the approved ones with the date fixed and a note.
- **Lighthouse page scores** (#17, #18): the accessibility checks explain Google Lighthouse and its limits. Scores recorded under `lighthouse` go on a Page scores tab after Accessibility, with the median and lowest on the Scorecard and in progress reports. Re-checks keep earlier pages and replace those checked again.
- **Progress report scores** (#16): when the spreadsheet itself shows a different score from the report (it was made by an earlier version, or not recalculated since recent ticks), the report says so in one plain line instead of leaving readers with two numbers.
- **Exports with personal data** (#19): at the end of an audit, the skill lists the exports it used that may hold personal data and suggests deleting them or moving them somewhere restricted.
- **Reminder for the next re-check** (#20): the skill offers to set one, with whatever the assistant has, only with the owner's yes. The advice on re-checking sooner after big changes moved to `references/monthly-recheck.md`.
- **Update notice without a check** (#14): where the update check can't run (Microsoft 365 Copilot Chat), the skill says once which version this is and where new versions are posted.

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
