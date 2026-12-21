"""Tests for the WordPress site cleanup audit skill's scripts. Run with: pytest tests"""
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "wordpress-site-cleanup-audit"
SCRIPTS = SKILL / "scripts"
FIXTURES = Path(__file__).parent / "fixtures"
DONE = "\u2611"
sys.path.insert(0, str(SCRIPTS))
from scoring import VERSION, area_grade, summarize  # noqa: E402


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
                        "tab": "Store and media"}]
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
    p = subprocess.run(["bash", str(ROOT / "tools" / "package.sh")], capture_output=True, text=True, cwd=ROOT)
    assert p.returncode == 0, p.stderr
    with zipfile.ZipFile(ROOT / "dist" / "wordpress-site-cleanup-audit-claude.zip") as z:
        names = z.namelist()
    assert "wordpress-site-cleanup-audit/SKILL.md" in names
    assert "wordpress-site-cleanup-audit/LICENSE" in names
    assert all(n.startswith("wordpress-site-cleanup-audit/") for n in names)
    assert not any("__pycache__" in n or n.endswith(".json") for n in names)
    text = (SKILL / "SKILL.md").read_text()
    assert text.startswith("---\nname: \"wordpress-site-cleanup-audit\"")
    assert "Marc D. Anderson" in text and "MIT License" in text
    # Microsoft 365 Copilot Chat wants SKILL.md at the root of the ZIP, with no enclosing folder.
    with zipfile.ZipFile(ROOT / "dist" / "wordpress-site-cleanup-audit-m365-copilot.zip") as z:
        flat = z.namelist()
    assert "SKILL.md" in flat and "LICENSE" in flat and "scripts/scoring.py" in flat
    assert not any(n.startswith("wordpress-site-cleanup-audit/") for n in flat)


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
