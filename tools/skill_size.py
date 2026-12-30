#!/usr/bin/env python3
"""Report SKILL.md's size by section (#144).

Microsoft 365 Copilot Chat refuses a SKILL.md of 20,000 characters or more, and the
tests warn from 19,500. Run this before adding instructions, to see where the room is:

    python3 tools/skill_size.py [path/to/SKILL.md]

Sections are split at "## " headings (the front matter and text before the first one
count as "Top"), and listed largest first. New instructions belong in references/
unless every run needs them.
"""
import pathlib
import re
import sys

LIMIT = 20000
WARN = 19500


def sections(text):
    """Return [(heading, characters)] in file order."""
    parts, name, start = [], "Top (front matter, rules)", 0
    for m in re.finditer(r"^## .*$", text, flags=re.M):
        parts.append((name, m.start() - start))
        name, start = m.group(0)[3:].strip(), m.start()
    parts.append((name, len(text) - start))
    return parts


def main(argv):
    path = pathlib.Path(argv[1]) if len(argv) > 1 else (
        pathlib.Path(__file__).resolve().parent.parent / "wordpress-site-cleanup-audit" / "SKILL.md")
    text = path.read_text(encoding="utf-8")
    rows = sorted(sections(text), key=lambda r: -r[1])
    width = max(len(n) for n, _ in rows)
    print(f"SKILL.md: {len(text):,} characters. Copilot's limit is {LIMIT:,}; "
          f"tests warn from {WARN:,}. Room before the warning: {WARN - len(text):,}.")
    for name, size in rows:
        print(f"  {name:<{width}}  {size:>6,}  {size * 100 / len(text):4.1f}%")
    return 0 if len(text) < LIMIT else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
