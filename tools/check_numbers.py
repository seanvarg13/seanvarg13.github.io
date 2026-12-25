#!/usr/bin/env python3
"""The numbers check before a publish (Sean, 22 Dec 2026, item 25 of the review: "check the numbers before each morning's update"). The page check
(check_site.cjs) sees that every page draws; this sees that what it draws is right. The build about to go out is set against the one main has
(git show HEAD:data.js) and against itself:

  * every game MLB calls final is in it (meta.games, written by build_data.py), and no player, plate appearance or day has gone missing;
  * the league's own constants are ones a season can have (wOBA, ERA, the FIP constant);
  * the stats the site leads with are there for everyone who qualifies, and no column has emptied since the last build;
  * no column's middle has jumped: a day of games moves a season's median a hair, a broken input moves it a lot;
  * his day rows add up to his season.

    python3 tools/check_numbers.py [--new data.js] [--old <a published data.js>]      exits 1 when something is off, and says what

A change made on purpose (a model retrained, a stat redefined) can trip the last two; run the update with its "accept" box ticked, or set
ACCEPT_NUMBERS=1. Run by cloud_daily.py inside publish(); standard library only."""
import argparse
import json
import os
import statistics as st
import subprocess
import sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
# what every qualified player must have: the headline numbers and what they're built from
MUST_H = ["woba", "xwoba_dir", "k", "bb", "ev", "ev90", "brl", "hh", "whf", "osw", "zsw", "zcon", "gb", "fb", "ld", "pu", "ba", "slg", "dxba", "dxslg", "babip", "mixw", "strk", "ibbr", "fcon"]
MUST_P = ["whf", "strk", "k", "bb", "kbb", "gb", "pu", "nera", "siera", "fip", "era", "zone", "osw", "zcon", "pitch", "pwhf", "pbb", "fbv"]
RANGE = {"lgwOBA": (0.285, 0.350), "lgERA": (3.0, 5.6), "fipC": (2.3, 4.1), "wobaScale": (1.0, 1.5)}


def parse(txt):
    return json.loads(txt[txt.index("{"):].rstrip().rstrip(";"))


def load(path):
    with open(path, encoding="utf-8") as f:
        return parse(f.read())


def published():
    r = subprocess.run(["git", "show", "HEAD:data.js"], capture_output=True)
    if r.returncode or not r.stdout:
        return None
    try:
        return parse(r.stdout.decode("utf-8"))
    except ValueError:
        return None


def side(D, t):
    """the qualified players of a side: hitters by PA, pitchers by batters faced, at the build's own bar"""
    bar = D["meta"].get("refMinPA") or 300
    return [p for p in D["players"] if p["type"] == t and ((p.get("pa") if t == "H" else p.get("bf")) or 0) >= bar]


def col(ps, k):
    return [p["m"][k] for p in ps if isinstance(p["m"].get(k), (int, float))]


def middle(x):
    """the average without the top and bottom tenth. Every morning of April and May 2025 and 2026 replayed (22 Dec 2026): the most it moved overnight was .32
    standard deviations in the first 200 games, .17 to 600 and .13 after, so the limits below are twice that; a median snapped between rounded values.
    nERA is the exception (25 Dec 2026): a young season's sit close to the league's own ERA, which moves by tenths a night, and that alone stopped the update in every season
    replayed, 2021-26. So it's taken less each build's league ERA (.62 of a deviation at most in the first 200 games, .23 to 600, .13 after), which leaves three things only
    nera_league() and check() look at: its spread, the league ERA itself, and the league rates it's measured from"""
    s = sorted(x); lo = len(s) // 10
    return st.fmean(s[lo:len(s) - lo])


def nera_league(new, old, games, nights):
    """what nERA stands on. A count lost on the way reads 0 for everyone (the strikeouts gone: Misiorowski 2.11 to 3.27, and no middle moves), so each league rate is set against
    the last build's, which on a season's first morning is last season's. Good builds, 252 mornings of 2021-26 against each of the ten before: hit batters and popups .74 to 1.32
    times, the rest .74 to 1.39 in the first 200 games (or against last season) and .94 to 1.05 after. The league ERA moved .62 at most overnight in those 200 games, then .08,
    and .03 from 600; more after days without an update, so its limit grows with them. The narrowest good morning had .79 runs between its 10th and 90th pitcher"""
    bad = []; m, C = new["meta"], new["meta"].get("consts") or {}; m0 = old["meta"] if old else {}; C0 = m0.get("consts") or {}
    L, L0 = ((c.get("ne") or {}).get("l") or {} for c in (C, C0))
    early = games < 200 or m0["season"] != m["season"] if old else True
    for k, was in L0.items():
        lo = (0.25 if early else 0.6) if k in ("hbp", "pu") else 0.6 if early else 0.85
        if was and not lo <= (L.get(k) or 0) / was <= 1 / lo:
            bad.append(f"nERA's league {k} went from {was} to {L.get(k)}")
    if m0.get("season") == m["season"] and C0.get("lgERA") and C.get("lgERA"):
        if abs(C["lgERA"] - C0["lgERA"]) > (1 if games < 200 else 0.2 if games < 600 else 0.1) * nights ** 0.5:
            bad.append(f"the league ERA went from {C0['lgERA']} to {C['lgERA']}")
    v = col(side(new, "P"), "nera")
    if len(v) >= 60 and (q := st.quantiles(v, n=10))[8] - q[0] < 0.5:
        bad.append(f"nERA runs only {q[8] - q[0]:.2f} from its 10th pitcher in 100 to its 90th")
    return bad


def check(new, old, days=None):
    bad, note = [], []
    m, players = new["meta"], new["players"]
    nH, nP = [p for p in players if p["type"] == "H"], [p for p in players if p["type"] == "P"]
    if len(nH) < 100 or len(nP) < 100:
        bad.append(f"only {len(nH)} hitters and {len(nP)} pitchers")
        return bad, note
    G = m.get("games") or {}
    if G.get("of"):
        short, of = G["of"] - G["in"], G["of"]
        if short > max(3, 0.01 * of):
            bad.append(f"{short} of MLB's {of} finished games aren't in the data (missing days: {', '.join(G.get('short') or []) or '?'})")
        elif short > 0:
            note.append(f"{short} of {of} games not on Savant yet ({', '.join(G.get('short') or [])}); a later run picks them up")
    games = G.get("in") or 2430
    for k, (lo, hi) in RANGE.items():
        v = (m.get("consts") or {}).get(k)
        w = 0 if games >= 200 else (hi - lo) / 2          # the first two weeks can run hot or cold
        if v is None or not lo - w <= v <= hi + w:
            bad.append(f"league {k} is {v}")
    for t, must in (("H", MUST_H), ("P", MUST_P)):
        ps = side(new, t)
        if len(ps) < 60:
            bad.append(f"only {len(ps)} qualified {'hitters' if t == 'H' else 'pitchers'} at {m.get('refMinPA')}+")
            continue
        for k in must:
            got = len(col(ps, k)) / len(ps)
            if got < (0.95 if games >= 400 else 0.80):
                bad.append(f"{k} is blank for {round(100 * (1 - got))}% of qualified {'hitters' if t == 'H' else 'pitchers'}")
    same = old and old["meta"]["season"] == m["season"]
    # the nights since the build it's set against: after days without an update everything has moved further, and limits meant for one night would hold the site on the old morning for good
    nights = max(1, (date.fromisoformat(m["through"]) - date.fromisoformat(old["meta"]["through"])).days) if same else 1
    bad += nera_league(new, old, games, nights)
    if same:
        om = old["meta"]
        if m["through"] < om["through"]:
            bad.append(f"it ends on {m['through']}, the site is through {om['through']}")
        was = {(p["type"], p["id"]): p for p in old["players"]}; now = {(p["type"], p["id"]): p for p in players}
        gone = [q["name"] for k, q in was.items() if k not in now]
        if len(gone) > max(3, 0.01 * len(was)):
            bad.append(f"{len(gone)} players have gone ({', '.join(gone[:4])} …)")
        for t, f in (("H", "pa"), ("P", "bf")):
            a, b = sum(p.get(f) or 0 for p in old["players"] if p["type"] == t), sum(p.get(f) or 0 for p in players if p["type"] == t)
            if b < 0.998 * a:
                bad.append(f"{'plate appearances' if t == 'H' else 'batters faced'} fell from {a:,} to {b:,}")
            fell = [now[k]["name"] for k, q in was.items() if k in now and k[0] == t and (now[k].get(f) or 0) < (q.get(f) or 0) - 3]
            if len(fell) > max(4, 0.01 * len(was)):
                bad.append(f"{len(fell)} {'hitters' if t == 'H' else 'pitchers'} lost playing time ({', '.join(fell[:4])} …)")
            A, B = side(old, t), side(new, t)
            if len(A) < 60 or len(B) < 60:
                continue
            for k in sorted({k for p in A[:40] for k in p["m"]}):
                x, y = col(A, k), col(B, k)
                if len(x) < 0.5 * len(A):
                    continue                              # a column that was mostly blank before says nothing
                if len(y) < 0.9 * len(x) * len(B) / len(A):
                    bad.append(f"{k} was there for {len(x)} qualified {'hitters' if t == 'H' else 'pitchers'}, now {len(y)}")
                    continue
                lim = (0.25 if games >= 600 else 0.4 if games >= 200 else 1.25 if k == "nera" else 0.8) * nights ** 0.5
                if k == "nera":                             # less each build's league ERA (middle())
                    x, y = [[v - ((d.get("consts") or {}).get("lgERA") or 0) for v in z] for z, d in ((x, om), (y, m))]
                    a10, b10 = st.quantiles(x, n=10), st.quantiles(y, n=10); wide = (b10[8] - b10[0]) / max(a10[8] - a10[0], 1e-9)
                    if not 0.5 < wide < 2:
                        bad.append(f"nera's spread is {wide:.2f} times what it was")
                qs = st.quantiles(x, n=10); sd = max((qs[8] - qs[0]) / 2.56, 0.5 * st.pstdev(x), 1e-9)
                was_mid, now_mid = middle(x), middle(y); jump = abs(now_mid - was_mid) / sd
                if jump > lim and abs(now_mid - was_mid) > 1e-3:
                    bad.append(f"{k}'s middle{', less the league ERA,' if k == 'nera' else ''} moved from {was_mid:.4g} to {now_mid:.4g} {'overnight' if nights == 1 else f'in {nights} nights'} ({jump:.2f} standard deviations)")
    elif old:
        note.append(f"a new season ({m['season']}; the site has {old['meta']['season']}): checked on its own")
    if days:
        i = m["dayFields"]["H"].index("pa")
        off = [p["name"] for p in nH if f"H{p['id']}" in days and abs(sum(r[i] or 0 for r in days[f"H{p['id']}"]) - (p.get("pa") or 0)) > 1]
        if len(off) > 0.02 * len(nH):
            bad.append(f"the day rows don't add up to the season for {len(off)} hitters ({', '.join(off[:4])} …)")
        none = [p["name"] for p in nH if f"H{p['id']}" not in days]
        if len(none) > 0.02 * len(nH):
            bad.append(f"{len(none)} hitters have no day rows")
    return bad, note


def day_rows(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        s = f.read()
    i = s.index("Object.assign(window.DRAFT_DAYS, ") + len("Object.assign(window.DRAFT_DAYS, ")
    return json.loads(s[i:].rstrip().rstrip(";").rstrip(")"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--new", default="data.js"); ap.add_argument("--old"); ap.add_argument("--days", default="days-h.js")
    a = ap.parse_args()
    try:
        new = load(a.new)
    except (OSError, ValueError) as e:
        print(f"numbers check: {a.new} can't be read ({type(e).__name__}: {e})"); sys.exit(1)
    old = load(a.old) if a.old else published()
    try:
        days = day_rows(a.days)
    except ValueError as e:
        print(f"numbers check: {a.days} can't be read ({e})"); sys.exit(1)
    bad, note = check(new, old, days)
    m = new["meta"]
    for x in note:
        print("numbers check: " + x)
    if not bad:
        print(f"numbers check: ok — {m['season']} through {m['through']}, {len(new['players'])} players"); return
    print(f"numbers check: {len(bad)} thing{'s' if len(bad) > 1 else ''} off ({m['season']} through {m['through']})")
    for x in bad[:25]:
        print("  - " + x)
    if os.environ.get("ACCEPT_NUMBERS") == "1":
        print("numbers check: accepted (ACCEPT_NUMBERS=1)"); return
    sys.exit(1)


if __name__ == "__main__":
    main()
