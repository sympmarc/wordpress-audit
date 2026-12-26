<!-- Part of the WordPress site cleanup audit skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

# Checks

Do only the areas in scope.

## Before the detailed checks

**Is the site still needed?** Look for signs that it isn't: a placeholder home page ("coming soon", "we're working on a new site"), no edits in a year or more, almost no visits (use yearly statistics where the connection has them), or very little content (a handful of posts and pages). If there are any:
- Try the domain that matches the site's address or name (for example `oldsite.wordpress.com` and `oldsite.org`) and open it. If it looks like the same owner's newer site, treat that as a lead to confirm with the owner, not a fact.
- Tell the user before going further, and offer a shorter audit.
- Add a line to `site_notes`: "Dormant or nearly empty: the grade says little about this site", or "May be replaced by https://…: confirm before acting on the rest".
- Make the first Summary step "Decide whether to keep, make private, retire or point this site to the new one", and say in its `notes` which later steps only matter if it is kept.
- If a paid plan is active, add a step to check its renewal, and whether a domain or email depends on it, before cancelling anything.

Leave the grades as the rules give them, so they stay comparable; the note explains them.

**Private and Coming Soon sites.** Visitors can't see them, so rate each problem by the harm it does now, and say in its `evidence` what the priority would be if the site were public. Add "Private site: priorities reflect harm now; re-check before making it public" to `site_notes`. Say before the questions that live-page checks and Lighthouse will be partly checked or not checked unless a browser is signed in to the site. When the site goes public, suggest a re-check that reviews those priorities.

## Running the export script

Options for `analyze_export.py`:
- `--include-store`: only if the user agreed to store checks.
- `--alias old.example.org`: the site had another hostname. WordPress.com upload addresses (`<site>.files.wordpress.com`) are handled without it.
- `--site https://…`: the export's address is wrong.
- `--classic-theme`: a classic (non-block) theme, whose menus aren't in the content.
- `--used-media 84,86`: media IDs the site's settings use, such as the site logo, site icon and header image. Read them from the connection's site settings where you can; an export doesn't include them.

`findings.json` has rows for each tab, plus `facts` (counts, shortcodes, order totals) to use in later checks.

## Areas

**Unlinked pages.** The script groups them: no links at all; linked only from unlinked pages; test, draft or template pages that are published; cart, checkout and other system pages. Posts, events and products count as reachable through their listings. Before calling a page unlinked, open a few on the live site, and look for links the script cannot see: widgets, sliders, pop-ups, theme options, page lists built automatically, and page builders that store content in their own tables. Remove false results. A page can be unlinked on purpose (a campaign, a QR code, an email link), so ask rather than assume.

**Broken links and content.** Test each suspect on the live site; old addresses often redirect. Delete rows that work and replace "NOT YET TESTED LIVE" with what happened. If there are too many, test the most-linked ones and say how many were tested. Also check duplicate titles, menu items that go nowhere or to an outdated copy, and shortcodes: compare the list in `facts` with active plugins, and look at a page to see whether raw `[code]` shows.

`http://` links to the site usually redirect and work, so they are one Low row; the pages are listed in `facts` under `http_links_by_page`. Give their total separately from links that may be broken. Category, tag, series and similar listing pages count as working when the term is in the export under its usual address; "Possible listing pages to check" are the ones that couldn't be matched.

**Drafts and private items.** Type, status, last edit and editor link.

**Users.** Accounts, roles, shared or outside logins, pending invites, and the site admin email. This tab names staff accounts, so tell the user before they share the file.

**Plugins.** For every plugin: active or not, what it does, and how this site appears to use it, with evidence from content, settings and orders. Say "not checked" where that is so. Verify before suggesting deletion of an inactive plugin: content may still depend on it.

**Store (if agreed).**
- Failed orders by month, payment method and number of IP addresses. A spike of small identical amounts suggests card testing; check whether that payment option is still on.
- Stale on-hold and pending orders.
- Coupons: 100% off, no expiry, no usage limit, expired. Check which products each applies to and whether they are still published.
- Enabled payment options that orders never use.

**Media.** Unused files are only "possibly unused": theme settings, widgets and sliders may not be covered. Before listing them, read the site logo, site icon and header image from the site's settings if a connection can, and pass their IDs with `--used-media`. With an export only, say on those rows to check the logo, icon and header image before deleting anything. Check every spreadsheet, CSV and archive that anyone with the address can download, without copying its contents anywhere. If a file's name contains an email address, the script hides the address and adds a row: the file's public address shows it to anyone. Never repeat the address.

**Accessibility.**
- In content (script): missing or blank alt text, linked images with no description, heading order, vague or raw-address links, tables without headers, frames without titles.
- On live pages: unnamed buttons and links, unlabeled form fields, contrast, keyboard menus and skip link, overlapping text, phone width. Check the home page and one page of each main type.
- Google Lighthouse helps here: an automated, open-source checker in Chrome DevTools and behind PageSpeed Insights that scores one page at a time for performance, accessibility, best practices and SEO ([overview](https://developer.chrome.com/docs/lighthouse/overview)). Run its accessibility audit on the home page and the main page types, or every page on a small site, and record each page's score and the problems it names in `findings.json` under `lighthouse` (see SKILL.md, section 5), so the spreadsheet shows them on a Page scores tab. Explain its limits to the owner: each check is pass or fail, so one pale word costs as much as a page of them; it doesn't always say which element failed; and it leaves out manual checks such as tab order and focus traps ([how the score works](https://developer.chrome.com/docs/lighthouse/accessibility/scoring)). A score of 100 means no automated check failed, not that the page is accessible, so still do the keyboard and phone-width checks by hand.
- List what was not tested (screen reader, checkout, forms, PDFs, captions).

**Security and server** (read-only).
- Backups: date of the latest, where it is kept, and whether a restore has been tested.
- Latest security scan; compare flagged versions with installed ones. WordPress, PHP, theme and plugin versions, including pre-release plugins.
- Login protection, firewall, downtime monitoring, edge cache or defensive mode, where offered.
- Metrics for the past 7 days: average and peak response time, requests, and shares of server errors (5xx), blocked (403) and rate-limited (429) requests.
- PHP error log for 7 days: read fatal errors on their own, grouped by date, plugin and message. Separate old bursts from ongoing errors. Note which plugin fills the log with warnings.
- Background job errors (Action Scheduler or cron). On a store, suggest checking WooCommerce > Status > Scheduled Actions for overdue tasks.
- Web log: sample 5xx and 403/429 requests to see which pages fail and which bots are involved. Say that it is a sample.
- Out-of-memory errors or 500s on `/wp-admin/export.php` explain a failed full export.

**Staff email (optional, read-only).** If an email connector such as Outlook or Gmail is connected, offer to search it for site problems that staff have reported: failed checkouts or labels, login trouble, lost form messages, spam, access requests, and plugin or hosting renewals and invoices. Search by the site's domain, the host, WooCommerce and plugin names, and words like invoice, renewal, license, locked out. Read only the threads that bear on the site, and skip unrelated mail such as payroll, personnel or other organizations. Report what is found as rows on the matching tab, with the dates and the roles involved but not names, addresses or message text, and mark them "from staff email, not yet tested". Say what was not found; no renewal email does not mean nothing is paid for. Never send, delete or label mail.

**Other checks.** Real-visitor speed, domain renewal and ownership, privacy, refund and shipping pages, who receives notification emails, data retention, outside links.

**Plan renewal.** On WordPress.com, or with Jetpack, Backup or another paid add-on, read the plan, its renewal or expiry date and whether auto-renew is on, if the connection shows them (the account's purchases or billing history, or the plan list). A lapsed plan can quietly turn off a custom domain, backups or plugins. Expiry within 60 days or auto-renew off is Medium, on the Other checks tab. Report the plan name and date only, never payment details. Where it can't be read, mark it Not checked and say where the owner can look: my.wordpress.com/me/purchases.

If the site shows a human-verification check, do not complete it; ask the user to.
