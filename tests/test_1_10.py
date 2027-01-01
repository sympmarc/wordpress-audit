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


# Re-check fixes (#194, #195, #209, #210, #222)
from test_skill import complete, findings  # noqa: E402,F401

ROW = {"priority": "Medium", "item": "Old hours page", "link": "https://www.example.org/old-hours/",
       "problem": "No published item in the export has this address.", "fix": "Fix it.",
       "evidence": "Linked from 1: Home.", "kind": "Links to addresses not found on the site"}


def _merge(findings, tmp_path, old_extra, new_extra, tick=None, version=None):
    old = complete(json.loads(json.dumps(findings)))
    for tab, r in old_extra:
        old["tabs"].setdefault(tab, []).append(dict(r))
    f, book, m = tmp_path / "f.json", tmp_path / "old.xlsx", tmp_path / "m.json"
    f.write_text(json.dumps(old))
    run("build_workbook.py", f, book)
    if tick or version:
        wb = load_workbook(book)
        if tick:
            ws = wb[tick[0]]
            head = [c.value for c in ws[4]]
            for r in range(5, ws.max_row + 1):
                if ws.cell(r, head.index("Item") + 1).value == tick[1]:
                    ws.cell(r, head.index("Done") + 1).value = "\u2611"
                    if len(tick) > 2:
                        ws.cell(r, head.index("Evidence") + 1).value = tick[2]
        if version:
            hs = wb["History"]
            col = [c.value for c in hs[4]].index("Skill version") + 1
            for r in range(5, hs.max_row + 1):
                if hs.cell(r, 1).value:
                    hs.cell(r, col).value = version
        wb.save(book)
    new = complete(json.loads(json.dumps(findings)), "2026-12-15")
    for tab, r in new_extra:
        new["tabs"].setdefault(tab, []).append(dict(r))
    f.write_text(json.dumps(new))
    said = run("update_workbook.py", book, f, m, "--resolved", "archive").stdout
    return said, json.loads(m.read_text())


def _find(merged, item):
    return [r for t in merged["tabs"].values() for r in t if r.get("item") == item]


def test_recheck_keeps_reviewed_priority(findings, tmp_path):
    said, merged = _merge(findings, tmp_path, [("Broken links", {**ROW, "priority": "Low"})], [("Broken links", ROW)])
    assert _find(merged, "Old hours page")[0]["priority"] == "Low"
    assert "priorities kept: 1" in said


def test_recheck_raises_to_high(findings, tmp_path):
    said, merged = _merge(findings, tmp_path, [("Broken links", {**ROW, "priority": "Low"})],
                          [("Broken links", {**ROW, "priority": "High"})])
    assert _find(merged, "Old hours page")[0]["priority"] == "High"
    assert "priorities raised: 1" in said


def test_recheck_keeps_checked_fine_rows_closed(findings, tmp_path):
    said, merged = _merge(findings, tmp_path, [("Broken links", ROW)], [("Broken links", ROW)],
                          tick=("Broken links", "Old hours page", "Tested live 2026-12-10: works, it redirects."))
    assert not _find(merged, "Old hours page")
    assert any(a.get("how") == "Checked, not a problem" for a in merged["archive"])
    assert "kept closed (checked, not a problem): 1" in said and "reopened: 0" in said


def test_recheck_keeps_hand_found_rows(findings, tmp_path):
    hand = {"priority": "Medium", "item": "Notary hours out of date", "link": "https://www.example.org/notary/",
            "problem": "The page gives last year's hours.", "fix": "Update them.",
            "evidence": "Called the front desk on Dec 20.", "kind": "Out-of-date details"}
    said, merged = _merge(findings, tmp_path, [("Broken links", hand)], [])
    assert _find(merged, "Notary hours out of date")
    assert "kept, found by hand: 1" in said and "Notary hours out of date" in said


def test_recheck_rule_change_isnt_a_fix(findings, tmp_path, monkeypatch):
    test_page = {"priority": "Low", "item": "Old Town Hall", "link": "https://www.example.org/old-town-hall/",
                 "problem": "Looks like a test page.", "fix": "Check it.", "evidence": "Found in the export",
                 "kind": "Published test, draft or template pages"}
    said, merged = _merge(findings, tmp_path, [("Unlinked pages", test_page)], [], version="1.9.0")
    import wp_audit_common as scoring
    if tuple(map(int, scoring.VERSION.split("."))) < (1, 10, 0):  # counts from the release that made the change
        return
    assert "no longer found after a rule change: 1" in said and "resolved: 0" in said
    assert any("check changed" in (a.get("how") or "") for a in merged["archive"])


def test_recheck_history_uses_ticked_score(findings, tmp_path):
    said, merged = _merge(findings, tmp_path, [("Broken links", ROW)], [("Broken links", ROW)],
                          tick=("Broken links", "Old hours page"))
    first = merged["history"][0]
    assert first["work_done"] and first["work_done"] > 0
    assert merged["previous_scores"]["_overall"].startswith(str(first["overall"]))


def test_events_calendar_routes_arent_broken(tmp_path):
    data = analyze(tmp_path, [
        _item(1, "Home", "home", "page", '<a href="/events/month/">Calendar</a><a href="/events/?ical=1">iCal</a>'
                                          '<a href="/gone-page/">Gone</a>'),
        _item(2, "Story hour", "story-hour", "tribe_events", "<p>Tuesdays.</p>"),
    ])
    addrs = [r["link"] for r in rows(data, "Links to addresses not found on the site")]
    assert not [a for a in addrs if "/events" in a]
    assert [a for a in addrs if a.endswith("/gone-page/")]


def test_links_to_drafts_say_test_first(tmp_path):
    data = analyze(tmp_path, [
        _item(1, "Home", "home", "page", '<a href="https://www.example.org/donate/">Donate</a>'),
        _item(2, "Donate", "donate", "page", "<p>Old.</p>", status="draft"),
        _item(3, "Donate", "my-library/donate", "page", "<p>New.</p>"),
    ])
    r = rows(data, "Links to items that are not public")[0]
    assert r["priority"] == "Medium" and "redirect" in r["fix"]


def test_new_since_text_stays_on_one_line(tmp_path):
    import build_workbook
    data = {"rechecked": True, "previous_scores": {"_overall_date": "2026-12-01"},
            "tabs": {"Accessibility": [{"priority": "Low", "first_found": "2027-01-01"}] * 60,
                     "Plugins": [{"priority": "Medium", "first_found": "2027-01-01"}] * 3}}
    n, text = build_workbook.new_since_last(data, "2027-01-01")
    assert text == "New since last check: 63 (3 Plugins, 60 Accessibility)"


def test_core_embed_blocks_arent_a_removed_plugin(tmp_path):
    f = tmp_path / "f.json"
    f.write_text(json.dumps({"site": "https://www.example.org", "tabs": {}, "facts": {
        "blocks_to_compare_with_active_plugins": [
            {"namespace": "core-embed", "pages": 12, "blocks": ["youtube"], "examples": ["https://www.example.org/a/"]},
            {"namespace": "jetpack", "pages": 1, "blocks": ["contact-form"], "examples": ["https://www.example.org/b/"]}]}}))
    p = tmp_path / "plugins.json"
    p.write_text(json.dumps({"plugins": [{"name": "Akismet", "slug": "akismet", "active": True}]}))
    run("plugin_checks.py", p, f, "--out", f)
    got = [r for r in json.loads(f.read_text())["tabs"].get("Broken links", []) if r["kind"] == "Blocks from removed plugins"]
    assert [r["item"] for r in got] == ["jetpack/ blocks"]
    assert got[0]["priority"] == "Low" and "Jetpack" in got[0]["problem"]
