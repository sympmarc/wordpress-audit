#!/usr/bin/env python3
# Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting
# SPDX-License-Identifier: MIT
"""Scoring rules shared by the audit scripts. The Scorecard formulas follow the same rules.

- A row's priority is High, Medium, Low or Info. Info rows (notes, passes, facts) never count.
- Rows with the same Kind on a tab are one problem, however many pages it affects.
- Each area is graded by its worst open problems:
    F: two or more kinds of high-priority problem   D: one
    C: three or more kinds of medium problem        B: one or two   A: only low ones, or none
- The overall score is a weighted average of the area grades (A 95, B 85, C 72, D 55, F 35),
  with Security and server counted double, Store and media 1.5 times, and Drafts and private
  and Unused media half. Areas not checked are left out.
- It is capped while urgent security, money or privacy problems are open (high-priority kinds
  in User accounts, Store and media, Security and server or Other checks): one or two cap it
  at 69 (C), three or more at 54 (D).
- Work done: each kind of problem counts by its importance (High 15, Medium 5, Low 1), and by
  the share of its rows that are ticked done or archived. Archived rows join the same kind on
  their original tab, so moving fixed rows to the Archive never changes the figure.
"""
import re

VERSION = "1.9.1"  # also stated in SKILL.md; the release tag must match

TABS = ["Accessibility", "Unlinked pages", "Broken links", "Drafts and private", "User accounts",
        "Plugins", "Store and media", "Unused media", "Security and server", "Other checks"]
SCORED = ("High", "Medium", "Low")
IMPORTANCE = {"High": 15, "Medium": 5, "Low": 1}
AREA_WEIGHT = {"Security and server": 2, "Store and media": 1.5, "Drafts and private": 0.5, "Unused media": 0.5}
URGENT_AREAS = ("User accounts", "Store and media", "Security and server", "Other checks")
POINTS = {"A": 95, "B": 85, "C": 72, "D": 55, "F": 35}
OVERALL = [(90, "A"), (78, "B"), (63, "C"), (45, "D"), (0, "F")]
CAPS = [(3, 54), (1, 69)]
COUNTED = ("Checked", "Partly checked")


def clean_kind(text):
    """A kind must also work as a spreadsheet match, so drop wildcard and comparison characters."""
    text = re.sub(r"[*?~]", "", str(text or "")).strip()
    return re.sub(r"^[=<>]+", "", text)[:200]


def kind_of(row):
    return clean_kind(row.get("kind") or row.get("item") or "")


def open_kinds(rows):
    return {(r.get("priority"), kind_of(r)) for r in rows
            if r.get("priority") in SCORED and not r.get("done") and str(r.get("item") or "").strip()}


def area_grade(rows):
    kinds = open_kinds(rows)
    high = sum(1 for p, _ in kinds if p == "High")
    medium = sum(1 for p, _ in kinds if p == "Medium")
    return "F" if high >= 2 else "D" if high == 1 else "C" if medium >= 3 else "B" if medium >= 1 else "A"


def letter(score):
    return next(g for floor, g in OVERALL if score >= floor)


def limited(status, outside=False):
    """Why an overall score covers too little to stand on its own, or "" when it doesn't.

    Limited when Security and server wasn't checked (Handled by host is fine), when fewer than half
    the areas that apply were graded, or for an outside review of public pages. The score itself
    is unchanged, so audits stay comparable; this only says how much to read into it.
    """
    applies = [t for t in TABS if status.get(t, "Not checked") not in ("Not applicable", "Handled by host")]
    graded = [t for t in applies if status.get(t) in COUNTED]
    why = []
    if outside:
        why.append("outside review of public pages")
    if status.get("Security and server", "Not checked") == "Not checked":
        why.append("security not checked")
    if applies and len(graded) * 2 < len(applies):
        why.append(f"{len(graded)} of {len(applies)} areas graded")
    return "; ".join(why)


def summarize(tab_rows, status, archive=()):
    """tab_rows: {tab: [row]}; row has priority, kind, item, done. status: {tab: status}."""
    grades, urgent, num, den = {}, 0, 0.0, 0.0
    for tab in TABS:
        if status.get(tab, "Checked" if tab in tab_rows else "Not checked") not in COUNTED:
            continue
        rows = tab_rows.get(tab, [])
        g = grades[tab] = area_grade(rows)
        w = AREA_WEIGHT.get(tab, 1)
        num, den = num + POINTS[g] * w, den + w
        if tab in URGENT_AREAS:
            urgent += sum(1 for p, _ in open_kinds(rows) if p == "High")
    raw = round(num / den) if den else None
    cap = next((c for n, c in CAPS if urgent >= n), 100)
    score = min(raw, cap) if raw is not None else None
    done, total, high_total, high_fixed = work_done(tab_rows, archive)
    return {"grades": grades, "raw": raw, "score": score, "grade": letter(score) if score is not None else None,
            "urgent": urgent, "capped": raw is not None and raw > cap,
            "work_done": round(100 * done / total) if total else None,
            "high_fixed": high_fixed, "high_total": high_total}


def work_done(tab_rows, archive=()):
    groups = {}
    for tab, rows in tab_rows.items():
        for r in rows:
            if r.get("priority") in SCORED and str(r.get("item") or "").strip():
                g = groups.setdefault((tab, r["priority"], kind_of(r)), [0, 0])
                g[0 if r.get("done") else 1] += 1
    for a in archive:
        if a.get("priority") in SCORED:
            # Archived rows are finished rows of the same kind on their original tab, as on the Scorecard.
            groups.setdefault((a.get("tab"), a["priority"], kind_of(a)), [0, 0])[0] += 1
    total = sum(IMPORTANCE[p] for _, p, _ in groups)
    done = sum(IMPORTANCE[p] * d / (d + o) for (_, p, _), (d, o) in groups.items())
    highs = [(d, o) for (_, p, _), (d, o) in groups.items() if p == "High"]
    return done, total, len(highs), sum(1 for d, o in highs if o == 0)


def archive_counts(archive):
    """Archived rows per (tab, priority, kind)."""
    sizes = {}
    for a in archive:
        if a.get("priority") in SCORED:
            k = (a.get("tab"), a["priority"], kind_of(a))
            sizes[k] = sizes.get(k, 0) + 1
    return sizes


def archive_weight(archive, tab_rows=None):
    """Importance already finished in the Archive tab, as the Scorecard's work-done formula needs it.

    A kind with no rows left on its tab counts in full. A kind that still has rows there counts by
    the archived share, a/(n+a); the detail rows carry the rest (their weights are divided by n+a).
    """
    open_n = {}
    for tab, rows in (tab_rows or {}).items():
        for r in rows:
            if r.get("priority") in SCORED and str(r.get("item") or "").strip():
                k = (tab, r["priority"], kind_of(r))
                open_n[k] = open_n.get(k, 0) + 1
    return sum(IMPORTANCE[k[1]] * a / (a + open_n.get(k, 0)) for k, a in archive_counts(archive).items())
