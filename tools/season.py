#!/usr/bin/env python3
"""Which season a build day belongs to, and each season's dates (22 Dec 2026, item 1 of the review: every build script was locked to 2026, so on
2027's first day its games would have gone into 2026's numbers, and spring training and the minors would have stopped on a missing year).

The dates come from MLB's Stats API (/seasons/<year>), so a new year needs no edit here; FALLBACK is for a morning it doesn't answer.

data.js moves to the new season once ROLL_GAMES of its games are final: about every club has played once. Until then the site stays on the
season before, finished. cloud_daily.py does the move (see its roll()).

    python3 tools/season.py [YYYY-MM-DD]     # the dates and the season data.js should hold through that day (default: yesterday)

Standard library only: tools/whats_new.py reads it before the workflow has set Python up.
"""
import datetime as dt
import functools
import gzip
import json
import os
import re
import sys
import time
import urllib.request
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) if os.path.basename(os.path.dirname(os.path.abspath(__file__))) == "tools" else os.path.dirname(os.path.abspath(__file__))
API = "https://statsapi.mlb.com/api/v1"
UA = {"User-Agent": "Mozilla/5.0 (stats site build)"}
ROLL_GAMES = 15
# spring's first day, the regular season's first and last, the postseason's last
FALLBACK = {2026: ("2026-02-20", "2026-03-25", "2026-09-27", "2026-10-31"), 2027: ("2027-02-19", "2027-03-24", "2027-09-26", "2027-10-31")}


def get(path, tries=3, timeout=30):
    """MLB's Stats API. A connection that stalls is dropped after half a minute and asked again (one had held a morning's build for two minutes)."""
    for n in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(API + path, headers={**UA, "Accept-Encoding": "gzip"}), timeout=timeout) as r:
                b = r.read()
                return json.loads(gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b)
        except Exception:                                # noqa: BLE001 — the last try's error is the caller's
            if n == tries - 1:
                raise
            time.sleep(2 * (n + 1))


@functools.lru_cache(maxsize=None)
def dates(year, sport=1):
    """{spring, start, end, last}: spring training's first day, the regular season's first and last, the postseason's last (sport 11-14: the minors')"""
    try:
        s = (get(f"/seasons/{year}?sportId={sport}").get("seasons") or [{}])[0]
        if s.get("regularSeasonStartDate") and s.get("regularSeasonEndDate"):
            return {"spring": s.get("springStartDate") or f"{year}-02-15", "start": s["regularSeasonStartDate"], "end": s["regularSeasonEndDate"],
                    "last": s.get("postSeasonEndDate") or f"{year}-11-10"}
    except Exception as e:                               # noqa: BLE001 — the fallback below
        print(f"  (season dates for {year}: {type(e).__name__}: {e}; using the ones on file)", file=sys.stderr)
    if sport == 1 and year in FALLBACK:
        a, b, c, d = FALLBACK[year]
    else:
        a, b, c, d = f"{year}-02-15", f"{year}-03-25", f"{year}-10-01", f"{year}-11-10"
    return {"spring": a, "start": b, "end": c, "last": d}


def finals(start, end, sport=1, types="R"):
    """[(day, gamePk)] of the games of these types final from start to end (inclusive), from MLB's schedule"""
    if start > end:
        return []
    js = get(f"/schedule?sportId={sport}&gameType={types}&startDate={start}&endDate={end}")
    kinds = set(types.split(","))
    return sorted({(d["date"], g["gamePk"]) for d in js.get("dates", []) for g in d.get("games", [])
                   if (g.get("status") or {}).get("codedGameState") in ("F", "O") and g.get("gameType") in kinds})


@functools.lru_cache(maxsize=None)
def season_for(end):
    """The season data.js should hold for a build through `end`: that year's once ROLL_GAMES of its games are final, else the one before"""
    y = int(end[:4])
    D = dates(y)
    if end < D["start"]:
        return y - 1
    if end >= str(dt.date.fromisoformat(D["start"]) + dt.timedelta(days=7)):
        return y                                         # a week in: no need to count
    try:
        return y if len(finals(D["start"], end)) >= ROLL_GAMES else y - 1
    except Exception as e:                               # noqa: BLE001 — the schedule didn't answer: two days in, every club has played
        print(f"  (season_for: {type(e).__name__}: {e})", file=sys.stderr)
        return y if end >= str(dt.date.fromisoformat(D["start"]) + dt.timedelta(days=2)) else y - 1


def data_season(root=ROOT):
    """the season data.js holds now, or None"""
    try:
        with open(os.path.join(root, "data.js"), encoding="utf-8") as f:
            m = re.search(r'"season":\s*(\d{4})', f.read(4000))
        return int(m.group(1)) if m else None
    except OSError:
        return None


def yesterday():
    """the last day there can be games to build (New York time). REHEARSE_DAY=YYYY-MM-DD stands in for it, to run a season's first week ahead of time"""
    return os.environ.get("REHEARSE_DAY") or str(dt.datetime.now(ZoneInfo("America/New_York")).date() - dt.timedelta(days=1))


if __name__ == "__main__":
    day = sys.argv[1] if len(sys.argv) > 1 else yesterday()
    print(f"through {day}: data.js should hold {season_for(day)} (it holds {data_season()}); {day[:4]}: {dates(int(day[:4]))}")
