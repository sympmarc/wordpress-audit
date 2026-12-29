<!-- Part of the WordPress site cleanup audit skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

# How the Scorecard grades a site

The first tab is a **Scorecard** (rules in `scripts/scoring.py`, explained on the tab):
- **Area grades** come from the worst open problems, counting each kind once: F for two or more kinds of high-priority problem, D for one, C for three or more kinds of medium problem, B for one or two, A for only low ones. Info rows never count. Areas not checked show a dash.
- **Overall score** averages the area grades (A 95, B 85, C 72, D 55, F 35), with Security and server counted double, Store and media 1.5 times, and Drafts and private and Unused media half. While urgent security, money or privacy problems are open (high-priority kinds in User accounts, Store and media, Security and server or Other checks), it is held at 69 (C) for one or two and 54 (D) for three or more. Overall grade: A 90+, B 78+, C 63+, D 45+, F below.
- **Work done** is the share of all problems found, weighted by importance, that has been fixed or archived. Archived rows count with the same kind of problem on their original tab, so moving fixed rows to the Archive at a re-check doesn't change it. It moves with every fix, even on a long list, so use it to show progress; use the grade to show where the site stands.
- It also shows how many areas and checks were covered, the open problems, and the urgent count. After a monthly re-check it shows last month's grades.

Everything is a formula, so grades and work done update as the owner ticks items Done. Do not describe the grade as a security rating or a guarantee: it only reflects what was checked.

**Visuals.** Grades are shaded (A and B green, C amber, D and F red). A bar beside Work done fills one block per 5% fixed. Under the area table, one chart shows the share of each area's problems fixed and still open, weighted by importance like Work done (its figures are in hidden columns L to N; an area with no bar is labelled "nothing to fix" or "not checked"), and another plots the overall score at each check from the History tab (it appears after the second check). The bar and the progress chart change as items are ticked; the trend changes at each re-check. Describe them from the same numbers when asked.

**Page scores.** If Lighthouse accessibility scores were recorded, a Page scores tab lists each live page's score, and the Scorecard shows the median and lowest under the area table. Lighthouse scores each page with automated pass-or-fail checks; the Accessibility grade counts open problems across the site, including low-priority ones on pages waiting to be unpublished. So a site can have high page scores and a low Accessibility grade. Neither is a compliance review.

**Limited.** When Security and server wasn't checked (Handled by host is fine), fewer than half the areas that apply were graded, or it's an outside review of public pages, a "Limited" line appears beside the score saying why. The score itself is worked out the same way, so audits stay comparable; Limited only says how much to read into it. The summary across sites and the progress report say so too. Set `outside_review: true` in findings.json for an outside review.
