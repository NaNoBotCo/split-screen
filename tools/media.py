"""media.py — what a wall reads from Cloudflare storage, written so a phone loads a page at a time.

For each wall, in build/media/data/<build>/:
  <wall>.json   every row, newest first, one per line: valid JSON, and readable in byte ranges
  <wall>.idx    gzip: a small header, then one column after another (offsets, family, likes, day, doom, thing, flags)
  <wall>.words  every word in the headlines with the rows it is in, sorted
  <wall>.dir    gzip: where each three-letter start begins in .words
"""
from __future__ import annotations

import datetime as dt
import gzip
import json
import re
import unicodedata
from array import array

import numpy as np

CHUNK = 16        # rows to one byte offset
RADIUS = 8        # bits of perceptual hash: the same picture recropped
WORD = re.compile(r"\w{2,}")
DIGITS = "0123456789abcdefghijklmnopqrstuvwxyz"


def families(items):
    """Same file, or within 8 bits of the first picture of a family: that family. In row order, as the walls did it in the browser."""
    lead = np.zeros(len(items) + 1, np.uint64)
    m, by_sha, out = 0, {}, np.zeros(len(items), np.uint32)
    for i, it in enumerate(items):
        f = by_sha.get(it["s"])
        if f is None:
            p = np.uint64(int(it["p"], 16))
            near = np.bitwise_count(lead[:m] ^ p) <= RADIUS
            f = int(near.argmax()) if m and near.any() else -1
            if f < 0:
                f, lead[m] = m, p
                m += 1
            by_sha[it["s"]] = f
        out[i] = f
    return out, m


def b36(n):
    s = ""
    while True:
        n, r = divmod(n, 36)
        s = DIGITS[r] + s
        if not n:
            return s


def words(items):
    at = {}
    for i, it in enumerate(items):
        for w in set(WORD.findall(unicodedata.normalize("NFKC", it["h"]).lower())):
            at.setdefault(w, array("I")).append(i)
    return at


def write(out, slug, items, have, start):
    out.mkdir(parents=True, exist_ok=True)
    n = len(items)
    offs, pos = [], 0
    with open(out / f"{slug}.json", "wb") as f:
        for i, it in enumerate(items):
            line = (b"[\n" if i == 0 else b",\n") + json.dumps(it, separators=(",", ":")).encode()
            if i % CHUNK == 0:
                offs.append(pos + 2)
            f.write(line)
            pos += len(line)
        f.write(b"\n]\n" if n else b"[]\n")
        offs.append(pos)
    fam, nf = families(items)
    things = sorted({x["t"] for x in items})
    tn = {t: i for i, t in enumerate(things)}
    day0 = dt.date.fromisoformat(start)
    head = json.dumps({"n": n, "chunk": CHUNK, "offs": len(offs), "families": nf, "start": start, "things": things}, ensure_ascii=True).encode()
    head += b" " * (-(len(head) + 4) % 4)
    cols = [np.array(offs, np.uint32), fam.astype(np.uint32), np.array([x["e"] or 0 for x in items], np.uint32),
            np.array([(dt.date.fromisoformat(x["d"]) - day0).days for x in items], np.uint16),
            np.array([min(65535, round((x["doom"] or 0) * 1000)) for x in items], np.uint16),
            np.array([tn[x["t"]] for x in items], np.uint8), np.array([x["s"] in have for x in items], np.uint8)]
    (out / f"{slug}.idx").write_bytes(gzip.compress(len(head).to_bytes(4, "little") + head + b"".join(c.tobytes() for c in cols), 9))
    at, pos, starts, last = words(items), 0, [], None
    with open(out / f"{slug}.words", "wb") as f:
        for w in sorted(at):
            if w[:3] != last:
                last = w[:3]
                starts.append([last, pos])
            prev, s = 0, []
            for r in at[w]:
                s.append(b36(r - prev))
                prev = r
            line = f"{w}\t{','.join(s)}\n".encode()
            f.write(line)
            pos += len(line)
    (out / f"{slug}.dir").write_bytes(gzip.compress(json.dumps(starts + [["", pos]], ensure_ascii=True, separators=(",", ":")).encode(), 9))
    return {"rows": n, "families": nf, "with_picture": int(cols[-1].sum()), "words": len(at)}
