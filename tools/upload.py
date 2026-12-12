"""upload.py — new pictures and this build's rows to the R2 bucket "split-screen", then a look from outside.

    python tools/upload.py

Pictures already there are left alone. Rows of the three newest builds stay, so a page opened before a rebuild goes on working.
Account key: ~/.tokens/R2_ACCOUNT_KEY.json, or $R2_KEY_FILE.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROWS = ROOT / "build" / "media" / "data"
THUMBS = ROOT / "data" / "thumbs"
MEDIA_URL = os.environ.get("MEDIA_URL", "https://split-screen-media.nanobotco.workers.dev").rstrip("/")
BUCKET = "r2:split-screen"
KEEP = 3


def env():
    k = json.loads(Path(os.environ.get("R2_KEY_FILE", Path.home() / ".tokens" / "R2_ACCOUNT_KEY.json")).read_text())
    return {**os.environ, "RCLONE_CONFIG_R2_TYPE": "s3", "RCLONE_CONFIG_R2_PROVIDER": "Cloudflare",
            "RCLONE_CONFIG_R2_ACCESS_KEY_ID": k["accessKeyId"], "RCLONE_CONFIG_R2_SECRET_ACCESS_KEY": k["secretAccessKey"],
            "RCLONE_CONFIG_R2_ENDPOINT": f"https://{k['accountId']}.r2.cloudflarestorage.com", "RCLONE_CONFIG_R2_NO_CHECK_BUCKET": "true"}


def rclone(*a):
    r = subprocess.run(["rclone", *a], env=env(), capture_output=True, text=True)
    if r.returncode:
        sys.exit("rclone " + a[0] + " failed: " + r.stderr[-800:])
    return r.stdout


def main():
    build = sorted(p.name for p in ROWS.iterdir())[-1]
    t = time.time()
    rclone("copy", str(THUMBS), f"{BUCKET}/img", "--include", "*.jpg", "--size-only", "--fast-list",
           "--transfers", "160", "--checkers", "32", "--buffer-size", "0", "--s3-no-head", "--s3-disable-checksum")
    rclone("copy", str(ROWS / build), f"{BUCKET}/data/{build}")
    for wall in ("left", "right", "thing", "face"):
        for ext in ("json", "idx", "words", "dir"):
            sent, url = ROWS / build / f"{wall}.{ext}", f"{MEDIA_URL}/data/{build}/{wall}.{ext}"
            packed = ext in ("idx", "dir")   # Cloudflare gives no length for gzip files: read those whole
            q = urllib.request.Request(url, method="GET" if packed else "HEAD",
                                       headers={"user-agent": "split-screen-upload", "accept-encoding": "gzip" if packed else "identity"})
            with urllib.request.urlopen(q, timeout=60) as r:
                same = r.read() == sent.read_bytes() if packed else int(r.headers.get("content-length") or -1) == sent.stat().st_size
            if not same:
                sys.exit(f"{wall}.{ext}: what comes back from storage is not what was sent")
    for old in sorted(x.strip("/") for x in rclone("lsf", f"{BUCKET}/data", "--dirs-only").split())[:-KEEP]:
        rclone("purge", f"{BUCKET}/data/{old}")
    print(f"storage: rows {build}, {len(list(THUMBS.glob('*.jpg')))} pictures, {time.time() - t:.0f} s")


if __name__ == "__main__":
    main()
