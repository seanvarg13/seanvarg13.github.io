#!/usr/bin/env python3
"""hist/pitchheat.js: which of a pitch's characteristics go with strikeouts, pitch type by pitch type, and where each number stands among pitches of its type (the Pitches tab's colors). Run by hand after the
pitch models are retrained: python3 tools/models/pitch_heat.py (reads hist/ps and hist/pn; about half a minute).

Sean, 31 Dec 2026: "heat map the categories based on ability to generate more whiffs ... if say lower or higher doesnt really change the impact on whiffs/ks then dont heat map that". Every pitcher-season-pitch of
MIN+ since 2015 is one row. What happened on it, in strikeouts (.70 whiffs a swing, .40 called strikes a pitch, .35 fouls a contact: Stuff xK%'s weights), is fitted to its speed, movement, spin and release together,
and its whiffs alone the same way. A characteristic is colored for that type when a usual step up in it (one standard deviation) moves strikeouts by STEP points or more, whiffs the same way, with the error judged by
pitcher (T), and the same way in both halves of the seasons."""
import glob
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[2]
MIN, STEP, T = 200, .5, 3.0
SHAPE, REL = ["velo", "ivb", "hb", "spin"], ["ext", "rz", "rx", "arm"]
MERGE = {"CS": "CU", "FO": "FS", "FA": "FF"}


def rows():
    out = []
    for f in glob.glob(str(HERE / "hist" / "p[sn]" / "*.js")):
        t = open(f).read(); o = json.loads(t[t.index("]=") + 2:].rstrip().rstrip(";")); F = o["F"][6:]
        for pid, s in o["p"].items():
            for key, rr in s.items():
                if not key.startswith("mlb-"):
                    continue
                lg = o["lg"][key]; S = {}
                for r in rr:
                    a = S.setdefault(r[5], np.zeros(len(F))); a += r[6:]
                for pt, a in S.items():
                    g = dict(zip(F, a)); n, sw, ct = g["n"], g["sw"], g["sw"] - g["wh"]
                    if n < MIN or sw < 50 or not ct or pt not in lg["sh"]:
                        continue
                    z = lg["sh"][pt]; L = lg["L"]; w = {"velo": g["velo"] / n, "ivb": g["ivb"] / n, "hb": g["hb"] / n, "spin": g["spin"] / g["spn"] if g["spn"] else None}
                    w.update({"ext": g["ex"] / g["rn"], "rz": g["rz"] / g["rn"], "rx": g["rx"] / g["rn"]} if g["rn"] else {}); w["arm"] = g["aa"] / g["an"] if g["an"] else None
                    A = [100 * g["wh"] / sw, 100 * g["cst"] / n, 100 * g["fo"] / ct]; X = [100 * g["wl"] / sw + z[0], 100 * g["xc"] / n + z[1], 100 * g["fl"] / ct + z[2]]
                    k = lambda R: sum(c * (r - l) for c, r, l in zip((.70, .40, .35), R, L))  # noqa: E731
                    w.update(pid=int(pid), y=int(key[-4:]), pt=MERGE.get(pt, pt), n=n, sw=sw, ct=ct, wh=A[0], k=k(A), wh0=A[0] - L[0], xw=X[0], xc=X[1], xf=X[2], xk=max(0, lg["k"] + k(X)))
                    out.append(w)
    return out


def fit(R, cols, y):
    """{characteristic: (points a standard deviation up, t by pitcher)}, each season at its own level"""
    X = np.array([[r[c] for c in cols] for r in R], float); v = np.array([r[y] for r in R]); w = np.sqrt(np.array([min(r["n"], 1500) for r in R])); sd = X.std(0); X = (X - X.mean(0)) / sd
    Y = sorted({r["y"] for r in R}); D = np.array([[r["y"] == q for q in Y] for r in R], float); M = np.hstack([X, D]) * w[:, None]; B = np.linalg.pinv(M.T @ M); b = B @ M.T @ (v * w); e = (v * w - M @ b)[:, None] * M
    ids = np.array([r["pid"] for r in R]); _, j = np.unique(ids, return_inverse=True); S = np.zeros((j.max() + 1, M.shape[1])); np.add.at(S, j, e); V = B @ (S.T @ S) @ B
    return {c: (b[i], b[i] / np.sqrt(V[i, i])) for i, c in enumerate(cols)}


def main():
    A = rows(); out = {}; print(len(A), "pitcher-season-pitches")
    for pt in sorted({r["pt"] for r in A}):
        R = [r for r in A if r["pt"] == pt]
        if len(R) < 100:
            continue
        d = {}
        for cols, keep in ((SHAPE + REL[:3], SHAPE + REL[:3]), (SHAPE + ["ext", "arm"], ["arm"])):   # the arm angle is measured since 2020 only, and it and the release height and side say much the same: its own fit, without them
            Q = [r for r in R if all(r.get(c) is not None for c in cols)]
            if len(Q) < 150:
                continue
            ys = sorted(r["y"] for r in Q); mid = ys[len(ys) // 2]; f, w = fit(Q, cols, "k"), fit(Q, cols, "wh0"); h = [fit(q, cols, "k") for q in ([r for r in Q if r["y"] < mid], [r for r in Q if r["y"] >= mid]) if len(q) > 60]
            for c in keep:
                s = np.sign(f[c][0]); ok = abs(f[c][0]) >= STEP and abs(f[c][1]) >= T and np.sign(w[c][0]) == s and all(np.sign(x[c][0]) == s for x in h); d[c] = int(s) if ok else 0
            print(f"{pt} {len(Q):5d}  " + "  ".join(f"{c} k{f[c][0]:+.1f} w{w[c][0]:+.1f} t{f[c][1]:+.1f}{'*' if d[c] else ' '}" for c in keep))
        q = {}
        for c in [*SHAPE, *REL, "xk", "xw", "xc", "xf", "wh"]:
            v = [r[c] for r in R if r.get(c) is not None]
            if len(v) >= 100:
                q[c] = [round(float(x), 2) for x in np.percentile(v, np.arange(0, 101, 5))]
        out[pt] = {"d": {c: s for c, s in d.items() if s}, "q": q}
    by = {}                                                     # all his pitches together: the three rates and what they come to, for the last table
    for r in A:
        by.setdefault((r["pid"], r["y"]), []).append(r)
    q = {c: [] for c in ("xk", "xw", "xc", "xf", "wh")}
    for g in by.values():
        n = sum(r["n"] for r in g)
        if n >= 500:
            for c in REL:
                u = [r for r in g if r.get(c) is not None]
                if sum(r["n"] for r in u) >= .9 * n:
                    q.setdefault(c, []).append(sum(r["n"] * r[c] for r in u) / sum(r["n"] for r in u))
            for c in ("xk", "xw", "xc", "xf", "wh"):
                u = [r["sw"] if c in ("xw", "wh") else r["ct"] if c == "xf" else r["n"] for r in g]; q[c].append(sum(a * r[c] for a, r in zip(u, g)) / sum(u))
    out[""] = {"d": {}, "q": {c: [round(float(x), 2) for x in np.percentile(v, np.arange(0, 101, 5))] for c, v in q.items()}}
    (HERE / "hist" / "pitchheat.js").write_text("window.DRAFT_PITCHHEAT=" + json.dumps(out, separators=(",", ":")) + ";\n"); print((HERE / "hist" / "pitchheat.js").stat().st_size, "bytes")


if __name__ == "__main__":
    sys.exit(main())
