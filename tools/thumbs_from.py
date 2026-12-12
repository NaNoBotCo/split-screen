"""thumbs_from.py — 320-pixel pictures from a folder of saved ones, for the pictures that are not on the server.

    python3 tools/thumbs_from.py <folder of pictures> <folder for the small ones>

Goes on where it stopped. Copy the small ones into data/thumbs on the server; the next rebuild sends them to storage.
"""
from __future__ import annotations

import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image

NAME = re.compile(r"[0-9a-f]{40}\.jpg")


def one(job):
    src, dest = job
    try:
        im = Image.open(src).convert("RGB")
        im.thumbnail((320, 320))
        part = dest + ".part"
        im.save(part, "JPEG", quality=74, optimize=True)
        os.rename(part, dest)
        return 1
    except Exception as e:  # noqa: BLE001
        print("skipped", src, type(e).__name__, flush=True)
        return 0


def main():
    src, dest = sys.argv[1], Path(sys.argv[2])
    dest.mkdir(parents=True, exist_ok=True)
    done = set(os.listdir(dest))
    jobs = [(os.path.join(d, f), str(dest / f)) for d, _, fs in os.walk(src) for f in fs if NAME.fullmatch(f) and f not in done]
    print(f"{len(done)} made before, {len(jobs)} to make", flush=True)
    with ProcessPoolExecutor() as ex:
        n = 0
        for k, ok in enumerate(ex.map(one, jobs, chunksize=64), 1):
            n += ok
            if k % 10000 == 0:
                print(k, flush=True)
    print(f"{n} made, {len(jobs) - n} skipped")


if __name__ == "__main__":
    main()
