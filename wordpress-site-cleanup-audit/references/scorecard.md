<!-- Part of the WordPress site cleanup audit skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting LLC. MIT License. -->

# How the Scorecard grades a site

The first tab is a **Scorecard** (rules in `scripts/scoring.py`, explained on the tab):
- **Area grades** come from the worst open problems, counting each kind once: F for two or more kinds of high-priority problem, D for one, C for three or more kinds of medium problem, B for one or two, A for only low ones. Info rows never count. Areas not checked show a dash.
- **Overall score** averages the area grades (A 95, B 85, C 72, D 55, F 35), with Security and server counted double, Store and media 1.5 times, and Drafts and private and Unused media half. While urgent security, money or privacy problems are open (high-priority kinds in User accounts, Store and media, Security and server or Other checks), it is held at 69 (C) for one or two and 54 (D) for three or more. Overall grade: A 90+, B 78+, C 63+, D 45+, F below.
- **Work done** is the share of all problems found, weighted by importance, that has been fixed or archived. It moves with every fix, even on a long list, so use it to show progress; use the grade to show where the site stands.
- It also shows how many areas and checks were covered, the open problems, and the urgent count. After a monthly re-check it shows last month's grades.

Everything is a formula, so grades and work done update as the owner ticks items Done. Do not describe the grade as a security rating or a guarantee: it only reflects what was checked.
