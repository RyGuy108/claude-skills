#!/usr/bin/env bash
# Build one upload-ready zip per skill into dist/: dist/<skill>.zip holds <skill>/SKILL.md
# (plus any other files in the skill folder), which is the layout the Claude app expects.
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf dist
mkdir -p dist
for dir in skills/*/; do
  name="$(basename "$dir")"
  [ -f "$dir/SKILL.md" ] || { echo "skip $name: no SKILL.md" >&2; continue; }
  (cd skills && zip -qrX "../dist/$name.zip" "$name" -x '*.DS_Store' '*/__pycache__/*' '*/.pytest_cache/*')
  echo "dist/$name.zip"
done
