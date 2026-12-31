#!/usr/bin/env python3
"""Each pitcher's pitches season by season, for the Pitches tab and the Splits tab's Pitches (Sean, 31 Dec 2026: "a year over year and year by year comparison of all the stuff characteristics for his
pitches ... like Gerrit Cole, I'd like to see what happened in 2023 when his stuff clearly declined", and "month to month away vs home and first half vs second half splits and even platoon splits").

The arsenal files (hist/ars-<season>.js, 5 MB zipped a season) summed by month, half, role, batter's side, park and pitch type, and cut by MLB id so his page reads his own and not twelve seasons of everybody's:

  hist/ps/<id % 256>.js   the finished seasons          window.DRAFT_PITCHES_S["<b>"] = {F, lg, p: {id: {season key: [row, ...]}}}
  hist/pn/<id % 256>.js   the season data.js holds      window.DRAFT_PITCHES_N["<b>"], the same; made every morning in season

F names a row's fields. A row is sums, so any set of rows adds up. h: 0 before the All-Star break, 1 after (2020: MLB's own midpoint). lg: what a season's Stuff xK% is measured against (build_career.stk_league).
The finished ones are made again only when their list of seasons changes, or with --past (after a rescore).    python3 tools/build_pitches.py [--past]"""
import ast
import gzip
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "tools"))
import build_career as bc                                       # noqa: E402
import season                                                   # noqa: E402

bc.HERE = HERE                                                  # it is run from the root by the daily job; here it's the tools/ copy
N = 256
KEY = ["mo", "h", "gs", "hand", "home", "pt"]
SUM = ["n", "velo", "ivb", "hb", "spin", "spn", "sw", "wh", "wl", "fo", "fl", "cst", "xc", "rn", "ex", "rz", "rx", "an", "aa"]
WHOLE = {"n", "spin", "spn", "sw", "wh", "fo", "cst", "rn", "an"}


def text(f):
    if f.exists():
        return f.read_text(encoding="utf-8")
    g = f.with_name(f.name + ".gz")
    return gzip.decompress(g.read_bytes()).decode() if g.exists() else None


def obj(t, mark):
    return json.loads(t[t.index(mark) + len(mark):].rstrip().rstrip(";"))


def half(y):
    try:
        return int((season.get(f"/seasons/{y}?sportId=1")["seasons"][0].get("firstDate2ndHalf") or f"{y}-07-15").replace("-", ""))
    except Exception as e:                                      # noqa: BLE001
        print(f"  the {y} break: {type(e).__name__}: {e}; using July 15"); return int(f"{y}0715")


def one(key, live, F, AF):
    """{id: rows} and the league of one season, or None"""
    lv, y = key.split("-"); name = y if lv == "mlb" else key
    ars = text(HERE / "hist" / f"ars-{name}.js")
    if ars is None:
        return None
    if live and lv == "mlb":
        ds = live; days = ds["meta"]["days"]
    else:
        t = text(HERE / "hist" / (f"mlb-{y}.js" if lv == "mlb" else f"{key}.js"))
        if t is None:
            return None
        ds = json.loads(t[re.search(r"\]\s*=\s*\{", t).end() - 1:].rstrip().rstrip(";")); days = ds["days"]
    days = [int(str(d).replace("-", "")) for d in days]; brk = half(y); G = bc.stk_league(ds, AF)
    I = {f: i for i, f in enumerate(F)}; I["gs"] = 3            # the started flag; the later "gs" is a sum
    out = {}
    for pid, rows in obj(ars, f'window.DRAFT_ARS["{key}"] = ').items():
        S = {}
        for r in rows:
            d = days[r[0]]; mo = min(9, max(4, d // 100 % 100)); g = lambda f: r[I[f]] if I[f] < len(r) else 0  # noqa: E731, B023
            o = S.setdefault((mo, int(d >= brk), r[3], r[I["hand"]], r[I["home"]], r[I["pt"]]), [0.0] * len(SUM))
            # swings and misses as the models count them (bunts out): graded swings, and those less the contacts
            v = {"sw": g("nl"), "wh": g("nl") - g("nf"), "xc": g("ck") - g("cs")}
            for i, f in enumerate(SUM):
                o[i] += v[f] if f in v else g(f)
        out[pid[1:]] = [list(k) + [int(round(x)) if f in WHOLE else round(x, 1 if f in ("velo", "ivb", "hb", "ex", "rz", "rx", "aa") else 2) for f, x in zip(SUM, o)] for k, o in sorted(S.items())]
    lg = None
    if G:
        pts = sorted({r[5] for v in out.values() for r in v})
        lg = {"k": round(G["k"], 3), "L": [round(G["L"][k], 3) for k in "wcf"], "x": [round(G["X"][k], 3) if k in G["X"] else None for k in ("fbv", "ext")],
              "sh": {t: [round(G["sh"](t, k), 3) for k in "wcf"] for t in pts}}
    return out, lg


def write(sub, var, keys, live, F, AF):
    B = [{"F": KEY + SUM, "keys": keys, "lg": {}, "p": {}} for _ in range(N)]
    for key in keys:
        got = one(key, live, F, AF)
        if not got:
            print(f"  {key}: no files"); continue
        for b in B:
            b["lg"][key] = got[1]
        for pid, rows in got[0].items():
            B[int(pid) % N]["p"].setdefault(pid, {})[key] = rows
    d = HERE / "hist" / sub; d.mkdir(exist_ok=True); size = 0
    for i, b in enumerate(B):
        t = f'window.{var}=window.{var}||{{}};window.{var}["{i}"]={json.dumps(b, separators=(",", ":"))};\n'; f = d / f"{i}.js"; size += len(t)
        if not f.exists() or f.read_text() != t:
            f.write_text(t)
    print(f"hist/{sub}/: {len(keys)} seasons, {size / 1e6:.1f} MB in {N} files")


def main():
    live = obj((HERE / "data.js").read_text(encoding="utf-8"), "window.DRAFT_DATA = "); y = live["meta"]["season"]
    # the row's fields from the script that writes them: after a rescore data.js still names the old list. A file built before a field was added has shorter rows, read as nothing there
    F = ast.literal_eval(re.search(r"^ARS_DAY = (\[.*?^ .*?\])(?=\s*(?:#|$))", (HERE / "tools" / "build_data.py").read_text(encoding="utf-8"), re.S | re.M)[1]); AF = live["meta"]["arsenalFields"]
    have = set()
    for f in (HERE / "hist").glob("ars-*"):
        m = re.fullmatch(r"ars-(?:(aaa|a)-)?(\d{4})\.js(?:\.gz)?", f.name)
        if m:
            have.add((m[1] or "mlb") + "-" + m[2])
    now = sorted(k for k in have if int(k[-4:]) >= y); past = sorted(have - set(now), key=lambda k: (k[-4:], k))
    write("pn", "DRAFT_PITCHES_N", now, live, F, AF)
    f = HERE / "hist" / "ps" / "0.js"
    old = re.search(r'"keys":(\[[^\]]*\])', f.read_text()[:2000]) if f.exists() else None
    if "--past" in sys.argv or not old or json.loads(old[1]) != past:
        write("ps", "DRAFT_PITCHES_S", past, None, F, AF)


if __name__ == "__main__":
    main()
