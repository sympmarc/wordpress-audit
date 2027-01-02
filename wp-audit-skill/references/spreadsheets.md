<!-- Part of WP Audit Skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

# Audit spreadsheets: naming, finding, converting, delivering

Every task that reads or writes an audit spreadsheet (a new audit, a re-check, a progress report, fixing, recording fixes) follows this file.

## Filling in findings.json

Add the other checks' results to `findings.json`, then fill in:

- `tabs`: rows with `priority`, `item`, `link`, `problem`, `fix`, `evidence`, `kind` and optional `owner`. Tabs: Accessibility, Unlinked pages, Broken links, Drafts and private, User accounts, Plugins, Store and media, Unused media, Security and server, Other checks.
- `kind`: the problem in a few words, the same on every row with it ("Images missing alt text"). Each kind is scored once, however many pages it affects. The script sets kinds; give your own rows one.
- `summary`: steps in priority order, each with `priority`, `action`, `why`, `tab` (where the details are) and optional `kinds` (the rows it covers), `owner` and `notes`. A step takes the priority of the most serious open rows it covers. Group related rows; aim for 10 to 20. Usual order: confirm backup; security; privacy; money; server errors; legal pages; things visitors see broken; housekeeping. Move up whatever prompted the audit. `first` (optional) lets one step lead whatever its priority: only for the dormant-site decision in `references/checks.md`.
- `priorities_reviewed`: true once you've reviewed the priorities; while false, grades are marked provisional.
- `area_status`: per tab, Checked, Partly checked, Not checked, Not applicable or Handled by host (only the first two are graded). A tab left out counts as Checked if it's in `tabs`, otherwise Not checked. An area not checked never gets an A.
- `coverage`: one row per check in `references/checks.md`, with `check`, `status` (as above) and `note`. Passed checks go here with a short note, never as rows. **A check you couldn't do is not a row:** "Security scan: not checked" goes here as Not checked, not as a High row.
- Optional:
  - `outside_review`: true for someone else's site reviewed from outside.
  - `site_size`: `{"pages": 223, "posts": 41, "media": 312, "other": {"event": 12}, "source": "the public page list", "not_counted": "media", "sampled": 7}`, any of them; otherwise the build counts from the export. What was checked starts with a Site size row either way.
  - `site_at_a_glance`: set by `analyze_export.py` (published content by type, oldest and newest edit, posts in the last 12 months, where the counts came from, and storage from the public media list). The Scorecard shows it under "Site at a glance"; `site_size` values win where both are given.
  - `site_notes`: one or two short lines beside the grade ("Dormant: the grade says little about this site").
  - `lighthouse`: live pages' Lighthouse accessibility scores (`page`, `link`, `score` 0-100, `date`, `issues`), on a Page scores tab with the median and lowest beside the grades.
  - `accessibility_deadline`, `hand_checks`, `wcag_checked`: see "Accessibility" in `references/checks.md`. A row may carry `wcag` (a list of criteria) to name what it fails.

## People and Services

Two tabs after Summary (#202). Fill them from `people` and `services` in `findings.json`; the merge and the converter keep them, and edits the owner makes on the tabs carry to the next check.
- `people`: `[{"name": "Pat", "roles": ["Site administrator", "Content editor"], "contact": "", "since": "", "confirmed": "YYYY-MM-DD", "notes": ""}]`. Roles: Content editor, Site administrator, Hosting account holder, Domain or billing holder, Consultant or volunteer. **Names come only from the user**, never from the site (accounts, bylines, author pages). With wp-admin or a connection, you may add rows with the name blank to prompt them: `{"name": "", "roles": ["Site administrator"], "notes": "3 Administrator accounts: who are they?"}`. On outside reviews, leave People empty unless the user fills it in.
- `services`: one row per outside organization the site depends on: hosting, domain registration, DNS, email, backups, payments and donations, forms and mailing list, analytics, security or CDN, paid plugins and themes, a developer or agency. `{"service": "Hosting", "provider": "...", "what": "...", "holder": "Pat", "renews": "YYYY-MM-DD", "cost": "", "found": "From the connection", "confirmed": "", "notes": ""}`. Fill in what the audit found (host, registrar, mail service from DNS, paid plugins), with `holder` blank unless the user named one. Outside reviews: only what public records show, no holders.
- Once at least one person is named, the build adds rows to Other checks: "Nobody named for a role" (hosting account or domain holder: High; site administrator or content editor: Medium) and "Services with no account holder" (domain, hosting or DNS: High; others: Medium). They clear when the owner fills the gap. With nobody named, there are no such rows: skipping the question doesn't lower the grade.
- The Owner column on every tab, and "Account held by" on Services, offer the People names as a drop-down; free text still works.

## Naming and saving

- Every audit spreadsheet is `<Site> site cleanup audit YYYY-MM-DD.xlsx`. `<Site>` is the name earlier audits use (`Brownell Library`, `LCHS`), the same every time; for a first audit, the address without `www.` or `.wordpress.com` (`sympmarc.com`, `teamsthursdayne`), unless the owner gives a name. Progress reports use the same `<Site>`; a folder you make is named for the full address. The date is the day of the run, in the owner's time zone.
- Save it once, in the folder from question 5. If that day's file exists, ask before replacing it, and never replace it with a run that checked less: add the difference to the name (`... YYYY-MM-DD export only.xlsx`). Never overwrite another day's file or save numbered copies (" 1", " 2").
- Older files keep their names. Pick the one to work from by content (`find_audits.py`), never by name.

## Starting fresh

1. Ask, then move the earlier spreadsheets and progress reports into an `Earlier audits` subfolder (never delete them; if you can't move files, ask the owner to). `find_audits.py` skips it, so re-checks see only the new audit.
2. Ask whether to keep the score history. If yes, build with `--keep-history "OLD.xlsx"` (the latest earlier audit): its History rows are copied and the new row is marked "Fresh start". If no, it starts as a first check.
3. Run a full audit. If one exists from today, ask before replacing it.

## Recalculating and delivering

**Big sites:** over 100 possibly unused files, Unused media has one row per upload folder and the full list goes to `<Site> unused media YYYY-MM-DD.csv` beside the spreadsheet; deliver both. At the first re-check after the switch, the old per-file rows are combined into folder rows, not counted as fixed.

**Recalculate before sending.** openpyxl saves formulas without results, so previews show every score as 0. Recalculate into a separate folder and send that copy:

```
soffice --headless --convert-to xlsx --outdir recalculated "<Site> site cleanup audit YYYY-MM-DD.xlsx"
```

Then run `build_workbook.py --tidy-recalculated recalculated/<file>.xlsx` (it fixes a chart ID Excel's file checks reject), and check that the Scorecard's B4, read with openpyxl `data_only=True`, holds a number. Without LibreOffice, say so: Excel works the scores out on opening. Take the grade from what `build_workbook.py` prints.

**Verify, then deliver that file itself:** `python3 -I <skill folder>/scripts/build_workbook.py --verify findings.json FILE.xlsx`. Never rebuild, shorten or edit it afterwards (ticks and scores depend on its exact symbols); to fix something, fix `findings.json` and build again.
- If verify says a tab's High rows have no High step, or steps are out of order: `build_workbook.py --suggest-steps findings.json SUGGESTED.json` adds the missing High steps and orders the open ones. Reword the added steps to say what to do, build from it, verify again, and date the rebuilt file today.
- To check a spreadsheet that already exists (is it ready to deliver?), turn it into findings with `convert_workbook.py AUDIT.xlsx findings.json` and verify that. Always run the scripts on the file; never judge it from what search shows.
- Never give a partial file the audit's name. If it can't be saved where the owner asked, use this assistant's usual save place or a download, and say where to move it. If it can't be delivered, say so: the audit isn't finished.
- **openpyxl:** if it isn't installed, the scripts use the copy bundled in the release. If `build_workbook.py` can't run at all, see "Without the build script". For Google Sheets, upload the Excel file; don't write cells one by one. If the owner already has an audit spreadsheet, update it and keep their ticks, owners and notes.

**In Microsoft 365 Copilot Chat:**
- A file can't be saved over its original, and every save makes another copy. Build and recalculate in your working space, then save only the finished, verified file, as a new file in Documents > Copilot > Created named `<original name> updated YYYY-MM-DD.xlsx` (for a rebuild, the audit's name and today's date) unless that's taken, with its link, never a `sandbox://` one. Name any extra copies to delete.
- It may run its own file check and report `XLSX_FORMULA_INVALID` on the Scorecard or Summary without naming a cell. The formulas use only functions Excel has had since 2007 (IF, SUMIFS, COUNTIF, IFERROR, SUMPRODUCT), so once `--verify` passed, say the skill's check passed and the warning names no formula. Suggest opening it in Excel to confirm, and never accepting Excel's offer to repair it.

## Which spreadsheet to start from

Copies pile up, so before a re-check, progress report, fixing or recording fixes, find the right one by what's inside it, not its name or date:
1. Gather every audit spreadsheet in the owner's audit folder and any other folder they mention, and Copilot Chat's OneDrive Documents > Copilot > Created. With a cloud drive connector, list the folder and download each.
2. Run `python3 -I <skill folder>/scripts/find_audits.py FOLDER` (or the files). It skips `Earlier audits` and Excel's `~$` lock files, lists each file's site, date, steps done, rows ticked and layout, newest first, and names the file to work from for each site: use the one for this site (ask if unclear) and don't mention the others.
3. Act on its warnings. Two files for one site with the same date: show both and ask. Point out mistyped names (`.xlsx.xlsx`) and stray copies and suggest renaming or deleting them; never do either yourself.
4. Check the older copies for ticks (next section).

## Ticks in older copies

People keep ticking the copy they were sent after a newer one exists. So **every time** you work from an audit (including a new audit when there are earlier ones), check all older audits of the site first, `Earlier audits` included:

```
python3 -I <skill folder>/scripts/find_audits.py ticks check NEWEST.xlsx FOLDER [FOLDER ...] --out changes.json
```

If copying the files lost their folders (Copilot Chat puts them in one flat folder), add `--set-aside` with each file that was in `Earlier audits`, here and for `find_audits.py`, from the owner's folder listing. Never say a file was outside `Earlier audits` because the copies sit side by side.

It only reads. For each older file it says skipped (not saved since the last check: the newest audit remembers each file's saved time), nothing new, or changes: rows ticked done, fixed dates, owners and notes the newest lacks, matched by what rows say, not row numbers.
- Say in a line which files were checked, skipped or had changes. Run it even when nothing seems changed: only it knows which files were saved since.
- Show the changes and ask before merging. **ask** (found again in the newest audit) and **set aside** (from `Earlier audits`) changes need the owner's word for each. A different owner is never replaced; mention it. Changes with no matching row can't be merged: list them for the owner.
- Remove unwanted changes from `changes.json` (keep its `files` list whole), then `python3 -I <skill folder>/scripts/find_audits.py ticks apply NEWEST.xlsx changes.json NEWEST.xlsx`. It fills only blanks, records every file as checked, and never changes an older file. Recalculate and deliver as above, and suggest telling everyone which file is current.

## Older spreadsheets

The merge and `record_fixes.py` stop on a file from an earlier version of the skill, and the progress report says so.
- With a Scorecard and Item and Priority columns (but no Kind column, or a points-based Scorecard): `python3 -I <skill folder>/scripts/convert_workbook.py OLD.xlsx findings.json`, adding `--info "Item prefix|..."` for notes and passes that aren't problems. It keeps ticks, owners, dates, Summary steps, Archive and History, gives rows a kind, and moves "Not yet checked" rows to What was checked. Show the owner its report, build, then merge this month's results into the new file.
- Without those: convert by hand. Write every finding into `findings.json` with a priority, kind and Done state (ticked or marked done: `"done": true`), carry Summary steps over, mark notes and passes Info, then build, recalculate and deliver.
- Either way, tell the owner it was converted and its grades start from this check.

## Without the build script

Only when `build_workbook.py` can't run at all (no openpyxl, installed or bundled); a problem saving or sending isn't a reason. Build the same tabs and columns with your own tools, with every row in `findings.json`. Take the grades from the scoring rules in `scripts/wp_audit_common.py`, write them as values, put "Grades as of YYYY-MM-DD; they won't change as items are ticked until the file is rebuilt with build_workbook.py" under the Scorecard title, and tell the owner.

# How the Scorecard grades a site

Rules in `scripts/wp_audit_common.py`, explained on the tab:
- **Area grades** come from the worst open problems, each kind counted once: F for two or more kinds of High, D for one, C for three or more kinds of Medium, B for one or two, A for only Low. Info never counts. Areas not checked show a dash.
- **Overall score** averages the area grades (A 95, B 85, C 72, D 55, F 35), with Security and server counted double, Store and media 1.5 times, Drafts and private and Unused media half. While urgent security, money or privacy problems are open (High kinds in User accounts, Store and media, Security and server or Other checks), it's held at 69 (C) for one or two and 54 (D) for three or more. Grade: A 90+, B 78+, C 63+, D 45+, F below.
- **Work done** is the share of all problems found, weighted by importance, that's fixed or archived. Archived rows count with their kind on their original tab, so archiving at a re-check doesn't change it. It moves with every fix: use it for progress and the grade for where the site stands.
- It also shows areas and checks covered, open problems, the urgent count and, after a re-check, last month's grades.

Everything is a formula, so it updates as items are ticked. Never call the grade a security rating or a guarantee.

**Visuals.** Grades are shaded (A and B green, C amber, D and F red). A bar beside Work done fills one block per 5%. Under the area table, one chart shows each area's share fixed and open, weighted like Work done (figures in hidden columns L to N; an area with no bar says "nothing to fix" or "not checked"), and another plots the overall score at each check from History (from the second check). Describe them from the same numbers when asked.

**Page scores.** Recorded Lighthouse scores go on a Page scores tab, with the median and lowest under the area table. Lighthouse runs automated pass-or-fail checks per page; the Accessibility grade counts open problems site-wide, Low ones included, so high page scores and a low grade can go together. Neither is a compliance review.

**Limited.** When Security and server wasn't checked (Handled by host is fine), fewer than half the areas that apply were graded, or it's an outside review, a "Limited" line beside the score says why. The score is worked out the same way, so audits stay comparable; the summary across sites and the progress report say so too. When an outside review couldn't read the site's content (public lists closed), set `content_checked: false` (or `site_size` with no pages or posts): the Scorecard shows no score or grade, only the findings.

# Monthly re-check

The goal is one spreadsheet that stays current: same tabs, ticks and notes kept, new problems added, fixed ones cleared away.

## Steps

1. Start from the latest spreadsheet ("Which spreadsheet to start from"), converting it first if it's from an earlier version ("Older spreadsheets"), and merge approved ticks from older copies ("Ticks in older copies"). Get a fresh export. The new file is dated today; never overwrite another day's.
2. Ask, if not answered, what to do with resolved items: **Archive** (default: an Archive tab with the date and how each was resolved), **Purge** (delete them) or **Keep** (leave them ticked on their tab, to see this month's fixes first).
3. Run the checks again with the same scope unless the owner wants changes, and write `findings.json` as in SKILL.md, section 5. Include every rechecked tab, even empty (`"Plugins": []`): a tab left out counts as not rechecked and its open rows stay. A partial re-check needs only the rechecked tabs and their What was checked rows; the merge keeps the Summary steps, coverage and area statuses it isn't given, dated when last done. Pass a new `summary` only when the steps should change, with every step that still applies (the merge says how many it would drop).
4. Merge, build, then recalculate and deliver as above:

```
python3 -I <skill folder>/scripts/update_workbook.py "LATEST AUDIT.xlsx" findings.json merged.json --resolved archive
python3 -I <skill folder>/scripts/build_workbook.py merged.json "<Site> site cleanup audit YYYY-MM-DD.xlsx"
```

5. Rewrite the Summary for this month: drop finished steps, add new ones, re-order by priority. Unchanged steps keep their ticks and notes.
6. Follow SKILL.md, section 6, then tell the owner what changed: the grade and work-done change; how many are new, still open and resolved (the build prints "New since last check", also on the Scorecard: name new user accounts, plugins and High rows first, since they may mean someone changed the site); which were ticked but are still found; anything open for several months. Offer a progress report (`references/reports.md`) if the owner reports to anyone.

**What the merge does** (read its counts before building):
- Keeps Done, Owner, Date fixed, Notes and First found for anything found again. Rows ticked, or no longer found on a rechecked tab, are resolved. A row ticked but still found is unticked, saying so in Evidence.
- **Priorities:** a row found again keeps its reviewed priority unless the new one is High. New rows of a kind already there start at that kind's usual reviewed priority and say so in Evidence, so the review only needs new kinds and changed rows.
- **Checked and found fine:** a row ticked Done with evidence starting "Tested ... works" (or saying "not a problem") stays closed when found again and goes to the Archive as "Checked, not a problem". Use that wording for a false lead instead of deleting the row.
- **Found by hand:** open rows on Accessibility, Broken links, Unlinked pages, Unused media or Drafts that the script couldn't have made stay open and are listed: confirm each with the owner.
- **Rule changes:** on a spreadsheet from an earlier version, rows a changed check no longer finds go to the Archive as "No longer found (the check changed since ...)", not counted as resolved. Per-page `http://` rows from older files are combined into the one site-wide row.
- **History:** the last check's row is updated to the score it ended at.
- **Accessibility:** the deadline and last hand checks are kept unless this check sets new ones. Redo the hand checks on pages that changed, and say which criteria changed.

"No longer found" isn't proof of a fix: the check may have changed or the export been incomplete. If the export or access is narrower than last month, say so and leave that tab out of `findings.json` to keep its rows.

## When to re-check

Monthly suits most sites: plugins go out of date, links break, new pages go up unlinked. Sooner after a PHP or WordPress upgrade, a redesign, a move to a new host, several plugins added or removed, a security scare or edits nobody recognizes, or before a launch, fundraising drive or event. On a busy store, failed orders and coupons can be checked weekly. More frequent full runs rarely help a small site: little changes in a week, each run costs usage and a fresh export, and downtime or malware needs the host's or Jetpack's monitoring, not an audit.

# Fixing things

Start from the latest spreadsheet ("Which spreadsheet to start from"). Ask which steps to work on, then go one step or batch at a time: say exactly what will change, get approval, make it, check the live page.

- Confirm a recent backup before the first change and before any bulk deletion. Published edits go live immediately.
- **Database copies you make** (`wp db export` before a search-and-replace, say): put them outside the web root, and delete them once the change is checked. Confirm they're gone (`ls ~/*.sql`) and say so in the fix's note.
- **PHP, WordPress or major plugin updates:** on a staging site first. If staging breaks after a PHP update, deactivate plugins one at a time there to find the cause, and update, replace or remove it before changing the live site. After a live change, confirm the version, load key pages, reread the error log, and ask the owner to test checkout and forms.
- **Unlinked or old pages:** unpublish before deleting, and add a redirect if the address may be bookmarked or printed.
- **Alt text:** saving it in the Media Library doesn't update most images already placed in content; edit those pages too. Approved batches of about 20; never guess who is in a photo.
- **Unused media and plugins:** remove in small batches, checking the site after each.
- **Testing a restore** (#226). A backup service saying the copy "finished" isn't proof. Restore to a staging copy, then before ticking the row:
  1. Compare WordPress core on both (`wp core version --path=<live>` and `--path=<staging>`). If staging was set up with a blank install, download live's version first (`wp core download --version=X --skip-content --force --path=<staging>`), then copy.
  2. Load the home page, an old post, a recent post and an image. Run `wp eval 'echo 1;' --path=<staging>`: a fatal error there names the plugin or file that failed.
  3. Read the restore log (Jetpack: its backup tool's restore log). Many "invalid response" warnings mean files weren't read from backup storage. A `WC_Install::install()` warning on a site that never ran WooCommerce is harmless: say so, so the owner isn't alarmed.
  4. Passed: tick it, with the date and what was checked. Ran but failed: leave it open, and put "Started, not passed" and what was found in the note, with the next step. That's still useful progress.
  Keep commands short and give `--path=` every time: host web terminals often can't paste on a phone and return to the home folder between sessions.
- **After a DNS change,** look up every record it touched again (DKIM selectors included, such as `<selector>._domainkey`) before ticking the row. Switching a proxied record to DNS only, or tidying records at Cloudflare, can make a record disappear.
- **Saving a post can change its address.** WordPress adds "-2" when another item, even a draft copy, has the same slug, and may rewrite encoded characters (`%e2%80%93`). Note the slug before saving, compare it after, and put it back if it changed (rename the clashing item's slug first). Say in the note if an address changed and whether the old one redirects.
- **Theme-level fixes:** never edit the theme's files (updates overwrite them). Read the template first, then use a child theme, the Site Editor or a small must-use plugin, and tell the owner the file's name so it can be removed if the theme changes.
- **Record every fix on the Summary tab:** tick Done, fill in Date fixed, add a short note, and tick the matching detail rows. A fix not on the list gets a new step.
- **Adding a row or step, or changing a priority, mid-session:** edit the findings and rebuild today's file with `build_workbook.py findings.json "SAME.xlsx" --keep-ticks "SAME.xlsx"`: it carries over Done, Date fixed, owners and notes by what each row says.
- At the end of a session, record what was done in the latest spreadsheet straight away with `record_fixes.py` (next section).

## When the owner has to paste a fix

Some fixes can't go through a connection: no write access, or the connector refuses the post (a link that looks like a key, such as a Power BI embed, can be blocked; tell the owner and give the steps below, never get around the block). Pasting HTML is where posts get damaged: pasted into the visual view, markup is saved as visible text, and saving a classic post from the visual view can rewrite the rest (code in `[sourcecode]` shortcodes gets wrapped in `<pre>`). An old post may have no revision to go back to.

1. **Save a copy of the raw content first** (from the connection or the export).
2. **Say how to reach the code view:** block editor, Options (⋮, top right) > Code editor; classic editor, the Code tab above the text box (Text on older versions). The menu or tab, not a keyboard shortcut.
3. **Give the exact text to find and its replacement;** for a post with shortcodes or code samples, the whole corrected post as a file to paste over everything in the code view.
4. **Warn:** paste only in the code view, save (Update) before switching back, and never switch a classic post with code samples to the visual view.
5. **Read it back:** fetch the post, compare it with the saved copy (only the intended lines should differ), and check the live page.

# Recording fixes made elsewhere

Fixes made in another chat, by staff or by the host get ticked off so the Scorecard, re-checks and progress reports know. It doesn't check the site, so it's quick.

1. Find the latest spreadsheet ("Which spreadsheet to start from"; convert one from an earlier version first). `record_fixes.py` refuses a file with a newer audit of the site beside it; record the fixes in the newer one, and use `--not-latest-ok` only if the owner says that file is right.
2. Ask what was fixed, and roughly when. Pasted notes, an email or another chat's summary all work.
3. List the open rows with the script and match them to what the owner said. Run it before showing any row, even one the owner names ("the first broken link"), rather than reading rows from the file yourself: it leaves out rows already ticked and merged. Search a few words at a time. Unused media is left out: tick those with a re-check.

```
python3 -I <skill folder>/scripts/record_fixes.py list "<Site> site cleanup audit YYYY-MM-DD.xlsx" --search "coupon"
```

4. Show the matches, with the date fixed for each, and anything you couldn't match. Tick nothing until the owner agrees; something partly fixed stays open.
5. Write the approved matches to `fixes.json` (`[{"tab": "Store and media", "row": 7, "date": "YYYY-MM-DD", "note": "Coupon deleted"}]`; `"tab": "Summary"` for steps) and apply them, saving over the same file (in Copilot Chat, as `<original name> updated YYYY-MM-DD.xlsx`, and don't rename it back):

```
python3 -I <skill folder>/scripts/record_fixes.py apply "<Site> site cleanup audit YYYY-MM-DD.xlsx" fixes.json "<Site> site cleanup audit YYYY-MM-DD.xlsx"
```

   Notes go in the Notes column of Summary steps and are added to Evidence on other rows. Use only the owner's words (how, who); if they said nothing, leave `note` out.
6. Recalculate, and tell the owner the new grade and work done. If you can't recalculate, say the Scorecard updates when the file opens in Excel. A ticked row still found at the next re-check is unticked again, so ticking is safe.
