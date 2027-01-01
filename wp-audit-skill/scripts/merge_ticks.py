#!/usr/bin/env python3
# Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting
# SPDX-License-Identifier: MIT
"""Find ticks, dates, owners and notes in older audit spreadsheets that the newest one lacks.

Shared audit files can keep being edited after a newer audit exists. Run this on every
audit or re-check, before anything else touches the newest file:

  python3 -I merge_ticks.py check NEWEST.xlsx FILE.xlsx|FOLDER [...] --out changes.json
  python3 -I merge_ticks.py apply NEWEST.xlsx changes.json OUT.xlsx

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
replaced. Recalculate OUT.xlsx afterwards. Needs openpyxl.
"""
import argparse
import json
import os
import re
import sys
import zipfile
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_workbook import DONE, HEADER, OLDER_RECORD as RECORD, OPEN, glance_charts, read_older_record  # noqa: E402
from find_audits import describe, expand, site_key  # noqa: E402
from wp_audit_common import TABS  # noqa: E402
from update_workbook import day, key, loose, older_layout, rows  # noqa: E402
from openpyxl import load_workbook  # noqa: E402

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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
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
    a = ap.parse_args()
    check(a) if a.cmd == "check" else apply(a)


if __name__ == "__main__":
    main()
