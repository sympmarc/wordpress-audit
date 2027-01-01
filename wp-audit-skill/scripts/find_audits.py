#!/usr/bin/env python3
# Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting
# SPDX-License-Identifier: MIT
"""Compare audit spreadsheets by what is inside them, to find the one to work from.

Usage:
  python3 -I find_audits.py FILE.xlsx|FOLDER [...] [--json]   folders are searched for .xlsx files

For each file: the site and date the spreadsheet records, Summary steps done, rows
ticked, the layout (current, earlier version, older, or not an audit), the skill version,
and whether the name follows "<Site> site cleanup audit YYYY-MM-DD.xlsx". Files are
sorted newest first by the recorded date, not the file name or the file's modified time.
Warns when two files for the same site look current (same date, or ticks that differ),
and about names that look mistyped (a doubled extension or doubled dots). Reads only;
never renames, moves or deletes anything. Needs openpyxl.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_workbook import DONE, HEADER  # noqa: E402
from wp_audit_common import TABS  # noqa: E402
from update_workbook import earlier_version, older_layout  # noqa: E402
from openpyxl import load_workbook  # noqa: E402

DATE = re.compile(r"(\d{4}-\d{2}-\d{2})")
INCOMPLETE = "incomplete: no Summary or detail tabs"
NAME = re.compile(r"^.+ site cleanup audit \d{4}-\d{2}-\d{2}( [\w -]+)?\.xlsx$")


def describe(path):
    name = os.path.basename(path)
    info = {"file": path, "name": name, "site": "", "date": "", "layout": "not an audit",
            "steps_done": None, "steps": None, "ticked": 0, "archived": 0, "version": "", "name_ok": bool(NAME.match(name)),
            "name_problem": ""}
    if re.search(r"\.xlsx\.xlsx$", name, re.I):
        info["name_problem"] = "the extension appears twice (.xlsx.xlsx)"
    elif re.search(r"\.\.xlsx$", name, re.I):
        info["name_problem"] = "two dots before xlsx"
    try:
        wb = load_workbook(path, read_only=False)
    except Exception as e:
        info["layout"] = f"can't open ({type(e).__name__})"
        return info
    if "Summary" not in wb.sheetnames and "Scorecard" not in wb.sheetnames:
        return info
    for sheet in ("Scorecard", "Summary"):
        if sheet in wb.sheetnames:
            title = str(wb[sheet]["A1"].value or "")
            sub = str(wb[sheet]["A2"].value or "")
            info["site"] = info["site"] or re.sub(r"^(Scorecard|Site cleanup audit): ", "", title).strip()
            m = DATE.search(sub)
            if m and not info["date"]:
                info["date"] = m.group(1)
    info["layout"] = ("older (convert by hand)" if older_layout(wb) else
                      "earlier version (convert_workbook.py)" if earlier_version(wb) else "current")
    if "Scorecard" in wb.sheetnames and ("Summary" not in wb.sheetnames or not any(t in wb.sheetnames for t in TABS)):
        info["layout"] = INCOMPLETE
    info["version"] = str(wb.properties.version or "")
    if "Summary" in wb.sheetnames:
        ws = wb["Summary"]
        marks = [ws.cell(r, 1).value for r in range(HEADER + 1, ws.max_row + 1) if ws.cell(r, 4).value]
        info["steps"] = len(marks)
        info["steps_done"] = sum(1 for m in marks if m == DONE)
    for t in TABS:
        if t in wb.sheetnames:
            ws = wb[t]
            info["ticked"] += sum(1 for r in range(HEADER + 1, ws.max_row + 1) if ws.cell(r, 1).value == DONE)
    if "Archive" in wb.sheetnames:  # resolved at a re-check: they count as done
        ws = wb["Archive"]
        info["archived"] = sum(1 for r in range(HEADER + 1, ws.max_row + 1) if ws.cell(r, 3).value)
    return info


def expand(paths):
    """Files to compare: folders are searched (subfolders too) for .xlsx files; Excel's ~$ lock files are left out.

    Returns (files, problems): problems name paths that don't exist or aren't spreadsheets.
    """
    files, problems = [], []
    for p in paths:
        if os.path.isdir(p):
            found = []
            for root, dirs, names in os.walk(p):
                dirs[:] = sorted(d for d in dirs if not d.startswith("."))
                found += [os.path.join(root, n) for n in sorted(names)
                          if n.lower().endswith(".xlsx") and not n.startswith("~$")]
            if not found:
                problems.append(f"{p}: a folder with no .xlsx files in it")
            files += found
        elif not os.path.exists(p):
            problems.append(f"{p}: not found")
        elif os.path.basename(p).startswith("~$"):
            problems.append(f"{p}: an Excel lock file, not a spreadsheet (left while the file is open)")
        elif not p.lower().endswith(".xlsx"):
            problems.append(f"{p}: not an .xlsx spreadsheet")
        else:
            files.append(p)
    return files, problems


HOST = re.compile(r"(?:[a-z0-9-]+\.)+[a-z]{2,}", re.I)


def site_key(f):
    """One key per site, whichever way a version recorded it ("Name (host)", "https://www.host", "Name")."""
    m = HOST.search(f["site"] or "")
    if m:
        return re.sub(r"^www\.", "", m.group(0).lower())
    return (f["site"] or "").strip().lower()


def latest_by_site(found):
    """The file to work from for each site, newest first (found is already sorted newest first)."""
    out = {}
    for f in found:
        if usable(f):
            out.setdefault(site_key(f), f)
    return out


def usable(f):
    return bool(f["date"]) and f["layout"] != INCOMPLETE


def warnings(found):
    out = []
    audits = [f for f in found if usable(f)]
    by_site = {}
    for f in audits:
        by_site.setdefault(site_key(f), []).append(f)
    for files in by_site.values():
        if len(files) < 2:
            continue
        newest = files[0]
        for other in files[1:]:
            if other["date"] == newest["date"]:
                out.append(f"'{newest['name']}' and '{other['name']}' record the same date; check which one "
                           "has the latest ticks before using either.")
            elif other["ticked"] + other["archived"] > newest["ticked"] + newest["archived"] or (other["steps_done"] or 0) > (newest["steps_done"] or 0):
                out.append(f"'{other['name']}' is older but has more ticks than '{newest['name']}'; fixes may have "
                           "been recorded in the wrong file. Run merge_ticks.py check before going on.")
    for f in found:
        if f["layout"] == INCOMPLETE:
            out.append(f"'{f['name']}' is not a complete audit; don't work from it. Suggest deleting it.")
        if f["name_problem"]:
            out.append(f"'{f['name']}': {f['name_problem']}. Suggest a rename; don't rename it yourself.")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--set-aside", nargs="*", default=[], metavar="FILE",
                    help="files that were in an Earlier audits folder, when copying them in lost their folders")
    a = ap.parse_args()
    given, problems = expand(a.files)
    if not given:
        sys.exit("No spreadsheets to compare:\n- " + "\n- ".join(problems))
    # Spreadsheets set aside by Start fresh live in an "Earlier audits" folder: never work from them.
    named = {os.path.basename(x) for x in a.set_aside} | {os.path.abspath(x) for x in a.set_aside}
    set_aside = [p for p in given if "earlier audits" in os.path.normpath(p).lower().split(os.sep)[:-1]
                 or os.path.basename(p) in named or os.path.abspath(p) in named]
    files = [p for p in given if p not in set_aside]
    if set_aside and not files:
        sys.exit("Every file given is in an 'Earlier audits' folder, set aside by Start fresh. Give the current audit.")
    found = sorted((describe(p) for p in files), key=lambda f: (f["date"] or "", f["ticked"]), reverse=True)
    warn = warnings(found)
    warn = [f"Skipped {p}" for p in problems] + warn
    latest = latest_by_site(found)
    if len(latest) > 1:
        warn.insert(0, f"These are audits of {len(latest)} different sites. Work from the file for the site being "
                       "audited, and ask which site if that isn't clear. Don't mention the other sites' files.")
    if a.json:
        print(json.dumps({"files": found, "warnings": warn,
                          "use": next(iter(latest.values()))["file"] if len(latest) == 1 else None,
                          "use_by_site": {k: f["file"] for k, f in latest.items()}}, indent=1, ensure_ascii=False))
        return
    for f in found:
        steps = f"{f['steps_done']} of {f['steps']} steps" if f["steps"] is not None else "no Summary"
        print(f"{f['date'] or '----------'}  {f['site'] or '?'}  [{f['layout']}]  {steps}, {f['ticked']} rows ticked"
              f"{', ' + str(f['archived']) + ' archived' if f['archived'] else ''}"
              f"{', v' + f['version'] if f['version'] else ''}  {f['name']}")
    if len(latest) == 1:
        f = next(iter(latest.values()))
        print(f"\nWork from: {f['name']} ({f['date']})")
    elif latest:
        print("\nWork from, for each site:")
        for key, f in latest.items():
            print(f"  {key}: {f['name']} ({f['date']})")
    for w in warn:
        print(f"WARNING: {w}")
    if set_aside:
        print(f"Skipped {len(set_aside)} file(s) in an 'Earlier audits' folder.")


if __name__ == "__main__":
    main()
