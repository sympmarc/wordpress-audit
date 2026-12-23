#!/usr/bin/env bash
# Build the skill ZIPs in dist/:
#   wordpress-site-cleanup-audit-claude.zip        skill folder at the top level (Claude, OpenAI, GitHub Copilot)
#   wordpress-site-cleanup-audit-m365-copilot.zip  SKILL.md at the top level, no enclosing folder
#                                                  (Microsoft 365 Copilot Chat requires this layout)
# Both include openpyxl and et_xmlfile (pure Python, MIT) in scripts/vendor/, for assistants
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
vendor="$stage/$name/scripts/vendor"
mkdir -p "$vendor/licenses" "$stage/wheels"
python3 -m pip download -q --no-deps --only-binary=:all: -d "$stage/wheels" \
  "openpyxl==$OPENPYXL" "et_xmlfile==$ET_XMLFILE"
for w in "$stage"/wheels/*.whl; do
  python3 - "$w" "$vendor" <<'PY'
import sys, zipfile
wheel, dest = sys.argv[1], sys.argv[2]
with zipfile.ZipFile(wheel) as z:
    for n in z.namelist():
        top = n.split("/")[0]
        if top.endswith(".dist-info"):
            if n.split("/")[-1].upper().startswith(("LICENCE", "LICENSE", "AUTHORS")):
                pkg = top.split("-")[0]
                with open(f"{dest}/licenses/{pkg}-{n.split('/')[-1]}", "wb") as f:
                    f.write(z.read(n))
        elif not n.endswith("/"):
            z.extract(n, dest)
PY
done
cat > "$vendor/README.txt" <<TXT
openpyxl $OPENPYXL and et_xmlfile $ET_XMLFILE, unchanged, from PyPI. Both are MIT-licensed
(et_xmlfile also includes code under the Python Software Foundation licence); the notices are
in licenses/. They are used only when openpyxl isn't installed (see ../vendor_path.py).
TXT
mkdir -p dist
rm -f "dist/$name-claude.zip" "dist/$name-m365-copilot.zip"
(cd "$stage" && zip -qr -X "$OLDPWD/dist/$name-claude.zip" "$name" -x '*.DS_Store' '*__pycache__*')
(cd "$stage/$name" && zip -qr -X "$OLDPWD/dist/$name-m365-copilot.zip" . -x '*.DS_Store' '*__pycache__*')
for f in dist/*.zip; do
  echo "== $f ($(du -k "$f" | cut -f1) KB, $(unzip -l "$f" | tail -1 | awk '{print $2}') files)"
  unzip -l "$f" | tail -n +4 | head -n -2 | grep -v "/vendor/openpyxl/\|/vendor/et_xmlfile/\|^.*vendor/openpyxl\|vendor/et_xmlfile" || true
done
