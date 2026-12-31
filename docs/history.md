<!-- Part of WP Audit Skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

# History

How WP Audit Skill came to be, for posterity. Dates are US Eastern time. Each release's details are in the [changelog](https://github.com/sympmarc/wp-audit-skill/blob/main/CHANGELOG.md).

## Before GitHub (early to mid December 2026)

The skill grew out of volunteer work on two WordPress sites in Little Compton, Rhode Island: the Little Compton Historical Society and Brownell Library. Both had years of pages, plugins and user accounts nobody could fully account for. Working through them with Claude, Marc turned the steps that kept repeating into a skill.

- **LCHS:** the first question was which pages visitors could no longer reach. Exports don't include footer or widget links, so collecting links from the live site became a required step.
- **December 17:** the first Brownell Library audit spreadsheet, made with the pre-release skill.
- **December 18:** at Brownell, a staging copy showed that one plugin, an old copy of Gravity Forms, was what crashed the site on PHP 8.x. The donation form was rebuilt in WPForms, Gravity Forms was removed, and the live site moved to PHP 8.2 and then 8.4. "Test on staging, isolate one plugin at a time" went into the skill's fixing steps.

## December 2026

| Date | What happened |
| --- | --- |
| Dec 19 | Repository created (initial commit). |
| Dec 20 | **1.0.0** released, with a ZIP for Claude and one for Microsoft 365 Copilot Chat. First blog post: [I Had Claude Audit My WordPress Sites – Here's the Skill](https://sympmarc.com/2026/12/20/wordpress-cleanup-audit-skill/). **1.0.1** that evening: version numbers and the update check. |
| Dec 21 | **1.0.2**: one file-name pattern for every audit spreadsheet. |
| Dec 23 | **1.1.0**: converting older spreadsheets, finding the latest one, recording fixes made elsewhere. **1.1.1 to 1.1.4**: learning Copilot Chat's rules for skills one failed upload at a time (folder depth, script-only folders, no network). |
| Dec 25 | **1.1.5** and **1.2.0**: partial re-checks, and colored grades, a work-done bar and charts on the Scorecard. |
| Dec 25–26 | **1.3.0 to 1.5.0**: host-handled checks, tap-to-answer first questions, "Start fresh", no export needed on small sites, outside links, comments, stale content. |
| Dec 28 | **1.6.0**: "Limited" scores, "Whose site is it?", the WordPress check. Second blog post: [I Spent the Holiday Improving My WordPress Cleanup Audit Skill](https://sympmarc.com/2026/12/28/wordpress-site-cleanup-audit-i-spent-the-holiday-improving-my-wordpress-cleanup-audit-skill/). **1.7.0** the same night, after a re-check reported 689 fixes when there had been nine. |
| Dec 29 | **1.7.1**: fixes found by re-checking real sites. Real (anonymized) exports added as test fixtures. |
| Dec 30 | **1.8.0**: ticks carried in from older copies, "New since last check", plugin and theme cleanup, the replacement-plugin list. A full day of testing in Microsoft 365 Copilot Chat with a written test plan. Third blog post: [Version 1.8.0, and Copilot Does Exactly What You Ask](https://sympmarc.com/2026/12/30/wp-audit-skill-version-1-8-0-and-copilot-does-exactly-what-you-ask/). |
| Dec 30 | Docs site and [user guide](https://sympmarc.github.io/wp-audit-skill/user-guide.html) on GitHub Pages. First comment from outside the project. A logo: four tiles for cleanup, security, upkeep and accessibility, and a green tick for done. |
| Dec 30 | Renamed **WP Audit Skill**, and the repository moved to `sympmarc/wp-audit-skill`, since using "WordPress" in a product or project name needs the WordPress Foundation's permission. Old links redirect. |
| Dec 31 | **1.9.0**: accessibility against WCAG 2.1 AA, with an Accessibility criteria tab, hand checks, a deadline on the Scorecard and documents that could be pages. The skill itself renamed `wp-audit-skill`. |

## By the numbers, at 1.8.0

15 releases, 103 closed issues and 33 merged pull requests in 11 days, and 138 downloads of the release ZIPs (a fair number of them by Marc, testing).

## What's next

1.10.0 is about plugins and follow-through: a list of plugins WordPress itself now covers, asking users to share new plugin findings, reminder emails to row owners and redirects for removed pages. The plan is in the [1.10.0 milestone](https://github.com/sympmarc/wp-audit-skill/milestones).
