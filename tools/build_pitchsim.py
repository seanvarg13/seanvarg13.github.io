#!/usr/bin/env python3
"""Build hist/pitchsim.js: each pitcher-season's closest matches by what he throws and how he throws it, 2020 on (Sean, 28 Dec 2026: "comparing pitchers to other pitchers (pitcher and year) based on
like their style of pitch characteristics arm angle velo IVB HVB extension etc. ... compare kyle harrison to andrew heaney"). Results have no part in it: hist/similar.js has those.

Two arsenals are as far apart as the average pitch has to move, in velocity, ride and sweep, to turn one into the other, each pitch counting by how often it's thrown (an earth mover's distance, by
Sinkhorn's method). Pitch names don't count, so one man's slurve can sit against another's slider. Added to that, at half weight, the gap in arm angle, release height and extension. Lefties are only set
against lefties. Match = 100 less 10 for each unit of distance. Tried on 410 pitcher-seasons with a neighbor: his own next or last season comes out first of ~1,500 for 76% and in the first ten for 98%.

Arm angle and release height are Savant's leaderboard (its first season is 2020); a finished season is asked for once and then read back from the file.    python3 build_pitchsim.py"""
import csv
import io
import json
import sys
import urllib.request
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
if not (HERE / "data.js").exists():
    HERE = HERE.parent                                          # run from tools/ by hand
OUT = HERE / "hist" / "pitchsim.js"
URL = ("https://baseballsavant.mlb.com/leaderboard/pitcher-arm-angles?batSide=&dateStart={y}-03-01&dateEnd={y}-11-30&gameType=R&groupBy=&min=1&minGroupPitches=1&perspective=back&pitchHand="
       "&pitchType=&season={y}&size=small&sort=ascending&team=&csv=true")
PITCH = np.array([2.0, 3.0, 3.5])                               # one unit apart: mph, inches of ride, inches of sweep
SLOT = np.array([7.0, .35, .35]); W_SLOT = .5                   # degrees of arm angle, feet of release height, feet of extension
ASK, OFFER, K, TOP = 40, 150, 6, 15                             # batters faced to have a list, to be on one (60 in 2020), pitches kept, matches kept


def load(f: Path):
    t = f.read_text(encoding="utf-8"); return json.loads(t[t.index("= {") + 2:t.rindex("}") + 1])


def arms(y: int) -> dict:
    with urllib.request.urlopen(urllib.request.Request(URL.format(y=y), headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r:
        rows = list(csv.DictReader(io.StringIO(r.read().decode("utf-8-sig"))))
    out = {int(r["pitcher"]): (r["pitch_hand"], round(float(r["ball_angle"]), 1), round(float(r["release_ball_z"]), 2)) for r in rows if r["ball_angle"] and r["release_ball_z"]}
    if len(out) < 50:
        raise ValueError(f"{len(out)} pitchers")
    return out


def main():
    live = load(HERE / "data.js"); cur = live["meta"]["season"]; F = live["meta"]["arsenalFields"]; at = [F.index(k) for k in ("pt", "n", "velo", "ivb", "hb")]
    had = {}
    if OUT.exists():
        for r in load(OUT)["rows"]:
            had.setdefault(r[1], {})[r[0]] = (r[4], r[5], r[6])
    R = []
    for y in range(2020, cur + 1):
        f = HERE / "hist" / f"mlb-{y}.js"
        if y != cur and not f.exists():
            continue
        arm = had.get(y) if y < cur else None
        if not arm:
            try:
                arm = arms(y)
            except Exception as e:                              # noqa: BLE001
                arm = had.get(y) or {}; print(f"arm angles {y}: {type(e).__name__}: {e}; {len(arm)} kept from the last build")
        for p in (live if y == cur else load(f))["players"]:
            a, ext, bf = arm.get(p["id"]), p["m"].get("ext"), p.get("bf") or 0
            A = [[r[i] for i in at] for r in (p.get("ctx") or {}).get("arsenal") or []] if p["type"] == "P" else []
            A = [r for r in A if None not in r]; n = sum(r[1] for r in A); A = sorted((r for r in A if r[1] >= .03 * n), key=lambda r: -r[1])[:K]
            if not a or ext is None or not A or bf < ASK * (.4 if y == 2020 else 1):
                continue
            R.append([p["id"], y, p["name"], p["team"], a[0], a[1], a[2], ext, int(bf >= (60 if y == 2020 else OFFER)), [[r[0], round(100 * r[1] / n), *(round(v, 1) for v in r[2:])] for r in A], [r[1] / n for r in A]])
    if len(R) < 1000:
        sys.exit(f"pitchsim: only {len(R)} pitcher-seasons, left as it was")
    U = np.full((len(R), K), 1e-9); X = np.full((len(R), K, 3), 1e3)
    for i, r in enumerate(R):
        u = np.array(r.pop()); U[i, :len(u)] = u / u.sum(); X[i, :len(u)] = [q[2:] for q in r[9]]
    S = np.array([[r[5], r[6], r[7]] for r in R]); ID = np.array([r[0] for r in R]); H = np.array([r[4] for r in R]); Q = np.array([r[8] for r in R], bool)
    slot = lambda i, J: W_SLOT * np.sqrt((((S[i] - S[J]) / SLOT) ** 2).mean(-1))  # noqa: E731
    def far(i, J, turns, eps):
        C = np.minimum(np.sqrt((((X[i][None, :, None] - X[J][:, None]) / PITCH) ** 2).sum(-1)), 6); G = np.exp(-C / eps); v = np.ones((len(J), K))
        for _ in range(turns):
            u = U[i][None] / np.einsum("jkl,jl->jk", G, v); v = U[J] / np.einsum("jkl,jk->jl", G, u)
        return (u[:, :, None] * G * v[:, None] * C).sum((1, 2)) + slot(i, J)
    for i, r in enumerate(R):
        J = np.where((H == H[i]) & (ID != ID[i]) & Q)[0]
        J = J[np.argsort(far(i, J, 25, .2))[:80]]; d = far(i, J, 600, .06); o = np.argsort(d)[:TOP]          # a quick pass over everybody, then the near ones to the end
        r.append([[int(J[k]), max(0, round(100 - 10 * float(d[k])))] for k in o])
    OUT.write_text("/* " + "generated by build_pitchsim.py */\nwindow.DRAFT_PITCHSIM = " + json.dumps({"rows": R}, separators=(",", ":"), ensure_ascii=False) + ";\n", encoding="utf-8")
    print(f"hist/pitchsim.js: {len(R)} pitcher-seasons, {OUT.stat().st_size / 1e3:.0f} KB")


if __name__ == "__main__":
    main()
