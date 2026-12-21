#!/usr/bin/env python3
# Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting
# SPDX-License-Identifier: MIT
"""Check whether a newer release of the skill has been published on GitHub.

  python3 -I check_version.py

Prints one line and always exits 0, so a failed check never stops an audit:
  up to date: 1.0.1
  update available: 1.0.1 -> 1.1.0 https://github.com/sympmarc/wordpress-audit/releases/latest
  could not check: <reason>
Standard library only. Sends no information about the site or the user.
"""
import json
import os
import re
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scoring import VERSION  # noqa: E402

API = "https://api.github.com/repos/sympmarc/wordpress-audit/releases/latest"
PAGE = "https://github.com/sympmarc/wordpress-audit/releases/latest"


def parse(v):
    m = re.match(r"v?(\d+)\.(\d+)\.(\d+)$", str(v or "").strip())
    return tuple(int(x) for x in m.groups()) if m else None


def compare(current, latest):
    """Return the line to print for a current and latest version string."""
    cur, new = parse(current), parse(latest)
    if not new:
        return f"could not check: unexpected release tag {latest!r}"
    if cur and new > cur:
        return f"update available: {current} -> {latest.lstrip('v')} {PAGE}"
    return f"up to date: {current}"


def main():
    try:
        req = urllib.request.Request(API, headers={"Accept": "application/vnd.github+json",
                                                   "User-Agent": "wordpress-site-cleanup-audit"})
        with urllib.request.urlopen(req, timeout=8) as r:
            tag = json.load(r).get("tag_name", "")
    except Exception as e:  # no network, blocked, rate-limited: never fail the audit
        print(f"could not check: {type(e).__name__}")
        return
    print(compare(VERSION, tag))


if __name__ == "__main__":
    main()
