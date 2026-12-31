<!-- Part of the WP Audit Skill. Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting. MIT License. -->

# Accessibility

Read this before the accessibility checks. `checks.md` (Accessibility) says what to look at; this says how findings are tied to a standard, what the Accessibility criteria tab shows, and what never to claim.

## The standard

- The default target is **WCAG 2.1 Level AA**, the standard the US ADA Title II web rule names for state and local government sites, which can include public libraries that get public money. `scripts/wcag.py` lists its 50 criteria, and the 6 that WCAG 2.2 added at A and AA, which are reported as "beyond 2.1" and never count against a 2.1 target.
- Ask whether the site has a deadline or a standard it must meet (a legal deadline, a funder's rule, a policy). With a date, set `accessibility_deadline` (YYYY-MM-DD) in `findings.json`: the Scorecard then shows the time left and the A and AA criteria still failing. A re-check keeps it.
- Other standards (WCAG 2.2, EN 301 549 and others) aren't built in yet. If the owner names one, say the criteria tab follows WCAG 2.1 AA, and note the difference in `coverage`.

## Tying rows to criteria

- `build_workbook.py` starts each Accessibility row's Evidence with the criteria it fails ("WCAG: 1.1.1 Non-text content (A)."), worked out from the row's `kind` and `problem` by `wcag.py`.
- For a row you write yourself (live pages, hand checks, Lighthouse), give it a `kind` in the same words the rules use (contrast, unlabeled field, keyboard, focus outline, skip link, reflow, zoom, page language, autoplay, captions), or set `"wcag": ["1.4.3"]` on the row to name the criteria yourself. A row that matches none gets no criteria and doesn't count on the criteria tab: check the tab for criteria you expected to fail.
- Priority by impact: something that stops people (a linked image with no description, an unlabeled field, a keyboard trap, text that can't be read) is High or Medium; something that slows them down is Medium or Low. Documents to check and statements are Low or Info.

## The Accessibility criteria tab

One row per criterion: **Fails** while any open Accessibility row names it, otherwise **Partly checked**, **No failures found** or **Not checked**. It updates as rows are ticked.

- "Partly checked" comes from what reached the criterion in part: the export's content checks (content only, not the theme), Lighthouse (automated rules only) and the hand checks (sampled pages only).
- "No failures found" appears only for a criterion listed in `wcag_checked` with `"full": true`: `[{"id": "3.1.1", "how": "Page language checked on every page", "full": true}]`. Set `full` only when the whole site was checked for that criterion, by hand or with a tool, and say how. Never set it from the export alone.
- Everything else is "Not checked", which is the honest default.

## Hand checks on live pages

With a browser, check each sampled page (home page, one of each type, the most visited, any with forms) against the fixed list in `wcag.HAND_CHECKS`: keyboard, focus visible, skip link, zoom 200%, reflow at 320 pixels, forms, motion, and beyond 2.1, focus not hidden and target size. Record them in `findings.json`:

```
"hand_checks": [{"page": "Home", "link": "https://example.org/", "date": "2027-01-15",
                 "checks": {"Keyboard": "Pass", "Focus visible": "Fail", "Reflow 320 px": "Not checked"}}]
```

Results are Pass, Fail, Not checked or Not applicable; anything left out shows as Not checked on the Hand checks tab. **Every Fail also gets an Accessibility row**, with the page and what failed. Where the browser can run it, also run axe-core: Lighthouse runs only some of its rules, and axe names the failing element. Copilot Chat can't do any of this: say so in `coverage`.

## Documents and video

- The export check lists linked PDFs and Office files. "Documents that could be pages" are notice-style files (flyers, newsletters, schedules, hours) linked from one page: turning them into pages is usually easier than fixing the file. Forms people print or fill in, and official records such as minutes or bylaws, stay documents and are checked by hand.
- Files uploaded more than two years ago are marked "archive-review candidates". Under the ADA Title II rule, old content is exempt only if it meets every archived-content condition (made before the compliance date, kept only for reference, in a clearly labeled archive area, unchanged since). The rule also has a separate exception for preexisting documents. Which applies is the owner's (or counsel's) decision: never call a file exempt.
- Even exempt content must be made accessible when someone asks for it. Say so in the report.
- Captions and transcripts can't be checked from the export: video and audio embeds are listed to check by hand.

## What never to say

- Never say a site is "compliant", "conforms" or "meets WCAG". At most: "no failures found in what was checked".
- The audit is evidence, not certification, and not legal advice. Automated checks find only part of the problems, hand checks cover only the pages sampled, and nothing here replaces testing with a screen reader. Before a legal deadline, suggest an expert review that includes screen-reader testing.
- Put these limits in `coverage` too, so they show on What was checked.
