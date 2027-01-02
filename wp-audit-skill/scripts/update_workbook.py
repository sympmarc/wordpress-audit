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
import wp_audit_common  # noqa: E402,F401  (also finds the openpyxl shipped with the skill)
from openpyxl import load_workbook  # noqa: E402

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from wp_audit_common import KEEP_TABS, redact  # noqa: E402
from wp_audit_common import TABS, VERSION, summarize  # noqa: E402
from build_workbook import people_gap_rows, read_people  # noqa: E402

DONE = "\u2611"
HEADER = 4
EXPORT_TABS = {"Accessibility", "Broken links", "Unlinked pages", "Unused media", "Drafts and private"}
PRIORITY_RANK = {"High": 3, "Medium": 2, "Low": 1, "Info": 0}
# A row checked and found to be a false result: "Tested ... works", "checked, not a problem" (#210).
NOT_A_PROBLEM = re.compile(r"^(tested|checked)\b[^.]*\b(works|fine|ok|not a problem|false result|loads)\b|\bnot a problem\b", re.I)
# Kinds whose rule changed in a version: rows the new rule no longer finds weren't fixed on the site (#194).
RULE_CHANGES = {
    "1.9.1": {"Pages with no links to them", "Linked only from unlinked pages"},
    "1.10.0": {"Published test, draft or template pages", "Links to addresses not found on the site"},
}


def version_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v or ""))[:3]) or (0,)


def script_kinds():
    """Kinds the scripts can produce: anything else on a rechecked tab was found by hand (#195)."""
    here = os.path.dirname(os.path.abspath(__file__))
    found = set()
    for name in ("analyze_export.py", "plugin_checks.py"):
        try:
            text = open(os.path.join(here, name), encoding="utf-8").read()
        except OSError:
            continue
        found.update(re.findall(r'"([A-Z][^"\n]{3,80})"\)', text))
        found.update(re.findall(r'kind="([^"]+)"', text))
    return found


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

    if "Other checks" in rechecked:  # roles and accounts nobody holds: found again, or resolved once named (#202)
        people = new.get("people") if "people" in new else read_people(wb)[0]
        services = new.get("services") if "services" in new else read_people(wb)[1]
        tabs["Other checks"] = [r for r in tabs["Other checks"] if r.get("kind") not in ("Nobody named for a role", "Services with no account holder")]
        tabs["Other checks"] += people_gap_rows({"people": people, "services": services})
    count = {"still open": 0, "new": 0, "reopened": 0, "resolved": 0, "kept, not rechecked": 0,
             "combined into one row": 0, "matched after rewording": 0, "priorities kept": 0,
             "priorities raised": 0, "new, priority set from reviewed rows": 0,
             "kept closed (checked, not a problem)": 0, "kept, found by hand": 0,
             "no longer found after a rule change": 0}
    closed_ok = []
    # The most common reviewed priority for each kind on each tab, for new rows of that kind (#209).
    reviewed = {}
    for p in old.values():
        reviewed.setdefault((p["tab"], p["kind"]), []).append(p["priority"])
    reviewed = {k: max(set(v), key=v.count) for k, v in reviewed.items()}
    hist = read_history(wb)
    made_with = next((h.get("version") for h in reversed(hist) if h.get("version")), "")
    changed_kinds = {k for v, kinds in RULE_CHANGES.items()
                     if version_tuple(made_with) < version_tuple(v) <= version_tuple(VERSION) for k in kinds}
    by_script = script_kinds()
    lits = " || ".join(x.lower() for x in by_script)
    new_kinds = {(t, r.get("kind")) for t, rs in tabs.items() for r in rs}
    script_marks = ("found in the export", "not yet tested live", "linked from", "tested live", "for example:",
                    "public lists", "axe-core", "lighthouse")

    def by_hand(p, tab):
        """A row the script couldn't have made: its kind isn't one the scripts use, nothing like it was
        found this time, and its evidence has none of the scripts' wording (#195)."""
        kind = p.get("kind") or ""
        if tab not in EXPORT_TABS:  # other tabs come from a connection or the owner, checked again each time
            return False
        if kind in by_script or (tab, kind) in new_kinds:
            return False
        if " ".join(kind.lower().split()[-3:]) in lits:
            return False
        ev = (p.get("evidence") or "").lower()
        return not any(m in ev for m in script_marks)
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
                usual = reviewed.get((tab, r.get("kind")))
                if usual and usual != r.get("priority"):
                    r["priority"] = usual  # start where this kind's rows were reviewed to (#209)
                    r["evidence"] = ("New: priority set like the other rows of this kind; review it. "
                                     + (r.get("evidence") or ""))
                    count["new, priority set from reviewed rows"] += 1
                count["new"] += 1
                continue
            matched.add(k)
            r["first_found"] = prev["first_found"] or today
            r["owner"] = r.get("owner") or prev["owner"]
            r.setdefault("kind", prev.get("kind"))
            if prev["done"] and NOT_A_PROBLEM.search(prev.get("evidence") or ""):
                closed_ok.append((tab, id(r), prev))  # checked and found fine: stays closed (#210)
                continue
            # Keep the reviewed priority, unless the new one is more serious (#209).
            np, op = r.get("priority") or "Low", prev.get("priority") or "Low"
            if PRIORITY_RANK.get(np, 1) > PRIORITY_RANK.get(op, 1) and np == "High":
                count["priorities raised"] += 1
            else:
                if np != op:
                    count["priorities kept"] += 1
                r["priority"] = op
            ev = r.get("evidence") or ""
            if (prev.get("evidence") or "").startswith(ev) and len(prev.get("evidence") or "") > len(ev):
                r["evidence"] = prev["evidence"]  # the reviewer's longer evidence
            if prev["done"]:
                r["evidence"] = (f"Marked done{' on ' + prev['date_fixed'] if prev['date_fixed'] else ''}, "
                                 f"but still found on {today}. " + r.get("evidence", ""))
                count["reopened"] += 1
            else:
                count["still open"] += 1

    for tab, rid, prev in closed_ok:
        tabs[tab] = [r for r in tabs[tab] if id(r) != rid]
        count["kept closed (checked, not a problem)"] += 1
        if mode == "archive" and not any(a.get("item") == prev["item"] and a.get("link") == prev["link"]
                                         and a.get("how", "").startswith("Checked") for a in archive):
            archive.append({**prev, "archived": today, "how": "Checked, not a problem"})
        elif mode == "keep":
            tabs[tab].append(prev)
    passed = re.compile(r"(passed|checks? (that )?passed|no problems?)\b", re.I)
    hand_kept = []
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
        if not prev["done"] and prev.get("kind") and by_hand(prev, tab):
            tabs.setdefault(tab, []).append(prev)  # found by hand: the script can't find it again (#195)
            hand_kept.append(prev)
            count["kept, found by hand"] += 1
            continue
        if not prev["done"] and prev.get("kind") in changed_kinds:
            count["no longer found after a rule change"] += 1  # not a fix on the site (#194)
            if mode != "purge":
                archive.append({**prev, "archived": today,
                                "how": f"No longer found (the check changed since {made_with or 'an earlier version'})"})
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

    # A role or account gap the owner has since filled on the People or Services tab is resolved (#202).
    now_people = new.get("people") if "people" in new else read_people(wb)[0]
    now_services = new.get("services") if "services" in new else read_people(wb)[1]
    current = {r["item"] for r in people_gap_rows({"people": now_people, "services": now_services})}
    if any(p.get("name") for p in now_people or []):
        for t, rs in tabs.items():
            for r in [r for r in rs if r.get("kind") in ("Nobody named for a role", "Services with no account holder")
                      and r["item"] not in current]:
                rs.remove(r)
                archive.append({**{k: r.get(k) for k in ("priority", "item", "link", "problem", "evidence", "owner",
                                                         "first_found", "kind")}, "tab": t,
                                "date_fixed": today, "archived": today, "how": "Named on the People or Services tab"})
                count["resolved"] += 1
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
    # People and Services (#202) carry over unless this check gives new ones.
    kept_people, kept_services = read_people(wb)
    if "people" not in new and kept_people:
        new["people"] = kept_people
    if "services" not in new and kept_services:
        new["services"] = kept_services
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
    # Older files find_audits.py ticks has checked, plus last month's file itself: its ticks are carried over now.
    from build_workbook import read_older_record
    from find_audits import saved_time
    record = {e[0]: e for e in read_older_record(wb)}
    record[os.path.basename(old_path)] = [os.path.basename(old_path), saved_time(old_path), today]
    new["older_files_checked"] = list(record.values())
    new["rechecked"] = True
    history = read_history(wb)
    if prev and prev.get("_overall_date"):
        # Record the last check as it ended, with the fixes ticked since it was built, under the current
        # rules, so the chart and "Last check" agree (#222).
        was = next((h for h in history if h.get("date") == prev.get("_overall_date")), {})
        history = [h for h in history if h.get("date") != prev.get("_overall_date")]
        changed = was.get("overall") not in (None, last["score"]) or was.get("work_done") not in (None, last["work_done"])
        history.append({**was, "date": prev.get("_overall_date"), "overall": last["score"], "grade": last["grade"],
                        "urgent": last["urgent"], "work_done": last["work_done"], **last["grades"],
                        **({"note": ((was.get("note") + "; ") if was.get("note") else "") + "updated from ticks"}
                           if changed else {})})
        history.sort(key=lambda h: str(h.get("date")))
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
    if hand_kept:
        print("Rows found by hand, kept open because the script can't find them again. Confirm each: still true, "
              "fixed, or gone:")
        for p in hand_kept[:40]:
            print(f"  {p['tab']}: {p['item']} ({p['kind']})")
    if count["reopened"]:
        print("Some rows were ticked done but are still found. Mention them to the owner.")


if __name__ == "__main__":
    main()
