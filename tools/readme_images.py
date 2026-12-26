#!/usr/bin/env python3
# Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting
# SPDX-License-Identifier: MIT
"""Make the README pictures from the test fixture's invented site (example.org), so no real data appears.

  python3 tools/readme_images.py

Builds two checks of the sample export (so the score-over-time chart shows), records a few fixes,
recalculates with LibreOffice and saves docs/scorecard.png and docs/detail-tab.png. Needs
LibreOffice (soffice), pdftoppm and pdftotext (poppler) and Pillow. Run it after a change to the
spreadsheet's layout, and commit the pictures.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "wordpress-site-cleanup-audit", "scripts")
FIXTURES = os.path.join(ROOT, "tests", "fixtures")
OUT = os.path.join(ROOT, "docs")


def run(*args):
    p = subprocess.run([sys.executable, "-I", *map(str, args)], capture_output=True, text=True)
    if p.returncode:
        sys.exit(f"{args[0]} failed:\n{p.stdout}\n{p.stderr}")
    return p.stdout


def findings(tmp, day, drop=()):
    out = os.path.join(tmp, f"f-{day}.json")
    run(os.path.join(SCRIPTS, "analyze_export.py"), os.path.join(FIXTURES, "sample-export.xml"),
        "--live-links", os.path.join(FIXTURES, "live-links.txt"), "--include-store", "--out", out)
    d = json.load(open(out, encoding="utf-8"))
    d.update(audit_date=day, priorities_reviewed=True,
             summary=[{"priority": "High", "action": "Confirm a recent backup, and test a restore.", "why": "Before changing anything."},
                      {"priority": "High", "action": "Remove the FREE100 coupon.", "why": "Anyone can use it for free orders.",
                       "tab": "Store and media"},
                      {"priority": "Medium", "action": "Add alt text to images.", "why": "Screen reader users miss them.",
                       "tab": "Accessibility"},
                      {"priority": "Medium", "action": "Fix or remove broken links.", "why": "Visitors hit dead ends.",
                       "tab": "Broken links"},
                      {"priority": "Low", "action": "Link or retire unlinked pages.", "why": "Nobody can find them.",
                       "tab": "Unlinked pages"}],
             coverage=[{"check": "Unlinked pages", "status": "Checked", "note": "Export and live footer"}],
             area_status={"Security and server": "Partly checked", "Other checks": "Partly checked"})
    d["tabs"]["Security and server"] = [{"priority": "Low", "item": "Downtime monitoring", "link": "",
                                         "problem": "No downtime alerts are set up.", "fix": "Turn on monitoring.",
                                         "evidence": "Host dashboard", "kind": "No downtime monitoring"}]
    d["tabs"]["Other checks"] = [{"priority": "Medium", "item": "DMARC record", "link": "",
                                  "problem": "The domain has no DMARC record, so site mail may land in spam.",
                                  "fix": "Add a DMARC record at the domain's DNS host.", "evidence": "DNS lookup",
                                  "kind": "No DMARC record"}]
    for tab, words in drop:
        d["tabs"][tab] = [r for r in d["tabs"].get(tab, []) if words not in r["item"]]
    json.dump(d, open(out, "w", encoding="utf-8"))
    return out


def page_of(pdf, *words):
    """The first page holding all the words (a tab's own title and its column headings)."""
    n = int(subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout.split("Pages:")[1].split()[0])
    for i in range(1, n + 1):
        t = subprocess.run(["pdftotext", "-f", str(i), "-l", str(i), pdf, "-"], capture_output=True, text=True).stdout
        if all(w in t for w in words) and "Scorecard:" not in t:
            return i
    sys.exit(f"no page with {words!r}")


def snap(pdf, page, path, keep=1.0):
    from PIL import Image, ImageChops
    base = path[:-4]
    subprocess.run(["pdftoppm", "-r", "130", "-png", "-f", str(page), "-l", str(page), "-singlefile", pdf, base], check=True)
    im = Image.open(base + ".png").convert("RGB")
    im = im.crop((0, 0, im.width, int(im.height * keep)))
    box = ImageChops.difference(im, Image.new("RGB", im.size, (255, 255, 255))).getbbox()
    im.crop((max(box[0] - 24, 0), max(box[1] - 24, 0), min(box[2] + 24, im.width), min(box[3] + 24, im.height))).save(path)


def main():
    for tool in ("soffice", "pdftoppm", "pdftotext", "pdfinfo"):
        if not shutil.which(tool):
            sys.exit(f"{tool} isn't installed")
    os.makedirs(OUT, exist_ok=True)
    tmp = tempfile.mkdtemp()
    first = os.path.join(tmp, "Example site cleanup audit 2026-11-24.xlsx")
    run(os.path.join(SCRIPTS, "build_workbook.py"), findings(tmp, "2026-11-24"), first)
    later = findings(tmp, "2026-12-26", drop=[("Store and media", "FREE100"), ("Accessibility", "Linked image")])
    merged = os.path.join(tmp, "merged.json")
    run(os.path.join(SCRIPTS, "update_workbook.py"), first, later, merged, "--resolved", "archive")
    book = os.path.join(tmp, "Example site cleanup audit 2026-12-26.xlsx")
    run(os.path.join(SCRIPTS, "build_workbook.py"), merged, book)
    # Tick a few rows, as an owner would, so the progress chart and bar have something to show.
    rows = [json.loads(line) for line in run(os.path.join(SCRIPTS, "record_fixes.py"), "list", book).splitlines()]
    pick, seen = [], {}
    for r in rows:
        if r["tab"] != "Summary" and seen.get(r["tab"], 0) < 2:
            seen[r["tab"]] = seen.get(r["tab"], 0) + 1
            pick.append({"tab": r["tab"], "row": r["row"], "date": "2026-12-20", "note": "Fixed"})
    fixes = os.path.join(tmp, "fixes.json")
    json.dump(pick, open(fixes, "w"))
    ticked = os.path.join(tmp, "ticked.xlsx")
    run(os.path.join(SCRIPTS, "record_fixes.py"), "apply", book, fixes, ticked)
    subprocess.run(["soffice", "--headless", "--calc", "--convert-to", "xlsx", "--outdir", os.path.join(tmp, "rc"), ticked],
                   check=True, capture_output=True)
    rc = os.path.join(tmp, "rc", "ticked.xlsx")
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", tmp, rc], check=True, capture_output=True)
    pdf = os.path.join(tmp, "ticked.pdf")
    snap(pdf, 1, os.path.join(OUT, "scorecard.png"))
    snap(pdf, page_of(pdf, "Accessibility", "Priority", "Kind"), os.path.join(OUT, "detail-tab.png"), keep=0.5)
    print(f"Wrote {OUT}/scorecard.png and {OUT}/detail-tab.png")


if __name__ == "__main__":
    main()
