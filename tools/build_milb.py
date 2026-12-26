"""Build hist/aaa-YYYY.js (+ hist/days-aaa-YYYY.js) for Triple-A seasons from Baseball Savant's minor-league
Statcast search, then refresh hist/index.js so Explore / Compare / player cards can pick the level and year.

Usage:  python3 build_milb.py [2024 2025 ...]        (default: every season in SEASONS not built yet)

Same metrics and constants as the MLB seasons (build_data.py); no bat speed (no bat tracking in the minors). xwOBA is the
directional model, as in the majors, with sprint speed left blank (Sean, 30 Sep 2026) — it only scores tracked balls, so
an untracked level (AA, A+) keeps its real results.
"""
import sys, json, re, time, io, datetime as dt
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import pandas as pd
import requests
import build_data as bd
import build_history as bh
import season as seasons

HERE = Path(__file__).resolve().parent
OUT = HERE / "hist"
CACHE = HERE / ".cache" / "milb"
# key prefix -> (MLB sportId, short label, long name, source). Triple-A has Statcast (Savant's minors search);
# lower levels only have MLB's Gameday play-by-play (calls, batted-ball type + location; no tracking except FSL parks)
LEVELS = {"aaa": (11, "AAA", "Triple-A", "savant"), "aa": (12, "AA", "Double-A", "feed"),
          "ap": (13, "A+", "High-A", "feed"), "a": (14, "A", "Single-A", "feed")}
SEASONS = {2021: ("05-04", "09-30"), 2022: ("04-05", "09-30"), 2023: ("03-31", "09-26"), 2024: ("03-29", "09-24"),
           2025: ("03-28", "09-23"), 2026: ("03-27", "09-22")}   # a year not here takes MLB's own dates for the level (season.py)


def level_bounds(year):
    """the level's first and last day, never past yesterday (its SPORT set by build_season)"""
    if year in SEASONS:
        a, b = f"{year}-{SEASONS[year][0]}", f"{year}-{SEASONS[year][1]}"
    else:
        D = seasons.dates(year, SPORT); a, b = D["start"], str(dt.date.fromisoformat(D["end"]) + dt.timedelta(days=5))
    return a, min(b, seasons.yesterday())


SPORT, LEVEL, LEVEL_NAME = 11, "AAA", "Triple-A"        # set per build by build_season()
FSL = 123                                                # MLB's number for the Florida State League
API = "https://statsapi.mlb.com/api/v1"
FEEDS = CACHE / "feeds"


LATE = {}                                              # {day: when its suspended game was finished}, days later (season.late), set by the loaders below


GAVE_UP: list = []       # the days and games that never came, in the season being built
NEED: dict = {}          # {day: the finished games Savant's file for it has to hold}, set by the loaders as well
THIN: list = []          # Single-A's days with a Florida game Savant's file is without


def need(*played):
    """{day: its games} of season.games()"""
    NEED.clear()
    for pk, (day, _) in (x for games in played for x in games.items()):
        NEED.setdefault(day, set()).add(int(pk))


def in_file(x):
    """the games a day's pitches have whole. Savant's rows go by pitch speed, so an answer that ends early still has some of every game: one counts with 95% of its plate
    appearances' numbers in it (the least of 2026's 2,925 has 97%)"""
    if not len(x):
        return set()
    n = x[["game_pk", "at_bat_number"]].apply(pd.to_numeric, errors="coerce").dropna().astype(int).groupby("game_pk")["at_bat_number"].agg(["nunique", "max"])
    return set(n.index[n["nunique"] >= 0.95 * n["max"]])


def copy_of(f):
    """a day's copy in the cache; None without one, or with one that can't be read (a run stopped while writing it, which would have stopped its level every morning)"""
    try:
        x = pd.read_csv(f, low_memory=False) if f.stat().st_size > 5 else pd.DataFrame()
        if len(x) and not {"game_pk", "at_bat_number"} <= set(x.columns):
            raise ValueError("no games in it")
        return x
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:                      # pandas' own errors are ValueErrors
        bd.log(f"    {f.name}: {type(e).__name__}, asking for the day again"); return None


def savant_day(day: str, tag: str | None = None) -> pd.DataFrame:
    """One day of Triple-A pitches from Savant (cached as CSV under .cache/milb). The search carries the Statcast-equipped
    Florida State League parks too, so Single-A reads the same files (tag="aaa") for their pitch tracking."""
    CACHE.mkdir(parents=True, exist_ok=True)
    done = LATE.get(day)                                    # the rest of that game is under this day too: a copy of its own, asked for once it was finished
    f = CACHE / f"{(tag or LEVEL).lower()}-{day}{'-' + done if done else ''}.csv"
    # the last three days are read again every time, and an empty answer for one isn't kept: a day asked for before Savant posted it, or before
    # it was played, had been written down as "no games" for good, which would have stopped Triple-A at 2027's first morning (22 Dec 2026)
    recent = (done or day) > str(dt.date.fromisoformat(seasons.yesterday()) - dt.timedelta(days=3))
    kept = copy_of(f)
    # an older day is asked for once, unless its copy is without a game MLB has as finished: a blank answer had been kept as "no games", and a season with such a day in it could
    # never be built again (25 Dec 2026)
    due = NEED.get(day, set())
    if kept is not None and not recent and not due - in_file(kept):
        return kept
    if kept is None:                                        # an earlier morning's copy of it, if there is one
        kept = copy_of(CACHE / f"{(tag or LEVEL).lower()}-{day}.csv")
    kept = pd.DataFrame() if kept is None else kept
    url = ("https://baseballsavant.mlb.com/statcast-search-minors/csv?all=true&hfGT=R%7C&player_type=batter"
           f"&hfSea={day[:4]}%7C&game_date_gt={day}&game_date_lt={day}&group_by=name&min_pitches=0&min_results=0"
           "&min_pas=0&sort_col=pitches&player_event_sort=api_p_release_speed&sort_order=desc&type=details&minors=true")
    for attempt in range(4 if recent else 7):
        try:
            r = requests.get(url, headers=bd.UA, timeout=180)
            txt = r.text.lstrip("\ufeff")
            ok = txt.startswith('"pitch_type"') or txt.startswith("pitch_type")
            got = pd.read_csv(io.StringIO(txt), low_memory=False) if ok and txt.count("\n") > 1 else pd.DataFrame()
            if r.status_code == 200 and (len(got) or not due and (ok or txt.strip() == "")):
                had, has = in_file(kept), in_file(got)
                if due - has and not recent and not attempt:  # a game not there or not whole: once more, since a finished season is built once
                    time.sleep(3); continue
                if (had & due if due else had) - has:       # it's without a game the copy at hand has, or has less of it
                    return kept
                if len(got) or not recent:
                    new = f.with_suffix(".part"); new.write_text(txt if ok else ""); new.replace(f)
                return got
            bd.log(f"    {day}: {f'http {r.status_code}' if r.status_code != 200 else 'no pitches, and MLB has games that day'}, retrying"); time.sleep(3 * (attempt + 1))
        except Exception as e:
            bd.log(f"    {day}: {type(e).__name__}, retrying"); time.sleep(3 * (attempt + 1))
    bd.log(f"    {day}: giving up"); GAVE_UP.append(day)
    return kept


def load_milb(start: str, end: str) -> pd.DataFrame:
    days = [str(x.date()) for x in pd.date_range(start, end)]
    LATE.clear(); NEED.clear()
    try:
        played = seasons.games(start, end, SPORT)
        LATE.update(seasons.late(played)); need(played, seasons.games(start, end, LEVELS["a"][0], league=FSL))   # Florida's games are in the same files, for Single-A's tracking
    except Exception as e:                                  # noqa: BLE001 — MLB's schedule didn't answer: the kept copies stand until tomorrow's build
        bd.log(f"  (suspended and missing games skipped: {type(e).__name__}: {e})")
    out = []
    with ThreadPoolExecutor(max_workers=4) as ex:          # Savant takes ~20 s per day-file; a few in flight at once
        for n, d in enumerate(ex.map(savant_day, days), 1):
            if len(d):
                out.append(d[[c for c in bd.COLS if c in d.columns]])
            if n % 20 == 0 or n == len(days):
                bd.log(f"  savant {days[n - 1]} — {sum(len(x) for x in out):,} pitches so far")
    d = pd.concat(out, ignore_index=True)
    # Savant's minors search also carries the Statcast-equipped Florida State League parks: keep this level's games only
    year = start[:4]
    sched = requests.get(f"{API}/schedule?sportId={SPORT}&season={year}&gameType=R&startDate={year}-03-01&endDate={year}-10-15",
                         headers=bd.UA, timeout=120).json()
    pks = {g["gamePk"] for x in sched.get("dates", []) for g in x.get("games", [])}
    d = d[(d["game_type"] == "R") & d["game_pk"].isin(pks)].copy()
    d["game_date"] = pd.to_datetime(d["game_date"])
    for c in ["launch_speed", "launch_angle", "launch_speed_angle", "zone", "hc_x", "hc_y", "woba_value", "woba_denom",
              "estimated_woba_using_speedangle", "bat_speed", "release_speed", "release_extension", "outs_when_up"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    # Savant's 2022 minors rows carry garbage wOBA values on some plate appearances (12.5, 35.7 … — the file had 409 hitters with a
    # wOBA over 1, found 1 Oct 2026): a value no event can be worth is taken from the event itself, as Gameday's levels do
    # … and on about half its plate appearances no wOBA denominator at all, so a hitter's wOBA was divided by a fraction of his
    # PAs (the real fault behind those 12.5s): a PA that counts gets its denominator, and its value from the event if it has none
    ev = d["events"].fillna("")
    skip = ev.isin(["sac_bunt", "sac_bunt_double_play", "intent_walk", "catcher_interf", "truncated_pa"])
    bad = ev.ne("") & ((d["woba_value"] > 2.2) | (d["woba_value"] < 0) | (d["woba_denom"] > 1))
    nod = ev.ne("") & ~skip & (d["woba_denom"].isna() | d["woba_denom"].eq(0) | d["woba_value"].isna())
    if (bad | nod).any():
        bd.log(f"  wOBA bookkeeping repaired from the event on {int((bad | nod).sum()):,} plate appearances")
        d.loc[bad | (nod & d["woba_value"].isna()), "woba_value"] = ev[bad | (nod & d["woba_value"].isna())].map(WOBA_W).fillna(0.0)
        d.loc[bad | nod, "woba_denom"] = 1.0
    bd.log(f"  {len(d):,} pitches, {d.game_date.min().date()} .. {d.game_date.max().date()}, {d.game_pk.nunique()} games")
    return d


# Gameday descriptions -> Statcast description strings
DESC = {"Ball": "ball", "Ball In Dirt": "blocked_ball", "Intent Ball": "intent_ball", "Automatic Ball": "automatic_ball",
        "Pitchout": "pitchout", "Hit By Pitch": "hit_by_pitch", "Called Strike": "called_strike", "Automatic Strike": "automatic_strike",
        "Swinging Strike": "swinging_strike", "Swinging Strike (Blocked)": "swinging_strike_blocked", "Foul": "foul",
        "Foul Tip": "foul_tip", "Foul Bunt": "foul_bunt", "Missed Bunt": "missed_bunt", "Foul Pitchout": "foul_pitchout",
        "Swinging Pitchout": "swinging_pitchout", "Bunt Foul Tip": "bunt_foul_tip",
        "In play, out(s)": "hit_into_play", "In play, no out": "hit_into_play", "In play, run(s)": "hit_into_play"}
WOBA_W = {"walk": 0.69, "hit_by_pitch": 0.72, "single": 0.88, "double": 1.25, "triple": 1.58, "home_run": 2.03}


def barrel(ev, la):
    if pd.isna(ev) or pd.isna(la) or ev < 98:
        return False
    lo = max(8.0, 26.0 - (ev - 98.0)); hi = min(50.0, 30.0 + (ev - 98.0) * 1.1)
    return lo <= la <= hi


# Gameday's pitch plot (pitchData.coordinates x / y, pixels) in feet at the plate, fitted on 7,261 Triple-A pitches that carry
# both the plot and Statcast's pX / pZ (Sean, 30 Sep 2026: Double-A's zone / chase numbers, as TJStats shows them). Gameday
# gives no zone number below Triple-A, but it plots every pitch, and this rebuilds Statcast's in / out of the zone on 96% of
# pitches — the same as pX / pZ themselves against the same rule
PLOT_X, PLOT_Z, ZONE_HALF, ZONE_PAD = (-0.026067, 3.0467), (-0.036283, 8.7029), 0.82, 0.02


def plot_zone(pdt: dict):
    """Statcast's zone (1-9 in, 11-14 out) from the Gameday plot, for levels with no zone number; 10 = no plot (neither in
    nor out, as a missing zone is)."""
    co = pdt.get("coordinates") or {}
    x, y, top, bot = co.get("x"), co.get("y"), pdt.get("strikeZoneTop"), pdt.get("strikeZoneBottom")
    if x is None or y is None or not top or not bot:
        return 10
    px, pz = PLOT_X[0] * x + PLOT_X[1], PLOT_Z[0] * y + PLOT_Z[1]
    if abs(px) <= ZONE_HALF and bot - ZONE_PAD <= pz <= top + ZONE_PAD:
        col = min(2, int((px + ZONE_HALF) / (2 * ZONE_HALF / 3)))
        row = min(2, max(0, int((top + ZONE_PAD - pz) / ((top - bot + 2 * ZONE_PAD) / 3))))
        return 1 + 3 * row + col
    return (11 if px < 0 else 12) if pz >= (top + bot) / 2 else (13 if px < 0 else 14)


def feed_game(pk: int, game_date: str) -> pd.DataFrame:
    """One minor-league game's pitches from the Gameday play-by-play, as Statcast-shaped rows (cached)."""
    FEEDS.mkdir(parents=True, exist_ok=True)
    f = FEEDS / f"{pk}.csv.gz"
    if f.exists():
        try:
            if f.stat().st_size <= 60:
                return pd.DataFrame()
            d = pd.read_csv(f, low_memory=False)
            if "des" not in d.columns:                    # files cached before the play text was kept: no bunt flag (only EV means care)
                d["des"] = ""
            if pd.to_numeric(d["zone"], errors="coerce").notna().any() and "balls" in d.columns:
                return d
            f.unlink(missing_ok=True)                     # cached before the zone came from the plot, or before the count was kept
                                                          # (3 Oct 2026 — Double-A and below had no first-pitch / three-ball strike rates
                                                          # because every game was already cached; Sean, 5 Oct 2026): fetch it again
        except Exception:                                 # a corrupt cached file: fetch it again
            f.unlink(missing_ok=True)
    js = {}
    for attempt in range(4):
        try:
            r = requests.get(f"{API}/game/{pk}/playByPlay", headers=bd.UA, timeout=60)
            if r.status_code == 200:
                js = r.json(); break
            time.sleep(2 * (attempt + 1))
        except Exception:
            time.sleep(2 * (attempt + 1))
    if not js:
        GAVE_UP.append(f"game {pk}")
    rows, outs, prev_half = [], 0, None
    for play in js.get("allPlays", []):
        about, res, mu = play.get("about", {}), play.get("result", {}), play.get("matchup", {})
        half = (about.get("inning"), about.get("halfInning"))
        if half != prev_half:
            outs, prev_half = 0, half
        ev_type = res.get("eventType")
        pitches = [e for e in play.get("playEvents", []) if e.get("isPitch")]
        if not pitches and ev_type == "intent_walk":            # no-pitch intentional walk: one stand-in row
            pitches = [{"details": {"description": "Intent Ball", "isBall": True}}]
        b_, s_ = 0, 0                                           # the count the pitch came in (the feed's count is after it)
        for i, e in enumerate(pitches):
            det = e.get("details", {}); hd = e.get("hitData") or {}; pdt = e.get("pitchData") or {}
            desc = DESC.get(det.get("description", ""))
            if desc is None:
                desc = "hit_into_play" if det.get("isInPlay") else ("ball" if det.get("isBall") else "called_strike")
            typ = "X" if det.get("isInPlay") else ("B" if det.get("isBall") else "S")
            ev = ev_type if i == len(pitches) - 1 else None
            ls, la = hd.get("launchSpeed"), hd.get("launchAngle")
            co = hd.get("coordinates") or {}
            rows.append({
                "game_date": game_date, "game_type": "R", "game_pk": pk,
                "batter": (mu.get("batter") or {}).get("id"), "pitcher": (mu.get("pitcher") or {}).get("id"),
                "stand": (mu.get("batSide") or {}).get("code"), "p_throws": (mu.get("pitchHand") or {}).get("code"),
                "description": desc, "zone": pdt.get("zone") or plot_zone(pdt), "type": typ, "events": ev,
                "launch_speed": ls, "launch_angle": la, "launch_speed_angle": 6 if (typ == "X" and barrel(ls, la)) else None,
                "bb_type": hd.get("trajectory") if typ == "X" else None,
                "hc_x": co.get("coordX"), "hc_y": co.get("coordY"),
                "inning": about.get("inning"), "inning_topbot": "Top" if about.get("halfInning") == "top" else "Bot",
                "at_bat_number": about.get("atBatIndex", 0) + 1, "outs_when_up": outs,
                "woba_value": (WOBA_W.get(ev, 0.0) if ev else None), "woba_denom": (1 if ev else None),
                "estimated_woba_using_speedangle": None, "bat_speed": None,
                "pitch_type": (det.get("type") or {}).get("code"), "release_speed": pdt.get("startSpeed"),
                "release_extension": pdt.get("extension"), "des": res.get("description", "") if ev else "",
                "balls": b_, "strikes": s_,
            })
            c_ = e.get("count") or {}; b_, s_ = c_.get("balls", b_), c_.get("strikes", s_)
        outs = (play.get("count") or {}).get("outs", outs)
    d = pd.DataFrame(rows, columns=bd.COLS)
    if len(d):
        ev = pd.to_numeric(d["launch_speed"], errors="coerce"); la = pd.to_numeric(d["launch_angle"], errors="coerce")
        ok = (d["type"] == "X") & ev.notna() & la.notna()
        # pitch_flags takes a ball in play as tracked when this column has a number. The number itself is Statcast's xwOBA, which left the site in September 2026, so the
        # ball's own result stands in. It came from a table made of the kept Triple-A files: once GitHub had dropped those, every Single-A season failed (25 Dec 2026)
        d.loc[ok, "estimated_woba_using_speedangle"] = pd.to_numeric(d.loc[ok, "woba_value"], errors="coerce").fillna(0.0)
    d.to_csv(f, index=False, compression="gzip")
    return d


# the plays that end a plate appearance (MLB's /eventTypes). On any other the batter was still up: a runner made the inning's last out, or the game was won or
# called. Savant files those as truncated_pa; Gameday names the runner's play, and each counted as a batter faced until 25 Dec 2026
PA_EVENTS = {"single", "double", "triple", "home_run", "walk", "intent_walk", "hit_by_pitch", "strikeout", "strike_out", "strikeout_double_play", "strikeout_triple_play",
             "field_out", "force_out", "double_play", "triple_play", "grounded_into_double_play", "grounded_into_triple_play", "field_error", "fielders_choice",
             "fielders_choice_out", "sac_fly", "sac_fly_double_play", "sac_bunt", "sac_bunt_double_play", "catcher_interf", "batter_interference", "fan_interference",
             "os_ruling_pending_primary"}


def load_feed(year: int, start: str, end: str) -> pd.DataFrame:
    played = seasons.games(start, end, SPORT)
    LATE.clear(); LATE.update(seasons.late(played))
    games = sorted((pk, day) for pk, (day, _) in played.items())
    bd.log(f"  {len(games)} {LEVEL_NAME} games on the schedule")
    out = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for n, (d, (_, day)) in enumerate(zip(ex.map(lambda g: feed_game(*g), games), games), 1):
            if len(d):
                out.append(d.assign(game_date=day))         # a kept copy may have a suspended game under the day it was finished
            if n % 250 == 0 or n == len(games):
                bd.log(f"  gameday {n}/{len(games)} — {sum(len(x) for x in out):,} pitches")
    d = pd.concat(out, ignore_index=True)
    d["game_date"] = pd.to_datetime(d["game_date"])
    for c in ["launch_speed", "launch_angle", "launch_speed_angle", "zone", "hc_x", "hc_y", "woba_value", "woba_denom",
              "estimated_woba_using_speedangle", "bat_speed", "release_speed", "release_extension", "outs_when_up"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    cut = d["events"].notna() & ~d["events"].isin(PA_EVENTS | {""})
    d.loc[cut, "events"] = "truncated_pa"; d.loc[cut, ["woba_value", "woba_denom"]] = np.nan
    bip = d["type"] == "X"
    tracked = float(d.loc[bip, "launch_speed"].notna().mean()) if bip.any() else 0.0
    bd.log(f"  {len(d):,} pitches, {d.game_date.min().date()} .. {d.game_date.max().date()}, {d.game_pk.nunique()} games, EV on {100 * tracked:.0f}% of balls in play")
    return d


def milb_people(ids, year: int) -> dict:
    """The build_data.mlb_people record, but from the Triple-A season: club, AB / IP / ERA / ER, positions, ER by game."""
    ids = [int(i) for i in ids]
    teams = requests.get(f"{API}/teams?sportId={SPORT}&season={year}", headers=bd.UA, timeout=60).json()["teams"]
    abbr = {t["id"]: t["abbreviation"] for t in teams}
    basics = {}
    for i in range(0, len(ids), 100):
        js = requests.get(f"{API}/people?personIds={','.join(map(str, ids[i:i + 100]))}", headers=bd.UA, timeout=60).json()
        for p in js.get("people", []):
            basics[p["id"]] = p

    def get(url):
        for attempt in range(3):
            try:
                return requests.get(url, headers=bd.UA, timeout=60).json()
            except Exception:
                time.sleep(2)
        return {}

    def one(pid):
        js = get(f"{API}/people/{pid}/stats?stats=season&group=hitting,pitching,fielding&season={year}&sportId={SPORT}")
        pos_games, ab, ip, era, er, clubs, pitched = {}, None, None, None, None, [], False
        for s in js.get("stats", []):
            grp = s["group"]["displayName"]; splits = s.get("splits", [])
            if grp in ("hitting", "pitching"):
                for x in splits:
                    if "team" in x and x["team"].get("id") in abbr:
                        clubs.append(abbr[x["team"]["id"]])
                tot = [x for x in splits if "team" not in x] or splits[:1]
                if tot:
                    st = tot[0]["stat"]
                    if grp == "hitting":
                        ab = st.get("atBats")
                    else:
                        pitched = True
                        ip = bd.innings_to_float(st.get("inningsPitched"))
                        era = float(st["era"]) if st.get("era") not in (None, "-.--") else None
                        er = st.get("earnedRuns")
            else:
                for sp in splits:
                    code = sp.get("position", {}).get("abbreviation")
                    if code in ("LF", "CF", "RF"):
                        code = "OF"
                    if not code or code in ("P", "TWP"):
                        continue
                    pos_games[code] = pos_games.get(code, 0) + int(sp["stat"].get("games", 0))
        games = []
        if pitched:
            gl = get(f"{API}/people/{pid}/stats?stats=gameLog&group=pitching&season={year}&sportId={SPORT}")
            for s in gl.get("stats", []):
                games = [(x["date"], 1 if x.get("isHome") else 0, int(x["stat"].get("earnedRuns", 0)))
                         for x in s.get("splits", []) if x.get("gameType", "R") == "R"]
        p = basics.get(pid, {})
        prim = p.get("primaryPosition", {}).get("abbreviation", "")
        if prim in ("LF", "CF", "RF"):
            prim = "OF"
        if prim in ("TWP", "P", ""):
            prim = "DH"
        if len(set(clubs)) > 1:
            several.append(pid)
        return pid, {"name": p.get("fullName", str(pid)), "team": clubs[-1] if clubs else "FA", "primary": prim, "pos": pos_games,
                     "age": bh.season_age(p.get("birthDate"), year), "ab": ab, "ip": ip, "era": era, "er": er,
                     "games": games, "seasonTeam": clubs[-1] if clubs else None, "birth": p.get("birthDate")}

    people, several = {}, []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for n, (pid, info) in enumerate(ex.map(one, ids), 1):
            people[pid] = info
            if n % 200 == 0:
                bd.log(f"  mlb api ({LEVEL_NAME}): {n}/{len(ids)}")
    for pid, club in bd.last_clubs(several, year, SPORT).items():   # two clubs at the level: the one he finished with, not the one MLB lists last (25 Dec 2026)
        if club in abbr:
            people[pid]["team"] = people[pid]["seasonTeam"] = abbr[club]
    return people


TRACK = ["release_spin_rate", "spin_axis", "pfx_x", "pfx_z", "release_pos_x", "release_pos_z", "arm_angle", "release_speed",
         "release_extension", "pitch_type", "plate_x", "plate_z", "vx0", "vy0", "vz0", "ax", "ay", "az", "sz_top", "sz_bot"]   # approach angles, location


def fsl_tracking(d: pd.DataFrame, start: str, end: str) -> pd.DataFrame:
    """Single-A is built from Gameday, which has no pitch tracking; the Florida State League's Statcast parks are in
    Savant's minors search, so their pitches get it matched on (game, plate appearance, pitch number)."""
    days = [str(x.date()) for x in pd.date_range(start, end)]
    keep = ["game_pk", "at_bat_number", "pitch_number"] + TRACK
    try:                                                    # Savant has every game of that league, Daytona's too, which come without tracking
        need(seasons.games(start, end, SPORT, league=FSL))
    except Exception as e:                                  # noqa: BLE001 — MLB's schedule didn't answer: the kept copies stand
        NEED.clear(); bd.log(f"  (Florida's games not counted: {type(e).__name__}: {e})")
    with ThreadPoolExecutor(max_workers=4) as ex:
        parts = [x[[c for c in keep if c in x.columns]] for x in ex.map(lambda day: savant_day(day, "aaa"), days) if len(x)]
    have = set().union(*map(in_file, parts))
    THIN.extend(sorted(day for day, due in NEED.items() if due - have))
    if THIN:
        bd.log(f"  !! {sum(len(due - have) for due in NEED.values())} finished Florida games aren't in Savant's files: {', '.join(THIN[-5:])}")
    if not parts:
        return d
    s = pd.concat(parts, ignore_index=True)
    s = s[s["game_pk"].isin(set(d["game_pk"]))].drop_duplicates(["game_pk", "at_bat_number", "pitch_number"])
    if not len(s):
        bd.log("  fsl tracking: none"); return d
    d = d.copy()
    d["pitch_number"] = d.groupby(["game_pk", "at_bat_number"]).cumcount() + 1
    m = d[["game_pk", "at_bat_number", "pitch_number"]].merge(s, on=["game_pk", "at_bat_number", "pitch_number"], how="left")
    hit = m["pfx_x"].notna().to_numpy()
    for c in TRACK:
        if c in m.columns:
            v = m[c].to_numpy()
            d[c] = np.where(hit, v, d[c].to_numpy()) if c in d.columns else v
    bd.log(f"  fsl tracking matched on {hit.sum():,} pitches ({d.loc[hit, 'game_pk'].nunique()} games)")
    return d.drop(columns="pitch_number")


def add_milb_stuff(d: pd.DataFrame, year: int, start: str, end: str, level: str) -> pd.DataFrame:
    """Stuff+ for a tracked level (Triple-A, the FSL's Single-A parks): the MLB models — trained on that MLB season and
    the two before — grade these pitches against MLB pitches of the same type (Sean, 27 Sep 2026). A failure costs the
    grades only."""
    try:
        if level == "a":
            d = fsl_tracking(d, start, end)
        if not pd.to_numeric(d["pfx_x"], errors="coerce").notna().any():
            return d
        # the reference is that year's majors; until they're six weeks in, the season before (a pitch type's average off a few days of games is noise)
        young = seasons.yesterday() < str(dt.date.fromisoformat(seasons.dates(year)["start"]) + dt.timedelta(days=42))
        back = (1,) if young else (0,)
        if not bd.STUFF_MODELS.exists(): back = (1, 2, 3) if young else (0, 1, 2)   # no fixed models: trained on the three
        mlb = [bd.load_prior_season(year - k) for k in back]
        mlb = [x for x in mlb if len(x)]
        if not mlb:
            bd.log("  stuff: no MLB seasons to train on"); return d
        return bd.add_stuff(d, pd.concat(mlb, ignore_index=True), ref=mlb[0], season=year)
    except Exception as e:                                 # noqa: BLE001
        bd.log(f"  !! minors stuff skipped: {type(e).__name__}: {e}")
        return d


def build_season(year: int, level: str = "aaa"):
    global SPORT, LEVEL, LEVEL_NAME
    SPORT, LEVEL, LEVEL_NAME, source = LEVELS[level]
    start, end = level_bounds(year)
    bd.SEASON, bd.SEASON_START = year, start
    # no sprint speeds in the minors: the directional models read it as missing, as xBA / xSLG always have here
    # (xwOBA too since 30 Sep 2026 — Sean: "AAA doesnt have xwOBA just xba and xslg"), and the card has no Base Running rows
    bd.sprint_speeds = lambda: {}
    bd.log(f"=== {year} {LEVEL_NAME} ==="); GAVE_UP.clear(); THIN.clear()
    d = bd.pitch_flags(load_milb(start, end) if source == "savant" else load_feed(year, start, end), parks=False)
    if level in ("aaa", "a"):
        d = add_milb_stuff(d, year, start, end, level)
    # MLB's finished games against the ones that came. While the season is played the next morning asks for the rest; a finished one is built once, and a hole in it would stay, so
    # it fails instead (25 Dec 2026; all 23 seasons stored that day have every game)
    final = bd.games_in(d, end, SPORT)
    never = sorted({*GAVE_UP, *final.get("short", [])})
    if never and end < seasons.yesterday():
        raise RuntimeError(f"days or games of it never came ({', '.join(never[:4])}{' …' if len(never) > 4 else ''})")
    if final:
        final["short"] = [x for x in sorted({*never, *THIN}) if re.fullmatch(r"\d{4}-\d\d-\d\d", x)][-5:]
    tracked = float(d.loc[d["bip"], "launch_speed"].notna().mean()) if d["bip"].any() else 0.0
    hit, pit = bd.hitter_metrics(d), bd.pitcher_metrics(d)
    bd.log(f"  {len(hit)} batters, {len(pit)} pitchers")
    d2 = d.copy(); d2["game_date"] = "S"
    rows_h, rows_p = bd.daily(d2, {"S": 0})
    days_list = sorted(d["game_date"].astype(str).str[:10].unique())
    days = {day: i for i, day in enumerate(days_list)}
    daily_h, daily_p = bd.daily(d, days)
    g = d[d["bbt"]].groupby("batter")
    sav = pd.DataFrame({"Air_pct": 100 * g["air"].mean(), "PullAir_pct": 100 * g["pullair"].mean()})
    # who counts and the reference bar both follow the season, as MLB's do (22 Dec 2026): two games in, nobody had 20 plate appearances and the level had no hitters
    n_games = d["game_pk"].nunique()
    ref_pa = max(4, int(round(bd.REF_MIN_PA * n_games / 2430)))
    if ref_pa >= 50:
        ref_pa = int(round(ref_pa / 10) * 10)
    floor = min(20, ref_pa)                                  # the minors keep a real floor: MLB ships everyone, not them
    bd.CONST_MIN_BF = floor
    bd.nera_level(level)                                     # nERA's and xnERA's stretch down here (25 Dec 2026)
    hit_ids = hit[hit.PA >= max(bd.MIN_PA_HITTER, floor)].index
    pit_ids = pit[pit.BF >= max(bd.MIN_BF_PITCHER, floor)].index
    people = milb_people(sorted(set(hit_ids) | set(pit_ids)), year)
    empty = pd.Series(dtype=float)
    hitters = bd.build_hitters(hit, sav, people, rows_h, empty, empty)
    if tracked < 0.05:                                      # nothing tracked: an "xwOBA" would just be K/BB outcomes
        for h in hitters:
            h["m"]["xwoba"] = None
    consts = bd.league_constants(pit[pit.BF >= floor], people, bd.prior_roles(level, year))
    pitchers = bd.build_pitchers(pit, people, rows_p, consts)
    for q in pitchers:
        for r in rows_p.get(q["id"], []):
            r[bd.PITCHER_DAY.index("gs")] = q["ctx"]["GS"]
    key = f"{level}-{year}"
    ds = {
        "key": key, "label": f"{year} {LEVEL_NAME}", "season": year, "level": LEVEL, "levelName": LEVEL_NAME,
        "finals": final,                                                  # the finished games that are in it, and the days that came short: tools/whats_new.py asks for those again
        "hist": True, "airNoPU": True, "daysFile": f"days-{key}.js",
        "tracked": round(tracked, 3), "noStatcast": tracked < 0.5,        # no EV / zone data: hitters rank by wOBA, no xwOBA
        "games": int(n_games), "refPA": ref_pa, "consts": consts, "days": days_list,
        "dayFields": {"H": bd.HITTER_DAY, "P": bd.PITCHER_DAY},   # the rows' layout: the page reads a file without it by the 20 Oct 2026 lists
        "through": str(d.game_date.max())[:10], "built": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "players": hitters + pitchers,
        "rows": {**{f"H{k}": v for k, v in rows_h.items() if any(h["id"] == k for h in hitters)},
                 **{f"P{k}": v for k, v in rows_p.items() if any(q["id"] == k for q in pitchers)}},
    }
    OUT.mkdir(exist_ok=True)
    path = OUT / f"{key}.js"
    path.write_text(f'window.DRAFT_HIST = window.DRAFT_HIST || {{}};\nwindow.DRAFT_HIST["{key}"] = '
                    + json.dumps(ds, separators=(",", ":")) + ";\n")
    hid = {h["id"] for h in hitters}; pid = {q["id"] for q in pitchers}
    daily = {**{f"H{k}": v for k, v in daily_h.items() if k in hid}, **{f"P{k}": v for k, v in daily_p.items() if k in pid}}
    # earned runs by game for the card's ERA inside a date range (same shape as days-p.js)
    for q in pitchers:
        er = [(days[g[0]], g[1], g[2]) for g in people[q["id"]]["games"] if g[0] in days]
        if er:
            daily[f"P{q['id']}:er"] = er
    try:                                                   # the Stuff tab's arsenal by day (tracked levels only)
        bd.write_arsenal_days(key, {k: v for k, v in bd.arsenal_daily(d, days).items() if k in pid}, OUT)
    except Exception as e:                                 # noqa: BLE001
        bd.log(f"  !! arsenal by day skipped: {type(e).__name__}: {e}")
    dpath = OUT / f"days-{key}.js"
    dpath.write_text(f'window.DRAFT_HIST_DAYS = window.DRAFT_HIST_DAYS || {{}};\nwindow.DRAFT_HIST_DAYS["{key}"] = '
                     + json.dumps(daily, separators=(",", ":")) + ";\n")
    bd.log(f"OK {year} {LEVEL_NAME}: {len(hitters)} hitters, {len(pitchers)} pitchers, refPA {ref_pa}, EV on {100 * tracked:.0f}% of BIP -> {path.name} "
           f"({path.stat().st_size / 1e6:.1f} MB) + {dpath.name} ({dpath.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    # python3 build_milb.py [aaa|aa|ap|a ...] [2026 2025 ...]   — default: Triple-A, every season not built yet
    levels = [a for a in sys.argv[1:] if a in LEVELS] or ["aaa"]
    years = [int(a) for a in sys.argv[1:] if a.isdigit()]
    failed = []                                            # a season that fails costs only its own file; the exit code says so, or the morning run reads "success" (25 Dec 2026)
    if "index" not in sys.argv:
        for level in levels:
            ys = years or [y for y in SEASONS if y >= (2022 if level == "aaa" else 2021) and not (OUT / f"{level}-{y}.js").exists()]
            for y in ys:
                try:
                    build_season(y, level)
                except Exception as e:
                    import traceback; traceback.print_exc()
                    bd.log(f"!! {level} {y} failed: {type(e).__name__}: {str(e)[:160]}"); failed.append(f"{level}-{y}")
    bh.build_index()
    if failed:
        bd.log("!! not built: " + ", ".join(failed)); sys.exit(1)
