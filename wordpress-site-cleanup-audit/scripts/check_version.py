#!/usr/bin/env python3
# Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting
# SPDX-License-Identifier: MIT
"""Check whether a newer release of the skill has been published on GitHub.

  python3 -I check_version.py

Prints one line and always exits 0, so a failed check never stops an audit:
  up to date: 1.3.0
  update available: 1.3.0 -> 1.4.0 https://github.com/sympmarc/wordpress-audit/releases/latest
  could not check: <reason>
Tries the GitHub releases API, then the repository's version tags with `git ls-remote` (which
works where git is allowed but the API is blocked). Every release gets its tag when it is
published, so the highest tag is the latest release. Standard library and git only. Sends no
information about the site or the user.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scoring import VERSION  # noqa: E402

API = "https://api.github.com/repos/sympmarc/wordpress-audit/releases/latest"
REPO = "https://github.com/sympmarc/wordpress-audit"
PAGE = REPO + "/releases/latest"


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


def reason(e):
    """A short reason that tells failures apart (HTTP 403 is a block, 404 a wrong address...)."""
    if isinstance(e, urllib.error.HTTPError):
        return f"HTTP {e.code}"
    if isinstance(e, urllib.error.URLError):
        return f"no connection ({getattr(e.reason, 'strerror', None) or e.reason})"
    if isinstance(e, RuntimeError) and str(e):
        return str(e)
    return type(e).__name__


def from_api():
    req = urllib.request.Request(API, headers={"Accept": "application/vnd.github+json",
                                               "User-Agent": "wordpress-site-cleanup-audit"})
    with urllib.request.urlopen(req, timeout=8) as r:
        return json.load(r).get("tag_name", "")


def highest_tag(ls_remote_output):
    """The highest vX.Y.Z tag in `git ls-remote --tags` output, compared as versions."""
    tags = set()
    for line in ls_remote_output.splitlines():
        ref = line.split("\t")[-1].strip()
        if ref.endswith("^{}"):
            continue
        name = ref.rsplit("/", 1)[-1]
        if re.fullmatch(r"v\d+\.\d+\.\d+", name):
            tags.add(name)
    return max(tags, key=parse) if tags else ""


def from_git():
    if not shutil.which("git"):
        raise RuntimeError("git not installed")
    out = subprocess.run(["git", "ls-remote", "--tags", REPO], capture_output=True, text=True,
                         timeout=15, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    if out.returncode:
        raise RuntimeError(f"git exit {out.returncode}")
    tag = highest_tag(out.stdout)
    if not tag:
        raise RuntimeError("no version tags")
    return tag


def main():
    failures = []
    for name, fn in (("API", from_api), ("git", from_git)):
        try:
            tag = fn()
        except Exception as e:  # no network, blocked, rate-limited: never fail the audit
            failures.append(f"{name} {reason(e)}")
            continue
        print(compare(VERSION, tag))
        return
    print("could not check: " + "; ".join(failures))


if __name__ == "__main__":
    main()
