# Copyright (c) 2026 Marc D. Anderson, Sympraxis Consulting
# SPDX-License-Identifier: MIT
"""Use the copy of openpyxl shipped with the skill when it isn't installed.

Some assistants (Microsoft 365 Copilot Chat, for example) run skill scripts without
openpyxl and can't install packages. The release ZIPs include openpyxl and et_xmlfile
(both MIT-licensed; notices in references/third-party-licenses.md) inside
scripts/openpyxl_bundle.py, because Copilot accepts only script files in scripts/ and
refuses files nested more than three folders deep. The bundle holds a ZIP of the two
packages; it is written once to a temporary folder and imported from there.
An installed openpyxl is always preferred.
"""
import os
import sys
import tempfile

try:
    import openpyxl  # noqa: F401
except ImportError:
    try:
        import openpyxl_bundle as _b
    except ImportError:
        _b = None
    if _b is not None:
        import base64
        import hashlib
        _data = base64.b64decode(_b.DATA)
        _name = f"wsca-openpyxl-{hashlib.sha256(_data).hexdigest()[:12]}.zip"
        for _dir in (tempfile.gettempdir, os.getcwd, lambda: os.path.dirname(os.path.abspath(__file__))):
            try:
                _path = os.path.join(_dir(), _name)
                if not os.path.isfile(_path):
                    with open(_path + ".part", "wb") as _f:
                        _f.write(_data)
                    os.replace(_path + ".part", _path)
            except OSError:
                continue  # not writable here; try the next folder
            if _path not in sys.path:
                sys.path.insert(0, _path)
            break
