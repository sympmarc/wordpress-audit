#!/usr/bin/env python3
# Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting
# SPDX-License-Identifier: MIT
"""One summary across several audited sites: where each stands and which are due a re-check.

  python3 -I sites_summary.py FOLDER_OR_FILE [MORE ...] [--out "Sites summary YYYY-MM-DD.xlsx"] [--json]

Give the folders that hold each site's audit spreadsheets (subfolders are searched, except
"Earlier audits"), or the spreadsheets themselves. For each site it finds the latest audit the
same way find_audits.py does, and scores it with the current rules: score, grade, urgent problems
open, work done, Summary steps done, any note beside the grade, and whether a re-check is due
(about a month after the audit). Read-only: it changes no audit file. Prints a table, and with
--out also writes it as a small spreadsheet.
"""
import argparse
import json
import os
import re
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wp_audit_common  # noqa: E402,F401  (also finds the openpyxl shipped with the skill)
from build_workbook import DONE, HEAD_ROW  # noqa: E402
from find_audits import describe  # noqa: E402
from wp_audit_common import TABS, limited, summarize  # noqa: E402
from update_workbook import day, rows, scorecard_status  # noqa: E402
from openpyxl import Workbook, load_workbook  # noqa: E402
from openpyxl.styles import Font, PatternFill  # noqa: E402

DUE_AFTER = 28  # days; the monthly re-check


def spreadsheets(paths):
    """Every .xlsx under the paths given, leaving out "Earlier audits" folders set aside by Start fresh."""
    found = []
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, files in os.walk(p):
                dirs[:] = [d for d in dirs if d.lower() != "earlier audits"]
                found += [os.path.join(root, f) for f in files
                          if f.lower().endswith(".xlsx") and not f.startswith("~$")]
        elif p.lower().endswith(".xlsx"):
            found.append(p)
    return sorted(set(found))


def standing(path):
    """Score an audit spreadsheet with the current rules, from its rows and ticks."""
    wb = load_workbook(path)
    tab_rows, archive = {}, []
    for t in TABS:
        if t in wb.sheetnames:
            tab_rows[t] = [{"priority": r.get("Priority") or "Low", "item": r.get("Item") or "",
                            "kind": r.get("Kind") or r.get("Item") or "", "done": r.get("Done") == DONE}
                           for r in rows(wb[t])]
    if "Archive" in wb.sheetnames:
        archive = [{"tab": r.get("Original tab"), "priority": r.get("Priority"), "item": r.get("Item"),
                    "kind": r.get("Kind") or r.get("Item"), "archived": day(r.get("Archived"))}
                   for r in rows(wb["Archive"])]
    old = scorecard_status(wb)
    status = {t: old.get(t, "Checked" if t in tab_rows else "Not checked") for t in TABS}
    s = summarize(tab_rows, status, archive)
    note = wb["Scorecard"].cell(HEAD_ROW, 3).value if "Scorecard" in wb.sheetnames else None
    note = str(note).replace("\n", "; ") if isinstance(note, str) else ""
    return {"score": s["score"], "grade": s["grade"], "urgent": s["urgent"], "work_done": s["work_done"],
            "capped": s["capped"], "limited": limited(status, "outside review" in note.lower()), "note": note}


def display_name(site):
    """One form for every site: "Title (address)", or the address alone, whatever the file stored."""
    s = re.sub(r"\s+", " ", str(site or "")).strip()
    m = re.match(r"(.*?)\s*\(([^()]+)\)$", s)
    title, addr = (m.group(1), m.group(2)) if m else ("", s)
    if not re.search(r"\.[a-z]{2,}", addr, re.I):  # no address in brackets
        if m and re.search(r"\.[a-z]{2,}$", title.strip(), re.I) and " " not in title.strip():
            title, addr = addr, title      # stored the other way round: "address (Title)"
        else:
            title, addr = s, ""
    addr = re.sub(r"^https?://(www\.)?", "", addr, flags=re.I).rstrip("/")
    title = re.sub(r"^https?://(www\.)?", "", title, flags=re.I).rstrip("/")
    if title and addr and title.lower() != addr.lower():
        return f"{title} ({addr})", addr.lower()
    return (addr or title), (addr or title).lower()


def summary(paths, today=None):
    today = today or date.today()
    by_site = {}
    for f in (describe(p) for p in spreadsheets(paths)):
        if f["layout"] == "not an audit" or not f["site"]:
            continue
        name, key = display_name(f["site"])
        by_site.setdefault(key, (name, []))[1].append(f)
    out = []
    for key, (site, files) in sorted(by_site.items()):
        files.sort(key=lambda f: (f["date"] or "", f["ticked"]), reverse=True)
        latest = files[0]
        row = {"site": site, "file": latest["name"], "folder": os.path.dirname(latest["file"]),
               "date": latest["date"], "layout": latest["layout"], "version": latest["version"],
               "steps": f"{latest['steps_done']} of {latest['steps']}" if latest["steps"] is not None else "",
               "other_copies": len(files) - 1}
        try:
            row.update(standing(latest["file"]))
        except Exception as e:  # an odd or damaged file must not stop the summary
            row.update({"score": None, "grade": None, "urgent": None, "work_done": None, "capped": False,
                        "note": f"couldn't score ({type(e).__name__})"})
        try:
            due = date.fromisoformat(latest["date"]) + timedelta(days=DUE_AFTER)
            row["due"] = "due now" if due <= today else f"due {due.isoformat()}"
        except (TypeError, ValueError):
            row["due"] = "unknown (no date)"
        out.append(row)
    return out


COLUMNS = [("Site", "site", 34), ("Latest audit", "date", 13), ("Score", "score", 8), ("Grade", "grade", 8),
           ("Limited", "limited", 30),
           ("Urgent open", "urgent", 11), ("Work done %", "work_done", 12), ("Summary steps done", "steps", 18),
           ("Re-check", "due", 16), ("Note", "note", 46), ("File", "file", 46), ("Folder", "folder", 40)]


def write(rows_, path, today):
    wb = Workbook()
    ws = wb.active
    ws.title = "Sites"
    ws["A1"] = f"Audited sites, {today.isoformat()}"
    ws["A1"].font = Font(size=15, bold=True)
    ws["A2"] = "Scored with the current rules from each site's latest audit. Read-only summary; ticks live in each site's own file."
    for i, (name, _, width) in enumerate(COLUMNS, 1):
        c = ws.cell(4, i, name)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F3A4D")
        ws.column_dimensions[c.column_letter].width = width
    for r, row in enumerate(rows_, 5):
        for i, (_, key, _) in enumerate(COLUMNS, 1):
            v = row.get(key)
            ws.cell(r, i, "" if v is None else v)
        if row.get("due") == "due now":
            ws.cell(r, 9).font = Font(bold=True, color="8A5A00")
    ws.freeze_panes = "B5"
    wb.save(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--out")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    today = date.today()
    result = summary(a.paths, today)
    if not result:
        sys.exit("No audit spreadsheets found there.")
    if a.json:
        print(json.dumps(result, indent=1, ensure_ascii=False))
    else:
        for r in result:
            score = f"{r['score']} ({r['grade']})" if r["score"] is not None else "no score"
            if r.get("limited"):
                score += f", limited ({r['limited']})"
            extra = f"; {r['other_copies']} older copies" if r["other_copies"] else ""
            print(f"{r['site']}: {score}, {r['urgent'] or 0} urgent, {r['work_done'] if r['work_done'] is not None else '?'}% done,"
                  f" audit {r['date'] or '?'}, {r['due']}{extra}" + (f" | {r['note']}" if r["note"] else ""))
    if a.out:
        write(result, a.out, today)
        print(f"Wrote {a.out}")


if __name__ == "__main__":
    main()
