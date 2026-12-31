"""Site size row on the What was checked tab (1.9.0)."""
import copy
import json
import sys
from pathlib import Path

from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).parent))
from test_skill import complete, findings, run  # noqa: E402,F401


def coverage(path):
    ws = load_workbook(path)["What was checked"]
    return [(r[0].value, r[1].value, r[2].value) for r in ws.iter_rows(min_row=5) if r[0].value]


def build(tmp_path, data, name="a.xlsx"):
    src, out = tmp_path / "f.json", tmp_path / name
    src.write_text(json.dumps(data))
    run("build_workbook.py", src, out)
    return out


def test_size_from_export(tmp_path, findings):
    data = complete(copy.deepcopy(findings))
    rows = coverage(build(tmp_path, data))
    assert rows[0][0] == "Site size" and rows[0][1] == "Not applicable"
    assert "published page" in rows[0][2] and "(from the export)" in rows[0][2]
    assert "nav_menu_item" not in rows[0][2]


def test_size_from_public_lists_and_no_duplicate(tmp_path, findings):
    data = complete(copy.deepcopy(findings))
    data["facts"] = {}
    data["site_size"] = {"pages": 223, "source": "the public page list", "not_counted": "posts and media",
                         "sampled": 2}
    data["coverage"].insert(0, {"check": "Site size", "status": "Not applicable", "note": "old"})
    rows = coverage(build(tmp_path, data))
    sizes = [r for r in rows if r[0] == "Site size"]
    assert len(sizes) == 1
    assert sizes[0][2] == ("223 published pages (from the public page list). Not counted: posts and media. "
                           "2 pages sampled for live checks.")


def test_no_counts_no_row(tmp_path, findings):
    data = complete(copy.deepcopy(findings))
    data["facts"] = {}
    rows = coverage(build(tmp_path, data))
    assert all(r[0] != "Site size" for r in rows)


def test_kept_when_nothing_new(tmp_path, findings):
    data = complete(copy.deepcopy(findings))
    data["facts"] = {}
    data["coverage"].insert(0, {"check": "Site size", "status": "Not applicable", "note": "9 published pages"})
    rows = coverage(build(tmp_path, data))
    assert [r[2] for r in rows if r[0] == "Site size"] == ["9 published pages"]
