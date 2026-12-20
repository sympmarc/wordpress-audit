#!/usr/bin/env bash
# Build the skill ZIPs in dist/:
#   wordpress-site-cleanup-audit-claude.zip     skill folder at the top level (Claude, OpenAI, GitHub Copilot)
#   wordpress-site-cleanup-audit-m365-copilot.zip  SKILL.md at the top level, no enclosing folder
#                                               (Microsoft 365 Copilot Chat requires this layout)
set -euo pipefail
cd "$(dirname "$0")/.."
name=wordpress-site-cleanup-audit
grep -q "^name: \"\?$name\"\?$" "$name/SKILL.md" || { echo "SKILL.md name does not match folder $name" >&2; exit 1; }
find "$name" -name __pycache__ -prune -exec rm -rf {} +
mkdir -p dist
rm -f "dist/$name-claude.zip" "dist/$name-m365-copilot.zip"
zip -qr "dist/$name-claude.zip" "$name" -x '*.DS_Store'
(cd "$name" && zip -qr "../dist/$name-m365-copilot.zip" . -x '*.DS_Store')
for f in dist/*.zip; do echo "== $f"; unzip -l "$f" | tail -n +4 | head -n -2; done
