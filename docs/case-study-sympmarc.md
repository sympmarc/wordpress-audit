<!-- Part of WP Audit Skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

# Case study: sympmarc.com

[sympmarc.com](https://sympmarc.com) is Marc D. Anderson's blog, and the site the skill was first pointed at in earnest. It's a big, old WordPress site: over 1,100 posts going back to 2008, moved from WordPress.com to shared hosting at HostGator years ago, connected to WordPress.com through Jetpack, with Cloudflare in front. Marc owns it and is happy for its findings to be shared: transparency is the point. Nothing here comes from commenters, form responses or anyone else's data.

## The timeline

Four checks in two weeks, each with the version of the skill that was current that day:

| Check | Skill | Score | Urgent problems open | Work done |
| --- | --- | --- | --- | --- |
| 19 Dec 2026, first audit | 1.0 | 69 (C) | 1 | 27% |
| 23 Dec 2026, re-check | 1.1.0 | 69 (C) | 1 | 27% |
| 28 Dec 2026, re-check | 1.6.0 | 82 (B) | 0 | 49% |
| 1 Jan 2027, re-check | 1.9.1 | 84 (B) | 0 | 56% |

The score was held at 69 until the last urgent problem (restores that didn't work) was fixed, which is what the cap is for: a site with an open security problem shouldn't look like a B however tidy the rest is. Work done is the steadier measure of effort. It moved with every fix.

![The sympmarc.com Scorecard on 1 January 2027: 84 (B), no urgent problems, 56% of the work done, 4 of 17 Summary steps done, with charts of fixed and still-open problems by area and the score rising from 69 to 84 over four checks](sympmarc-scorecard-2027-01-01.png)

## What it found, and what was done

**Security and access**
- The only administrator account used a login name that was easy to find, and it was under steady attack. Fixed the first day, with two-factor sign-in.
- Backups ran, but a restore had never been set up: the backup service had no server credentials, so a restore would have failed when needed. Set up on 28 Dec; that cleared the last urgent problem and let the score rise. Testing one restore to a staging copy is still on the list.
- A connection key had been shared in a chat. Dealt with the first day.
- Later checks found old full database dumps in the hosting account's home folder, left by past migrations, holding years-old copies of user and form data. They weren't reachable from the web, but nobody remembered they were there. That led to a new check in 1.10.0 (#224).

**Content and links**
- Raw shortcodes visible to readers (`[listly]`, `[slideshare]`, `[important]`, `[notice]`) from plugins long gone: fixed on 19 Dec.
- 230 of 265 posts with old SyntaxHighlighter code samples converted to WordPress's own code blocks, so the plugin can eventually go. The last 35 are the tricky ones (code inside other code).
- Mistyped links such as `http://twitter/name`, links to `.aspx` pages from the SharePoint years, and image links to the old WordPress.com addresses: fixed on 28 and 29 Dec.
- The Site Address was switched from `http://` to `https://` on 1 Jan. Over 2,300 `http://` links to the site remain in old posts: they redirect and work, so that's a Low, housekeeping row.

**Accessibility**
- Featured-image links on the home, archive and author pages were hidden from screen readers but still reachable with the Tab key, so keyboard users landed on something silent. The fix was a small must-use plugin that adds `tabindex="-1"` to those links, rather than editing the theme, which updates would overwrite.

**Plugins**
- Two plugins closed on WordPress.org (XRDS-Simple, and Code Syntax Block), and others not updated in years. By 1 Jan, XRDS-Simple, PuSHPress and WP-PageNavi were deleted and Code Syntax Block replaced.
- A leftover "troubleshooting mode" file from the Health Check plugin, still loading after the plugin was gone: removed.
- Three overlapping page caches (WP-Optimize, Jetpack Boost and Cloudflare): sorted out on 1 Jan, with the free option: WP-Optimize for pages, Cloudflare for static files, Boost for CSS and scripts.

**Privacy**
- The privacy policy was dated May 2018 and had empty sections. A new one was published on 29 Dec, with a decision to keep contact-form messages for two years and then delete them, and the 852 stored responses dealt with to match.
- Google Analytics was removed (with Site Kit, which was there only for it) rather than adding a cookie banner, and the privacy policy updated to say so.

## What the audit couldn't check

On a host other than WordPress.com, the connection can't see the server: PHP error logs, the MySQL version, or the host's own backups. Those are on the Summary as steps for the owner ("Ask the host to upgrade MySQL 5.7 and check the PHP error log since the 8.5 upgrade"), and marked Not checked on What was checked, rather than guessed at.

## What went wrong in the skill

Running it on a real, messy site is how most of the skill's fixes were found. A few examples:

- **689 fixes that weren't.** An early re-check reported 689 rows resolved when 9 things had been fixed: the new version reworded rows, and the merge treated every reworded row as gone. Fixed in #97, which matches rows by what they say.
- **Priorities reset every month.** A re-check put every row back to the script's starting priority, undoing the review. Fixed in #209.
- **Rows that had been tested and found fine came back** as new findings. Fixed in #210: a row ticked with "Tested: works" stays closed.
- **WordPress's own old embed blocks** (`core-embed/`) were reported as coming from a removed plugin. Fixed in #211.
- **The score history** kept each check's first-built score, not the score after fixes were ticked. Fixed in #222.

## Still to do

The 1 Jan Summary has 13 open steps, mostly Low: testing a restore, the database dumps, the MySQL and error-log question for the host, the last 35 code-sample posts, closing comments on old posts, 109 drafts to triage, refreshing a few old pages, alt text on old posts, and DKIM and a stricter DMARC setting for the domain's email. The next monthly re-check will show how far those got.
