"""People and Services (#202): the tabs, gap findings, Owner drop-downs, carrying through re-checks and
conversion, and the progress report's Who does what."""
import json
import sys
from pathlib import Path

from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).parent))
from test_skill import complete, findings, run  # noqa: E402,F401


def build(tmp_path, findings, people=None, services=None, name="a.xlsx"):
    data = complete(json.loads(json.dumps(findings)))
    if people is not None:
        data["people"] = people
    if services is not None:
        data["services"] = services
    f = tmp_path / (name + ".json")
    f.write_text(json.dumps(data))
    sug = tmp_path / (name + ".steps.json")  # gap rows at High need a High step, as any High rows do
    run("build_workbook.py", "--suggest-steps", f, sug)
    if sug.exists():
        data = json.loads(sug.read_text())
        f.write_text(json.dumps(data))
    book = tmp_path / name
    run("build_workbook.py", f, book)
    run("build_workbook.py", "--verify", f, book)
    return book, data


def gaps(book):
    ws = load_workbook(book)["Other checks"]
    return {r[2]: r[1] for r in ws.iter_rows(min_row=5, values_only=True)
            if r[10] in ("Nobody named for a role", "Services with no account holder")}


PAT = [{"name": "Pat", "roles": ["Site administrator", "Content editor"], "confirmed": "2027-01-01"}]
HOST = [{"service": "Hosting", "provider": "ExampleHost", "holder": "", "renews": "2027-02-01"},
        {"service": "Newsletter", "provider": "Mailer", "holder": "Pat"}]


def test_tabs_and_owner_dropdowns(tmp_path, findings):
    book, _ = build(tmp_path, findings, PAT, HOST)
    wb = load_workbook(book)
    names = wb.sheetnames
    assert names.index("People") == names.index("Summary") + 1 and names.index("Services") == names.index("People") + 1
    assert wb["People"]["A5"].value == "Pat" and wb["People"]["C5"].value == "3"
    assert "Nobody named for: Hosting account holder, Domain or billing holder" in wb["People"]["A2"].value
    dv = [d for d in wb["Summary"].data_validations.dataValidation if "People!" in (d.formula1 or "")]
    assert dv and dv[0].showErrorMessage is False  # free text still works
    assert any("People!" in (d.formula1 or "") for d in wb["Services"].data_validations.dataValidation)


def test_gap_rows_only_once_someone_is_named(tmp_path, findings):
    book, _ = build(tmp_path, findings)  # nobody named: no rows, and no lower grade
    assert gaps(book) == {}
    assert "leave it blank" in load_workbook(book)["People"]["A2"].value.lower()
    book, _ = build(tmp_path, findings, PAT, HOST, name="b.xlsx")
    assert gaps(book) == {"Nobody named: Hosting account holder": "High", "Nobody named: Domain or billing holder": "High",
                          "No account holder: Hosting (ExampleHost)": "High"}


def test_recheck_keeps_people_and_resolves_filled_gaps(tmp_path, findings):
    book, data = build(tmp_path, findings, PAT, HOST)
    # The owner names the host account holder on the tab; next month's findings give no people.
    wb = load_workbook(book)
    wb["People"]["A6"], wb["People"]["B6"] = "Lee", "Hosting account holder, Domain or billing holder"
    wb["Services"]["D5"] = "Lee"
    wb.save(book)
    f = tmp_path / "f.json"
    nxt = complete(json.loads(json.dumps(findings)), "2027-02-01")
    f.write_text(json.dumps(nxt))
    m = tmp_path / "m.json"
    out = run("update_workbook.py", book, f, m, "--resolved", "archive").stdout
    merged = json.loads(m.read_text())
    assert [p["name"] for p in merged["people"]] == ["Pat", "Lee"]
    assert merged["services"][0]["holder"] == "Lee"
    assert not [r for r in merged["tabs"].get("Other checks", []) if r["kind"].startswith(("Nobody named", "Services with"))]
    assert any(a["kind"] == "Nobody named for a role" for a in merged["archive"])
    book2 = tmp_path / "b2.xlsx"
    run("build_workbook.py", m, book2)
    assert gaps(book2) == {}


def test_convert_keeps_people(tmp_path, findings):
    book, _ = build(tmp_path, findings, PAT, HOST)
    out = tmp_path / "c.json"
    run("convert_workbook.py", book, out)
    data = json.loads(out.read_text())
    assert data["people"][0] == {"name": "Pat", "roles": ["Site administrator", "Content editor"], "contact": "",
                                 "since": "", "confirmed": "2027-01-01", "notes": ""}
    assert data["services"][1]["holder"] == "Pat"


def test_progress_report_who_does_what(tmp_path, findings):
    book, _ = build(tmp_path, findings, PAT, HOST)
    wb = load_workbook(book)
    wb["Summary"]["G5"] = "Pat"  # the owner picks Pat from the drop-down
    wb.save(book)
    rep = tmp_path / "p.json"
    run("progress_report.py", book, "--out", rep)
    w = json.loads(rep.read_text())["who_does_what"]
    assert w["empty"] is False and w["roles_nobody_holds"] == ["Hosting account holder", "Domain or billing holder"]
    assert w["services_nobody_holds"] == ["Hosting (ExampleHost)"]
    assert any(p["name"] == "Pat" and p["steps_open"] for p in w["by_person"])
    book2, _ = build(tmp_path, findings, name="e.xlsx")
    run("progress_report.py", book2, "--out", rep)
    assert json.loads(rep.read_text())["who_does_what"] == {"empty": True}


def test_progress_report_banner_and_scorecard_logo(tmp_path, findings):
    """#207: the report's banner is a real PNG with alt text; the Scorecard carries the logo when Pillow is there."""
    book, _ = build(tmp_path, findings)
    rep, png = tmp_path / "p.json", tmp_path / "banner.png"
    run("progress_report.py", book, "--out", rep, "--banner", png)
    assert png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and json.loads(rep.read_text())["banner"]["alt"] == "WP Audit Skill"
    try:
        import PIL  # noqa: F401
    except ImportError:
        return
    assert load_workbook(book)["Scorecard"]._images
