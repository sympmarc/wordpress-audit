# Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting
# SPDX-License-Identifier: MIT
"""Use the copy of openpyxl shipped in scripts/vendor when it isn't installed.

Some assistants (Microsoft 365 Copilot Chat, for example) run skill scripts without
openpyxl and can't install packages. The release ZIPs include openpyxl and et_xmlfile
in scripts/vendor.zip (both MIT-licensed; notices in vendor-licenses.txt), so the
spreadsheet scripts work there too. One ZIP file keeps the skill's folders shallow:
Copilot refuses files nested more than three folders deep. Python imports from it directly.
An installed openpyxl is always preferred.
"""
import os
import sys

try:
    import openpyxl  # noqa: F401
except ImportError:
    _vendor = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor.zip")
    if os.path.isfile(_vendor) and _vendor not in sys.path:
        sys.path.insert(0, _vendor)
