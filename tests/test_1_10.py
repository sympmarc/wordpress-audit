"""Tests for the 1.10.0 analyzer and grading fixes: spam pages (#173), test-page matches (#174),
page-builder quotes and links missing https:// (#219), and no grade when content couldn't be read (#220)."""
import json
import sys
from pathlib import Path

from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).parent))
from test_skill import SCRIPTS, _item, run  # noqa: E402
from test_accessibility import analyze  # noqa: E402

sys.path.insert(0, str(SCRIPTS))
import analyze_export  # noqa: E402


def rows(data, kind):
    return [r for t in data["tabs"].values() for r in t if r["kind"] == kind]


def test_old_is_only_a_version_marker():
    real = ["Old Town Hall", "How Old Am I?", "old-quarter", "Old Stone Mill", "Beta Sigma Phi"]
    test = ["About (old)", "about-old", "Old version of home", "Home Beta", "News & Events Mockup 1", "Test"]
    assert not [t for t in real if analyze_export.TEST_PAGE.search(t)]
    assert all(analyze_export.TEST_PAGE.search(t) for t in test)


def test_spam_page_found_and_real_place_names_left_alone(tmp_path):
    data = analyze(tmp_path, [
        _item(1, "How to buy and use ED medicines in Rhode Island", "how-to-use", "page",
              "<p>Pharmacy listings. Pharmacy reviews.</p>"),
        _item(2, "Hi-Way Casino", "hi-way-casino", "post", "<p>The old casino on Route 6, a dance hall in the 1930s.</p>"),
        _item(3, "Home", "home", "page", '<a href="/how-to-use/">x</a><a href="/hi-way-casino/">y</a>'),
    ])
    spam = rows(data, "Pages that look like spam")
    assert [r["item"] for r in spam] == ["How to buy and use ED medicines in Rhode Island"]
    assert spam[0]["priority"] == "High"
    assert spam[0] in data["tabs"]["Security and server"]


def test_divi_quotes_dont_make_broken_links(tmp_path):
    divi = ('[et_pb_button button_link=&#8221;https://www.example.org/catering/&#8221; '
            'button_text=&#8221;Catering&#8221;][/et_pb_button]'
            '[et_pb_button button_one_url=&#8221;charter.example.com&#8221;][/et_pb_button]')
    data = analyze(tmp_path, [
        _item(1, "Home", "home", "page", divi),
        _item(2, "Catering", "catering", "page", "<p>Menus.</p>"),
    ])
    addrs = [r["link"] for r in rows(data, "Links to addresses not found on the site")]
    assert not [a for a in addrs if a.endswith("&") or "8221" in a]
    bare = rows(data, "Links missing https://")
    assert [r["item"] for r in bare] == ["charter.example.com"]


def _outside(tmp_path, size):
    data = {"site": "https://www.example.org", "site_name": "Example", "audit_date": "2027-01-01",
            "outside_review": True, "priorities_reviewed": True, "site_size": size,
            "tabs": {"Accessibility": [{"priority": "Low", "item": "No skip link", "link": "https://www.example.org/",
                                        "problem": "p", "fix": "f", "evidence": "e", "kind": "No skip link"}]},
            "summary": [{"priority": "Low", "action": "Add a skip link.", "why": "Keyboard users.", "tab": "Accessibility"}],
            "coverage": [{"check": "Accessibility", "status": "Partly checked", "note": "Three pages."}],
            "area_status": {"Accessibility": "Partly checked"}}
    src = tmp_path / "f.json"
    src.write_text(json.dumps(data))
    out = tmp_path / "out.xlsx"
    res = run("build_workbook.py", src, out)
    return res, load_workbook(out)["Scorecard"]


def test_no_grade_when_content_unread(tmp_path):
    res, ws = _outside(tmp_path, {"pages": 0, "posts": 0, "sampled": 3, "source": "public lists"})
    assert ws["B4"].value == "\u2014"
    assert "couldn't be read" in ws["C4"].value
    assert "not graded" in res.stdout


def test_grade_kept_when_content_read(tmp_path):
    res, ws = _outside(tmp_path, {"pages": 12, "posts": 3, "sampled": 3, "source": "public lists"})
    assert ws["B4"].value != "\u2014"
    assert "Grade:" in res.stdout and "not graded" not in res.stdout
