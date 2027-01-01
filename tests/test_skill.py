"""Tests for WP Audit Skill's scripts. Run with: pytest tests"""
import json
import re
import shutil
import subprocess
import sys
import zipfile
from datetime import date, timedelta
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "wp-audit-skill"
SCRIPTS = SKILL / "scripts"
FIXTURES = Path(__file__).parent / "fixtures"
DONE = "\u2611"
sys.path.insert(0, str(SCRIPTS))
from wp_audit_common import TABS, VERSION, area_grade, summarize  # noqa: E402


def run(script, *args, check=True):
    p = subprocess.run([sys.executable, "-I", str(SCRIPTS / script), *map(str, args)],
                       capture_output=True, text=True)
    if check and p.returncode:
        raise AssertionError(f"{script} failed:\n{p.stdout}\n{p.stderr}")
    return p


@pytest.fixture
def findings(tmp_path):
    out = tmp_path / "findings.json"
    run("analyze_export.py", FIXTURES / "sample-export.xml", "--live-links", FIXTURES / "live-links.txt",
        "--include-store", "--out", out)
    return json.loads(out.read_text())


def complete(data, date="2026-12-01"):
    data["audit_date"] = date
    data["summary"] = [{"priority": "High", "action": "Confirm a recent backup.", "why": "Safety first."},
                       {"priority": "High", "action": "Remove the FREE100 coupon.", "why": "Anyone can use it.",
                        "tab": "Store and media"},
                       {"priority": "High", "action": "Fix links to pages that aren't public.", "why": "Visitors hit dead ends.",
                        "tab": "Broken links"},
                       {"priority": "High", "action": "Describe linked images and add alt text.",
                        "why": "Screen reader users miss them.", "tab": "Accessibility"}]
    data["coverage"] = [{"check": "Unlinked pages", "status": "Checked", "note": "Export and live footer"},
                        {"check": "Security scan", "status": "Not checked", "note": "No access"}]
    data["area_status"] = {t: "Not checked" for t in ("Security and server", "Other checks", "User accounts", "Plugins")}
    return data


def rows(findings, tab, kind=None):
    return [r for r in findings["tabs"].get(tab, []) if kind is None or r["kind"] == kind]


# --- analysis -----------------------------------------------------------

def test_finds_planted_problems(findings):
    kinds = {(t, r["kind"]) for t, rs in findings["tabs"].items() for r in rs}
    for expected in [("Broken links", "Menu items pointing to pages that are not public"),
                     ("Broken links", "Links to items that are not public"),
                     ("Unlinked pages", "Pages with no links to them"),
                     ("Unlinked pages", "Published test, draft or template pages"),
                     ("Store and media", "Data files or archives anyone can download"),
                     ("Store and media", "Coupon: FREE100"),
                     ("Accessibility", "Linked images with no description"),
                     ("Unused media", "Possibly unused media")]:
        assert expected in kinds, expected


def test_live_links_count(findings):
    unlinked = {r["item"] for r in rows(findings, "Unlinked pages")}
    assert "Footer only" not in unlinked  # linked only from the live footer
    assert "Elementor linked" not in unlinked  # linked only from page-builder data


def test_system_pages_are_info(findings):
    cart = [r for r in rows(findings, "Unlinked pages") if r["item"] == "Cart"]
    assert cart and cart[0]["priority"] == "Info"


def test_no_false_results(findings):
    text = json.dumps(findings["tabs"])
    assert "avia_logo" not in text  # theme settings stored as posts are not drafts
    assert "DispForm.aspx" not in text and "userdisp.aspx" not in text  # links inside code samples
    code_post = [r for r in rows(findings, "Accessibility") if r["item"] == "Code post"]
    assert [r["kind"] for r in code_post] == ["Linked images with no description"]  # counted once


def test_no_private_data(findings):
    text = json.dumps(findings)
    for secret in ("SECRETPERSON", "secret@x.org", "10.0.0."):
        assert secret not in text


def test_cut_off_export_warns(tmp_path):
    cut = tmp_path / "cut.xml"
    data = (FIXTURES / "sample-export.xml").read_text()
    cut.write_text(data[: len(data) // 2])
    p = run("analyze_export.py", cut, "--out", tmp_path / "f.json")
    assert "cut short" in p.stdout


def test_listing_pages_are_recognized(findings):
    links = {r["link"]: r for r in rows(findings, "Broken links")}
    assert "https://www.example.org/series/garden-notes/" not in links  # a series in the export
    assert links["https://www.example.org/series/no-such-series/"]["priority"] == "Medium"
    maybe = links["https://www.example.org/plants/roses/"]  # a known term under an unknown base
    assert maybe["priority"] == "Low" and maybe["kind"] == "Possible listing pages to check"


def test_http_links_are_one_row(findings):
    found = rows(findings, "Broken links", "http:// links to this site")
    assert len(found) == 1 and found[0]["priority"] == "Low"
    facts = findings["facts"]
    assert facts["working_http_links"] == sum(p["links"] for p in facts["http_links_by_page"]) >= 3
    assert facts["possibly_broken_links"] == sum("NOT YET TESTED" in r["evidence"] for r in rows(findings, "Broken links"))


def test_email_addresses_are_replaced(findings, tmp_path):
    text = json.dumps(findings)
    for secret in ("pat.smith", "lee@", "lee%40", "@example.org"):
        assert secret not in text, secret
    assert "logo@2x.png" in text  # an image size, not an address
    assert len(rows(findings, "Store and media", "Email addresses in file names")) == 2
    data = complete(findings)
    data["coverage"][0]["note"] = "Asked kim@example.org"
    data["tabs"]["Accessibility"][0]["link"] = "https://www.example.org/kim@example.org.jpg"
    data["tabs"]["User accounts"] = [{"priority": "Low", "item": "editor", "problem": "Old account",
                                      "fix": "Remove", "evidence": "staff@example.org"}]
    f = tmp_path / "f.json"
    f.write_text(json.dumps(data))
    out = tmp_path / "a.xlsx"
    assert "replaced 2 email address(es)" in run("build_workbook.py", f, out).stdout
    cells = [str(c.value) for ws in load_workbook(out) for row in ws.iter_rows() for c in row if c.value]
    assert not any("kim@" in c for c in cells) and any("staff@example.org" in c for c in cells)


# --- scoring --------------------------------------------------------------

def r(priority, kind, done=False):
    return {"priority": priority, "kind": kind, "item": kind, "done": done}


def test_area_grades():
    assert area_grade([]) == "A"
    assert area_grade([r("Low", "a")] * 50) == "A"
    assert area_grade([r("Medium", "a")] * 40) == "B"  # one kind, however many rows
    assert area_grade([r("Medium", k) for k in "abc"]) == "C"
    assert area_grade([r("High", "a")]) == "D"
    assert area_grade([r("High", "a"), r("High", "b")]) == "F"
    assert area_grade([r("High", "a", done=True)]) == "A"
    assert area_grade([r("Info", "a")]) == "A"


def test_cap_and_weights():
    tabs = {"Store and media": [r("High", "coupon")], "Accessibility": []}
    s = summarize(tabs, {})
    assert s["urgent"] == 1 and s["score"] <= 69 and s["capped"]
    tabs["Store and media"] += [r("High", "files"), r("High", "card")]
    assert summarize(tabs, {})["score"] <= 54
    # High problems outside the urgent areas lower their area but don't cap the overall score
    s = summarize({"Accessibility": [r("High", "alt")], "Plugins": []}, {})
    assert s["urgent"] == 0 and not s["capped"]


def test_work_done_moves_with_each_fix():
    open_rows = [r("Medium", "alt")] * 10
    half = [r("Medium", "alt", done=True)] * 5 + [r("Medium", "alt")] * 5
    assert summarize({"Accessibility": open_rows}, {})["work_done"] == 0
    assert summarize({"Accessibility": half}, {})["work_done"] == 50


# --- spreadsheet, merge and report ----------------------------------------------

def test_build_refuses_malformed(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"tabs": {"Accessibility": [{"priority": "Urgent", "item": "x"}]}}))
    p = run("build_workbook.py", bad, tmp_path / "x.xlsx", check=False)
    assert p.returncode and "priority must be" in (p.stdout + p.stderr)


def test_full_cycle(findings, tmp_path):
    f1 = tmp_path / "f1.json"
    f1.write_text(json.dumps(complete(findings)))
    book1 = tmp_path / "audit 2026-12.xlsx"
    run("build_workbook.py", f1, book1)
    wb = load_workbook(book1)
    assert wb.sheetnames[0] == "Scorecard" and "History" in wb.sheetnames
    assert "Sympraxis" in str(wb.properties.creator)
    for tab in ("Accessibility", "Store and media"):
        header = [c.value for c in wb[tab][4]]
        assert header[:3] == ["Done", "Priority", "Item"] and "Kind" in header
    # tick the coupon as fixed, and a linked image that will still be found next month
    store = wb["Store and media"]
    for n in range(5, store.max_row + 1):
        if "FREE100" in str(store.cell(n, 3).value):
            store.cell(n, 1).value, store.cell(n, 9).value = DONE, "2026-12-10"
    acc = wb["Accessibility"]
    for n in range(5, acc.max_row + 1):
        if acc.cell(n, 11).value == "Linked images with no description":
            acc.cell(n, 1).value = DONE
            break
    wb.save(book1)

    report = tmp_path / "progress.json"
    run("progress_report.py", book1, "--out", report)
    facts = json.loads(report.read_text())
    assert facts["work_done_percent"] > 0 and facts["fixed_in_period"] == 2
    assert all(p["kind"] in ("public", "admin", "file") for p in facts["changed_pages"])

    month2 = complete(json.loads(f1.read_text()), "2026-12-15")
    month2["tabs"]["Store and media"] = [x for x in month2["tabs"]["Store and media"] if "FREE100" not in x["item"]]
    f2, merged = tmp_path / "f2.json", tmp_path / "merged.json"
    f2.write_text(json.dumps(month2))
    p = run("update_workbook.py", book1, f2, merged, "--resolved", "archive")
    assert "resolved: 1" in p.stdout and "reopened: 1" in p.stdout
    data = json.loads(merged.read_text())
    assert data["archive"][0]["item"] == "Coupon: FREE100"
    assert data["previous_scores"]["_overall_date"] == "2026-12-01"
    book2 = tmp_path / "audit 2026-12-15.xlsx"
    run("build_workbook.py", merged, book2)
    wb2 = load_workbook(book2)
    assert "Archive" in wb2.sheetnames
    history = [row[0] for row in wb2["History"].iter_rows(min_row=5, values_only=True) if row[0]]
    assert history == ["2026-12-01", "2026-12-15"]
    names = [c.value for c in wb2["History"][4]]
    versions = [row[names.index("Skill version")] for row in wb2["History"].iter_rows(min_row=5, values_only=True) if row[0]]
    assert versions[-1] == VERSION
    assert wb2.properties.version == VERSION


def test_unreviewed_and_mismatched_priorities(findings, tmp_path):
    data = complete(findings)
    data["summary"][1]["priority"] = "Medium"  # the coupon rows are High
    data["summary"][1]["kinds"] = ["Coupon: FREE100"]
    f, out = tmp_path / "f.json", tmp_path / "a.xlsx"
    f.write_text(json.dumps(data))
    said = run("build_workbook.py", f, out).stdout
    assert "is Medium, but its rows on Store and media are High" in said
    assert "Store and media has High rows" in said and "marked provisional" in said
    assert "Provisional grades" in load_workbook(out)["Scorecard"]["A2"].value
    data["priorities_reviewed"] = True
    data["summary"][1]["priority"] = "High"
    f.write_text(json.dumps(data))
    said = run("build_workbook.py", f, out).stdout
    assert "provisional" not in said and "Summary step" not in said
    assert "Provisional" not in load_workbook(out)["Scorecard"]["A2"].value
    data["summary"][1]["kinds"] = ["No such kind"]
    f.write_text(json.dumps(data))
    assert "no rows of kind" in run("build_workbook.py", f, out, check=False).stderr


def test_verify_refuses_a_partial_file(findings, tmp_path):
    f, out = tmp_path / "f.json", tmp_path / "Example site cleanup audit 2026-12-01.xlsx"
    f.write_text(json.dumps(complete(findings)))
    run("build_workbook.py", f, out)
    assert "Complete" in run("build_workbook.py", "--verify", f, out).stdout
    short = tmp_path / "short.xlsx"
    wb = load_workbook(out)
    wb["Unused media"].delete_rows(5)
    wb.save(short)
    assert "Unused media" in run("build_workbook.py", "--verify", f, short, check=False).stderr
    changed = tmp_path / "changed.xlsx"  # Copilot replaced the boxes with Yes and No
    wb = load_workbook(out)
    wb["Unused media"]["A5"] = "No"
    wb.save(changed)
    assert "Done boxes were changed" in run("build_workbook.py", "--verify", f, changed, check=False).stderr
    with zipfile.ZipFile(out) as z:  # links between tabs stay inside the workbook
        assert not any(b'Target="#' in z.read(n) for n in z.namelist() if n.endswith(".rels"))
    stub = tmp_path / "stub.xlsx"  # what Copilot once delivered instead of the audit
    wb = Workbook()
    wb.active.title = "Audit overview"
    sc = wb.create_sheet("Scorecard")
    sc["A1"], sc["A2"] = "example.org | Audit scorecard", "Export of 2026-12-02"
    wb.save(stub)
    assert "tab missing: Summary" in run("build_workbook.py", "--verify", f, stub, check=False).stderr
    found = json.loads(run("find_audits.py", stub, out, "--json").stdout)
    assert found["use"] == str(out) and any("not a complete audit" in w for w in found["warnings"])
    only = json.loads(run("find_audits.py", stub, "--json").stdout)
    assert only["use"] is None


def test_recheck_combines_old_http_rows(findings, tmp_path):
    kind = "http:// links to this site"
    old = complete(json.loads(json.dumps(findings)))
    old["tabs"]["Broken links"] = [r for r in old["tabs"]["Broken links"] if r["kind"] != kind] + [
        {"priority": "Low", "item": f"Post {n}", "link": f"https://www.example.org/{n}/", "problem": "2 http:// link(s) to this site.",
         "fix": "Change them.", "evidence": "Export", "kind": kind, "owner": "Pat", "first_found": "2026-11-01"} for n in range(5)]
    f, book, m = tmp_path / "f.json", tmp_path / "old.xlsx", tmp_path / "m.json"
    f.write_text(json.dumps(old))
    run("build_workbook.py", f, book)
    f.write_text(json.dumps(complete(findings, "2026-12-15")))
    said = run("update_workbook.py", book, f, m, "--resolved", "archive").stdout
    assert "combined into one row: 5" in said and "resolved: 0" in said
    data = json.loads(m.read_text())
    row = [r for r in data["tabs"]["Broken links"] if r["kind"] == kind]
    assert len(row) == 1 and row[0]["owner"] == "Pat" and row[0]["first_found"] == "2026-11-01"
    # The next re-check matches the single row itself.
    run("build_workbook.py", m, book)
    f.write_text(json.dumps(complete(json.loads(json.dumps(findings)), "2026-12-20")))
    again = run("update_workbook.py", book, f, m, "--resolved", "archive").stdout
    assert "combined into one row: 0" in again and "resolved: 0" in again


def test_instructions():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    assert len(text) < 20000  # Microsoft 365 Copilot Chat's limit
    for ref in set(re.findall(r"`(references/[\w-]+\.md)`", text)):
        assert (SKILL / ref).is_file(), ref
    assert "word for word" in text and "Offer every choice below, as written" in text and "two steps" in text


def test_version_is_consistent():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    assert f"**Version {VERSION}**" in text and f"(version {VERSION})" in text
    assert f"## {VERSION} " in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")


def test_version_compare():
    from check_version import compare
    assert compare("1.0.1", "v1.1.0").startswith("update available: 1.0.1 -> 1.1.0 ")
    assert compare("1.0.1", "v1.0.1") == "up to date: 1.0.1"
    assert compare("1.0.1", "v1.0.0") == "up to date: 1.0.1"
    assert compare("1.0.1", "v1.0.10").startswith("update available")
    assert compare("1.0.1", "nightly").startswith("could not check")


def test_older_layout_is_refused(tmp_path, findings):
    old = tmp_path / "old.xlsx"
    wb = Workbook()
    wb.active.title = "Summary"
    wb.active.append(["Done", "Order", "Step", "Why"])
    wb.save(old)
    f = tmp_path / "f.json"
    f.write_text(json.dumps(complete(findings)))
    p = run("update_workbook.py", old, f, tmp_path / "m.json", "--resolved", "archive", check=False)
    assert p.returncode and "older layout" in (p.stdout + p.stderr)


def earlier_version_workbook(findings, tmp_path):
    """A spreadsheet like those made before 1.0.0: no Kind column, no score cap, a "Not yet checked" row."""
    f = tmp_path / "f.json"
    f.write_text(json.dumps(complete(findings)))
    built = tmp_path / "built.xlsx"
    run("build_workbook.py", f, built)
    wb = load_workbook(built)
    for t in ("Accessibility", "Unlinked pages", "Broken links", "Drafts and private", "User accounts", "Plugins",
              "Store and media", "Unused media", "Security and server", "Other checks"):
        ws = wb[t]
        ws.delete_cols(11, 3)  # Kind and the hidden helpers
    ws = wb["Accessibility"]
    ws.append([None, "Medium", "Not yet checked: a pass with a screen reader", None, "-"])
    ws = wb["Store and media"]
    ws.cell(5, 1).value = DONE
    ws.cell(5, 8).value = "Pat"
    for row in wb["Scorecard"].iter_rows(max_col=1):
        if row[0].value == "Capped":
            row[0].value = None
    old = tmp_path / "old.xlsx"
    wb.save(old)
    return old, wb["Store and media"].cell(5, 3).value


def test_convert_earlier_version(findings, tmp_path):
    old, ticked_item = earlier_version_workbook(findings, tmp_path)
    p = run("update_workbook.py", old, tmp_path / "x.json", tmp_path / "m.json", "--resolved", "archive", check=False)
    assert p.returncode and "convert_workbook.py" in (p.stdout + p.stderr)
    conv = tmp_path / "conv.json"
    out = run("convert_workbook.py", old, conv, "--date", "2026-12-21", "--info", "Unused upload").stdout
    data = json.loads(conv.read_text())
    assert "moved to What was checked: 1" in out
    assert any(c["check"] == "Accessibility: a pass with a screen reader" and c["status"] == "Not checked"
               for c in data["coverage"])
    assert not any(r["item"].startswith("Not yet checked") for r in data["tabs"]["Accessibility"])
    assert all(r["kind"] for rows in data["tabs"].values() for r in rows)
    row = next(r for r in data["tabs"]["Store and media"] if r["item"] == ticked_item)
    assert row["done"] and row["owner"] == "Pat"
    assert len(data["summary"]) == 4
    rebuilt = tmp_path / "rebuilt.xlsx"
    run("build_workbook.py", conv, rebuilt)
    wb = load_workbook(rebuilt)
    assert "Kind" in [c.value for c in wb["Plugins"][4]]
    from update_workbook import earlier_version
    assert not earlier_version(wb)


def test_progress_report_flags_score_mismatch(findings, tmp_path):
    f = tmp_path / "f.json"
    f.write_text(json.dumps(complete(findings)))
    wb_path = tmp_path / "a.xlsx"
    run("build_workbook.py", f, wb_path)
    from progress_report import score_note
    current = {"score": 54, "grade": "D", "capped": True, "urgent": 4}
    assert "capped at 54 while 4 urgent" in score_note(64, "C", current)
    assert score_note(54, "D", current) == ""
    assert score_note(None, None, current) == ""
    out = tmp_path / "p.json"
    run("progress_report.py", wb_path, "--out", out)
    data = json.loads(out.read_text())
    assert "spreadsheet_shows" in data and data["made_by_earlier_version"] is False


def _item(pid, title, slug, ptype, content, status="publish", attachment=""):
    att = f"<wp:attachment_url>{attachment}</wp:attachment_url>" if attachment else ""
    return (f"<item><title>{title}</title><link>https://www.example.org/{slug}/</link>"
            f"<content:encoded><![CDATA[{content}]]></content:encoded><excerpt:encoded><![CDATA[]]></excerpt:encoded>"
            f"<wp:post_id>{pid}</wp:post_id><wp:post_date>2026-01-01 10:00:00</wp:post_date>"
            f"<wp:post_modified>2026-01-01 10:00:00</wp:post_modified><wp:post_name>{slug}</wp:post_name>"
            f"<wp:status>{status}</wp:status><wp:post_parent>0</wp:post_parent><wp:post_type>{ptype}</wp:post_type>"
            f"{att}</item>")


def nav_and_settings_export(tmp_path):
    items = [
        _item(1, "Home", "home", "page", '<a href="/kits/">Kits</a>').replace(
            "https://www.example.org/home/", "https://www.example.org/"),
        _item(2, "Kits", "kits", "page",
              '<!-- wp:uagb/info-box {"ctaLink":"https://www.example.org/gecko-story/",'
              '"iconImage":{"url":"https:\\/\\/www.example.org\\/wp-content\\/uploads\\/2026\\/01\\/bg.jpg"}} -->'
              '<p>No links here.</p><!-- /wp:uagb/info-box -->'),
        _item(3, "Gecko story", "gecko-story", "page", ""),
        _item(4, "Hours", "hours", "page", ""),
        _item(5, "Navigation", "navigation", "wp_navigation",
              '<!-- wp:navigation-link {"url":"https://www.example.org/hours/"} /-->'
              '<a href="https://www.example.org/hours/">Hours</a>'),
        _item(6, "bg", "bg", "attachment", "", status="inherit",
              attachment="https://www.example.org/wp-content/uploads/2026/01/bg.jpg"),
    ]
    xml = ('<?xml version="1.0"?><rss version="2.0" xmlns:excerpt="http://wordpress.org/export/1.2/excerpt/" '
           'xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:wp="http://wordpress.org/export/1.2/">'
           '<channel><title>T</title><pubDate>Thu, 17 Dec 2026 00:00:00 +0000</pubDate>'
           '<wp:base_site_url>https://www.example.org</wp:base_site_url>'
           '<wp:base_blog_url>https://www.example.org</wp:base_blog_url>' + "".join(items) + "</channel></rss>")
    path = tmp_path / "nav.xml"
    path.write_text(xml)
    return path


def test_block_settings_and_navigation_blocks(tmp_path):
    export = nav_and_settings_export(tmp_path)

    def analyze(*extra):
        out = tmp_path / "f.json"
        run("analyze_export.py", export, "--out", out, "--site", "https://www.example.org", *extra)
        data = json.loads(out.read_text())
        return {r["item"]: r for r in data["tabs"]["Unlinked pages"]}, data

    unlinked, data = analyze()
    # #24: the address in the block's settings isn't a link, so the page it names is still unlinked...
    assert unlinked["Gecko story"]["kind"] == "Pages with no links to them"
    assert not any("gecko-story" in str(r) for r in data["tabs"].get("Broken links", []))
    # ...but the image named in the settings is in use.
    assert not any("bg.jpg" in str(r) for r in data["tabs"].get("Unused media", []))
    # #23: reached only through a navigation block: a Low check by default...
    assert unlinked["Hours"]["priority"] == "Low"
    assert unlinked["Hours"]["kind"] == "Pages linked only from a navigation block"
    # ...and unlinked (Medium) on a classic theme.
    unlinked, _ = analyze("--classic-theme")
    assert unlinked["Hours"]["priority"] == "Medium"
    assert "doesn't show" in unlinked["Hours"]["kind"]
    assert "Kits" not in unlinked


def test_partial_recheck_keeps_summary_and_coverage(findings, tmp_path):
    full = complete(findings, "2026-12-01")
    full["coverage"].append({"check": "Backups", "status": "Checked", "note": "Daily, restore tested"})
    f = tmp_path / "f.json"
    f.write_text(json.dumps(full))
    wb_path = tmp_path / "Example site cleanup audit 2026-12-01.xlsx"
    run("build_workbook.py", f, wb_path)
    # A partial re-check: only Broken links, and no summary, coverage or area_status at all.
    partial = {"site": full["site"], "audit_date": "2026-12-15", "tabs": {"Broken links": full["tabs"]["Broken links"]}}
    p = tmp_path / "p.json"
    p.write_text(json.dumps(partial))
    m = tmp_path / "m.json"
    out = run("update_workbook.py", wb_path, p, m, "--resolved", "archive").stdout
    merged = json.loads(m.read_text())
    assert len(merged["summary"]) == len(full["summary"]) and "kept all" in out
    backups = next(c for c in merged["coverage"] if c["check"] == "Backups")
    assert backups["status"] == "Checked" and "from the 2026-12-01 check" in backups["note"]
    assert "Broken links" not in merged["area_status"]
    assert set(merged["area_status"]) == set(TABS) - {"Broken links"}
    assert merged["area_status"]["Security and server"] == "Not checked"
    run("build_workbook.py", m, tmp_path / "Example site cleanup audit 2026-12-15.xlsx")


def test_record_fixes(findings, tmp_path):
    f = tmp_path / "f.json"
    f.write_text(json.dumps(complete(findings)))
    wb_path = tmp_path / "Example site cleanup audit 2026-12-01.xlsx"
    run("build_workbook.py", f, wb_path)
    listed = [json.loads(line) for line in run("record_fixes.py", "list", wb_path, "--search", "FREE100").stdout.splitlines()]
    assert listed and all(r["tab"] in ("Store and media", "Summary") for r in listed)
    fixes = [{"tab": r["tab"], "row": r["row"], "date": "2026-12-05", "note": "Coupon deleted"} for r in listed]
    fixes.append({"tab": "Plugins", "row": 2})  # not a finding row
    fx = tmp_path / "fixes.json"
    fx.write_text(json.dumps(fixes))
    out = tmp_path / "out.xlsx"
    res = run("record_fixes.py", "apply", wb_path, fx, out).stdout
    assert f"Ticked {len(listed)}" in res and "Skipped 1" in res
    wb = load_workbook(out)
    for r in listed:
        ws = wb[r["tab"]]
        col = {c.value: c.column for c in ws[4]}
        assert ws.cell(r["row"], 1).value == DONE
        assert ws.cell(r["row"], col["Date fixed"]).value == "2026-12-05"
    again = run("record_fixes.py", "list", out, "--search", "FREE100").stdout
    assert again.strip() == ""


def test_record_fixes_refuses_an_older_copy(findings, tmp_path):
    f = tmp_path / "f.json"
    data = complete(findings, "2026-12-01")
    f.write_text(json.dumps(data))
    old = tmp_path / "Example site cleanup audit 2026-12-01.xlsx"
    run("build_workbook.py", f, old)
    data["audit_date"] = "2026-12-15"
    f.write_text(json.dumps(data))
    run("build_workbook.py", f, tmp_path / "Example site cleanup audit 2026-12-15.xlsx")
    fx = tmp_path / "fixes.json"
    fx.write_text(json.dumps([{"tab": "Summary", "row": 5, "date": "2026-12-16"}]))
    p = run("record_fixes.py", "apply", old, fx, old, check=False)
    assert p.returncode and "isn't the latest" in (p.stdout + p.stderr) and "2026-12-15" in (p.stdout + p.stderr)
    assert "Ticked 1" in run("record_fixes.py", "apply", old, fx, tmp_path / "o.xlsx", "--not-latest-ok").stdout


def test_progress_report_quiet_period(findings, tmp_path):
    f = tmp_path / "f.json"
    f.write_text(json.dumps(complete(findings, "2026-12-01")))
    wb_path = tmp_path / "a.xlsx"
    run("build_workbook.py", f, wb_path)
    out = tmp_path / "p.json"
    res = run("progress_report.py", wb_path, "--out", out, "--since", "2026-12-20").stdout
    assert json.loads(out.read_text())["nothing_changed"] is True and "NOTHING CHANGED" in res
    run("progress_report.py", wb_path, "--out", out, "--since", "2026-11-01")
    assert json.loads(out.read_text())["nothing_changed"] is False
    run("progress_report.py", wb_path, "--out", out)
    assert json.loads(out.read_text())["nothing_changed"] is False


def charts_in(path):
    with zipfile.ZipFile(path) as z:
        return sorted(n for n in z.namelist() if n.startswith("xl/charts/chart"))


def test_at_a_glance_panel(findings, tmp_path):
    f = tmp_path / "f.json"
    data = complete(findings, "2026-12-01")
    f.write_text(json.dumps(data))
    first = tmp_path / "Example site cleanup audit 2026-12-01.xlsx"
    run("build_workbook.py", f, first)
    ws = load_workbook(first)["Scorecard"]
    assert ws["A4"].value == "Overall score" and ws["B4"].value.startswith("=")  # layout unchanged
    assert ws["A16"].value == "Accessibility"
    assert "B8" in ws["C8"].value and "REPT(" in ws["C8"].value               # work-done bar beside the figure
    assert len(charts_in(first)) == 1 and "after the second check" in str(ws["E28"].value)
    # A re-check adds a History row, so the trend chart appears.
    data["audit_date"] = "2026-12-15"
    f.write_text(json.dumps(data))
    m = tmp_path / "m.json"
    run("update_workbook.py", first, f, m, "--resolved", "archive")
    second = tmp_path / "Example site cleanup audit 2026-12-15.xlsx"
    run("build_workbook.py", m, second)
    assert len(charts_in(second)) == 2
    # Recording fixes opens and saves the file; the charts must survive.
    fx = tmp_path / "fixes.json"
    fx.write_text(json.dumps([{"tab": "Summary", "row": 5, "date": "2026-12-16"}]))
    out = tmp_path / "ticked.xlsx"
    run("record_fixes.py", "apply", second, fx, out)
    assert len(charts_in(out)) == 2


def test_progress_report_visuals(findings, tmp_path):
    f = tmp_path / "f.json"
    data = complete(findings, "2026-12-01")
    f.write_text(json.dumps(data))
    first = tmp_path / "a.xlsx"
    run("build_workbook.py", f, first)
    out = tmp_path / "p.json"
    res = run("progress_report.py", first, "--out", out, "--chart", tmp_path / "t.png").stdout
    v = json.loads(out.read_text())["visuals"]
    assert len(v["tiles"]) == 10 and v["work_done_bar"].endswith("%") and v["chart"] == ""
    assert "needs two checks" in res
    data["audit_date"] = "2026-12-15"
    f.write_text(json.dumps(data))
    m = tmp_path / "m.json"
    run("update_workbook.py", first, f, m, "--resolved", "archive")
    second = tmp_path / "b.xlsx"
    run("build_workbook.py", m, second)
    run("progress_report.py", second, "--out", out, "--chart", tmp_path / "t.png")
    v = json.loads(out.read_text())["visuals"]
    assert len(v["trend"]) == 2 and "\u2192" in v["trend_text"] and v["trend_alt"].startswith("Line chart")
    try:
        import matplotlib  # noqa: F401
        assert v["chart"] and (tmp_path / "t.png").stat().st_size > 1000
    except ImportError:
        assert v["chart"] == ""


def test_find_audits(findings, tmp_path):
    f = tmp_path / "f.json"
    data = complete(findings, "2026-12-01")
    f.write_text(json.dumps(data))
    a = tmp_path / "Example site cleanup audit 2026-12-01.xlsx"
    run("build_workbook.py", f, a)
    data["audit_date"] = "2026-12-15"
    f.write_text(json.dumps(data))
    b = tmp_path / "Example site cleanup audit 2026-12-15.xlsx.xlsx"
    run("build_workbook.py", f, b)
    other = tmp_path / "notes.xlsx"
    Workbook().save(other)
    out = json.loads(run("find_audits.py", a, b, other, "--json").stdout)
    assert out["use"] == str(b)
    assert [x["date"] for x in out["files"]][:2] == ["2026-12-15", "2026-12-01"]
    assert out["files"][-1]["layout"] == "not an audit"
    assert any("appears twice" in w for w in out["warnings"])


def test_lighthouse_page_scores(findings, tmp_path):
    data = complete(findings)
    data["lighthouse"] = [{"page": "Home", "link": "https://example.org/", "score": 98, "date": "2026-12-01"},
                          {"page": "Events", "link": "https://example.org/events/", "score": 81,
                           "issues": "Buttons without names"}]
    f = tmp_path / "f.json"
    f.write_text(json.dumps(data))
    wb_path = tmp_path / "a.xlsx"
    run("build_workbook.py", f, wb_path)
    wb = load_workbook(wb_path)
    assert wb.sheetnames.index("Page scores") == wb.sheetnames.index("Accessibility") + 1
    assert [wb["Page scores"].cell(r, 3).value for r in (5, 6)] == [81, 98]
    assert any("MEDIAN(" in str(c.value) for row in wb["Scorecard"].iter_rows() for c in row)
    # A re-check keeps earlier pages and replaces those checked again.
    data["lighthouse"] = [{"page": "Events", "link": "https://example.org/events/", "score": 95, "date": "2026-12-15"}]
    data["audit_date"] = "2026-12-15"
    f.write_text(json.dumps(data))
    m = tmp_path / "m.json"
    run("update_workbook.py", wb_path, f, m, "--resolved", "archive")
    merged = {p["page"]: p["score"] for p in json.loads(m.read_text())["lighthouse"]}
    assert merged == {"Home": 98, "Events": 95}
    bad = complete(findings)
    bad["lighthouse"] = [{"page": "Home", "score": 140}]
    f.write_text(json.dumps(bad))
    assert "score" in run("build_workbook.py", f, tmp_path / "b.xlsx", check=False).stderr
    out = tmp_path / "p.json"
    run("progress_report.py", wb_path, "--out", out)
    lh = json.loads(out.read_text())["lighthouse"]
    assert lh["pages"] == 2 and lh["lowest"] == 81 and lh["median"] == 89.5


@pytest.mark.skipif(not shutil.which("soffice"), reason="LibreOffice not installed")
def test_formulas_match_scoring(findings, tmp_path):
    data = complete(findings)
    f = tmp_path / "f.json"
    f.write_text(json.dumps(data))
    book = tmp_path / "audit.xlsx"
    run("build_workbook.py", f, book)
    out = tmp_path / "recalculated"
    subprocess.run(["soffice", "--headless", "--convert-to", "xlsx", "--outdir", str(out), str(book)],
                   check=True, capture_output=True)
    sc = load_workbook(out / book.name, data_only=True)["Scorecard"]
    expected = summarize(data["tabs"], data["area_status"], [])
    assert sc["B4"].value == expected["score"]
    assert sc["B5"].value == expected["grade"]
    grades = {sc.cell(n, 1).value: sc.cell(n, 6).value for n in range(16, 26)}
    for tab, grade in expected["grades"].items():
        assert grades[tab] == grade, tab


# --- packaging -------------------------------------------------------------

def test_package_layout(tmp_path):
    """#203: one ZIP for every assistant, within Copilot Cowork's SKILL.md plus 20 files and 10 MB."""
    p = subprocess.run(["bash", str(ROOT / "tools" / "package.sh")], capture_output=True, text=True, cwd=ROOT)
    assert p.returncode == 0, p.stderr
    z = zipfile.ZipFile(ROOT / "dist" / "wp-audit-skill.zip")
    flat = z.namelist()
    # Microsoft 365 Copilot Chat wants SKILL.md at the top, with no enclosing folder; the others accept it.
    assert "SKILL.md" in flat and "LICENSE" in flat and "scripts/wp_audit_common.py" in flat
    assert not any(n.startswith("wp-audit-skill/") or n.endswith("/") for n in flat)  # no folder entries
    others = [n for n in flat if n != "SKILL.md"]
    assert len(others) <= 20, f"SKILL.md plus {len(others)} files: Cowork allows 20"
    assert sum(i.file_size for i in z.infolist()) <= 10 * 1024 * 1024
    assert "scripts/openpyxl_bundle.py" in flat
    assert "# Third-party licences" in z.read("references/setup.md").decode()
    assert not any("__pycache__" in n or n.endswith((".json", ".xlsx")) for n in flat)
    text = (SKILL / "SKILL.md").read_text()
    assert text.startswith("---\nname: \"wp-audit-skill\"")
    assert "Marc D. Anderson" in text and "MIT License" in text
    # The old names stay for one release, as copies.
    for old in ("wp-audit-skill-claude.zip", "wp-audit-skill-m365-copilot.zip"):
        assert (ROOT / "dist" / old).read_bytes() == (ROOT / "dist" / "wp-audit-skill.zip").read_bytes()
    # ChatGPT ignores uploaded skills whose files only their owner can read.
    for i in z.infolist():
        mode = (i.external_attr >> 16) & 0o777
        assert not mode or mode & 0o044 == 0o044, (i.filename, oct(mode))
    allowed = (".py", ".js", ".mjs", ".cjs", ".ts", ".mts", ".sh", ".bash")
    assert all(n.endswith(allowed) for n in flat if n.startswith("scripts/"))
    # Copilot refuses files nested more than three folders deep; stay well inside that.
    assert max(n.count("/") for n in flat) <= 1


def test_packaged_scripts_need_no_installed_packages(tmp_path, findings):
    """The main flows run from the unpacked ZIP without openpyxl: the bundled copy must be enough."""
    subprocess.run(["bash", str(ROOT / "tools" / "package.sh")], check=True, capture_output=True, cwd=ROOT)
    with zipfile.ZipFile(ROOT / "dist" / "wp-audit-skill.zip") as z:
        z.extractall(tmp_path / "skill")
    scripts = tmp_path / "skill" / "scripts"
    go = lambda *a: subprocess.run([sys.executable, "-I", "-S", str(scripts / a[0]), *map(str, a[1:])],
                                   capture_output=True, text=True)  # -S: no site-packages
    f = tmp_path / "f.json"
    p = go("analyze_export.py", FIXTURES / "sample-export.xml", "--out", f)
    assert p.returncode == 0, p.stderr
    f.write_text(json.dumps(complete(json.loads(f.read_text()))))
    out = tmp_path / "a.xlsx"
    p = go("build_workbook.py", f, out)
    assert p.returncode == 0, p.stderr
    assert go("build_workbook.py", "--verify", f, out).returncode == 0
    assert go("find_audits.py", tmp_path).returncode == 0
    wb = load_workbook(out)
    assert str(wb["Scorecard"]["B4"].value).startswith("=")
    assert wb.calculation.fullCalcOnLoad


def test_skill_md_fits_and_references_exist():
    text = (SKILL / "SKILL.md").read_text()
    assert len(text) < 20000  # Microsoft's recommended maximum for SKILL.md
    import re
    for ref in set(re.findall(r"`((?:references|scripts|assets)/[\w./-]+)`", text)):
        assert (SKILL / ref).exists(), ref
    for f in (SKILL / "references").glob("*.md"):
        assert "Sympraxis" in f.read_text()
    front = text.split("---")[1]
    name = re.search(r'name: "?([^"\n]+)"?', front).group(1)
    desc = re.search(r'description: "?([^"\n]+)"?', front).group(1)
    assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) and len(name) <= 64
    assert 1 <= len(desc) <= 1024


# --- 1.3.0 ---------------------------------------------------------------------------------

def test_version_check_reads_git_tags(monkeypatch, capsys):
    import check_version as cv
    out = "a\trefs/tags/v1.9.0\nb\trefs/tags/v1.10.0\nc\trefs/tags/v1.10.0^{}\nd\trefs/tags/beta\n"
    assert cv.highest_tag(out) == "v1.10.0"                 # compared as versions, not text
    # #59: when the API is refused, fall back to the tags, and say why each try failed.
    import urllib.error

    def refused():
        raise urllib.error.HTTPError(cv.API, 403, "Forbidden", {}, None)
    monkeypatch.setattr(cv, "from_api", refused)
    monkeypatch.setattr(cv, "from_git", lambda: "v99.0.0")
    cv.main()
    assert capsys.readouterr().out.startswith("update available:")
    monkeypatch.setattr(cv, "from_git", lambda: (_ for _ in ()).throw(RuntimeError("git exit 128")))
    cv.main()
    line = capsys.readouterr().out
    assert line.startswith("could not check:") and "HTTP 403" in line and "git exit 128" in line


def wpcom_export(tmp_path):
    """A WordPress.com blog: uploads appear both as wp-content/uploads and files.wordpress.com."""
    site = "https://oldblog.wordpress.com"
    def item(pid, title, slug, ptype, content, status="publish", att="", meta=""):
        a = f"<wp:attachment_url>{att}</wp:attachment_url>" if att else ""
        return (f"<item><title>{title}</title><link>{site}/{slug}/</link>"
                f"<content:encoded><![CDATA[{content}]]></content:encoded><excerpt:encoded><![CDATA[]]></excerpt:encoded>"
                f"<wp:post_id>{pid}</wp:post_id><wp:post_date>2010-08-01 10:00:00</wp:post_date>"
                f"<wp:post_modified>2010-08-01 10:00:00</wp:post_modified><wp:post_name>{slug}</wp:post_name>"
                f"<wp:status>{status}</wp:status><wp:post_parent>0</wp:post_parent><wp:post_type>{ptype}</wp:post_type>"
                f"{a}{meta}</item>")
    up = site + "/wp-content/uploads/2010/08/"
    serial = 'a:3:{s:7:"primary";s:0:"";s:6:"images";a:2:{i:7;i:8;}s:5:"width";i:640;}'
    meta = (f"<wp:postmeta><wp:meta_key>tagazine-media</wp:meta_key><wp:meta_value><![CDATA[{serial}]]></wp:meta_value></wp:postmeta>"
            f"<wp:postmeta><wp:meta_key>_thumbnail_id</wp:meta_key><wp:meta_value><![CDATA[9]]></wp:meta_value></wp:postmeta>"
            f"<wp:postmeta><wp:meta_key>gallery_settings</wp:meta_key><wp:meta_value><![CDATA["
            f'a:1:{{s:13:"attachment_id";i:10;}}]]></wp:meta_value></wp:postmeta>'
            f"<wp:postmeta><wp:meta_key>old_image_link</wp:meta_key><wp:meta_value><![CDATA["
            f"https://oldblog.files.wordpress.com/2010/08/beach.jpg]]></wp:meta_value></wp:postmeta>")
    items = [
        item(1, "Home", "home", "page", '<a href="/trip/">Trip</a>').replace(f"{site}/home/", f"{site}/"),
        item(2, "Trip", "trip", "post",
             f'<img src="{up}IMG_1276.jpg" alt="IMG_1276"><img src="{up}cliff-walk-2.jpg" alt="cliff-walk-2">'
             f'<img src="{up}lighthouse.jpg" alt="Lighthouse"><img src="{up}dune.jpg" alt="Dunes at sunset">', meta=meta),
        item(7, "unused-a", "unused-a", "attachment", "", "inherit", up + "unused-a.jpg"),
        item(8, "unused-b", "unused-b", "attachment", "", "inherit", up + "unused-b.jpg"),
        item(9, "thumb", "thumb", "attachment", "", "inherit", up + "thumb.jpg"),
        item(10, "galleryimg", "galleryimg", "attachment", "", "inherit", up + "galleryimg.jpg"),
        item(11, "sidebar", "sidebar", "attachment", "", "inherit", up + "sidebar.jpg"),
        item(12, "beach", "beach", "attachment", "", "inherit", up + "beach.jpg"),
    ]
    xml = ('<?xml version="1.0"?><rss version="2.0" xmlns:excerpt="http://wordpress.org/export/1.2/excerpt/" '
           'xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:wp="http://wordpress.org/export/1.2/">'
           '<channel><title>Old blog</title><pubDate>Thu, 25 Dec 2026 00:00:00 +0000</pubDate>'
           f'<wp:base_site_url>{site}</wp:base_site_url><wp:base_blog_url>{site}</wp:base_blog_url>'
           + "".join(items) + "</channel></rss>")
    path = tmp_path / "wpcom.xml"
    path.write_text(xml)
    live = tmp_path / "live.txt"
    live.write_text("https://oldblog.files.wordpress.com/2010/08/sidebar.jpg?w=300\n")
    return path, live


def test_wordpress_com_exports(tmp_path):
    export, live = wpcom_export(tmp_path)
    out = tmp_path / "f.json"
    run("analyze_export.py", export, "--out", out, "--live-links", live)
    data = json.loads(out.read_text())
    unused = {r["item"] for r in data["tabs"].get("Unused media", [])}
    # #67: numbers in serialized settings (counts, sizes) aren't IDs; IDs under an ID key are.
    assert {"unused-a.jpg", "unused-b.jpg"} <= unused
    assert "thumb.jpg" not in unused and "galleryimg.jpg" not in unused
    # #62: files.wordpress.com addresses count as the site's own uploads, from live links and settings.
    assert "sidebar.jpg" not in unused and "beach.jpg" not in unused
    assert not any("files.wordpress.com" in json.dumps(r) for r in data["tabs"].get("Broken links", []))
    # #63: file and camera names as alt text are flagged; real descriptions are not.
    acc = [r for r in data["tabs"]["Accessibility"] if r["kind"] == "Images with a file name as alt text"]
    assert len(acc) == 1 and "2 image(s)" in acc[0]["problem"] and acc[0]["priority"] == "Medium"
    assert "Lighthouse" not in acc[0]["evidence"] and "Dunes" not in acc[0]["evidence"]


def test_handled_by_host_and_chart_labels(findings, tmp_path):
    data = complete(findings)
    data["area_status"] = {"Security and server": "Handled by host", "Plugins": "Not applicable",
                           "Store and media": "Not checked"}
    data["tabs"]["Security and server"] = []
    f = tmp_path / "f.json"
    f.write_text(json.dumps(data))
    wb_path = tmp_path / "w.xlsx"
    run("build_workbook.py", f, wb_path)
    ws = load_workbook(wb_path)["Scorecard"]
    rows = {ws.cell(r, 1).value: r for r in range(16, 26)}
    sec = rows["Security and server"]
    assert '"Checked"' in ws.cell(sec, 6).value and '"Partly checked"' in ws.cell(sec, 6).value
    label = ws.cell(sec, 14).value
    # #68: each status gets its own label.
    for words in ("(not checked)", "(not applicable)", "(handled by host)", "(nothing to fix)"):
        assert words in label
    assert summarize({t: v for t, v in data["tabs"].items()}, data["area_status"])["score"] == \
        summarize({t: v for t, v in data["tabs"].items() if t != "Security and server"},
                  {**data["area_status"], "Security and server": "Not applicable"})["score"]


# --- 1.4.0 ---------------------------------------------------------------------------------

def connection_content():
    site = "https://tiny.wordpress.com"
    up = site + "/wp-content/uploads/2020/01/"
    return {
        "site": {"url": site, "title": "Tiny"},
        "items": [
            {"id": 1, "type": "page", "title": "Home", "slug": "home", "link": site + "/",
             "content": '<a href="/about/">About</a><img class="wp-image-11" src="%sphoto.jpg" alt="Harbour">' % up},
            {"id": 2, "type": "page", "title": "About", "slug": "about", "link": site + "/about/", "content": "Hi",
             "featured_media": 12},
            {"id": 3, "type": "page", "title": "Old page", "slug": "old-page", "link": site + "/old-page/", "content": "x"},
            {"id": 4, "type": "post", "title": "Draft", "slug": "draft", "link": site + "/?p=4", "status": "draft",
             "content": "y", "date": "2019-05-01 10:00:00"},
        ],
        "media": [{"id": n, "url": up + f, "title": f, "alt": ""} for n, f in
                  ((11, "photo.jpg"), (12, "thumb.jpg"), (13, "logo.png"), (14, "unused.jpg"))],
        "menus": [{"name": "Primary", "items": [{"title": "Home", "object_id": 1}, {"title": "About", "object_id": 2}]}],
    }


def test_connection_to_export_and_used_media(tmp_path):
    c = tmp_path / "content.json"
    c.write_text(json.dumps(connection_content()))
    xml = tmp_path / "site.xml"
    run("connection_to_export.py", c, "--out", xml)
    out = tmp_path / "f.json"
    run("analyze_export.py", xml, "--out", out, "--used-media", "13")
    data = json.loads(out.read_text())
    unused = {r["item"] for r in data["tabs"].get("Unused media", [])}
    assert "unused.jpg" in unused
    assert not {"photo.jpg", "thumb.jpg", "logo.png"} & unused   # content, featured image, --used-media
    unlinked = json.dumps(data["tabs"].get("Unlinked pages", []))
    assert "Old page" in unlinked and '"About"' not in unlinked     # menus came through
    assert any("Draft" in r["item"] for r in data["tabs"].get("Drafts and private", []))
    bad = subprocess.run([sys.executable, "-I", str(SCRIPTS / "analyze_export.py"), xml, "--out", out,
                          "--used-media", "logo"], capture_output=True, text=True)
    assert bad.returncode and "media IDs" in bad.stderr


def test_find_audits_skips_earlier_audits(findings, tmp_path):
    f = tmp_path / "f.json"
    f.write_text(json.dumps(complete(findings)))
    (tmp_path / "Earlier audits").mkdir()
    old = tmp_path / "Earlier audits" / "Site site cleanup audit 2027-01-01.xlsx"
    new = tmp_path / "Site site cleanup audit 2026-12-26.xlsx"
    run("build_workbook.py", f, old)
    run("build_workbook.py", f, new)
    out = run("find_audits.py", old, new).stdout
    assert "Work from: Site site cleanup audit 2026-12-26.xlsx" in out and "Skipped 1 file" in out


def test_start_fresh_keeps_history_and_site_notes(findings, tmp_path):
    data = complete(findings)
    f = tmp_path / "f.json"
    f.write_text(json.dumps(data))
    old = tmp_path / "old.xlsx"
    run("build_workbook.py", f, old)
    from build_workbook import HEADER
    wb = load_workbook(old)
    for c, v in enumerate(("2026-11-01", 60, "D"), 1):   # an earlier check, so the trend has two points
        wb["History"].cell(HEADER + 2, c).value = v
    wb.save(old)
    data["site_notes"] = ["Dormant or nearly empty: the grade says little about this site"]
    data["audit_date"] = "2026-12-26"
    f.write_text(json.dumps(data))
    new = tmp_path / "new.xlsx"
    out = run("build_workbook.py", f, new, "--keep-history", old).stdout
    assert "Fresh start" in out
    wb = load_workbook(new)
    rows = [[c.value for c in r] for r in wb["History"].iter_rows(min_row=HEADER + 1) if r[0].value]
    assert len(rows) >= 2 and rows[-1][6] == "Fresh start"
    sc = wb["Scorecard"]
    assert "Dormant" in str(sc["C4"].value) and "C4:I5" in [str(m) for m in sc.merged_cells.ranges]
    assert len(charts_in(new)) == 2                                  # the trend chart carries on
    bad = dict(data, site_notes="not a list")
    f.write_text(json.dumps(bad))
    r = subprocess.run([sys.executable, "-I", str(SCRIPTS / "build_workbook.py"), f, tmp_path / "x.xlsx"],
                       capture_output=True, text=True)
    assert r.returncode and "site_notes" in (r.stderr + r.stdout)


# --- 1.5.0 ---------------------------------------------------------------------------------

RELEASE_FIXTURES = sorted((FIXTURES / "releases").glob("*.xlsx"))


def test_release_fixtures_are_there():
    """Without them the test below runs nothing and still passes."""
    made = {p.stem.rsplit(" ", 1)[-1] for p in RELEASE_FIXTURES}
    assert {"1.2.0", "1.3.0", "1.4.0", "1.5.0", "1.6.0", "1.7.0", "1.7.1", "1.8.0", "1.9.1"} <= made, f"missing fixtures: {made}"


@pytest.mark.parametrize("old", RELEASE_FIXTURES, ids=lambda p: p.stem.rsplit(" ", 1)[-1])
def test_earlier_release_spreadsheets_keep_working(old, findings, tmp_path):
    """#81: a spreadsheet made by any earlier 1.x release, with a fix ticked, goes through every task."""
    import shutil
    book = tmp_path / old.name
    shutil.copy(old, book)
    found = json.loads(run("find_audits.py", book, "--json").stdout)
    assert found["use"] == str(book) and found["files"][0]["layout"] == "current"
    listed = run("record_fixes.py", "list", book, "--search", "Coupon").stdout
    listed = [json.loads(line) for line in listed.splitlines()]
    assert listed and not any(r["tab"] == "Store and media" for r in listed)   # the ticked row isn't offered again
    report = tmp_path / "p.json"
    run("progress_report.py", book, "--out", report)
    assert json.loads(report.read_text())["fixed_in_period"] >= 1
    month2 = complete(json.loads(json.dumps(findings)), "2026-12-20")
    month2["tabs"]["Store and media"] = [x for x in month2["tabs"]["Store and media"] if "FREE100" not in x["item"]]
    f2, merged = tmp_path / "f2.json", tmp_path / "merged.json"
    f2.write_text(json.dumps(month2))
    p = run("update_workbook.py", book, f2, merged, "--resolved", "archive")
    assert "resolved: 1" in p.stdout
    data = json.loads(merged.read_text())
    assert data["archive"][0]["owner"] == "Office manager"           # owners and dates survive
    assert data["archive"][0]["date_fixed"] == "2026-12-10"
    new = tmp_path / "new.xlsx"
    run("build_workbook.py", merged, new)
    wb = load_workbook(new)
    dates = [r[0] for r in wb["History"].iter_rows(min_row=5, values_only=True) if r[0]]
    assert dates == ["2026-12-01", "2026-12-20"] and wb.properties.version == VERSION
    assert len(charts_in(new)) == 2
    summary = json.loads(run("find_audits.py", "summary", tmp_path, "--json").stdout)
    assert any(isinstance(s["score"], int) for s in summary)


def stale_export(tmp_path):
    site = "https://club.example.org"
    def item(pid, title, slug, ptype, content, status="publish", date="2026-01-01 10:00:00", extra=""):
        return (f"<item><title>{title}</title><link>{site}/{slug}/</link>"
                f"<content:encoded><![CDATA[{content}]]></content:encoded><excerpt:encoded><![CDATA[]]></excerpt:encoded>"
                f"<wp:post_id>{pid}</wp:post_id><wp:post_date>{date}</wp:post_date><wp:post_modified>{date}</wp:post_modified>"
                f"<wp:post_name>{slug}</wp:post_name><wp:status>{status}</wp:status><wp:post_parent>0</wp:post_parent>"
                f"<wp:post_type>{ptype}</wp:post_type>{extra}</item>")
    def comment(approved, ctype=""):
        return (f"<wp:comment><wp:comment_author><![CDATA[Somebody Private]]></wp:comment_author>"
                f"<wp:comment_author_email>someone@example.net</wp:comment_author_email>"
                f"<wp:comment_date>2026-02-01 10:00:00</wp:comment_date><wp:comment_content><![CDATA[secret words]]></wp:comment_content>"
                f"<wp:comment_approved>{approved}</wp:comment_approved><wp:comment_type>{ctype}</wp:comment_type></wp:comment>")
    meta = lambda k, v: f"<wp:postmeta><wp:meta_key>{k}</wp:meta_key><wp:meta_value><![CDATA[{v}]]></wp:meta_value></wp:postmeta>"
    out = '<a href="https://gone.example.com/report">report</a> <a href="https://gone.example.com/report">again</a>'
    items = [
        item(1, "Home", "home", "page", f'<a href="/new/">New</a> <a href="/schedule-2019/">2019</a> {out}').replace(f"{site}/home/", f"{site}/"),
        item(2, "New site", "new", "page", "<p>We're working on a new site. Coming soon!</p>"),
        item(3, "Schedule 2019", "schedule-2019", "page", "<p>Old dates</p>"),
        item(4, "Spring fair", "spring-fair", "tribe_events", "<p>Fair</p>", extra=meta("_EventEndDate", "2020-05-01 17:00:00")),
        item(5, "Autumn fair", "autumn-fair", "tribe_events", "<p>Fair</p>", extra=meta("_EventEndDate", "2099-10-01 17:00:00")),
        item(6, "Old news", "old-news", "post", '<a href="https://other.example.com/x">x</a>', date="2015-03-01 10:00:00",
             extra="<wp:comment_status>open</wp:comment_status>" + comment("1") + comment("0") + comment("spam") + comment("1", "pingback")),
        item(7, "Recent news", "recent-news", "post", "<p>Hi</p>", date="2026-11-01 10:00:00",
             extra="<wp:comment_status>open</wp:comment_status>"),
    ]
    xml = ('<?xml version="1.0"?><rss version="2.0" xmlns:excerpt="http://wordpress.org/export/1.2/excerpt/" '
           'xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:wp="http://wordpress.org/export/1.2/">'
           f'<channel><title>Club</title><pubDate>Sat, 26 Dec 2026 00:00:00 +0000</pubDate>'
           f'<wp:base_site_url>{site}</wp:base_site_url><wp:base_blog_url>{site}</wp:base_blog_url>'
           + "".join(items) + "</channel></rss>")
    path = tmp_path / "club.xml"
    path.write_text(xml)
    return path


def test_outside_links_comments_and_stale_content(tmp_path):
    out = tmp_path / "f.json"
    run("analyze_export.py", stale_export(tmp_path), "--out", out)
    data = json.loads(out.read_text())
    text = json.dumps(data)
    assert "Somebody Private" not in text and "someone@example.net" not in text and "secret words" not in text
    links = data["facts"]["outside_links"]                            # #64
    assert links["total"] == 2 and links["links"][0] == {"url": "https://gone.example.com/report", "uses": 1, "pages": ["Home"]}
    assert data["facts"]["comments"] == {"approved": 1, "waiting": 1, "spam": 1, "pingbacks": 1}   # #51
    kinds = {r["kind"]: r for rows_ in data["tabs"].values() for r in rows_}
    assert "Comments open on old posts" in kinds and "Old news" in kinds["Comments open on old posts"]["evidence"]
    assert "Recent news" not in kinds["Comments open on old posts"]["evidence"]
    assert "Comments waiting for review" in kinds
    stale = {r["kind"]: r for r in data["tabs"]["Broken links"]}      # #52
    assert stale["Placeholder or 'coming soon' pages"]["item"] == "New site"
    assert "1 past event" in stale["Past events still published"]["item"]
    assert stale["Pages titled with a past year"]["item"] == "Schedule 2019"


def test_sites_summary(findings, tmp_path):
    """#70: the latest audit per site, scored, skipping Earlier audits."""
    for site, day_ in (("one.example.org", "2026-12-01"), ("two.example.org", "2026-11-01")):
        d = complete(json.loads(json.dumps(findings)), day_)
        d["site"] = f"https://{site}"
        if site.startswith("one"):
            d["site_notes"] = ["Dormant or nearly empty: the grade says little about this site"]
        f = tmp_path / f"{site}.json"
        f.write_text(json.dumps(d))
        (tmp_path / site / "Earlier audits").mkdir(parents=True)
        run("build_workbook.py", f, tmp_path / site / f"{site.split('.')[0]} site cleanup audit {day_}.xlsx")
        run("build_workbook.py", f, tmp_path / site / "Earlier audits" / f"{site.split('.')[0]} site cleanup audit 2027-01-01.xlsx")
    res = json.loads(run("find_audits.py", "summary", tmp_path / "one.example.org", tmp_path / "two.example.org", "--json").stdout)
    assert [r["date"] for r in res] == ["2026-12-01", "2026-11-01"] and all(r["other_copies"] == 0 for r in res)
    built = load_workbook(tmp_path / "one.example.org" / "one site cleanup audit 2026-12-01.xlsx")
    from build_workbook import SCORE
    assert res[0]["grade"] and res[0]["due"].startswith("due") and "Dormant" in res[0]["note"]
    out = tmp_path / "summary.xlsx"
    run("find_audits.py", "summary", tmp_path / "one.example.org", tmp_path / "two.example.org", "--out", out)
    assert load_workbook(out)["Sites"]["A5"].value == res[0]["site"]


def test_instructions_mention_every_script_and_reference():
    """#81: a script or reference the instructions never mention is invisible to the assistant."""
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    text += "".join(p.read_text(encoding="utf-8") for p in (SKILL / "references").glob("*.md"))
    helpers = {"wp_audit_common.py", "openpyxl_bundle.py"}  # used by the other scripts
    for p in (SKILL / "scripts").glob("*.py"):
        if p.name not in helpers:
            assert p.name in text, f"{p.name} isn't mentioned in SKILL.md or a reference"
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    for p in (SKILL / "references").glob("*.md"):
        if True:
            assert f"references/{p.name}" in text, f"references/{p.name} isn't pointed to"
    if len(skill) > 19500:
        import warnings
        warnings.warn(f"SKILL.md is {len(skill)} characters, close to Copilot's 20,000 limit: move text to references")


# --- 1.6.0 ---------------------------------------------------------------------------------

def test_limited_scores(findings, tmp_path):
    """#86: a score from too little of the site says so, beside it and in the summaries."""
    from wp_audit_common import limited
    full = {t: "Checked" for t in TABS}
    assert limited(full) == ""
    assert limited({**full, "Security and server": "Handled by host"}) == ""
    assert "security not checked" in limited({**full, "Security and server": "Not checked"})
    few = {t: "Not checked" for t in TABS}
    few.update({"Unlinked pages": "Partly checked", "Broken links": "Partly checked", "Security and server": "Checked"})
    assert limited(few).startswith("3 of 10 areas graded")
    assert "outside review" in limited(full, outside=True)
    data = complete(json.loads(json.dumps(findings)))        # Security and server is Not checked here
    f = tmp_path / "f.json"
    f.write_text(json.dumps(data))
    book = tmp_path / "Example site cleanup audit 2026-12-01.xlsx"
    run("build_workbook.py", f, book)
    assert str(load_workbook(book)["Scorecard"]["C4"].value).startswith("Limited: security not checked")
    report = tmp_path / "p.json"
    run("progress_report.py", book, "--out", report)
    assert "security not checked" in json.loads(report.read_text())["limited"]
    summary = json.loads(run("find_audits.py", "summary", tmp_path, "--json").stdout)
    assert "security not checked" in summary[0]["limited"]


def test_verify_fails_when_summary_and_priorities_disagree(findings, tmp_path):
    """#90: a High problem with no High step, or steps out of order, stops delivery."""
    data = complete(json.loads(json.dumps(findings)))
    data["summary"] = [s for s in data["summary"] if s.get("tab") != "Accessibility"]
    f, book = tmp_path / "f.json", tmp_path / "a.xlsx"
    f.write_text(json.dumps(data))
    run("build_workbook.py", f, book)                        # a draft still builds, with a warning
    p = subprocess.run([sys.executable, "-I", str(SCRIPTS / "build_workbook.py"), "--verify", f, book],
                       capture_output=True, text=True)
    assert p.returncode and "Accessibility has High rows" in p.stderr
    data = complete(json.loads(json.dumps(findings)))
    data["summary"].insert(1, {"priority": "Low", "action": "Tidy the drafts.", "why": "Clutter.", "tab": "Drafts and private"})
    f.write_text(json.dumps(data))
    run("build_workbook.py", f, book)
    p = subprocess.run([sys.executable, "-I", str(SCRIPTS / "build_workbook.py"), "--verify", f, book],
                       capture_output=True, text=True)
    assert p.returncode and "aren't in priority order" in p.stderr


def test_passed_checks_warned(findings, tmp_path):
    """#91: passes belong on What was checked."""
    data = complete(json.loads(json.dumps(findings)))
    data["tabs"]["Other checks"] = [{"priority": "Info", "item": "Legal pages", "link": "", "problem": "Present.",
                                     "fix": "-", "evidence": "-", "kind": "Passed check"}]
    f = tmp_path / "f.json"
    f.write_text(json.dumps(data))
    assert "record a check that passed" in run("build_workbook.py", f, tmp_path / "a.xlsx").stdout


def leftover_export(tmp_path, unused=0, more=()):
    site = "https://blog.example.org"
    def item(pid, title, slug, ptype, content, extra="", when="2026-06-01"):
        return (f"<item><title>{title}</title><link>{site}/{slug}/</link>"
                f"<content:encoded><![CDATA[{content}]]></content:encoded><excerpt:encoded><![CDATA[]]></excerpt:encoded>"
                f"<wp:post_id>{pid}</wp:post_id><wp:post_date>{when} 10:00:00</wp:post_date>"
                f"<wp:post_modified>2026-06-01 10:00:00</wp:post_modified><wp:post_name>{slug}</wp:post_name>"
                f"<wp:status>publish</wp:status><wp:post_parent>0</wp:post_parent><wp:post_type>{ptype}</wp:post_type>{extra}</item>")
    meta = lambda k, v: f"<wp:postmeta><wp:meta_key>{k}</wp:meta_key><wp:meta_value><![CDATA[{v}]]></wp:meta_value></wp:postmeta>"
    para = "This paragraph explains the feature in enough words to count as a real paragraph of text on the page."
    items = [
        item(1, "Home", "home", "page",
             '<a href="http://server01:8080/files/a.docx">a</a> <a href="/old-post/">x</a> <a href="/request-access/">r</a>'
             ' <a href="/black-friday-deals/">bf</a> <a href="/features/">f</a> <a href="/about/">ab</a>'
             f' <a href="{site}/Lists/Posts/Post.aspx?ID=3">old</a> <a href="https://plus.google.com/+me">g+</a>'
             ' <a href="#">Buy now</a> <a href="#" role="button">menu</a>').replace(f"{site}/home/", f"{site}/"),
        item(2, "Old post", "old-post", "post", '<a href="http://192.168.1.20/report.pdf">report</a>'),
        item(3, "Request access", "request-access", "page", "<p>Please fill out the form below to request access.</p>"),
        item(4, "Black Friday deals", "black-friday-deals", "page", "<p>Deals start now!</p>"),
        item(5, "Features", "features", "page", f"<h2>Speed</h2><p>{para}</p><h2>Security</h2><p>{para}</p>"),
        item(6, "About", "about", "page", "<p>Hello {Company Name}, welcome.</p>",
             extra=meta("_yoast_wpseo_title", "About us - 2019 edition")),
    ]
    up = site + "/wp-content/uploads/"
    items += [item(1000 + n, f"pic{n}", f"pic{n}", "attachment", "",
                   extra=f"<wp:attachment_url>{up}20{20 + n % 3}/0{1 + n % 2}/pic{n}.jpg</wp:attachment_url>")
              for n in range(unused)]
    items += [item(*m[:5], **m[5]) if len(m) > 5 else item(*m) for m in more]
    xml = ('<?xml version="1.0"?><rss version="2.0" xmlns:excerpt="http://wordpress.org/export/1.2/excerpt/" '
           'xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:wp="http://wordpress.org/export/1.2/">'
           f'<channel><title>Blog</title><pubDate>Mon, 28 Dec 2026 00:00:00 +0000</pubDate>'
           f'<wp:base_site_url>{site}</wp:base_site_url><wp:base_blog_url>{site}</wp:base_blog_url>'
           + "".join(items) + "</channel></rss>")
    path = tmp_path / "blog.xml"
    path.write_text(xml)
    return path


def test_old_platform_links_and_page_text(tmp_path):
    """#85 and #87."""
    out = tmp_path / "f.json"
    run("analyze_export.py", leftover_export(tmp_path), "--out", out)
    rows_ = json.loads(out.read_text())["tabs"]["Broken links"]
    by = {}
    for r in rows_:
        by.setdefault(r["kind"], []).append(r)
    hosts = {r["item"] for r in by["Links to an internal server name"]}
    assert hosts == {"Links to server01", "Links to 192.168.1.20"}
    assert by["Links using another platform's addresses"][0]["item"] in ("Links using '.aspx' addresses", "Links using '/lists/' addresses")
    assert "plus.google.com" in by["Links to services that have closed"][0]["problem"]
    assert by["Links or buttons with no address"][0]["item"] == "Home"
    assert "1 link(s)" in by["Links or buttons with no address"][0]["problem"]       # the role=button toggle is left out
    assert by["Template placeholder left in the text"][0]["item"] == "About"
    assert by["Seasonal sale pages to check"][0]["item"] == "Black Friday deals"
    assert by["Pages that mention a form but have none"][0]["item"] == "Request access"
    assert by["Same text under two headings"][0]["item"] == "Features"
    assert by["Pages titled with a past year"][0]["item"] == "About"                   # from the SEO title


def test_grouped_unused_media(findings, tmp_path):
    """#92: over 100 unused files are grouped by folder, with the full list in a CSV; a re-check combines old rows."""
    small = tmp_path / "small.json"
    run("analyze_export.py", leftover_export(tmp_path, unused=20), "--out", small)
    assert len(json.loads(small.read_text())["tabs"]["Unused media"]) == 20
    out = tmp_path / "f.json"
    run("analyze_export.py", leftover_export(tmp_path, unused=150), "--out", out)
    data = json.loads(out.read_text())
    groups = data["tabs"]["Unused media"]
    assert len(groups) == 6 and sum(int(r["problem"].split()[0]) for r in groups) == 150
    assert len(data["facts"]["unused_media_all"]) == 150
    data = complete(data)
    data["tabs"].setdefault("Accessibility", [])
    data["summary"] = [{"priority": "Medium", "action": "Fix the broken links.", "why": "Dead ends.", "tab": "Broken links"},
                       {"priority": "Low", "action": "Review possibly unused media.", "why": "Clutter.", "tab": "Unused media"}]
    f = tmp_path / "g.json"
    f.write_text(json.dumps(data))
    book = tmp_path / "Blog site cleanup audit 2026-12-28.xlsx"
    run("build_workbook.py", f, book)
    csv_path = tmp_path / "Blog unused media 2026-12-28.csv"
    assert csv_path.exists() and len(csv_path.read_text(encoding="utf-8-sig").splitlines()) == 151
    # A spreadsheet from before grouping, with one row per file, re-checked against grouped findings.
    old = complete(json.loads(small.read_text()))
    old["summary"] = data["summary"]
    fo = tmp_path / "o.json"
    fo.write_text(json.dumps(old))
    before = tmp_path / "Blog site cleanup audit 2026-11-28.xlsx"
    run("build_workbook.py", fo, before)
    merged = tmp_path / "m.json"
    p = run("update_workbook.py", before, f, merged, "--resolved", "archive")
    assert "combined into one row: 20" in p.stdout and not json.loads(merged.read_text()).get("archive")


def test_public_list_items_and_site_names(tmp_path):
    """#84 and #93."""
    from find_audits import display_name
    assert display_name("https://www.sympmarc.com/")[0] == "sympmarc.com"
    assert display_name("Brownell Library (brownell-libraryri.org)")[0] == "Brownell Library (brownell-libraryri.org)"
    assert display_name("mdapersonal.wordpress.com (Entropy Must Increase)")[0] == "Entropy Must Increase (mdapersonal.wordpress.com)"
    content = {"site": {"url": "https://tiny.example.org"},
               "items": [{"id": 5, "type": "page", "link": "https://tiny.example.org/about/", "slug": "about",
                          "title": {"rendered": "About"}, "content": {"rendered": "<p>Hi</p>"},
                          "modified": "2021-03-04T10:00:00", "date": "2020-01-01T09:00:00"}]}
    c = tmp_path / "c.json"
    c.write_text(json.dumps(content))
    xml = tmp_path / "s.xml"
    run("connection_to_export.py", c, "--out", xml)
    text = xml.read_text()
    assert "<title>About</title>" in text and "2021-03-04 10:00:00" in text


# --- 1.7.0 ---------------------------------------------------------------

def test_unreadable_mistyped_and_example_links_and_old_post_leads(tmp_path):
    """#96, #101, #104, #105."""
    up = "https://blog.example.org/wp-content/uploads/2012/09/"
    more = [
        (20, "Coming Soon: Caching", "coming-soon-caching", "post",
         '<p>What is lorem ipsum?</p><a href="http://[your blog URL]/wp-admin/">tools</a> '
         '<a href="http://twitter/com/pat">@pat</a> <a href="http://servername/sites/a">example</a>', {"when": "2019-03-01"}),
        (21, "Coming soon", "coming-soon", "page", "<p>We are working on our new site.</p>"),
        (22, "i_0e.t_liveid_0003bffd870ea14f@live.com_SThumb", "thumb", "attachment", "",
         {"extra": f"<wp:attachment_url>{up}i_0e.t_liveid_0003bffd870ea14f@live.com_SThumb.jpg</wp:attachment_url>"}),
    ]
    out = tmp_path / "f.json"
    run("analyze_export.py", leftover_export(tmp_path, more=more), "--out", out)   # #96: no crash
    tabs = json.loads(out.read_text())["tabs"]
    by = {}
    for t, rs in tabs.items():
        for r in rs:
            by.setdefault(r["kind"], []).append(r)
    assert by["Links whose address can't be read"][0]["priority"] == "Low"
    assert by["Mistyped links to well-known sites"][0]["priority"] == "Medium"
    assert by["Example server names in links"][0]["item"] == "Links to servername"
    assert {r["item"] for r in by["Links to an internal server name"]} == {"Links to server01", "Links to 192.168.1.20"}
    held = {r["item"]: r["priority"] for r in by["Placeholder or 'coming soon' pages"]}
    assert held == {"Coming Soon: Caching": "Low", "Coming soon": "Medium"}             # old post vs page
    assert by["Live Writer codes in file names"][0]["priority"] == "Info"
    assert "Email addresses in file names" not in by
    assert "0003bffd870ea14f" not in out.read_text()                                     # still hidden


def test_recheck_matches_reworded_rows(findings, tmp_path):
    """#97: same page with new wording or an address changed by a slug edit keeps its First found; shared links don't."""
    old = complete(json.loads(json.dumps(findings)))
    old["tabs"]["Plugins"] = [
        {"priority": "Low", "item": "Update waiting: Jetpack 16.5.3", "link": "https://www.example.org/wp-admin/plugins.php",
         "problem": "An update is waiting.", "fix": "Update.", "evidence": "List", "kind": "Plugin updates waiting"},
        {"priority": "Low", "item": "XRDS-Simple", "link": "https://www.example.org/wp-admin/plugins.php",
         "problem": "Old plugin.", "fix": "Delete.", "evidence": "List", "kind": "Obsolete plugins"}]
    old["tabs"]["Store and media"].append(
        {"priority": "Low", "item": "Demo.zip", "link": "https://www.example.org/wp-content/uploads/Demo.zip",
         "problem": "Zip file in uploads that anyone can download.", "fix": "Check it.", "evidence": "Export",
         "kind": "Zip files", "owner": "Pat", "first_found": "2026-11-01"})
    old["tabs"]["Accessibility"].append(
        {"priority": "Medium", "item": "Part 14 &ndash; Misc", "link": "https://www.example.org/2010/part-14-%e2%80%93-misc/",
         "problem": "1 table(s) without header cells.", "fix": "Add headers.", "evidence": "Export",
         "kind": "Tables without header cells", "first_found": "2026-11-01"})
    f, book, m = tmp_path / "f.json", tmp_path / "old.xlsx", tmp_path / "m.json"
    f.write_text(json.dumps(old))
    run("build_workbook.py", f, book)
    new = complete(json.loads(json.dumps(findings)), "2026-12-15")
    new["tabs"]["Plugins"] = [{"priority": "Low", "item": "XRDS-Simple", "link": "https://www.example.org/wp-admin/plugins.php",
                               "problem": "Old plugin.", "fix": "Delete.", "evidence": "List", "kind": "Obsolete plugins"}]
    new["tabs"]["Store and media"].append(
        {"priority": "Low", "item": "Demo.zip", "link": "https://www.example.org/wp-content/uploads/Demo.zip",
         "problem": "Data file or archive that anyone with the address can download.", "fix": "Check it.",
         "evidence": "Export", "kind": "Data files or archives anyone can download"})
    new["tabs"]["Accessibility"].append(
        {"priority": "Medium", "item": "Part 14 - Misc", "link": "https://www.example.org/2010/part-14-misc/",
         "problem": "1 table(s) without header cells.", "fix": "Add headers.", "evidence": "Export",
         "kind": "Tables without header cells"})
    f.write_text(json.dumps(new))
    said = run("update_workbook.py", book, f, m, "--resolved", "archive").stdout
    assert "matched after rewording: 2" in said and "resolved: 1" in said    # only the Jetpack update is resolved
    data = json.loads(m.read_text())
    zips = [r for r in data["tabs"]["Store and media"] if r["item"] == "Demo.zip"]
    assert zips[0]["first_found"] == "2026-11-01" and zips[0]["owner"] == "Pat"
    part = [r for r in data["tabs"]["Accessibility"] if r["item"] == "Part 14 - Misc"]
    assert part[0]["first_found"] == "2026-11-01"
    assert [a["item"] for a in data["archive"]] == ["Update waiting: Jetpack 16.5.3"]


def test_work_done_unchanged_by_archiving(findings, tmp_path):
    """#99: archiving ticked rows keeps Work done the same, in Python and in the Scorecard formula."""
    row = lambda n, done: {"priority": "Medium", "item": f"Page {n}", "kind": "Vague links", "done": done}
    ticked = {"Accessibility": [row(1, True), row(2, True), row(3, False)]}
    archived = {"Accessibility": [row(3, False)]}
    arch = [{"tab": "Accessibility", "priority": "Medium", "item": f"Page {n}", "kind": "Vague links"} for n in (1, 2)]
    assert summarize(ticked, {})["work_done"] == summarize(archived, {}, arch)["work_done"] == 67
    if not shutil.which("soffice"):
        return
    data = complete(findings)
    data["tabs"] = {t: [] for t in TABS}
    data["tabs"]["Accessibility"] = [dict(row(3, False), link="", problem="1 vague link(s).", fix="Fix.", evidence="E")]
    data["summary"] = [{"priority": "Medium", "action": "Fix vague links.", "why": "Clarity.", "tab": "Accessibility"}]
    data["archive"] = [dict(a, link="", problem="1 vague link(s).", archived="2026-12-15", how="Ticked done") for a in arch]
    f, book = tmp_path / "f.json", tmp_path / "a.xlsx"
    f.write_text(json.dumps(data))
    run("build_workbook.py", f, book)
    out = tmp_path / "rc"
    subprocess.run(["soffice", "--headless", "--convert-to", "xlsx", "--outdir", str(out), str(book)],
                   check=True, capture_output=True)
    sc = load_workbook(out / book.name, data_only=True)["Scorecard"]
    work = next(sc.cell(n, 2).value for n in range(1, 20) if sc.cell(n, 1).value == "Work done")
    assert work == "67%"


def test_keep_ticks_when_rebuilding(findings, tmp_path):
    """#103: rebuilding today's file with --keep-ticks carries over ticks, owners and notes by what rows say."""
    data = complete(findings)
    f, book = tmp_path / "f.json", tmp_path / "Example site cleanup audit 2026-12-01.xlsx"
    f.write_text(json.dumps(data))
    run("build_workbook.py", f, book)
    first = data["tabs"]["Broken links"][0]
    fixes = tmp_path / "fixes.json"
    fixes.write_text(json.dumps([{"tab": "Summary", "row": 5, "date": "2026-12-01", "note": "Backup checked"},
                                 {"tab": "Broken links", "row": 5, "date": "2026-12-01", "note": "Link fixed"}]))
    run("record_fixes.py", "apply", book, fixes, book)
    # Add a step at the top, so every row number below it moves.
    data["summary"].insert(0, {"priority": "High", "action": "New first step.", "why": "Added mid-session."})
    f.write_text(json.dumps(data))
    said = run("build_workbook.py", f, book, "--keep-ticks", book).stdout
    assert "Kept ticks" in said
    wb = load_workbook(book)
    steps = {r[3]: r for r in wb["Summary"].iter_rows(min_row=5, values_only=True) if r[3]}
    assert steps["Confirm a recent backup."][0] == DONE and "Backup checked" in str(steps["Confirm a recent backup."][8])
    assert steps["New first step."][0] != DONE
    bl = [r for r in wb["Broken links"].iter_rows(min_row=5, values_only=True) if r[2] == first["item"]]
    assert bl[0][0] == DONE and "Link fixed" in str(bl[0][6])


# --- form responses (#95) -----------------------------------------------------------------------

def form_content():
    """A connection's content: forms of several kinds, and responses from pages with and without them."""
    ago = lambda days: f"{date.today() - timedelta(days=days)} 10:00:00"
    page = lambda pid, title, content, **more: {"id": pid, "type": "page", "title": title, "status": "publish",
                                                "link": f"https://blog.example.org/{pid}/", "content": content, **more}
    reply = lambda pid, status, days, parent, ptype="feedback": {
        "id": pid, "type": ptype, "status": status, "date": ago(days), "parent": parent,
        "title": "SECRETPERSON", "content": "secret words secret@x.org"}
    return {"site": {"url": "https://blog.example.org"}, "items": [
        page(1, "Contact", '[contact-form to="pat@mail.example.net" subject="Hi [site]"][contact-field /][/contact-form]',
             modified="2019-01-01 10:00:00"),
        page(2, "Join", '<!-- wp:jetpack/contact-form {"subject":"Join"} --><div></div><!-- /wp:jetpack/contact-form -->'),
        page(3, "Order", '<!-- wp:block {"ref":20} /-->'),
        page(4, "Thanks", "<p>The form has gone.</p>"),
        page(5, "How to", "<code>[contact-form]</code> [[contact-form]]"),
        {"id": 20, "type": "wp_block", "title": "Order form", "status": "publish", "content": '[gravityform id="1"]'},
        reply(100, "publish", 3000, 1), reply(101, "spam", 1, 1),
        reply(102, "publish", 40, 4), reply(103, "trash", 1000, 0),
        reply(104, "flamingo-spam", 400, 0, "flamingo_inbound"),
    ]}


def test_forms_and_form_responses(tmp_path):
    c, xml, out = tmp_path / "content.json", tmp_path / "site.xml", tmp_path / "f.json"
    c.write_text(json.dumps(form_content()))
    run("connection_to_export.py", c, "--out", xml)
    assert not any(s in xml.read_text() for s in ("SECRETPERSON", "secret words", "secret@x.org"))
    run("analyze_export.py", xml, "--out", out)
    data = json.loads(out.read_text())
    assert "pat@" not in out.read_text()

    counts = data["facts"]["form_responses"]
    assert counts["total"] == 5 and counts["by_status"] == {"inbox": 2, "spam": 2, "trash": 1}
    assert sum(sum(y.values()) for y in counts["by_year"].values()) == 5
    assert {s["page"]: (s["responses"], s["form_on_page"]) for s in counts["by_source"]} == {
        "Contact": (2, True), "Thanks": (1, False), "Unknown source": (1, False)}

    forms = {p["page"]: p["forms"] for p in data["facts"]["forms"]}
    assert set(forms) == {"Contact", "Join", "Order"}                 # not the code sample
    assert forms["Contact"][0]["sends_to"] == "an address set on the form (at mail.example.net)"
    assert "no address is set" in forms["Join"][0]["sends_to"]
    assert forms["Order"][0]["form"] == "Gravity Forms form"          # inside a synced pattern

    found = {(r["kind"], r["item"]): r["priority"] for r in data["tabs"]["Other checks"]}
    assert found["Forms missing from Jetpack's Forms list", "Contact"] == "Low"
    assert found["Pages with a form", "Join"] == "Info"
    assert found["Form responses with no visible form", "Form responses: Thanks"] == "Medium"
    assert found["Form responses with no visible form", "Form responses: Unknown source"] == "Medium"
    assert not any(i == "Form responses: Contact" for _, i in found)
    assert found["Old form responses kept", "2 form response(s) more than two years old"] == "Low"
    assert found["Spam arriving through forms", "1 spam form response(s) in the last 90 days"] == "Low"


def test_form_responses_by_year_and_cleanup_advice(tmp_path):
    """#95: a yearly split for the trend, CSV export before trashing, and Akismet on new spam."""
    c, xml, out = tmp_path / "content.json", tmp_path / "site.xml", tmp_path / "f.json"
    content = form_content()
    for n, (state, year) in enumerate((("publish", 2012), ("publish", 2012), ("spam", 2012), ("trash", 2013))):
        content["items"].append({"id": 200 + n, "type": "feedback", "status": state, "parent": 1,
                                 "date": f"{year}-05-01 10:00:00"})
    c.write_text(json.dumps(content))
    run("connection_to_export.py", c, "--out", xml)
    run("analyze_export.py", xml, "--out", out)
    data = json.loads(out.read_text())
    by_year = data["facts"]["form_responses"]["by_year"]
    assert by_year["2012"] == {"inbox": 2, "spam": 1, "trash": 0}
    assert by_year["2013"] == {"inbox": 0, "spam": 0, "trash": 1}
    found = {r["kind"]: r for r in data["tabs"]["Other checks"]}
    trend = found["Form responses by year"]
    assert trend["priority"] == "Info" and "2012: inbox 2, spam 1, trash 0; 2013:" in trend["evidence"]
    assert "Jetpack → Forms → Responses → Export" in found["Old form responses kept"]["fix"]
    assert "Akismet" in found["Spam arriving through forms"]["fix"]


# --- 1.7.1 -----------------------------------------------------------------

def test_find_audits_takes_a_folder(findings, tmp_path):
    f = tmp_path / "f.json"
    f.write_text(json.dumps(complete(findings)))
    site = tmp_path / "example.org"
    (site / "Earlier audits").mkdir(parents=True)
    current = site / "Example site cleanup audit 2026-12-01.xlsx"
    run("build_workbook.py", f, current)
    shutil.copy(current, site / "Earlier audits" / "Example site cleanup audit 2026-11-01.xlsx")
    (site / "~$Example site cleanup audit 2026-12-01.xlsx").write_bytes(b"lock")
    (site / "notes.txt").write_text("not a spreadsheet")
    out = json.loads(run("find_audits.py", site, "--json").stdout)
    assert out["use"] == str(current)
    assert [x["file"] for x in out["files"]] == [str(current)]  # no lock file, nothing set aside
    plain = run("find_audits.py", site).stdout
    assert "can't open" not in plain and "Skipped 1 file(s) in an 'Earlier audits' folder" in plain
    empty = tmp_path / "empty"
    empty.mkdir()
    p = run("find_audits.py", empty, check=False)
    assert p.returncode and "no .xlsx files" in p.stderr
    p = run("find_audits.py", tmp_path / "missing.xlsx", current, "--json")
    assert any("not found" in w for w in json.loads(p.stdout)["warnings"])


def test_suggest_steps_adds_missing_high_steps_in_order(findings, tmp_path):
    data = complete(findings)
    data["summary"] = [{"priority": "Low", "action": "Tidy up drafts.", "why": "Housekeeping."},
                       {"priority": "High", "action": "Confirm a recent backup.", "why": "Safety first.", "done": True},
                       {"priority": "High", "action": "Remove the FREE100 coupon.", "why": "Anyone can use it.",
                        "tab": "Store and media"}]
    f, out = tmp_path / "f.json", tmp_path / "Example site cleanup audit 2026-12-01.xlsx"
    f.write_text(json.dumps(data))
    run("build_workbook.py", f, out)
    p = run("build_workbook.py", "--verify", f, out, check=False)
    assert p.returncode and "--suggest-steps" in p.stderr
    sug = tmp_path / "suggested.json"
    printed = run("build_workbook.py", "--suggest-steps", f, sug).stdout
    assert "Added: Fix the" in printed and "on the Broken links tab" in printed and "priority order" in printed
    steps = json.loads(sug.read_text())["summary"]
    assert steps[1]["action"] == "Confirm a recent backup."  # done steps stay where they were
    open_steps = [s for s in steps if not s.get("done")]
    order = ["High", "Medium", "Low"]
    assert [order.index(s["priority"]) for s in open_steps] == sorted(order.index(s["priority"]) for s in open_steps)
    assert open_steps[0]["action"] == "Remove the FREE100 coupon."  # existing High steps come before new ones
    assert open_steps[-1]["action"] == "Tidy up drafts."
    high_tabs = {t for t, rs in findings["tabs"].items() if any(r["priority"] == "High" for r in rs)}
    assert high_tabs <= {s.get("tab") for s in open_steps if s["priority"] == "High"}
    fixed = tmp_path / "Example site cleanup audit 2026-12-01 fixed.xlsx"
    run("build_workbook.py", sug, fixed)
    assert "Complete" in run("build_workbook.py", "--verify", sug, fixed).stdout
    assert "already has" in run("build_workbook.py", "--suggest-steps", sug, tmp_path / "again.json").stdout


def test_find_audits_picks_one_file_per_site(findings, tmp_path):
    a = complete(findings)
    f = tmp_path / "f.json"
    f.write_text(json.dumps(a))
    folder = tmp_path / "audits"
    folder.mkdir()
    run("build_workbook.py", f, folder / "Example site cleanup audit 2026-12-01.xlsx")
    b = json.loads(json.dumps(a))
    b["site"] = "Other Library (other-library.org)"
    g = tmp_path / "g.json"
    g.write_text(json.dumps(b))
    run("build_workbook.py", g, folder / "Other Library site cleanup audit 2026-12-02.xlsx")
    out = json.loads(run("find_audits.py", folder, "--json").stdout)
    assert out["use"] is None
    assert set(out["use_by_site"]) == {"example.org", "other-library.org"}
    assert "2 different sites" in out["warnings"][0]
    plain = run("find_audits.py", folder).stdout
    assert "Work from, for each site:" in plain and "Work from: " not in plain


def test_convert_keeps_the_last_check(findings, tmp_path):
    data = complete(findings)
    data["previous_scores"] = {"_overall": "71 (C)", "_overall_date": "2026-11-01", "Broken links": "B"}
    data["resolved_this_check"] = 7
    f, out = tmp_path / "f.json", tmp_path / "Example site cleanup audit 2026-12-01.xlsx"
    f.write_text(json.dumps(data))
    run("build_workbook.py", f, out)
    back = tmp_path / "back.json"
    run("convert_workbook.py", out, back)
    conv = json.loads(back.read_text())
    assert conv["previous_scores"]["_overall"] == "71 (C)" and conv["previous_scores"]["_overall_date"] == "2026-11-01"
    assert conv["previous_scores"]["Broken links"] == "B" and conv["resolved_this_check"] == 7


def test_tidy_recalculated_fixes_chart_ids(findings, tmp_path):
    import zipfile
    f, out = tmp_path / "f.json", tmp_path / "Example site cleanup audit 2026-12-01.xlsx"
    f.write_text(json.dumps(complete(findings)))
    run("build_workbook.py", f, out)
    bad = tmp_path / "recalculated.xlsx"  # what LibreOffice writes: the first chart's ID is 0
    with zipfile.ZipFile(out) as src, zipfile.ZipFile(bad, "w", zipfile.ZIP_DEFLATED) as dst:
        for info in src.infolist():
            raw = src.read(info.filename)
            if info.filename == "xl/drawings/drawing1.xml":
                raw = raw.replace(b'cNvPr id="1"', b'cNvPr id="0"').replace(b'cNvPr id="2"', b'cNvPr id="1"')
            dst.writestr(info, raw)
    assert "Fixed" in run("build_workbook.py", "--tidy-recalculated", bad).stdout
    with zipfile.ZipFile(bad) as z:
        ids = re.findall(r'cNvPr id="([^"]*)"', z.read("xl/drawings/drawing1.xml").decode())
    assert ids == [str(i) for i in range(1, len(ids) + 1)] and ids
    assert "already fine" in run("build_workbook.py", "--tidy-recalculated", bad).stdout


def test_record_fixes_adds_charts_only_where_they_were(findings, tmp_path):
    from openpyxl import load_workbook
    f, made = tmp_path / "f.json", tmp_path / "Example site cleanup audit 2026-12-01.xlsx"
    f.write_text(json.dumps(complete(findings)))
    run("build_workbook.py", f, made)
    row = json.loads(run("record_fixes.py", "list", made).stdout.splitlines()[0])
    fx = tmp_path / "fx.json"
    fx.write_text(json.dumps([{"tab": row["tab"], "row": row["row"], "date": "2026-12-29"}]))
    charts = lambda p: [n for n in zipfile.ZipFile(p).namelist() if n.startswith("xl/charts/chart")]
    out = tmp_path / "with charts.xlsx"
    run("record_fixes.py", "apply", made, fx, out)
    assert charts(made) and len(charts(out)) == len(charts(made))
    plain = tmp_path / "Example site cleanup audit 2026-12-02.xlsx"  # like an earlier version's: no charts
    wb = load_workbook(made)
    wb["Scorecard"]._charts = []
    wb.save(plain)
    assert not charts(plain)
    out2 = tmp_path / "no charts.xlsx"
    p = run("record_fixes.py", "apply", plain, fx, out2, "--not-latest-ok")
    assert not charts(out2) and "no Scorecard charts" in p.stdout


# --- Real exports, trimmed and anonymized (#81) ------------------------------
REAL = FIXTURES / "real"


@pytest.mark.parametrize("name, site, tabs, comments, media, unused", [
    ("wordpress-com-export.xml", "https://mdapersonal.wordpress.com",
     {"Unlinked pages": 1, "Broken links": 1, "Other checks": 1, "Unused media": 3, "Accessibility": 6},
     {"approved": 11, "pingbacks": 1}, 22, 3),
    ("jetpack-export.xml", "https://sympmarc.com",
     {"Broken links": 13, "Unlinked pages": 4, "Drafts and private": 13, "Other checks": 2, "Store and media": 2,
      "Unused media": 40, "Accessibility": 16},
     {"approved": 19, "pingbacks": 7}, 44, 40),
])
def test_real_exports(name, site, tabs, comments, media, unused, tmp_path):
    """Known results on real exports; a change here needs a reason (#62, #67, #74 showed only in real ones)."""
    out = tmp_path / "f.json"
    run("analyze_export.py", REAL / name, "--out", out)
    d = json.loads(out.read_text())
    assert d["site"] == site
    assert {t: len(rows) for t, rows in d["tabs"].items() if rows} == tabs
    assert d["facts"]["comments"] == comments
    assert d["facts"]["media_files"] == media and len(d["facts"]["unused_media_all"] or []) in (0, unused)
    text = json.dumps(d)
    assert "files.wordpress.com" not in json.dumps(d["tabs"].get("Broken links", []))   # #62
    assert not set(re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", text)) - {"owner@example.com"}


def test_real_exports_hold_nothing_personal():
    """The fixtures are public: only placeholder addresses and documentation IPs (192.0.2.x)."""
    for f in REAL.glob("*.xml"):
        t = f.read_text(encoding="utf-8")
        emails = set(re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", t))
        assert all(e.endswith("@example.com") for e in emails), (f.name, emails - {e for e in emails if e.endswith("@example.com")})
        assert all(ip.startswith("192.0.2.") for ip in re.findall(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])", t)), f.name
        assert not re.search(r"<wp:meta_key><!\[CDATA\[(geo_|fb_|facebook_|post_to_facebook|_wpas_|_publicize_)", t), f.name
        for kind in ("feedback", "googlesitekit_email"):
            assert f"<wp:post_type><![CDATA[{kind}]]>" not in t, (f.name, kind)
        assert "Comment text removed." in t or "<wp:comment>" not in t
        for item in t.split("<item>")[1:]:   # unpublished items keep their status, never their words
            status = re.search(r"<wp:status><!\[CDATA\[([^\]]*)", item).group(1)
            kind = re.search(r"<wp:post_type><!\[CDATA\[([^\]]*)", item).group(1)
            if status not in ("publish", "inherit") and kind not in ("attachment", "nav_menu_item"):
                assert "Text removed." in item and "Unpublished item" in item, (f.name, status, kind)


def test_real_exports_have_no_logo_or_icon_settings():
    """#74: exports don't carry the site logo, site icon or header image settings, only the images."""
    t = (REAL / "jetpack-export.xml").read_text(encoding="utf-8")
    assert "_site_icon.png" in t and "cropped-" in t
    assert not re.search(r"<wp:option|site_logo|custom_logo|header_image", t)


# --- 1.8.0 ---------------------------------------------------------------------------------

def test_skill_size_report():
    """#144: the size report lists every section, adds up, and fails at Copilot's limit."""
    import importlib.util, pathlib
    spec = importlib.util.spec_from_file_location("skill_size", pathlib.Path(__file__).parent.parent / "tools" / "skill_size.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    parts = mod.sections(text)
    assert sum(n for _, n in parts) == len(text)
    assert [h for h, _ in parts][1:] == [l[3:].strip() for l in text.splitlines() if l.startswith("## ")]
    assert mod.main(["x", str(SKILL / "SKILL.md")]) == 0
    assert len(text) < 18500, "Leave room: move text to references/ (run tools/skill_size.py)"


def _tick(path, tab, word, when="2026-12-20", owner=None):
    wb = load_workbook(path)
    ws = wb[tab]
    col = {c.value: c.column for c in ws[4]}
    title = "What to do" if tab == "Summary" else "Item"
    for n in range(5, ws.max_row + 1):
        if word in str(ws.cell(n, col[title]).value or ""):
            ws.cell(n, 1).value, ws.cell(n, col["Date fixed"]).value = DONE, when
            if owner:
                ws.cell(n, col["Owner"]).value = owner
            wb.save(path)
            return n
    raise AssertionError(f"{word} not on {tab}")


def _two_audits(findings, tmp_path):
    f = tmp_path / "f.json"
    data = complete(findings, "2026-12-01")
    f.write_text(json.dumps(data))
    old = tmp_path / "Example site cleanup audit 2026-12-01.xlsx"
    run("build_workbook.py", f, old)
    data["audit_date"] = "2026-12-15"
    f.write_text(json.dumps(data))
    new = tmp_path / "Example site cleanup audit 2026-12-15.xlsx"
    run("build_workbook.py", f, new)
    return old, new


def test_merge_ticks_from_an_older_shared_copy(findings, tmp_path):
    """#128: ticks made in an older copy after a newer audit exists are found, merged, and then skipped."""
    old, new = _two_audits(findings, tmp_path)
    _tick(old, "Store and media", "FREE100", owner="Office manager")
    _tick(new, "Summary", "Confirm a recent backup")  # same number of ticks, on a different row
    changes = tmp_path / "changes.json"
    out = run("find_audits.py", "ticks", "check", new, tmp_path, "--out", changes).stdout
    report = json.loads(changes.read_text())
    assert [e["file"] for e in report["files"]] == [old.name] and "1 change" in out
    c = report["changes"][0]
    assert c["tab"] == "Store and media" and c["done"] and c["date_fixed"] == "2026-12-20" and c["owner"] == "Office manager"
    merged = tmp_path / "merged.xlsx"
    res = run("find_audits.py", "ticks", "apply", new, changes, merged).stdout
    assert "Merged 1" in res and "Recorded 1" in res
    wb = load_workbook(merged)
    ws = wb["Store and media"]
    assert ws.cell(c["row"], 1).value == DONE
    assert wb["Older files checked"].sheet_state == "hidden"
    assert run("find_audits.py", merged, "--json").returncode == 0
    # Nothing saved in the older file since: skipped next time; the older file itself is unchanged.
    again = run("find_audits.py", "ticks", "check", merged, old, "--out", changes).stdout
    assert "skipped" in again and not json.loads(changes.read_text())["changes"]
    # A rebuild of the newest keeps the record.
    f = tmp_path / "f.json"
    rebuilt = tmp_path / "rebuilt.xlsx"
    run("build_workbook.py", f, rebuilt, "--keep-ticks", merged)
    assert "Older files checked" in load_workbook(rebuilt).sheetnames


def test_merge_ticks_asks_about_set_aside_and_found_again(findings, tmp_path):
    old, new = _two_audits(findings, tmp_path)
    aside = tmp_path / "Earlier audits"
    aside.mkdir()
    moved = aside / old.name
    old.rename(moved)
    _tick(moved, "Store and media", "FREE100")
    wb = load_workbook(new)
    ws = wb["Store and media"]
    col = {c.value: c.column for c in ws[4]}
    for n in range(5, ws.max_row + 1):
        if "FREE100" in str(ws.cell(n, 3).value):
            ws.cell(n, col["Evidence"]).value = "Marked done on 2026-12-10, but still found on 2026-12-15. " + str(ws.cell(n, col["Evidence"]).value)
    wb.save(new)
    changes = tmp_path / "changes.json"
    out = run("find_audits.py", "ticks", "check", new, tmp_path, "--out", changes).stdout
    c = json.loads(changes.read_text())["changes"][0]
    assert c["set_aside"] and c["ask"] and "SET ASIDE" in out and "ASK" in out


def test_merge_ticks_skips_archived_rows(findings, tmp_path):
    """Rows the newest audit archived at a re-check are resolved there: nothing to merge, no false warning."""
    f1 = tmp_path / "f1.json"
    f1.write_text(json.dumps(complete(findings)))
    old = tmp_path / "Example site cleanup audit 2026-12-01.xlsx"
    run("build_workbook.py", f1, old)
    _tick(old, "Store and media", "FREE100")
    month2 = complete(json.loads(f1.read_text()), "2026-12-15")
    month2["tabs"]["Store and media"] = [x for x in month2["tabs"]["Store and media"] if "FREE100" not in x["item"]]
    f2, merged = tmp_path / "f2.json", tmp_path / "merged.json"
    f2.write_text(json.dumps(month2))
    run("update_workbook.py", old, f2, merged, "--resolved", "archive")
    new = tmp_path / "Example site cleanup audit 2026-12-15.xlsx"
    run("build_workbook.py", merged, new)
    changes = tmp_path / "changes.json"
    out = run("find_audits.py", "ticks", "check", new, old, "--out", changes).stdout
    assert "skipped" in out  # the re-check recorded last month's file as checked
    import time; time.sleep(1.1)
    load_workbook(old).save(old)  # someone opens and saves the old copy again
    out = run("find_audits.py", "ticks", "check", new, old, "--out", changes).stdout
    assert "nothing the newest lacks" in out  # its tick is in the newest file's Archive
    assert "more ticks" not in run("find_audits.py", tmp_path).stdout


def test_merge_ticks_ignores_other_sites(findings, tmp_path):
    old, new = _two_audits(findings, tmp_path)
    data = complete(findings, "2026-12-10")
    data["site"] = "Another site (another.example.com)"
    f = tmp_path / "other.json"
    f.write_text(json.dumps(data))
    run("build_workbook.py", f, tmp_path / "Another site cleanup audit 2026-12-10.xlsx")
    changes = tmp_path / "changes.json"
    run("find_audits.py", "ticks", "check", new, tmp_path, "--out", changes)
    assert "Another" not in changes.read_text()


def test_new_since_last_check(findings, tmp_path):
    """#139: a re-check lists what appeared since the last audit, on the Scorecard and in the progress report."""
    f1 = tmp_path / "f1.json"
    f1.write_text(json.dumps(complete(findings)))
    book1 = tmp_path / "Example site cleanup audit 2026-12-01.xlsx"
    run("build_workbook.py", f1, book1)
    assert not any("New since" in str(c.value) for row in load_workbook(book1)["Scorecard"].iter_rows() for c in row)
    month2 = complete(json.loads(f1.read_text()), "2026-12-15")
    month2["tabs"]["User accounts"] = [{"priority": "High", "item": "New admin: helper", "link": "", "problem": "An administrator account nobody mentioned.",
                                        "fix": "Check who it is.", "evidence": "Users list", "kind": "Unexpected administrator"}]
    month2["area_status"].pop("User accounts")
    f2, merged = tmp_path / "f2.json", tmp_path / "merged.json"
    f2.write_text(json.dumps(month2))
    run("update_workbook.py", book1, f2, merged, "--resolved", "archive")
    assert json.loads(merged.read_text())["older_files_checked"][0][0] == book1.name
    book2 = tmp_path / "Example site cleanup audit 2026-12-15.xlsx"
    out = run("build_workbook.py", merged, book2).stdout
    assert "New since last check: 1, 1 high (1 User accounts)" in out
    cells = [str(c.value) for row in load_workbook(book2)["Scorecard"].iter_rows() for c in row if c.value]
    assert any(c.startswith("New since last check: 1") for c in cells)
    report = tmp_path / "p.json"
    run("progress_report.py", book2, "--out", report)
    facts = json.loads(report.read_text())["new_in_period"]
    assert facts["count"] >= 1 and facts["by_area"].get("User accounts") == 1


@pytest.mark.parametrize("name,crops", [("jetpack-export.xml", 6), ("wordpress-com-export.xml", 1)])
def test_logo_and_icon_crops_are_info(name, crops, tmp_path):
    """#137: cropped-* and *_site_icon images, which exports can't show in use, are Info rows that say why."""
    out = tmp_path / "f.json"
    run("analyze_export.py", REAL / name, "--out", out)
    rows = json.loads(out.read_text())["tabs"]["Unused media"]
    info = [r for r in rows if r["kind"] == "Probably the logo, icon or header image"]
    assert len(info) == crops and all(r["priority"] == "Info" for r in info)
    assert all(re.search(r"cropped-|_site_icon", r["item"]) for r in info)
    assert not any(re.search(r"cropped-|_site_icon", r["item"]) for r in rows if r["priority"] != "Info")


def test_export_check_old_and_other_site(tmp_path):
    """#140: an old export, or one from another site, is flagged before the audit is built on it."""
    old = tmp_path / "old.xml"
    old.write_text((FIXTURES / "sample-export.xml").read_text().replace(
        "<pubDate>Thu, 17 Dec 2026 00:00:00 +0000</pubDate>", "<pubDate>Mon, 02 Mar 2026 00:00:00 +0000</pubDate>", 1))
    out = tmp_path / "f.json"
    res = run("analyze_export.py", old, "--out", out, "--expect-site", "https://www.another.example.com").stdout
    warns = json.loads(out.read_text())["warnings"]
    assert any("days ago (2026-03-02)" in w for w in warns)
    assert any("earlier audits are for https://www.another.example.com" in w for w in warns)
    assert "WARNING: The export was made" in res
    run("analyze_export.py", FIXTURES / "sample-export.xml", "--out", out, "--expect-site", "example.org")
    assert not any("earlier audits are for" in w for w in json.loads(out.read_text())["warnings"])


def test_plugin_checks(findings, tmp_path):
    """#109-#116: stale plugins and themes, PHP upgrade leads, inactive verdicts, orphan blocks, leftovers."""
    findings["facts"]["blocks_to_compare_with_active_plugins"] = [
        {"namespace": "coblocks", "pages": 2, "blocks": ["accordion"], "examples": ["https://www.example.org/about/"]},
        {"namespace": "jetpack", "pages": 1, "blocks": ["contact-form"], "examples": ["https://www.example.org/"]}]
    findings["facts"]["shortcodes_to_compare_with_active_plugins"] = [
        {"shortcode": "oldslider", "pages": 1, "examples": ["https://www.example.org/history/"]}]
    plugins = {
        "site": {"wp_version": "6.9", "php_version": "7.4", "php_target": "8.3", "php_upgrade": "scheduled"},
        "plugins": [
            {"name": "Gravity Forms", "slug": "gravityforms", "active": True, "version": "1.9.1.2",
             "wporg": {"last_updated": "2016-05-01", "tested": "4.5"}},
            {"name": "Jetpack", "slug": "jetpack", "active": True, "wporg": {"last_updated": "2026-12-01", "tested": "6.9"}},
            {"name": "Closed thing", "slug": "closed-thing", "active": True,
             "wporg": {"closed": True, "closed_reason": "Security Issue"}},
            {"name": "Old Slider", "slug": "old-slider", "active": False, "shortcodes": ["oldslider"],
             "wporg": {"last_updated": "2026-01-01", "tested": "6.8"}},
            {"name": "Tidy", "slug": "tidy", "active": False, "wporg": {"last_updated": "2026-06-01", "tested": "6.9",
                                                                        "requires_php": "8.1"}},
            {"name": "Custom", "slug": "custom", "active": True, "wporg": None},
            {"name": "Old theme", "slug": "oldtheme", "type": "theme", "active": True,
             "wporg": {"last_updated": "2019-01-01", "tested": "5.2"}}],
        "leftovers": {"site_health_autoload": "critical",
                      "autoload_options": [{"name": "wpseo_x", "bytes": 40000, "plugin": "Yoast SEO"}],
                      "dropins": [{"file": "object-cache.php", "plugin": "Old Cache"}],
                      "cron": [{"hook": "oldcache_purge", "plugin": "Old Cache"}, {"hook": "x", "plugin": "Jetpack"}]}}
    pj, fj = tmp_path / "plugins.json", tmp_path / "f.json"
    pj.write_text(json.dumps(plugins))
    fj.write_text(json.dumps(findings))
    out = tmp_path / "out.json"
    run("plugin_checks.py", pj, fj, "--out", out, "--today", "2026-12-30")
    d = json.loads(out.read_text())
    pl = {r["item"]: r for r in d["tabs"]["Plugins"]}
    gf = pl["Gravity Forms (active plugin)"]
    assert gf["priority"] == "Medium" and gf["kind"] == "Stale plugins" and "Fluent Forms" in gf["fix"]
    assert pl["Closed thing (active plugin)"]["priority"] == "High"
    assert pl["Old theme (active theme)"]["kind"] == "Stale themes" and "staging" in pl["Old theme (active theme)"]["fix"]
    assert "Jetpack (active plugin)" not in pl
    assert pl["Old Slider (inactive plugin)"]["kind"] == "Inactive plugins: check first"
    assert pl["Tidy (inactive plugin)"]["kind"] in ("Inactive plugins: safe to delete", "Updates held back by the PHP version")
    assert any(r["kind"] == "Inactive plugins: safe to delete" and r["item"].startswith("Tidy") for r in d["tabs"]["Plugins"])
    assert any(r["kind"] == "Updates held back by the PHP version" for r in d["tabs"]["Plugins"])
    php = [r for r in d["tabs"]["Other checks"] if r["kind"] == "To test before the PHP upgrade"]
    assert {r["item"] for r in php} == {"Gravity Forms (plugin)", "Old theme (theme)"} and all(r["priority"] == "High" for r in php)
    blocks = [r for r in d["tabs"]["Broken links"] if r["kind"] == "Blocks from removed plugins"]
    assert [r["item"] for r in blocks] == ["coblocks/ blocks"]
    left = [r for r in d["tabs"]["Plugins"] if r["kind"] in ("Leftovers from removed plugins", "Large autoloaded options")]
    assert {r["item"] for r in left} == {"Autoloaded options", "Settings left by Yoast SEO", "object-cache.php",
                                         "Scheduled jobs left by Old Cache"}
    cov = {c["check"]: c["status"] for c in d["coverage"]}
    assert cov["Stale plugins and themes"] == "Partly checked" and cov["Leftovers from removed plugins"] == "Checked"
    # The rows build into a spreadsheet.
    d.update(complete(d))
    d["area_status"].pop("Plugins")
    out.write_text(json.dumps(d))
    run("build_workbook.py", out, tmp_path / "Example site cleanup audit 2026-12-30.xlsx")


def test_plugin_replacements_list_is_current():
    """#109: every row has a slug, at least one alternative and a date; warn when a row is over a year old."""
    text = (SKILL / "references" / "checks.md").read_text(encoding="utf-8")
    text = re.search(r"^# Plugin replacements.*?(?=^# |\Z)", text, re.M | re.S).group(0)
    rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in text.splitlines()
            if l.startswith("|") and not l.startswith("|---") and not l.startswith("| Slug")]
    assert rows
    for r in rows:
        assert len(r) == 6 and r[0] and r[3] and re.match(r"\d{4}-\d{2}-\d{2}$", r[5]), r
        from datetime import date as _d
        if (_d.today() - _d.fromisoformat(r[5])).days > 365:
            import warnings
            warnings.warn(f"Plugin replacements: the {r[0]} row was last checked {r[5]}; check it again")


def test_merge_ticks_reworded_step(findings, tmp_path):
    """A Summary step reworded between versions is matched by similar wording, and marked to ask about."""
    old, new = _two_audits(findings, tmp_path)
    wb = load_workbook(old)
    ws = wb["Summary"]
    for n in range(5, ws.max_row + 1):
        if "FREE100" in str(ws.cell(n, 4).value):
            ws.cell(n, 4).value = "Remove the FREE100 coupon from the store."
            ws.cell(n, 1).value = DONE
    wb.save(old)
    changes = tmp_path / "changes.json"
    run("find_audits.py", "ticks", "check", new, old, "--out", changes)
    c = json.loads(changes.read_text())["changes"]
    assert len(c) == 1 and c[0]["tab"] == "Summary" and c[0]["row"] and "similar wording" in c[0]["ask"]


def test_set_aside_by_name_when_folders_are_lost(findings, tmp_path):
    """Copilot Chat flattens folders when it copies files in: --set-aside names the Earlier audits files instead."""
    old, new = _two_audits(findings, tmp_path)
    _tick(old, "Store and media", "FREE100")
    changes = tmp_path / "changes.json"
    run("find_audits.py", "ticks", "check", new, old, "--out", changes, "--set-aside", old.name)
    assert json.loads(changes.read_text())["changes"][0]["set_aside"]
    out = run("find_audits.py", tmp_path, "--set-aside", old.name).stdout
    assert "Skipped 1 file(s) in an 'Earlier audits' folder" in out and old.name not in out.split("Skipped")[0]


def test_progress_report_warns_until_older_copies_are_checked(findings, tmp_path):
    """#204: a report from the newest file warns about an older ticked copy beside it until the merge is applied."""
    old, new = _two_audits(findings, tmp_path)
    _tick(old, "Store and media", "FREE100")
    rep = tmp_path / "p.json"
    out = run("progress_report.py", new, "--out", rep).stdout
    assert json.loads(rep.read_text())["older_copies_not_checked"] == [old.name] and "WARNING: older copies" in out
    changes = tmp_path / "changes.json"
    run("find_audits.py", "ticks", "check", new, tmp_path, "--out", changes)
    run("find_audits.py", "ticks", "apply", new, changes, new)
    out = run("progress_report.py", new, "--out", rep).stdout
    assert json.loads(rep.read_text())["older_copies_not_checked"] == [] and "WARNING: older copies" not in out


def test_size_budgets():
    """#225: keep headroom under the assistants' limits. Raise a budget only on purpose, and say why in #225."""
    skill = len((SKILL / "SKILL.md").read_text(encoding="utf-8"))
    refs = sum(len(p.read_text(encoding="utf-8")) for p in (SKILL / "references").glob("*.md"))
    files = [p for p in SKILL.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.name != "SKILL.md"]
    assert skill < 18500, f"SKILL.md is {skill} characters: move detail to references (Copilot's limit is 20,000)"
    assert refs < 85000, f"references are {refs} characters: tighten them before adding more (#225)"
    # The ZIP adds scripts/openpyxl_bundle.py, so the folder itself may hold 19 files besides SKILL.md.
    assert len(files) <= 19, f"{len(files)} files besides SKILL.md: Cowork allows 20 in the ZIP, bundle included"
    assert all(p.stat().st_size < 5 * 1024 * 1024 for p in files)  # Cowork: 5 MB a file
