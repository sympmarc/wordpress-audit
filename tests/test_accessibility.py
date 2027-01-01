"""Tests for the 1.9.0 accessibility checks (#151 to #154, #123), the WCAG criteria and the three fixes (#120 to #122)."""
import json
import sys
from pathlib import Path

from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).parent))
from test_skill import SCRIPTS, FIXTURES, _item, complete, findings, run  # noqa: E402,F401

sys.path.insert(0, str(SCRIPTS))
import wp_audit_common as wcag  # noqa: E402

BLOCK = ('<!-- wp:paragraph {"style":{"color":{"text":"#999999","background":"#ffffff"}}} -->'
         '<p class="has-text-color">Grey on white</p><!-- /wp:paragraph -->')


def export(tmp_path, items):
    xml = ('<?xml version="1.0"?><rss version="2.0" xmlns:excerpt="http://wordpress.org/export/1.2/excerpt/" '
           'xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:wp="http://wordpress.org/export/1.2/">'
           '<channel><title>T</title><pubDate>Wed, 30 Dec 2026 00:00:00 +0000</pubDate>'
           '<wp:base_site_url>https://www.example.org</wp:base_site_url>'
           '<wp:base_blog_url>https://www.example.org</wp:base_blog_url>' + "".join(items) + "</channel></rss>")
    path = tmp_path / "a11y.xml"
    path.write_text(xml)
    return path


def analyze(tmp_path, items):
    out = tmp_path / "f.json"
    run("analyze_export.py", export(tmp_path, items), "--out", out, "--site", "https://www.example.org")
    return json.loads(out.read_text())


def kinds(data, tab="Accessibility"):
    return {r["kind"]: r for r in data["tabs"].get(tab, [])}


def test_criteria_list():
    assert len(wcag.CRITERIA) == 50  # WCAG 2.1 A and AA
    assert sum(1 for _, _, lv in wcag.CRITERIA if lv == "A") == 30
    assert {c for c, _, _ in wcag.BEYOND} == {"2.4.11", "2.5.7", "2.5.8", "3.2.6", "3.3.7", "3.3.8"}
    assert wcag.criteria_for("Images missing alt text") == ["1.1.1"]
    assert wcag.criteria_for("Linked images with no description") == ["1.1.1", "2.4.4"]
    assert wcag.criteria_for("Low contrast text", "") == ["1.4.3"]
    assert wcag.criteria_for("Documents to check by hand") == []  # not judged from the export
    assert wcag.criteria_for("anything", explicit=["1.4.10", "9.9.9"]) == ["1.4.10"]
    assert wcag.contrast("#000", "#fff") == 21.0
    assert wcag.contrast("#999999", "#ffffff") < 4.5
    assert "beyond 2.1" in wcag.label(["2.5.8"])


def test_new_content_checks(tmp_path):
    items = [
        _item(1, "Home", "home", "page",
              '<a href="/x"></a><a href="/y" aria-label="Next"></a><a id="top"></a>'
              '<a href="/z"><img src="/wp-content/uploads/a.png" alt="A map"></a>'
              '<a href="/w">\u200b</a>'  # zero-width only: still no text
              '<h2></h2><h2>Real</h2>'
              '<p>- one<br>- two</p>'
              '<a href="https://other.org" target="_blank">Other</a>'
              '<a href="https://other.org/2" target="_blank">Other (opens in a new tab)</a>'
              '<img src="/wp-content/uploads/b.png" alt="Image of the library">'
              '<img src="/wp-content/uploads/c.png" alt="Library front">'
              '<iframe title="Tour" src="https://www.youtube.com/embed/abc"></iframe>' + BLOCK),
        _item(2, "About", "about", "page",
              '<p>\u2022 first</p><p>\u2022 second</p>'
              '<img src="/wp-content/uploads/d.png" alt="Library front">'
              '<a href="/wp-content/uploads/2026/01/Spring-newsletter.pdf">Newsletter</a>'
              '<a href="/wp-content/uploads/2026/01/Bylaws.pdf">Bylaws</a>'),
        _item(3, "Board", "board", "page", '<a href="/wp-content/uploads/2026/01/Bylaws.pdf">Bylaws</a>'),
    ]
    data = analyze(tmp_path, items)
    k = kinds(data)
    home = [r for r in data["tabs"]["Accessibility"] if r["item"] == "Home"]
    by = {r["kind"]: r for r in home}
    assert by["Links with no text"]["problem"].startswith("2 link(s)")  # /x and the zero-width one
    assert by["Empty headings"]["problem"].startswith("1 ")
    assert by["Lists typed as paragraphs"]
    assert "Alt text that starts \"image of\"" in by
    assert by["Videos and audio to check for captions"]
    assert "#999999 on #ffffff" in by["Low-contrast colors set on blocks"]["problem"]
    assert k["Links that open a new window without saying so"]["item"].startswith("1 links on 1 pages")
    assert "about" in json.dumps([r for r in data["tabs"]["Accessibility"] if r["item"] == "About"]).lower()
    assert any(r["kind"] == "Lists typed as paragraphs" for r in data["tabs"]["Accessibility"] if r["item"] == "About")
    assert k["Same alt text on different pictures"]
    docs = {r["item"]: r for r in data["tabs"]["Accessibility"] if r["kind"].startswith("Documents")}
    assert docs["Spring-newsletter.pdf"]["kind"] == "Documents that could be pages"
    assert docs["Bylaws.pdf"]["kind"] == "Documents to check by hand"  # linked from two pages, not a notice
    assert k["Accessibility statement"]["priority"] == "Info"
    assert "1.3.1" in data["facts"]["wcag_partly_checked_from_export"]


def test_statement_page_found(tmp_path):
    data = analyze(tmp_path, [_item(1, "Accessibility", "accessibility", "page", "<p>We aim for WCAG 2.1 AA.</p>")])
    assert "Accessibility statement" not in kinds(data)


def test_old_documents_are_archive_candidates(tmp_path):
    att = _item(5, "Old flyer", "old-flyer", "attachment", "", status="inherit",
                attachment="https://www.example.org/wp-content/uploads/2019/05/Old-flyer.pdf").replace(
        "2026-01-01 10:00:00", "2019-05-01 10:00:00")
    page = _item(1, "Events", "events", "page",
                 '<a href="https://www.example.org/wp-content/uploads/2019/05/Old-flyer.pdf">Old flyer</a>')
    data = analyze(tmp_path, [page, att])
    row = next(r for r in data["tabs"]["Accessibility"] if r["item"] == "Old-flyer.pdf")
    assert "archive-review candidate" in row["evidence"]


def test_pictures_from_internal_servers(tmp_path):
    data = analyze(tmp_path, [
        _item(1, "Old post", "old", "post", '<img src="http://web01:8080/a.png" alt="Chart">'),
        _item(2, "Fine", "fine", "post", '<img src="https://www.example.org/wp-content/uploads/b.png" alt="B">'),
    ])
    rows = [r for r in data["tabs"].get("Broken links", []) if r["kind"] == "Pictures that don't load"]
    assert len(rows) == 1 and "web01" in rows[0]["item"] and "1 page" in rows[0]["problem"]


def test_workbook_criteria_tab_and_deadline(findings, tmp_path):
    data = complete(findings)
    data["accessibility_deadline"] = "2028-04-26"
    data["hand_checks"] = [{"page": "Home", "link": "https://www.example.org/",
                            "checks": {"Keyboard": "Pass", "Target size": "Fail"}}]
    data["wcag_checked"] = [{"id": "3.1.1", "how": "Page language set on every page", "full": True}]
    src = tmp_path / "f.json"
    src.write_text(json.dumps(data))
    out = tmp_path / "audit.xlsx"
    run("build_workbook.py", src, out)
    wb = load_workbook(out)
    names = wb.sheetnames
    assert names.index("Accessibility criteria") > names.index("Accessibility")
    assert names.index("Hand checks") < names.index("Accessibility criteria")
    ws = wb["Accessibility criteria"]
    rows = {ws.cell(r, 1).value: r for r in range(5, ws.max_row + 1) if ws.cell(r, 1).value}
    assert len(rows) == 56
    assert ws.cell(rows["3.1.1"], 4).value.endswith('"No failures found")')
    assert ws.cell(rows["2.1.1"], 4).value.endswith('"Partly checked")')  # hand check on one page
    assert ws.cell(rows["1.4.2"], 4).value.endswith('"Not checked")')
    assert "COUNTIFS" in ws.cell(rows["1.1.1"], 5).value
    acc = wb["Accessibility"]
    evidence = [acc.cell(r, 7).value for r in range(5, acc.max_row + 1) if acc.cell(r, 3).value]
    assert any(str(e).startswith("WCAG: 1.1.1 Non-text content (A)") for e in evidence)
    sc = wb["Scorecard"]
    labels = {sc.cell(r, 1).value: r for r in range(1, 20)}
    dr = labels["Accessibility deadline"]
    assert "2028-04-26" in sc.cell(dr, 2).value
    # Nothing else in the deadline row, so the sentence isn't cut off (#170), and it spans B to I.
    assert all(sc.cell(dr, c).value in (None, "") for c in range(3, 10))
    assert any(str(m) == f"B{dr}:I{dr}" for m in sc.merged_cells.ranges)
    # The criteria tab counts the 50 WCAG 2.1 criteria, as the Scorecard does (#170).
    a2 = ws["A2"].value
    assert f"$D$5:$D${5 + 50 - 1}" in a2 and "6 later criteria (WCAG 2.2)" in a2
    rep = tmp_path / "p.json"
    run("progress_report.py", out, "--out", rep)
    a = json.loads(rep.read_text())["accessibility"]
    assert a["deadline"] == "2028-04-26" and a["days_left"] > 0
    assert a["criteria"]["A"].get("Fails", 0) >= 1 and any(f["criterion"] == "1.1.1" for f in a["failing_criteria"])
    assert sum(a["criteria"]["A"].values()) == 30 and sum(a["criteria"]["AA"].values()) == 20
    assert "not a statement that the site meets" in a["not_a_conformance_claim"]


def test_no_deadline_no_row(findings, tmp_path):
    src = tmp_path / "f.json"
    src.write_text(json.dumps(complete(findings)))
    out = tmp_path / "audit.xlsx"
    run("build_workbook.py", src, out)
    sc = load_workbook(out)["Scorecard"]
    assert "Accessibility deadline" not in [sc.cell(r, 1).value for r in range(1, 20)]


def test_first_step_may_lead(findings, tmp_path):
    data = complete(findings)
    data["summary"].insert(0, {"priority": "Low", "action": "Decide whether to keep, make private, retire or "
                               "point this site to the new one.", "why": "Nobody has posted since 2021.", "first": True})
    sys.path.insert(0, str(SCRIPTS))
    import build_workbook
    assert not build_workbook.order_notes(data)
    data["summary"][0].pop("first")
    assert build_workbook.order_notes(data)


def test_passed_notes_are_not_resolved(findings, tmp_path):
    fresh = json.loads(json.dumps(findings))
    data = complete(findings)
    data["tabs"]["Unlinked pages"].append({"priority": "Info", "item": "Passed: pages linked", "link": "",
                                           "problem": "All pages are linked.", "fix": "None needed.", "evidence": "Export and live links",
                                           "kind": "Passed: pages linked"})
    src = tmp_path / "old.json"
    src.write_text(json.dumps(data))
    old = tmp_path / "old.xlsx"
    p = run("build_workbook.py", src, old)
    assert "check that passed" in p.stdout  # build still warns: these belong in coverage
    new = complete(fresh, date="2027-01-01")
    nsrc = tmp_path / "new.json"
    nsrc.write_text(json.dumps(new))
    for mode in ("archive", "purge", "keep"):
        out = tmp_path / f"merged-{mode}.json"
        run("update_workbook.py", old, nsrc, out, "--resolved", mode)
        merged = json.loads(out.read_text())
        assert merged["resolved_this_check"] == 0, mode
        assert not any("Passed" in str(r.get("item")) for r in merged["tabs"].get("Unlinked pages", []))
        assert not any("Passed" in str(a.get("item")) for a in merged.get("archive") or [])


def test_long_site_note_gets_room(findings, tmp_path):
    data = complete(findings)
    data["site_notes"] = ["Dormant: nobody has posted since 2021, and the grade says little about a site nobody visits. " * 2,
                          "Private site: priorities reflect the harm now, not if it were made public again later on."]
    src = tmp_path / "f.json"
    src.write_text(json.dumps(data))
    out = tmp_path / "audit.xlsx"
    run("build_workbook.py", src, out)
    sc = load_workbook(out)["Scorecard"]
    assert (sc.row_dimensions[5].height or 0) > 20  # desktop Excel doesn't grow merged rows by itself (#160)


def test_wording_from_real_audits_maps_to_criteria():
    assert wcag.criteria_for("Seven kit names are too pale", "three in green (2.03 to 1)") == ["1.4.3"]
    assert wcag.criteria_for("The search button in the header", "The search button in the header has no name.") == ["4.1.2"]
    assert wcag.criteria_for("x", "2 embedded frame(s) without a title.") == ["4.1.2"]
    assert wcag.criteria_for("Linked images have no description, so") == ["1.1.1", "2.4.4"]
    assert wcag.criteria_for("Non-text contrast on buttons") == ["1.4.11"]
    assert wcag.criteria_for("Hours text overlaps itself") == ["1.4.10"]


def test_detail_rows_tall_enough(findings, tmp_path):
    """Wrapped text needs a taller row: Excel for the web doesn't grow rows to fit (#170)."""
    data = complete(findings)
    long = "A long problem description that wraps onto several lines in a column of this width. " * 3
    data["tabs"]["Accessibility"][0]["problem"] = long
    src = tmp_path / "f.json"
    src.write_text(json.dumps(data))
    out = tmp_path / "audit.xlsx"
    run("build_workbook.py", src, out)
    ws = load_workbook(out)["Accessibility"]
    row = next(r for r in range(5, ws.max_row + 1) if ws.cell(r, 5).value == long.strip() or ws.cell(r, 5).value == long)
    assert (ws.row_dimensions[row].height or 0) >= 15 * 5
