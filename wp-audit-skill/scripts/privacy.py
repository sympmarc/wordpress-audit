# Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting
# SPDX-License-Identifier: MIT
"""Keep email addresses out of the spreadsheet. Shared by the audit scripts.

File names and web addresses sometimes hold a person's email address
("photo-of-pat@example.org.jpg"). Everything written to the findings and the
spreadsheet goes through redact(), except the User accounts tab, which names staff
accounts on purpose.
"""
import re

PLACEHOLDER = "[email address]"
KEEP_TABS = {"User accounts"}
# No underscore in the domain, so "pat@example.org_thumb.jpg" ends at "org".
_EMAIL = re.compile(r"[\w.+%'-]+(?:@|%40)((?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,})")
_RETINA = re.compile(r"\d+(\.\d+)?x\b", re.I)  # "logo@2x.png" is an image size, not an address


def redact(value):
    if not isinstance(value, str) or ("@" not in value and "%40" not in value):
        return value
    return _EMAIL.sub(lambda m: m.group(0) if _RETINA.match(m.group(1)) else PLACEHOLDER, value)


def has_email(value):
    return redact(value) != value
