#!/bin/bash
# Numbers, pages, card, checks; new pictures and this build's rows → Cloudflare storage; then build/site → docs/.
# GitHub Pages serves docs/ from main; the pictures and rows come from media/worker.js.
#
#   ./publish.sh
#
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONUTF8=1
PY=.venv/bin/python
SITE_URL="${SITE_URL:-https://nanobotco.github.io/split-screen}"
STYLE="$HOME/.claude/bin/stylecheck.py"

$PY tools/tally.py
SITE_URL="$SITE_URL" $PY tools/site.py
$PY tools/card.py
if [ -f "$STYLE" ]; then
  python3 "$STYLE" build/site README.md || { echo "REFUSED: style. See ~/.claude/STYLE.md"; exit 4; }
fi
if grep -rl "/Users/" build/site >/dev/null 2>&1; then
  echo "REFUSED: host paths found in build/site"; exit 2
fi
$PY tools/upload.py
# GitHub's limits: 100 MB for one file, 1 GB for a Pages site. Over either, the push fails after docs/ is already replaced.
big=$(find build/site -type f -size +95M | head -3); size=$(du -sm build/site | cut -f1)
if [ -n "$big" ] || [ "$size" -gt 950 ]; then
  echo "REFUSED: too big for GitHub Pages, ${size} MB. Files over 95 MB: ${big:-none}"; exit 5
fi
rm -rf docs
cp -R build/site docs
touch docs/.nojekyll
echo "docs/ ← $(find docs -name 'index.html' | wc -l | tr -d ' ') pages, $(du -sh docs | cut -f1)"
