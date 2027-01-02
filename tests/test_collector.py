"""Tests for the outside-review collector (#178, #187, #179, #169, #190, #186): the file
collect_public_lists.js saves, read straight by analyze_export.py and shown on the Scorecard."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).parent))
from test_skill import SCRIPTS, run  # noqa: E402

S = "https://example.org"


def page(i, title, slug, html, kind="page", modified="2026-11-01T00:00:00", date="2020-01-01T00:00:00"):
    return {"id": i, "type": kind, "title": {"rendered": title}, "slug": slug, "link": f"{S}/{slug}/" if slug else S + "/",
            "status": "publish", "date": date, "modified": modified, "parent": 0, "featured_media": 0,
            "content": {"rendered": html}}


def collected(**over):
    c = {
        "collector": "collect_public_lists.js 1.10.0", "site": {"url": S, "title": "Example"},
        "collected": "2027-01-01T12:00:00Z",
        "lists": {"pages": {"status": 200, "count": 2}, "posts": {"status": 200, "count": 1}, "media": {"status": 200, "count": 1}},
        "counts": {"page": 2, "post": 1}, "notes": [],
        "items": [page(1, "Home", "", f'<a href="{S}/gone/">a</a> <a href="{S}/old-name/">b</a> '
                                         f'<a href="{S}/untested/">c</a> <a href="{S}/about/">d</a>'),
                  page(2, "About", "about", "<p>Hi</p>", modified="2014-03-02T00:00:00"),
                  page(3, "News", "news", "<p>x</p>", kind="post", date="2026-10-01T00:00:00")],
        "media": [{"id": 9, "url": S + "/wp-content/uploads/a.jpg", "title": "a", "alt": "", "date": "2020-01-01T00:00:00",
                   "parent": 1, "mime": "image/jpeg", "bytes": 2_000_000}],
        "storage": {"bytes": 2_000_000, "files_with_size": 1, "files": 1, "by_type": {"image": 2_000_000},
                    "largest": [{"url": S + "/wp-content/uploads/a.jpg", "bytes": 2_000_000}]},
        "sitemap": None, "live_links": [S + "/about/", S + "/news/"], "menus_read_on": [S + "/", S + "/about/"],
        "link_tests": {S + "/gone/": {"status": 404, "final": ""}, S + "/old-name/": {"status": 200, "final": S + "/about/"}},
        "pages": [{"url": S + "/", "title": "Home", "lang": "en", "zoom_off": True, "skip_link": False, "width_at_320": 480,
                   "axe": [{"id": "color-contrast", "help": "Contrast", "n": 10, "tags": ["wcag2aa", "wcag143"], "sample": [".f p"]},
                           {"id": "meta-viewport", "help": "Zoom", "n": 1, "tags": ["wcag144"], "sample": ["meta"]}]},
                  {"url": S + "/about/", "title": "About", "skip_link": False, "width_at_320": 320,
                   "axe": [{"id": "color-contrast", "help": "Contrast", "n": 2, "tags": ["wcag143"], "sample": ["h2"]}]},
                  {"url": S + "/shop/", "error": "axe-core could not load (the site may block outside scripts)"}],
        "source": {"plugins": ["jetpack"], "themes": ["twentytwentyfour"], "generator": ["WordPress 6.9"]},
    }
    c.update(over)
    return c


def analyze(tmp_path, c, name="example.org public-lists.json"):
    f = tmp_path / name
    f.write_text(json.dumps(c))
    out = tmp_path / "findings.json"
    p = run("analyze_export.py", f, "--out", out)
    return json.loads(out.read_text()), p.stdout


def test_links_tested_while_collecting(tmp_path):
    data, _ = analyze(tmp_path, collected())
    bl = {r["link"]: r for r in data["tabs"]["Broken links"]}
    assert bl[S + "/gone/"]["evidence"].startswith("Tested live 2027-01-01: not found (404).")
    assert bl[S + "/gone/"]["fix"] == "Update or remove the link."
    assert "NOT YET TESTED LIVE" in bl[S + "/untested/"]["evidence"]
    assert S + "/old-name/" not in bl  # it redirects to a page that works
    assert data["facts"]["links_that_redirect"] == [{"link": S + "/old-name/", "goes_to": S + "/about/"}]
    assert data["facts"]["possibly_broken_links"] == 2


def test_live_pages_give_rows_with_criteria_and_hand_checks(tmp_path):
    data, _ = analyze(tmp_path, collected())
    acc = {r["kind"]: r for r in data["tabs"]["Accessibility"]}
    assert acc["Low-contrast text"]["wcag"] == ["1.4.3"] and "every page checked" in acc["Low-contrast text"]["item"]
    assert "12 on 2 of 2 pages" in acc["Low-contrast text"]["evidence"]
    assert acc["Zoom turned off on phones"]["wcag"] == ["1.4.4"]
    assert acc["Reflow at 320 px"]["wcag"] == ["1.4.10"] and "480 px" in acc["Reflow at 320 px"]["evidence"]
    assert "No skip link" in acc
    home = data["hand_checks"][0]
    assert home["checks"] == {"Reflow 320 px": "Fail", "Skip link": "Fail", "Zoom 200%": "Fail"}
    live = next(c for c in data["coverage"] if c["check"].startswith("Live accessibility"))
    assert live["status"] == "Partly checked" and "/shop/" in live["note"] and "axe-core could not load" in live["note"]


def test_public_lists_replace_the_export_and_drop_unused_media(tmp_path):
    data, out = analyze(tmp_path, collected())
    assert "Unused media" not in data["tabs"] and "unused_media_all" not in data["facts"]
    assert not any("No menus in this export" in w or "No --live-links" in w for w in data["warnings"])
    assert any("Set outside_review" in w for w in data["warnings"])
    assert data["site_size"] == {"pages": 2, "posts": 1, "media": 1, "other": {}, "source": "the public lists", "sampled": 2}
    menus = next(c for c in data["coverage"] if c["check"] == "Menus and sidebars")
    assert "2 page(s)" in menus["note"]
    assert data["facts"]["seen_in_page_source"]["plugins"] == ["jetpack"]


def test_site_at_a_glance_on_the_scorecard(tmp_path):
    data, _ = analyze(tmp_path, collected())
    g = data["site_at_a_glance"]
    assert (g["oldest_edit"], g["newest_edit"], g["posts_last_12_months"]) == ("2014-03-02", "2026-11-01", 1)
    data.update(priorities_reviewed=True, outside_review=True,
                summary=[{"priority": "Medium", "action": "Fix contrast", "why": "x", "tab": "Accessibility"}])
    f = tmp_path / "b.json"
    f.write_text(json.dumps(data))
    book = tmp_path / "a.xlsx"
    run("build_workbook.py", f, book)
    ws = load_workbook(book)["Scorecard"]
    cells = {r[0]: r[1] for r in ws.iter_rows(values_only=True, max_col=2) if r[0]}
    assert "Site at a glance" in cells
    assert cells["Content"] == "2 published pages, 1 published post, 1 media file"
    assert cells["Live checks"] == "2 of 3 pages and posts"
    assert cells["Storage"].startswith("2 MB in 1 of 1 files (from the public media list")
    assert cells["Counts from"] == "the public lists"
    run("build_workbook.py", "--verify", f, book)


def test_export_audits_get_site_at_a_glance_too(tmp_path):
    from test_skill import FIXTURES
    out = tmp_path / "f.json"
    run("analyze_export.py", FIXTURES / "sample-export.xml", "--out", out)
    g = json.loads(out.read_text())["site_at_a_glance"]
    assert g["source"] == "the export" and g["pages"] > 0 and g["oldest_edit"] <= g["newest_edit"]


def test_closed_lists_use_the_site_map_and_give_no_grade(tmp_path):
    sm = {"source": S + "/wp-sitemap.xml", "urls": [{"loc": S + "/", "lastmod": "2026-01-01", "type": "page"},
                                                    {"loc": S + "/a/", "lastmod": "2019-05-01", "type": "page"},
                                                    {"loc": S + "/p/", "lastmod": "", "type": "post"}]}
    closed = {"status": 401, "count": 0}
    data, out = analyze(tmp_path, collected(items=[], media=[], storage=None, link_tests={}, sitemap=sm,
                                            lists={"pages": closed, "posts": closed, "media": closed}))
    assert data["content_checked"] is False
    assert data["site_size"]["pages"] == 2 and data["site_size"]["posts"] == 1 and data["site_size"]["media"] is None
    assert "site map" in data["site_size"]["source"]
    assert data["tabs"]["Other checks"][0]["kind"] == "Public lists closed"
    assert "Accessibility" in data["tabs"] and data["hand_checks"]
    data.update(priorities_reviewed=True, outside_review=True,
                summary=[{"priority": "Medium", "action": "Fix contrast", "why": "x", "tab": "Accessibility"}])
    f = tmp_path / "b.json"
    f.write_text(json.dumps(data))
    p = run("build_workbook.py", f, tmp_path / "c.xlsx")
    assert "not graded" in p.stdout


def test_reads_the_earlier_test_collector(tmp_path):
    c = collected()
    c["live"] = {"suspects": c.pop("link_tests"), "pages": c.pop("pages"), **c.pop("source")}
    c.pop("lists")
    data, _ = analyze(tmp_path, c)
    assert any("not found (404)" in r["evidence"] for r in data["tabs"]["Broken links"])
    assert data["hand_checks"]


def test_not_a_collector_file(tmp_path):
    f = tmp_path / "x.json"
    f.write_text(json.dumps({"site": {"url": S}, "items": []}))
    p = subprocess.run([sys.executable, "-I", str(SCRIPTS / "analyze_export.py"), f, "--out", tmp_path / "o.json"],
                       capture_output=True, text=True)
    assert p.returncode and "collect_public_lists.js" in p.stderr


@pytest.mark.skipif(not shutil.which("node"), reason="node isn't installed")
def test_collector_script_parses_and_stays_read_only():
    js = SCRIPTS / "collect_public_lists.js"
    assert subprocess.run(["node", "--check", str(js)], capture_output=True).returncode == 0
    text = js.read_text()
    import re
    fields = " ".join(re.findall(r"_fields=[\w.,]+|const fields = '[^']+'", text))
    assert "/users" not in text and "author" not in fields  # never the users list or author names
    assert "method: 'POST'" not in text and "credentials: 'omit'" in text


def test_data_files_from_outside_are_a_count_without_names(tmp_path):
    c = collected()
    c["media"] += [{"id": 20 + i, "url": f"{S}/wp-content/uploads/members-{i}.{ext}", "title": "m", "alt": "", "date": "2020-01-01T00:00:00",
                    "parent": 0, "mime": "text/csv", "bytes": 10} for i, ext in enumerate(("csv", "xlsx", "zip"))]
    data, _ = analyze(tmp_path, c)
    rows_ = [r for r in data["tabs"]["Store and media"] if r["kind"] == "Data files or archives anyone can download"]
    assert len(rows_) == 1 and rows_[0]["item"].startswith("3 data file")
    assert "members-" not in json.dumps(data["tabs"]) and "none opened" in rows_[0]["evidence"]
