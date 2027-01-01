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
import base64
import os
import re
import sys
from urllib.parse import urlsplit
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_workbook import DONE, HEADER, NEEDED_ROLES, PRIORITIES, TABS, read_people  # noqa: E402
from wp_audit_common import VERSION, limited, summarize  # noqa: E402
from update_workbook import earlier_version, older_layout, rows_any, scorecard_status  # noqa: E402
from openpyxl import load_workbook  # noqa: E402
import wp_audit_common as wcag  # noqa: E402


def accessibility_section(wb):
    """Plain facts for the report's accessibility section (#158): criteria, documents, the deadline.

    Worked out from the rows, as they're ticked today, so the file doesn't need recalculating.
    """
    if "Accessibility" not in wb.sheetnames:
        return None
    acc = [r for r in rows(wb["Accessibility"]) if r.get("Done") != DONE]
    failing = Counter()
    for r in acc:
        for cid in re.findall(r"(?<=[:;] )(\d\.\d\.\d+)(?= )", str(r.get("Evidence") or "")):
            failing[cid] += 1
    static = {}
    if "Accessibility criteria" in wb.sheetnames:
        for r in rows(wb["Accessibility criteria"]):
            m = re.search(r'"([^"]+)"\)$', str(r.get("Result") or ""))
            static[str(r.get("Criterion"))] = m.group(1) if m else str(r.get("Result") or "")
    target = {c for c, _, _ in wcag.CRITERIA}
    result = {c: ("Fails" if failing.get(c) else static.get(c, "Not checked")) for c in target}
    by_level = {lv: Counter(result[c] for c, _, l2 in wcag.CRITERIA if l2 == lv) for lv in ("A", "AA")}
    deadline = ""
    sc = wb["Scorecard"]
    for r in range(1, 20):
        if sc.cell(r, 1).value == "Accessibility deadline":
            m = re.search(r"\d{4}-\d{2}-\d{2}", str(sc.cell(r, 2).value or ""))
            deadline = m.group(0) if m else ""
    days = (date.fromisoformat(deadline) - date.today()).days if deadline else None
    return {
        "standard": wcag.STANDARD,
        "criteria": {lv: dict(c) for lv, c in by_level.items()},
        "failing_criteria": [{"criterion": c, "name": wcag.NAMES[c][0], "level": wcag.NAMES[c][1], "open_rows": n}
                             for c, n in sorted(failing.items()) if c in target],
        "beyond_2_1_failing": sorted(c for c in failing if c not in target),
        "documents_that_could_be_pages": sum(1 for r in acc if r.get("Kind") == "Documents that could be pages"),
        "documents_to_check": sum(1 for r in acc if r.get("Kind") == "Documents to check by hand"),
        "archive_review_candidates": sum(1 for r in acc if "archive-review candidate" in str(r.get("Evidence") or "")),
        "deadline": deadline, "days_left": days,
        # Say this in the report, in plain words: evidence, not a claim that the site conforms.
        "not_a_conformance_claim": "This is evidence from the audit, not a statement that the site meets the "
                                   "standard. An expert review with a screen reader is advised before a deadline.",
    }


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
    for label, value in ws.iter_rows(min_row=1, max_row=40, max_col=2, values_only=True):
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


def trend_chart(points, path):
    """Draw the overall score at each check as a small PNG. Returns '' or why it couldn't."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return "matplotlib isn't available here"
    fig, ax = plt.subplots(figsize=(6.4, 2.6), dpi=200)
    xs = [p["date"] for p in points]
    ys = [p["score"] for p in points]
    ax.plot(xs, ys, color="#534AB7", linewidth=2.2, marker="o", markersize=6)
    for x, y in zip(xs, ys):
        ax.annotate(str(y), (x, y), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=9)
    ax.set_ylim(0, 100)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.grid(axis="y", color="#E7EAEE")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(labelsize=8)
    ax.set_title("Overall score at each check", fontsize=10, loc="left")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return ""


def visuals(out, history, current):
    """What the report's visuals show, as data and as plain-text fallbacks."""
    points = [{"date": str(h.get("Date") or "")[:10], "score": h.get("Overall"), "grade": h.get("Grade")}
              for h in history if isinstance(h.get("Overall"), (int, float))]
    pct = current.get("work_done") or 0
    blocks = round(pct / 5)
    tiles = [{"area": a["area"], "then": a.get("grade_at_baseline") or "", "now": a.get("grade_now") or ""}
             for a in out["areas"]]
    return {
        "tiles": tiles,
        "work_done_bar": "\u2588" * blocks + "\u2591" * (20 - blocks) + f"  {pct}%",
        "trend": points,
        "trend_text": " \u2192 ".join(f"{p['score']} ({p['grade']})" for p in points),
        "trend_alt": ("Line chart of the overall score at each check: "
                      + ", ".join(f"{p['score']} on {p['date']}" for p in points) + ".") if points else "",
    }


# The WP Audit Skill banner (docs/brand/banner-strip.png, 1280 by 320, 64 colours), for the top of the report (#207).
BANNER_PNG = (
    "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"
    "IMvP/wcbb11QebM9SQAAAABJRU5ErkJggg=="
)
BANNER_ALT = "WP Audit Skill"


def unchecked_copies(path, wb):
    """Other audits of the same site beside this file that merge_ticks.py hasn't checked since they were
    last saved (#204): staff may have ticked fixes in a copy they were sent."""
    from find_audits import describe, expand, site_key
    from find_audits import read_record, saved_time
    me = describe(path)
    record = read_record(wb)
    files, _ = expand([os.path.dirname(os.path.abspath(path))])
    out = []
    for p in files:
        if os.path.abspath(p) == os.path.abspath(path):
            continue
        info = describe(p)
        if not info["date"] or site_key(info) != site_key(me):
            continue
        name, saved = os.path.basename(p), saved_time(p)
        if not record.get(name) or (saved and saved > record[name]):
            out.append(name)
    return out


def tab_rows_owner(wb):
    """Open rows with an owner: (owner, tab, item)."""
    return [(str(r.get("Owner")).strip(), t, r.get("Item")) for t in TABS if t in wb.sheetnames for r in rows(wb[t])
            if r.get("Owner") and r.get("Done") != DONE and r.get("Priority") != "Info"]


def who_does_what(wb, steps, fixed, open_rows, since):
    """The "Who does what" section (#202): roles, what each person did and has open, services nobody holds."""
    people, services = read_people(wb)
    people = [p for p in people if p.get("name")]
    if not people:
        return {"empty": True}
    held = {r for p in people for r in p["roles"]}
    soon = (date.today() + timedelta(days=60)).isoformat()
    names = {p["name"].lower() for p in people}
    owners = sorted({p["name"] for p in people} | {o for o, _, _ in open_rows} |
                    {str(s.get("Owner")).strip() for s in steps if s.get("Owner")})
    by = []
    for o in owners:
        done = [s.get("What to do") for s in steps if str(s.get("Owner") or "").strip() == o and s.get("Done") == DONE
                and (not since or day(s.get("Date fixed")) >= since)]
        by.append({"name": o, "steps_done": done, "rows_fixed": sum(1 for f in fixed if f.get("owner") == o),
                   "steps_open": [s.get("What to do") for s in steps if str(s.get("Owner") or "").strip() == o and s.get("Done") != DONE],
                   "rows_open": sum(1 for x, _, _ in open_rows if x == o)})
    return {"empty": False,
            "people": [{"name": p["name"], "roles": p["roles"], "confirmed": p.get("confirmed", "")} for p in people],
            "roles_nobody_holds": [r for r in NEEDED_ROLES if r not in held],
            "by_person": by,
            "services": [{"service": v["service"], "provider": v["provider"], "holder": v["holder"], "renews": v["renews"]}
                         for v in services],
            "services_nobody_holds": [v["service"] + (f" ({v['provider']})" if v["provider"] else "") for v in services
                                      if not v["holder"] or v["holder"].lower() not in names],
            "renewing_in_60_days": [{"service": v["service"], "provider": v["provider"], "renews": v["renews"]} for v in services
                                    if re.match(r"\d{4}-\d{2}-\d{2}", v["renews"] or "") and v["renews"] <= soon]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("workbook")
    ap.add_argument("--out", required=True)
    ap.add_argument("--since", default="")
    ap.add_argument("--chart", default="", help="also draw the score over time as a PNG here (needs matplotlib)")
    ap.add_argument("--banner", default="", help="also write the WP Audit Skill banner as a PNG here, for the top of the report")
    a = ap.parse_args()
    wb = load_workbook(a.workbook)
    if older_layout(wb):
        sys.exit("This spreadsheet uses an older layout, so it can't be scored. Convert it first: see "
                 "'Older spreadsheets' in references/spreadsheets.md.")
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
                                                 "item": r.get("Item"), "done": r.get("Done") == DONE,
                                                 "first_found": day(r.get("First found"))})
            if r.get("Priority") == "Info":
                continue
            if r.get("Done") == DONE:
                when = day(r.get("Date fixed"))
                fixed.append({"area": tab, "priority": r.get("Priority"), "item": r.get("Item"), "owner": r.get("Owner") or "",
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

    # Problems that appeared during the period (#139): first found after the first check, or since --since.
    first_check = min((h["Date"] for h in history if h.get("Date")), default="")
    start = a.since or first_check
    appeared = [(t, r) for t, rs in tab_rows.items() for r in rs if r["priority"] != "Info" and r["first_found"]
                and r["first_found"] != first_check and r["first_found"] >= start]
    new_since = {"count": len(appeared), "high": sum(1 for _, r in appeared if r["priority"] == "High"),
                 "still_open": sum(1 for _, r in appeared if not r["done"]),
                 "by_area": dict(Counter(t for t, _ in appeared))} if first_check else None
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
        # How much to read into the score: say this beside it in the report, in plain words.
        "limited": limited(status),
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
        # New problems found during the period, e.g. a new admin account: say so, not only what was fixed.
        "new_in_period": new_since,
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
    out["older_copies_not_checked"] = unchecked_copies(a.workbook, wb)
    if a.banner:
        with open(a.banner, "wb") as f:
            f.write(base64.b64decode("".join(BANNER_PNG)))
        out["banner"] = {"file": a.banner, "alt": BANNER_ALT}
    out["who_does_what"] = who_does_what(wb, steps, fixed, tab_rows_owner(wb), a.since)
    out["accessibility"] = accessibility_section(wb)
    out["visuals"] = visuals(out, history, current)
    if a.chart:
        if len(out["visuals"]["trend"]) >= 2:
            why = trend_chart(out["visuals"]["trend"], a.chart)
            out["visuals"]["chart"] = "" if why else a.chart
            print(f"chart: {why or 'saved ' + a.chart}")
        else:
            out["visuals"]["chart"] = ""
            print("chart: needs two checks scored with the current rules; use trend_text instead")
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
    if new_since:
        print(f"new in period: {new_since['count']} ({new_since['high']} high, {new_since['still_open']} still open) "
              f"{new_since['by_area']}")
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
    if out["older_copies_not_checked"]:
        print("WARNING: older copies of this audit haven't been checked for ticks: "
              + ", ".join(out["older_copies_not_checked"]) + ". Run find_audits.py ticks check first, merge what the "
              "owner approves, then run this report on the merged file.")


if __name__ == "__main__":
    main()
