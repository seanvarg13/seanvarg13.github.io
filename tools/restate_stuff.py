#!/usr/bin/env python3
"""The stored seasons' Stuff+ worked out again without the models, by build_data.py's own rules (STUFF_SLOPE, STUFF_RIDE, graded_as, stuff_score), from the expected whiffs each pitch type
got day by day (hist/ars-*.js) and the types' league averages (consts.stuff.types). Rewrites every pitcher's m.stuff, consts.stuff.slope and the day rows' stgap / stxw (days files and a season file's own `rows`); the rest of a file
stays byte for byte. For after one of those rules changes; new models need a rescore.

    python3 tools/restate_stuff.py --check        # says what would change, writes nothing
    python3 tools/restate_stuff.py [mlb-2025 …]

Then what's made from them: build_career.py (season_bb), build_similar.py, build_lg.cjs, build_home.cjs, build_topxw.cjs."""
import gzip
import json
import re
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_data as bd  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def text(f: Path):
    """a file or its packed twin: (path, text)"""
    if f.exists():
        return f, f.read_text(encoding="utf-8")
    g = Path(str(f) + ".gz")
    return (g, gzip.decompress(g.read_bytes()).decode()) if g.exists() else (None, None)


def cut(t: str, mark: str):
    i = t.index("{", t.index(mark) + len(mark)); j = t.rindex("}") + 1; d = json.loads(t[i:j])
    kw = next((k for k in ({}, {"ensure_ascii": False}) if json.dumps(d, separators=(",", ":"), **k) == t[i:j]), None)
    if kw is None:
        raise SystemExit(f"{mark}: not written the way this reads it; left alone")
    return d, lambda: t[:i] + json.dumps(d, separators=(",", ":"), **kw) + t[j:]


def restate(f: Path, write: bool) -> tuple:
    live = f.name == "data.js"; t = f.read_text(encoding="utf-8"); key = f"mlb-{re.search(r'\"season\":(\d{4})', t).group(1)}" if live else f.stem
    d, out = cut(t, "window.DRAFT_DATA" if live else f'window.DRAFT_HIST["{key}"]'); H = d["meta"] if live else d; sc = (H.get("consts") or {}).get("stuff"); DF = (H.get("dayFields") or {}).get("P") or []
    for a, b in (("stbw", "stgap"), ("stbg", "stxw")):
        if a in DF:
            DF[DF.index(a)] = b
    gone = 0; moved = []; n = 0; miss = 0
    if sc:
        sc.pop("slope", None); sc["slope"] = bd.STUFF_SLOPE; T = sc["types"]; lg = sc["lgW"] / 100; F = bd.ARS_DAY; iN, iW, iV = F.index("n"), F.index("w"), F.index("ivb")
        at = text(ROOT / "hist" / f"ars-{key[4:] if key.startswith('mlb-') else key}.js")[1]; ars = cut(at, f'window.DRAFT_ARS["{key}"]')[0] if at else {}
        dp, dt = text(ROOT / ("days-p.js" if live else f"hist/days-{key[4:] if key.startswith('mlb-') else key}.js")); days, dout = cut(dt, "window.DRAFT_DAYS," if live else f'window.DRAFT_HIST_DAYS["{key}"]') if dt else ({}, None)
        ig, ix, istn = (DF.index(k) for k in ("stgap", "stxw", "stn")) if "stgap" in DF else (0, 1 << 30, 0)
        for p in d["players"]:
            if p["type"] != "P":
                continue
            rows = ars.get(f"P{p['id']}") or []; ty = defaultdict(lambda: [0, 0.0]); D = defaultdict(lambda: [0, 0.0, 0.0]); N = G = 0
            for r in rows:
                ty[r[4]][0] += r[iN]; ty[r[4]][1] += r[iV]
            how = {}
            ride = {a[0]: a[3] for a in (p.get("ctx") or {}).get("arsenal") or []}          # as stored: the page grades by the same tenth
            for pt, (k, v) in ty.items():
                g = bd.graded_as(pt, ride.get(pt, v / k)); how[pt] = ((T[g][1] / 100 if g in T else lg), bd.STUFF_SLOPE.get(g, bd.STUFF_SLOPE[""]))
            for r in rows:
                b, s = how[r[4]]; g = s * (r[iW] - r[iN] * b); N += r[iN]; G += g
                q = D[tuple(r[:3])]; q[0] += r[iN]; q[1] += g; q[2] += r[iN] * b + g
            if p["m"].get("swhf") is not None:
                n += 1; v = bd.stuff_score(N, G, lg) if N else None; moved += [abs((v or 0) - (p["m"].get("stuff") or 0))] if v != p["m"].get("stuff") else []; p["m"]["stuff"] = v
                miss += N != ((p.get("ctx") or {}).get("st") or [0])[0]
            Y = defaultdict(lambda: [0, 0.0, 0.0])                                             # and the year by hand and venue, the season file's own rows: what a split or a span of seasons adds up
            for (_, h, v), q in D.items():
                a = Y[(0, h, v)]; a[0] += q[0]; a[1] += q[1]; a[2] += q[2]
            for r, by in [(r, D) for r in days.get(f"P{p['id']}") or []] + [(r, Y) for r in (d.get("rows") or {}).get(f"P{p['id']}") or []]:
                if len(r) <= ix:
                    continue
                q = by.get(tuple(r[:3])); gone += (q[0] if q else 0) != r[istn]
                r[ig], r[ix] = (round(q[1], 3), round(q[2], 3)) if q else (0.0, 0.0)
        if write and dout:
            nt = dout()
            if nt != dt:
                dp.write_bytes(gzip.compress(nt.encode(), 6, mtime=0)) if dp.suffix == ".gz" else dp.write_text(nt, encoding="utf-8")
    nt = out()
    if write and nt != t:
        f.write_text(nt, encoding="utf-8")
    return f"{f.name:24s}{'' if 'stgap' in DF else ' (no Stuff+ in its day rows)'} {n:5d} pitchers  {len(moved):4d} moved" + (f", {max(moved):.1f} at most" if moved else "") + (f"  !! {miss} pitchers, {gone} day rows whose pitches don't match" if miss or gone else ""), len(moved)


if __name__ == "__main__":
    only = [a for a in sys.argv[1:] if not a.startswith("--")]; w = "--check" not in sys.argv
    files = [f for f in [ROOT / "data.js"] + sorted(f for f in (ROOT / "hist").glob("*.js") if re.fullmatch(r"(mlb|aaa|aa|ap|a)-\d{4}(-post|-spring)?\.js", f.name)) if not only or f.stem in only]
    with ProcessPoolExecutor(3) as ex:
        res = list(ex.map(restate, files, [w] * len(files)))
    print(*[r[0] for r in res], sep="\n"); print(sum(r[1] for r in res), "numbers", "moved" if w else "would move")
