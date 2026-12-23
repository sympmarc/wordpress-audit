#!/usr/bin/env bash
# Build the skill ZIPs in dist/:
#   wordpress-site-cleanup-audit-claude.zip        skill folder at the top level (Claude, OpenAI, GitHub Copilot)
#   wordpress-site-cleanup-audit-m365-copilot.zip  SKILL.md at the top level, no enclosing folder
#                                                  (Microsoft 365 Copilot Chat requires this layout)
# Both include openpyxl and et_xmlfile (pure Python, MIT) in scripts/vendor.zip, for assistants
# that run scripts without openpyxl and can't install packages. Needs pip and network access.
set -euo pipefail
cd "$(dirname "$0")/.."
name=wordpress-site-cleanup-audit
OPENPYXL=3.1.5
ET_XMLFILE=2.0.0
grep -q "^name: \"\?$name\"\?$" "$name/SKILL.md" || { echo "SKILL.md name does not match folder $name" >&2; exit 1; }
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
cp -R "$name" "$stage/$name"
find "$stage" -name __pycache__ -prune -exec rm -rf {} +
scripts="$stage/$name/scripts"
mkdir -p "$stage/wheels"
python3 -m pip download -q --no-deps --only-binary=:all: -d "$stage/wheels" \
  "openpyxl==$OPENPYXL" "et_xmlfile==$ET_XMLFILE"
# One vendor.zip (Python imports from it) keeps files within Copilot's three-folder limit.
python3 - "$stage/wheels" "$scripts" "$OPENPYXL" "$ET_XMLFILE" <<'PY'
import glob, os, sys, zipfile
wheels, scripts, ov, ev = sys.argv[1:]
notices = [f"openpyxl {ov} and et_xmlfile {ev}, unchanged, from PyPI, in vendor.zip. They are used only\n"
           "when openpyxl isn't installed (see vendor_path.py). Their licences follow.\n"]
with zipfile.ZipFile(os.path.join(scripts, "vendor.zip"), "w", zipfile.ZIP_DEFLATED) as out:
    for wheel in sorted(glob.glob(os.path.join(wheels, "*.whl"))):
        with zipfile.ZipFile(wheel) as z:
            for n in sorted(z.namelist()):
                top = n.split("/")[0]
                if top.endswith(".dist-info"):
                    if n.split("/")[-1].upper().startswith(("LICENCE", "LICENSE", "AUTHORS")):
                        notices.append(f"\n===== {top.split('-')[0]}: {n.split('/')[-1]} =====\n\n"
                                       + z.read(n).decode("utf-8", "replace"))
                elif not n.endswith("/"):
                    out.writestr(n, z.read(n))
with open(os.path.join(scripts, "vendor-licenses.txt"), "w", encoding="utf-8") as f:
    f.write("".join(notices))
PY
mkdir -p dist
rm -f "dist/$name-claude.zip" "dist/$name-m365-copilot.zip"
(cd "$stage" && zip -qr -X "$OLDPWD/dist/$name-claude.zip" "$name" -x '*.DS_Store' '*__pycache__*')
(cd "$stage/$name" && zip -qr -X "$OLDPWD/dist/$name-m365-copilot.zip" . -x '*.DS_Store' '*__pycache__*')
for f in dist/*.zip; do
  echo "== $f ($(du -k "$f" | cut -f1) KB, $(unzip -l "$f" | tail -1 | awk '{print $2}') files)"
  unzip -l "$f" | tail -n +4 | head -n -2
done
