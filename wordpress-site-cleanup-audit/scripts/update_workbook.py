#!/usr/bin/env python3
# Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting
# SPDX-License-Identifier: MIT
"""Merge a new month's findings into last month's audit spreadsheet.

Usage:
  python3 -I update_workbook.py OLD.xlsx findings.json merged.json --resolved archive|purge|keep
  python3 -I build_workbook.py merged.json "<Site> site cleanup audit YYYY-MM-DD.xlsx"

What it does, row by row on each detail tab:
- Found again: keeps Done, Owner, Date fixed and First found from the old file.
  If it was ticked Done but is still found, it is unticked and the evidence says so.
- New this month: added with today's date as First found.
- Not found again, on a tab that was rechecked (the tab is present in findings.json,
  even as an empty list): treated as resolved, then archived, deleted (purge) or kept
  ticked on its tab (keep), as chosen.
- On a tab that was not rechecked: old rows are kept as they were.
- Now reported as one row for the whole site (http:// links): the old rows for each page
  are replaced by it, not counted as resolved.
Rows ticked Done are resolved too. Summary steps keep their ticks, owners, dates and
notes when the step's wording is unchanged; if findings.json has no Summary, the
spreadsheet's steps are kept as they are. What was checked rows and area statuses for
anything not rechecked are kept, marked with the date they were last checked, so a
partial re-check never drops them. Earlier Archive rows are always kept.
Prints what changed. Needs openpyxl.
"""
import html
import json
import re
import sys
from datetime import date, datetime
from urllib.parse import unquote

import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vendor_path  # noqa: E402,F401  (openpyxl shipped with the skill, if not installed)
from openpyxl import load_workbook  # noqa: E402

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from privacy import KEEP_TABS, redact  # noqa: E402
from scoring import TABS, summarize  # noqa: E402

DONE = "\u2611"
HEADER = 4


def read_history(wb):
    """The History tab's rows, as dicts keyed like build_workbook's history rows."""
    history = []
    if "History" in wb.sheetnames:
        ws = wb["History"]
        names = [c.value for c in ws[HEADER]]
        keys = {"Date": "date", "Overall": "overall", "Grade": "grade", "Urgent open": "urgent",
                "Work done %": "work_done", "Resolved": "resolved", "Note": "note", "Skill version": "version"}
        for line in ws.iter_rows(min_row=HEADER + 1, values_only=True):
            if line and line[0]:
                row = {keys.get(n, n): (day(v) if n == "Date" else v)
                       for n, v in zip(names, line) if n and v not in (None, "")}
                if "Grade" not in names:  # made with the earlier points-based scoring
                    row = {"date": row["date"], "resolved": row.get("resolved", ""), "note": "earlier scoring"}
                history.append(row)
    return history


def key(tab, item, link, problem):
    if tab not in KEEP_TABS:  # older files may hold addresses that are now replaced
        item, link, problem = redact(item), redact(link), redact(problem)
    words = re.sub(r"\d+", "#", (problem or "").lower())
    words = " ".join(words.split()[:8])
    return (tab, html.unescape(item or "").strip().lower(), (link or "").strip().lower(), words)


def loose(text):
    """An address or title with entities, encoded characters and punctuation taken out, so the same page
    still matches after a theme, an export or a slug change rewrites them ("part-14-%e2%80%93-misc" and
    "part-14-misc" are the same post)."""
    text = html.unescape(unquote(str(text or ""))).lower()
    return re.sub(r"[^a-z0-9/:.]+", "", text).rstrip("/")


# Kinds that earlier versions named differently, for rows the current version reports as one group.
KIND_ALIASES = {"possibly unused": "Possibly unused media", "# internal links use http": "http:// links to this site"}


def same_kind(old_kind, new_kind):
    old_kind = (old_kind or "").strip()
    return old_kind == new_kind or any(old_kind.lower().startswith(a) and new_kind == k for a, k in KIND_ALIASES.items())


def day(value):
    if isinstance(value, (datetime, date)):
        return value.strftime("%Y-%m-%d")
    return str(value or "").strip()


def rows(ws):
    names = [c.value for c in ws[HEADER]]
    for line in ws.iter_rows(min_row=HEADER + 1, values_only=True):
        rec = dict(zip(names, line))
        # Rows count only when they hold a finding; formula columns alone don't make a row.
        if any(str(rec.get(k) or "").strip() for k in ("Item", "What to do", "Date")):
            yield rec


def scorecard_status(wb):
    """Area statuses from the Scorecard table, wherever its header row is."""
    out = {}
    if "Scorecard" not in wb.sheetnames:
        return out
    ws, found = wb["Scorecard"], False
    for line in ws.iter_rows(max_col=2, values_only=True):
        if line[0] == "Area":
            found = True
        elif found and line[0] in TABS:
            out[line[0]] = line[1] or "Checked"
    return out


def older_layout(wb):
    """True for spreadsheets made before the current layout: no Scorecard, or detail tabs without Item/Priority headers."""
    if "Scorecard" not in wb.sheetnames:
        return True
    for t in TABS:
        if t in wb.sheetnames:
            names = [c.value for c in wb[t][HEADER]]
            if "Item" not in names or "Priority" not in names:
                return True
    return False


def rows_any(ws):
    names = [c.value for c in ws[HEADER]]
    for line in ws.iter_rows(min_row=HEADER + 1, values_only=True):
        if any(v not in (None, "") for v in line):
            yield dict(zip(names, line))


def earlier_version(wb):
    """True for current-layout spreadsheets made before kinds and the urgent-problem cap (convert_workbook.py)."""
    for t in TABS:
        if t in wb.sheetnames and "Kind" not in [c.value for c in wb[t][HEADER]]:
            return True
    return not any(r[0] == "Capped" for r in wb["Scorecard"].iter_rows(max_col=1, values_only=True))


def main():
    if len(sys.argv) != 6 or sys.argv[4] != "--resolved" or sys.argv[5] not in ("archive", "purge", "keep"):
        sys.exit(__doc__)
    old_path, new_path, out_path, _, mode = sys.argv[1:]
    today = date.today().isoformat()
    wb = load_workbook(old_path)
    if older_layout(wb):
        sys.exit("This spreadsheet uses an older layout (no Scorecard, or tabs without Priority and Item columns), "
                 "so it can't be merged automatically. Convert it by hand first: see 'Older spreadsheets' in "
                 "references/spreadsheets.md.")
    if earlier_version(wb):
        sys.exit("This spreadsheet was made by an earlier version of the skill (no Kind column or no score cap). "
                 "Convert it first with convert_workbook.py, build it with build_workbook.py, then merge into "
                 "that: see 'Older spreadsheets' in references/spreadsheets.md.")
    with open(new_path, encoding="utf-8") as f:
        new = json.load(f)
    tabs = new.setdefault("tabs", {})
    rechecked = set(tabs)
    old, archive = {}, []
    old_status = scorecard_status(wb)
    old_rows = {t: [] for t in TABS}
    for ws in wb.worksheets:
        if ws.title in ("Summary", "What was checked", "Scorecard", "History", "Page scores"):
            continue
        if ws.title == "Archive":
            for r in rows(ws):
                archive.append({"tab": r.get("Original tab"), "priority": r.get("Priority"),
                                "item": r.get("Item"), "link": r.get("Link"), "problem": r.get("Problem"),
                                "evidence": r.get("Evidence"), "owner": r.get("Owner"),
                                "first_found": day(r.get("First found")), "date_fixed": day(r.get("Date fixed")),
                                "archived": day(r.get("Archived")), "how": r.get("How it was resolved"),
                                "kind": r.get("Kind") or r.get("Item")})
            continue
        for r in rows(ws):
            rec = {"tab": ws.title, "priority": r.get("Priority") or "Low", "item": r.get("Item") or "",
                   "link": r.get("Link") or "", "problem": r.get("Problem") or "", "fix": r.get("Suggested fix") or "",
                   "evidence": r.get("Evidence") or "", "owner": r.get("Owner") or "",
                   "date_fixed": day(r.get("Date fixed")), "first_found": day(r.get("First found")),
                   "done": r.get("Done") == DONE, "kind": r.get("Kind") or r.get("Item") or ""}
            old[key(ws.title, rec["item"], rec["link"], rec["problem"])] = rec
            if ws.title in old_rows:
                old_rows[ws.title].append(rec)

    count = {"still open": 0, "new": 0, "reopened": 0, "resolved": 0, "kept, not rechecked": 0,
             "combined into one row": 0, "matched after rewording": 0}
    matched, combined = set(), {}
    # Fallbacks for rows whose wording changed between checks or skill versions: same tab and page
    # (with the same problem, or the only row for that page on either side). Pages that many rows
    # share (plugins.php) never match this way, so a real fix there still counts as resolved.
    by_page, by_page_problem, new_pages = {}, {}, {}
    for o, p in old.items():
        if p["link"] and loose(p["link"]):
            page = (p["tab"], loose(p["link"]), loose(p["item"]) if p["tab"] == "Accessibility" else "")
            by_page.setdefault(page, []).append(o)
            by_page_problem.setdefault(page[:2] + (o[3],), []).append(o)
    for tab, found in tabs.items():
        for r in found:
            if r.get("link") and loose(r.get("link")):
                page = (tab, loose(r["link"]), loose(r.get("item")) if tab == "Accessibility" else "")
                new_pages[page] = new_pages.get(page, 0) + 1

    def reworded(tab, r):
        if not (r.get("link") and loose(r.get("link"))):
            return None
        page = (tab, loose(r["link"]), loose(r.get("item")) if tab == "Accessibility" else "")
        words = key(tab, "", "", r.get("problem"))[3]
        same_problem = [o for o in by_page_problem.get(page[:2] + (words,), []) if o not in matched]
        if len(same_problem) == 1:
            return same_problem[0]
        same_page = by_page.get(page, [])
        if len(same_page) == 1 and new_pages.get(page) == 1 and same_page[0] not in matched:
            return same_page[0]
        return None

    for tab, found in tabs.items():
        for r in found:
            k = key(tab, r.get("item"), r.get("link"), r.get("problem"))
            prev = old.get(k)
            if prev is None and not r.get("groups_kind"):
                alt = reworded(tab, r)
                if alt:
                    k, prev = alt, old[alt]
                    count["matched after rewording"] += 1
            if r.pop("groups_kind", False) and not prev:
                same = {o: p for o, p in old.items() if p["tab"] == tab and same_kind(p["kind"], r.get("kind"))
                        and not p["done"] and o not in matched}
                if same:
                    matched.update(same)
                    first = min((p["first_found"] for p in same.values() if p["first_found"]), default=today)
                    combined[(tab, r.get("kind"))] = first
                    r["first_found"] = first
                    r["owner"] = r.get("owner") or next((p["owner"] for p in same.values() if p["owner"]), "")
                    count["combined into one row"] += len(same)
                    continue
                if (tab, r.get("kind")) in combined:  # another group of rows already combined above
                    r["first_found"] = combined[(tab, r.get("kind"))]
                    continue
            if not prev:
                r["first_found"] = today
                r["new_this_check"] = True  # shown as "New since last check" on the Scorecard (#139)
                count["new"] += 1
                continue
            matched.add(k)
            r["first_found"] = prev["first_found"] or today
            r["owner"] = r.get("owner") or prev["owner"]
            r.setdefault("kind", prev.get("kind"))
            if prev["done"]:
                r["evidence"] = (f"Marked done{' on ' + prev['date_fixed'] if prev['date_fixed'] else ''}, "
                                 f"but still found on {today}. " + r.get("evidence", ""))
                count["reopened"] += 1
            else:
                count["still open"] += 1

    passed = re.compile(r"(passed|checks? (that )?passed|no problems?)\b", re.I)
    for k, prev in old.items():
        if k in matched:
            continue
        tab = prev["tab"]
        if passed.match(prev.get("kind") or prev.get("item") or ""):
            count["passed notes dropped"] = count.get("passed notes dropped", 0) + 1  # a check that passed, not a fix (#120)
            continue
        if tab not in rechecked and not prev["done"]:
            tabs.setdefault(tab, []).append(prev)
            count["kept, not rechecked"] += 1
            continue
        count["resolved"] += 1
        how = "Ticked done" if prev["done"] else "No longer found"
        if tab in rechecked and prev["done"]:
            how = "Ticked done; not found again"
        if mode == "archive":
            archive.append({**prev, "archived": today, "how": how,
                            "date_fixed": prev["date_fixed"] or ("" if not prev["done"] else today)})
        elif mode == "keep":
            prev.update(done=True, date_fixed=prev["date_fixed"] or today,
                        evidence=f"{how} ({today}). " + prev["evidence"])
            tabs.setdefault(tab, []).append(prev)

    steps = {}
    if "Summary" in wb.sheetnames:
        for r in rows(wb["Summary"]):
            steps[" ".join(str(r.get("What to do") or "").lower().split())] = r
    carried = 0
    kept = {"summary": 0, "coverage": 0, "area_status": 0}
    last_date = re.search(r"(\d{4}-\d{2}-\d{2})", str(wb["Summary"]["A2"].value or "")) \
        if "Summary" in wb.sheetnames else None
    last_date = last_date.group(1) if last_date else "the last check"
    if not new.get("summary") and steps:
        # No new Summary: keep the spreadsheet's steps, with their ticks, owners, dates and notes.
        new["summary"] = []
        for r in steps.values():
            new["summary"].append({"priority": r.get("Priority") or "Medium", "action": r["What to do"],
                                   "why": r.get("Why") or "-", "tab": r.get("Details tab") or "",
                                   "owner": r.get("Owner") or "", "notes": r.get("Notes") or "",
                                   "done": r.get("Done") == DONE, "date_fixed": day(r.get("Date fixed"))})
        kept["summary"] = len(new["summary"])
    elif new.get("summary"):
        dropped = len(set(steps) - {" ".join(s.get("action", "").lower().split()) for s in new["summary"]})
        if dropped:
            print(f"NOTE: {dropped} Summary steps in the spreadsheet aren't in the new Summary and will be "
                  "dropped. Keep any that still apply.")
    old_cov = []
    if "What was checked" in wb.sheetnames:
        for r in rows_any(wb["What was checked"]):
            if r.get("Check"):
                old_cov.append({"check": r["Check"], "status": r.get("Status") or "Checked",
                                "note": r.get("How it was checked, or why not") or ""})
    have = {c.get("check") for c in new.get("coverage") or []}
    for c in old_cov:
        if c["check"] not in have:
            # Not checked again this time: keep the row, saying when it was last checked.
            note = c["note"] if f"from the {last_date} check" in c["note"] else \
                (c["note"] + " " if c["note"] else "") + f"(Not rechecked; from the {last_date} check.)"
            new.setdefault("coverage", []).append({**c, "note": note})
            kept["coverage"] += 1
    # `rechecked` is the set of tabs findings.json brought, taken before old rows were added back.
    status_new = new.setdefault("area_status", {})
    for t, st in old_status.items():
        if t not in status_new and t not in rechecked:
            status_new[t] = st
            kept["area_status"] += 1
    for s in new.get("summary", []):
        prev = steps.get(" ".join(s.get("action", "").lower().split()))
        if prev:
            carried += 1
            s.setdefault("owner", prev.get("Owner") or "")
            s.setdefault("notes", prev.get("Notes") or "")
            if prev.get("Done") == DONE:
                s["done"] = True
                s.setdefault("date_fixed", day(prev.get("Date fixed")))

    new["archive"] = archive
    new["resolved_this_check"] = count["resolved"]
    # Keep the accessibility deadline and the last hand checks unless this check sets new ones (#157, #154).
    if not new.get("accessibility_deadline") and "Scorecard" in wb.sheetnames:
        sc = wb["Scorecard"]
        for r in range(1, 20):
            if sc.cell(r, 1).value == "Accessibility deadline":
                m = re.search(r"\d{4}-\d{2}-\d{2}", str(sc.cell(r, 2).value or ""))
                if m:
                    new["accessibility_deadline"] = m.group(0)
    if not new.get("hand_checks") and "Hand checks" in wb.sheetnames:
        hs = wb["Hand checks"]
        head = [c.value for c in hs[HEADER]]
        kept_hand = []
        for r in range(HEADER + 1, hs.max_row + 1):
            row = dict(zip(head, (c.value for c in hs[r])))
            if row.get("Page"):
                kept_hand.append({"page": row["Page"], "link": row.get("Link") or "", "date": day(row.get("Date checked")),
                                  "checks": {k: v for k, v in row.items() if k not in ("Page", "Link", "Date checked") and v}})
        if kept_hand:
            new["hand_checks"] = kept_hand
    # Last check, scored with the current rules so the comparison is fair.
    present = {t: old_rows[t] for t in TABS if t in wb.sheetnames}
    status = {t: old_status.get(t, "Checked" if t in present else "Not checked") for t in TABS}
    old_archive = [a for a in archive if a.get("archived") != today]
    last = summarize(present, status, old_archive)
    prev = dict(last["grades"])
    if last["score"] is not None:
        prev["_overall"] = f"{last['score']} ({last['grade']})"
        first = re.search(r"(\d{4}-\d{2}-\d{2})", str(wb["Summary"]["A2"].value or "")) if "Summary" in wb.sheetnames else None
        prev["_overall_date"] = first.group(1) if first else "the last check"
    new["previous_scores"] = prev
    # Older files merge_ticks.py has checked, plus last month's file itself: its ticks are carried over now.
    from build_workbook import read_older_record
    from merge_ticks import saved_time
    record = {e[0]: e for e in read_older_record(wb)}
    record[os.path.basename(old_path)] = [os.path.basename(old_path), saved_time(old_path), today]
    new["older_files_checked"] = list(record.values())
    new["rechecked"] = True
    history = read_history(wb)
    if prev and not any(h.get("date") == prev.get("_overall_date") and "grade" in h for h in history):
        # Record the last check under the current rules, so progress has a fair starting point.
        history = [h for h in history if h.get("date") != prev.get("_overall_date")]
        history.append({"date": prev.get("_overall_date"), "overall": last["score"], "grade": last["grade"],
                        "urgent": last["urgent"], "work_done": last["work_done"], **last["grades"]})
    new["history"] = history
    # Lighthouse page scores: keep earlier pages, and let this check's results replace them page by page.
    pages = {}
    if "Page scores" in wb.sheetnames:
        for r in rows_any(wb["Page scores"]):
            if r.get("Page") and isinstance(r.get("Score"), (int, float)):
                pages[r.get("Link") or r["Page"]] = {"page": r["Page"], "link": r.get("Link") or "",
                                                     "score": r["Score"], "date": day(r.get("Date checked")),
                                                     "issues": r.get("Main issues") or ""}
    for s in new.get("lighthouse") or []:
        pages[s.get("link") or s["page"]] = s
    if pages:
        new["lighthouse"] = list(pages.values())
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(new, f, indent=1, ensure_ascii=False)
    for k, v in count.items():
        print(f"{k}: {v}")
    print(f"resolved items handled by: {mode}; archive now holds {len(archive)} rows")
    print(f"summary steps carried over: {carried} of {len(new.get('summary', []))}"
          + (f" (none in findings.json: kept all {kept['summary']} from the spreadsheet)" if kept["summary"] else ""))
    print(f"kept from the spreadsheet: {kept['coverage']} What was checked rows not rechecked, "
          f"{kept['area_status']} area statuses for tabs not rechecked")
    if count["reopened"]:
        print("Some rows were ticked done but are still found. Mention them to the owner.")


if __name__ == "__main__":
    main()
