#!/usr/bin/env python3
# Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting
# SPDX-License-Identifier: MIT
"""Record fixes the owner made elsewhere (another chat, staff, a host) in the audit spreadsheet.

Step 1, list what is still open, to match against what the owner says was fixed:
  python3 -I record_fixes.py list "<Site> site cleanup audit YYYY-MM-DD.xlsx" [--search "words"]

Step 2, after the owner approves the matches, tick them:
  python3 -I record_fixes.py apply "<Site> ... .xlsx" fixes.json "<Site> ... .xlsx"

fixes.json is a list of {"tab": "Store and media", "row": 7, "date": "YYYY-MM-DD",
"owner": "optional", "note": "optional"}, using the tab and row numbers that "list" printed.
For Summary steps use "tab": "Summary". It refuses a spreadsheet when a newer audit for the
same site is in the same folder, so fixes don't go into a file the next re-check won't use. The note goes in the Notes column of Summary steps
and is added to Evidence on detail rows. Rows already ticked are left alone. Nothing else
in the file changes. Recalculate the saved file (SKILL.md, section 5) so the Scorecard
shows the new grades. Needs openpyxl.
"""
import argparse
import json
import os
import re
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_workbook import DONE, HEADER, OPEN, glance_charts  # noqa: E402
from wp_audit_common import TABS  # noqa: E402
from update_workbook import earlier_version, older_layout  # noqa: E402
from openpyxl import load_workbook  # noqa: E402

SHEETS = ["Summary"] + TABS


def columns(ws):
    return {c.value: c.column for c in ws[HEADER] if c.value}


def open_rows(wb, search=""):
    words = [w for w in re.split(r"\s+", search.lower()) if w]
    for tab in SHEETS:
        if tab not in wb.sheetnames:
            continue
        ws, col = wb[tab], columns(wb[tab])
        title = "What to do" if tab == "Summary" else "Item"
        for r in range(HEADER + 1, ws.max_row + 1):
            text = ws.cell(r, col[title]).value
            if not text or ws.cell(r, col["Done"]).value == DONE:
                continue
            rec = {"tab": tab, "row": r, "priority": ws.cell(r, col["Priority"]).value, "text": str(text)}
            if tab != "Summary":
                rec["problem"] = str(ws.cell(r, col["Problem"]).value or "")[:160]
                rec["link"] = ws.cell(r, col["Link"]).value or ""
            if tab == "Unused media":
                continue  # hundreds of rows; tick those with a fresh export instead
            blob = " ".join(str(v) for v in rec.values()).lower()
            if all(w in blob for w in words):
                yield rec


def apply(wb, fixes):
    done, skipped = [], []
    for f in fixes:
        tab, r = f.get("tab"), f.get("row")
        if tab not in SHEETS or tab not in wb.sheetnames or not isinstance(r, int) or r <= HEADER:
            skipped.append(f"{tab} row {r}: no such tab or row")
            continue
        ws, col = wb[tab], columns(wb[tab])
        if ws.cell(r, col["Done"]).value == DONE:
            skipped.append(f"{tab} row {r}: already ticked")
            continue
        if ws.cell(r, col["Done"]).value != OPEN:
            skipped.append(f"{tab} row {r}: not a finding")
            continue
        when = f.get("date") or date.today().isoformat()
        if not re.match(r"\d{4}-\d{2}-\d{2}$", when):
            skipped.append(f"{tab} row {r}: date must be YYYY-MM-DD")
            continue
        ws.cell(r, col["Done"]).value = DONE
        ws.cell(r, col["Date fixed"]).value = when
        if f.get("owner") and "Owner" in col:
            ws.cell(r, col["Owner"]).value = f["owner"]
        if f.get("note"):
            target = col.get("Notes") or col.get("Evidence")
            old = str(ws.cell(r, target).value or "").strip()
            ws.cell(r, target).value = (old + " " if old and old != "-" else "") + f"Fixed {when}: {f['note']}"
        title = "What to do" if tab == "Summary" else "Item"
        done.append(f"{tab} row {r}: {ws.cell(r, col[title]).value}")
    return done, skipped


def newer_copies(path):
    """Audit spreadsheets for the same site, in the same folder, that record a later date."""
    from find_audits import describe
    here = describe(path)
    if not here["date"]:
        return []
    folder = os.path.dirname(os.path.abspath(path))
    out = []
    for name in sorted(os.listdir(folder)):
        other = os.path.join(folder, name)
        if name.lower().endswith(".xlsx") and os.path.abspath(other) != os.path.abspath(path):
            d = describe(other)
            if d["date"] > here["date"] and d["site"].lower() == here["site"].lower():
                out.append(f"'{name}' ({d['date']})")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    ls = sub.add_parser("list")
    ls.add_argument("workbook")
    ls.add_argument("--search", default="")
    ls.add_argument("--not-latest-ok", action="store_true", help=argparse.SUPPRESS)
    ap_ = sub.add_parser("apply")
    ap_.add_argument("workbook")
    ap_.add_argument("fixes")
    ap_.add_argument("out")
    ap_.add_argument("--not-latest-ok", action="store_true",
                     help="tick this file even though a newer audit for the site is beside it")
    a = ap.parse_args()
    if not a.not_latest_ok:
        newer = newer_copies(a.workbook)
        if newer:
            sys.exit("This isn't the latest audit for the site: " + "; ".join(newer) + ". Record fixes in the "
                     "latest one (see find_audits.py), or rerun with --not-latest-ok if the owner says to.")
    import zipfile
    with zipfile.ZipFile(a.workbook) as z:  # charts the file already has; opening it with openpyxl drops them
        had_charts = any(n.startswith("xl/charts/chart") for n in z.namelist())
    wb = load_workbook(a.workbook)
    if older_layout(wb) or earlier_version(wb):
        sys.exit("This spreadsheet was made by an earlier version of the skill. Convert it first: see "
                 "'Older spreadsheets' in references/spreadsheets.md.")
    if a.cmd == "list":
        found = list(open_rows(wb, a.search))
        for rec in found:
            print(json.dumps(rec, ensure_ascii=False))
        print(f"{len(found)} open rows" + (f" matching '{a.search}'" if a.search else ""), file=sys.stderr)
        return
    with open(a.fixes, encoding="utf-8") as f:
        fixes = json.load(f)
    done, skipped = apply(wb, fixes)
    if done:
        wb.calculation.fullCalcOnLoad = True  # Excel works out the new grades on opening
        if "Scorecard" in wb.sheetnames and had_charts:
            glance_charts(wb)  # opening the file dropped the charts; put them back
        wb.save(a.out)
        if not had_charts:
            print("This spreadsheet has no Scorecard charts (an earlier version made it), so none were added. "
                  "To get them, rebuild it: convert_workbook.py, then build_workbook.py.")
    print(f"Ticked {len(done)}:")
    for line in done:
        print(f"  - {line}")
    if skipped:
        print(f"Skipped {len(skipped)}:")
        for line in skipped:
            print(f"  - {line}")
    if done:
        print(f"Saved {a.out}. Recalculate it so the Scorecard shows the new grades.")


if __name__ == "__main__":
    main()
