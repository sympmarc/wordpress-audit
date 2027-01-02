#!/usr/bin/env python3
# Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting
# SPDX-License-Identifier: MIT
"""Compare audit spreadsheets by what is inside them, to find the one to work from.

Usage:
  python3 -I find_audits.py FILE.xlsx|FOLDER [...] [--json]   folders are searched for .xlsx files
  python3 -I find_audits.py ticks check|apply ...            ticks in older copies (see TICKS_DOC below)
  python3 -I find_audits.py summary FOLDER [...] [--out F]   one summary across sites (see SUMMARY_DOC)

The three commands share one file to keep the skill within Cowork's 20-file limit (#203); they were
find_audits.py, merge_ticks.py and sites_summary.py.

For each file: the site and date the spreadsheet records, Summary steps done, rows
ticked, the layout (current, earlier version, older, or not an audit), the skill version,
and whether the name follows "<Site> site cleanup audit YYYY-MM-DD.xlsx". Files are
sorted newest first by the recorded date, not the file name or the file's modified time.
Warns when two files for the same site look current (same date, or ticks that differ),
and about names that look mistyped (a doubled extension or doubled dots). Reads only;
never renames, moves or deletes anything. Needs openpyxl."""
import argparse
import json
import os
import re
import sys
import zipfile
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wp_audit_common  # noqa: E402,F401  (also finds the openpyxl shipped with the skill)
from build_workbook import DONE, HEAD_ROW, HEADER, OLDER_RECORD as RECORD, OPEN, glance_charts, read_older_record  # noqa: E402
from wp_audit_common import TABS, limited, summarize  # noqa: E402
from update_workbook import day, earlier_version, key, loose, older_layout, rows, scorecard_status  # noqa: E402
from openpyxl import Workbook, load_workbook  # noqa: E402
from openpyxl.styles import Font, PatternFill  # noqa: E402

TICKS_DOC = """Find ticks, dates, owners and notes in older audit spreadsheets that the newest one lacks.

Shared audit files can keep being edited after a newer audit exists. Run this on every
audit or re-check, before anything else touches the newest file:

  python3 -I find_audits.py ticks check NEWEST.xlsx FILE.xlsx|FOLDER [...] --out changes.json
  python3 -I find_audits.py ticks apply NEWEST.xlsx changes.json OUT.xlsx

check: compares each older audit of the same site with the newest, row by row (matching
rows by what they say, as --keep-ticks does), and lists what is ticked or written there
but missing from the newest. Every .xlsx records when it was last saved (docProps), and
the newest audit keeps a hidden "Older files checked" tab with each older file's saved
time at its last check: a file saved no later than that is skipped. Files in an
"Earlier audits" folder (set aside by Start fresh) are compared too, but their changes
are marked "set_aside": ask before merging those. Where copying files in lost their folders
(Microsoft 365 Copilot Chat does this), name those files with --set-aside. A row ticked in an older file that the
newest audit found again is marked "ask" (the problem may be back). Reads only.

apply: writes OUT.xlsx, a copy of NEWEST with the changes in changes.json applied (remove
any the owner didn't approve first; keep "files" whole), and records every file in
"files" as checked. Never changes an older file. Ticks, dates and owners are only
filled in where the newest is blank; a different owner already there is reported, not
replaced. Recalculate OUT.xlsx afterwards. Needs openpyxl."""

SUMMARY_DOC = """One summary across several audited sites: where each stands and which are due a re-check.

  python3 -I find_audits.py summary FOLDER_OR_FILE [MORE ...] [--out "Sites summary YYYY-MM-DD.xlsx"] [--json]

Give the folders that hold each site's audit spreadsheets (subfolders are searched, except
"Earlier audits"), or the spreadsheets themselves. For each site it finds the latest audit the
same way find_audits.py does, and scores it with the current rules: score, grade, urgent problems
open, work done, Summary steps done, any note beside the grade, and whether a re-check is due
(about a month after the audit). Read-only: it changes no audit file. Prints a table, and with
--out also writes it as a small spreadsheet."""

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
                           "been recorded in the wrong file. Run find_audits.py ticks check before going on.")
    for f in found:
        if f["layout"] == INCOMPLETE:
            out.append(f"'{f['name']}' is not a complete audit; don't work from it. Suggest deleting it.")
        if f["name_problem"]:
            out.append(f"'{f['name']}': {f['name_problem']}. Suggest a rename; don't rename it yourself.")
    return out


def find_main(argv):
    ap = argparse.ArgumentParser(prog="find_audits.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--set-aside", nargs="*", default=[], metavar="FILE",
                    help="files that were in an Earlier audits folder, when copying them in lost their folders")
    a = ap.parse_args(argv)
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


# ================================================================================================
# Ticks in older copies (formerly merge_ticks.py)
# ================================================================================================
STILL = "but still found on"


def saved_time(path):
    """When the file was last saved, from its own properties (Excel updates it on every save)."""
    try:
        with zipfile.ZipFile(path) as z:
            xml = z.read("docProps/core.xml").decode("utf-8", "replace")
    except (KeyError, OSError, zipfile.BadZipFile):
        return ""
    m = re.search(r"<dcterms:modified[^>]*>([^<]+)<", xml)
    return m.group(1).strip() if m else ""


def read_record(wb):
    """{file name: saved time at the last check} from the hidden tab."""
    return {e[0]: e[1] for e in read_older_record(wb)}


def write_record(wb, entries):
    """entries: {name: (saved, checked_on)}; keeps earlier entries for files not checked this time."""
    if RECORD in wb.sheetnames:
        ws = wb[RECORD]
        for line in ws.iter_rows(min_row=2, values_only=True):
            if line and line[0] and str(line[0]) not in entries:
                entries[str(line[0])] = (str(line[1] or ""), str(line[2] or ""))
        wb.remove(ws)
    ws = wb.create_sheet(RECORD)
    ws.append(["File", "Saved time at last check", "Checked on"])
    for name in sorted(entries):
        ws.append([name, *entries[name]])
    ws.sheet_state = "hidden"


def words(text):
    return set(re.findall(r"[a-z0-9]{3,}", html_text(text)))


def html_text(text):
    return re.sub(r"<[^>]+>", " ", str(text or "")).lower()


def similar(text, candidates):
    """The one candidate whose wording is clearly closest (most words shared), or None."""
    mine = words(text)
    if len(mine) < 3:
        return None
    scored = sorted(((len(mine & words(t)) / len(mine | words(t)), hit) for t, hit in candidates if words(t)),
                    key=lambda x: -x[0])
    if scored and scored[0][0] >= 0.6 and (len(scored) == 1 or scored[1][0] < scored[0][0] - 0.15):
        return scored[0][1]
    return None


def index(wb):
    """Rows of the newest file by key and by a loose item+link match, with their sheet row numbers."""
    exact, near = {}, {}
    exact["_all"] = []  # (tab, wording, (row, record)) for the similar-wording fallback
    for tab in ["Summary"] + TABS:
        if tab not in wb.sheetnames:
            continue
        ws = wb[tab]
        names = [c.value for c in ws[HEADER]]
        for n, line in enumerate(ws.iter_rows(min_row=HEADER + 1, values_only=True), HEADER + 1):
            r = dict(zip(names, line))
            if tab == "Summary":
                text = " ".join(str(r.get("What to do") or "").lower().split())
                if text:
                    exact[("Summary", text)] = (n, r)
                    exact["_all"].append(("Summary", text, (n, r)))
                continue
            if not any(str(r.get(k) or "").strip() for k in ("Item", "Link", "Problem")):
                continue
            exact[key(tab, r.get("Item"), r.get("Link"), r.get("Problem"))] = (n, r)
            near.setdefault((tab, loose(r.get("Item")), loose(r.get("Link"))), []).append((n, r))
            exact["_all"].append((tab, f"{r.get('Item')} {r.get('Problem')}", (n, r)))
            # Rows that moved tab between versions ("Backups" from Other checks to Security and server)
            near.setdefault(("*", loose(r.get("Item")), loose(r.get("Link"))), []).append((n, r, tab))
    if "Archive" in wb.sheetnames:  # resolved at a re-check: already done in the newest, nothing to merge
        for r in rows(wb["Archive"]):
            tab = r.get("Original tab")
            exact.setdefault(key(tab, r.get("Item"), r.get("Link"), r.get("Problem")), (None, r))
            near.setdefault((tab, loose(r.get("Item")), loose(r.get("Link"))), []).append((None, r))
            near.setdefault(("*", loose(r.get("Item")), loose(r.get("Link"))), []).append((None, r, tab))
    return exact, near


def same_owner(old, new):
    """True when the newest already names the older file's owner ("Sara" in "Sara (approved), Marc")."""
    old, new = str(old or "").strip().lower(), str(new or "").strip().lower()
    return not old or old == new or old in new


def extra_note(old, new):
    """Text the older file added to Evidence or Notes (record_fixes adds "Fixed DATE: ...")."""
    old, new = str(old or "").strip(), str(new or "").strip()
    if not old or old == new or old == "-" or old in new:
        return ""
    return old[len(new):].strip() if new and old.startswith(new) else ("" if new else old)


def compare(newest_wb, older_path, set_aside):
    wb = load_workbook(older_path)
    if older_layout(wb):
        return None, "made with an older layout: compare it by hand or convert it first"
    exact, near = index(newest_wb)
    changes = []
    for tab in ["Summary"] + TABS:
        if tab not in wb.sheetnames:
            continue
        for r in rows(wb[tab]):
            if tab == "Summary":
                text = " ".join(str(r.get("What to do") or "").lower().split())
                hit = exact.get(("Summary", text))
                title, note_col = r.get("What to do"), "Notes"
            else:
                hit = exact.get(key(tab, r.get("Item"), r.get("Link"), r.get("Problem")))
                if not hit:
                    same = near.get((tab, loose(r.get("Item")), loose(r.get("Link"))), [])
                    hit = same[0] if len(same) == 1 else None
                moved_to = None
                if not hit:
                    anywhere = near.get(("*", loose(r.get("Item")), loose(r.get("Link"))), [])
                    if len(anywhere) == 1:
                        n_, mine_, moved_to = anywhere[0]
                        hit = (n_, mine_)
                title, note_col = r.get("Item"), "Evidence"
            fuzzy = False
            if not hit and (r.get("Done") == DONE or r.get("Owner")):
                wording = title if tab == "Summary" else f"{r.get('Item')} {r.get('Problem')}"
                hit = similar(wording, [(t, h) for tb, t, h in exact["_all"] if (tb == "Summary") == (tab == "Summary")])
                fuzzy = bool(hit)
            done = r.get("Done") == DONE
            if not hit:
                if done:  # an owner alone on a row that's gone is nothing to act on
                    changes.append({"file": os.path.basename(older_path), "tab": tab, "row": None, "item": title,
                                    "done": done, "date_fixed": day(r.get("Date fixed")), "owner": r.get("Owner") or "",
                                    "not_in_newest": True, "set_aside": set_aside,
                                    "why": "no matching row in the newest audit (reworded, or no longer found)"})
                continue
            n, mine = hit
            if n is None:
                continue  # in the newest file's Archive: resolved since
            here = moved_to if tab != "Summary" and moved_to else tab
            c = {"file": os.path.basename(older_path), "tab": here, "row": n, "item": title, "set_aside": set_aside}
            if done and mine.get("Done") != DONE:
                c["done"] = True
                c["date_fixed"] = day(r.get("Date fixed"))
                if STILL in str(mine.get("Evidence") or ""):
                    c["ask"] = "the newest audit found this again after it was first ticked"
                elif fuzzy:
                    c["ask"] = f"matched by similar wording: \"{(mine.get('What to do') or mine.get('Item'))}\""
            if r.get("Date fixed") and not mine.get("Date fixed") and "done" not in c and mine.get("Done") == DONE:
                c["date_fixed"] = day(r.get("Date fixed"))
            if r.get("Owner") and not mine.get("Owner"):
                c["owner"] = r["Owner"]
            elif not same_owner(r.get("Owner"), mine.get("Owner")):
                c["owner_differs"] = f"older file: {r['Owner']}; newest: {mine.get('Owner')}"
            note = extra_note(r.get(note_col), mine.get(note_col))
            if note:
                c["note"] = note
            if fuzzy and "done" not in c:
                continue  # a reworded row: only a tick is worth asking about
            if len(c) > 5:
                changes.append(c)
    return changes, ""


def check(a):
    newest = load_workbook(a.newest)
    me = describe(a.newest)
    record = read_record(newest)
    files, problems = expand(a.files)
    report = {"newest": os.path.basename(a.newest), "files": [], "changes": [], "problems": problems}
    for p in files:
        if os.path.abspath(p) == os.path.abspath(a.newest):
            continue
        info = describe(p)
        if not info["date"] or site_key(info) != site_key(me):
            continue  # not an audit, or another site's: never mention it
        name, saved = os.path.basename(p), saved_time(p)
        set_aside = ("earlier audits" in os.path.normpath(p).lower().split(os.sep)[:-1]
                     or name in set(a.set_aside or []) or os.path.abspath(p) in {os.path.abspath(x) for x in a.set_aside or []})
        entry = {"file": name, "path": p, "date": info["date"], "saved": saved, "set_aside": set_aside}
        if saved and record.get(name) and saved <= record[name]:
            entry["status"] = "skipped: not saved since the last check"
        else:
            changes, why = compare(newest, p, set_aside)
            if changes is None:
                entry["status"] = why
            else:
                entry["status"] = f"{len(changes)} change(s)" if changes else "checked: nothing the newest lacks"
                report["changes"] += changes
        report["files"].append(entry)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1, ensure_ascii=False, default=str)
    for e in report["files"]:
        print(f"{e['file']} ({e['date']}{', set aside' if e['set_aside'] else ''}): {e['status']}")
    for c in report["changes"]:
        what = ", ".join(x for x in (
            "ticked done" + (f" {c['date_fixed']}" if c.get("date_fixed") else "") if c.get("done") else "",
            f"owner {c['owner']}" if c.get("owner") else "", "a note" if c.get("note") else "",
            f"fixed date {c['date_fixed']}" if c.get("date_fixed") and not c.get("done") else "") if x)
        flag = " [ASK: " + c["ask"] + "]" if c.get("ask") else ""
        flag += " [SET ASIDE: ask first]" if c.get("set_aside") else ""
        flag += f" [owner differs: {c['owner_differs']}]" if c.get("owner_differs") else ""
        where = f"{c['tab']} row {c['row']}" if c.get("row") else f"{c['tab']} (no matching row: {c['why']})"
        print(f"  {c['file']}: {where}: {c['item']}: {what or 'see flags'}{flag}")
    for p in problems:
        print(f"Skipped {p}")
    if not report["files"]:
        print("No older audits of this site to check.")
    print(f"Saved {a.out}.")


def apply(a):
    with open(a.changes, encoding="utf-8") as f:
        report = json.load(f)
    with zipfile.ZipFile(a.newest) as z:
        had_charts = any(n.startswith("xl/charts/chart") for n in z.namelist())
    wb = load_workbook(a.newest)
    done, skipped = [], []
    for c in report.get("changes", []):
        if not c.get("row") or c["tab"] not in wb.sheetnames:
            skipped.append(f"{c['tab']}: {c['item']}: no matching row; add it by hand if it still applies")
            continue
        ws = wb[c["tab"]]
        col = {cell.value: cell.column for cell in ws[HEADER] if cell.value}
        r = c["row"]
        made = []
        if c.get("done") and ws.cell(r, col["Done"]).value == OPEN:
            ws.cell(r, col["Done"]).value = DONE
            made.append("ticked")
        if c.get("date_fixed") and "Date fixed" in col and not ws.cell(r, col["Date fixed"]).value:
            ws.cell(r, col["Date fixed"]).value = c["date_fixed"]
            made.append("date")
        if c.get("owner") and "Owner" in col and not ws.cell(r, col["Owner"]).value:
            ws.cell(r, col["Owner"]).value = c["owner"]
            made.append("owner")
        if c.get("note"):
            target = col.get("Notes") if c["tab"] == "Summary" else col.get("Evidence")
            old = str(ws.cell(r, target).value or "").strip()
            if c["note"] not in old:
                ws.cell(r, target).value = (old + " " if old and old != "-" else "") + c["note"]
                made.append("note")
        (done if made else skipped).append(f"{c['tab']} row {r}: {c['item']}" + (f" ({', '.join(made)})" if made
                                                                                  else ": already there"))
    today = date.today().isoformat()
    write_record(wb, {e["file"]: (e.get("saved") or "", today) for e in report.get("files", [])})
    wb.calculation.fullCalcOnLoad = True
    if "Scorecard" in wb.sheetnames and had_charts:
        glance_charts(wb)
    wb.save(a.out)
    print(f"Merged {len(done)}:")
    for line in done:
        print(f"  - {line}")
    if skipped:
        print(f"Not merged {len(skipped)}:")
        for line in skipped:
            print(f"  - {line}")
    print(f"Recorded {len(report.get('files', []))} older file(s) as checked. Saved {a.out}. Recalculate it.")


def ticks_main(argv):
    ap = argparse.ArgumentParser(prog="find_audits.py ticks", description=TICKS_DOC, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("newest")
    c.add_argument("files", nargs="+")
    c.add_argument("--out", required=True)
    c.add_argument("--set-aside", nargs="*", default=[], metavar="FILE",
                   help="files that were in an Earlier audits folder, when copying them in lost their folders")
    p = sub.add_parser("apply")
    p.add_argument("newest")
    p.add_argument("changes")
    p.add_argument("out")
    a = ap.parse_args(argv)
    check(a) if a.cmd == "check" else apply(a)


# ================================================================================================
# Summary across sites (formerly sites_summary.py)
# ================================================================================================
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


def summary_main(argv):
    ap = argparse.ArgumentParser(prog="find_audits.py summary", description=SUMMARY_DOC, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--out")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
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


def main():
    argv = sys.argv[1:]
    if argv[:1] == ["ticks"]:
        return ticks_main(argv[1:])
    if argv[:1] == ["summary"]:
        return summary_main(argv[1:])
    return find_main(argv)


if __name__ == "__main__":
    main()
