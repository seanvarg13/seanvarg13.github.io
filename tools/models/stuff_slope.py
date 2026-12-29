#!/usr/bin/env python3
"""Fits build_data.py's STUFF_SLOPE from the stored seasons: how much of a pitch's expected-whiff gap to its type shows up in his real whiffs on it (28 Dec 2026). Run by hand after the whiff
model is retrained and the seasons rescored; paste what it prints, then tools/restate_stuff.py. Writes nothing.    python3 tools/models/stuff_slope.py [2020 …]"""
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build_data as bd  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]; PULL = 5000          # swings of the all-types slope mixed into each type's
live = json.loads((t := (ROOT / "data.js").read_text(encoding="utf-8"))[t.index("= {") + 2:t.rindex("}") + 1])["meta"]
F = live["arsenalFields"]; iP, iV, iX, iA, iS = (F.index(k) for k in ("pt", "ivb", "xwhf", "whf", "sw"))
S = defaultdict(lambda: [0.0, 0.0, 0.0])                         # by type: swings, swings x gap², swings x gap x real gap
for y in map(int, sys.argv[1:] or range(2020, live["season"] + 1)):
    f = ROOT / "data.js" if y == live["season"] else ROOT / "hist" / f"mlb-{y}.js"; t = f.read_text(encoding="utf-8"); by = defaultdict(list)
    for p in json.loads(t[t.index("= {") + 2:t.rindex("}") + 1])["players"]:
        for r in ((p.get("ctx") or {}).get("arsenal") or []) if p["type"] == "P" else []:
            if r[iP] not in ("EP", "FA") and r[iX] is not None and r[iA] is not None and r[iS]:
                by[bd.graded_as(r[iP], r[iV])].append((r[iS], r[iX], r[iA]))
    for g, rows in by.items():
        n = sum(r[0] for r in rows); ex, ac = sum(r[0] * r[1] for r in rows) / n, sum(r[0] * r[2] for r in rows) / n
        for w, x, a in rows:
            if w >= 20:
                q = S[g]; q[0] += w; q[1] += w * (x - ex) ** 2; q[2] += w * (x - ex) * (a - ac)
p0 = sum(q[2] for q in S.values()) / sum(q[1] for q in S.values())
out = {g: round(min(1.0, (q[2] + PULL * p0 * q[1] / q[0]) / (q[1] + PULL * q[1] / q[0])), 2) for g, q in sorted(S.items(), key=lambda kv: -kv[1][0]) if q[0] >= 1000}
print("STUFF_SLOPE =", {**out, "": round(p0, 2)}, "\nnow         =", bd.STUFF_SLOPE)
