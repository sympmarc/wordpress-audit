#!/usr/bin/env bash
# Build dist/wordpress-site-cleanup-audit.zip with the skill folder at the top level, as Claude expects.
set -euo pipefail
cd "$(dirname "$0")/.."
name=wordpress-site-cleanup-audit
grep -q "^name: \"\?$name\"\?$" "$name/SKILL.md" || { echo "SKILL.md name does not match folder $name" >&2; exit 1; }
find "$name" -name __pycache__ -prune -exec rm -rf {} +
mkdir -p dist
rm -f "dist/$name.zip"
zip -qr "dist/$name.zip" "$name" -x '*.DS_Store'
unzip -l "dist/$name.zip"
