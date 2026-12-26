#!/usr/bin/env python3
"""What has finished since the site's last build: the morning run's question (Sean, 20 Oct 2026). Through the postseason the
morning run rebuilt the regular season, the four minor-league levels and every file on top of them each day, twice on most
days, with no new game in any of them. It republished the same numbers each time, and every publish reloads his phone.

Each dataset the daily run builds carries the last game day it holds ("through"): data.js for the MLB regular season,
hist/mlb-<y>-post.js, hist/mlb-<y>-spring.js and hist/<aaa|aa|ap|a>-<y>.js. Its step has something to do only when MLB's
schedule shows a game of that kind final after that date and no later than the last day to build (yesterday, New York).

  python3 tools/whats_new.py [--end YYYY-MM-DD] [--json]

prints the steps worth running, comma-separated (mlb, spring, post, minors), or nothing at all; --json prints the dates
found too. Standard library only: the workflow's gate runs it before Python is set up. When MLB's API can't be reached it
answers "everything", the old behaviour, rather than skip a day.
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import season

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEVELS = {"aaa": 11, "aa": 12, "ap": 13, "a": 14}        # build_milb.py's LEVELS: key -> MLB sportId
POST = "F,D,L,W"                                         # wild card, division series, LCS, World Series (build_history's KINDS)


BUILT = {}                                               # file -> its "built" stamp (UTC), read alongside "through"


def through_of(rel):
    """The last game day a built file holds, or None when there is no file (or it carries no date)."""
    p = os.path.join(ROOT, rel)
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        txt = f.read()
    m = re.search(r'"through":\s*"(\d{4}-\d\d-\d\d)"', txt)
    b = re.search(r'"built":\s*"(\d{4}-\d\d-\d\d \d\d:\d\d)"', txt)
    if b:
        BUILT[rel] = b.group(1)
    return m.group(1) if m else None


def count(rel):
    """(has it every game MLB had finished when it was built, the days it's short of one): data.js's meta.games, a minor-league file's finals"""
    try:
        with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
            m = re.search(r'"(?:games|finals)":\s*\{"in":\s*(\d+),\s*"of":\s*(\d+),\s*"short":\s*\[([^\]]*)\]', f.read(4000))
        return (m[1] == m[2], re.findall(r"\d{4}-\d\d-\d\d", m[3])) if m else (False, [])
    except OSError:
        return False, []


def last_built():
    """The latest build stamp ("YYYY-MM-DD HH:MM", UTC) among the files a check read, or ""."""
    return max(BUILT.values(), default="")


def built_on(rel):
    """the day a file was built, in New York (once a check has read it)"""
    b = BUILT.get(rel)
    return str(dt.datetime.fromisoformat(b).replace(tzinfo=dt.timezone.utc).astimezone(ZoneInfo("America/New_York")).date()) if b else ""


def day_after(d):
    return str(dt.date.fromisoformat(d) + dt.timedelta(days=1))


def finals(sport, types, start, end):
    """The days from start to end (inclusive) with a game of these types final, from MLB's schedule."""
    return sorted({day for day, _ in season.finals(start, end, sport, types)})


def check(end):
    """{step: [days with new games]} for every step the daily run knows, plus each file's "through"."""
    y, mon = end[:4], int(end[5:7])
    seen, new = {}, {}

    def since(rel, fallback):
        t = through_of(rel)
        seen[rel] = t
        return day_after(t) if t else fallback

    # a new season's first days: data.js moves to it once 15 of its games are final (season.py), and until then there is nothing to build
    held = season.data_season(ROOT)
    if held and int(y) > held:
        new["mlb"] = sorted({d for d, _ in season.finals(season.dates(int(y))["start"], end)}) if season.season_for(end) > held else []
        seen["data.js"] = through_of("data.js")
    else:
        # a suspended game finished on a day without others is in under the day it began, so the file's last day stays behind that one: a day played before the file was built
        # only counts if a game was missing then (25 Dec 2026)
        first = since("data.js", f"{y}-03-01"); on, (whole, short) = built_on("data.js"), count("data.js")
        new["mlb"] = [d for d in finals(1, "R", first, end) if d >= on or not whole]
        # last night's games Savant hadn't posted when data.js was built count as new until they're in (meta.games, build_data.py)
        near = str(dt.date.fromisoformat(end) - dt.timedelta(days=1))
        new["mlb"] = sorted({*new["mlb"], *(d for d in short if near <= d <= end)})
    # spring training and the postseason are rebuilt in their months only, as cloud_daily.py always has
    new["spring"] = finals(1, "S", since(f"hist/mlb-{y}-spring.js", f"{y}-02-15"), end) if mon in (2, 3) else []
    new["post"] = finals(1, POST, since(f"hist/mlb-{y}-post.js", f"{y}-09-01"), end) if mon in (9, 10, 11) else []
    # a level's day that came in short, or not at all, is asked for again on the next three mornings, once each, since every publish reloads his phone (one that didn't come at all
    # at every start of its first). With new games it's read again anyway; after a Monday off or a season's last day nothing would have (25 Dec 2026)
    early, new["minors"] = str(dt.date.fromisoformat(end) - dt.timedelta(days=3)), {}
    for lv, sport in LEVELS.items():
        first = since(rel := f"hist/{lv}-{y}.js", f"{y}-03-01"); on, (whole, short) = built_on(rel), count(rel)
        again = lambda d: d >= early and on <= end           # noqa: B023 — used before the next level
        days = [d for d in finals(sport, "R", first, end) if d >= on or not whole and (d == end or again(d))] or [d for d in short if again(d)]
        if days:
            new["minors"][lv] = days
    return {"end": end, "through": seen, "new": new}


def steps(res):
    """The steps a check calls for, in the order the daily run takes them."""
    n = res["new"]
    return [s for s in ("mlb", "spring", "post", "minors") if n[s]]


def describe(res):
    n = res["new"]
    bits = []
    for s in ("mlb", "spring", "post"):
        if n[s]:
            bits.append(f"{s} ({n[s][0]}{' … ' + n[s][-1] if len(n[s]) > 1 else ''})")
    for lv, days in n["minors"].items():
        bits.append(f"{lv} ({days[0]}{' … ' + days[-1] if len(days) > 1 else ''})")
    return "new games: " + ", ".join(bits) if bits else f"nothing new through {res['end']}"


def yesterday():
    return str(dt.datetime.now(ZoneInfo("America/New_York")).date() - dt.timedelta(days=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--end", help="last day to build (default: yesterday, New York time)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    end = a.end or yesterday()
    try:
        res = check(end)
    except Exception as e:                                # noqa: BLE001 — no answer from MLB: build as the run always did
        print(f"whats_new: MLB's schedule didn't answer ({type(e).__name__}: {e}); building everything", file=sys.stderr)
        print(json.dumps({"end": end, "error": str(e), "steps": ["mlb", "minors"]}) if a.json else "mlb,minors")
        return
    print(json.dumps(dict(res, steps=steps(res))) if a.json else ",".join(steps(res)))
    print("whats_new: " + describe(res), file=sys.stderr)


if __name__ == "__main__":
    main()
