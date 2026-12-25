#!/usr/bin/env python3
# Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting
# SPDX-License-Identifier: MIT
"""Gather the facts for a plain-language progress report from an audit spreadsheet.

Usage:
  python3 -I progress_report.py "<Site> site cleanup audit YYYY-MM-DD.xlsx" --out progress.json [--since YYYY-MM-DD]

Reads the Scorecard, History, Summary, Archive and detail tabs. Scores "now" are
worked out from the rows as they are ticked today, with the same rule as the
Scorecard, so the file does not need recalculating first. --since limits the list
of fixes to those dated on or after that day; fixes with no date are counted
separately. Writes facts only; the wording of the report is left to the writer.
Needs openpyxl.
"""
import argparse
import json
import os
import re
import sys
from urllib.parse import urlsplit
from collections import Counter, defaultdict
from datetime import date, datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_workbook import DONE, HEADER, PRIORITIES, TABS  # noqa: E402
from scoring import VERSION, summarize  # noqa: E402
from update_workbook import earlier_version, older_layout, rows_any, scorecard_status  # noqa: E402
from openpyxl import load_workbook  # noqa: E402


def day(v):
    if isinstance(v, (datetime, date)):
        return v.strftime("%Y-%m-%d")
    return str(v or "").strip()[:10]


PRIVATE_FILE = re.compile(r"\.(csv|tsv|xlsx?|xlsm|ods|zip|tar|gz|tgz|rar|7z|sql|bak|json|xml|mdb|accdb)$", re.I)


def link_kind(url):
    """public: a page anyone can open; admin: needs a login; file: a private-looking upload."""
    url = str(url or "").strip()
    if not re.match(r"https?://", url):
        return ""
    path = urlsplit(url).path
    if "/wp-admin" in path or "/wp-login" in path or "preview=" in url:
        return "admin"
    if PRIVATE_FILE.search(path):
        return "file"
    return "public"


def rows(ws):
    names = [c.value for c in ws[HEADER]]
    for line in ws.iter_rows(min_row=HEADER + 1, values_only=True):
        rec = dict(zip(names, line))
        if rec.get("Item") or rec.get("What to do") or rec.get("Date"):
            yield rec


def shown_score(path):
    """The overall score and grade the spreadsheet itself shows (its last calculated values), if any."""
    try:
        ws = load_workbook(path, data_only=True, read_only=True)["Scorecard"]
    except Exception:
        return None, None
    found = {}
    for label, value in ws.iter_rows(min_row=1, max_row=20, max_col=2, values_only=True):
        if label in ("Overall score", "Grade") and label not in found:
            found[label] = value
    score = found.get("Overall score")
    return (score if isinstance(score, (int, float)) else None), found.get("Grade")


def score_note(shown, grade, current):
    """One plain line when the spreadsheet shows a different score from today's rules, else ''."""
    if shown is None or round(shown) == current["score"]:
        return ""
    why = (f"capped at {current['score']} while {current['urgent']} urgent security, money or privacy "
           f"problems are open" if current["capped"] else "worked out with the current rules")
    return (f"The spreadsheet shows {round(shown)} ({grade}). This report uses {current['score']} "
            f"({current['grade']}): {why}. The difference means the spreadsheet was last calculated before "
            f"recent ticks, or was made by an earlier version of the skill; opening it in Excel, or "
            f"converting it with convert_workbook.py, brings the two into line.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("workbook")
    ap.add_argument("--out", required=True)
    ap.add_argument("--since", default="")
    a = ap.parse_args()
    wb = load_workbook(a.workbook)
    if older_layout(wb):
        sys.exit("This spreadsheet uses an older layout, so it can't be scored. Convert it first: see "
                 "'Older spreadsheets' in the skill's monthly re-check section.")
    sc = wb["Scorecard"]
    site = str(sc["A1"].value or "").replace("Scorecard: ", "")
    status = scorecard_status(wb)
    checked = [t for t in TABS if status.get(t) in ("Checked", "Partly checked")]

    open_now = {t: Counter() for t in TABS}
    fixed, undated = [], 0
    tab_rows, archive = {}, []
    for tab in TABS:
        if tab not in wb.sheetnames:
            continue
        for r in rows(wb[tab]):
            tab_rows.setdefault(tab, []).append({"priority": r.get("Priority"), "kind": r.get("Kind"),
                                                 "item": r.get("Item"), "done": r.get("Done") == DONE})
            if r.get("Priority") == "Info":
                continue
            if r.get("Done") == DONE:
                when = day(r.get("Date fixed"))
                fixed.append({"area": tab, "priority": r.get("Priority"), "item": r.get("Item"),
                              "problem": r.get("Problem"), "link": r.get("Link") or "",
                              "evidence": r.get("Evidence") or "", "date": when, "how": "Ticked done"})
            else:
                open_now[tab][r.get("Priority")] += 1
    if "Archive" in wb.sheetnames:
        for r in rows(wb["Archive"]):
            archive.append({"tab": r.get("Original tab"), "priority": r.get("Priority"), "kind": r.get("Kind"),
                            "item": r.get("Item")})
            if r.get("Priority") == "Info":
                continue
            fixed.append({"area": r.get("Original tab"), "priority": r.get("Priority"), "item": r.get("Item"),
                          "problem": r.get("Problem"), "link": r.get("Link") or "",
                          "evidence": r.get("Evidence") or "", "date": day(r.get("Date fixed")) or day(r.get("Archived")),
                          "how": r.get("How it was resolved")})
    if a.since:
        undated = sum(1 for f in fixed if not f["date"])
        fixed = [f for f in fixed if f["date"] and f["date"] >= a.since]

    pages = {}
    for f in fixed:
        f["link_kind"] = link_kind(f["link"])
        targets = [(f["link"], f["link_kind"], f"{f['area']}: {f['problem']}")]
        if f["area"] == "Broken links":
            # The page to check is the one that held the bad link, not the dead address.
            m = re.search(r"Pages: (.+)$", f.pop("evidence", ""))
            sources = [u for u in (m.group(1).split() if m else []) if link_kind(u) == "public"]
            if sources:
                targets = [(u, "public", f"Broken link fixed (it pointed to {f['link']})") for u in sources]
        else:
            f.pop("evidence", None)
        for url, kind, change in targets:
            if not kind:
                continue
            p = pages.setdefault(url, {"link": url, "kind": kind, "item": f["item"], "changes": []})
            p["changes"].append(change)
        f["has_link"] = any(k for _, k, _ in targets)
    order = {"public": 0, "admin": 1, "file": 2}
    changed_pages = sorted(pages.values(), key=lambda p: (order[p["kind"]], p["item"] or ""))
    current = summarize(tab_rows, status, archive)
    shown, shown_grade = shown_score(a.workbook)
    note = score_note(shown, shown_grade, current)
    now, overall = current["grades"], current["score"]
    history = []
    if "History" in wb.sheetnames:
        for r in rows(wb["History"]):
            history.append({k: (day(v) if k == "Date" else v) for k, v in r.items() if k and v not in (None, "")})
    # Only checks scored with the current rules can be compared.
    comparable = [h for h in history if h.get("Grade")]
    base = comparable[0] if comparable else None
    if a.since:  # the last check before the period starts is the fairer baseline
        before = [h for h in comparable if h["Date"] < a.since]
        base = before[-1] if before else base

    steps = [r for r in rows(wb["Summary"])] if "Summary" in wb.sheetnames else []
    lighthouse = []
    if "Page scores" in wb.sheetnames:
        lighthouse = [{"page": r.get("Page"), "link": r.get("Link"), "score": r.get("Score"),
                       "date": day(r.get("Date checked")), "issues": r.get("Main issues")}
                      for r in rows_any(wb["Page scores"]) if isinstance(r.get("Score"), (int, float))]
    scores = sorted(p["score"] for p in lighthouse)
    by_area = defaultdict(lambda: Counter())
    for f in fixed:
        by_area[f["area"]][f["priority"]] += 1
    out = {
        "skill_version": VERSION,
        "site": site,
        "report_date": date.today().isoformat(),
        "period_start": a.since or (history[0]["Date"] if history else ""),
        "score_now": overall, "grade_now": current["grade"], "capped": current["capped"],
        "urgent_open_now": current["urgent"],
        "spreadsheet_shows": {"score": shown, "grade": shown_grade},
        "score_note": note,
        "made_by_earlier_version": earlier_version(wb),
        "work_done_percent": current["work_done"],
        "high_priority_fixed": {"fixed": current["high_fixed"], "of": current["high_total"]},
        "baseline": base,
        "checks_with_earlier_scoring": len(history) - len(comparable),
        "history": history,
        "areas": [{"area": t, "status": status.get(t), "grade_now": now.get(t),
                   "grade_at_baseline": (base or {}).get(t),
                   "open_now": dict(open_now[t]), "fixed_in_period": dict(by_area.get(t, {}))}
                  for t in TABS],
        "fixed_in_period": len(fixed),
        # A quiet period: nothing ticked, no Summary step done and no check run since --since.
        "nothing_changed": bool(a.since) and not fixed and not any(
            day(s.get("Date fixed")) >= a.since for s in steps if s.get("Done") == DONE) and not any(
            str(h.get("Date") or "") >= a.since for h in history),
        "fixed_by_priority": dict(Counter(f["priority"] for f in fixed)),
        "fixed_without_date_left_out": undated,
        "fixed": sorted(fixed, key=lambda f: (PRIORITIES.index(f["priority"]) if f["priority"] in PRIORITIES else 3,
                                              f["area"] or "")),
        "changed_pages": changed_pages,
        "fixes_without_link": sum(1 for f in fixed if not f["has_link"]),
        "open_high_now": [{"area": t, "item": r.get("Item"), "problem": r.get("Problem")}
                          for t in TABS if t in wb.sheetnames for r in rows(wb[t])
                          if r.get("Done") != DONE and r.get("Priority") == "High"],
        "summary_steps": {"done": sum(1 for s in steps if s.get("Done") == DONE), "total": len(steps),
                          "next": [s.get("What to do") for s in steps if s.get("Done") != DONE][:5]},
        "not_checked": [t for t in TABS if t not in checked],
        "lighthouse": {"pages": len(scores),
                       "median": (scores[len(scores) // 2] if len(scores) % 2 else
                                  (scores[len(scores) // 2 - 1] + scores[len(scores) // 2]) / 2) if scores else None,
                       "lowest": scores[0] if scores else None,
                       "below_90": [p for p in lighthouse if p["score"] < 90]},
    }
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False, default=str)
    b = out["baseline"] or {}
    print(f"{site}: score now {overall} ({out['grade_now']}){' (capped)' if current['capped'] else ''}; "
          f"at {b.get('Date', 'baseline')}: {b.get('Overall', 'n/a')} ({b.get('Grade', '')})")
    if note:
        print("SCORES DIFFER: " + note)
    if earlier_version(wb):
        print("Made by an earlier version of the skill: suggest converting it with convert_workbook.py.")
    print(f"work done: {current['work_done']}%; high-priority problems fixed: {current['high_fixed']} of "
          f"{current['high_total']}; urgent security, money or privacy problems open: {current['urgent']}")
    print(f"fixed in period: {len(fixed)} {out['fixed_by_priority']}; undated left out: {undated}")
    kinds = Counter(p["kind"] for p in changed_pages)
    print(f"pages to check: {kinds.get('public', 0)} public, {kinds.get('admin', 0)} admin-only, "
          f"{kinds.get('file', 0)} private-looking files; fixes with no link: {out['fixes_without_link']}")
    print(f"open high now: {len(out['open_high_now'])}; summary steps {out['summary_steps']['done']} of "
          f"{out['summary_steps']['total']}; checks in history: {len(history)}")
    if out["nothing_changed"]:
        print(f"NOTHING CHANGED since {a.since}: no fixes ticked, no Summary steps done and no re-check. "
              "Suggest recording fixes first, or skipping this report.")
    if len(comparable) < 2:
        print("Fewer than two checks with the current scoring: lead with work done and fixes, not a score trend.")


if __name__ == "__main__":
    main()
