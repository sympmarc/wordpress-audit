#!/usr/bin/env python3
# Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting
# SPDX-License-Identifier: MIT
"""Convert an audit spreadsheet made by an earlier version of the skill into findings.json,
so build_workbook.py can rebuild it in the current layout with current scoring.

Usage:
  python3 -I convert_workbook.py OLD.xlsx findings.json [--date YYYY-MM-DD]
         [--info "Item prefix|Item prefix"] [--not-checked "Item prefix|Item prefix"]

Then:
  python3 -I build_workbook.py findings.json "<Site> site cleanup audit YYYY-MM-DD.xlsx"

Handles spreadsheets that already have a Scorecard and detail tabs with Item and Priority
columns (for example the points-based Scorecard, or tabs with no Kind column). Carries over:
Done ticks, owners, fix dates, notes, first-found dates, Summary steps, What was checked,
Archive and History. Gives each row a Kind if it has none. Rows whose Item starts with a
--not-checked prefix ("Not yet checked" and "Not checked" by default) move to What was
checked, since a check nobody ran is not a problem. Rows whose Item starts with an --info
prefix become Info (notes and passed checks, never scored). Theme settings stored as posts
are dropped from Drafts and private. Prints what it changed, for the owner to review.

Spreadsheets with no Scorecard, or tabs without Item and Priority columns, are older still:
convert those by hand (see references/spreadsheets.md). Needs openpyxl.
"""
import argparse
import json
import os
import re
import sys
from datetime import date, datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze_export import SETTINGS_TYPE  # noqa: E402
from build_workbook import DONE, HEADER, PRIORITIES  # noqa: E402
from wp_audit_common import TABS  # noqa: E402
from openpyxl import load_workbook  # noqa: E402

NOT_CHECKED = ("Not yet checked", "Not checked")
HISTORY_KEYS = {"Date": "date", "Overall": "overall", "Grade": "grade", "Urgent open": "urgent",
                "Work done %": "work_done", "Resolved": "resolved", "Skill version": "version", "Note": "note"}


def day(v):
    if isinstance(v, (datetime, date)):
        return v.strftime("%Y-%m-%d")
    return str(v or "").strip()[:10]


def make_kind(r):
    """A short label for the kind of problem, from the start of its Problem text."""
    p = re.sub(r"\d+", "#", str(r.get("Problem") or r.get("Item") or "").lower())
    p = re.split(r"[:.(]", p)[0]
    return " ".join(p.split()[:6]).capitalize() or str(r.get("Item") or "")


def rows(ws):
    names = [c.value for c in ws[HEADER]]
    for line in ws.iter_rows(min_row=HEADER + 1, values_only=True):
        r = dict(zip(names, line))
        if any(str(r.get(k) or "").strip() for k in ("Item", "What to do", "Check", "Date")):
            yield r


def too_old(wb):
    if "Scorecard" not in wb.sheetnames:
        return "it has no Scorecard"
    for t in TABS:
        if t in wb.sheetnames:
            names = [c.value for c in wb[t][HEADER]]
            if "Item" not in names or "Priority" not in names:
                return f"the {t} tab has no Item and Priority columns"
    return ""


def area_status(values_wb):
    status, on = {}, False
    for label, value in values_wb["Scorecard"].iter_rows(max_col=2, values_only=True):
        if label == "Area":
            on = True
        elif on and label in TABS:
            status[label] = value or "Checked"
    return status


def last_check(values_wb):
    """The Scorecard's own "Last check" line, area grades at that check, and "Resolved since last check",
    so a rebuild of the same audit shows what the original showed."""
    prev, resolved, on = {}, None, False
    for row in values_wb["Scorecard"].iter_rows(max_col=8, values_only=True):
        label, value = row[0], row[1]
        if label == "Last check":
            m = re.match(r"\s*(\d+ \([A-F]\)) on (\d{4}-\d{2}-\d{2})", str(value or ""))
            if m:
                prev["_overall"], prev["_overall_date"] = m.group(1), m.group(2)
        elif label == "Resolved since last check" and isinstance(value, (int, float)):
            resolved = int(value)
        elif label == "Area":
            on = True
        elif on and label in TABS and row[7]:
            prev[label] = row[7]
    return prev, resolved


def convert(path, when, info, not_checked):
    wb = load_workbook(path)
    reason = too_old(wb)
    if reason:
        raise SystemExit(f"Can't convert {path}: {reason}. Convert it by hand "
                         "(see 'Older spreadsheets' in references/spreadsheets.md).")
    values = load_workbook(path, data_only=True)
    status = area_status(values)
    report = {"rows": 0, "to_info": [], "to_coverage": [], "dropped": [], "kinds_added": 0, "priority_set": 0}
    tabs = {}
    for t in TABS:
        if t not in wb.sheetnames:
            continue
        out = []
        for r in rows(wb[t]):
            item = str(r.get("Item") or "").strip()
            if not item:
                continue
            if any(item.startswith(p) for p in not_checked):
                report["to_coverage"].append(f"{t}: {item}")
                continue
            problem = str(r.get("Problem") or "")
            if t == "Drafts and private" and SETTINGS_TYPE.search(problem.split(" ")[0] if problem else ""):
                report["dropped"].append(f"{t}: {item} (theme settings stored as a post)")
                continue
            pr = r.get("Priority")
            if pr not in PRIORITIES:
                pr = "Low"
                report["priority_set"] += 1
            if pr != "Info" and any(item.startswith(p) for p in info):
                pr = "Info"
                report["to_info"].append(f"{t}: {item}")
            kind = str(r.get("Kind") or "").strip()
            if not kind:
                kind = make_kind(r)
                report["kinds_added"] += 1
            out.append({"priority": pr, "item": item, "link": r.get("Link") or "", "problem": problem or "-",
                        "fix": r.get("Suggested fix") or "-", "evidence": r.get("Evidence") or "-",
                        "owner": r.get("Owner") or "", "done": r.get("Done") == DONE,
                        "date_fixed": day(r.get("Date fixed")),
                        "first_found": day(r.get("First found")) or when, "kind": kind})
        tabs[t] = out
        report["rows"] += len(out)

    archive = []
    if "Archive" in wb.sheetnames:
        for r in rows(wb["Archive"]):
            archive.append({"tab": r.get("Original tab"), "priority": r.get("Priority") or "Low",
                            "item": r.get("Item"), "link": r.get("Link") or "", "problem": r.get("Problem") or "",
                            "evidence": r.get("Evidence") or "", "owner": r.get("Owner") or "",
                            "first_found": day(r.get("First found")), "date_fixed": day(r.get("Date fixed")),
                            "archived": day(r.get("Archived")), "how": r.get("How it was resolved") or "",
                            "kind": str(r.get("Kind") or "").strip() or make_kind(r)})

    summary = []
    if "Summary" in wb.sheetnames:
        for r in rows(wb["Summary"]):
            if not r.get("What to do"):
                continue
            s = {"priority": r.get("Priority") if r.get("Priority") in PRIORITIES else "Medium",
                 "action": r["What to do"], "why": r.get("Why") or "-", "tab": r.get("Details tab") or "",
                 "owner": r.get("Owner") or "", "notes": r.get("Notes") or "",
                 "done": r.get("Done") == DONE, "date_fixed": day(r.get("Date fixed"))}
            if s["tab"] and not tabs.get(s["tab"]):
                s["tab"] = ""
            summary.append(s)

    coverage = []
    if "What was checked" in wb.sheetnames:
        for r in rows(wb["What was checked"]):
            if r.get("Check"):
                coverage.append({"check": r["Check"], "status": r.get("Status") or "Checked",
                                 "note": r.get("How it was checked, or why not") or ""})
    for c in report["to_coverage"]:
        tab, item = c.split(": ", 1)
        for p in not_checked:
            if item.startswith(p):
                item = item[len(p):].lstrip(" :-")
                break
        coverage.append({"check": f"{tab}: {item}", "status": "Not checked", "note": "Not tested yet."})

    history = []
    if "History" in wb.sheetnames:
        ws = wb["History"]
        names = [c.value for c in ws[HEADER]]
        for line in ws.iter_rows(min_row=HEADER + 1, values_only=True):
            if line and line[0]:
                h = {HISTORY_KEYS.get(n, n): (day(v) if n == "Date" else v)
                     for n, v in zip(names, line) if n and v not in (None, "")}
                if "Grade" not in names:  # points-based scoring can't be compared with grades
                    h = {"date": h.get("date"), "resolved": h.get("resolved", ""), "note": "earlier scoring"}
                history.append(h)

    site = str(values["Scorecard"]["A1"].value or "").replace("Scorecard: ", "").strip()
    data = {"site": site, "audit_date": when, "tabs": tabs, "archive": archive, "summary": summary,
            "coverage": coverage, "area_status": status, "history": history,
            "converted_from": os.path.basename(path)}
    from build_workbook import read_people
    people, services = read_people(wb)
    if people:
        data["people"] = people
    if services:
        data["services"] = services
    prev, resolved = last_check(values)
    if prev:
        data["previous_scores"] = prev
    if resolved is not None:
        data["resolved_this_check"] = resolved
    return data, report


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("workbook")
    ap.add_argument("out")
    ap.add_argument("--date", default=date.today().isoformat(), help="date of this check (default: today)")
    ap.add_argument("--info", default="", help="Item prefixes to mark Info, separated by |")
    ap.add_argument("--not-checked", default="|".join(NOT_CHECKED),
                    help="Item prefixes that mean the check wasn't done, separated by |")
    a = ap.parse_args()
    info = [p for p in a.info.split("|") if p]
    not_checked = [p for p in a.not_checked.split("|") if p]
    data, rep = convert(a.workbook, a.date, info, not_checked)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    done = sum(r["done"] for rows_ in data["tabs"].values() for r in rows_)
    print(f"{a.out}: {rep['rows']} rows ({done} ticked done), {len(data['summary'])} Summary steps "
          f"({sum(s['done'] for s in data['summary'])} done), {len(data['archive'])} archived, "
          f"{len(data['history'])} history rows")
    print(f"kinds added: {rep['kinds_added']}; priority set to Low where missing: {rep['priority_set']}")
    for label, key in (("now Info", "to_info"), ("moved to What was checked", "to_coverage"),
                       ("left out", "dropped")):
        print(f"{label}: {len(rep[key])}")
        for line in rep[key][:10]:
            print(f"  - {line}")
        if len(rep[key]) > 10:
            print(f"  - and {len(rep[key]) - 10} more")
    print("Review these with the owner, then build the spreadsheet with build_workbook.py.")


if __name__ == "__main__":
    main()
