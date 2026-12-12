#!/bin/bash
# Classify new rows as the collectors add them; stop after an hour with nothing new while no collector runs.
# On motdang-server (2 cores, 3.8 GB, shared with the Mot Dang builds): one shard of short batches, each
# holding the Mot Dang build lock (/srv/state/docs.lock), so a build waits at most one batch and the two
# never run at once.
#   SS_SHARDS (1)  SS_WORKERS (4)  SS_LIMIT (500)   the laptop ran 3 shards × 12 workers × 8000
cd "$(dirname "$0")/.."
SHARDS=${SS_SHARDS:-1}; WORKERS=${SS_WORKERS:-4}; LIMIT=${SS_LIMIT:-500}
LOCK=/srv/state/docs.lock
[ -e "$LOCK" ] && command -v flock >/dev/null && exec 7>>"$LOCK" || LOCK=
idle=0
while true; do
  n=$(sqlite3 data/catalog.sqlite "SELECT count(DISTINCT image_url) FROM items WHERE sha1 IS NULL AND image_url NOT IN (SELECT image_url FROM fetch_fail)")
  if [ "$n" -gt 0 ]; then
    [ -n "$LOCK" ] && until flock -n 7; do sleep 60; done
    for ((i = 0; i < SHARDS; i++)); do
      .venv/bin/python vision/classify.py --workers "$WORKERS" --limit "$LIMIT" --shard $i/$SHARDS 2>&1 | grep --line-buffered -v -E "WARN|HF Hub" | sed -u "s/^/[$i] /" &
    done
    wait
    [ -n "$LOCK" ] && flock -u 7
    idle=0
  else
    pgrep -f "collect/(bsky|gdelt).py" >/dev/null || idle=$((idle+1))
    [ $idle -ge 12 ] && break
    sleep 300
  fi
done
echo "classify loop finished"
