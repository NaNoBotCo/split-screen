#!/bin/zsh
# Twice a day on motdang-server, from /srv/split-screen (cron 30 0,12 UTC = 07:30 and 19:30 in Thailand;
# moved from the laptop 2026-10-24): pull new posts from the account feeds, restart the classifier if it
# stopped with work queued, rebuild the site, publish it through a pull request.
#   tools/rebuild.sh            all of it
#   tools/rebuild.sh --no-push  the same without the pull request
set -euo pipefail
cd "${0:a:h}/.."
export PATH="$HOME/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
echo "== $(date '+%Y-%m-%d %H:%M %Z')"

# new posts since the last run; --snowball adds accounts whose posts were filed RFK-left or right
.venv/bin/python collect/bsky_authors.py --snowball >> logs/authors.log 2>> logs/authors.err || echo "authors: exit $?"

queued=$(sqlite3 data/catalog.sqlite "SELECT count(*) FROM items WHERE sha1 IS NULL AND image_url NOT IN (SELECT image_url FROM fetch_fail)")
if ! pgrep -f tools/classify_loop.sh >/dev/null && [ "$queued" -gt 0 ]; then
  # lowest CPU and disk priority, so the Mot Dang builds on this server come first
  nohup nice -n 19 ionice -c3 tools/classify_loop.sh >> logs/classify.log 2>&1 &
  echo "classifier restarted, $queued queued"
fi

# the site build holds the Mot Dang build lock too: the server has room for one build at a time
flock /srv/state/docs.lock ./publish.sh 2>&1 | grep -v -E "WARN|HF Hub" | tail -2
if [[ "${1:-}" != "--no-push" ]] && [[ -n "$(git status --porcelain -- docs)" ]]; then
  git add docs
  git -c user.name="NaNoBotCo" -c user.email="NaNoBotCo@users.noreply.github.com" commit -q -m "Rebuild $(date +%Y-%m-%d\ %H:%M): $(sqlite3 data/catalog.sqlite "SELECT count(*) FROM vision WHERE klass='rfk_left'") RFK-left pictures

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
  "$HOME/.claude/bin/pr-push" "$PWD" "Split Screen: scheduled rebuild"
fi
