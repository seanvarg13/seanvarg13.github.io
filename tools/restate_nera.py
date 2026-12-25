#!/usr/bin/env python3
"""The stored seasons' nERA worked out again from the counts each file holds (ctx.ne, HBP, bbl), by build_data.py's own functions. Nothing rebuilds a finished
season, so this is what to run after a weight changes in NERA_W (and in NE in app.js with it): consts.ne and every pitcher's nera are rewritten, the rest of the
file stays byte for byte. A file as it was built changes nothing, which is also the check.

    python3 tools/restate_nera.py --check          # says what would change, writes nothing
    python3 tools/restate_nera.py                  # every stored season and level

Then what's made from them: build_career.py (season_bb), build_similar.py, build_xngap.cjs 2015 … 2026, build_lg.cjs, build_home.cjs, build_topxw.cjs."""
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_data as bd  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
bd.HERE = ROOT                                         # the daily run copies build_data.py there: prior_roles() looks for last season's file beside it


def row(p: dict) -> SimpleNamespace:
    """a stored pitcher as pitcher_metrics' row, as far as nERA reads one"""
    x = p["ctx"]; k, ub, ib, strk, zcon, zsw, fs, fn, ls, ln, gs, gn, outs_s, outs = x["ne"]
    n = {t: ((x.get("bbl") or {}).get(t) or [0])[0] or 0 for t in ("gb", "fb", "ld", "pu")}
    return SimpleNamespace(BF=p["bf"], Kn=k, BBn=ub + ib, nUBB=ub, Strikes=strk, ZCon=zcon, ZSw=zsw, EVFBs=fs, EVFBn=fn, EVLDs=ls, EVLDn=ln, EVGBs=gs, EVGBn=gn, outsS=outs_s, outs=outs,
                           HBP=x["HBP"], Pitches=x["Pitches"], nGB=n["gb"], nFB=n["fb"], nLD=n["ld"], nPU=n["pu"], GS=x["GS"])


def restate(f: Path, write: bool) -> int:
    t = f.read_text(encoding="utf-8"); i = t.index("= {", t.index("window.DRAFT_DATA" if f.name == "data.js" else 'window.DRAFT_HIST["')) + 2; j = t.rindex("}") + 1
    d = json.loads(t[i:j]); H = d.get("meta") if f.name == "data.js" else d; c = H["consts"]
    kw = next((k for k in ({}, {"ensure_ascii": False}) if json.dumps(d, separators=(",", ":"), **k) == t[i:j]), None)
    if kw is None:
        raise SystemExit(f"{f.name}: not written the way this reads it; left alone")
    bd.nera_level("mlb" if f.name == "data.js" else f.name.split("-")[0])
    bd.CONST_MIN_BF = min(20, H.get("refMinPA") or H.get("refPA") or 20)      # the build's own bar: a young season's is under 20 batters
    P = [(p, row(p)) for p in d["players"] if p["type"] == "P" and "ne" in p["ctx"]]
    lv, y = ("mlb", H["season"]) if f.name == "data.js" else f.name[:-3].split("-")[:2]
    prior = None if f.name.count("-") > 1 else bd.prior_roles(lv, y)          # spring's and October's files stand on their own numbers, as they're built
    c["ne"] = bd.nera_league(bd.pd.DataFrame([vars(r) for _, r in P if r.BF >= bd.CONST_MIN_BF]), prior); moved = []
    for p, r in P:
        v = bd.neutral_era(r, c)
        if v != p["m"].get("nera"):
            moved.append(abs((v or 0) - (p["m"].get("nera") or 0)))
        p["m"]["nera"] = v
    out = t[:i] + json.dumps(d, separators=(",", ":"), **kw) + t[j:]
    print(f"{f.name:24s} {len(P):5d} pitchers  {len(moved):4d} moved" + (f", {max(moved):.2f} at most" if moved else "") + ("" if out == t or moved else "  (the league's rates only)"))
    if write and out != t:
        f.write_text(out, encoding="utf-8")
    return len(moved)


if __name__ == "__main__":
    files = [ROOT / "data.js"] + sorted(f for f in (ROOT / "hist").glob("*.js") if re.fullmatch(r"(mlb|aaa|aa|ap|a)-\d{4}(-post|-spring)?\.js", f.name))
    print(sum(restate(f, "--check" not in sys.argv) for f in files), "numbers", "would move" if "--check" in sys.argv else "moved")
