#!/usr/bin/env python3
# Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting
# SPDX-License-Identifier: MIT
"""Build the audit spreadsheet from a findings file, or a blank copy of it.

Usage:
  python3 -I build_workbook.py findings.json "<Site> site cleanup audit YYYY-MM-DD.xlsx"
  python3 -I build_workbook.py findings.json NEW.xlsx --keep-history EARLIER.xlsx   Start fresh, keeping the score trend
  python3 -I build_workbook.py findings.json SAME.xlsx --keep-ticks SAME.xlsx   rebuild today's file, keeping its ticks
  python3 -I build_workbook.py --verify findings.json AUDIT.xlsx   check a file before delivering it
  python3 -I build_workbook.py --suggest-steps findings.json SUGGESTED.json   propose missing High steps and the order
  python3 -I build_workbook.py --tidy-recalculated RECALCULATED.xlsx   fix chart IDs after LibreOffice recalculates
  python3 -I build_workbook.py --blank audit-template.xlsx

Needs openpyxl. Stops with a list of problems if the findings are malformed.
Scoring rules are in wp_audit_common.py; the Scorecard formulas follow the same rules.
"""
import csv
import json
import os
import re
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wp_audit_common import (AREA_WEIGHT, CAPS, IMPORTANCE, OVERALL, POINTS, TABS, URGENT_AREAS,  # noqa: E402
                     VERSION, archive_counts, archive_weight, clean_kind, limited, summarize)
from wp_audit_common import KEEP_TABS, redact  # noqa: E402
import wp_audit_common as wcag  # noqa: E402
import wp_audit_common  # noqa: E402,F401  (also finds the openpyxl shipped with the skill)

from openpyxl import Workbook, load_workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.chart.layout import Layout, ManualLayout
from openpyxl.chart.text import RichText
from openpyxl.chart.title import title_maker
from openpyxl.drawing.text import CharacterProperties, Paragraph, ParagraphProperties
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.workbook.properties import CalcProperties
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.hyperlink import Hyperlink

COLUMNS = [("Done", 7), ("Priority", 10), ("Item", 34), ("Link", 40), ("Problem", 42),
           ("Suggested fix", 42), ("Evidence", 42), ("Owner", 16), ("Date fixed", 13),
           ("First found", 13), ("Kind", 26)]
PAGE_SCORES = [("Page", 34), ("Link", 44), ("Score", 8), ("Date checked", 13), ("Main issues", 60)]
PAGE_SCORES_TAB = "Page scores"
CRITERIA_TAB = "Accessibility criteria"
HAND_TAB = "Hand checks"
CRITERIA_COLS = [("Criterion", 11), ("Name", 44), ("Level", 8), ("Result", 18), ("Open problems", 10),
                 ("How it was checked", 70)]
HELPERS = ["Counted", "Weight"]  # hidden formula columns L and M on each detail tab
ARCHIVE = [("Original tab", 18), ("Priority", 10), ("Item", 34), ("Link", 40), ("Problem", 42),
           ("Evidence", 42), ("Owner", 16), ("First found", 13), ("Date fixed", 13),
           ("Archived", 13), ("How it was resolved", 30), ("Kind", 26)]
DETAIL_ROWS = 5000
SUMMARY = [("Done", 7), ("Step", 7), ("Priority", 10), ("What to do", 48), ("Why", 52),
           ("Details tab", 20), ("Owner", 16), ("Date fixed", 13), ("Notes", 40)]
COVERAGE = [("Check", 34), ("Status", 18), ("How it was checked, or why not", 80)]
PRIORITIES = ["High", "Medium", "Low", "Info"]
STEP_PRIORITIES = ["High", "Medium", "Low"]
STATUSES = ["Checked", "Partly checked", "Not checked", "Not applicable", "Handled by host"]
OPEN, DONE = "\u2610", "\u2611"
HEADER = 4
CREDIT = f"Made with WP Audit Skill v{VERSION} by Marc D. Anderson, Sympraxis Consulting (sympraxisconsulting.com)."
FONT = "Calibri"
LINE = Border(bottom=Side(style="thin", color="D9DEE3"))


def clean(value):
    value = "" if value is None else str(value)
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", value)[:32000]


def put(ws, row, col, value, **font):
    c = ws.cell(row, col)
    c.value = value if isinstance(value, (int, float)) else clean(value)
    if isinstance(c.value, str) and c.value.startswith("="):
        c.data_type = "s"  # site text must never run as a formula
    c.font = Font(name=FONT, size=11, **font)
    c.alignment = Alignment(wrap_text=True, vertical="top")
    return c


def link_to_tab(cell, tab):
    """A link inside the workbook. Written as "#'Tab name'!A1" it would be stored as an outside address."""
    cell.hyperlink = Hyperlink(ref=cell.coordinate, location=f"'{tab}'!A1")


def lines_needed(text, width):
    """Wrapped lines for text in a column this wide (Excel width units, about 1.1 characters each at 11 pt)."""
    per = max(1, int(width * 1.1))
    return sum(max(1, -(-len(part) // per)) for part in str(text).split("\n"))


def fit_row(ws, r, cells):
    """Set a row's height for its longest wrapped cell. Excel for the web, and Copilot's recalculation,
    don't grow rows to fit wrapped text, so second lines were cut off on the detail tabs (#170)."""
    n = max((lines_needed(v, w) for v, w in cells if v not in (None, "")), default=1)
    if n > 1:
        ws.row_dimensions[r].height = min(15 * n + 3, 409)  # 409 points is Excel's limit


def sheet(wb, title, columns, rows, heading, note, spare):
    ws = wb.create_sheet(title)
    put(ws, 1, 1, heading, bold=True).font = Font(name=FONT, size=15, bold=True)
    put(ws, 2, 1, note, color="5A6570")
    for r in (1, 2):
        ws.cell(r, 1).alignment = Alignment(wrap_text=False)
    for i, (name, width) in enumerate(columns, 1):
        c = put(ws, HEADER, i, name, bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F3A4D")
        c.alignment = Alignment(vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(i)].width = width
    names = [n for n, _ in columns]
    for r, row in enumerate(rows, HEADER + 1):
        for i, name in enumerate(names, 1):
            c = put(ws, r, i, row.get(name, ""))
            c.border = LINE
            if name == "Link" and re.match(r"https?://\S+$", c.value or "") and len(c.value) < 2000:
                c.hyperlink = c.value
                c.font = Font(name=FONT, size=11, color="0B5CAD", underline="single")
        fit_row(ws, r, [(row.get(n, ""), w) for n, w in columns])
    last = HEADER + max(len(rows), 1) + spare
    end = get_column_letter(len(columns))
    ws.freeze_panes = ws.cell(HEADER + 1, 1)
    ws.auto_filter.ref = f"A{HEADER}:{end}{HEADER + max(len(rows), 1)}"
    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = f"{HEADER}:{HEADER}"
    body = f"A{HEADER + 1}:{end}{last}"

    def choices(name, values):
        if name in names:
            col = get_column_letter(names.index(name) + 1)
            dv = DataValidation(type="list", formula1='"' + ",".join(values) + '"', allow_blank=True)
            ws.add_data_validation(dv)
            dv.add(f"{col}{HEADER + 1}:{col}{last}")
            return col

    if choices("Done", [OPEN, DONE]):
        for r in range(HEADER + 1, HEADER + 1 + len(rows)):
            ws.cell(r, 1).alignment = Alignment(horizontal="center", vertical="top")
            ws.cell(r, 1).font = Font(name=FONT, size=14)
        ws.conditional_formatting.add(body, FormulaRule(
            formula=[f'$A{HEADER + 1}="{DONE}"'], font=Font(color="5A6570", strike=True)))
    col = choices("Priority", PRIORITIES if "Kind" in names else STEP_PRIORITIES)
    if col:
        for level, color in zip(PRIORITIES, ("F8D2CC", "FCE9BF", "E3EDF3", "F1F3F5")):
            ws.conditional_formatting.add(f"{col}{HEADER + 1}:{col}{last}", FormulaRule(
                formula=[f'${col}{HEADER + 1}="{level}"'], fill=cf_fill(color)))
    choices("Status", STATUSES)
    for name in ("Date fixed", "First found", "Archived"):
        if name in names:
            col = get_column_letter(names.index(name) + 1)
            for r in range(HEADER + 1, last + 1):
                ws[f"{col}{r}"].number_format = "yyyy-mm-dd"
    return ws


def helpers(ws, last, extra=None):
    """Hidden columns that let the Scorecard count kinds of problem and work done as ticks change.

    extra: {row number: archived rows of that row's kind}, so a kind's weight is shared with its
    archived rows and archiving fixed rows doesn't change Work done."""
    tick = DONE
    for i, name in enumerate(HELPERS, len(COLUMNS) + 1):
        c = put(ws, HEADER, i, name, bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F3A4D")
        ws.column_dimensions[get_column_letter(i)].hidden = True
    scored = 'OR($B{n}="High",$B{n}="Medium",$B{n}="Low")'
    imp = f'IF($B{{n}}="High",{IMPORTANCE["High"]},IF($B{{n}}="Medium",{IMPORTANCE["Medium"]},{IMPORTANCE["Low"]}))'
    first = HEADER + 1
    for n in range(first, last + 1):
        ok = scored.format(n=n)
        ws.cell(n, 12).value = (f'=IF(AND($A{n}<>"{tick}",$C{n}<>"",{ok}),IF($K{n}="",1,'
                                f'IF(COUNTIFS($K${first}:$K{n},$K{n},$B${first}:$B{n},$B{n},'
                                f'$A${first}:$A{n},"<>{tick}")=1,1,0)),0)')
        more = (extra or {}).get(n, 0)
        ws.cell(n, 13).value = (f'=IF(AND($C{n}<>"",{ok}),{imp.format(n=n)}/(IF($K{n}="",1,'
                                f'COUNTIFS($K${first}:$K${last},$K{n},$B${first}:$B${last},$B{n})){"+" + str(more) if more else ""}),0)')


# The WP Audit Skill square logo (navy, docs/brand/logo-square-navy.svg), 192 pixels, shown at LOGO_PX beside the Scorecard title.
LOGO_PNG = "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"
LOGO_PX = 60
BAND = "13233D"  # the logo's navy
LOGO_INDENT = 7  # indent levels that move the title and date line clear of the logo


def add_logo(ws):
    """Put the mark at the top left of the Scorecard. Needs Pillow; without it the Scorecard is
    built as before, and the caller says so. Returns True when the logo was added."""
    try:
        import base64, io
        from openpyxl.drawing.image import Image as XLImage
        img = XLImage(io.BytesIO(base64.b64decode(LOGO_PNG)))
    except Exception:
        return False
    img.width = img.height = LOGO_PX
    ws.add_image(img, "A1")
    ws.row_dimensions[1].height = 28
    ws.row_dimensions[2].height = 20
    return True


def scorecard(wb, data, site, when, blank):
    ws = wb.create_sheet("Scorecard", 0)
    tabs = data.get("tabs", {})
    status = data.get("area_status", {})
    prev = data.get("previous_scores", {})
    first = FIRST_AREA_ROW
    last_row = first + len(TABS) - 1
    put(ws, 1, 1, f"Scorecard: {site}").font = Font(name=FONT, size=15, bold=True)
    put(ws, 2, 1, f"{when}. " + ("Provisional grades: the starting priorities haven't been reviewed for "
                                "this site. " if data.get("priorities_reviewed") is False else "")
        + "Grades update as you tick items Done.", color="5A6570")
    logo = add_logo(ws)
    for c in (1, 2):
        ws.cell(c, 1).alignment = Alignment(horizontal="left", wrap_text=False, vertical="center", indent=LOGO_INDENT if logo else 0)
    # A navy band behind the title and date line, as wide as the area table (A to I), so the
    # logo sits on its own background.
    for r in (1, 2):
        for col in range(1, 10):
            ws.cell(r, col).fill = PatternFill("solid", fgColor=BAND)
    ws.cell(1, 1).font = Font(name=FONT, size=15, bold=True, color="FFFFFF")
    ws.cell(2, 1).font = Font(name=FONT, size=11, color="C9D3E0")
    rng = lambda col: f"${col}${first}:${col}${last_row}"
    row_of = {t: first + i for i, t in enumerate(TABS)}
    steps = f"Summary!A{HEADER + 1}:A{HEADER + 200}"
    cov = f"'What was checked'!B{HEADER + 1}:B{HEADER + 300}"
    span = f"$A${HEADER + 1}:$A${DETAIL_ROWS}"
    done_w = "+".join(f"SUMIFS('{t}'!$M${HEADER + 1}:$M${DETAIL_ROWS},'{t}'!{span},\"{DONE}\")" for t in TABS)
    all_w = "+".join(f"SUM('{t}'!$M${HEADER + 1}:$M${DETAIL_ROWS})" for t in TABS)
    arch = round(archive_weight(data.get("archive") or [], tabs), 6)
    urgent = "+".join(f'IF(F{row_of[t]}="\u2014",0,C{row_of[t]})' for t in URGENT_AREAS)
    caps = "".join(f"IF({URGENT}>={n},{c}," for n, c in CAPS) + "100" + ")" * len(CAPS)
    grade_of = lambda cell: "".join(f'IF({cell}>={f},"{g}",' for f, g in OVERALL[:-1]) + '"F"' + ")" * (len(OVERALL) - 1)
    head = [
        ("Overall score", f'=IF(SUM({rng("K")})=0,"\u2014",MIN(ROUND(SUMPRODUCT({rng("J")},{rng("K")})/SUM({rng("K")}),0),{caps}))'),
        ("Grade", f'=IF(ISNUMBER({SCORE}),{grade_of(SCORE)},"\u2014")'),
        ("Areas checked", f'=COUNTIF({rng("B")},"Checked")&" fully, "&COUNTIF({rng("B")},"Partly checked")&" partly, "'
                          f'&COUNTIF({rng("B")},"Not checked")&" not checked"&IF(COUNTIF({rng("B")},"Handled by host")>0,", "&COUNTIF({rng("B")},"Handled by host")&" handled by host","")&IF(COUNTIF({cov},"Not checked")>0,'
                          f'"; "&COUNTIF({cov},"Not checked")&IF(COUNTIF({cov},"Not checked")=1," check"," checks")&" not done (see What was checked)","")'),
        ("Open problems", f'=SUM({rng("C")})&" high, "&SUM({rng("D")})&" medium and "&SUM({rng("E")})&" low kinds of problem"'),
        ("Work done", f'=IFERROR(ROUND(100*({done_w}+{arch})/({all_w}+{arch}),0)&"%","\u2014")'),
        ("Urgent problems open", f"={urgent}"),
        ("Summary steps done", f'=COUNTIF({steps},"{DONE}")&" of "&(COUNTIF({steps},"{DONE}")+COUNTIF({steps},"{OPEN}"))'),
        ("Last check", prev.get("_overall_date") and f'{prev["_overall"]} on {prev["_overall_date"]}'
         or ("" if blank else "First check")),
        ("Resolved since last check", "" if blank or "resolved_this_check" not in data else data["resolved_this_check"]),
    ]
    order = [HEAD_ROW + i for i in range(9)]
    for n, (label, value) in zip(order, head):
        put(ws, n, 1, label, bold=True)
        c = ws.cell(n, 2)
        c.value = value
        c.font = Font(name=FONT, size=14 if n < HEAD_ROW + 2 else 11, bold=n < HEAD_ROW + 2)
        c.alignment = Alignment(horizontal="left", vertical="top")
    # Site notes ("Dormant: ...", "Private site: ...") sit beside the score and grade, so they're read with them.
    notes = [str(n).strip() for n in (data.get("site_notes") or []) if str(n).strip()][:3]
    shown = {t: status.get(t) or ("Not checked" if blank or t not in tabs else "Checked") for t in TABS}
    why = "" if blank else limited(shown, bool(data.get("outside_review")))
    if not blank and content_unread(data):  # a handful of live pages can't carry a grade (#220)
        ws[SCORE].value = "\u2014"
        why = (why + "; " if why else "") + "the site's content couldn't be read, so there's no grade"
    if why:  # say how much to read into the score, beside it, before any other note
        notes = [f"Limited: {why}. The score covers only what was checked."] + [n for n in notes if not n.startswith("Limited")][:2]
    if notes:
        c = put(ws, HEAD_ROW, 3, "\n".join(notes), color="8A5A00")
        c.font = Font(name=FONT, size=11, bold=True, color="8A5A00")
        c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.merge_cells(start_row=HEAD_ROW, start_column=3, end_row=HEAD_ROW + 1, end_column=9)
        # Desktop Excel doesn't grow merged rows to fit, so the note was cut off (#160): size the rows here.
        per_line = 80  # characters across columns C to I at 11 pt bold
        lines = sum(max(1, -(-len(n) // per_line)) for n in notes)
        if lines > 2:
            ws.row_dimensions[HEAD_ROW + 1].height = 15 * lines - 19 + 4
    deadline = None if blank else data.get("accessibility_deadline")
    if deadline and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(deadline)):  # (#157)
        y, m, d = (int(x) for x in str(deadline).split("-"))
        res = f"'{CRITERIA_TAB}'!$D${HEADER + 1}:$D${HEADER + len(wcag.CRITERIA)}"
        lvl = f"'{CRITERIA_TAB}'!$C${HEADER + 1}:$C${HEADER + len(wcag.CRITERIA)}"
        # Row 3, above the headline numbers: in row 14 the "Kinds of open problem" caption in C14
        # stopped the sentence overflowing, so only "2028-04-26: 482 d" showed (#170).
        put(ws, DEADLINE_ROW, 1, "Accessibility deadline", bold=True)
        ws.cell(DEADLINE_ROW, 2).value = (
            f'="{deadline}: "&MAX(0,DATE({y},{m},{d})-TODAY())&" days left. {wcag.STANDARD}: "'
            f'&COUNTIFS({res},"Fails",{lvl},"A")&" A and "&COUNTIFS({res},"Fails",{lvl},"AA")&" AA criteria failing, "'
            f'&COUNTIF({res},"Not checked")&" not checked (see {CRITERIA_TAB})."')
        ws.cell(DEADLINE_ROW, 2).font = Font(name=FONT, size=11)
        ws.cell(DEADLINE_ROW, 2).alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
        ws.merge_cells(start_row=DEADLINE_ROW, start_column=2, end_row=DEADLINE_ROW, end_column=9)
        ws.row_dimensions[DEADLINE_ROW].height = 32  # two lines: desktop Excel doesn't grow merged rows
    # URGENT holds the urgent count used by the cap; it sits in the "Urgent problems open" row.
    put(ws, HEAD_ROW + 9, 1, "Capped", bold=True)
    ws.cell(HEAD_ROW + 9, 2).alignment = Alignment(horizontal="left", vertical="top")
    ws.cell(HEAD_ROW + 9, 2).value = (f'=IF(AND(ISNUMBER({SCORE}),{URGENT}>0,ROUND(SUMPRODUCT({rng("J")},{rng("K")})/SUM({rng("K")}),0)>{SCORE}),'
                            f'"Yes: held at "&{SCORE}&" while "&{URGENT}&" urgent security, money or privacy problem"&IF({URGENT}>1,"s","")&" "&IF({URGENT}>1,"are","is")&" open","No")')
    cols = [("Area", 24), ("Status", 15), ("High", 8), ("Medium", 9), ("Low", 8), ("Grade", 8),
            ("Weight", 8), ("Last check", 11), ("Change", 10), ("Points", 6), ("Counts", 6)]
    for i, (name, width) in enumerate(cols, 1):
        c = put(ws, first - 1, i, name, bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F3A4D")
        ws.column_dimensions[get_column_letter(i)].width = width
    for letter, width in SCORECARD_WIDTHS.items():
        ws.column_dimensions[letter].width = width
    for col in ("J", "K", "L", "M", "N"):
        ws.column_dimensions[col].hidden = True
    # L and M feed the progress chart: importance fixed and still open in each area, counted the
    # way Work done counts it (resolved items moved to the Archive count as fixed).
    for i, name in ((12, "Fixed"), (13, "Still open")):
        put(ws, first - 1, i, name, bold=True)
    arch_tab = {}
    for a in data.get("archive") or []:
        arch_tab.setdefault(a.get("tab"), []).append(a)
    put(ws, first - 2, 3, "Kinds of open problem", color="5A6570").alignment = Alignment(wrap_text=False)
    for r, tab in enumerate(TABS, first):
        q = f"'{tab}'!"
        link_to_tab(put(ws, r, 1, tab), tab)
        ws.cell(r, 1).font = Font(name=FONT, size=11, color="0B5CAD", underline="single")
        put(ws, r, 2, status.get(tab) or ("Not checked" if blank or tab not in tabs else "Checked"))
        for i, level in enumerate(("High", "Medium", "Low"), 3):
            ws.cell(r, i).value = (f'=SUMIFS({q}$L${HEADER + 1}:$L${DETAIL_ROWS},'
                                   f'{q}$B${HEADER + 1}:$B${DETAIL_ROWS},"{level}")')
        # Only checked areas get a grade (Not checked, Not applicable and Handled by host don't).
        ws.cell(r, 6).value = (f'=IF(AND(B{r}<>"Checked",B{r}<>"Partly checked"),"\u2014",IF(C{r}>=2,"F",'
                               f'IF(C{r}=1,"D",IF(D{r}>=3,"C",IF(D{r}>=1,"B","A")))))')
        ws.cell(r, 7).value = AREA_WEIGHT.get(tab, 1)
        if tab in prev:
            ws.cell(r, 8).value = prev[tab]
        ws.cell(r, 9).value = (f'=IF(OR(F{r}="\u2014",H{r}=""),"",IF(F{r}=H{r},"same",'
                               f'IF(CODE(F{r})<CODE(H{r}),"better","worse")))')
        ws.cell(r, 10).value = "=" + "".join(f'IF(F{r}="{g}",{p},' for g, p in POINTS.items()) + "0" + ")" * len(POINTS)
        ws.cell(r, 11).value = f'=IF(F{r}="\u2014",0,G{r})'
        done = f"SUMIFS({q}$M${HEADER + 1}:$M${DETAIL_ROWS},{q}{span},\"{DONE}\")"
        graded = f'OR(B{r}="Checked",B{r}="Partly checked")'  # no bar for areas that aren't graded
        ws.cell(r, 12).value = f"=IF({graded},{done}+{round(archive_weight(arch_tab.get(tab, []), {tab: tabs.get(tab, [])}), 6)},0)"
        ws.cell(r, 13).value = f"=IF({graded},SUM({q}$M${HEADER + 1}:$M${DETAIL_ROWS})-{done},0)"
        # N: the chart's label for the area, saying why an area has no bar.
        ws.cell(r, 14).value = (f'=A{r}&IF(B{r}="Not checked"," (not checked)",IF(B{r}="Not applicable",'
                                f'" (not applicable)",IF(B{r}="Handled by host"," (handled by host)",'
                                f'IF(L{r}+M{r}=0," (nothing to fix)",""))))')
        for i in range(1, 12):
            c = ws.cell(r, i)
            c.border = LINE
            if i > 2:
                c.font = Font(name=FONT, size=11, bold=i == 6)
                c.alignment = Alignment(horizontal="center", vertical="top")
    dv = DataValidation(type="list", formula1='"' + ",".join(STATUSES) + '"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"B{first}:B{last_row}")
    for target, cell in ((f"F{first}:F{last_row}", f"F{first}"), (GRADE, GRADE)):
        for letters, color in ((("A", "B"), "D5EDDA"), (("C",), "FCE9BF"), (("D", "F"), "F8D2CC")):
            cond = "OR(" + ",".join(f'{cell}="{x}"' for x in letters) + ")"
            ws.conditional_formatting.add(target, FormulaRule(formula=[cond], fill=cf_fill(color)))
    ws.conditional_formatting.add(f"I{first}:I{last_row}", FormulaRule(formula=[f'I{first}="worse"'], font=Font(color="B42318")))
    ws.conditional_formatting.add(f"I{first}:I{last_row}", FormulaRule(formula=[f'I{first}="better"'], font=Font(color="1E7B34")))
    note = ("How grades work. Each area is graded by its worst open problems, counting each kind of problem once "
            "however many pages it affects: F for two or more kinds of high-priority problem, D for one, C for three "
            "or more kinds of medium problem, B for one or two, A for only low ones. Info rows never count. "
            "The overall score averages the area grades (A 95, B 85, C 72, D 55, F 35) using the Weight column, "
            "leaving out areas not checked. While urgent security, money or privacy problems are open, it is held at "
            "69 (C) for one or two and 54 (D) for three or more. Overall grade: A 90+, B 78+, C 63+, D 45+, F below. "
            "Work done counts each kind of problem by importance (high 15, medium 5, low 1) and the share of it that "
            "is fixed. A grade covers only what was checked: see Areas checked and the What was checked tab.")
    # Under the table: the two charts (see glance_charts), then this note, the Lighthouse line and the credit.
    nr = last_row + 2 + CHART_ROWS
    put(ws, nr, 1, note, color="5A6570")
    ws.merge_cells(start_row=nr, start_column=1, end_row=nr, end_column=9)
    ws.row_dimensions[nr].height = 125
    lines = [] if blank else glance_lines(data)
    if lines:  # Site at a glance (#169, #190): how big the site is, so readers can weigh the rows
        put(ws, nr + 1, 1, "Site at a glance", bold=True)
        for i, (label, text) in enumerate(lines, nr + 2):
            put(ws, i, 1, label, color="5A6570")
            put(ws, i, 2, text).alignment = Alignment(wrap_text=False)
        nr += len(lines) + 2
    if data.get("lighthouse"):
        col = f"'{PAGE_SCORES_TAB}'!$C${HEADER + 1}:$C${HEADER + len(data['lighthouse'])}"
        c = put(ws, nr + 1, 1, None, color="5A6570")
        c.value = (f'="Lighthouse accessibility for live pages: median "&MEDIAN({col})&", lowest "&MIN({col})'
                   f'&" ("&COUNT({col})&" pages, see Page scores). Lighthouse scores each page with automated '
                   f'checks; the Accessibility grade counts open problems, so the two can differ."')
        link_to_tab(c, PAGE_SCORES_TAB)
        ws.merge_cells(start_row=nr + 1, start_column=1, end_row=nr + 1, end_column=9)
        ws.row_dimensions[nr + 1].height = 32
    put(ws, nr + 3, 1, CREDIT, color="5A6570", italic=True).alignment = Alignment(wrap_text=False)
    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation = "landscape"
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    wb.active = 0
    return ws


# Scorecard layout: title (rows 1-2), headline numbers (from HEAD_ROW; Work done carries a bar),
# the area table (from FIRST_AREA_ROW), the note and credit, then two charts. Other scripts find
# cells by their labels where they can; these positions are kept stable for older spreadsheets.
def cf_fill(color):
    """A conditional-format fill that Excel shows as well as LibreOffice."""
    argb = "FF" + color[-6:]  # opaque: openpyxl would otherwise write a 00 (transparent) alpha
    return PatternFill(start_color=argb, end_color=argb, fill_type="solid")


HEAD_ROW = 4
FIRST_AREA_ROW = HEAD_ROW + 12
DEADLINE_ROW = HEAD_ROW - 1  # the blank row under the date line; readers find it by its label
SCORE, GRADE, WORK, URGENT = (f"B{HEAD_ROW + i}" for i in (0, 1, 4, 5))
CHART_ROWS = 20  # rows the charts take under the area table (9.5 cm at the default row height)
SCORECARD_WIDTHS = {"A": 24, "B": 16, "C": 9, "D": 9, "E": 9, "F": 9, "G": 9, "H": 11, "I": 11}


def glance(wb, history_rows=0, scored=0):
    """Visuals on the Scorecard: a work-done bar beside the Work done figure, and two charts
    under the area table. They read the Scorecard's own formulas and the History tab, so the bar
    and the progress chart update as items are ticked, and the trend at each re-check."""
    ws = wb["Scorecard"]
    r = int(WORK[1:])
    # 20 blocks, one per 5%. Plain text, so it looks the same in every app and preview.
    pct = f'IFERROR(VALUE(LEFT({WORK},FIND("%",{WORK})-1)),0)'
    bar = ws.cell(r, 3)
    bar.value = (f'=REPT("\u2588",ROUND({pct}/5,0))&REPT("\u2591",20-ROUND({pct}/5,0))'
                 '&"  weighted by importance"')
    bar.font = Font(name=FONT, size=12, color="137A5A")
    bar.alignment = Alignment(horizontal="left", vertical="center", wrap_text=False)
    ws.merge_cells(start_row=r, start_column=3, end_row=r, end_column=9)
    glance_charts(wb, history_rows, scored)


def glance_charts(wb, history_rows=None, scored=None):
    """The two charts under the Scorecard's area table. openpyxl drops charts when it opens a
    workbook, so scripts that open and save a finished spreadsheet (record_fixes.py) call this
    again. With no counts given, they are read from the History tab."""
    ws = wb["Scorecard"]
    first, last = FIRST_AREA_ROW, FIRST_AREA_ROW + len(TABS) - 1
    at = last + 3  # just under the area table
    if history_rows is None and "History" in wb.sheetnames:
        vals = [r[1] for r in wb["History"].iter_rows(min_row=HEADER + 1, values_only=True) if r and r[0]]
        history_rows, scored = len(vals), sum(1 for v in vals if isinstance(v, (int, float)))
    ws._charts = []
    if not ws._images and ws.cell(1, 1).alignment.indent:  # opening the file dropped the logo too
        add_logo(ws)
    # Progress by area: the share of each area's problems fixed and still open, weighted by
    # importance like Work done. The data sits in hidden columns L and M.
    pc = BarChart()
    pc.type, pc.grouping, pc.overlap = "bar", "percentStacked", 100
    pc.title = title_maker("Fixed and still open, by area")
    pc.title.overlay = False  # Excel otherwise draws the title over the plot
    pc.add_data(Reference(ws, min_col=12, max_col=13, min_row=first - 1, max_row=last), titles_from_data=True)
    pc.set_categories(Reference(ws, min_col=14, min_row=first, max_row=last))  # names, with "nothing to fix"
    for s_, color in zip(pc.series, ("1D9E75", "D9DEE3")):
        s_.graphicalProperties.solidFill = color
        s_.graphicalProperties.line.solidFill = color
    pc.visible_cells_only = False  # the data columns are hidden
    pc.y_axis.majorGridlines = None
    pc.y_axis.number_format = "0%"
    pc.y_axis.majorUnit = 0.25
    pc.x_axis.scaling.orientation = "maxMin"  # areas in the same order as the table
    pc.y_axis.crosses = "max"  # keep the percentages at the bottom with the areas reversed
    pc.x_axis.delete = pc.y_axis.delete = False
    pc.x_axis.tickLblSkip = 1  # name every area
    small = CharacterProperties(sz=800)
    pc.x_axis.txPr = RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=small), endParaRPr=small)])
    pc.gapWidth = 50
    pc.legend.position = "b"
    pc.legend.overlay = False
    # Excel puts the % axis on top when the areas are listed top-down, over the title; move it to the
    # bottom, and fix the plot area so the title, labels and legend each have their own space.
    pc.y_axis.crosses = "max"
    pc.layout = Layout(manualLayout=ManualLayout(layoutTarget="inner", xMode="edge", yMode="edge",
                                                           x=0.43, y=0.16, w=0.52, h=0.6))  # room for the area labels on one line
    pc.legend.overlay = False
    pc.width, pc.height = 10.4, 9.5  # with the trend chart beside it, as wide as the table
    ws.add_chart(pc, f"A{at}")
    # Score over time, from the History tab; it needs two checks to show a trend.
    if (scored or 0) >= 2 and "History" in wb.sheetnames:
        h = wb["History"]
        lc = LineChart()
        lc.title = title_maker("Score at each check")
        lc.title.overlay = False
        lc.add_data(Reference(h, min_col=2, min_row=HEADER, max_row=HEADER + history_rows), titles_from_data=True)
        lc.set_categories(Reference(h, min_col=1, min_row=HEADER + 1, max_row=HEADER + history_rows))
        s = lc.series[0]
        s.graphicalProperties.line.solidFill = "534AB7"
        s.graphicalProperties.line.width = 28000
        s.marker.symbol, s.marker.size = "circle", 7
        s.marker.graphicalProperties.solidFill = "534AB7"
        lc.y_axis.scaling.min, lc.y_axis.scaling.max = 0, 100
        lc.y_axis.majorUnit = 25
        lc.x_axis.delete = lc.y_axis.delete = False
        lc.legend = None
        lc.layout = Layout(manualLayout=ManualLayout(layoutTarget="inner", xMode="edge", yMode="edge",
                                                               x=0.12, y=0.16, w=0.83, h=0.68))
        lc.width, lc.height = 9.2, 9.5
        ws.add_chart(lc, f"E{at}")
    elif not ws.cell(at, 5).value:
        put(ws, at, 5, "The score-over-time chart appears after the second check.",
            color="5A6570", italic=True).alignment = Alignment(wrap_text=False)


HISTORY_COLS = [("Date", 12, "date"), ("Overall", 9, "overall"), ("Grade", 8, "grade"),
                ("Urgent open", 11, "urgent"), ("Work done %", 11, "work_done"), ("Resolved", 10, "resolved"),
                ("Note", 16, "note"), ("Skill version", 12, "version")]


def content_unread(data):
    """An outside review that couldn't read the site's content lists: too little to grade (#220)."""
    if data.get("content_checked") is False:
        return True
    size = data.get("site_size") or {}
    return bool(data.get("outside_review")) and "pages" in size and not (size.get("pages") or size.get("posts"))


def history_row(data, when):
    """Scores at the time of this check, from the rows being written."""
    tabs = {t: data.get("tabs", {}).get(t, []) for t in data.get("tabs", {})}
    s = summarize(tabs, data.get("area_status", {}), data.get("archive") or [])
    unread = content_unread(data)
    row = {"date": when, "overall": None if unread else s["score"], "grade": "Not graded" if unread else s["grade"], "urgent": s["urgent"],
           "work_done": s["work_done"], "resolved": data.get("resolved_this_check", ""), "version": VERSION}
    row.update(s["grades"])
    return row


def wcag_evidence(r):
    """An Accessibility row's Evidence, starting with the WCAG criteria it fails (#151)."""
    ev = str(r.get("evidence") or "")
    if ev.startswith("WCAG:"):
        return ev
    tag = wcag.label(wcag.criteria_for(r.get("kind") or r.get("item") or "", r.get("problem") or "", r.get("wcag")))
    return f"{tag} {ev}".strip() if tag else ev


def criteria_checked(data):
    """{criterion: (fully checked?, how)} from what the run says it checked (#152). Fully only when it says so."""
    out = {}

    def note(cid, how, full=False):
        was_full, hows = out.get(cid, (False, []))
        out[cid] = (was_full or full, hows + [how] if how and how not in hows else hows)
    for cid in (data.get("facts") or {}).get("wcag_partly_checked_from_export") or []:
        note(cid, "Content in the export (not the theme or live pages)")
    pages = data.get("lighthouse") or []
    if pages:
        for cid in wcag.LIGHTHOUSE_PARTLY:
            note(cid, f"Lighthouse automated checks on {len(pages)} page{'s' if len(pages) != 1 else ''}")
    hand = data.get("hand_checks") or []
    for name, _, ids in wcag.HAND_CHECKS:
        done = [h for h in hand if (h.get("checks") or {}).get(name) in ("Pass", "Fail")]
        for cid in ids if done else []:
            note(cid, f"By hand on {len(done)} page{'s' if len(done) != 1 else ''} ({name.lower()})")
    for c in data.get("wcag_checked") or []:
        if isinstance(c, dict) and c.get("id") in wcag.NAMES:
            note(c["id"], c.get("how", ""), bool(c.get("full")))
    return out


def criteria_sheet(wb, data, blank):
    """One row per WCAG criterion: Fails (open rows say so), Partly checked, No failures found or Not checked."""
    checked = {} if blank else criteria_checked(data)
    acc = f"'Accessibility'!$G${HEADER + 1}:$G${DETAIL_ROWS}"
    done = f"'Accessibility'!$A${HEADER + 1}:$A${DETAIL_ROWS}"
    rows = []
    for cid, name, level in wcag.CRITERIA + wcag.BEYOND:
        full, hows = checked.get(cid, (False, []))
        static = "No failures found" if full else ("Partly checked" if hows else "Not checked")
        rows.append({"Criterion": cid, "Name": name, "Level": level + (" (beyond 2.1)" if (cid, name, level) in wcag.BEYOND else ""),
                     "Result": static, "How it was checked": "; ".join(hows) or ("" if blank else "Not checked")})
    ws = sheet(wb, CRITERIA_TAB, CRITERIA_COLS, rows, f"Accessibility criteria ({wcag.STANDARD})", "", 0)
    first, last = HEADER + 1, HEADER + len(rows)
    res, lvl = f"$D${first}:$D${last}", f"$C${first}:$C${last}"
    for r, row in enumerate(rows, first):
        ws.cell(r, 5).value = f'=COUNTIFS({acc},"* "&A{r}&" *",{done},"{OPEN}")'
        ws.cell(r, 4).value = f'=IF(E{r}>0,"Fails","{row["Result"]}")'
        ws.cell(r, 5).alignment = Alignment(horizontal="center", vertical="top")
    # Count the 2.1 criteria only, as the Scorecard does: the later ones listed below them made
    # "Not checked" 49 here against 43 there (#170).
    last21 = first + len(wcag.CRITERIA) - 1
    res21 = f"$D${first}:$D${last21}"
    extra = len(rows) - len(wcag.CRITERIA)
    later = (f' Below them, {extra} later criteria (WCAG 2.2) are listed but not counted.' if extra > 0 else "")
    ws["A2"] = (f'="{wcag.STANDARD}, {len(wcag.CRITERIA)} criteria. Fails: "&COUNTIFS({res},"Fails",{lvl},"A")'
                f'&" at level A and "&COUNTIFS({res},"Fails",{lvl},"AA")'
                f'&" at AA. Partly checked: "&COUNTIF({res21},"Partly checked")&". Not checked: "&COUNTIF({res21},"Not checked")'
                f'&".{later} Evidence, not a conformance claim: get an expert review, with a screen reader, before a legal deadline."')
    ws["A2"].font = Font(name=FONT, size=11, color="5A6570")
    from openpyxl.formatting.rule import CellIsRule
    for value, fill in (("Fails", "F4C7C3"), ("No failures found", "D9EAD3"), ("Partly checked", "FCE8B2")):
        ws.conditional_formatting.add(f"D{first}:D{last}", CellIsRule(operator="equal", formula=[f'"{value}"'],
                                                                     fill=PatternFill("solid", bgColor=fill)))
    pos = wb.sheetnames.index(HAND_TAB if HAND_TAB in wb.sheetnames else
                              PAGE_SCORES_TAB if PAGE_SCORES_TAB in wb.sheetnames else "Accessibility")
    wb.move_sheet(ws, offset=pos + 1 - wb.sheetnames.index(CRITERIA_TAB))
    return ws


def hand_sheet(wb, pages, when):
    """The fixed hand checks for each sampled live page (#154): Pass, Fail, Not checked or Not applicable."""
    cols = [("Page", 30), ("Link", 40)] + [(n, 13) for n, _, _ in wcag.HAND_CHECKS] + [("Date checked", 13)]
    rows = []
    for h in pages:
        row = {"Page": h.get("page", ""), "Link": h.get("link", ""), "Date checked": h.get("date", when)}
        for n, _, _ in wcag.HAND_CHECKS:
            row[n] = (h.get("checks") or {}).get(n) or "Not checked"
        rows.append(row)
    ws = sheet(wb, HAND_TAB, cols, rows, "Hand checks on live pages",
               "Each sampled page, checked by a person or an assistant with a browser. Focus not hidden and "
               "Target size go beyond WCAG 2.1. Every Fail also has a row on the Accessibility tab.", 10)
    last = HEADER + len(rows) + 10
    dv = DataValidation(type="list", formula1='"' + ",".join(wcag.HAND_RESULTS) + '"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"C{HEADER + 1}:{get_column_letter(2 + len(wcag.HAND_CHECKS))}{last}")
    anchor = PAGE_SCORES_TAB if PAGE_SCORES_TAB in wb.sheetnames else "Accessibility"
    wb.move_sheet(ws, offset=wb.sheetnames.index(anchor) + 1 - wb.sheetnames.index(HAND_TAB))


def history_sheet(wb, rows):
    cols = HISTORY_COLS + [(t, 12, t) for t in TABS]
    ws = wb.create_sheet("History")
    put(ws, 1, 1, "History").font = Font(name=FONT, size=15, bold=True)
    put(ws, 2, 1, "Scores and area grades at each check. Used for progress reports; do not edit.", color="5A6570")
    ws.cell(2, 1).alignment = Alignment(wrap_text=False)
    for i, (name, width, _) in enumerate(cols, 1):
        c = put(ws, HEADER, i, name, bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F3A4D")
        ws.column_dimensions[get_column_letter(i)].width = width
    for r, row in enumerate(rows, HEADER + 1):
        for i, (_, _, k) in enumerate(cols, 1):
            v = row.get(k, "")
            put(ws, r, i, v if v is not None else "").border = LINE
    ws.freeze_panes = ws.cell(HEADER + 1, 2)
    ws.sheet_view.showGridLines = False


def check(data):
    bad = []
    tabs = data.get("tabs", {})
    for tab, rows in tabs.items():
        if tab not in TABS:
            bad.append(f"unknown tab '{tab}' (use one of: {', '.join(TABS)})")
        for n, r in enumerate(rows, 1):
            if r.get("priority") not in PRIORITIES:
                bad.append(f"{tab} row {n}: priority must be High, Medium, Low or Info")
            for key in ("item", "problem", "fix", "evidence"):
                if not str(r.get(key) or "").strip():
                    bad.append(f"{tab} row {n}: '{key}' is empty")
    if data.get("site_notes") is not None and not isinstance(data.get("site_notes"), list):
        bad.append("site_notes must be a list of short lines")
    for n, s in enumerate(data.get("summary", []), 1):
        if s.get("priority") not in STEP_PRIORITIES:
            bad.append(f"summary step {n}: priority must be High, Medium or Low")
        for key in ("action", "why"):
            if not str(s.get(key) or "").strip():
                bad.append(f"summary step {n}: '{key}' is empty")
        known = {clean_kind(r.get("kind") or r.get("item")) for r in tabs.get(s.get("tab"), [])}
        for k in s.get("kinds") or []:
            if clean_kind(k) not in known:
                bad.append(f"summary step {n}: no rows of kind '{k}' on tab '{s.get('tab', '')}'")
        if s.get("tab") and not tabs.get(s["tab"]):
            bad.append(f"summary step {n}: points to '{s['tab']}', which has no rows")
    for n, c in enumerate(data.get("coverage", []), 1):
        if c.get("status") not in STATUSES:
            bad.append(f"coverage row {n}: status must be one of {', '.join(STATUSES)}")
    for tab, st in data.get("area_status", {}).items():
        if tab not in TABS or st not in STATUSES:
            bad.append(f"area_status '{tab}': use a tab name and one of {', '.join(STATUSES)}")
    for n, s in enumerate(data.get("lighthouse") or [], 1):
        if not str(s.get("page") or "").strip():
            bad.append(f"lighthouse row {n}: 'page' is empty")
        if not isinstance(s.get("score"), (int, float)) or not 0 <= s["score"] <= 100:
            bad.append(f"lighthouse row {n}: 'score' must be a number from 0 to 100")
    if not data.get("summary"):
        bad.append("summary is empty: add the numbered steps")
    if not data.get("coverage"):
        bad.append("coverage is empty: say what was and was not checked")
    return bad


def no_emails(data):
    """Replace email addresses everywhere except the User accounts tab. Returns where they were."""
    where = []

    def walk(value, place):
        if isinstance(value, dict):
            return {k: walk(v, place) for k, v in value.items()}
        if isinstance(value, list):
            return [walk(v, place) for v in value]
        new = redact(value)
        if new != value:
            where.append(place)
            if re.match(r"https?://\S+$", value):
                return ""  # a changed address would lead nowhere
        return new

    for part in ("summary", "coverage", "lighthouse"):
        if data.get(part):
            data[part] = walk(data[part], part)
    for tab in data.get("tabs", {}):
        if tab not in KEEP_TABS:
            data["tabs"][tab] = walk(data["tabs"][tab], tab)
    if data.get("archive"):
        data["archive"] = [a if a.get("tab") in KEEP_TABS else walk(a, "Archive") for a in data["archive"]]
    return where


def priority_notes(data):
    """Places where the Summary and the detail tabs disagree about how serious a problem is."""
    out = []
    steps = [s for s in data.get("summary", []) if not s.get("done")]
    for tab, rows in data.get("tabs", {}).items():
        kinds = {}
        for r in rows:
            if r["priority"] in STEP_PRIORITIES and not r.get("done"):
                k = clean_kind(r.get("kind") or r["item"])
                kinds[k] = min(kinds.get(k, 9), STEP_PRIORITIES.index(r["priority"]))
        here = [s for s in steps if s.get("tab") == tab]
        for s in here:
            levels = [kinds[clean_kind(k)] for k in s.get("kinds") or [] if clean_kind(k) in kinds]
            if levels and STEP_PRIORITIES[min(levels)] != s["priority"]:
                out.append(f"Summary step \"{s['action'][:60]}\" is {s['priority']}, but its rows on {tab} are "
                           f"{STEP_PRIORITIES[min(levels)]}")
        high = sorted(k for k, level in kinds.items() if level == 0)
        if high and not any(s["priority"] == "High" for s in here):
            out.append(f"{tab} has High rows ({', '.join(high[:3])}), but no High step in the Summary points to it")
    return out


def order_notes(data):
    """Summary and priority disagreements that must be fixed before delivering (not only warned about)."""
    out = [n for n in priority_notes(data) if "no High step" in n]
    rank = {p: i for i, p in enumerate(STEP_PRIORITIES)}
    # a step marked "first" (keep, retire or redirect a dormant site, #121) may lead whatever its priority
    steps = [s for s in data.get("summary", []) if not s.get("done") and s.get("priority") in rank and not s.get("first")]
    for a, b in zip(steps, steps[1:]):
        if rank[b["priority"]] < rank[a["priority"]]:
            out.append(f"Summary steps aren't in priority order: \"{b['action'][:50]}\" ({b['priority']}) "
                       f"comes after \"{a['action'][:50]}\" ({a['priority']})")
            break
    return out


def tidy_recalculated(path):
    """Give every drawing object a unique, positive ID after LibreOffice recalculates the file.

    LibreOffice writes the first chart's ID as 0, which Excel's file checks reject. Rewrites the file in place
    and returns how many IDs changed. Nothing else in the file is touched.
    """
    import zipfile
    with zipfile.ZipFile(path) as z:
        items = [(i, z.read(i.filename)) for i in z.infolist()]
    changed = 0
    out = []
    for info, raw in items:
        if info.filename.startswith("xl/drawings/") and info.filename.endswith(".xml") and b"cNvPr" in raw:
            text, n = raw.decode("utf-8"), 0

            def renumber(m):
                nonlocal n, changed
                n += 1
                if m.group(2) != str(n):
                    changed += 1
                return f'{m.group(1)}"{n}"'
            raw = re.sub(r'(<(?:\w+:)?cNvPr\b[^>]*?\bid=)"([^"]*)"', renumber, text).encode("utf-8")
        out.append((info, raw))
    if changed:
        tmp = path + ".tmp"
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            for info, raw in out:
                z.writestr(info, raw)
        os.replace(tmp, path)
    return changed


def suggest_steps(data):
    """The Summary with a High step added for each tab whose High rows have none, in priority order.

    Returns (summary, added). Steps already done stay where they are; the rest are put in priority order,
    keeping their order within each priority, with new steps after the existing ones of the same priority.
    Nothing is written to the spreadsheet: review the wording, then build again.
    """
    data = with_people_gaps(data)
    summary = [dict(s) for s in data.get("summary", [])]
    open_steps = [s for s in summary if not s.get("done")]
    added = []
    for tab in TABS:
        kinds = []
        for r in data.get("tabs", {}).get(tab, []):
            k = clean_kind(r.get("kind") or r["item"])
            if r["priority"] == "High" and not r.get("done") and k not in kinds:
                kinds.append(k)
        if kinds and not any(s.get("tab") == tab and s.get("priority") == "High" for s in open_steps):
            n = sum(1 for r in data["tabs"][tab] if r["priority"] == "High" and not r.get("done"))
            # Kinds in older spreadsheets are cut-off item text, so the step names the tab and the count;
            # the assistant rewords it from the rows.
            added.append({"priority": "High", "action": f"Fix the {n} urgent problem(s) on the {tab} tab.",
                          "why": "They are High priority, and no step on this Summary covers them yet.",
                          "tab": tab, "kinds": kinds, "suggested": True})
    rank = {p: i for i, p in enumerate(STEP_PRIORITIES)}
    todo = sorted(open_steps + added, key=lambda s: rank.get(s.get("priority"), len(rank)))  # stable
    out, it = [], iter(todo)
    for s in summary:
        out.append(s if s.get("done") else next(it))
    out.extend(it)
    return out, added


def passed_rows(data):
    """Rows that record a check that passed: those belong in coverage, not on a problem tab."""
    return [f"{t}: \"{(r.get('kind') or r['item'])[:50]}\"" for t, rows in data.get("tabs", {}).items() for r in rows
            if re.match(r"(passed|checks? (that )?passed|no problems?)\b", (r.get("kind") or r.get("problem") or ""), re.I)]


SITE_SIZE = "Site size"
NOT_CONTENT = {"attachment", "nav_menu_item", "revision", "customize_changeset", "oembed_cache", "user_request",
               "custom_css", "feedback", "shop_order", "shop_order_refund", "shop_coupon", "wp_block",
               "wp_template", "wp_template_part", "wp_global_styles", "wp_navigation", "wp_font_family",
               "wp_font_face", "series_grouping"}


def _plural(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def _mb(n):
    return f"{n / 1e9:.1f} GB" if n >= 1e9 else f"{n / 1e6:.0f} MB" if n >= 1e6 else f"{max(1, round(n / 1e3))} KB"


def glance_lines(data):
    """The Site at a glance rows: content, edits, what was checked, storage and where the counts came from."""
    g = dict(data.get("site_at_a_glance") or {})
    size = data.get("site_size") or {}
    for k in ("pages", "posts", "media", "other", "source", "sampled"):
        if size.get(k) not in (None, {}, ""):
            g[k] = size[k]
    if not g:
        return []
    out = []
    parts = [_plural(g[k], w) for k, w in (("pages", "published page"), ("posts", "published post"),
                                            ("media", "media file")) if g.get(k) is not None]
    parts += [_plural(n, w) for w, n in (g.get("other") or {}).items()]
    if parts:
        out.append(("Content", ", ".join(parts)))
    edits = []
    if g.get("oldest_edit") and g.get("newest_edit"):
        edits.append(f"pages and posts last edited from {g['oldest_edit']} to {g['newest_edit']}")
    if g.get("posts_last_12_months") is not None:
        edits.append(_plural(g["posts_last_12_months"], "post") + " published in the last 12 months")
    if edits:
        out.append(("Activity", "; ".join(edits).capitalize()))
    total = (g.get("pages") or 0) + (g.get("posts") or 0)
    if g.get("sampled"):
        out.append(("Live checks", f"{g['sampled']} of {total} pages and posts" if total else _plural(g["sampled"], "page")))
    st = g.get("storage")
    if st:
        out.append(("Storage", f"{_mb(st['bytes'])} in {st['files_with_size']} of {st['files']} files "
                               f"({st.get('note', 'where sizes are recorded')})"))
    if g.get("source"):
        out.append(("Counts from", str(g["source"])))
    return out


def site_size_note(data):
    """One line saying how big the site is, so readers can weigh the rows: from findings' site_size
    (outside reviews, public lists) or from the export's counts."""
    s = data.get("site_size")
    if s:
        parts = [_plural(s[k], w) for k, w in (("pages", "published page"), ("posts", "published post"),
                                                ("media", "media file")) if s.get(k) is not None]
        parts += [_plural(n, w) for w, n in (s.get("other") or {}).items()]
        if not parts:
            return ""
        note = ", ".join(parts) + (f" (from {s['source']})" if s.get("source") else "") + "."
        if s.get("not_counted"):
            note += f" Not counted: {s['not_counted']}."
        if s.get("sampled"):
            note += f" {_plural(s['sampled'], 'page')} sampled for live checks."
        return note
    items = (data.get("facts") or {}).get("items_by_type_and_status") or {}
    if not items:
        return ""
    pub, drafts, other = {}, 0, 0
    for key, n in items.items():
        kind, _, status = key.partition(" / ")
        if kind in NOT_CONTENT or kind.startswith(("wp_", "pps_", "elementor", "acf")):
            continue
        if status == "publish":
            if kind in ("page", "post"):
                pub[kind] = pub.get(kind, 0) + n
            else:
                other += n
        elif status in ("draft", "pending", "future"):
            drafts += n
    parts = [_plural(pub.get("page", 0), "published page"), _plural(pub.get("post", 0), "published post")]
    if other:
        parts.append(_plural(other, "other published item") + " (events, products and the like)")
    media = (data.get("facts") or {}).get("media_files")
    if isinstance(media, int):
        parts.append(_plural(media, "media file"))
    if drafts:
        parts.append(_plural(drafts, "draft"))
    return ", ".join(parts) + " (from the export)."


def verify(data, path):
    """Problems with a finished file: missing tabs, fewer rows than the findings, or changed Done boxes."""
    try:
        wb = load_workbook(path)
    except Exception as e:
        return [f"can't open the file ({type(e).__name__})"]
    data = with_people_gaps(data)
    bad = [f"tab missing: {t}" for t in ["Scorecard", "Summary", *TABS, "What was checked", "History"]
           if t not in wb.sheetnames]
    bad += [f"{n}. Fix the Summary or the priorities in findings.json, then build again" for n in order_notes(data)]
    expected = {t: len(data.get("tabs", {}).get(t, [])) for t in TABS}
    expected["Summary"] = len(data.get("summary", []))
    for tab, n in expected.items():
        if tab in wb.sheetnames:
            col = 4 if tab == "Summary" else 3
            got = sum(1 for r in range(HEADER + 1, wb[tab].max_row + 1) if wb[tab].cell(r, col).value)
            if got != n:
                bad.append(f"{tab}: {got} rows in the file, {n} in the findings")
            if any(wb[tab].cell(r, 1).value not in (OPEN, DONE) for r in range(HEADER + 1, HEADER + 1 + got)):
                bad.append(f"{tab}: the Done boxes were changed, so ticking items won't update the scores")
    if "Scorecard" in wb.sheetnames and wb["Scorecard"][SCORE].value in (None, ""):
        bad.append("the Scorecard has no overall score")
    return bad


OLDER_RECORD = "Older files checked"


def read_older_record(wb):
    """[[file, saved time at last check, checked on]] from the hidden tab find_audits.py ticks keeps."""
    if OLDER_RECORD not in wb.sheetnames:
        return []
    return [[str(v or "") for v in line[:3]] for line in wb[OLDER_RECORD].iter_rows(min_row=2, values_only=True)
            if line and line[0]]


def older_record_sheet(wb, entries):
    ws = wb.create_sheet(OLDER_RECORD)
    ws.append(["File", "Saved time at last check", "Checked on"])
    for e in sorted(entries, key=lambda e: e[0]):
        ws.append(list(e[:3]))
    ws.sheet_state = "hidden"


def new_since_last(data, when):
    """Rows first found at this check, when there was an earlier one: (count, text) for the Scorecard."""
    if not data.get("rechecked") or not (data.get("previous_scores") or {}).get("_overall_date"):
        return 0, ""  # only a re-check (update_workbook.py) knows what is new; a conversion or rebuild doesn't
    found = [(tab, r) for tab in TABS for r in data.get("tabs", {}).get(tab, [])
             if (r.get("new_this_check") or r.get("first_found") == when) and r.get("priority") != "Info"]
    if not found:
        return 0, "New since last check: none"
    by_tab = {}
    for tab, _ in found:
        by_tab[tab] = by_tab.get(tab, 0) + 1
    first = ["User accounts", "Plugins", "Security and server"]
    order = sorted(by_tab, key=lambda t: (t not in first, first.index(t) if t in first else 0, -by_tab[t]))
    high = sum(1 for _, r in found if r.get("priority") == "High")
    return len(found), (f"New since last check: {len(found)}" + (f", {high} high" if high else "") + " ("
                        + ", ".join(f"{by_tab[t]} {t}" for t in order) + ")")


# People and Services (#202): who holds each role, and which outside organizations the site depends on.
PEOPLE_TAB, SERVICES_TAB = "People", "Services"
ROLES = ["Content editor", "Site administrator", "Hosting account holder", "Domain or billing holder",
         "Consultant or volunteer"]
ROLE_LAYERS = {"Content editor": "3", "Site administrator": "3", "Hosting account holder": "4",
               "Domain or billing holder": "5", "Consultant or volunteer": ""}
NEEDED_ROLES = {"Hosting account holder": "High", "Domain or billing holder": "High",
                "Site administrator": "Medium", "Content editor": "Medium"}
PEOPLE = [("Name", 22), ("Roles", 36), ("Layers", 10), ("How to reach", 24), ("Since", 11),
          ("Last confirmed", 13), ("Notes", 44)]
SERVICES = [("Service", 24), ("Provider", 22), ("What it does", 32), ("Account held by", 20), ("Renews", 12),
            ("Cost", 11), ("How it was found", 22), ("Last confirmed", 13), ("Notes", 34)]
PEOPLE_KINDS = ("Nobody named for a role", "Services with no account holder")
CORE_SERVICE = re.compile(r"domain|registr|hosting|\bhost\b|dns", re.I)


def split_roles(v):
    if isinstance(v, (list, tuple)):
        return [str(r).strip() for r in v if str(r).strip()]
    return [r.strip() for r in re.split(r"[,;\n]", str(v or "")) if r.strip()]


def named(people):
    return [p for p in people or [] if str(p.get("name") or "").strip()]


def people_gap_rows(data):
    """Findings for roles nobody holds and services nobody holds the account for. Only once at least one
    person is named: an audit where the question was skipped isn't marked down for it."""
    people = named(data.get("people"))
    if not people:
        return []
    held = {r for p in people for r in split_roles(p.get("roles"))}
    names = {str(p["name"]).strip().lower() for p in people}
    out = []
    for role, pri in NEEDED_ROLES.items():
        if role not in held:
            out.append({"priority": pri, "item": f"Nobody named: {role}", "link": "",
                        "problem": ("If something goes wrong with the " + ("hosting account or server" if "Hosting" in role else
                                    "domain or its billing" if "Domain" in role else "site's settings or content")
                                    + ", it isn't clear who can fix it."),
                        "fix": "Name who holds this on the People tab, or decide who should.",
                        "evidence": "From the People tab.", "kind": PEOPLE_KINDS[0]})
    for sv in data.get("services") or []:
        holder = str(sv.get("holder") or "").strip()
        if holder and holder.lower() in names:
            continue
        out.append({"priority": "High" if CORE_SERVICE.search(str(sv.get("service") or "")) else "Medium",
                    "item": f"No account holder: {sv.get('service')}" + (f" ({sv['provider']})" if sv.get("provider") else ""),
                    "link": "", "problem": ("Nobody named holds this account" + (f" (it says {holder}, who isn't on the People tab)" if holder else "")
                                            + ", so renewals, logins and changes may be missed."),
                    "fix": "Find the account, name who holds it on the Services tab, and keep its login somewhere the organization controls.",
                    "evidence": "From the Services tab." + (f" Renews {sv['renews']}." if sv.get("renews") else ""),
                    "kind": PEOPLE_KINDS[1]})
    return out


def with_people_gaps(data):
    """findings plus the People and Services gap rows, as build and --verify both see them."""
    if not named(data.get("people")):
        return data  # nothing named yet: leave any earlier rows as they are
    want = {r["item"]: r for r in people_gap_rows(data)}
    tabs = {t: list(rs) for t, rs in (data.get("tabs") or {}).items()}
    other = tabs.setdefault("Other checks", [])
    kept = []
    for r in other:  # a gap row already there keeps its ticks, owner and first-found date
        if r.get("kind") in PEOPLE_KINDS:
            if r["item"] in want:
                kept.append({**want.pop(r["item"]), **{k: r[k] for k in ("done", "owner", "first_found", "date_fixed") if r.get(k)}})
            continue
        kept.append(r)
    tabs["Other checks"] = kept + list(want.values())
    return {**data, "tabs": tabs}


def people_sheets(wb, data, when, blank):
    """The People and Services tabs, after Summary, with drop-downs that allow free text."""
    people = data.get("people") or []
    prow = [{"Name": p.get("name", ""), "Roles": ", ".join(split_roles(p.get("roles"))),
             "Layers": ", ".join(sorted({ROLE_LAYERS.get(r, "") for r in split_roles(p.get("roles"))} - {""})),
             "How to reach": p.get("contact", ""), "Since": p.get("since", ""),
             "Last confirmed": p.get("confirmed", ""), "Notes": p.get("notes", "")} for p in people]
    held = {r for p in named(people) for r in split_roles(p.get("roles"))}
    gaps = [r for r in NEEDED_ROLES if r not in held]
    note = ("Who holds each role. Layers: 3 wp-admin or a connection, 4 host account, 5 domain and services. "
            + (f"Nobody named for: {', '.join(gaps)}." if named(people) and gaps else
               "Leave it blank if you like; the grade doesn't depend on it." if not named(people) else "Every role has someone."))
    ws = sheet(wb, PEOPLE_TAB, PEOPLE, prow, "People", "" if blank else note, 30)
    roles_dv = DataValidation(type="list", formula1='"' + ",".join(ROLES) + '"', allow_blank=True, showErrorMessage=False)
    ws.add_data_validation(roles_dv)
    roles_dv.add(f"B{HEADER + 1}:B{HEADER + 60}")
    srow = [{"Service": v.get("service", ""), "Provider": v.get("provider", ""), "What it does": v.get("what", ""),
             "Account held by": v.get("holder", ""), "Renews": v.get("renews", ""), "Cost": v.get("cost", ""),
             "How it was found": v.get("found", ""), "Last confirmed": v.get("confirmed", ""), "Notes": v.get("notes", "")}
            for v in data.get("services") or []]
    ws2 = sheet(wb, SERVICES_TAB, SERVICES, srow, "Services",
                "" if blank else "The outside organizations the site depends on, and whose account each one is.", 30)
    names = f"{PEOPLE_TAB}!$A${HEADER + 1}:$A${HEADER + 60}"
    holder_dv = DataValidation(type="list", formula1=names, allow_blank=True, showErrorMessage=False)
    ws2.add_data_validation(holder_dv)
    holder_dv.add(f"D{HEADER + 1}:D{HEADER + 60}")
    for t in (PEOPLE_TAB, SERVICES_TAB):
        wb.move_sheet(t, offset=wb.sheetnames.index("Summary") + 1 + (t == SERVICES_TAB) - wb.sheetnames.index(t))


def owner_dropdowns(wb):
    """The Owner column on Summary and every detail tab offers the People names; free text still works."""
    names = f"{PEOPLE_TAB}!$A${HEADER + 1}:$A${HEADER + 60}"
    for t in ["Summary", *TABS]:
        if t not in wb.sheetnames:
            continue
        ws = wb[t]
        col = next((i for i, c in enumerate(ws[HEADER], 1) if c.value == "Owner"), None)
        if col:
            dv = DataValidation(type="list", formula1=names, allow_blank=True, showErrorMessage=False)
            ws.add_data_validation(dv)
            letter = get_column_letter(col)
            dv.add(f"{letter}{HEADER + 1}:{letter}{HEADER + 300}")


def read_people(wb):
    """People and Services back from a spreadsheet, for re-checks, conversion and the progress report."""
    def tab(name, keys):
        if name not in wb.sheetnames:
            return []
        ws = wb[name]
        head = [c.value for c in ws[HEADER]]
        out = []
        for line in ws.iter_rows(min_row=HEADER + 1, values_only=True):
            rec = dict(zip(head, line))
            if any(rec.get(h) for h, _ in keys):
                out.append({k: (v.isoformat()[:10] if hasattr(v, "isoformat") else str(v)) if v not in (None, "") else ""
                            for h, k in keys for v in [rec.get(h)]})
        return out
    people = tab(PEOPLE_TAB, [("Name", "name"), ("Roles", "roles"), ("How to reach", "contact"), ("Since", "since"),
                              ("Last confirmed", "confirmed"), ("Notes", "notes")])
    for p in people:
        p["roles"] = split_roles(p["roles"])
    services = tab(SERVICES_TAB, [("Service", "service"), ("Provider", "provider"), ("What it does", "what"),
                                  ("Account held by", "holder"), ("Renews", "renews"), ("Cost", "cost"),
                                  ("How it was found", "found"), ("Last confirmed", "confirmed"), ("Notes", "notes")])
    return people, services


def build(data, out, blank):
    data = with_people_gaps(data)
    wb = Workbook()
    wb.remove(wb.active)
    site = data.get("site") or "Site name"
    when = data.get("audit_date") or ("Audit date" if blank else date.today().isoformat())
    steps = [{"Done": DONE if s.get("done") else OPEN, "Step": n, "Priority": s["priority"],
              "What to do": s["action"], "Why": s["why"], "Details tab": s.get("tab", ""),
              "Owner": s.get("owner", ""), "Date fixed": s.get("date_fixed", ""), "Notes": s.get("notes", "")}
             for n, s in enumerate(data.get("summary", []), 1)]
    ws = sheet(wb, "Summary", SUMMARY, steps, f"Site cleanup audit: {site}", "", 100)
    rng = f"A{HEADER + 1}:A{HEADER + len(steps) + 100}"
    ws["A2"] = (f'="{when}. "&COUNTIF({rng},"{DONE}")&" of "&'
                f'(COUNTIF({rng},"{DONE}")+COUNTIF({rng},"{OPEN}"))&" steps done. Work from the top down."')
    for r, s in enumerate(steps, HEADER + 1):
        if s["Details tab"]:
            c = ws.cell(r, 6)
            link_to_tab(c, s["Details tab"])
            c.font = Font(name=FONT, size=11, color="0B5CAD", underline="single")
        ws.cell(r, 2).alignment = Alignment(horizontal="center", vertical="top")
    total = 0
    for tab in TABS:
        found = data.get("tabs", {}).get(tab, [])
        rows = [{"Done": DONE if r.get("done") else OPEN, "Priority": r["priority"], "Item": r["item"],
                 "Link": r.get("link", ""), "Problem": r["problem"], "Suggested fix": r["fix"],
                 "Evidence": wcag_evidence(r) if tab == "Accessibility" else r["evidence"],
                 "Owner": r.get("owner", ""),
                 "Date fixed": r.get("date_fixed", ""), "First found": r.get("first_found", when),
                 "Kind": clean_kind(r.get("kind") or r["item"])}
                for r in found]
        note = f"{len(rows)} item{'s' if len(rows) != 1 else ''}" if rows else ("" if blank else "No items. See What was checked.")
        ws = sheet(wb, tab, COLUMNS, rows, tab, note, 100)
        counts = archive_counts(data.get("archive") or [])
        extra = {HEADER + 1 + i: counts.get((tab, r["priority"], clean_kind(r.get("kind") or r["item"])), 0)
                 for i, r in enumerate(found)}
        helpers(ws, HEADER + max(len(rows), 1) + 100, extra)
        total += len(rows)
        if not blank:
            print(f"{tab}: {len(rows)} rows")
    pages = data.get("lighthouse") or []
    if pages:
        prow = [{"Page": s["page"], "Link": s.get("link", ""), "Score": s["score"],
                 "Date checked": s.get("date", when), "Main issues": s.get("issues", "")}
                for s in sorted(pages, key=lambda s: (s["score"], s["page"]))]
        ws = sheet(wb, PAGE_SCORES_TAB, PAGE_SCORES, prow, "Page scores (Google Lighthouse accessibility)",
                   "Each live page's Lighthouse accessibility score (0-100, automated checks only). "
                   "The Accessibility grade counts open problems instead, so the two can differ.", 10)
        for r in range(HEADER + 1, HEADER + len(prow) + 1):
            ws.cell(r, 3).alignment = Alignment(horizontal="center", vertical="top")
        wb.move_sheet(ws, offset=wb.sheetnames.index("Accessibility") + 1 - wb.sheetnames.index(PAGE_SCORES_TAB))
    if data.get("hand_checks"):
        hand_sheet(wb, data["hand_checks"], when)
    people_sheets(wb, data, when, blank)
    owner_dropdowns(wb)
    criteria_sheet(wb, data, blank)
    size = site_size_note(data)
    cov = [{"Check": SITE_SIZE, "Status": "Not applicable", "How it was checked, or why not": size}] if size else []
    cov += [{"Check": c["check"], "Status": c["status"], "How it was checked, or why not": c.get("note", "")}
            for c in data.get("coverage", []) if not (size and c.get("check") == SITE_SIZE)]
    sheet(wb, "What was checked", COVERAGE, cov, "What was checked", "Anything not listed here was not checked.", 30)
    arch = data.get("archive") or []
    if arch or blank:
        rows = [{"Original tab": a.get("tab", ""), "Priority": a.get("priority", ""), "Item": a.get("item", ""),
                 "Link": a.get("link", ""), "Problem": a.get("problem", ""), "Evidence": a.get("evidence", ""),
                 "Owner": a.get("owner", ""), "First found": a.get("first_found", ""),
                 "Date fixed": a.get("date_fixed", ""), "Archived": a.get("archived", ""),
                 "How it was resolved": a.get("how", ""), "Kind": clean_kind(a.get("kind") or a.get("item"))}
                for a in arch]
        sheet(wb, "Archive", ARCHIVE, rows, "Archive",
              f"{len(rows)} resolved item{'s' if len(rows) != 1 else ''} from earlier checks" if rows
              else "Resolved items from earlier checks", 30)
    scorecard(wb, data, site, when, blank)
    if not blank:
        n_new, new_text = new_since_last(data, when)
        if new_text:  # beside "Resolved since last check" (#139)
            c = put(wb["Scorecard"], HEAD_ROW + 8, 3, new_text, color="8A5A00" if n_new else "5A6570")
            c.alignment = Alignment(wrap_text=False, vertical="top")  # one line, so the row keeps its height (#221)
            wb["Scorecard"].merge_cells(start_row=HEAD_ROW + 8, start_column=3, end_row=HEAD_ROW + 8, end_column=9)
            print(new_text)
    if data.get("older_files_checked"):
        older_record_sheet(wb, data["older_files_checked"])
    wb.properties.creator = "Marc D. Anderson, Sympraxis Consulting (WP Audit Skill)"
    wb.properties.title = f"Site cleanup audit: {site}"
    wb.properties.version = VERSION
    # Excel and Excel Online work the formulas out on opening, even if nothing recalculated the file.
    wb.calculation = CalcProperties(fullCalcOnLoad=True)
    wb.properties.description = f"WP Audit Skill v{VERSION}"
    if not blank:
        past = sorted((h for h in data.get("history", []) if h.get("date") and h.get("date") != when),
                      key=lambda h: str(h["date"]))
        now = history_row(data, when)
        if data.get("fresh_start"):
            now["note"] = "Fresh start"
        hist = past + [now]
        history_sheet(wb, hist)
        glance(wb, len(hist), sum(1 for h in hist if isinstance(h.get("overall"), (int, float))))
    else:
        glance(wb)
    wb.save(out)
    if blank:
        return print(f"Saved {out}")
    s = summarize(data.get("tabs", {}), data.get("area_status", {}), data.get("archive") or [])
    print(f"Saved {out}: {len(wb.sheetnames)} tabs, {len(steps)} summary steps, {total} detail rows, "
          f"{round(os.path.getsize(out) / 1024)} KB")
    print(("Grade: not graded (the site's content couldn't be read)" if content_unread(data) else
           f"Grade: {s['score']} ({s['grade']})" + (", held down by urgent problems" if s["capped"] else ""))
          + (", provisional" if data.get("priorities_reviewed") is False else "")
          + ". Deliver this file itself; never a shortened or rebuilt copy.")
    full = (data.get("facts") or {}).get("unused_media_all") or []
    if full:  # a big site's Unused media tab is grouped by folder; the full list goes beside it
        base = os.path.basename(out)
        name = (base.replace("site cleanup audit", "unused media") if "site cleanup audit" in base
                else os.path.splitext(base)[0] + " unused media")
        path = os.path.join(os.path.dirname(out), os.path.splitext(name)[0] + ".csv")
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["File", "Address", "Media ID", "Uploaded"])
            for m in full:
                w.writerow([redact(m.get("file", "")), redact(m.get("address", "")), m.get("id", ""), m.get("uploaded", "")])
        print(f"Saved {path}: the full list of {len(full)} possibly unused files. Deliver it with the spreadsheet.")


def keep_ticks(data, path):
    """Copy Done, Date fixed, Owner, notes and First found from an existing spreadsheet into the findings,
    matching rows by what they say (not their row number), so a file rebuilt during a fixing session
    keeps its ticks. Returns how many detail rows and Summary steps were carried over."""
    from update_workbook import DONE as TICK, day, key, rows
    wb = load_workbook(path)
    old = {}
    for tab in TABS:
        if tab in wb.sheetnames:
            for r in rows(wb[tab]):
                old[key(tab, r.get("Item"), r.get("Link"), r.get("Problem"))] = r
    n_rows = 0
    for tab, found in data.get("tabs", {}).items():
        for r in found:
            prev = old.get(key(tab, r.get("item"), r.get("link"), r.get("problem")))
            if not prev:
                continue
            n_rows += 1
            if prev.get("Done") == TICK:
                r["done"] = True
                r.setdefault("date_fixed", day(prev.get("Date fixed")))
            if prev.get("Owner") and not r.get("owner"):
                r["owner"] = prev["Owner"]
            if prev.get("First found") and not r.get("first_found"):
                r["first_found"] = day(prev["First found"])
            ev = str(prev.get("Evidence") or "")
            if ev.startswith(str(r.get("evidence") or "")) and len(ev) > len(str(r.get("evidence") or "")):
                r["evidence"] = ev  # notes added when fixes were recorded
    if read_older_record(wb) and not data.get("older_files_checked"):
        data["older_files_checked"] = read_older_record(wb)  # which older files find_audits.py ticks has checked
    n_steps = 0
    if "Summary" in wb.sheetnames:
        steps = {" ".join(str(r.get("What to do") or "").lower().split()): r for r in rows(wb["Summary"])}
        for s in data.get("summary", []):
            prev = steps.get(" ".join(str(s.get("action") or "").lower().split()))
            if not prev:
                continue
            n_steps += 1
            if prev.get("Done") == TICK:
                s["done"] = True
                s.setdefault("date_fixed", day(prev.get("Date fixed")))
            for k, col in (("owner", "Owner"), ("notes", "Notes")):
                if prev.get(col) and not s.get(k):
                    s[k] = prev[col]
    return n_rows, n_steps


def main():
    ticks = None
    if "--keep-ticks" in sys.argv:  # rebuilding today's file during a fixing session
        i = sys.argv.index("--keep-ticks")
        if i + 1 >= len(sys.argv):
            sys.exit(__doc__)
        ticks = sys.argv.pop(i + 1)
        sys.argv.pop(i)
    if len(sys.argv) == 4 and sys.argv[1] == "--verify":
        with open(sys.argv[2], encoding="utf-8") as f:
            bad = verify(json.load(f), sys.argv[3])
        if bad:
            msg = "Not a complete audit; don't deliver it:\n- " + "\n- ".join(bad)
            if any("no High step" in b or "priority order" in b for b in bad):
                msg += ("\nTo get the missing steps and the right order: build_workbook.py --suggest-steps "
                        f"{sys.argv[2]} SUGGESTED.json")
            sys.exit(msg)
        return print("Complete: every tab is there, and the row counts match the findings.")
    if len(sys.argv) == 3 and sys.argv[1] == "--tidy-recalculated":
        n = tidy_recalculated(sys.argv[2])
        return print(f"Fixed {n} chart ID(s)." if n else "Chart IDs were already fine.")
    if len(sys.argv) == 4 and sys.argv[1] == "--suggest-steps":
        with open(sys.argv[2], encoding="utf-8") as f:
            data = json.load(f)
        summary, added = suggest_steps(data)
        new = {id(s) for s in added}
        moved = [s["action"] for s in summary if id(s) not in new] != [s["action"] for s in data.get("summary", [])]
        if not added and not moved:
            return print("The Summary already has a High step for each tab with High rows, in priority order.")
        data["summary"] = summary
        with open(sys.argv[3], "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
        for s in added:
            print(f"Added: {s['action']} ({s['why']})")
        if moved:
            print("Put the Summary's open steps in priority order (High, Medium, Low).")
        return print(f"Wrote {sys.argv[3]}. Reword the added steps if needed, "
                     "then build from it and verify again.")
    keep = None
    if len(sys.argv) == 5 and sys.argv[3] == "--keep-history":  # Start fresh, keeping the score trend
        keep = sys.argv.pop(4)
        sys.argv.pop(3)
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    if sys.argv[1] == "--blank":
        return build({}, sys.argv[2], True)
    with open(sys.argv[1], encoding="utf-8") as f:
        data = json.load(f)
    bad = check(with_people_gaps(data))
    if bad:
        sys.exit("Fix these first:\n- " + "\n- ".join(bad[:40]))
    where = no_emails(data)
    if where:
        print(f"WARNING: replaced {len(where)} email address(es) with a placeholder, in: "
              f"{', '.join(sorted(set(where)))}. Tell the owner if they are in public file names.")
    if ticks:
        n_rows, n_steps = keep_ticks(data, ticks)
        print(f"Kept ticks, owners and notes from {os.path.basename(ticks)}: {n_rows} detail row(s), {n_steps} Summary step(s).")
    if keep:
        from update_workbook import read_history
        data["history"] = [h for h in read_history(load_workbook(keep)) if h.get("date")]
        data["fresh_start"] = True
        print(f"Kept {len(data['history'])} History row(s) from {os.path.basename(keep)}; this check is marked Fresh start.")
    passed = passed_rows(data)
    if passed:
        print(f"WARNING: {len(passed)} row(s) record a check that passed ({'; '.join(passed[:3])}). "
              "Move them to coverage (the What was checked tab): problem tabs list problems only.")
    for note in priority_notes(data):
        print(f"WARNING: {note}. Change one of them so they agree.")
    if data.get("priorities_reviewed") is False:
        print("WARNING: priorities_reviewed is false, so the grades are marked provisional. Review each kind's "
              "priority for this site, set it to true and build again.")
    build(data, sys.argv[2], False)


if __name__ == "__main__":
    main()
