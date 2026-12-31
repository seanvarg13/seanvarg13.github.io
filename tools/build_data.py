"""Build data.js for the 2027 Draft Board.

Usage:  python3 build_data.py [--end YYYY-MM-DD]

Sources
  - Statcast pitch-level data via pybaseball (cached in ~/.pybaseball, only new days download)
  - Baseball Savant batted-ball leaderboard  -> Air% and Pull Air% (Savant's own direction labels)
  - MLB Stats API                            -> names, teams, primary position, games by position, G/GS

Output: data.js  (window.DRAFT_DATA = {...}) next to index.html
"""
import argparse, json, re, socket, sys, time, io, datetime as dt
from pathlib import Path
import numpy as np
import pandas as pd
import requests
import joblib
import pybaseball as pb
import season as seasons                 # tools/season.py: which season a day belongs to, and its dates
import warnings
warnings.filterwarnings("ignore", category=pd.errors.PerformanceWarning)   # a line per added column, thousands of them, buried the log

HERE = Path(__file__).resolve().parent
# the season being built: main() sets it from --end (it was a constant, 2026, until 22 Dec 2026 — 2027's first games would have gone into 2026's
# numbers); build_history and build_milb set their own
SEASON = seasons.data_season(HERE) or dt.date.today().year
SEASON_START = f"{SEASON}-03-01"

# ---- pools & eligibility -------------------------------------------------------------------
GAME_TYPES = {"R"}           # Statcast game types to keep: R regular season; S spring; F/D/L/W postseason (build_history sets these)
API_GAME_TYPE = "R"          # the MLB Stats API game type for official AB / IP / ERA (R, S or P)
MIN_PA_HITTER = 1            # floor for shipping a hitter in data.js: everyone who played, so a call-up's page is there
MIN_BF_PITCHER = 1           # (was 20 — a 12-BF debut start left River Ryan off the site); the page applies Min AB / IP
CONST_MIN_BF = 20            # the league constants are still derived from pitchers with a real sample (fewer in a season's first two weeks: main())
STARTER_SHARE = 0.5          # GS / G at or above this = SP, else RP
WOBA_SCALE = 1.25            # runs per PA per point of wOBA (FanGraphs' yearly value sits at 1.2-1.3)
BB_TYPES = ["gb", "ld", "fb", "pu"]   # batted-ball types for the luck-neutral ERA (untyped balls in play use the BIP average)
DEFAULT_MIN = {"H": 300, "SP": 50, "RP": 20, "P": 20}   # page defaults: PA for hitters, IP for pitchers
REF_MIN_PA = 300                                        # hitter percentiles are always measured against this population
# Directional xwOBA: the gradient-boosted model from model-workspace/model2.py (EV, launch angle, sprint speed,
# pull & spray angle, batter side), trained on 2015-2025 batted balls, era-neutral -> rescaled to this season
# v3 (model-workspace/model3.py): same inputs as v2, seasons weighted by recency (3-year half-life) so the
# post-shift-ban years carry the ground-ball direction. Scoring 2026 off a fit through 2025, v2 ran 2.5%
# hot (RMSE .3640); v3 comes out at 0.999 of the league (RMSE .3588).
DIR_MODEL = HERE.parent / "model-workspace" / "v3_dir.joblib"
BA_MODEL = HERE.parent / "model-workspace" / "v3_ba.joblib"      # the same recipe, predicting hits
SLG_MODEL = HERE.parent / "model-workspace" / "v3_slg.joblib"    # ... and total bases
STUFF_MODELS = HERE.parent / "model-workspace" / "stuff_models.joblib"   # the fixed Stuff+ models (tools/models/train_stuff.py), 3 Oct 2026
DIR_FEATS = ["launch_speed", "launch_angle", "sprint_speed", "pull_angle", "spray_angle", "stand_R"]

# ---- metrics ------------------------------------------------------------------------------
# key, label, column, higher-is-better, decimals, unit
HITTER_METRICS = [
    ("ev",   "Avg EV",      "avg_EV",       True,  1, "mph"),
    ("evfb", "EV on FB",    "EV_FB",        True,  1, "mph"),   # exit velocity by batted-ball type (Sean, 7 Oct 2026): fly balls, line drives, grounders
    ("evld", "EV on LD",    "EV_LD",        True,  1, "mph"),
    ("evgb", "EV on GB",    "EV_GB",        True,  1, "mph"),
    ("brfb", "Brl% on FB",  "BRL_FB",       True,  1, "%"),     # barrel rate by batted-ball type (Sean, 8 Oct 2026), the Mix tab's
    ("brld", "Brl% on LD",  "BRL_LD",       True,  1, "%"),
    ("brgb", "Brl% on GB",  "BRL_GB",       True,  1, "%"),
    ("brl",  "Barrel%",     "Barrel_pct",   True,  1, "%"),
    ("pull", "Pull Air%",   "PullAir_pct",  True,  1, "%"),
    ("air",  "Air%",        "Air_pct",      True,  1, "%"),
    ("osw",  "O-Swing%",    "OSwing_pct",   False, 1, "%"),
    ("zsw",  "Z-Swing%",    "ZSwing_pct",   True,  1, "%"),
    ("zcon", "Z-Contact%",  "ZContact_pct", True,  1, "%"),
    ("ocon", "O-Contact%",  "OContact_pct", True,  1, "%"),
    ("whf",  "Whiff%",      "Whiff_pct",    False, 1, "%"),
]
PITCHER_METRICS = [       # the row columns on the list pages (SwStr% lives on the card, under Whiff%)
    ("whf",  "Whiff%",      "Whiff_pct",    True,  1, "%"),
    ("strk", "Strike%",     "Strike_pct",   True,  1, "%"),
    ("gb",   "GB%",         "GB_pct",       True,  1, "%"),
]

# Default hitter rank: the wOBA percentile blend (Formula 1, no bat speed) fit in
# "wOBA Percentile Blend 2026.xlsx" - weights sum to 100. Inputs are percentiles (0-100,
# already flipped so 100 = best); "zmo" is the percentile of Z-Swing% minus O-Swing%.
HITTER_SCORE_WEIGHTS = {"brl": 40.5, "ev": 11.6, "zcon": 16.9, "ocon": 17.2,
                        "pull": 0.2, "osw": 4.5, "zmo": 9.0}
# Default pitcher rank: average of Whiff% and Strike% percentiles.
# the pitchers' Rating (Sean, 4 Oct 2026: "the four skills in order of importance, ability to get Ks, avoid walks, get gbs, and get
# popups" — process, not outcomes). Weights from a 2020-26 backtest against NEXT season's ESPN points per inning (starters 100+ IP both
# years, r .56 vs .51 for the old 50 / 50 Whiff% / Strike%); Chase% and SwStr% tested and left out (nothing on top of these four)
PITCHER_SCORE_WEIGHTS = {"whf": 50.0, "xbbf": 50.0}   # Sean, 6 Oct 2026: "a ranking stat for pitchers that is the average percentile of their skills thing so whiff and xbb" (a p(K-BB)% Rating lasted an hour on 15 Oct 2026)   # Sean, 6 Oct 2026: "a ranking stat for pitchers that is the average percentile of their skills thing so whiff and xbb"; was nERA 100 ("make the rating just be their nERA" — the nERA percentile; was Strikeout 60 / Control 20 / Mix wOBA 20   # Sean, 5 Oct 2026: Strikeout (Whiff% / 2-strike Whiff% / Foul% percentiles averaged), Control (Strike% / 3-ball Strike%), Mix wOBA — app.js builds kskl / ctrl in pool(); was x(K-BB)% 80 / Mix wOBA 20   # Sean, 4 Oct 2026 (night): x(K-BB)% and Mix wOBA, the split that scored best against ESPN points per start / inning (kbbrate.py); put back 5 Oct 2026 with the card of that morning

WHIFF = {"swinging_strike", "swinging_strike_blocked", "foul_tip", "missed_bunt", "bunt_foul_tip"}
SWING = WHIFF | {"foul", "hit_into_play", "foul_bunt"}
ZERO_NUM = {"field_error", "fielders_choice", "fielders_choice_out"}
EXCLUDE = {"sac_bunt", "truncated_pa", "catcher_interf", "intent_walk"}
HITS = {"single": 1, "double": 2, "triple": 3, "home_run": 4}
COLS = ["game_date", "game_type", "game_pk", "batter", "pitcher", "stand", "p_throws", "description", "zone",
        "type", "events", "launch_speed", "launch_angle", "launch_speed_angle", "bb_type", "hc_x", "hc_y",
        "inning", "inning_topbot", "at_bat_number", "pitch_number", "outs_when_up", "woba_value", "woba_denom",   # pitch_number: the pitch before (7 Oct 2026)
        "estimated_woba_using_speedangle", "estimated_ba_using_speedangle", "estimated_slg_using_speedangle",
        "bat_speed", "pitch_type", "release_speed", "release_extension", "des",
        "release_spin_rate", "spin_axis", "pfx_x", "pfx_z", "release_pos_x", "release_pos_z", "arm_angle",   # these seven: Stuff
        "home_team", "plate_x", "plate_z", "vx0", "vy0", "vz0", "ax", "ay", "az",  # Stuff's park adjustment and approach angles
        "sz_top", "sz_bot",                                                         # the batter's zone: the location-aware whiff model
        "balls", "strikes",                                                         # the count: the command models (swing, called strike) — 3 Oct 2026
        "swing_length", "attack_angle", "attack_direction", "swing_path_tilt",      # the batter's swing (with bat_speed above): the foul model with swing — 4 Oct 2026
        "intercept_ball_minus_batter_pos_x_inches", "intercept_ball_minus_batter_pos_y_inches"]
        # (home_team was missing until 2 Oct 2026, so the season being built was graded without its park adjustment)
MIX_COLS = {"mxgb": "gb", "mxpu": "pu", "mxldp": "ld_p", "mxldc": "ld_c", "mxldo": "ld_o", "mxfbp": "fb_p", "mxfbc": "fb_c",
            "mxfbo": "fb_o", "mxx": "x"}                                  # x = an air ball with no direction
MIX = None          # the batted-ball mix's league values for the dataset being built (set by pitch_flags)
PULL_LINE = 16      # spray angle (deg toward the pull side) beyond which a ball is "pulled"; 16 matches Savant's Pull Air% best
# The park table (hist/parks.js, tools/build_parks.py; 15 Oct 2026): per venue x season x batter side, the park's residual on HR per fly ball +
# popup (points), hits per non-HR ball in play (BABIP points), bases per non-HR hit and K% / BB% per PA (points), given the contact. A hitter's
# day row carries the park's index in PARK_CODES (the order of the table's "codes"), and his season line his parks' residuals weighted by where
# he hit (m.pkhr / pkbab / pkxb / pkk / pkbb) plus his top parks by PA (ctx.pk3) — the talent xwOBA's park-neutral K% / BB% halves and the
# xwOBA tab's Stadium row (app.js parkExposure does the same from the day rows in a window)
PARK_CODES = ["ATH", "ATL", "AZ", "BAL", "BOS", "CHC", "CIN", "CLE", "COL", "CWS", "DET", "HOU", "KC", "LAA", "LAD", "MIA", "MIL", "MIN", "NYM", "NYY",
              "PHI", "PIT", "SD", "SEA", "SF", "STL", "TB", "TEX", "TOR", "WSH"]
PARK_ALIAS = {"OAK": "ATH"}
_PARKS = None


def load_parks() -> dict | None:
    """the park table from hist/parks.js (None when it isn't there — then no park fields are written)"""
    global _PARKS
    if _PARKS is None:
        f = HERE / "hist" / "parks.js"
        try:
            _PARKS = json.loads(f.read_text().split(" = ", 1)[1].strip().rstrip(";")) if f.exists() else False
        except (ValueError, IndexError):
            _PARKS = False
    return _PARKS or None


def park_factor(parks: dict, code: str, year: int, side: str):
    """[hr, bab, xb, k, bb] for that park that season and batter side, or None (the latest season the venue has when the year is past it)"""
    ven = code
    for a, b, v in parks.get("venue", {}).get(code, []):
        if a <= year <= b:
            ven = v; break
    Y = parks.get("f", {}).get(ven)
    if not Y:
        return None
    ys = sorted(int(k) for k in Y)
    yy = year if str(year) in Y else (max(z for z in ys if z <= year) if any(z <= year for z in ys) else ys[0])
    return Y[str(yy)].get(side)


def park_venue(parks: dict, code: str, year: int) -> str:
    """the venue key (a park in one configuration) for a club's code that season"""
    for a, b, v in parks.get("venue", {}).get(code, []):
        if a <= year <= b:
            return v
    return code


def park_cells(d: pd.DataFrame, year: int) -> pd.DataFrame:
    """Each ball in play's park effect (Sean, 15 Oct 2026: "I want the outcome to be stadium neutral, so for all of the ones in history in coors or
    t mobile etc I want them to be adjusted to neutral"): the table's "cells" — per venue x batter side x Mix bucket x exit-velocity band, the
    park-aware outcome model's chance of a home run, of a non-HR hit and its expected non-HR bases on that kind of ball at that park, less the
    park-blind model's (the league-average park for that ball), from every tracked ball 2015-26 (tools/build_parks.py). Adds pkh / pkb / pkx
    per pitch (the PA-ending ball in play's effect; 0 elsewhere), summed per day so a window re-derives them and the season line reads them
    whole (park_fields). A ball with no exit velocity takes its bucket's all-band mean; one outside the thirty parks, or a frame without the
    table, reads 0"""
    parks = load_parks()
    d["pkh"] = 0.0; d["pkb"] = 0.0; d["pkx"] = 0.0
    C = (parks or {}).get("cells")
    if not C or "pk" not in d.columns or "mixc" not in d.columns:
        return d
    edges = parks.get("edges") or [85, 92, 97, 102, 106]
    on = d["pk"].ge(0) & d["mixc"].ge(0) & d["mixc"].le(7)
    if not on.any():
        return d
    sub = d.loc[on]
    ev_ = pd.to_numeric(sub["launch_speed"], errors="coerce")
    band = np.where(ev_.notna(), np.searchsorted(edges, ev_.fillna(0).to_numpy(), side="right"), len(edges) + 1)
    ven = {i: park_venue(parks, c, year) for i, c in enumerate(PARK_CODES)}
    # neutral = that season's league-average park: the cells pool a venue's seasons, so each season's mean cell value per typed ball in play
    # (the table's "centre"; the latest season's for one it doesn't have) comes off every ball, and a season's park effects sum to zero
    cen = parks.get("centre") or {}
    c0 = cen.get(str(year)) or (cen[max(cen, key=int)] if cen else [0.0, 0.0, 0.0])
    out = np.zeros((len(sub), 3))
    for j, (pk, side, bk, bd) in enumerate(zip(sub["pk"].to_numpy(), sub["stand"].to_numpy(), sub["mixc"].to_numpy(), band)):
        cell = C.get(ven[int(pk)], {}).get(side, {}).get(str(int(bk)))
        if cell and cell[int(bd)]:
            out[j] = cell[int(bd)]
    out -= np.array(c0)
    d.loc[on, "pkh"] = out[:, 0]; d.loc[on, "pkb"] = out[:, 1]; d.loc[on, "pkx"] = out[:, 2]
    return d


def park_fields(rows_d: list, bats: str, year: int) -> tuple:
    """(m fields, ctx.pk3) from a hitter's day rows: what his parks did to his batted balls, ball by ball (the day rows' pkh / pkb / pkx sums —
    HR/FB points, BABIP points and bases per non-HR hit against the same balls at a neutral park), his parks' K% / BB% residuals weighted by
    his PA there, by the side he hit from (a switch hitter bats left against the right-handers the row's hand flag marks), and his top three
    parks by PA. A file whose day rows lack the sums reads the venue-mean exposure for the three contact pieces instead"""
    parks = load_parks()
    out = {"pkhr": None, "pkbab": None, "pkxb": None, "pkk": None, "pkbb": None}
    if not parks or not rows_d:
        return out, None
    I = {k: HITTER_DAY.index(k) for k in ("pk", "hand", "pa", "hr", "h", "bip", "tb", "mxpu", "mxfbp", "mxfbc", "mxfbo", "pkh", "pkb", "pkx")}
    acc, byv = {}, {}
    S = {"fb": 0, "nh": 0, "nhh": 0, "nb": 0, "pkh": 0.0, "pkb": 0.0, "pkx": 0.0}; has = False
    for r in rows_d:
        if len(r) <= I["pk"] or r[I["pk"]] is None or r[I["pk"]] < 0:
            continue
        side = ("L" if r[I["hand"]] else "R") if bats == "S" else (bats or "R")
        f = park_factor(parks, PARK_CODES[r[I["pk"]]], year, side)
        code = PARK_CODES[r[I["pk"]]]
        byv[code] = byv.get(code, 0) + int(r[I["pa"]] or 0)
        hr = r[I["hr"]] or 0
        S["fb"] += (r[I["mxpu"]] or 0) + (r[I["mxfbp"]] or 0) + (r[I["mxfbc"]] or 0) + (r[I["mxfbo"]] or 0)
        S["nh"] += (r[I["bip"]] or 0) - hr; S["nhh"] += (r[I["h"]] or 0) - hr; S["nb"] += (r[I["tb"]] or 0) - 4 * hr
        if len(r) > I["pkx"] and r[I["pkh"]] is not None:
            has = True; S["pkh"] += r[I["pkh"]] or 0; S["pkb"] += r[I["pkb"]] or 0; S["pkx"] += r[I["pkx"]] or 0
        if not f:
            continue
        for k, i, w in (("hr", 0, (r[I["mxpu"]] or 0) + (r[I["mxfbp"]] or 0) + (r[I["mxfbc"]] or 0) + (r[I["mxfbo"]] or 0)), ("bab", 1, (r[I["bip"]] or 0) - hr),
                        ("xb", 2, (r[I["h"]] or 0) - hr), ("k", 3, r[I["pa"]] or 0), ("bb", 4, r[I["pa"]] or 0)):
            if w and f[i] is not None:
                a = acc.setdefault(k, [0.0, 0.0]); a[0] += f[i] * w; a[1] += w
    for k, key, d in (("hr", "pkhr", 2), ("bab", "pkbab", 1), ("xb", "pkxb", 3), ("k", "pkk", 2), ("bb", "pkbb", 2)):
        a = acc.get(k)
        out[key] = round(a[0] / a[1], d) if a and a[1] else None
    if has:
        out.update(park_neutral(S))
    top = sorted(byv.items(), key=lambda z: -z[1])[:3]
    return out, ([[c, n] for c, n in top] if top else None)


def park_neutral(S: dict) -> dict:
    """pkhr / pkbab / pkxb from the per-ball sums: his HR/FB, BABIP and bases per non-HR hit less the same balls' at a neutral park — a home run the
    park gave is a non-HR ball in play at neutral (so the neutral BABIP's denominator gains it), a hit the park gave comes off the hits"""
    nhh, nh, nb = S["nhh"] - S["pkb"], S["nh"] + S["pkh"], S["nb"] - S["pkx"]
    return {"pkhr": round(100 * S["pkh"] / S["fb"], 2) if S["fb"] else None,
            "pkbab": round(1000 * (S["nhh"] / S["nh"] - nhh / nh), 1) if S["nh"] and nh > 0 else None,
            "pkxb": round(S["nb"] / S["nhh"] - nb / nhh, 3) if S["nhh"] and nhh > 0 else None}
AIR_TYPES = {"fly_ball", "line_drive", "popup"}
OUTS = {"strikeout": 1, "strikeout_double_play": 2, "field_out": 1, "force_out": 1, "grounded_into_double_play": 2,
        "double_play": 2, "triple_play": 3, "sac_fly": 1, "sac_bunt": 1, "sac_fly_double_play": 2,
        "sac_bunt_double_play": 2, "fielders_choice_out": 1, "fielders_choice": 1, "other_out": 1, "batter_interference": 1}
NON_AB = {"walk", "intent_walk", "hit_by_pitch", "sac_fly", "sac_fly_double_play", "sac_bunt", "sac_bunt_double_play",
          "catcher_interf", "truncated_pa"}
# per-day row layouts shipped to the page (data.js -> meta.dayFields); day = index into meta.days
# vs pitch type (Sean, 28 Oct 2026, item 12 of the review's picks: "wOBA / xwOBA / Whiff% vs fastballs 95+, breaking and offspeed ... finds the
# hitters who can't hit velocity (and the ones who don't care)"): every pitch goes in one of four groups — fastballs (four-seam, sinker / two-seam,
# cutter) at 95 mph or more, fastballs under 95, breaking balls (slider, sweeper, slurve, curve, knuckle curve, slow curve, knuckleball) and
# offspeed (changeup, splitter, forkball, screwball); a fastball with no velocity, a pitchout or an unknown type is in none. A plate appearance
# counts toward the pitch that ended it, as Savant's "vs pitch type" splits do. Per group the day rows carry his pitches, swings and whiffs and the
# plate appearances' wOBA numerator / denominator and directional-model numerator (dnum), so a window / split re-derives Whiff%, wOBA and xwOBA;
# ctx.vpt is the season's (vs_pitch_ctx). app.js: VS_G / vsPitchM, the vs Pitch type tab, the Leaderboard columns
VS_FAST = {"FF", "SI", "FT", "FC", "FA"}
VS_BREAK = {"SL", "ST", "SV", "CU", "KC", "CS", "KN"}
VS_OFF = {"CH", "FS", "FO", "SC"}
VS_GROUPS = ["f9", "fu", "br", "of"]                                        # fastballs 95+, fastballs under 95, breaking, offspeed
VS_PITCH = [g + s for g in VS_GROUPS for s in ("pit", "sw", "whf")]          # pitch-level sums (pitch_flags → daily)
VS_PA = [g + s for g in VS_GROUPS for s in ("wnum", "wden", "dnum")]         # plate-appearance sums (pa_rows → daily)
VS_DAY = [g + s for g in VS_GROUPS for s in ("pit", "sw", "whf", "wnum", "wden", "dnum")]
VS_FLOAT = [g + s for g in VS_GROUPS for s in ("wnum", "dnum")]             # the two that carry decimals
# Fields leave a layout only with its file saying so (20 Oct 2026, the speed pass): data.js carries the current season's lists, every
# hist/ file written from here on carries its own ("dayFields"), and the page reads a file without one by the lists as they were on
# 20 Oct 2026 (LEGACY_DF in app.js, LEGACY_H in build_trends.py). Taken out then, unread since the features that used them left: evbk
# (EV by Mix bucket), xhgb / xhld / xhfb / xhpu (expected hits by type) and the command sums stco / stcso / stci / stcsi / stcwi / stcw.
# rows are per player-day-handedness (hand: 0 = vs LHP/LHB, 1 = vs RHP/RHB; home: 1 = home game); evs = that
# row's exit velocities (bbe and avg EV derive from it)
HITTER_DAY = ["day", "hand", "home", "pit", "sw", "whf", "zpit", "opit", "zsw", "osw", "zcon", "ocon", "brl",
              "air", "pullair", "pa", "ab", "bb", "k", "wnum", "wden", "xnum", "xden", "hh", "ss", "strk", "bsn", "bssum",
              "bbe", "evsum", "dnum", "pulln", "ld", "gbh", "puh", "evs", "bbt", "bip", "evn", "oppn", "h", "tb", "xbsum", "xssum", "dbsum", "dssum", "mixsum", "mixn",
              "mxgb", "mxpu", "mxldp", "mxldc", "mxldo", "mxfbp", "mxfbc", "mxfbo", "mxx", "hr", "wbh",
              "evfbs", "evfbn", "evlds", "evldn", "evgbs", "evgbn",   # EV sums and counts by batted-ball type (fly ball / line drive / grounder; 7 Oct 2026) so a window re-derives EV on FB / LD / GB   # wbh: wOBA value of his hits on balls in play (not HR) — BABIP reliance; hr: home runs (the fantasy page splits his official line by hand with these); mixsum / mixn = batted-ball mix value (Mix wOBA), mx* = its balls by bucket (mxx: air, no direction); dnum = directional-xwOBA numerator; evs = that row's exit velocities (no bunts); trailing fields (older files lack them): bbt = typed balls in play, bip = all balls in play, evn = EV-eligible (tracked, no bunt)
              "brfb", "brld", "brgb",   # barrels on fly balls / line drives / grounders (over evfbn / evldn / evgbn), the Mix tab's Barrel% by type (8 Oct 2026)
              "bngb", "bnld", "bnfb", "bnpu",
              "gbp", "gbc", "gbo",
              "hbp",
              "ibb",
              "pk",
              "pkh", "pkb", "pkx",
              *VS_DAY]   # vs pitch type, per group: pitches, swings, whiffs, wOBA numerator / denominator, dnum (28 Oct 2026)   # the park's effect on his balls in play that day, ball by ball: home runs, non-HR hits and non-HR bases over what the same balls do at a neutral park (hist/parks.js cells; 15 Oct 2026)   # intentional walks, so a window re-derives xBB%'s IBB rate (12 Oct 2026); hbp: hit-by-pitches, so a window re-derives the talent xwOBA's HBP rate (11 Oct 2026); the mix's grounders pulled / straightaway / the other way: the Batted Ball Quality tab's grounder Oppo% (10 Oct 2026)   # expected hits (directional xBA, less HR) and non-HR balls in play by type: the xBABIP tab's split of Rest of Contact (10 Oct 2026)
# The hitter card, grouped. key, label, higher-is-better, decimals, unit. Keys not in HITTER_METRICS are card-only.
HITTER_CARD = [
    ("Outcomes",             [("woba", "wOBA", True, 3, ""), ("xws", "xwOBA", True, 3, ""), ("xwd", "dxwOBA", True, 3, "")]),
    ("Batted-ball quality",  [("ev", "Avg EV", True, 1, "mph"), ("brl", "Barrel%", True, 1, "%")]),   # the rest fold out under Barrel%; EV by type is the Mix tab's (8 Oct 2026)
    ("Swing decisions",      [("osw", "O-Swing%", False, 1, "%"), ("bb", "BB%", True, 1, "%")]),
    ("Contact",              [("whf", "Whiff%", False, 1, "%"), ("k", "K%", False, 1, "%")]),
    ("Batted-ball distribution", [("air", "Air%", True, 1, "%"), ("pull", "Pull Air%", True, 1, "%")]),   # GB% is Air%'s mirror — it folds out under it (Air% back, Sean 8 Oct 2026)
]
HITTER_CARD_LEFT = 2   # groups in the card's left column
HITTER_CARD_RULES = []   # rows that start a ruled-off block on the hitter card (none: the bars carry their own separators)
# breakdown rows that fold out under a card metric: key -> [(key, label, higher-is-better, decimals, unit)]
HITTER_SUB = {"woba": [("ba", "BA", True, 3, ""), ("slg", "SLG", True, 3, "")],
              "xws": [("xba", "xBA", True, 3, ""), ("xslg", "xSLG", True, 3, "")],
              "xwd": [("dxba", "dxBA", True, 3, ""), ("dxslg", "dxSLG", True, 3, "")],
              "brl": [("hh", "Hard-Hit%", True, 1, "%"), ("ss", "LA Sweet-Spot%", True, 1, "%"), ("ev90", "90th% EV", True, 1, "mph"),
                      ("maxev", "Max EV", True, 1, "mph"), ("bs", "Bat speed", True, 1, "mph")],
              "air": [("fb", "FB%", True, 1, "%"), ("ld", "LD%", True, 1, "%"), ("pu", "Popup%", False, 1, "%"), ("gb", "GB%", False, 1, "%")],
              "osw": [("zsw", "Z-Swing%", True, 1, "%"), ("osw", "O-Swing%", False, 1, "%"), ("zmo", "(Z−O) Swing%", True, 1, "%")],
              "whf": [("zcon", "Z-Contact%", True, 1, "%"), ("ocon", "O-Contact%", True, 1, "%")]}
PITCHER_DAY = ["day", "hand", "home", "pit", "sw", "whf", "strk", "bip", "gb", "bf", "k", "bb", "outs", "wnum", "wden", "gs",
               "cs", "zpit", "opit", "zsw", "osw", "zcon", "hr", "hbp", "fbt", "pu", "bbe", "brl", "hh", "evsum",
               "fbn", "fbv", "extn", "exts",
               "ld", "wbip", "wgb", "wld", "wfb", "wpu", "evn", "h", "stn", "stw", "stg", "stp", "stbp",
               "stf", "std", "stbf", "stbd", "stnl", "stwl", "stws", "stbwl", "stbws",   # over the pitches swung at: whiff chance with location, stuff-only on the same swings, the types' means of each (Location+)
               "stnb", "stgl", "stpl", "stgs", "stps", "stbgl", "stbpl", "stbgs", "stbps",   # the same over the balls in play for the GB / PU chances (Pitching+)
               "stcn", "stcs", "stck",   # command (3 Oct 2026): graded pitches, their swing and strike chances (xCalled Strike%)
               "fp", "fps", "b3", "b3s", "s2", "s2sw", "s2wh", "s2z",   # count states (3 Oct 2026): first pitches and the strikes among them, three-ball pitches and strikes, two-strike pitches and their swings, whiffs and in-zone pitches
               "stnf", "stfl", "stfs", "stfw",   # fouls with location (stfw: and the batter's swing) (4 Oct 2026): pitches contacted, the foul chance where each crossed and the stuff-only one on the same contact: pitches graded for it; their summed swing and strike chances; out-of-zone pitches and their swing chances; in-zone pitches, their swing chances and swing-and-miss chances; swing-and-miss chances on every pitch   # stb*: the league means of each graded pitch's own type (Stuff+ is graded against pitch type); h: hits allowed (fantasy splits by hand); stn / stw / stg / stp: graded pitches and their summed whiff, ground-ball and popup chances (Stuff); luck-neutral ERA inputs: line drives, wOBA numerator on balls in play and by type; evn = EV-eligible balls (no bunts)
               "evfbs", "evfbn", "evlds", "evldn", "evgbs", "evgbn",   # EV allowed by batted-ball type (7 Oct 2026): sums and counts of the EV-eligible fly balls / line drives / grounders, so a window re-derives EV on FB / LD / GB
               "wk"]   # the wOBA value Statcast put on his strikeouts — a batter who reached on a wild pitch or passed ball reads .7, like a walk; what a walk is worth is read without it (23 Oct 2026)
# per-game earned runs (from MLB game logs) ride along as "P<id>:er" rows: [day, home, er]
FASTBALLS = {"FF", "SI", "FT"}
PITCHER_CARD = [
    # Skills first (Sean, 4 Oct 2026): the four rates the Rating weighs, plus Mix wOBA (worked out in the app from ctx.bbl like Mix ERA)
    ("Skills",               [("whf", "Whiff%", True, 1, "%"), ("strk", "Strike%", True, 1, "%"), ("mixw", "Mix wOBA", False, 3, "")]),
    ("Swing & miss",         [("k", "K%", True, 1, "%"), ("whf", "Whiff%", True, 1, "%"), ("csw", "CSW%", True, 1, "%"),
                              # the strikes a pitcher gets without a ball in play, per pitch — the three the K% fit (xK%) is built on (Sean, 4 Oct 2026)
                              ("cstr", "Called Strike%", True, 1, "%"), ("swstr", "SwStr%", True, 1, "%"), ("foul", "Foul%", True, 1, "%")]),
    # the walk formula (Sean, 4 Oct 2026): BB% on Strike% + first-pitch strike% + three-ball strike% has R² .82 against .58 for Strike%
    # alone — Zone% / Chase% add nothing once Strike% is known; they stay fold-outs under Strike% and columns
    ("Zone & chase",         [("bb", "BB%", False, 1, "%"), ("strk", "Strike%", True, 1, "%"), ("fstrk", "1st-pitch Strike%", True, 1, "%"), ("b3strk", "3-ball Strike%", True, 1, "%")]),
    ("Results",              [("kbb", "K-BB%", True, 1, "%"), ("era", "ERA", False, 2, "")]),
    ("Batted ball",          [("gb", "GB%", True, 1, "%"), ("pu", "Popup%", True, 1, "%"), ("mixw", "Mix wOBA", False, 3, ""), ("mera", "Mix ERA", False, 2, ""),   # Mix wOBA on the card, Mix ERA a column (4 Oct 2026)
                              # EV allowed by batted-ball type (Sean, 7 Oct 2026: "add the gb fb and LD exit velo to the batted ball section"): the hitters' evfb / evld / evgb from his side
                              ("evgb", "EV on GB", False, 1, "mph"), ("evfb", "EV on FB", False, 1, "mph"), ("evld", "EV on LD", False, 1, "mph")]),
    # the four rates a pitcher owns outright, averaged (derived in the app from the four below it)
    ("Process score",        [("wsgp", "WSGP", True, 1, "")]),
    # one grade (Sean, 4 Oct 2026: "get rid of stuff+ and pitching+ being separate"): Pitching+ with its halves and Location+; Stuff+ still
    # built (the models, the sums, m.stuff) but no longer a card metric or a column
    ("Stuff",                [("pitch", "Pitching+", True, 0, ""), ("sloc", "Location+", True, 0, ""), ("fbv", "Fastball velo", True, 1, "mph"), ("ext", "Extension", True, 1, "ft")]),
    # what the ERA should be and what he's giving up: the expected / underlying marks beside contact quality
    ("Expected & contact",   [("uk", "uK%", True, 1, "%"), ("ubb", "uBB%", False, 1, "%"),   # the fitted process rates
                              ("ukb", "u(K-BB%)", True, 1, "%"),   # u(K-BB%) is derived in the app (expected K% − expected BB%)
                              ("siera", "SIERA", False, 2, ""),
                              ("ev", "Avg EV", False, 1, "mph"), ("hh", "Hard-Hit%", False, 1, "%"), ("brl", "Barrel%", False, 1, "%")]),
]
PITCHER_CARD_LEFT = 3   # groups in the card's left column (the folded group below doesn't sit in either)
PITCHER_CARD_FOLD = ["Expected & contact"]   # groups that ride below the card as a fold-out instead of a column
# fold-out rows under a pitcher card metric
PITCHER_SUB = {"kbb": [("k", "K%", True, 1, "%"), ("bb", "BB%", False, 1, "%")],
               "whf": [("swstr", "SwStr%", True, 1, "%"), ("zcon", "Z-Contact%", False, 1, "%")],
               "strk": [("zone", "Zone%", True, 1, "%"), ("osw", "O-Swing%", True, 1, "%")],
               "pitch": [("pwhf", "Whiff+", True, 0, ""), ("pbb", "Batted-ball+", True, 0, "")]}


def siera_raw(k, bb, gb, fb, pu, pa):
    """Swartz's SIERA (2011 form) before the seasonal constant."""
    if not pa:
        return None
    so, w, x = k / pa, bb / pa, (gb - fb - pu) / pa
    # the quadratic net-GB term is subtracted when net GB is positive and added when negative (Swartz 2011)
    return (6.145 - 16.986 * so + 11.434 * w - 1.858 * x + 7.653 * so * so
            - 6.664 * x * abs(x) + 10.130 * so * x - 5.195 * w * x)

UA = {"User-Agent": "Mozilla/5.0 (draft-board data build)"}


def log(*a):
    print(*a, flush=True)


# ============================================================================================
# 1. Statcast
# ============================================================================================
FRESH_DAYS = 3        # the last days before --end are always re-read from Savant (see load_statcast)


def savant_search_days(start: str, end: str, game_types, fresh: bool = False) -> pd.DataFrame:
    """Pitch-level rows straight from Savant's search, one day at a time (spring training and the postseason:
    pybaseball's statcast() clips its dates to the regular season). Cached per day under .cache/savant — but never an
    empty day, which may only be a day Savant hasn't posted yet. fresh=True skips the cache (the last few days)."""
    cache = Path(__file__).resolve().parent / ".cache" / "savant"
    cache.mkdir(parents=True, exist_ok=True)
    gt = "".join(f"{t}%7C" for t in sorted(game_types))
    out = []
    # nothing past yesterday, and the last FRESH_DAYS read again every time: Savant posts a day in pieces, and a half-posted one used to be kept
    last = dt.date.fromisoformat(seasons.yesterday()); recent = str(last - dt.timedelta(days=FRESH_DAYS - 1))
    for day in pd.date_range(start, min(str(end)[:10], str(last))):
        ds = str(day.date())
        f = cache / f"{ds}-{''.join(sorted(game_types))}.csv.gz"
        if f.exists() and not fresh and ds < recent:
            d = pd.read_csv(f, low_memory=False)
        else:
            url = ("https://baseballsavant.mlb.com/statcast_search/csv?all=true&hfPT=&hfAB=&hfGT=" + gt +
                   f"&hfPR=&hfZ=&stadium=&hfBBL=&hfNewZones=&hfPull=&hfC=&hfSea={day.year}%7C&hfSit=&player_type=batter&hfOuts=&opponent="
                   f"&pitcher_throws=&batter_stands=&hfSA=&game_date_gt={ds}&game_date_lt={ds}&hfInfield=&team=&position=&hfOutfield=&hfRO="
                   "&home_road=&hfFlag=&hfBBT=&metric_1=&hfInn=&min_pitches=0&min_results=0&group_by=name&sort_col=pitches"
                   "&player_event_sort=api_p_release_speed&sort_order=desc&min_pas=0&type=details&")
            for attempt in range(3):
                try:
                    r = requests.get(url, headers=UA, timeout=180); r.raise_for_status(); break
                except Exception as e:                    # noqa: BLE001
                    log(f"    retry {ds}: {type(e).__name__}"); time.sleep(5)
            else:
                continue
            d = pd.read_csv(io.StringIO(r.text), low_memory=False) if r.text.strip() else pd.DataFrame()
            if len(d):
                d.to_csv(f, index=False, compression="gzip")
        if len(d):
            out.append(d)
    log(f"  savant search: {sum(len(x) for x in out):,} pitches over {len(out)} days")
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=COLS)


def load_statcast(end: str) -> pd.DataFrame:
    socket.setdefaulttimeout(120)
    if GAME_TYPES != {"R"}:                              # spring / postseason: straight from Savant, day by day
        d = savant_search_days(SEASON_START, end, GAME_TYPES)
        d = d[[c for c in COLS if c in d.columns]]
        d = d[(d["game_date"].astype(str) <= end) & (d["game_type"].isin(GAME_TYPES))]
        log(f"  {len(d):,} pitches, {d.game_date.min() if len(d) else '-'} .. {d.game_date.max() if len(d) else '-'}")
        return d
    pb.cache.enable()
    # The last FRESH_DAYS come straight from Savant every run (below), and pybaseball is only asked for a day once it's older than that: it keeps the
    # first answer it gets for a year, so a day asked for the next morning — half posted, or before the scorers' corrections, or empty (24 Sep 2026, asked
    # for at 6:32 am) — would have come back as that copy as soon as it left the fresh window, all season long (22 Dec 2026)
    lo = str((pd.Timestamp(end) - pd.Timedelta(days=FRESH_DAYS - 1)).date())
    old = pd.Timestamp(lo) - pd.Timedelta(days=1)
    edges = sorted({pd.Timestamp(SEASON_START), *pd.date_range(SEASON_START, old, freq="MS"), old}) if old >= pd.Timestamp(SEASON_START) else []
    out = []
    for a, b in zip(edges[:-1], edges[1:]) if len(edges) > 1 else [(x, x) for x in edges]:
        b2 = b - pd.Timedelta(days=1) if b != edges[-1] else b
        if b2 < a:
            continue
        log(f"  statcast {a.date()} .. {b2.date()}")
        try:
            d = pb.statcast(start_dt=str(a.date()), end_dt=str(b2.date()), verbose=False)
            chunks = [d] if d is not None and len(d) else []
        except Exception as e:                          # one bad day-file from Savant: fetch the month day by day
            log(f"    month failed ({type(e).__name__}); retrying day by day")
            chunks = []
            for day in pd.date_range(a, b2):
                try:
                    x = pb.statcast(start_dt=str(day.date()), end_dt=str(day.date()), verbose=False)
                    if x is not None and len(x):
                        chunks.append(x)
                except Exception as e2:
                    log(f"    skipping {day.date()}: {type(e2).__name__}")
        for d in chunks:
            out.append(d[[c for c in COLS if c in d.columns]])
    new = savant_search_days(max(lo, SEASON_START), end, GAME_TYPES, fresh=True)
    if len(new):
        out.append(new[[c for c in COLS if c in new.columns]])
    # a suspended game's pitches are all filed under the day it began: one finished days later leaves pybaseball holding only the part it was first asked for (25 Dec 2026)
    try:
        for day in (x for x in seasons.late(seasons.games(SEASON_START, end), FRESH_DAYS) if x < lo):
            new = savant_search_days(day, day, GAME_TYPES, fresh=True)
            if len(new):
                out = [x[pd.to_datetime(x["game_date"]) != pd.Timestamp(day)] for x in out] + [new[[c for c in COLS if c in new.columns]]]
    except Exception as e:                              # noqa: BLE001 — MLB's schedule didn't answer: tomorrow's build has it
        log(f"  (suspended games skipped: {type(e).__name__}: {e})")
    if not out:
        raise SystemExit(f"no {SEASON} pitches through {end}")
    for x in out:
        x["game_date"] = pd.to_datetime(x["game_date"])
    d = pd.concat(out, ignore_index=True)
    d = d[(d["game_date"].astype(str) <= end) & (d["game_type"].isin(GAME_TYPES))]   # regular season by default
    log(f"  {len(d):,} pitches, {d.game_date.min()} .. {d.game_date.max()}")
    return d


# ============================================================================================
# Stuff: a pitch graded on its physical traits alone (Sean, 26 Sep 2026) — velocity, spin rate and axis, induced vertical
# and horizontal break, release height and side, extension, arm angle, the batter's side, and each pitch against his
# primary fastball (velocity and break differences). No location, no count: what the ball does, not where it went.
# Two models, trained at every build on this season and the two before (no model file to ship or pickle):
#   * whiff — the chance a swing at this pitch misses (every non-bunt swing);
#   * batted-ball type — ground ball, popup or air ball (line drives and flies together, as uERA treats them) on contact.
# The two combine the way uERA does, so a whiff is worth what it is to uERA: a Whiff% point is 0.933 of a K% point
# (UK in app.js), each strikeout takes a ball in play off the board; a ball in play is worth the league's wOBA for
# its type, the air balls at the league's line-drive share. Both put on the ERA scale, and
# Stuff+ = 100 + the % of runs it saves against the league (higher is better; Whiff+ and Batted-ball+ are its halves).
# (Strike+ and a location-aware Pitching+ / Location+ were tried and dropped, 26 Sep 2026: they added little over the
# Strike% already on the card.)
# 2 Oct 2026 (Sean, after Kyle Bland's pitch-model thread: "add all of it in"): two more models and three more inputs, each
# backtested on 2025 / 2026 (models trained on the seasons before, a pitcher's grade against his next half / next season):
#   * foul — the chance contact goes foul instead of into play (a foul saves ~0.085 runs over a ball in play);
#   * damage — the wOBA a ball in play is worth, straight from the traits; Batted-ball+ prices contact at half this, half the
#     GB / PU / air mix, which beat either alone;
#   * the pitcher's hand (the same mirrored pitch from a lefty gets ~2 more whiffs per 100 swings and ~3 more grounders per 100
#     balls in play — hitters see fewer lefties) and location-neutral vertical / horizontal approach angle (what's left of
#     VAA / HAA after the height / side it crossed at, within pitch type).
#   Together, against the next season: runs saved per 100 pitches r .40 -> .49, xwOBA allowed .44 -> .53, K-BB% .45 -> .56.
#   Tested and left out: ball / called-strike chances (helped within a season, hurt the next — command is his, not the
#   pitch's), seam-shifted-wake proxies (spin axis vs movement axis, break per rpm), release point against his fastball.
# 3 Oct 2026 (Sean: "add in the location aspect ... base it off all prior years ... the fixed model"):
#   * the models are FIXED: trained once by tools/models/train_stuff.py on every season from 2020 (spin axis) through the last
#     finished one, saved as model-workspace/stuff_models.joblib on the "models" release, loaded by every build; retrained each
#     off-season (the Train Stuff+ models workflow). Without the file the build trains as before (this season + two). Tested:
#     all six seasons grade as well as the last two and move pitchers less year to year (r .861 vs .847).
#   * a second family with LOCATION (where the pitch crossed the plate: height in the batter's zone, side) — whiff and
#     batted-ball type again, each also seeing the spot (Sean, 3 Oct 2026: "whiff+, bb+ and location+ ... feeds into pitching
#     plus ... a separate model from the stuff plus, but still have both predict whiff% and gb% and pu%"). Each location-aware
#     chance is carried with the stuff-only chance ON THE SAME PITCHES (swings for whiffs, balls in play for the mix — a whiff
#     chance is P(whiff | swing) at that spot, so over every pitch a ball in the dirt reads 80%), so Pitching+ = Stuff+ + what
#     location adds and Location+ = Pitching+ − Stuff+ + 100. Same-season r with Whiff% .73-.78 -> .86-.89; next-season
#     +.04-.07 for whiffs, a touch worse for the mix. The count was tested and left out (nothing on top of location). A
#     run-value regressor (FanGraphs' recipe) was tested against the component build and lost on every next-period target.
# ============================================================================================
STUFF = None        # {"lg": league means, "pt": by pitch type, "p": per-pitcher sums, "t": per pitcher-and-pitch-type sums} for the dataset being built
STUFF_PT = {"FF": 0, "SI": 1, "FC": 2, "SL": 3, "ST": 4, "SV": 5, "CU": 6, "KC": 7, "CS": 6, "CH": 8, "FS": 9, "FO": 9, "SC": 8,
            "KN": 10, "EP": 11, "FA": 0}
STUFF_COLS = ["release_spin_rate", "spin_axis", "pfx_x", "pfx_z", "release_pos_x", "release_pos_z", "arm_angle"]
STUFF_BB = {"ground_ball": 0, "popup": 1, "line_drive": 2, "fly_ball": 2}
STUFF_BUNT = {"foul_bunt", "missed_bunt", "bunt_foul_tip"}
# a pitcher's ctx.arsenal rows, one per pitch type (x = the model's chance; the plain ones are what happened)
STUFF_ARSENAL = ["pt", "n", "velo", "ivb", "hb", "spin", "xwhf", "xgb", "xpu", "whfp", "bbp", "stuffp", "whf", "gb", "pu", "sw", "bip",
                 "xfoul", "xdmg",      # xfoul: foul chance on contact (%); xdmg: the damage model's wOBA on contact
                 "xwhfl", "locp",      # xwhfl: whiff chance with location (%); locp: Location+ for the pitch (3 Oct 2026)
                 "xgbl", "xpul", "pitp", "whfpl", "bbpl",   # the location-aware GB / PU chances, Pitching+ and its Whiff+ / Batted-ball+
                 "xstk", "stk", "xchs", "chs",              # command (3 Oct 2026): the strike chance the swing and called-strike models give the pitch where it was thrown, and the chase chance out of the zone — each beside what happened (%)
                 "xfoull",              # the foul chance on contact with location (%; 4 Oct 2026), null under 5 contacted pitches
                 "xfoulw",              # ... and with the batter's swing too (the location chance where no swing was tracked)
                 "foul",                # what happened: fouls per contact (%; 6 Oct 2026, the Stuff+ tab's xFoul pair) — null under 5 contacted
                 "cstr", "xcstr"]       # called strikes per pitch (%) and the command models' called-strike chance per pitch (ck − cs over cn; 6 Oct 2026 — the Pitching+ tab's whiffs-to-strikeouts table)
STUFF_FOUL_RV = 0.085   # runs a foul saves over a ball in play (Statcast run expectancy, 2023-2026: .082-.090)
STUFF_DMG = 0.5         # Batted-ball+'s share of the damage model in a ball in play's value (the rest: the GB / PU / air mix)


STUFF_PARK = ["velo", "ivb", "hb", "spin"]     # the traits a ballpark moves (Coors' thin air takes ~3" off a four-seamer's ride)
STUFF_PARK_K = 400                             # shrinkage: a park × pitch type with n pitches keeps n / (n + 400) of its offset


def park_offsets(d: pd.DataFrame, f: pd.DataFrame) -> pd.DataFrame | None:
    """How much each park moves each pitch type's velocity, ride, run and spin (Sean, 29 Sep 2026: "park adjusted stuff+").
    A two-way fixed-effects fit — every pitch = his own pitch-type average (that season) + the park's offset — solved by
    alternating the two a few times, so a park isn't blamed for its home staff and a pitcher isn't credited for his park.
    Offsets are shrunk toward zero by sample and centred so the league's parks average out to nothing."""
    if "home_team" not in d.columns:
        return None
    yr = pd.to_datetime(d["game_date"]).dt.year.to_numpy()
    who = d["pitcher"].astype(str) + "_" + pd.Series(yr, index=d.index).astype(str) + "_" + d["pitch_type"].astype(str)
    park = d["home_team"].astype(str) + "_" + d["pitch_type"].astype(str)
    out = {}
    for c in STUFF_PARK:
        x = f[c]; ok = x.notna() & f.pt.notna()
        if ok.sum() < 20000:
            return None
        xs, ws, ps = x[ok], who[ok], park[ok]
        pe = pd.Series(0.0, index=xs.index)
        for _ in range(4):
            own = (xs - pe).groupby(ws).transform("mean")
            r = xs - own
            g = r.groupby(ps).agg(["sum", "size"])
            eff = g["sum"] / (g["size"] + STUFF_PARK_K)
            pe = ps.map(eff).fillna(0.0)
        # centre within each pitch type, pitch-weighted, so the league's own mean is untouched
        n = g["size"]; pt_of = eff.index.str.rsplit("_", n=1).str[-1]
        centre = (eff * n).groupby(pt_of).sum() / n.groupby(pt_of).sum()
        out[c] = eff - pt_of.map(centre).to_numpy()
    return pd.DataFrame(out)


def approach_angles(d: pd.DataFrame, num, L) -> tuple:
    """Vertical and horizontal approach angle at the front of the plate, location-neutral: what's left after the height (VAA)
    or side (HAA, arm side +) it crossed at, fitted within each pitch type — a flat fastball is flat wherever it's thrown."""
    if not all(c in d.columns for c in ("vy0", "vz0", "ay", "az", "plate_z")):
        nan = pd.Series(np.nan, index=d.index); return nan, nan
    vx0, vy0, vz0, ax, ay, az = (num(c) for c in ("vx0", "vy0", "vz0", "ax", "ay", "az"))
    vyf = -np.sqrt(np.maximum(vy0 ** 2 - 2 * ay * (50 - 17 / 12), 0)); t = (vyf - vy0) / ay
    vaa = -np.degrees(np.arctan((vz0 + az * t) / vyf))
    haa = -np.degrees(np.arctan((vx0 + ax * t) / vyf)) * np.where(L, -1, 1)
    out = []
    for a, loc in ((vaa, num("plate_z")), (haa, num("plate_x") * np.where(L, -1, 1))):
        r = pd.Series(np.nan, index=d.index)
        for _, idx in d.groupby("pitch_type").groups.items():
            x, y = loc[idx], a[idx]; m = (x.notna() & y.notna()).to_numpy()
            if m.sum() < 200:
                continue
            b = np.polyfit(x[m], y[m], 1); r[idx] = y - (b[0] * x + b[1])
        out.append(r)
    return out[0], out[1]


STUFF_LOC = ["lx", "lz"]


def location_features(d: pd.DataFrame) -> pd.DataFrame:
    """Where the pitch crossed the plate, for the location-aware whiff model: lz = height as a share of the batter's zone
    (0 = the knees, 1 = the letters), lx = side in feet, positive away from the batter whatever the hands. Not stuff — kept
    apart from stuff_features() so Stuff+ never sees them."""
    num = lambda c: pd.to_numeric(d[c], errors="coerce").astype(float) if c in d else pd.Series(np.nan, index=d.index)
    L = d["p_throws"].eq("L").to_numpy(); same = d["stand"].eq(d["p_throws"]).to_numpy()
    lx = num("plate_x") * np.where(L, -1, 1) * np.where(same, 1, -1)
    top, bot = num("sz_top"), num("sz_bot")
    lz = (num("plate_z") - bot) / (top - bot).where((top - bot) > 0.5)
    return pd.DataFrame({"lx": lx, "lz": lz}, index=d.index)


# The pitch before, in the same plate appearance (7 Oct 2026, with the season and release-consistency inputs in stuff_features): was it the
# same pitch type, how much faster or slower is this one, how far did the spot move (feet at the plate). The part of what the models miss
# that repeats year to year (actual − expected whiff r .29-.44, scratch pmodel.js) is where tunnelling and sequencing would live; the
# location family alone takes them — Stuff+ stays the pitch on its own. NaN on the first pitch of a PA and on a frame without the numbering
STUFF_SEQ = ["pv_same", "pv_dvelo", "pv_dloc"]


def seq_features(d: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame({c: np.full(len(d), np.nan) for c in STUFF_SEQ}, index=d.index)
    if not {"game_pk", "at_bat_number", "pitch_number", "plate_x", "plate_z", "release_speed"} <= set(d.columns): return out
    num = lambda c: pd.to_numeric(d[c], errors="coerce").astype(float)
    g = pd.DataFrame({"k": d["game_pk"].astype(str) + "_" + d["at_bat_number"].astype(str), "pn": num("pitch_number"), "pt": d["pitch_type"].astype(str),
                      "v": num("release_speed"), "x": num("plate_x"), "z": num("plate_z")}, index=d.index)
    g = g[g.pn.notna()].sort_values(["k", "pn"], kind="stable")
    prev = g.groupby("k", sort=False)[["pt", "v", "x", "z"]].shift(1)
    has = prev["v"].notna()
    out.loc[g.index[has], "pv_same"] = (g.pt == prev.pt).astype(float)[has].to_numpy()
    out.loc[g.index[has], "pv_dvelo"] = (g.v - prev.v)[has].to_numpy()
    out.loc[g.index[has], "pv_dloc"] = np.sqrt((g.x - prev.x) ** 2 + (g.z - prev.z) ** 2)[has].to_numpy()
    return out


STUFF_CMD = ["lx", "lz", "edge", "balls", "strikes"]   # the command models' inputs beyond the pitch's traits (3 Oct 2026)
# the batter's swing on the pitch (bat tracking, 2024 on): the foul model with swing (Sean, 4 Oct 2026: "i just really want his and other
# players foul ball data to be accurate") — a late, defensive swing is what a foul is, and whether a pitcher's pitches draw them is his
STUFF_SWING = ["bat_speed", "swing_length", "attack_angle", "attack_direction", "swing_path_tilt",
               "intercept_ball_minus_batter_pos_x_inches", "intercept_ball_minus_batter_pos_y_inches"]


def swing_features(d: pd.DataFrame) -> pd.DataFrame:
    num = lambda c: pd.to_numeric(d[c], errors="coerce").astype(float) if c in d else pd.Series(np.nan, index=d.index)
    return pd.DataFrame({c: num(c) for c in STUFF_SWING}, index=d.index)


def command_features(d: pd.DataFrame) -> pd.DataFrame:
    """Where the pitch crossed and the count it came in, for the command models (3 Oct 2026): location_features' lx / lz,
    edge = how far outside the strike zone it crossed, in feet (negative inside; the plate's half-width plus a ball's radius
    to the sides, the batter's own top and bottom), and the count. Not stuff — Stuff+ never sees them."""
    num = lambda c: pd.to_numeric(d[c], errors="coerce").astype(float) if c in d else pd.Series(np.nan, index=d.index)
    f = location_features(d)
    top, bot, px, pz = num("sz_top"), num("sz_bot"), num("plate_x"), num("plate_z")
    f["edge"] = np.maximum(px.abs() - (17 / 24 + 0.12), np.maximum(bot - pz, pz - top)).clip(lower=-1.5)
    f["balls"], f["strikes"] = num("balls"), num("strikes")
    return f


def stuff_features(d: pd.DataFrame, park: bool = True) -> pd.DataFrame:
    """One row of model inputs per pitch (NaN where Statcast has no tracking); lefties mirrored so both hands read alike.
    park: velocity, ride, run and spin are taken back to a neutral park first (park_offsets), so a Coors start doesn't
    read as worse stuff and a Tampa one as better; the displayed velo / IVB / HB / spin stay as measured."""
    num = lambda c: pd.to_numeric(d[c], errors="coerce").astype(float) if c in d else pd.Series(np.nan, index=d.index)
    L = d["p_throws"].eq("L").to_numpy()
    velo, spin, axis = num("release_speed"), num("release_spin_rate"), num("spin_axis")
    ivb, hb = 12 * num("pfx_z"), 12 * num("pfx_x") * np.where(L, 1, -1)            # inches; arm-side run positive
    if park:
        pf = park_offsets(d, pd.DataFrame({"pt": d["pitch_type"].map(STUFF_PT).astype(float), "velo": velo, "ivb": ivb, "hb": hb, "spin": spin}, index=d.index))
        if pf is not None:
            key = d["home_team"].astype(str) + "_" + d["pitch_type"].astype(str)
            velo = velo - key.map(pf["velo"]).fillna(0.0); ivb = ivb - key.map(pf["ivb"]).fillna(0.0)
            hb = hb - key.map(pf["hb"]).fillna(0.0); spin = spin - key.map(pf["spin"]).fillna(0.0)
    f = pd.DataFrame({"pt": d["pitch_type"].map(STUFF_PT).astype(float), "velo": velo, "spin": spin}, index=d.index)
    ax = np.radians(np.where(L, 360 - axis, axis))
    f["ax_s"], f["ax_c"], f["ivb"], f["hb"] = np.sin(ax), np.cos(ax), ivb, hb
    f["relx"], f["relz"] = num("release_pos_x") * np.where(L, 1, -1), num("release_pos_z")
    f["ext"], f["arm"] = num("release_extension"), num("arm_angle")
    f["same"] = (d["stand"] == d["p_throws"]).astype(float)
    f["lefty"] = L.astype(float)             # the same (mirrored) pitch plays up from the left side (2 Oct 2026)
    f["vaa"], f["haa"] = approach_angles(d, num, L)
    # against his primary fastball that season: his most-thrown four-seamer, sinker or cutter (per season, so a
    # training set spanning years compares each pitch with the fastball he had then)
    yr = pd.to_datetime(d["game_date"]).dt.year.to_numpy()
    fb = d["pitch_type"].isin(["FF", "SI", "FC"]) & f.velo.notna() & f.ivb.notna()
    x = pd.DataFrame({"pitcher": d["pitcher"], "yr": yr, "pt": d["pitch_type"], "velo": f.velo, "ivb": f.ivb, "hb": f.hb})[fb]
    top = x.groupby(["pitcher", "yr", "pt"]).size().reset_index(name="n").sort_values("n").groupby(["pitcher", "yr"]).tail(1)
    ref = (x.merge(top[["pitcher", "yr", "pt"]], on=["pitcher", "yr", "pt"]).groupby(["pitcher", "yr"])[["velo", "ivb", "hb"]].mean()
           .reindex(pd.MultiIndex.from_arrays([d["pitcher"].to_numpy(), yr])))
    f["dvelo"], f["divb"], f["dhb"] = f.velo.to_numpy() - ref.velo.to_numpy(), f.ivb.to_numpy() - ref.ivb.to_numpy(), f.hb.to_numpy() - ref.hb.to_numpy()
    # arsenal depth (whiff model only, Sean 27 Sep 2026): how much he throws this pitch, and how many pitches he throws a
    # real amount (5%+ that season; a 3% show-me pitch doesn't count). Tested on 2026: first-half xWhiff predicted the
    # second half's Whiff% at .679 against .655 without them (10%+ .665, "effective number of pitches" .674); command
    # habits (zone / edge rate, location spread) described the season better but predicted worse, so they're out
    k = pd.Series(d["pitcher"].astype(str).to_numpy() + "_" + yr.astype(str), index=d.index)
    sh = d.groupby([k, d["pitch_type"]]).size() / d.groupby(k).size()
    f["use"] = sh.reindex(pd.MultiIndex.from_arrays([k, d["pitch_type"]])).to_numpy()
    f["depth"] = sh[sh >= 0.05].groupby(level=0).size().reindex(k).to_numpy().astype(float)
    # the season (7 Oct 2026): with no season input the fixed models priced a 2026 pitch at what the same pitch earned in 2021-25 and read the
    # whole year 2 whiff points hot (2020-21 cold); a season number lets the level follow the year, and a season the models never saw scores at
    # the last one's level (a tree puts an out-of-range value in its last bin). Release consistency: how tightly he repeats his release point
    # on this pitch type that season (feet, the x / z spread combined) — a deception / tunnelling trait no per-pitch input carries
    f["season"] = (yr - 2020).astype(float)
    rel = pd.DataFrame({"x": f.relx, "z": f.relz}).groupby([d["pitcher"].to_numpy(), yr, d["pitch_type"].astype(str).to_numpy()]).std()
    f["relsd"] = np.sqrt(rel.x ** 2 + rel.z ** 2).reindex(pd.MultiIndex.from_arrays([d["pitcher"].to_numpy(), yr, d["pitch_type"].astype(str).to_numpy()])).to_numpy()
    # the models read velocity in STUFF_STEP mph steps (28 Dec 2026). scikit-learn cuts a column in at most 255 places, by default into equal shares of
    # all the pitches, so the last cut on velocity fell at 100.2-100.4 mph and 103 scored as 100.5 did (four-seamers at 102+: 36.5% whiffs, 31.4%
    # expected). With fewer distinct speeds than that it can cut between any two. Last, so the gap to his own fastball is exact; park=False is as measured
    if park: f["velo"] = (f.velo.clip(70, 105) / STUFF_STEP).round() * STUFF_STEP
    f.loc[f.pt.isna() | f.velo.isna() | f.ivb.isna()] = np.nan                        # untracked or unclassed: no grade
    return f


# the models' unused inputs (Sean's review of the pitching models, 13 Nov 2026): the season number and the release-point spread raised how much of a
# pitcher's own results the expected rates absorbed on a retrain (19% -> 29% of his whiff gap, scratch pm/leak.js) and added nothing forward (the app's
# league shift already puts a new season on its level), so they are computed but no longer fed to a model
STUFF_UNUSED = ["season", "relsd"]
STUFF_STEP = 0.15                                  # 70 to 105 mph in 234 speeds; keep it under 255
STUFF_UP = {"velo"}                                # the whiff models: all else the same, a faster pitch never has the lower chance
STUFF_WHIFF_ONLY = ["use", "depth"]                # inputs the batted-ball model leaves out (they didn't help it)


# what a prior season keeps for training (the rest of its columns are dropped as it loads, to keep memory down)
STUFF_TRAIN = ["game_date", "game_type", "pitcher", "batter", "stand", "p_throws", "description", "type", "events", "bb_type", "pitch_type",
               "game_pk", "at_bat_number", "pitch_number",      # the pitch before in the plate appearance: seq_features (7 Oct 2026)
               "release_speed", "release_extension", "home_team", "woba_value", "woba_denom",      # home_team: the park adjustment;
               "plate_x", "plate_z", "vx0", "vy0", "vz0", "ax", "ay", "az", "sz_top", "sz_bot",
               "balls", "strikes", "zone",                # woba: damage; the rest: approach angles, location; the count and zone: the command models
               "bat_speed", "swing_length", "attack_angle", "attack_direction", "swing_path_tilt",   # the batter's swing: the foul model with swing (4 Oct 2026)
               "intercept_ball_minus_batter_pos_x_inches", "intercept_ball_minus_batter_pos_y_inches"] + STUFF_COLS
STUFF_YEARS = 2          # prior seasons the models train on besides this one: three seasons in all — tested on 2026 (26 Sep
                         # 2026), a third season still helped a little, a fourth to sixth added nothing, recency weights neither


def load_prior_season(year: int) -> pd.DataFrame:
    """A past regular season for the Stuff models' training (pybaseball's cache makes it cheap after the first
    time). Empty if it can't be had — the models then train on what they have.
    Never a day Savant may still be posting: pybaseball keeps every day's answer for a year, an empty one too, so asking for the rest of a season in
    progress (the minors read theirs as the reference) would have blanked its coming days in data.js as well (22 Dec 2026)"""
    try:
        pb.cache.enable()
        out = []
        last = pd.Timestamp(min(f"{year}-10-31", str(dt.date.fromisoformat(seasons.yesterday()) - dt.timedelta(days=FRESH_DAYS))))
        for a in pd.date_range(f"{year}-03-01", f"{year}-10-31", freq="MS"):
            b = min(a + pd.offsets.MonthEnd(0), last)
            if b < a:
                break
            try:
                x = pb.statcast(start_dt=str(a.date()), end_dt=str(b.date()), verbose=False)
            except Exception as e:                          # noqa: BLE001 — a bad month costs that month
                log(f"    stuff: {year} {a:%b} skipped ({type(e).__name__})"); continue
            if x is not None and len(x):
                x = x[x["game_type"].eq("R")] if "game_type" in x.columns else x
                out.append(x[[c for c in STUFF_TRAIN if c in x.columns]])
        return pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=STUFF_TRAIN)
    except Exception as e:                                  # noqa: BLE001
        log(f"    stuff: no {year} data ({type(e).__name__})")
        return pd.DataFrame(columns=STUFF_TRAIN)


def load_prior_seasons(season: int) -> pd.DataFrame:
    parts = [load_prior_season(season - k) for k in range(1, STUFF_YEARS + 1)]
    parts = [x for x in parts if len(x)]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=STUFF_TRAIN)


STUFF_OUT = ["st_n", "st_w", "st_g", "st_p", "st_bw", "st_bg", "st_bp",   # st_b*: the league means for the pitch's own type
             "st_f", "st_d", "st_bf", "st_bd",                         # foul chance on contact, damage (wOBA on contact)
             "st_nl", "st_wl", "st_ws", "st_bwl", "st_bws",            # on the pitches swung at: whiff chance with location, the
                                                                      # stuff-only chance on the same swings, and the type's means of each (3 Oct 2026)
             "st_nb", "st_gl", "st_pl", "st_gs", "st_ps", "st_bgl", "st_bpl", "st_bgs", "st_bps",   # the same on balls in play for GB / PU
             "st_cn", "st_cs", "st_ck", "st_co", "st_cso", "st_ci", "st_csi", "st_cwi", "st_cw",    # command (3 Oct 2026): graded for it, its swing and strike chances, out of the zone (and its swing chance), in the zone (swing and swing-and-miss chances), swing-and-miss chance on every pitch
             "st_nf", "st_fl", "st_fs", "st_fw"]   # fouls with location (and st_fw: with the batter's swing too, 4 Oct 2026) (4 Oct 2026): on the pitches contacted, the foul chance where the pitch crossed, and the stuff-only one on the same contact


def add_stuff(d: pd.DataFrame, prior=None, ref: pd.DataFrame | None = None, season: int | None = None) -> pd.DataFrame:
    """Score every pitch on its traits alone: the chance a swing misses (st_w), the chance contact is a grounder / popup
    (st_g / st_p), st_n = 1 if graded. Sets STUFF for the pitcher rows and league constants. A failure costs the grades,
    never the build.
    The models are the fixed ones in STUFF_MODELS when the file is there (3 Oct 2026); without it they're trained here on
    prior (a frame, or a function that loads it — only called when training) plus this dataset, as before.
    With ref (the minors, Sean 27 Sep 2026): the league means and each pitch type's baseline come from ref (that MLB
    season), so a Triple-A pitch is graded against MLB pitches of its type."""
    global STUFF
    STUFF = None
    for c in STUFF_OUT:
        d[c] = 0.0
    if not all(c in d.columns for c in ["pfx_x", "pfx_z", "release_spin_rate"]):
        log("  stuff: no pitch-tracking columns in this data"); return d
    try:
        if season is None:
            try: season = int(str(d["game_date"].iloc[0])[:4])
            except Exception: season = None                  # noqa: BLE001
        M = load_stuff_models(season)
        if M is None:
            prior = prior() if callable(prior) else prior
            if ref is not None:
                train = prior
            else:
                train = pd.concat([prior, d[[c for c in STUFF_TRAIN if c in d.columns]]], ignore_index=True) if prior is not None and len(prior) else d
            M = train_stuff_models(train)
        STUFF = _grade_stuff(M, d, ref, prior_types(season) if ref is None else None) if M else None
    except Exception as e:                                  # noqa: BLE001
        for c in STUFF_OUT:
            d[c] = 0.0
        log(f"  !! stuff skipped: {type(e).__name__}: {e}")
    return d


TYPE_MIN = 500              # a pitch type has a baseline of its own from this many pitches in the season


def prior_types(season: int | None) -> dict:
    """Last season's pitch-type baselines (consts.stuff.types in its finished file), for the types this season hasn't thrown TYPE_MIN times yet. The fixed
    models grade every year on one scale, so they stand in as they are; without them a splitter's first weeks were measured against the league's
    average pitch and read far above any other's (22 Dec 2026)."""
    try:
        with open(HERE / "hist" / f"mlb-{int(season) - 1}.js", encoding="utf-8") as f:
            m = re.search(r'"types":\s*(\{[^{}]*\})', f.read(60000))
        return {k: v for k, v in json.loads(m.group(1)).items() if len(v) >= 12 and None not in v} if m else {}
    except (OSError, ValueError, TypeError):
        return {}


def load_stuff_models(season: int | None = None):
    """The fixed models, if the file is there (the daily workflow downloads it from the models release).
    Split by pitcher since 29 Dec 2026 (train_stuff_models): each man is graded by the models that never saw him. The shapes before it still load: a set for
    the even seasons and one for the odd (13 Nov 2026), and one set for everything."""
    if not STUFF_MODELS.exists():
        return None
    try:
        M = joblib.load(STUFF_MODELS)
        t = M.get("trained", {})
        if "folds" in M:
            if season is None:
                log("  stuff: a fold file needs the season to pick its fold — training instead"); return None
            f = M["folds"]["odd" if season % 2 == 0 else "even"]      # the fold trained on the OTHER parity
            log(f"  stuff: {season} scored by the models trained on the {'odd' if season % 2 == 0 else 'even'} seasons ({t.get('at', '?')}, {t.get('seasons', '?')})")
            return f
        log(f"  stuff: fixed models trained {t.get('at', '?')} on {t.get('seasons', '?')}" + (f", {M['sets']} groups of pitchers, each graded by the models that never saw it" if M.get("sets") else ""))
        return M
    except Exception as e:                                  # noqa: BLE001
        log(f"  stuff: {STUFF_MODELS.name} couldn't be loaded ({type(e).__name__}: {e}) — training instead")
        return None


STUFF_SETS = 4                                     # how many groups the pitchers are split into


def stuff_set(pitcher, n: int) -> np.ndarray:
    """Which of n groups each pitcher is in, off his MLB number alone, so he is in the same one in every season and level, and a debutant has one too."""
    return ((pd.to_numeric(pd.Series(pitcher), errors="coerce").fillna(0).to_numpy().astype("int64") * 2654435761 % 2**32) * n) >> 32


def train_stuff_models(train: pd.DataFrame, sets: int = STUFF_SETS) -> dict | None:
    """The models, from a frame of pitches (STUFF_TRAIN columns), with their input columns: what train_stuff.py saves to model-workspace/stuff_models.joblib.
    Each is a list of `sets`, one for each group of pitchers (stuff_set), and the i-th learned from everyone but group i, which it grades. So nobody is graded by a model that has seen a pitch of his, in any season (Sean, 29 Dec 2026: "make sure no season
    is built on something that has seen him already"). By season, as from 13 Nov 2026, each set had his seasons on either side: his expected whiffs
    carried some of what he had really done, and xK% matched the next season's K% at r .679 where models that had never seen him make it .623."""
    from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
    t0 = time.time()
    ftr = stuff_features(train)
    ok = ftr.velo.notna().to_numpy()
    desc = train["description"].to_numpy()
    sw = ok & np.isin(desc, list(SWING)) & ~np.isin(desc, list(STUFF_BUNT))
    bb = train["bb_type"].map(STUFF_BB)
    bbi = bb.fillna(-1).to_numpy().astype(int)
    bip = ok & train["type"].eq("X").to_numpy() & bb.notna().to_numpy() & ~train["events"].fillna("").str.contains("bunt").to_numpy()
    if sw.sum() < 5000 * sets or bip.sum() < 2000 * sets:
        log(f"  stuff: too few tracked pitches ({sw.sum()} swings)"); return None
    kw = dict(max_iter=600, learning_rate=0.06, max_leaf_nodes=63, min_samples_leaf=200, l2_regularization=1.0,
              categorical_features=[0], early_stopping=True, validation_fraction=0.1, random_state=0)
    grp = stuff_set(train["pitcher"], sets)
    def fit(X, y, m, up=None, kind=HistGradientBoostingClassifier):           # X, y: every row; m: the rows it's about. One model a group, without that group's rows
        kw1 = kw if up is None else dict(kw, monotonic_cst=up)
        return [kind(**kw1).fit(X[k], y[k]) for k in (m & (grp != i) for i in range(sets))]
    # a trait no pitch in the training seasons has (spin axis and arm angle before 2020) is left out: an all-empty
    # column makes the fit fail outright (numpy's "window shape" error), which cost 2015-2019 every grade
    seen = lambda c, m: bool(np.isfinite(ftr[c].to_numpy(dtype=float)[m]).any())
    wcols = [c for i, c in enumerate(ftr.columns) if i == 0 or (seen(c, sw) and c not in STUFF_UNUSED)]     # column 0 is the categorical one
    bcols = [c for c in wcols if c not in STUFF_WHIFF_ONLY and seen(c, bip)]
    if len(wcols) < len(ftr.columns): log(f"  stuff: graded without {', '.join(c for c in ftr.columns if c not in wcols)}")
    ftr = ftr[wcols]; Xtr = ftr.to_numpy()
    up = lambda cols: [int(c in STUFF_UP) for c in cols]
    wm = fit(Xtr, np.isin(desc, list(WHIFF)), sw, up(wcols))
    bm = fit(ftr[bcols].to_numpy(), bbi, bip)
    # foul: of the swings that made contact, the ones that stayed alive; damage: a ball in play's wOBA value
    con = sw & ~np.isin(desc, list(WHIFF))
    fm = fit(Xtr, desc == "foul", con)
    wv = pd.to_numeric(train["woba_value"], errors="coerce").to_numpy() if "woba_value" in train else np.full(len(train), np.nan)
    wd = pd.to_numeric(train["woba_denom"], errors="coerce").fillna(0).to_numpy() if "woba_denom" in train else np.zeros(len(train))
    dmk = bip & (wd > 0) & np.isfinite(wv)
    dm = fit(ftr[bcols].to_numpy(), wv, dmk, kind=HistGradientBoostingRegressor) if dmk.sum() >= 2000 * sets else None
    # whiff with location (3 Oct 2026): the same inputs plus where the pitch crossed the plate
    loc = pd.concat([location_features(train), seq_features(train)], axis=1); lcols = wcols + STUFF_LOC + STUFF_SEQ   # + the pitch before (7 Oct 2026)
    fl = pd.concat([ftr, loc], axis=1); lbcols = bcols + STUFF_LOC + STUFF_SEQ
    lm = fit(fl[lcols].to_numpy(), np.isin(desc, list(WHIFF)), sw, up(lcols)) if seen_loc(loc, sw) else None
    lbm = fit(fl[lbcols].to_numpy(), bbi, bip) if seen_loc(loc, bip) else None
    # foul with location (Sean, 4 Oct 2026: "factor in the sequencing location and count for expected foul balls"): where the
    # pitch crossed lifts the pitcher-level fit with foul-on-contact from r .69-.75 to .74-.79 (2025-26, models through 2024)
    # and next season's from .67 to .69; the count and the pitch before (type, velo change, spot moved, what it did, pitch
    # number) added nothing on top and were left out (scratch foulseq.py). The stuff-only foul model stays for Stuff+
    flm = fit(fl[lcols].to_numpy(), desc == "foul", con) if seen_loc(loc, con) else None
    # foul with location and the batter's swing (Sean, 4 Oct 2026): bat speed, swing length, attack angle / direction, path tilt and the
    # intercept point on the contacted pitch — trained on the contact that has bat tracking (2024 on). Backtest (scratch foulsw.py, each
    # season scored by models trained on the other two): pitcher-level r with foul-on-contact .741 / .773 / .734 (location) → .766 /
    # .787 / .762, and the spread of expected rates widens toward the real one (sd 2.6-2.8 → 2.9-3.1 against 3.5). Skenes 2026: 54.1 →
    # 55.1 (actual 56.9); Sasaki 2025 52.0 → 47.2 (44.8); Mason Miller 2025 57.2 → 60.5 (61.2). A pitch without a tracked swing is
    # graded by the location model instead (_grade_stuff), so seasons before 2024 read the location number
    # the nets behind Stuff xK%, off the same groups; the two tree models above say what was expected of each hitter's swings
    nets = {}
    if lm is not None and flm is not None and {"batter", "balls", "strikes"} <= set(train.columns):
        nb, ns = (pd.to_numeric(train[c], errors="coerce").to_numpy(dtype=float) for c in ("balls", "strikes")); yr = pd.to_datetime(train["game_date"]).dt.year.to_numpy()
        for nm, m0, y in (("whiff", sw, np.isin(desc, list(WHIFF))), ("foul", con, desc == "foul")):
            m = np.flatnonzero(m0 & np.isfinite(nb) & np.isfinite(ns)); Xt = fl[lcols].to_numpy()[m]; ex = np.zeros(len(m)); g = grp[m]
            for i, mod in enumerate(lm if nm == "whiff" else flm):
                if (g == i).any(): ex[g == i] = mod.predict_proba(Xt[g == i])[:, 1]
            bat = batter_lean(train["batter"].to_numpy()[m], train["pitcher"].to_numpy()[m], yr[m], y[m] - ex)
            for tag, more in (("", []), ("_arm", NET_ARM)):
                q = fl["arm"].notna().to_numpy()[m] if tag else np.ones(len(m), bool)
                nets[nm + tag] = train_nets(fl[["pt"] + NET_COLS + more].to_numpy()[m[q]], y[m[q]], g[q], nb[m[q]], ns[m[q]], bat[q], NET_SIZE[nm], sets)
            log(f"  stuff: {nm} nets on {len(m):,} ({time.time() - t0:.0f}s)")
    swf = swing_features(train); fwcols = lcols + STUFF_SWING; fwm = None
    cb = con & swf["bat_speed"].notna().to_numpy() if flm is not None else np.zeros(len(train), bool)
    if cb.sum() >= 20000 * sets:
        fwm = fit(pd.concat([fl, swf], axis=1)[fwcols].to_numpy(), desc == "foul", cb)
    else:
        log(f"  stuff: too little contact with bat tracking for the foul-with-swing model ({cb.sum():,})")
    # command (3 Oct 2026; Sean: "a pitchers command and ability to generate chases, stay in the zone and throw strikes and avoid
    # balls"): P(swing) from the pitch's traits, its spot, how far off the plate it was and the count, and P(called strike | taken)
    # from its type, spot and count. Together they give every pitch a strike chance, a chase chance out of the zone and — with
    # the location whiff model — a swing-and-miss chance: the rates uBB%'s fit runs on, from where he threw instead of what came
    # of it. Pitchouts, intentional balls and bunts stay out of the training. Backtested 2024-26 (cmd.py): an expected-rate
    # uBB% tracks the season's BB% less closely than the actual-rate one (r .71 vs .80) but predicts next season's as well or
    # better, and 0.6 actual / 0.4 expected beats either (next-season error 1.23 / 1.29 BB% points vs 1.27 / 1.42); for K% the
    # expected rates added nothing, so uK% is unchanged
    sm = cm = scols = ccols = None; ncmd = 0
    if "balls" in train.columns and "strikes" in train.columns and seen_loc(loc, ok):
        cf = command_features(train); fc = pd.concat([fl, cf[["edge", "balls", "strikes"]]], axis=1)
        fin = lambda c: np.isfinite(cf[c].to_numpy(dtype=float))
        cok = (ok & fin("lz") & fin("balls") & fin("strikes") & ~np.isin(desc, list(STUFF_BUNT)) & ~np.isin(desc, ["pitchout", "intent_ball"])
               & ~train["events"].fillna("").str.contains("bunt").to_numpy())
        tk = cok & np.isin(desc, ["called_strike", "ball", "blocked_ball"])
        if cok.sum() >= 20000 * sets and tk.sum() >= 10000 * sets:
            scols, ccols = wcols + STUFF_CMD, ["pt"] + STUFF_CMD + ["same", "lefty"]
            sm = fit(fc[scols].to_numpy(), np.isin(desc, list(SWING)), cok)
            cm = fit(fc[ccols].to_numpy(), desc == "called_strike", tk)
            ncmd = int(cok.sum())
        else:
            log(f"  stuff: too few pitches with a count and location for the command models ({cok.sum():,})")
    log(f"  stuff: trained on {sw.sum():,} swings / {bip.sum():,} balls in play / {ncmd:,} pitches for command ({len(train):,} pitches, {sets} groups of pitchers, {time.time() - t0:.0f}s)")
    return {"sets": sets, "whiff": wm, "whiff_loc": lm, "bb": bm, "bb_loc": lbm, "foul": fm, "foul_loc": flm, "foul_sw": fwm, "dmg": dm, "swing": sm, "call": cm, "nets": nets,
            "wcols": wcols, "bcols": bcols, "lcols": lcols, "lbcols": lbcols, "scols": scols, "ccols": ccols, "fwcols": fwcols,
            "trained": {"at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M"), "pitches": int(len(train)), "swings": int(sw.sum())}}


# The two nets behind Stuff xK% (Sean, 31 Dec 2026): the whiff chance of a swing and the foul chance of contact, where the pitch crossed. They took over
# from the tree models (whiff_loc, foul_loc) because those did worse on pitchers they had never met. What else they do that the trees didn't:
#  - the count is an input, then averaged out over the league's counts: with two strikes a hitter protects, and a pitcher whose curveballs come then read worse than they were
#  - who was swinging is an input (his whiffs or fouls over expected against everybody else), then set to an average hitter
#  - two sets: one with the arm angle and spin axis, one without for the pitches they weren't measured on (2015-19, some minor-league parks). The first leans on them,
#    and with them blank it did worse than the trees on those seasons (next season's K% r .57 against .62; .63 without)
#  - fastballs over 97 and over 100 have a slope of their own, and count again in training from 99 up: there are few of them, and 103 mph read as 100
# Every input is held to the range all but one pitch in a thousand is in: past it a net runs on in a straight line. Kept as plain arrays, no class or package version
NET_ARM = ["arm", "ax_s", "ax_c"]
NET_COLS = ["velo", "spin", "ivb", "hb", "relx", "relz", "ext", "same", "lefty", "vaa", "haa", "dvelo", "divb", "dhb"] + STUFF_LOC + STUFF_SEQ
NET_HOT, NET_OVER = (97.0, 100.0), (99.0, 100.0, 101.0, 101.0, 102.0, 102.0)
NET_SIZE = {"whiff": [((128, 64), 1024), ((128, 64), 1024)], "foul": [((64, 64), 1024), ((128, 64), 1024)]}
NET_EPOCHS, NET_ALPHA, NET_LR = 8, 0.001, 0.002


def net_inputs(X, N: dict, balls, strikes, bat=0.0) -> np.ndarray:
    """X: pitch type code, then NET_COLS. balls / strikes: a column each, or one count for every pitch."""
    pt, Z = X[:, 0], X[:, 1:]; n = len(X); at = NET_COLS.index   # the arm set has three more columns, at the end
    z = np.clip(Z, N["lo"], N["hi"]); lx, lz = z[:, at("lx")], z[:, at("lz")]; col = lambda v: np.broadcast_to(np.asarray(v, "float32"), (n,))
    o = [((z - N["mu"]) / N["sd"])] + [c[:, None] for c in [pt == k for k in range(12)] + [
        np.isnan(Z[:, at("pv_same")]), np.maximum(np.abs(lx) - .83, 0) * 2, np.maximum(-lz, 0) * 2, np.maximum(lz - 1, 0) * 2, np.abs(lx)]
        + [np.where(pt <= 2, np.maximum(z[:, 0] - h, 0) / 2, 0) for h in NET_HOT] + [col(balls) - 1, col(strikes) == 1, col(strikes) == 2, col(bat) * 12]]
    return np.clip(np.nan_to_num(np.concatenate(o, 1).astype("float32")), -5, 5)


def net_run(nets: list, E: np.ndarray) -> np.ndarray:
    out = 0
    for W, B in nets:
        a = E
        for i, (w, b) in enumerate(zip(W, B)):
            a = a @ w + b
            if i < len(W) - 1: np.maximum(a, 0, out=a)
        out = out + 1 / (1 + np.exp(-a[:, 0].astype(float)))
    return out / len(nets)


def net_chance(N: dict, X: np.ndarray, grp: np.ndarray, step: int = 200_000) -> np.ndarray:
    """Every pitch, by the nets that never saw its pitcher, at the league's mix of counts and against an average hitter."""
    out = np.zeros(len(X))
    for i, nets in enumerate(N["nets"]):
        idx = np.flatnonzero(grp == i)
        for a in range(0, len(idx), step):
            j = idx[a:a + step]; x = X[j]
            for b, s, w in N["counts"]: out[j] += w * net_run(nets, net_inputs(x, N, b, s))
    return out


def batter_lean(batter, pitcher, year, over, k: int = 80) -> np.ndarray:
    """How far a hitter's rate sat over what was expected that season, without this pitcher's pitches. over: actual less expected, a row a swing."""
    b = pd.factorize(pd.MultiIndex.from_arrays([batter, year]))[0]; j = pd.factorize(pd.MultiIndex.from_arrays([batter, year, pitcher]))[0]
    return ((np.bincount(b, over)[b] - np.bincount(j, over)[j]) / (np.bincount(b)[b] - np.bincount(j)[j] + k)).astype("float32")


def train_nets(X, y, grp, balls, strikes, bat, sizes, sets: int = STUFF_SETS) -> dict:
    """One group of nets for each group of pitchers, without that group. Rows: the swings (or the contact) only."""
    from sklearn.neural_network import MLPClassifier
    X = np.asarray(X, "float32"); q = np.nanquantile(X[:, 1:], [.001, .999], axis=0); z = np.clip(X[:, 1:], *q)
    N = {"lo": q[0].astype("float32"), "hi": q[1].astype("float32"), "mu": np.nanmean(z, 0).astype("float32"), "sd": (np.nanstd(z, 0) + 1e-6).astype("float32"), "nets": []}
    N["counts"] = [(b, s, float(((balls == b) & (strikes == s)).mean())) for b in range(4) for s in range(3)]; t = sum(c[2] for c in N["counts"]); N["counts"] = [(b, s, w / t) for b, s, w in N["counts"]]
    # the top of the range is where the fastest pitches are: speed is held to 70-105, as the features are
    N["hi"][0] = 105.0; E = net_inputs(X, N, balls, strikes, bat); fast = X[:, 0] <= 2
    for i in range(sets):
        mine = np.flatnonzero(grp != i); idx = np.concatenate([mine] + [mine[fast[mine] & (X[mine, 1] >= v)] for v in NET_OVER]); nets = []
        for n, (hid, bs) in enumerate(sizes):
            r = np.random.default_rng(i + 17 * n); m = MLPClassifier(hidden_layer_sizes=hid, alpha=NET_ALPHA, batch_size=bs, learning_rate_init=NET_LR, max_iter=1, random_state=i + 17 * n)
            for e in range(NET_EPOCHS):
                if e: m._optimizer.learning_rate_init = m._optimizer.learning_rate = NET_LR * (1 - e / NET_EPOCHS) + NET_LR / 20
                j = r.permutation(idx); m.partial_fit(E[j], y[j], classes=[False, True])
            nets.append(([w.astype("float32") for w in m.coefs_], [b.astype("float32") for b in m.intercepts_]))
        N["nets"].append(nets)
    return N


def seen_loc(loc: pd.DataFrame, m) -> bool:
    return bool(np.isfinite(loc["lz"].to_numpy(dtype=float)[m]).mean() > 0.5)


def _grade_stuff(M: dict, d: pd.DataFrame, ref: pd.DataFrame | None = None, prior: dict | None = None):
    """Grade a dataset with the models: per-pitch chances into d's st_* columns, the yardstick (this dataset's pitches, or
    ref's; prior_types' for a type not thrown enough yet) into STUFF's league / per-type means, and the per-pitcher and per-pitch-type sums for the cards."""
    t0 = time.time()
    wm, lm, bm, lbm, fm, dm, flm, fwm = M["whiff"], M.get("whiff_loc"), M["bb"], M.get("bb_loc"), M["foul"], M.get("dmg"), M.get("foul_loc"), M.get("foul_sw")
    wcols, bcols, lcols, lbcols = M["wcols"], M["bcols"], M.get("lcols", M["wcols"] + STUFF_LOC), M.get("lbcols", M["bcols"] + STUFF_LOC)
    def score(x):
        f = stuff_features(x); has = f.velo.notna().to_numpy()
        grp = stuff_set(x["pitcher"], M.get("sets", 1))[has]
        def ask(models, X):                                              # every pitch asks the model that never saw its pitcher; X: the graded pitches
            if not isinstance(models, list): models = [models]           # a file from before 29 Dec 2026: one model for everybody
            out = None
            for i, mod in enumerate(models):
                k = grp == i
                if not k.any(): continue
                p = mod.predict_proba(X[k]) if hasattr(mod, "predict_proba") else mod.predict(X[k])
                if out is None: out = np.zeros((len(X),) + p.shape[1:])
                out[k] = p
            return out if out is not None else np.zeros((0, 3))
        for c in wcols:                                                  # a column the models know that this frame lacks (older data)
            if c not in f.columns: f[c] = np.nan
        X = f[wcols].to_numpy()[has]; Xb = f[bcols].to_numpy()[has]
        out = {"w": ask(wm, X)[:, 1], "b": ask(bm, Xb), "f": ask(fm, X)[:, 1],
               "d": ask(dm, Xb) if dm is not None else np.full(has.sum(), np.nan)}
        fl = pd.concat([f, location_features(x), seq_features(x)], axis=1) if lm is not None or lbm is not None or flm is not None else None
        out["wl"] = ask(lm, fl[lcols].to_numpy()[has])[:, 1] if lm is not None else out["w"].copy()
        out["bl"] = ask(lbm, fl[lbcols].to_numpy()[has]) if lbm is not None else out["b"].copy()
        out["fl"] = ask(flm, fl[lcols].to_numpy()[has])[:, 1] if flm is not None else None   # None: a file trained before it, and the sums stay 0
        NT = M.get("nets") or {}                                          # Stuff xK%'s whiffs and fouls; a file without them keeps the trees'
        if NT and fl is not None:
            Xn = fl[["pt"] + NET_COLS + NET_ARM].to_numpy(dtype="float32")[has]; arm = fl[NET_ARM].notna().all(axis=1).to_numpy()[has]; k = 1 + len(NET_COLS)
            for c, nm in (("wl", "whiff"), ("fl", "foul")):
                v = np.zeros(len(Xn)); v[arm] = net_chance(NT[nm + "_arm"], Xn[arm], grp[arm]); v[~arm] = net_chance(NT[nm], Xn[~arm][:, :k], grp[~arm]); out[c] = v
        out["fw"] = None
        if fwm is not None and out["fl"] is not None:                 # with the batter's swing where it was tracked, the location chance where not
            swf = swing_features(x); fw = pd.concat([fl, swf], axis=1)
            for c in M["fwcols"]:
                if c not in fw.columns: fw[c] = np.nan
            hb = swf["bat_speed"].notna().to_numpy()[has]
            out["fw"] = np.where(hb, ask(fwm, fw[M["fwcols"]].to_numpy()[has])[:, 1] if hb.any() else 0.0, out["fl"])
        # command (3 Oct 2026): the swing and called-strike chances on every graded pitch that has a spot and a count
        sm, cm = M.get("swing"), M.get("call")
        out["cn"] = None
        if sm is not None and cm is not None and "balls" in x.columns and "strikes" in x.columns:
            cf = command_features(x); fc = pd.concat([f, cf], axis=1)
            for c in M["scols"]:
                if c not in fc.columns: fc[c] = np.nan
            cmask = (np.isfinite(cf.lz.to_numpy(dtype=float)) & np.isfinite(cf.balls.to_numpy(dtype=float)) & np.isfinite(cf.strikes.to_numpy(dtype=float)))[has]
            if cmask.any():
                out["cn"] = cmask.astype(float)
                out["ps"] = np.where(cmask, ask(sm, fc[M["scols"]].to_numpy()[has])[:, 1], 0.0)
                out["pc"] = np.where(cmask, ask(cm, fc[M["ccols"]].to_numpy()[has])[:, 1], 0.0)
        return has, out
    has, o = score(d)
    if o["cn"] is not None:
        # the sums the site's expected rates come from: xStrike% = ck / cn, xSwing% = cs / cn, xChase% = cso / co,
        # xZ-Contact% = 1 − cwi / csi, xWhiff% = cw / cs — the swing chance times the location whiff chance is a pitch's
        # swing-and-miss chance. Zone 1-9 is in, 11-14 out (Statcast's); a pitch with no zone counts for strikes and swings only
        cn, ps, pc = o["cn"], o["ps"], o["pc"]
        zone = pd.to_numeric(d["zone"], errors="coerce").to_numpy()[has] if "zone" in d.columns else np.full(has.sum(), np.nan)
        inz, outz = cn * ((zone >= 1) & (zone <= 9)), cn * (zone >= 11)
        d.loc[has, "st_cn"] = cn; d.loc[has, "st_cs"] = ps; d.loc[has, "st_ck"] = (ps + (1 - ps) * pc) * cn
        d.loc[has, "st_co"] = outz; d.loc[has, "st_cso"] = ps * outz
        d.loc[has, "st_ci"] = inz; d.loc[has, "st_csi"] = ps * inz
        d.loc[has, "st_cwi"] = ps * o["wl"] * inz; d.loc[has, "st_cw"] = ps * o["wl"] * cn
    pw, pbt, pf, pdm, pwl, pbl = o["w"], o["b"], o["f"], o["d"], o["wl"], o["bl"]
    d.loc[has, "st_n"] = 1.0; d.loc[has, "st_w"] = pw; d.loc[has, "st_g"] = pbt[:, 0]; d.loc[has, "st_p"] = pbt[:, 1]
    d.loc[has, "st_f"] = pf; d.loc[has, "st_d"] = pdm if dm is not None else 0.0
    # the location-aware chance is P(whiff | swing) at that spot — a ball in the dirt reads 80% whether or not anyone swung —
    # so it's kept, with the stuff-only chance, over the pitches actually swung at (bunts out); summed like the rest
    swm = (d["description"][has].isin(SWING) & ~d["description"][has].isin(STUFF_BUNT)).to_numpy().astype(float)
    d.loc[has, "st_nl"] = swm; d.loc[has, "st_wl"] = pwl * swm; d.loc[has, "st_ws"] = pw * swm
    # the foul chance with location is P(foul | contact) at that spot, so, like the whiff one, it's kept over the pitches
    # actually contacted (with the stuff-only chance on the same pitches); Stuff xK% reads it in the app
    conm = swm * (~d["description"][has].isin(WHIFF)).to_numpy().astype(float)
    pfl = o["fl"] if o["fl"] is not None else None; pfw = o["fw"] if o["fw"] is not None else pfl
    if pfl is not None:
        d.loc[has, "st_nf"] = conm; d.loc[has, "st_fl"] = pfl * conm; d.loc[has, "st_fs"] = pf * conm; d.loc[has, "st_fw"] = pfw * conm
    bim = d["bb_type"][has].isin(STUFF_BB.keys()).to_numpy().astype(float)      # and the mix on the balls in play
    d.loc[has, "st_nb"] = bim; d.loc[has, "st_gl"] = pbl[:, 0] * bim; d.loc[has, "st_pl"] = pbl[:, 1] * bim
    d.loc[has, "st_gs"] = pbt[:, 0] * bim; d.loc[has, "st_ps"] = pbt[:, 1] * bim
    # every pitch also carries the league's average chances for its own type, so a pitcher's grades are against pitch type
    # (Sean, 27 Sep 2026: "vs all pitches" gone) — summed like the chances, so any window or split re-derives them
    pts = d["pitch_type"][has]
    # the yardstick: this dataset's own pitches, or (the minors) the reference MLB season's, graded by the same models
    if ref is not None:
        hr, r = score(ref)
        rsw = (ref["description"][hr].isin(SWING) & ~ref["description"][hr].isin(STUFF_BUNT)).to_numpy().astype(float)
        rbi = ref["bb_type"][hr].isin(STUFF_BB.keys()).to_numpy().astype(float)
        rcon = rsw * (~ref["description"][hr].isin(WHIFF)).to_numpy().astype(float)
        rdf = pd.DataFrame({"pitch_type": ref["pitch_type"].to_numpy()[hr], "n": 1.0, "w": r["w"], "g": r["b"][:, 0], "p": r["b"][:, 1], "f": r["f"], "d": r["d"],
                            "nl": rsw, "wl": r["wl"] * rsw, "ws": r["w"] * rsw, "nf": rcon, "fl": (r["fl"] if r["fl"] is not None else r["f"]) * rcon, "fs": r["f"] * rcon,
                            "fw": (r["fw"] if r["fw"] is not None else r["fl"] if r["fl"] is not None else r["f"]) * rcon,
                            "nb": rbi, "gl": r["bl"][:, 0] * rbi, "pl": r["bl"][:, 1] * rbi, "gs": r["b"][:, 0] * rbi, "ps": r["b"][:, 1] * rbi})
        src = ref
    else:
        rdf = pd.DataFrame({"pitch_type": pts.to_numpy(), "n": 1.0, "w": pw, "g": pbt[:, 0], "p": pbt[:, 1], "f": pf, "d": pdm, "nl": swm, "wl": pwl * swm, "ws": pw * swm,
                            "nf": conm, "fl": (pfl if pfl is not None else pf) * conm, "fs": pf * conm, "fw": (pfw if pfw is not None else pf) * conm,
                            "nb": bim, "gl": pbl[:, 0] * bim, "pl": pbl[:, 1] * bim, "gs": pbt[:, 0] * bim, "ps": pbt[:, 1] * bim})
        src = d
    air0 = src["bb_type"].isin(["line_drive", "fly_ball"])
    nsw, nbi = max(1.0, float(rdf.nl.sum())), max(1.0, float(rdf.nb.sum()))
    base = {"w": float(rdf.w.mean()), "g": float(rdf.g.mean()), "p": float(rdf.p.mean()), "f": float(rdf.f.mean()),
            "d": float(np.nanmean(rdf.d)) if dm is not None else None, "wl": float(rdf.wl.sum() / nsw), "ws": float(rdf.ws.sum() / nsw),
            "gl": float(rdf.gl.sum() / nbi), "pl": float(rdf.pl.sum() / nbi), "gs": float(rdf.gs.sum() / nbi), "ps": float(rdf.ps.sum() / nbi),
            "fl": float(rdf.fl.sum() / max(1.0, float(rdf.nf.sum()))) if pfl is not None else None, "fs": float(rdf.fs.sum() / max(1.0, float(rdf.nf.sum()))) if pfl is not None else None,
            "fw": float(rdf.fw.sum() / max(1.0, float(rdf.nf.sum()))) if o["fw"] is not None else None,
            "la": float(src["bb_type"].eq("line_drive").sum() / max(1, air0.sum())), **swing_rates(src)}
    tm = rdf.groupby("pitch_type").agg(n=("w", "size"), w=("w", "mean"), g=("g", "mean"), p=("p", "mean"), f=("f", "mean"), d=("d", "mean"),
                                       nl=("nl", "sum"), wl=("wl", "sum"), ws=("ws", "sum"), nb=("nb", "sum"), gl=("gl", "sum"), pl=("pl", "sum"), gs=("gs", "sum"), ps=("ps", "sum"))
    few = {pt: int(n) for pt, n in tm.n.items() if n < TYPE_MIN and pt in (prior or {})}
    tm = tm[tm.n >= TYPE_MIN]
    for c in ("wl", "ws"): tm[c] = tm[c] / tm.nl.clip(lower=1)           # the type's means over its swings ...
    for c in ("gl", "pl", "gs", "ps"): tm[c] = tm[c] / tm.nb.clip(lower=1)   # ... and over its balls in play
    for pt in few:                                                        # last season's, in stuff_consts' order: [n, xWhiff%, xGB, xPU, xFoul%, xDamage, wl%, ws%, gl, pl, gs, ps]
        x = prior[pt]
        tm.loc[pt, ["w", "g", "p", "f", "d", "wl", "ws", "gl", "pl", "gs", "ps"]] = [x[1] / 100, x[2], x[3], x[4] / 100, x[5], x[6] / 100, x[7] / 100, *x[8:12]]
    for c in ("w", "g", "p", "f", "d"):
        d.loc[has, "st_b" + c] = pts.map(tm[c]).fillna(base[c] if base[c] is not None else 0.0).to_numpy()
    for c in ("wl", "ws"):                                                # on his swung-at pitches only, so the sums line up with st_nl
        d.loc[has, "st_b" + c] = pts.map(tm[c]).fillna(base[c]).to_numpy() * swm
    for c in ("gl", "pl", "gs", "ps"):                                    # and on his balls in play, with st_nb
        d.loc[has, "st_b" + c] = pts.map(tm[c]).fillna(base[c]).to_numpy() * bim
    fr0 = stuff_features(d, park=False)                                   # the arsenal table shows what was measured, park and all
    # The arsenal compares actual and expected on the same swings. The public Whiff% still uses SWING.
    g = d[has].assign(velo=fr0.velo[has], ivb=fr0.ivb[has], hb=fr0.hb[has], spin=fr0.spin[has], wh=swm - conm,
                      swg=swm, gbx=d["bb_type"][has].eq("ground_ball"), pux=d["bb_type"][has].eq("popup"),
                      bipx=d["bb_type"][has].isin(STUFF_BB.keys()),
                      stkx=d["type"][has].isin(["S", "X"]) & (d["st_cn"][has] > 0),        # what happened on the command-graded pitches:
                      oszx=d["description"][has].isin(SWING) & (d["st_co"][has] > 0),       # strikes, and swings at the ones out of the zone
                      fox=d["description"][has].eq("foul") & (d["st_nf"][has] > 0),           # fouls on the contacted pitches the foul models graded
                      csx=d["description"][has].eq("called_strike"))                            # called strikes (6 Oct 2026)
    agg = dict(n=("st_n", "sum"), w=("st_w", "sum"), g=("st_g", "sum"), p=("st_p", "sum"), bw=("st_bw", "sum"), bg=("st_bg", "sum"), bp=("st_bp", "sum"),
               f=("st_f", "sum"), dd=("st_d", "sum"), bf=("st_bf", "sum"), bd=("st_bd", "sum"),
               nl=("st_nl", "sum"), wl=("st_wl", "sum"), ws=("st_ws", "sum"), bwl=("st_bwl", "sum"), bws=("st_bws", "sum"),
               nb=("st_nb", "sum"), gl=("st_gl", "sum"), pl=("st_pl", "sum"), gs=("st_gs", "sum"), ps=("st_ps", "sum"),
               bgl=("st_bgl", "sum"), bpl=("st_bpl", "sum"), bgs=("st_bgs", "sum"), bps=("st_bps", "sum"),
               cn=("st_cn", "sum"), cs=("st_cs", "sum"), ck=("st_ck", "sum"), co=("st_co", "sum"), cso=("st_cso", "sum"),
               ci=("st_ci", "sum"), csi=("st_csi", "sum"), cwi=("st_cwi", "sum"), cw=("st_cw", "sum"), stk=("stkx", "sum"), osz=("oszx", "sum"),
               nf=("st_nf", "sum"), fl=("st_fl", "sum"), fs=("st_fs", "sum"), fw=("st_fw", "sum"), fo=("fox", "sum"), cst=("csx", "sum"))
    res = {"lg": base, "few": {pt: [n, *prior[pt][1:]] for pt, n in few.items()},
           "pt": rdf.groupby("pitch_type")[["n", "w", "g", "p", "f", "d", "nl", "wl", "ws", "nb", "gl", "pl", "gs", "ps"]].sum(),   # the league by pitch type: each pitch is also graded against its own kind
           "p": g.groupby("pitcher").agg(**agg),
           "t": g.groupby(["pitcher", "pitch_type"]).agg(**agg, velo=("velo", "mean"), ivb=("ivb", "mean"), hb=("hb", "mean"),
                                                           spin=("spin", "mean"), sw=("swg", "sum"), wh=("wh", "sum"),
                                                           bip=("bipx", "sum"), gb=("gbx", "sum"), pu=("pux", "sum"))}
    log(f"  stuff: graded {has.sum():,} pitches ({time.time() - t0:.0f}s)")
    return res


def swing_rates(d: pd.DataFrame) -> dict:
    """The league's swing rate per pitch and whiff rate per swing (bunts out): what turns a foul chance into runs."""
    desc = d["description"]; sw = desc.isin(SWING) & ~desc.isin(STUFF_BUNT)
    return {"swr": float(sw.mean()), "whr": float(desc[sw].isin(WHIFF).mean()) if sw.any() else 0.25}


def stuff_consts(pit: pd.DataFrame, bbw: dict, pa9: float) -> dict | None:
    """Stuff+'s league means and ERA weights: per Whiff% point, and per 1.000 of ball-in-play value."""
    if not STUFF:
        return None
    lg = STUFF["lg"]
    vair = lg["la"] * bbw["ld"] + (1 - lg["la"]) * bbw["fb"]
    lgb = lg["g"] * bbw["gb"] + lg["p"] * bbw["pu"] + (1 - lg["g"] - lg["p"]) * vair
    bip_share = float(pit.nBIP.sum() / max(1, pit.BF.sum()))
    out = {"lgW": round(100 * lg["w"], 3), "lgB": round(lgb, 4), "vair": round(vair, 4), "gb": bbw["gb"], "pu": bbw["pu"],
           "kW": round(0.00933 * lgb / WOBA_SCALE * pa9, 4), "kB": round(bip_share / WOBA_SCALE * pa9, 3)}
    # foul (2 Oct 2026): ERA per point of foul chance on contact = contact per pitch x the runs a foul saves x pitches per nine
    p9 = float(pit["Pitches"].sum() / max(1, pit["outs"].sum()) * 27) if "Pitches" in pit.columns and "outs" in pit.columns else 0.0
    if lg.get("f") is not None and p9:
        out.update({"lgF": round(100 * lg["f"], 3), "kF": round(0.01 * lg["swr"] * (1 - lg["whr"]) * STUFF_FOUL_RV * p9, 4)})
    if lg.get("d") is not None:
        out.update({"lgD": round(lg["d"], 4), "dmg": STUFF_DMG})     # damage: blended into a ball in play's value at STUFF_DMG
    if lg.get("fl") is not None:                                      # over contact: the league's foul chance with location, and stuff-only on the same contact
        out.update({"lgFL": round(100 * lg["fl"], 3), "lgFS": round(100 * lg["fs"], 3)})
    if lg.get("fw") is not None:                                      # over contact: the foul chance with location and the batter's swing
        out.update({"lgFW": round(100 * lg["fw"], 3)})
    if lg.get("wl") is not None:                                      # over swings: the league's whiff chance with location, and stuff-only on the same swings
        out.update({"lgWL": round(100 * lg["wl"], 3), "lgWS": round(100 * lg["ws"], 3)})
    if lg.get("gl") is not None:                                      # over balls in play: the GB / PU chances with location, and stuff-only on the same balls
        out.update({"lgGL": round(lg["gl"], 4), "lgPL": round(lg["pl"], 4), "lgGS": round(lg["gs"], 4), "lgPS": round(lg["ps"], 4)})
    # each pitch type's league-average grades, so a pitch can be graded against its own kind (a four-seamer vs four-seamers):
    # [pitches, xWhiff%, xGB, xPU, xFoul%, xDamage, xWhiff% with location over its swings, stuff-only xWhiff% over the same swings,
    #  then over its balls in play: xGB and xPU with location, and stuff-only on the same balls]
    out["types"] = {pt: [int(x.n), round(100 * x.w / x.n, 3), round(x.g / x.n, 4), round(x.p / x.n, 4),
                         round(100 * x.f / x.n, 3), round(x.d / x.n, 4)]
                        + ([round(100 * x.wl / x.nl, 3), round(100 * x.ws / x.nl, 3)] if "nl" in x and x.nl > 0 else [None, None])
                        + ([round(x.gl / x.nb, 4), round(x.pl / x.nb, 4), round(x.gs / x.nb, 4), round(x.ps / x.nb, 4)] if "nb" in x and x.nb > 0 else [None] * 4)
                    for pt, x in STUFF["pt"].iterrows() if x.n >= TYPE_MIN}
    out["types"].update(STUFF.get("few") or {})                       # last season's grades for a type this one has hardly thrown
    return out


def stuff_parts(sc: dict, xw, xg, xp, era, xf=None, xd=None):
    """Whiff+ and Batted-ball+ from rates (xWhiff% per swing, GB / PU shares of contact, foul% of contact, damage = wOBA on
    contact) against the league: a ball in play is valued at the GB / PU / air mix blended with the damage model, and a foul
    chance above the league's saves the runs a foul saves over a ball in play. app.js's stuffParts() is the same."""
    xb, lb = xg * sc["gb"] + xp * sc["pu"] + (1 - xg - xp) * sc["vair"], sc["lgB"]
    if xd is not None and sc.get("lgD") is not None:
        a = sc.get("dmg", STUFF_DMG); xb, lb = (1 - a) * xb + a * xd, (1 - a) * lb + a * sc["lgD"]
    bp = 100 - 100 * sc["kB"] * (xb - lb) / era
    if xf is not None and sc.get("kF"):
        bp += 100 * sc["kF"] * (xf - sc["lgF"]) / era
    return 100 + 100 * sc["kW"] * (xw - sc["lgW"]) / era, bp


def location_delta(x, sc: dict, lg_era: float):
    """What location adds (3 Oct 2026), in Stuff+ points, from a row of summed chances (x: a pitcher's or a pitch type's):
    whiffs — over the pitches swung at, his location-aware whiff edge over his types minus his stuff-only edge on the same
    swings, at kW ERA per whiff point; the mix — over his balls in play, the same for the GB / PU / air value at kB. Returns
    (whiff delta, mix delta) or None; Pitching+'s halves are Whiff+ / Batted-ball+ plus these, Location+ = 100 + both.
    app.js's locDelta() is the same."""
    if not sc or not sc.get("kW") or x is None:
        return None
    g = lambda k: (x[k] if k in x and x[k] is not None and not pd.isna(x[k]) else None)
    nl, nb = g("nl"), g("nb")
    if not nl or g("wl") is None or not g("bwl"):
        return None
    dw = 100 * sc["kW"] * (100 * ((g("wl") - g("bwl")) - (g("ws") - g("bws"))) / nl) / lg_era
    db = 0.0
    if nb and g("gl") is not None and g("bgl"):
        val = lambda gg, pp: (gg * sc["gb"] + pp * sc["pu"] + (nb - gg - pp) * sc["vair"]) / nb
        edge_loc, edge_stuff = val(g("gl"), g("pl")) - val(g("bgl"), g("bpl")), val(g("gs"), g("ps")) - val(g("bgs"), g("bps"))
        db = -100 * sc["kB"] * (edge_loc - edge_stuff) / lg_era
    return dw, db


def pitching_grade(wp, bp, x, sc: dict, lg_era: float):
    """Pitching+ and its halves, Location+ (3 Oct 2026): the Stuff+ halves (wp, bp, against type) plus what location adds."""
    d = location_delta(x, sc, lg_era)
    if d is None or wp is None:
        return None, None, None, None
    wl, bl = wp + d[0], bp + d[1]
    return round(wl, 1), round(bl, 1), round(wl + bl - 100, 1), round(100 + d[0] + d[1], 1)


def pitch_loc_row(x, wp, bp, sc: dict, lg_era: float):
    """The arsenal row's location fields: xWhiff with location (%), Location+, xGB / xPU with location (%), Pitching+ and its
    halves — None under 5 swings / 5 balls in play. (wp, bp: the pitch's stuff grades vs all pitches, like stuff_grade's; the
    site re-bases them against type.)"""
    r1 = lambda v: None if v is None or pd.isna(v) else round(float(v), 1)
    nl, nb = (x["nl"] if "nl" in x else 0), (x["nb"] if "nb" in x else 0)
    xwl = r1(100 * x.wl / nl) if nl >= 5 else None
    xgl, xpl = (r1(100 * x.gl / nb), r1(100 * x.pl / nb)) if nb >= 5 else (None, None)
    pw, pb, pp, loc = pitching_grade(wp, bp, x, sc, lg_era) if nl >= 5 else (None, None, None, None)
    return [xwl, loc, xgl, xpl, pp, pw, pb]


def command_row(x):
    """The arsenal row's command fields (3 Oct 2026): xStrike% and Strike% over the pitches graded for command, xChase% and
    Chase% over the ones out of the zone — None under 5 of either."""
    r1 = lambda v: None if v is None or pd.isna(v) else round(float(v), 1)
    cn, co = (x["cn"] if "cn" in x else 0), (x["co"] if "co" in x else 0)
    return [r1(100 * x.ck / cn) if cn >= 5 else None, r1(100 * x.stk / cn) if cn >= 5 else None,
            r1(100 * x.cso / co) if co >= 5 else None, r1(100 * x.osz / co) if co >= 5 else None]


def stuff_grade(n, w, g, p, sc: dict, lg_era: float, f=None, d=None):
    """Whiff+, Batted-ball+ and Stuff+ (= the two together) from summed per-pitch predictions."""
    if not sc or not n:
        return None, None, None
    wp, bp = stuff_parts(sc, 100 * w / n, g / n, p / n, lg_era, None if f is None else 100 * f / n, None if d is None else d / n)
    return round(wp, 1), round(bp, 1), round(wp + bp - 100, 1)


def stuff_grade_type(n, w, g, p, bw, bg, bp, sc: dict, lg_era: float, f=None, d=None, bf=None, bd=None):
    """Whiff+, Batted-ball+ and Stuff+ against pitch type: the same weights, but his baseline is the league's average for
    the pitches he throws, in his mix (= the usage-weighted mean of his pitches' grades against their own types)."""
    if not sc or not n:
        return None, None, None
    r = lambda v: None if v is None else v / n
    wp, bp_ = stuff_parts(sc, 100 * w / n, g / n, p / n, lg_era, None if f is None else 100 * f / n, r(d))
    wb, bb = stuff_parts(sc, 100 * bw / n, bg / n, bp / n, lg_era, None if bf is None else 100 * bf / n, r(bd))
    wp, bp_ = wp - wb + 100, bp_ - bb + 100
    return round(wp, 1), round(bp_, 1), round(wp + bp_ - 100, 1)


def pitch_flags(d: pd.DataFrame, parks: bool = True) -> pd.DataFrame:
    """parks: the home clubs are the majors' thirty. Not in the minors, where a code can be another club's: Triple-A's COL is Columbus, and until 25 Dec 2026 its hitters had
    Coors Field's effect taken off their BABIP and put into their xwOBA"""
    global STUFF
    STUFF = None                                           # add_stuff() sets it again for a dataset that gets Stuff grades
    d = d.copy()
    z = pd.to_numeric(d["zone"], errors="coerce")
    d["in_zone"], d["out_zone"] = z.le(9), z.ge(11)
    d["swing"] = d["description"].isin(SWING)
    d["whiff"] = d["description"].isin(WHIFF)
    d["contact"] = d["swing"] & ~d["whiff"]
    d["z_swing"], d["o_swing"] = d["in_zone"] & d["swing"], d["out_zone"] & d["swing"]
    d["z_contact"], d["o_contact"] = d["in_zone"] & d["contact"], d["out_zone"] & d["contact"]
    d["strike"] = d["type"].isin(["S", "X"])
    # count-state rates (Sean, 3 Oct 2026, for uK% / uBB%: "as accurate as humanly and AIly possible"): the first pitch of a plate
    # appearance and whether it was a strike, pitches at three balls and the strikes among them, pitches with two strikes and the swings,
    # whiffs and in-zone pitches among them — pitch-level process, like Strike%, never the plate appearance's result. Held out 2021-26
    # they take a starter's uK% error from 1.37 to 1.12 points and uBB% from 0.91 to 0.54 (relievers 2.13 → 1.75, 1.37 → 0.93)
    b_ = pd.to_numeric(d["balls"], errors="coerce") if "balls" in d.columns else pd.Series(np.nan, index=d.index)
    s_ = pd.to_numeric(d["strikes"], errors="coerce") if "strikes" in d.columns else pd.Series(np.nan, index=d.index)
    d["fp"] = b_.eq(0) & s_.eq(0); d["fps"] = d["fp"] & d["strike"]
    d["b3"] = b_.eq(3); d["b3s"] = d["b3"] & d["strike"]
    d["s2"] = s_.eq(2); d["s2sw"] = d["s2"] & d["swing"]; d["s2wh"] = d["s2"] & d["whiff"]; d["s2z"] = d["s2"] & d["in_zone"]
    bbe = (d["type"] == "X") & d["launch_speed"].notna() & d["launch_angle"].notna()
    d["bbe"] = bbe
    d["bip"] = d["type"] == "X"
    d["barrel"] = bbe & d["launch_speed_angle"].eq(6)
    d["gb"] = d["bip"] & d["bb_type"].eq("ground_ball")
    spray = np.degrees(np.arctan2(d["hc_x"] - 125.42, 198.27 - d["hc_y"]))
    pull_angle = np.where(d["stand"].eq("R"), -spray, spray)
    # batted-ball type and direction come from the stringer (every ball in play with a type), so they exist even
    # where nothing is tracked; exit-velocity flags stay on tracked BBE
    bbt = d["bip"] & d["bb_type"].notna() & d["bb_type"].ne("")
    d["bbt"] = bbt
    d["airall"] = bbt & d["bb_type"].isin(AIR_TYPES)          # fly ball, line drive or popup (Savant's "air")
    d["pullair"] = d["airall"] & (pull_angle > PULL_LINE)
    d["air"] = bbt & d["bb_type"].isin(["fly_ball", "line_drive"])   # Air% on the card excludes popups
    d["pull"] = bbt & (pull_angle > PULL_LINE)
    d["oppo"] = bbt & (pull_angle < -PULL_LINE)                # the other way: spray angle beyond the line to the opposite field
    d["ld"] = bbt & d["bb_type"].eq("line_drive")
    d["gbh"] = bbt & d["bb_type"].eq("ground_ball")
    d["puh"] = bbt & d["bb_type"].eq("popup")
    d["fbh"] = bbt & d["bb_type"].eq("fly_ball")
    # Mix wOBA (Sean, 26 Sep 2026): each typed ball in play (bunts out) worth the dataset's average wOBA for its bucket — ground
    # ball, popup, and line drives and fly balls each split pulled / straightaway / the other way — so a hitter's mix is
    # priced by what the league does on it, not by how hard he hit it. Direction matters most in the air, which is the
    # whole point: a pulled fly ball is worth far more than one the other way. No direction on a ball → its type's value.
    dirn = np.where(pull_angle > PULL_LINE, "p", np.where(pull_angle < -PULL_LINE, "o", np.where(np.isnan(pull_angle), "x", "c")))
    bt = d["bb_type"].fillna("")
    kind = np.select([bt.eq("ground_ball"), bt.eq("popup"), bt.eq("line_drive"), bt.eq("fly_ball")], ["gb", "pu", "ld", "fb"], "")
    # Ground balls stay one bucket (Sean, 26 Sep 2026): split by direction they moved Mix wOBA very little (r 0.976 with
    # the lumped version, no better against wOBAcon) and mostly measured the side he bats from — an oppo grounder is .427
    # for a lefty, .283 for a righty — and his speed, not his batted-ball mix
    d["mixb"] = np.where(np.isin(kind, ["ld", "fb"]), np.char.add(np.char.add(kind.astype(str), "_"), dirn.astype(str)), kind)
    ev_ = d["events"].fillna("")
    bunt_ = d["des"].astype(str).str.contains("bunt", case=False) | ev_.str.contains("bunt")
    fin = d["bbt"] & ev_.ne("") & ~ev_.isin(EXCLUDE) & d["mixb"].ne("") & ~bunt_   # the PA-ending ball in play, no bunts
    wv = pd.to_numeric(d["woba_value"], errors="coerce").fillna(0.0).where(~ev_.isin(ZERO_NUM), 0.0)
    val = wv[fin].groupby(d["mixb"][fin]).mean()
    for t in ("ld", "fb"):                                        # an air ball with no direction: its type's average
        typ = fin & pd.Series(kind == t, index=d.index)
        if typ.any():
            val[f"{t}_x"] = float(wv[typ].mean())
    per = float(wv[fin].mean()) if fin.any() else 0.0
    pa_ = ev_.ne("") & ~ev_.isin(EXCLUDE)
    wden_ = pd.to_numeric(d["woba_denom"], errors="coerce").fillna(0.0).where(~ev_.isin(ZERO_NUM), 1.0).where(pa_, 0.0)
    wnum_ = pd.to_numeric(d["woba_value"], errors="coerce").fillna(0.0).where(~ev_.isin(ZERO_NUM), 0.0).where(pa_, 0.0)
    den = float(wden_.sum())
    global MIX
    MIX = {"lg": round(per, 4), "f": round(float(fin.sum()) / den, 4) if den else 0.0,
           "w": round(float(wnum_.sum()) / den, 4) if den else 0.0,
           "v": {k: round(float(v), 4) for k, v in val.items()}}
    # Mix xBABIP (Sean, 16 Oct 2026: "how optimal their batted ball distribution is for maximizing babip"): each bucket's BABIP — non-HR hits over
    # non-HR balls in play — and its home-run share, so a hitter's mix can be priced for hits in play the way Mix wOBA prices it for wOBA
    hr_ = ev_.eq("home_run"); hit_ = ev_.isin(["single", "double", "triple"])
    bab, hsh = {}, {}
    for b, idx in d[fin].groupby(d["mixb"][fin]).groups.items():
        n_ = len(idx); nh = int(hr_[idx].sum())
        bab[b] = round(float(hit_[idx].sum()) / (n_ - nh), 4) if n_ > nh else None; hsh[b] = round(nh / n_, 4)
    for t in ("ld", "fb"):
        typ = fin & pd.Series(kind == t, index=d.index)
        if typ.any():
            n_ = int(typ.sum()); nh = int(hr_[typ].sum()); bab[f"{t}_x"] = round(float(hit_[typ].sum()) / max(n_ - nh, 1), 4); hsh[f"{t}_x"] = round(nh / n_, 4)
    MIX["bab"] = bab; MIX["h"] = hsh
    MIX["lgbab"] = round(float(hit_[fin].sum()) / max(int(fin.sum()) - int(hr_[fin].sum()), 1), 4) if fin.any() else None
    # Mix xISO (Sean, 26 Dec 2026: "maybe we don't do mix xwoba anymore, let's do a mix xISO instead"): xb, the extra bases a ball of each kind brings (total bases
    # less the hit), and isoK, which puts a hitter's average ball on ISO's own scale: the league's ISO over what its average ball is priced at (about .75, its balls in
    # play an at-bat), so the league's hitters together have the league's ISO. An air ball with no direction is its type's average here too: the 54 of 2026 were nearly
    # all home runs. air = every liner and fly, for a pitcher, whose mix has no direction. mixv / mixsum and the hitters' mixw stay in the files for the October copy at
    # /xyz/, which still shows Mix wOBA
    xb_ = ev_.map({"double": 1.0, "triple": 2.0, "home_run": 3.0}).fillna(0.0); nab = int((ev_.ne("") & ~ev_.isin(NON_AB)).sum())
    ext = {b: float(v) for b, v in xb_[fin].groupby(d["mixb"][fin]).mean().items()}
    for t, ks in (("ld_x", ["ld"]), ("fb_x", ["fb"]), ("air", ["ld", "fb"])):
        typ = fin & pd.Series(np.isin(kind, ks), index=d.index)
        if typ.any():
            ext[t] = float(xb_[typ].mean())
    ball = float(d["mixb"][fin].map(ext).mean()) if fin.any() else 0.0
    MIX["xb"] = {b: round(v, 4) for b, v in ext.items()}
    MIX["iso"] = round(float(xb_.sum()) / nab, 4) if nab else None
    MIX["isoK"] = round(float(xb_.sum()) / nab / ball, 4) if nab and ball else None
    d["mixn"] = fin.astype(int)
    gbk = fin & pd.Series(kind == "gb", index=d.index)              # the mix's grounders by direction (pulled / straightaway / the other way), for the
    for t, c in (("gbp", "p"), ("gbc", "c"), ("gbo", "o")):           # Batted Ball Quality tab's grounder Oppo% (10 Oct 2026); no direction → none of the three
        d[t] = (gbk & pd.Series(dirn == c, index=d.index)).astype(int)
    xs = d["mixb"].str.endswith("_x")
    for col, b in MIX_COLS.items():                               # each bucket's balls, for the Mix tab's shares
        hit = xs if b == "x" else d["mixb"].eq(b)
        d[col] = (fin & hit).astype(int)
    d["mixv"] = d["mixb"].map(MIX["v"]).where(fin, 0.0).fillna(0.0)
    if (fin & xs).any():                                          # the no-direction row: what those balls are priced at
        MIX["v"]["x"] = round(float(d["mixv"][fin & xs].mean()), 4)
        nx = int((fin & xs).sum()); nhx = int(hr_[fin & xs].sum())
        MIX["bab"]["x"] = round(float(hit_[fin & xs].sum()) / max(nx - nhx, 1), 4); MIX["h"]["x"] = round(nhx / nx, 4)
        MIX["xb"]["x"] = round(float(d["mixb"][fin & xs].map(ext).mean()), 4)
    bunt = d["des"].astype(str).str.contains("bunt", case=False) | d["events"].astype(str).str.contains("bunt")
    d["bunt"] = bunt
    d["evb"] = bbe & ~bunt                                  # EV-eligible: tracked and not a bunt (Savant's Avg EV skips bunts)
    d["ev"] = d["launch_speed"].where(d["evb"], 0.0)
    # each ball's Mix bucket as an index into MIX_COLS (an air ball with no direction is "x"; -1 when it isn't in the mix): ctx.mixev's EV by
    # bucket (8 Oct 2026; the day rows carried the buckets as evbk until 20 Oct 2026, unread since the Mix tab went back to its bars)
    mi = {b: i for i, b in enumerate(MIX_COLS.values())}
    mb = d["mixb"].astype(str); mb = mb.where(~mb.str.endswith("_x"), "x")
    d["mixc"] = np.where(d["mixn"].astype(bool), mb.map(mi).fillna(-1), -1).astype(int)
    for t, bbt in (("fb", "fly_ball"), ("ld", "line_drive"), ("gb", "ground_ball")):   # EV by batted-ball type (Sean, 7 Oct 2026): the same EV-eligible balls, split by the stringer's type
        k = d["evb"] & d["bb_type"].eq(bbt)
        d["ev" + t + "n"] = k.astype(int); d["ev" + t + "s"] = d["launch_speed"].where(k, 0.0)
        d["br" + t] = (k & d["barrel"]).astype(int)   # barrels by type over the same balls (Sean, 8 Oct 2026: barrel rate by FB / LD / GB on the Mix tab)
    d["hand"] = d["p_throws"].eq("R").astype(int)          # hitter split: pitcher hand
    d["bhand"] = d["stand"].eq("R").astype(int)            # pitcher split: batter side
    d["bhome"] = d["inning_topbot"].eq("Bot").astype(int)  # batter is the home team
    d["phome"] = 1 - d["bhome"]
    # the park: the home team's index in PARK_CODES (-1 in the minors, for a code that isn't one of the thirty, or in a frame without home_team)
    d["pk"] = d["home_team"].astype(str).replace(PARK_ALIAS).map({c: i for i, c in enumerate(PARK_CODES)}).fillna(-1).astype(int) if parks and "home_team" in d.columns else -1
    d = park_cells(d, SEASON)                                     # each ball's park effect on HR, hits and bases, from the table's cells (15 Oct 2026)
    d["cs"] = d["description"].eq("called_strike")
    d["fbt"] = d["bip"] & d["bb_type"].eq("fly_ball")
    d["pu"] = d["bip"] & d["bb_type"].eq("popup")
    rs = pd.to_numeric(d["release_speed"], errors="coerce").astype("float64")
    d["fbn"] = d["pitch_type"].isin(FASTBALLS) & rs.notna()
    d["fbv"] = rs.where(d["fbn"], 0.0).fillna(0.0)
    # vs pitch type (28 Oct 2026): the group of every pitch (a fastball with no velocity is in none), and the pitch-level flags per group
    pt_ = d["pitch_type"].astype(str) if "pitch_type" in d.columns else pd.Series("", index=d.index)
    fast_ = pt_.isin(VS_FAST)
    d["vg"] = np.select([fast_ & rs.ge(95), fast_ & rs.lt(95), pt_.isin(VS_BREAK), pt_.isin(VS_OFF)], VS_GROUPS, "")
    for gk in VS_GROUPS:
        on_ = d["vg"] == gk
        d[gk + "pit"] = on_.astype(int); d[gk + "sw"] = (on_ & d["swing"]).astype(int); d[gk + "whf"] = (on_ & d["whiff"]).astype(int)
    ext = pd.to_numeric(d["release_extension"], errors="coerce").astype("float64")
    d["extn"] = ext.notna()
    d["exts"] = ext.fillna(0.0)
    d["hardhit"] = bbe & d["launch_speed"].ge(95)
    la = d["launch_angle"]
    d["sweetspot"] = np.where(bbe & la.between(9, 31), 1.0, np.where(bbe & (la.eq(8) | la.eq(32)), 0.5, 0.0))   # 8–32° on the unrounded angle: the rounded edges count half
    # competitive swings: Savant averages bat speed over roughly the hardest 90% of a hitter's swings
    bs = pd.to_numeric(d["bat_speed"], errors="coerce").astype("float64").where(d["swing"])
    thr = bs.groupby(d["batter"]).transform(lambda x: x.quantile(0.10)).astype("float64")
    d["comp"] = bs.notna() & thr.notna() & (bs.fillna(-1) >= thr.fillna(1e9))
    d["bs"] = bs.where(d["comp"], 0.0).fillna(0.0)
    return d


def pa_outcomes(d: pd.DataFrame, key: str) -> pd.DataFrame:
    """True PA count + wOBA/OPS/K%/BB% from PA-ending rows, with corrected wOBA bookkeeping."""
    p = d[d["events"].notna() & (d["events"] != "")].copy()
    num = pd.to_numeric(p["woba_value"], errors="coerce").fillna(0.0)
    den = pd.to_numeric(p["woba_denom"], errors="coerce").fillna(0.0)
    ev = p["events"]
    num = num.where(~ev.isin(ZERO_NUM), 0.0); den = den.where(~ev.isin(ZERO_NUM), 1.0)
    num = num.where(~ev.isin(EXCLUDE), 0.0);  den = den.where(~ev.isin(EXCLUDE), 0.0)
    p["wnum"], p["wden"] = num, den
    p["is_bb"] = ev.isin(["walk", "intent_walk"])
    p["is_k"] = ev.isin(["strikeout", "strikeout_double_play"])
    p["is_hbp"] = ev.eq("hit_by_pitch")
    p["is_ibb"] = ev.eq("intent_walk")
    p["is_sf"] = ev.isin(["sac_fly", "sac_fly_double_play"])
    p["tb"] = ev.map(HITS).fillna(0.0)
    p["is_hit"] = ev.isin(HITS)
    p["pa"] = ~ev.isin(["truncated_pa", "catcher_interf"]) | ev.eq("catcher_interf")
    p["is_ab"] = ~ev.isin(NON_AB)
    g = p.groupby(key)
    o = g.agg(PA=("pa", "sum"), wnum=("wnum", "sum"), wden=("wden", "sum"),
              BB=("is_bb", "sum"), K=("is_k", "sum"), HBP=("is_hbp", "sum"), IBB=("is_ibb", "sum"),
              SF=("is_sf", "sum"), TB=("tb", "sum"), H=("is_hit", "sum"), AB=("is_ab", "sum"))
    o["wOBA"] = o.wnum / o.wden.replace(0, np.nan)
    # at-bats counted as the day rows count them (NON_AB). PA less walks, HBP and sacrifice flies had left sacrifice bunts and catcher's interference in, so AVG, SLG and ISO ran low for
    # anyone who bunts: Nicky Lopez .257 for a real .270 in 2026, a third of the regulars a point or more (26 Dec 2026)
    o["OBP"] = (o.H + o.BB + o.HBP) / (o.AB + o.BB + o.HBP + o.SF).replace(0, np.nan)
    o["SLG"] = o.TB / o.AB.replace(0, np.nan)
    o["OPS"] = o.OBP + o.SLG
    o["K_pct"] = 100 * o.K / o.PA.replace(0, np.nan)
    o["BB_pct"] = 100 * o.BB / o.PA.replace(0, np.nan)
    return o


def hitter_metrics(d: pd.DataFrame) -> pd.DataFrame:
    g = d.groupby("batter")
    f = g.agg(Pitches=("swing", "size"), Swings=("swing", "sum"), Whiffs=("whiff", "sum"),
              ZonePit=("in_zone", "sum"), OutPit=("out_zone", "sum"),
              ZSw=("z_swing", "sum"), OSw=("o_swing", "sum"),
              ZCon=("z_contact", "sum"), OCon=("o_contact", "sum"),
              BBE=("bbe", "sum"), BBT=("bbt", "sum"), BIP=("bip", "sum"), EVn=("evb", "sum"), Barrels=("barrel", "sum"))
    bb = d[d["evb"]].groupby("batter")["launch_speed"]
    f["avg_EV"] = bb.mean()
    f["EV90"] = bb.quantile(0.9)
    f["maxEV"] = bb.max()
    f["HH"] = g["hardhit"].sum(); f["SS"] = g["sweetspot"].sum(); f["Strikes"] = g["strike"].sum()
    f["BSn"] = g["comp"].sum(); f["BSsum"] = g["bs"].sum()
    for col in MIX_COLS:
        f[col] = g[col].sum() if col in d.columns else 0
    f["MixSum"] = g["mixv"].sum() if "mixv" in d.columns else 0.0; f["MixN"] = g["mixn"].sum() if "mixn" in d.columns else 0
    f["Pulln"] = g["pull"].sum(); f["LDn"] = g["ld"].sum(); f["GBh"] = g["gbh"].sum(); f["PUh"] = g["puh"].sum(); f["Oppn"] = g["oppo"].sum()
    r = pd.DataFrame(index=f.index)
    r["avg_EV"] = f.avg_EV
    r["EV90"] = f.EV90
    r["maxEV"] = f.maxEV
    for t in ("fb", "ld", "gb"):   # EV on fly balls / line drives / grounders (7 Oct 2026); NaN on a frame without the flags
        r["EV_" + t.upper()] = (g["ev" + t + "s"].sum() / g["ev" + t + "n"].sum().replace(0, np.nan)) if ("ev" + t + "s") in d.columns else np.nan
        r["BRL_" + t.upper()] = (100 * g["br" + t].sum() / g["ev" + t + "n"].sum().replace(0, np.nan)) if ("br" + t) in d.columns else np.nan
    e = d[d["evb"] & d["mixc"].ge(0)] if "mixc" in d.columns else None   # EV by Mix bucket (8 Oct 2026): the tracked balls in each and their EV sum, for ctx.mixev
    for i in range(len(MIX_COLS)):
        k = e[e["mixc"].eq(i)].groupby("batter")["launch_speed"] if e is not None else None
        r[f"MXS{i}"] = k.sum().reindex(r.index).fillna(0.0) if k is not None else 0.0
        r[f"MXN{i}"] = k.count().reindex(r.index).fillna(0).astype(int) if k is not None else 0
    r["HardHit_pct"] = 100 * f.HH / f.BIP.replace(0, np.nan)       # per ball in play, like Savant's leaderboard
    r["SweetSpot_pct"] = 100 * f.SS / f.BIP.replace(0, np.nan)
    r["Strike_pct"] = 100 * f.Strikes / f.Pitches.replace(0, np.nan)
    r["Swing_pct"] = 100 * f.Swings / f.Pitches.replace(0, np.nan)
    r["BatSpeed"] = f.BSsum / f.BSn.replace(0, np.nan)
    r["Air_pct"] = 100 * g["air"].sum() / f.BBT.replace(0, np.nan)
    r["PullAir_own"] = 100 * g["pullair"].sum() / g["airall"].sum().replace(0, np.nan)   # our own Pull Air%, used where Savant's leaderboard has no line
    r["FB_pct"] = 100 * g["fbh"].sum() / f.BBT.replace(0, np.nan)
    r["Pull_pct"] = 100 * f.Pulln / f.BBT.replace(0, np.nan)
    r["Oppo_pct"] = 100 * f.Oppn / f.BBT.replace(0, np.nan)
    r["Cent_pct"] = 100 - r["Pull_pct"] - r["Oppo_pct"]
    r["NonPull_pct"] = 100 - r["Pull_pct"]
    r["LD_pct"] = 100 * f.LDn / f.BBT.replace(0, np.nan)
    r["GB_pct"] = 100 * f.GBh / f.BBT.replace(0, np.nan)
    r["PU_pct"] = 100 * f.PUh / f.BBT.replace(0, np.nan)
    r["Barrel_pct"] = 100 * f.Barrels / f.BIP.replace(0, np.nan)
    r["ZSwing_pct"] = 100 * f.ZSw / f.ZonePit.replace(0, np.nan)
    r["OSwing_pct"] = 100 * f.OSw / f.OutPit.replace(0, np.nan)
    r["ZoneSeen_pct"] = 100 * f.ZonePit / (f.ZonePit + f.OutPit).replace(0, np.nan)   # the share of his pitches in the zone: the talent xwOBA's xBB% (11 Oct 2026)
    r["ZContact_pct"] = 100 * f.ZCon / f.ZSw.replace(0, np.nan)
    r["OContact_pct"] = 100 * f.OCon / f.OSw.replace(0, np.nan)
    r["Whiff_pct"] = 100 * f.Whiffs / f.Swings.replace(0, np.nan)
    r["FoulCon_pct"] = 100 * (f.Swings - f.Whiffs - f.BIP) / (f.Swings - f.Whiffs).replace(0, np.nan)   # fouls over his contact: xBB% (12 Oct 2026)
    r["MixSum"], r["MixN"] = f.MixSum, f.MixN
    for col in MIX_COLS:
        r[col] = f[col]
    r["BBE"] = f.BIP                                                 # batted-ball events as Savant counts them: every ball in play
    r["BBT"] = f.BBT
    r["bats"] = g["stand"].agg(lambda s: "S" if s.nunique() > 1 else s.iloc[0])
    o = pa_outcomes(d, "batter")
    return r.join(o[["PA", "AB", "H", "TB", "HBP", "IBB", "wOBA", "OPS", "K_pct", "BB_pct"]], how="inner")


def pitcher_metrics(d: pd.DataFrame) -> pd.DataFrame:
    # Foul% (Sean, 4 Oct 2026, hunting what K% − xK% was: "there has to be something that can explain this"): the strikes that are neither
    # called, swung through nor put in play — fouls, per pitch. It is what the K% fit on every other rate was missing: held out season by
    # season the error on 300+ BF pitchers goes 1.42 → 0.63 points, and Skenes / Webb / Phillips / Wandy Peralta's "unexplained" K% is
    # gone (foul 21% vs 14-15%). Contact that goes foul keeps the strikeout alive; a ball in play ends the plate appearance. Year to year
    # r .56, like Strike%. app.js re-derives it in a window from the day rows (strk − cs − whf − bip over pit)
    d = d.assign(foul=d["strike"] & ~d["whiff"] & ~d["bip"] & ~d["cs"])
    g = d.groupby("pitcher")
    f = g.agg(Pitches=("swing", "size"), Swings=("swing", "sum"), Whiffs=("whiff", "sum"), Foul=("foul", "sum"),
              Strikes=("strike", "sum"), BIP=("bip", "sum"), GB=("gb", "sum"),
              G=("game_pk", "nunique"), CS=("cs", "sum"), ZonePit=("in_zone", "sum"), OutPit=("out_zone", "sum"),
              ZSw=("z_swing", "sum"), OSw=("o_swing", "sum"), ZCon=("z_contact", "sum"), FBt=("fbt", "sum"),
              PU=("pu", "sum"), BBE=("bbe", "sum"), EVn=("evb", "sum"), Barrels=("barrel", "sum"), HH=("hardhit", "sum"),
              EVsum=("ev", "sum"), FBn=("fbn", "sum"), FBv=("fbv", "sum"), Extn=("extn", "sum"), Exts=("exts", "sum"),
              FP=("fp", "sum"), FPS=("fps", "sum"), B3=("b3", "sum"), B3S=("b3s", "sum"), S2=("s2", "sum"), S2Sw=("s2sw", "sum"), S2Wh=("s2wh", "sum"), S2Z=("s2z", "sum"),
              **{k: (c, "sum") for k, c in [("EVFBs", "evfbs"), ("EVFBn", "evfbn"), ("EVLDs", "evlds"), ("EVLDn", "evldn"), ("EVGBs", "evgbs"), ("EVGBn", "evgbn")] if c in d.columns})
    # starter = pitcher on the first plate appearance of a half-inning 1 for his team
    first = d.sort_values("at_bat_number").groupby(["game_pk", "inning_topbot"]).head(1)
    f["GS"] = first.groupby("pitcher")["game_pk"].nunique()
    f["GS"] = f["GS"].fillna(0).astype(int)
    r = pd.DataFrame(index=f.index)
    r["Whiff_pct"] = 100 * f.Whiffs / f.Swings.replace(0, np.nan)
    r["SwStr_pct"] = 100 * f.Whiffs / f.Pitches.replace(0, np.nan)
    r["Strike_pct"] = 100 * f.Strikes / f.Pitches.replace(0, np.nan)
    r["GB_pct"] = 100 * f.GB / f.BIP.replace(0, np.nan)
    r["PU_pct"] = 100 * f.PU / f.BIP.replace(0, np.nan)             # popups per ball in play
    r["CSW_pct"] = 100 * (f.CS + f.Whiffs) / f.Pitches.replace(0, np.nan)
    r["Foul_pct"] = 100 * f.Foul / f.Pitches.replace(0, np.nan)
    r["CStr_pct"] = 100 * f.CS / f.Pitches.replace(0, np.nan)        # called strikes per pitch
    r["Zone_pct"] = 100 * f.ZonePit / f.Pitches.replace(0, np.nan)
    r["OSwing_pct"] = 100 * f.OSw / f.OutPit.replace(0, np.nan)
    r["Swing_pct"] = 100 * f.Swings / f.Pitches.replace(0, np.nan)
    r["ZContact_pct"] = 100 * f.ZCon / f.ZSw.replace(0, np.nan)
    r["FBvelo"] = f.FBv / f.FBn.replace(0, np.nan)
    r["Ext"] = f.Exts / f.Extn.replace(0, np.nan)
    r["avg_EV"] = f.EVsum / f.EVn.replace(0, np.nan)                 # bunts excluded, like Savant
    for t in ("fb", "ld", "gb"):                                      # EV allowed by batted-ball type (7 Oct 2026); nan on a frame without the flags
        k = "EV" + t.upper()
        r["EV_" + t.upper()] = (f[k + "s"] / f[k + "n"].replace(0, np.nan)) if (k + "s") in f.columns else np.nan
    r["HardHit_pct"] = 100 * f.HH / f.BIP.replace(0, np.nan)         # per ball in play
    r["Barrel_pct"] = 100 * f.Barrels / f.BIP.replace(0, np.nan)
    r["FStrk_pct"] = 100 * f.FPS / f.FP.replace(0, np.nan)          # the count-state rates (pitch_flags): first-pitch strike%,
    r["B3Strk_pct"] = 100 * f.B3S / f.B3.replace(0, np.nan)         # strike% at three balls, and with two strikes the whiff% per swing,
    r["S2Whf_pct"] = 100 * f.S2Wh / f.S2Sw.replace(0, np.nan)       # swing% and zone%
    r["S2Sw_pct"] = 100 * f.S2Sw / f.S2.replace(0, np.nan)
    r["S2Zone_pct"] = 100 * f.S2Z / f.S2.replace(0, np.nan)
    r["GBn"], r["FBn_bb"], r["PUn"] = f.GB, f.FBt, f.PU
    r["Pitches"], r["G"], r["GS"] = f.Pitches, f.G, f.GS
    for k in ("Strikes", "ZCon", "ZSw", "EVFBs", "EVFBn", "EVLDs", "EVLDn", "EVGBs", "EVGBn"):   # the counts in ctx.ne (25 Dec 2026); 0 on a frame without them
        r[k] = f[k] if k in f.columns else 0
    r["throws"] = g["p_throws"].agg(lambda s: s.mode().iloc[0])
    o = pa_outcomes(d, "pitcher")
    o = o.rename(columns={"PA": "BF"})
    pa = pa_rows(d)
    pr = pa.groupby("pitcher").agg(HR=("is_hr", "sum"), HBP=("is_hbp", "sum"), Kn=("is_k", "sum"),
                                   BBn=("is_bb", "sum"), outs=("outs", "sum"),
                                   wnum=("wnum", "sum"), wden=("wden", "sum"), nBIP=("t_bip", "sum"), wBIP=("w_bip", "sum"), wK=("w_k", "sum"),
                                   nGB=("t_gb", "sum"), wGB=("w_gb", "sum"), nLD=("t_ld", "sum"), wLD=("w_ld", "sum"),
                                   nFB=("t_fb", "sum"), wFB=("w_fb", "sum"), nPU=("t_pu", "sum"), wPU=("w_pu", "sum"),
                                   nUBB=("t_ubb", "sum"), wUBB=("w_ubb", "sum"), wHBP=("w_hbp", "sum"))
    first = d.sort_values("at_bat_number").groupby(["game_pk", "inning_topbot"]).head(1)
    started = set(zip(first["pitcher"], first["game_pk"]))
    as_starter = pd.Series([(pt, gp) in started for pt, gp in zip(pa["pitcher"], pa["game_pk"])], index=pa.index)
    pr["outsS"] = pa[as_starter].groupby("pitcher")["outs"].sum()
    pr["outsR"] = pa[~as_starter].groupby("pitcher")["outs"].sum()
    pr = pr.fillna({"outsS": 0, "outsR": 0})
    return r.join(o[["BF", "wOBA", "K_pct", "BB_pct"]], how="inner").join(pr, how="left")


_SPRINT = None
def sprint_speeds() -> dict:
    """Savant's sprint speed for everyone with 5+ competitive runs. While the season is on, a man without them yet has last year's (r .91 from one year to the
    next): nobody has five in the first week, and with none the models and his xBABIP took every hitter for an average runner (22 Dec 2026)."""
    global _SPRINT
    if _SPRINT is None:
        def one(y):
            t = pb.statcast_sprint_speed(y, min_opp=5)
            return {int(k): float(v) for k, v in zip(t["player_id"], pd.to_numeric(t["sprint_speed"], errors="coerce")) if pd.notna(v)}
        _SPRINT = one(SEASON); own = len(_SPRINT)
        if str(dt.date.today()) <= seasons.dates(SEASON)["end"]:
            try:
                _SPRINT = {**one(SEASON - 1), **_SPRINT}
            except Exception as e:                          # noqa: BLE001 — without it they're blank, as before
                log(f"  last year's sprint speeds unavailable: {e}")
        log(f"  sprint speed: {own} players" + (f", {len(_SPRINT) - own} more on last year's" if len(_SPRINT) > own else ""))
    return _SPRINT


def baserunning(pid: int, info: dict) -> dict:
    """The card's Base Running section (Sean, 30 Sep 2026): Savant's sprint speed (ft/s, its competitive runs) and the
    official steals — SB, attempts (SB + CS) and success rate (none without an attempt). Full season only."""
    try:
        spd = sprint_speeds().get(pid)
    except Exception as e:                                   # a Savant hiccup costs the sprint row, not the build
        log("  sprint speed unavailable:", e); spd = None
    sb, cs = info.get("sb"), info.get("cs")
    att = (sb or 0) + (cs or 0) if sb is not None or cs is not None else None
    return {"spd": round(float(spd), 1) if spd is not None and pd.notna(spd) else None,
            "sb": sb, "sba": att, "sbp": round(100 * sb / att, 1) if att else None}


def dir_features(p: pd.DataFrame) -> pd.DataFrame:
    """What all three directional models read: Savant's inputs plus where the ball went."""
    spray = np.degrees(np.arctan2(p["hc_x"] - 125.42, 198.27 - p["hc_y"]))
    return pd.DataFrame({
        "launch_speed": p["launch_speed"].astype("float64"), "launch_angle": p["launch_angle"].astype("float64"),
        "sprint_speed": p["batter"].map(sprint_speeds()).astype("float64"),
        "pull_angle": np.where(p["stand"].eq("R"), -spray, spray), "spray_angle": spray,
        "stand_R": p["stand"].eq("R").astype(float),
    }, index=p.index)


def directional_bs(p: pd.DataFrame, tracked: pd.Series, bip: pd.Series) -> tuple:
    """Per-PA dxBA and dxSLG contributions, the directional answer to Savant's xBA and xSLG: the models'
    expected hit and total bases on a tracked ball in play, the real result on an untracked one, nothing
    for a strikeout (which is already an out in the AB denominator). Era-neutral predictions are rescaled
    to this season's own league rate on contact, the way dxwOBA is."""
    ab = p["ab"].astype(float)
    hit = np.where(bip, p["is_hit"].astype(float), 0.0)
    tbs = np.where(bip, p["tb"].astype(float), 0.0)
    sel = tracked & p["ab"]
    if not sel.any() or not BA_MODEL.exists():
        log("  directional xBA / xSLG: not scored")
        return pd.Series(hit, index=p.index), pd.Series(tbs, index=p.index)
    X = dir_features(p)[DIR_FEATS]
    out_b, out_s = hit.copy(), tbs.copy()
    for model_path, col, out in [(BA_MODEL, hit, out_b), (SLG_MODEL, tbs, out_s)]:
        mu = float(col[sel.values].mean())                 # league BA / SLG on contact this season
        out[sel.values] = joblib.load(model_path).predict(X[sel][DIR_FEATS]) * mu
    out_b = np.where(ab > 0, out_b, 0.0); out_s = np.where(ab > 0, out_s, 0.0)
    log(f"  directional xBA / xSLG: {int(sel.sum()):,} tracked balls scored")
    return pd.Series(out_b, index=p.index), pd.Series(out_s, index=p.index)


def directional_xwoba(p: pd.DataFrame, tracked: pd.Series, num: pd.Series, den: pd.Series) -> pd.Series:
    """Per-PA numerator: the directional model's expected value on tracked balls in play, the actual wOBA
    value otherwise (K, BB, HBP, untracked contact). Era-neutral predictions are rescaled to this season's
    league wOBA on contact."""
    model = joblib.load(DIR_MODEL)
    X = dir_features(p)
    sel = tracked & (den > 0)
    if not sel.any():                                     # nothing tracked (spring training parks): keep the real values
        log("  directional xwOBA: no tracked balls in play")
        return num.astype(float).copy()
    mu = float(num[sel].mean())                           # league wOBA on contact this season
    out = num.astype(float).copy()
    out[tracked] = model.predict(X[tracked][DIR_FEATS]) * mu
    log(f"  directional xwOBA: {int(tracked.sum()):,} tracked BBE scored, league wOBAcon {mu:.4f}")
    return out


def pa_rows(d: pd.DataFrame) -> pd.DataFrame:
    """PA-ending rows with corrected wOBA bookkeeping, AB flag, and outs recorded (from outs_when_up)."""
    p = d[d["events"].notna() & (d["events"] != "")].sort_values(["game_pk", "at_bat_number"]).copy()
    num = pd.to_numeric(p["woba_value"], errors="coerce").fillna(0.0)
    den = pd.to_numeric(p["woba_denom"], errors="coerce").fillna(0.0)
    ev = p["events"]
    num = num.where(~ev.isin(ZERO_NUM), 0.0); den = den.where(~ev.isin(ZERO_NUM), 1.0)
    num = num.where(~ev.isin(EXCLUDE), 0.0);  den = den.where(~ev.isin(EXCLUDE), 0.0)
    p["wnum"], p["wden"] = num, den
    p["is_bb"] = ev.isin(["walk", "intent_walk"])
    p["is_k"] = ev.isin(["strikeout", "strikeout_double_play"])
    p["is_hr"] = ev.eq("home_run")
    p["is_hbp"] = ev.eq("hit_by_pitch")
    p["is_ibb"] = ev.eq("intent_walk")
    p["is_hit"] = ev.isin(HITS)
    p["tb"] = ev.map(HITS).fillna(0.0)
    p["pa"] = ~ev.isin(["truncated_pa"])
    p["ab"] = ~ev.isin(NON_AB)
    # batted-ball type of the PA (the PA-ending pitch is the ball in play) and the wOBA numerator it produced
    bipx = p["type"].eq("X")
    bt = p["bb_type"].fillna("")
    for t, name in [("gb", "ground_ball"), ("ld", "line_drive"), ("fb", "fly_ball"), ("pu", "popup")]:
        p[f"t_{t}"] = bipx & bt.eq(name)
        p[f"w_{t}"] = p["wnum"].where(p[f"t_{t}"], 0.0)
    p["t_bip"] = bipx
    p["w_bip"] = p["wnum"].where(bipx, 0.0)
    p["t_ubb"] = ev.eq("walk")
    p["w_ubb"] = p["wnum"].where(p["t_ubb"], 0.0)
    p["w_hbp"] = p["wnum"].where(p["is_hbp"], 0.0)
    p["w_k"] = p["wnum"].where(p["is_k"], 0.0)                        # a strikeout the batter reached on (a wild pitch, a passed ball) carries .7 in Statcast's bookkeeping
    p["w_bh"] = p["wnum"].where(p["is_hit"] & ~p["is_hr"], 0.0)       # hits in play: what BABIP swings move
    # xwOBA (matches Savant's leaderboard to ~.001): balls in play take their xwOBA, K/BB/HBP their actual
    # wOBA value, untracked balls in play are dropped from both sides, and an intentional walk counts as a
    # league-average PA in numerator and denominator
    x = pd.to_numeric(p["estimated_woba_using_speedangle"], errors="coerce")
    bip = p["type"].eq("X"); untracked = bip & x.isna(); ibb = ev.eq("intent_walk")
    xnum = np.where(bip, x.fillna(0.0), num)
    xden = np.where(untracked, 0.0, np.where(ibb, 1.0, den))
    xd_tot = float(np.sum(np.where(ibb, 0.0, xden)))
    lg = float(np.sum(np.where(ibb, 0.0, xnum)) / xd_tot) if xd_tot > 0 else 0.0
    p["xnum"] = np.where(ibb, lg, np.where(untracked, 0.0, xnum))
    p["xden"] = xden
    xb = pd.to_numeric(p.get("estimated_ba_using_speedangle"), errors="coerce") if "estimated_ba_using_speedangle" in p else pd.Series(np.nan, index=p.index)
    xs = pd.to_numeric(p.get("estimated_slg_using_speedangle"), errors="coerce") if "estimated_slg_using_speedangle" in p else pd.Series(np.nan, index=p.index)
    p["xbsum"] = np.where(bip, xb.fillna(p["is_hit"].astype(float)), 0.0)     # xBA = Σ per-ball xBA over AB (strikeouts add 0)
    p["xssum"] = np.where(bip, xs.fillna(p["tb"]), 0.0)                        # xSLG likewise
    p.attrs["league_xwoba"] = round(lg, 4)
    p["dnum"] = directional_xwoba(p, bip & ~untracked, num, den)
    p["dbsum"], p["dssum"] = directional_bs(p, bip & ~untracked, bip)
    vg_ = p["vg"] if "vg" in p.columns else pd.Series("", index=p.index)   # vs pitch type (28 Oct 2026): the PA counts toward the pitch that ended it
    for gk in VS_GROUPS:
        on_ = vg_.eq(gk)
        p[gk + "wnum"] = p["wnum"].where(on_, 0.0); p[gk + "wden"] = p["wden"].where(on_, 0.0); p[gk + "dnum"] = pd.Series(p["dnum"], index=p.index).where(on_, 0.0)
    # expected hits and balls in play by batted-ball type (Sean, 10 Oct 2026: "split out rest of contact"): the xBABIP tab breaks the part of
    # his xBABIP its seven straight-line drivers miss into grounders / liners / fly balls. xh = the directional xBA on that type's balls in play
    # less its home runs, bn = its non-HR balls in play, so the four add up to xBABIP's own numerator and denominator
    bt = p["bb_type"] if "bb_type" in p.columns else pd.Series("", index=p.index)
    for t, nm in (("gb", "ground_ball"), ("ld", "line_drive"), ("fb", "fly_ball"), ("pu", "popup")):
        on = bip & bt.eq(nm)
        p[f"xh{t}"] = np.where(on, p["dbsum"] - p["is_hr"].astype(float), 0.0)
        p[f"bn{t}"] = (on & ~p["is_hr"].astype(bool)).astype(int)
    # outs recorded in this PA = outs at the start of the next PA of the half-inning (3 if it was the last),
    # which also captures runner outs during the PA; a game-ending half-inning stops at the event's own outs
    half = ["game_pk", "inning", "inning_topbot"]
    nxt = p.groupby(half)["outs_when_up"].shift(-1)
    last_of_game = p.groupby("game_pk")["at_bat_number"].transform("max") == p.groupby(half)["at_bat_number"].transform("max")
    after = nxt.fillna(3.0)
    after = after.where(~(nxt.isna() & last_of_game), np.minimum(3.0, p["outs_when_up"] + ev.map(OUTS).fillna(0)))
    p["outs"] = (after - p["outs_when_up"]).clip(lower=0)
    return p


def daily(d: pd.DataFrame, days: dict) -> tuple:
    """Per player-day count rows for the page's date filter -> ({batter: [[...], ...]}, {pitcher: [[...], ...]})."""
    p = pa_rows(d)
    # hitters
    HK = ["batter", "game_date", "hand", "bhome"]
    g = d.groupby(HK)
    h = g.agg(pit=("swing", "size"), sw=("swing", "sum"), whf=("whiff", "sum"), zpit=("in_zone", "sum"),
              opit=("out_zone", "sum"), zsw=("z_swing", "sum"), osw=("o_swing", "sum"), zcon=("z_contact", "sum"),
              ocon=("o_contact", "sum"), brl=("barrel", "sum"),
              air=("air", "sum"), pullair=("pullair", "sum"), hh=("hardhit", "sum"), ss=("sweetspot", "sum"),
              strk=("strike", "sum"), bsn=("comp", "sum"), bssum=("bs", "sum"), bbe=("bbe", "sum"), evsum=("ev", "sum"),
              pulln=("pull", "sum"), ld=("ld", "sum"), gbh=("gbh", "sum"), puh=("puh", "sum"), bbt=("bbt", "sum"),
              bip=("bip", "sum"), evn=("evb", "sum"), oppn=("oppo", "sum"),
              mixsum=("mixv", "sum"), mixn=("mixn", "sum"), **{c: (c, "sum") for c in MIX_COLS},
              **{c: (c, "sum") for c in ("evfbs", "evfbn", "evlds", "evldn", "evgbs", "evgbn", "brfb", "brld", "brgb", "gbp", "gbc", "gbo") if c in d.columns},
              **{c: (c, "sum") for c in ("pkh", "pkb", "pkx") if c in d.columns},   # the park's effect on his balls that day, ball by ball (15 Oct 2026)
              **{c: (c, "sum") for c in VS_PITCH if c in d.columns},   # vs pitch type: pitches, swings, whiffs per group (28 Oct 2026)
              **({"pk": ("pk", "first")} if "pk" in d.columns else {}))   # the park that day (15 Oct 2026)
    for c in ("evfbs", "evfbn", "evlds", "evldn", "evgbs", "evgbn", "brfb", "brld", "brgb", "gbp", "gbc", "gbo"):
        if c not in h.columns: h[c] = 0.0
    if "pk" not in h.columns: h["pk"] = -1
    for c in ("pkh", "pkb", "pkx"):
        if c not in h.columns: h[c] = 0.0
    h["mixsum"] = h["mixsum"].round(4)
    h["evs"] = d[d["evb"]].groupby(HK)["launch_speed"].agg(lambda x: [round(float(v), 1) for v in x])
    hp = p.groupby(HK).agg(pa=("pa", "sum"), ab=("ab", "sum"), bb=("is_bb", "sum"),
                           k=("is_k", "sum"), wnum=("wnum", "sum"), wden=("wden", "sum"),
                           xnum=("xnum", "sum"), xden=("xden", "sum"), dnum=("dnum", "sum"),
                           h=("is_hit", "sum"), tb=("tb", "sum"), xbsum=("xbsum", "sum"), xssum=("xssum", "sum"),
                           dbsum=("dbsum", "sum"), dssum=("dssum", "sum"), hr=("is_hr", "sum"), wbh=("w_bh", "sum"), hbp=("is_hbp", "sum"), ibb=("is_ibb", "sum"),
                           **{f"{k}{t}": (f"{k}{t}", "sum") for k in ("xh", "bn") for t in ("gb", "ld", "fb", "pu")},
                           **{c: (c, "sum") for c in VS_PA if c in p.columns})   # vs pitch type: the PA's wOBA and dnum by the group of its last pitch (28 Oct 2026)
    h = h.join(hp, how="left")
    for c in VS_DAY:
        if c not in h.columns: h[c] = 0.0
    h["evs"] = h["evs"].apply(lambda v: v if isinstance(v, list) else [])
    h = h.fillna(0)
    # pitchers
    PK = ["pitcher", "game_date", "bhand", "phome"]
    g = d.groupby(PK)
    q = g.agg(pit=("swing", "size"), sw=("swing", "sum"), whf=("whiff", "sum"), strk=("strike", "sum"),
              bip=("bip", "sum"), gb=("gb", "sum"), cs=("cs", "sum"), zpit=("in_zone", "sum"), opit=("out_zone", "sum"),
              zsw=("z_swing", "sum"), osw=("o_swing", "sum"), zcon=("z_contact", "sum"), fbt=("fbt", "sum"), pu=("pu", "sum"),
              bbe=("bbe", "sum"), brl=("barrel", "sum"), hh=("hardhit", "sum"), evsum=("ev", "sum"),
              fbn=("fbn", "sum"), fbv=("fbv", "sum"), extn=("extn", "sum"), exts=("exts", "sum"), evn=("evb", "sum"),
              fp=("fp", "sum"), fps=("fps", "sum"), b3=("b3", "sum"), b3s=("b3s", "sum"), s2=("s2", "sum"), s2sw=("s2sw", "sum"), s2wh=("s2wh", "sum"), s2z=("s2z", "sum"),
              **{c: (c, "sum") for c in ("evfbs", "evfbn", "evlds", "evldn", "evgbs", "evgbn") if c in d.columns},   # EV allowed by type (7 Oct 2026)
              **{c: (s, "sum") for c, s in [("stn", "st_n"), ("stw", "st_w"), ("stg", "st_g"), ("stp", "st_p"), ("stbp", "st_bp"),
                                                 ("stf", "st_f"), ("std", "st_d"), ("stbf", "st_bf"), ("stbd", "st_bd"),
                                                 ("stnl", "st_nl"), ("stwl", "st_wl"), ("stws", "st_ws"), ("stbwl", "st_bwl"), ("stbws", "st_bws"),
                                                 ("stnb", "st_nb"), ("stgl", "st_gl"), ("stpl", "st_pl"), ("stgs", "st_gs"), ("stps", "st_ps"),
                                                 ("stbgl", "st_bgl"), ("stbpl", "st_bpl"), ("stbgs", "st_bgs"), ("stbps", "st_bps"),
                                                 ("stcn", "st_cn"), ("stcs", "st_cs"), ("stck", "st_ck"), ("stco", "st_co"), ("stcso", "st_cso"),
                                                 ("stci", "st_ci"), ("stcsi", "st_csi"), ("stcwi", "st_cwi"), ("stcw", "st_cw"),
                                                 ("stnf", "st_nf"), ("stfl", "st_fl"), ("stfs", "st_fs"), ("stfw", "st_fw")] if s in d.columns})
    first = d.sort_values("at_bat_number").groupby(["game_pk", "inning_topbot"]).head(1)
    starters = set(zip(first["pitcher"], first["game_date"]))
    qp = p.groupby(PK).agg(bf=("pa", "sum"), k=("is_k", "sum"), bb=("is_bb", "sum"),
                           outs=("outs", "sum"), wnum=("wnum", "sum"), wden=("wden", "sum"),
                           hr=("is_hr", "sum"), hbp=("is_hbp", "sum"), h=("is_hit", "sum"),
                           ld=("t_ld", "sum"), wbip=("w_bip", "sum"), wgb=("w_gb", "sum"), wld=("w_ld", "sum"), wfb=("w_fb", "sum"), wpu=("w_pu", "sum"), wk=("w_k", "sum"))
    q = q.join(qp, how="left").fillna(0)
    for c in ["stn", "stw", "stg", "stp", "stbp", "stf", "std", "stbf", "stbd", "stnl", "stwl", "stws", "stbwl", "stbws", "stnb", "stgl", "stpl", "stgs", "stps", "stbgl", "stbpl", "stbgs", "stbps",
              "stcn", "stcs", "stck", "stco", "stcso", "stci", "stcsi", "stcwi", "stcw", "stnf", "stfl", "stfs", "stfw",
              "evfbs", "evfbn", "evlds", "evldn", "evgbs", "evgbn"]:
        if c not in q.columns:
            q[c] = 0.0
    q["gs"] = [1 if (key[0], key[1]) in starters else 0 for key in q.index]

    def pack(frame, fields):
        out = {}
        for (pid, date, hand, home), r in frame.iterrows():
            row = [days[str(date)[:10]], int(hand), int(home)]
            for f in fields[3:]:
                v = r[f]
                if f == "evs":
                    row.append(v)
                else:
                    # xbsum / xssum are sums of per-ball probabilities: a day's bucket is well under 1, so int() would erase it
                    row.append(round(float(v), 3) if f in ("pkh", "pkb", "pkx") else round(float(v), 2) if f in ("evsum", "wnum", "xnum", "dnum", "bssum", "fbv", "exts", "ss", "wbip", "wgb", "wld", "wfb", "wpu", "wk", "xbsum", "xssum", "dbsum", "dssum", "stw", "stg", "stp", "stbp", "stf", "std", "stbf", "stbd", "stwl", "stws", "stbwl", "stbws", "stgl", "stpl", "stgs", "stps", "stbgl", "stbpl", "stbgs", "stbps", "stcs", "stck", "stcso", "stcsi", "stcwi", "stcw", "stfl", "stfs", "stfw", "mixsum", "wbh", "evfbs", "evlds", "evgbs", "xhgb", "xhld", "xhfb", "xhpu", *VS_FLOAT) else int(v))
            out.setdefault(int(pid), []).append(row)
        return out
    return pack(h, HITTER_DAY), pack(q, PITCHER_DAY)


# a pitcher's arsenal day by day, so the Stuff tab's table follows the card's dates and splits: one row per
# game day x batter hand x venue x pitch type (fields = meta.arsDayFields), in hist/ars-<key>.js — its own file, loaded
# only when the Stuff tab is open with a window or split (it's ~8 MB a season; the day files are big enough). Sums, so
# any set of rows adds up: graded pitches, the model's whiff / grounder / popup chances, velocity, break and spin
# (spin over spn pitches that had it), swings, whiffs, balls in play, grounders and popups that actually happened.
ARS_DAY = ["day", "hand", "home", "gs", "pt", "n", "w", "g", "p", "velo", "ivb", "hb", "spin", "spn", "sw", "wh", "bip", "gb", "pu",
           "f", "d", "nl", "wl", "ws",    # f / d: summed foul chances on contact and damage (wOBA on contact) — 2 Oct 2026; nl / wl / ws: swings graded, whiff chances with location and stuff-only on them
           "nb", "gl", "pl", "gs", "ps",  # balls in play graded, GB / PU chances with location and stuff-only on them
           "cn", "cs", "ck", "co", "cso", "stk", "osz",   # command (3 Oct 2026): pitches graded for it, their swing and strike chances, the ones out of the zone and their swing chances; strikes and out-of-zone swings that happened on them
           "nf", "fl", "fs", "fw",        # fouls with location (fw: and the batter's swing) (4 Oct 2026): pitches contacted, the foul chance where each crossed, the stuff-only one on the same contact
           "fo",                          # fouls that happened on the contacted pitches (6 Oct 2026)
           "cst",                         # called strikes that happened (6 Oct 2026)
           "rn", "ex", "rz", "rx", "an", "aa"]   # the release (31 Dec 2026, the Pitches tab): pitches with one, extension, height and side in feet (side: + toward his arm); pitches with an arm angle, degrees


def write_arsenal_days(key: str, rows: dict, out_dir: Path | None = None) -> None:
    if not rows:
        return
    out = (out_dir or HERE / "hist") / f"ars-{key[4:] if key.startswith('mlb-') else key}.js"   # ars-2026.js, ars-aaa-2026.js
    out.parent.mkdir(exist_ok=True)
    out.write_text(f'window.DRAFT_ARS = window.DRAFT_ARS || {{}};\nwindow.DRAFT_ARS["{key}"] = '
                   + json.dumps({f"P{k}": v for k, v in rows.items()}, separators=(",", ":")) + ";\n")


def arsenal_daily(d: pd.DataFrame, days: dict) -> dict:
    if "st_n" not in d.columns or not d["st_n"].any():
        return {}
    first = d.sort_values("at_bat_number").groupby(["game_pk", "inning_topbot"]).head(1)
    starters = set(zip(first["pitcher"], first["game_date"]))
    x = d[d["st_n"] > 0]
    L = x["p_throws"].eq("L").to_numpy()
    num = lambda c: pd.to_numeric(x[c], errors="coerce").astype(float)
    spin = num("release_spin_rate")
    ex, rz, rx, aa = num("release_extension"), num("release_pos_z"), num("release_pos_x") * np.where(L, 1, -1), num("arm_angle")
    rel = ex.notna() & rz.notna() & rx.notna()
    y = pd.DataFrame({"pitcher": x["pitcher"], "game_date": x["game_date"], "bhand": x["bhand"], "phome": x["phome"], "pt": x["pitch_type"],
                      "n": x["st_n"], "w": x["st_w"], "g": x["st_g"], "p": x["st_p"], "velo": num("release_speed"),
                      "ivb": 12 * num("pfx_z"), "hb": 12 * num("pfx_x") * np.where(L, 1, -1), "spin": spin.fillna(0), "spn": spin.notna().astype(int),
                      "sw": x["st_nl"], "wh": x["st_nl"] * x["description"].isin(WHIFF),
                      "bip": x["bb_type"].isin(STUFF_BB.keys()).astype(int), "gb": x["bb_type"].eq("ground_ball").astype(int),
                      "pu": x["bb_type"].eq("popup").astype(int), "f": x["st_f"], "d": x["st_d"], "nl": x["st_nl"], "wl": x["st_wl"], "ws": x["st_ws"],
                      "nb": x["st_nb"], "gl": x["st_gl"], "pl": x["st_pl"], "gs": x["st_gs"], "ps": x["st_ps"],
                      "cn": x["st_cn"], "cs": x["st_cs"], "ck": x["st_ck"], "co": x["st_co"], "cso": x["st_cso"],
                      "stk": (x["type"].isin(["S", "X"]) & (x["st_cn"] > 0)).astype(int), "osz": (x["description"].isin(SWING) & (x["st_co"] > 0)).astype(int),
                      "nf": x["st_nf"], "fl": x["st_fl"], "fs": x["st_fs"], "fw": x["st_fw"],
                      "fo": (x["description"].eq("foul") & (x["st_nf"] > 0)).astype(int),
                      "cst": x["description"].eq("called_strike").astype(int),
                      "rn": rel.astype(int), "ex": ex.where(rel, 0.0), "rz": rz.where(rel, 0.0), "rx": rx.where(rel, 0.0), "an": aa.notna().astype(int), "aa": aa.fillna(0.0)})
    q = y.groupby(["pitcher", "game_date", "bhand", "phome", "pt"]).sum(numeric_only=True)
    out = {}
    for (pid, date, hand, home, pt), r in q.iterrows():
        day = str(date)[:10]
        if day not in days:
            continue
        out.setdefault(int(pid), []).append([days[day], int(hand), int(home), 1 if (pid, date) in starters else 0, pt, int(r.n),
                                             round(float(r.w), 2), round(float(r.g), 2), round(float(r.p), 2), round(float(r.velo), 1),
                                             round(float(r.ivb), 1), round(float(r.hb), 1), int(round(r.spin)), int(r.spn),
                                             int(r.sw), int(r.wh), int(r.bip), int(r.gb), int(r.pu), round(float(r.f), 2), round(float(r.d), 2), int(r.nl), round(float(r.wl), 2), round(float(r.ws), 2),
                                             int(r.nb), round(float(r.gl), 2), round(float(r.pl), 2), round(float(r.gs), 2), round(float(r.ps), 2),
                                             int(r.cn), round(float(r.cs), 2), round(float(r.ck), 2), int(r.co), round(float(r.cso), 2), int(r.stk), int(r.osz),
                                             int(r.nf), round(float(r.fl), 2), round(float(r.fs), 2), round(float(r.fw), 2), int(r.fo), int(r.cst),
                                             int(r.rn), round(float(r.ex), 1), round(float(r.rz), 1), round(float(r.rx), 1), int(r.an), round(float(r.aa), 1)])
    return out


# ============================================================================================
# 2. Savant batted-ball leaderboard (Air%, Pull Air%)
# ============================================================================================
def savant_batted_ball() -> pd.DataFrame:
    url = ("https://baseballsavant.mlb.com/leaderboard/batted-ball"
           f"?type=batter&year={SEASON}&min=1&csv=true")      # every hitter with a ball in play (the default 25 dropped call-ups)
    r = requests.get(url, headers=UA, timeout=60)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text.lstrip("﻿")))
    df = df.rename(columns={"id": "batter"}).set_index("batter")
    out = pd.DataFrame(index=df.index)
    out["Air_pct"] = 100 * df["air_rate"]
    out["PullAir_pct"] = 100 * df["pull_air_rate"]
    log(f"  savant batted-ball: {len(out)} hitters")
    return out


def savant_bat_speed() -> pd.Series:
    url = ("https://baseballsavant.mlb.com/leaderboard/bat-tracking?attackZone=&batSide=&contactType=&count=&dateStart="
           f"&dateEnd=&gameType=&isHardHit=&minSwings=1&minGroupSwings=1&pitchHand=&pitchType=&seasonStart={SEASON}"
           f"&seasonEnd={SEASON}&team=&type=batter&csv=true")
    r = requests.get(url, headers=UA, timeout=60)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text.lstrip("\ufeff"))).set_index("id")
    log(f"  savant bat speed: {len(df)} hitters")
    return pd.to_numeric(df["avg_bat_speed"], errors="coerce")


XSAV = None          # Savant expected BA / SLG for the season (filled by savant_xwoba)


def savant_xwoba() -> pd.Series:
    url = ("https://baseballsavant.mlb.com/leaderboard/expected_statistics"
           f"?type=batter&year={SEASON}&position=&team=&min=1&csv=true")
    r = requests.get(url, headers=UA, timeout=60)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text.lstrip("\ufeff"))).set_index("player_id")
    log(f"  savant xwOBA: {len(df)} hitters")
    global XSAV
    XSAV = df[["est_ba", "est_slg"]]
    return df["est_woba"]


# ============================================================================================
# 3. MLB Stats API (names, teams, positions)
# ============================================================================================
def innings_to_float(ip):
    """'146.2' (146 and 2/3 innings) -> 146.667"""
    if ip is None:
        return None
    whole, _, thirds = str(ip).partition(".")
    return int(whole) + int(thirds or 0) / 3


def last_clubs(ids, season: int, sport: int = 1, kind: str = "R") -> dict:
    """{id: MLB's number for the club of the last game he played that season at that level}. A season line lists a traded man's clubs in the order of those numbers, not the order
    he played for them, so half of them carried the club they had left (25 Dec 2026)"""
    out, ids = {}, [int(i) for i in ids]
    for i in range(0, len(ids), 60):
        try:
            js = seasons.get(f"/people?personIds={','.join(map(str, ids[i:i + 60]))}&hydrate=stats(group=[hitting,pitching],type=[gameLog],season={season},sportId={sport},gameType={kind})"
                             "&fields=people,id,stats,splits,date,team,id,game,gamePk")
        except Exception as e:                               # noqa: BLE001 — they keep the club that is listed last
            log(f"  !! {len(ids[i:i + 60])} players' last clubs not had: {type(e).__name__}: {e}"); continue
        for p in js.get("people", []):
            g = [(x.get("date") or "", (x.get("game") or {}).get("gamePk") or 0, x["team"]["id"]) for s in p.get("stats", []) for x in s.get("splits", []) if (x.get("team") or {}).get("id")]
            if g:
                out[p["id"]] = max(g)[2]
    return out


def end_clubs(season: int) -> dict:
    """{id: club} by the 40-man rosters on the season's last day: a man claimed or traded after his last game (19 in 2026) had a new one"""
    end, out = seasons.dates(season)["end"], {}
    try:
        for t in seasons.get(f"/teams?sportId=1&season={season}")["teams"]:
            for x in seasons.get(f"/teams/{t['id']}/roster?rosterType=40Man&date={end}&fields=roster,person,id").get("roster", []):
                out.setdefault(x["person"]["id"], []).append(t["abbreviation"])
    except Exception as e:                                   # noqa: BLE001
        log(f"  !! the rosters of {end} not had: {type(e).__name__}: {e}"); return {}
    return {i: c[0] for i, c in out.items() if len(c) == 1}


def mlb_people(ids, game_logs: bool = True) -> dict:
    ids = [int(i) for i in ids]
    teams = requests.get(f"https://statsapi.mlb.com/api/v1/teams?sportId=1&season={SEASON}",
                         headers=UA, timeout=60).json()["teams"]
    abbr = {t["id"]: t["abbreviation"] for t in teams}
    people, several = {}, []
    for i in range(0, len(ids), 80):
        chunk = ids[i:i + 80]
        url = ("https://statsapi.mlb.com/api/v1/people?personIds=" + ",".join(map(str, chunk)) +
               f"&hydrate=currentTeam,stats(group=[fielding,hitting,pitching],type=[{'season,gameLog' if game_logs else 'season'}],season={SEASON}{',gameType=' + API_GAME_TYPE if API_GAME_TYPE != 'R' else ''})")
        for attempt in range(3):
            try:
                js = requests.get(url, headers=UA, timeout=60).json()
                break
            except Exception as e:
                log("   retry", e); time.sleep(2)
        for p in js.get("people", []):
            pos_games, ab, ip, era, er, games, clubs, sb, cs = {}, None, None, None, None, [], [], None, None
            for s in p.get("stats", []):
                grp, typ = s["group"]["displayName"], s["type"]["displayName"]
                if typ == "season" and grp in ("hitting", "pitching"):
                    for x in s["splits"]:
                        if "team" in x and x["team"].get("id") in abbr:
                            clubs.append(abbr[x["team"]["id"]])
                if typ == "gameLog":
                    if grp == "pitching":
                        games = [(x["date"], 1 if x.get("isHome") else 0, int(x["stat"].get("earnedRuns", 0)))
                                 for x in s["splits"] if x.get("gameType", "R") == "R"]
                    continue
                if grp in ("hitting", "pitching"):
                    splits = s["splits"]
                    tot = [x for x in splits if "team" not in x] or splits[:1]   # season total, not a per-team split
                    if tot:
                        st = tot[0]["stat"]
                        if grp == "hitting":
                            ab = st.get("atBats")
                            sb, cs = st.get("stolenBases"), st.get("caughtStealing")   # the card's Base Running section
                        else:
                            ip = innings_to_float(st.get("inningsPitched"))
                            era = float(st["era"]) if st.get("era") not in (None, "-.--") else None
                            er = st.get("earnedRuns")
                    continue
                for sp in s["splits"]:
                    code = sp.get("position", {}).get("abbreviation")
                    if code in ("LF", "CF", "RF"):
                        code = "OF"
                    if not code or code in ("P", "TWP"):
                        continue
                    pos_games[code] = pos_games.get(code, 0) + int(sp["stat"].get("games", 0))
            prim = p.get("primaryPosition", {}).get("abbreviation", "")
            if prim in ("LF", "CF", "RF"):
                prim = "OF"
            if prim in ("TWP", "P", ""):          # two-way players and pitchers rank as DH when hitting
                prim = "DH"
            people[p["id"]] = {
                "name": p.get("fullName"),
                "team": abbr.get(p.get("currentTeam", {}).get("id")), "signed": bool(p.get("currentTeam")),
                "primary": prim,
                "pos": pos_games,
                "age": p.get("currentAge"),
                "ab": ab, "ip": ip, "era": era, "er": er, "games": games, "sb": sb, "cs": cs,
                "seasonTeam": clubs[-1] if clubs else None, "birth": p.get("birthDate"),
            }
            if len(set(clubs)) > 1:
                several.append(p["id"])
        log(f"  mlb api: {min(i + 80, len(ids))}/{len(ids)}")
    for pid, club in last_clubs(several, SEASON, 1, API_GAME_TYPE).items():
        people[pid]["seasonTeam"] = abbr.get(club) or people[pid]["seasonTeam"]
    for q in people.values():
        # a man optioned to Triple-A has a minor-league club as his current one, which isn't in abbr: he keeps his last MLB club (he read FA; 22 Dec 2026)
        q["team"] = q["team"] or (q["seasonTeam"] if q["signed"] else None) or "FA"; del q["signed"]
    return people


MILB_SPORTS = (11, 12, 13, 14, 16)          # AAA, AA, High-A, Single-A, Rookie
MILB_MAX_MLB_GAMES = 120                     # only look up the minors for hitters with fewer MLB games than this


def milb_positions(ids) -> dict:
    """Minor-league games by position this season, {id: {"OF": 95, "DH": 29}} — ESPN grants eligibility for
    positions a call-up played in the minors, so these add to the MLB games in the page's 20-game rule."""
    from concurrent.futures import ThreadPoolExecutor
    ids = [int(i) for i in ids]

    def one(pid):
        out = {}
        for sport in MILB_SPORTS:
            url = f"https://statsapi.mlb.com/api/v1/people/{pid}/stats?stats=season&group=fielding&season={SEASON}&sportId={sport}"
            for attempt in range(3):
                try:
                    js = requests.get(url, headers=UA, timeout=30).json(); break
                except Exception:
                    time.sleep(1); js = {}
            for st in js.get("stats", []):
                for sp in st.get("splits", []):
                    code = sp.get("position", {}).get("abbreviation")
                    if code in ("LF", "CF", "RF"):
                        code = "OF"
                    if not code or code in ("P", "TWP"):
                        continue
                    out[code] = out.get(code, 0) + int(sp["stat"].get("games", 0))
        return pid, out

    res = {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        for n, (pid, out) in enumerate(ex.map(one, ids), 1):
            if out:
                res[pid] = out
            if n % 100 == 0:
                log(f"  minors: {n}/{len(ids)}")
    return res


# ============================================================================================
# 4. Percentiles, scores, JSON
# ============================================================================================
def metric_values(r, metrics):
    return {key: (None if pd.isna(r[col]) else round(float(r[col]), dec)) for key, _, col, _, dec, _ in metrics}


def babip_stats(rows: list) -> dict:
    """BABIP, xBABIP (the directional xBA's hits, less his home runs, over his non-HR balls in play), BABIP luck (his hits
    in play above expected, in wOBA points) and BIP reliance (% of his wOBA from hits in play — how far a BABIP swing
    moves him). Sean, 27 Sep 2026. Same arithmetic as babipFrom() in app.js, which re-derives them in a window."""
    ix = {f: HITTER_DAY.index(f) for f in ("h", "hr", "bip", "dbsum", "wnum", "wden", "wbh")}
    t = {f: sum(r[i] for r in rows if len(r) > i) for f, i in ix.items()}
    has_wbh = any(len(r) > ix["wbh"] for r in rows)
    out = {"babip": None, "xbabip": None, "bluck": None, "brel": None}
    den = t["bip"] - t["hr"]
    if den > 0:
        out["babip"] = round((t["h"] - t["hr"]) / den, 3)
        if t["dbsum"]:
            out["xbabip"] = round((t["dbsum"] - t["hr"]) / den, 3)
    if has_wbh and t["wden"] and t["wnum"]:
        nh = t["h"] - t["hr"]
        out["brel"] = round(100 * t["wbh"] / t["wnum"], 1)
        if t["dbsum"] and nh:
            out["bluck"] = round(1000 * (nh - (t["dbsum"] - t["hr"])) * (t["wbh"] / nh) / t["wden"], 1)
    return out


def vs_pitch_ctx(rows_d: list) -> list | None:
    """His season against each pitch group, summed from his day rows (28 Oct 2026): [[pitches, swings, whiffs, wOBA numerator, wOBA denominator,
    dnum]] in VS_GROUPS order — None when the rows carry no group at all (a file built before the fields)."""
    out = []
    for gk in VS_GROUPS:
        ix = [HITTER_DAY.index(gk + s) for s in ("pit", "sw", "whf", "wnum", "wden", "dnum")]
        s = [sum(x[i] for x in rows_d if len(x) > i and x[i] is not None) for i in ix]
        out.append([int(s[0]), int(s[1]), int(s[2]), round(float(s[3]), 2), int(s[4]), round(float(s[5]), 2)])
    return out if any(v[0] for v in out) else None


def build_hitters(hit: pd.DataFrame, sav: pd.DataFrame, people: dict, days_h: dict, xw: pd.Series, bsp: pd.Series) -> list:
    df = hit.join(sav.drop(columns=["Air_pct"], errors="ignore"), how="left")   # Air% is our no-popup version
    if "PullAir_pct" in df.columns:
        df["PullAir_pct"] = df["PullAir_pct"].fillna(df["PullAir_own"])
    else:
        df["PullAir_pct"] = df["PullAir_own"]
    df = df[df.PA >= MIN_PA_HITTER]
    rows = []
    for pid, r in df.iterrows():
        info = people.get(int(pid))
        if not info:
            continue
        m = metric_values(r, HITTER_METRICS)
        rows_d = days_h.get(int(pid), [])
        dn = sum(x[HITTER_DAY.index("dnum")] for x in rows_d); wd = sum(x[HITTER_DAY.index("wden")] for x in rows_d)
        xn = sum(x[HITTER_DAY.index("xnum")] for x in rows_d); xd = sum(x[HITTER_DAY.index("xden")] for x in rows_d)
        m["xwoba_dir"] = round(dn / wd, 3) if wd else None                  # directional model, kept for reference
        m["xwoba_sav"] = round(float(xw[pid]), 3) if pid in xw.index and pd.notna(xw[pid]) else None
        m["xwoba"] = m["xwoba_sav"] if m["xwoba_sav"] is not None else (round(xn / xd, 3) if xd else None)   # EV + launch angle
        m["woba"] = None if pd.isna(r.wOBA) else round(float(r.wOBA), 3)
        # Mix wOBA: the league's value of his average ball in play by bucket — balls in play only, no bunts (Sean)
        mn = float(r.get("MixN", 0) or 0)
        m["mixw"] = round(float(r.MixSum) / mn, 3) if MIX and mn else None
        # his at-bats: MLB's own count, since scorers change a few plays after Savant has them, unless it is for other games than these pitches (a morning when Savant is a few short)
        ab_ = float(r.AB) if pd.notna(r.AB) else 0.0
        if info["ab"] and abs(info["ab"] - ab_) <= 3:
            ab_ = float(info["ab"])
        m["ba"], m["slg"] = (round(float(r.H) / ab_, 3), round(float(r.TB) / ab_, 3)) if ab_ else (None, None)
        xbs = sum(x[HITTER_DAY.index("xbsum")] for x in rows_d if len(x) > HITTER_DAY.index("xbsum"))
        xss = sum(x[HITTER_DAY.index("xssum")] for x in rows_d if len(x) > HITTER_DAY.index("xssum"))
        sav_x = XSAV.loc[pid] if XSAV is not None and pid in XSAV.index else None
        m["xba"] = round(float(sav_x["est_ba"]), 3) if sav_x is not None and pd.notna(sav_x["est_ba"]) else (round(xbs / ab_, 3) if ab_ else None)
        m["xslg"] = round(float(sav_x["est_slg"]), 3) if sav_x is not None and pd.notna(sav_x["est_slg"]) else (round(xss / ab_, 3) if ab_ else None)
        dbs = sum(x[HITTER_DAY.index("dbsum")] for x in rows_d if len(x) > HITTER_DAY.index("dbsum"))
        dss = sum(x[HITTER_DAY.index("dssum")] for x in rows_d if len(x) > HITTER_DAY.index("dssum"))
        m["dxba"] = round(dbs / ab_, 3) if ab_ else None      # the directional models' answer to xBA / xSLG
        m["dxslg"] = round(dss / ab_, 3) if ab_ else None
        m.update(babip_stats(rows_d))
        m["zmo"] = None if pd.isna(r["ZSwing_pct"]) or pd.isna(r["OSwing_pct"]) else round(float(r["ZSwing_pct"] - r["OSwing_pct"]), 1)
        m["k"], m["bb"] = (None if pd.isna(r.K_pct) else round(float(r.K_pct), 1)), (None if pd.isna(r.BB_pct) else round(float(r.BB_pct), 1))
        m["con"] = None if pd.isna(r["Whiff_pct"]) else round(100 - float(r["Whiff_pct"]), 1)
        for key, col in [("ev90", "EV90"), ("maxev", "maxEV"), ("hh", "HardHit_pct"), ("ss", "SweetSpot_pct"),
                         ("strk", "Strike_pct"), ("swing", "Swing_pct"), ("pullp", "Pull_pct"), ("oppo", "Oppo_pct"), ("cent", "Cent_pct"), ("npull", "NonPull_pct"), ("ld", "LD_pct"),
                         ("gb", "GB_pct"), ("pu", "PU_pct"), ("fb", "FB_pct"), ("zsn", "ZoneSeen_pct"), ("fcon", "FoulCon_pct")]:
            m[key] = None if pd.isna(r[col]) else round(float(r[col]), 1)
        own_bs = None if pd.isna(r["BatSpeed"]) else round(float(r["BatSpeed"]), 1)
        m["bs"] = round(float(bsp[pid]), 1) if pid in bsp.index and pd.notna(bsp[pid]) else own_bs
        ibb_n = int(r.IBB) if "IBB" in r and pd.notna(r.IBB) else None
        m["ibbr"] = round(100 * ibb_n / int(r.PA), 2) if ibb_n is not None and r.PA else None   # intentional walks per 100 PA: xBB% (12 Oct 2026)
        m.update(baserunning(int(pid), info))
        xbt = []                                                   # [non-HR balls in play, null] by type GB / LD / FB / PU (10 Oct 2026; the expected hits left the day rows 20 Oct 2026)
        for t in ("gb", "ld", "fb", "pu"):
            ia = HITTER_DAY.index(f"bn{t}")
            xbt.append([int(sum(x[ia] for x in rows_d if len(x) > ia)), None])
        if not any(n for n, _ in xbt): xbt = None
        gbdir = [int(sum(x[HITTER_DAY.index(t)] for x in rows_d if len(x) > HITTER_DAY.index(t))) for t in ("gbp", "gbc", "gbo")]   # grounders by direction (10 Oct 2026)
        if not any(gbdir): gbdir = None
        vpt = vs_pitch_ctx(rows_d)                                 # vs pitch type: per group [pitches, swings, whiffs, wOBA num, wOBA den, dnum] (28 Oct 2026)
        pkf, pk3 = park_fields(rows_d, r["bats"], SEASON)           # his parks' residuals and his top parks (15 Oct 2026)
        m.update(pkf)
        mixev = []                                                 # [tracked balls, avg EV] by Mix bucket, MIX_COLS order (8 Oct 2026)
        for i in range(len(MIX_COLS)):
            n = int(r.get(f"MXN{i}", 0) or 0); mixev.append([n, round(float(r[f"MXS{i}"]) / n, 1)] if n else None)
        rows.append({
            "id": int(pid), "name": info["name"], "team": info["team"], "type": "H",
            "primary": info["primary"] or "DH", "pos": info["pos"], "milb": info.get("milb", {}), "bats": r["bats"],
            "age": info["age"], "pa": int(r.PA), "ab": int(info["ab"] or ab_),
            "m": m,
            "ctx": {"wOBA": m["woba"], "OPS": None if pd.isna(r.OPS) else round(float(r.OPS), 3),
                    "K%": m["k"], "BB%": m["bb"],
                    "BBE": int(r.BBE), "BIP": int(r.BBT),
                    "mix": [int(r.get(c, 0) or 0) for c in MIX_COLS],         # balls by Mix bucket, MIX_COLS order
                    "mixev": mixev,
                    "xbt": xbt, "gbdir": gbdir, "vpt": vpt,
                    # home runs and hit-by-pitches: the talent xwOBA's league HR/FB and HBP rate (11 Oct 2026)
                    "HR": int(sum(x[HITTER_DAY.index("hr")] for x in rows_d)), "HBP": int(r.HBP) if "HBP" in r and pd.notna(r.HBP) else None, "IBB": ibb_n,
                    "pk3": pk3},                                                             # his top three parks by PA, [[code, PA]] (15 Oct 2026)                                               # expected hits by batted-ball type, the xBABIP tab's split                                           # and [tracked balls, avg EV] by bucket — the Mix tab's EV column
        })
    return rows


def league_constants(pit: pd.DataFrame, people: dict) -> dict:
    """SIERA shift so it averages out to the league ERA (official ER over Statcast IP), plus the
    luck-neutral ERA inputs: league wOBA on each batted-ball type, league wOBA, and PA per nine innings."""
    ids = [i for i in pit.index if int(i) in people and people[int(i)]["er"] is not None]
    sub = pit.loc[ids]
    ip = sub.outs.sum() / 3
    lg_era = 9 * sum(people[int(i)]["er"] for i in ids) / ip
    raw = siera_raw(sub.Kn.sum(), sub.BBn.sum(), sub.GBn.sum(), sub.FBn_bb.sum(), sub.PUn.sum(), sub.BF.sum())
    out = {"lgERA": round(lg_era, 3), "sieraShift": round(float(lg_era - raw), 3)}
    if "wBIP" in pit.columns:                                     # whole population, not just the ER-matched pitchers
        typed = sum(int(pit[f"n{t.upper()}"].sum()) for t in BB_TYPES)
        bbw = {t: round(float(pit[f"w{t.upper()}"].sum() / max(1, pit[f"n{t.upper()}"].sum())), 4) for t in BB_TYPES}
        bbw["ut"] = round(float(pit.wBIP.sum() / max(1, pit.nBIP.sum())), 4)    # untyped balls in play: the BIP average
        # one value for every ball in the air (Sean, 23 Oct 2026: "neutral to fb and line drive ratio"): the league's wOBA over its line drives and
        # fly balls together, and the line-drive share behind it — the expected fantasy points price a pitcher's air balls at this, whatever his own split
        nair = int(pit.nLD.sum() + pit.nFB.sum())
        bbw["air"] = round(float((pit.wLD.sum() + pit.wFB.sum()) / max(1, nair)), 4)
        bbw["la"] = round(float(pit.nLD.sum() / max(1, nair)), 4)
        out.update({"bbw": bbw, "lgwOBA": round(float(pit.wnum.sum() / pit.wden.sum()), 4), "wobaScale": WOBA_SCALE,
                    "pa9": round(float(9 * pit.BF.sum() / (pit.outs.sum() / 3)), 2),
                    "wbb": round(float(pit.wUBB.sum() / max(1, pit.nUBB.sum())), 3),      # wOBA value of a walk / a hit by pitch
                    "whbp": round(float(pit.wHBP.sum() / max(1, pit.HBP.sum())), 3)})
    if MIX:
        out["mix"] = MIX
    if "bbw" in out:
        sc = stuff_consts(pit, out["bbw"], out["pa9"])
        if sc:
            out["stuff"] = sc
    return out


def league_eras():
    """{season: lgERA} off the stored MLB files beside this script"""
    out = {}
    for f in sorted((Path(__file__).resolve().parent / "hist").glob("mlb-[0-9][0-9][0-9][0-9].js")):
        with open(f, encoding="utf-8") as fh:
            m = re.search(r'"lgERA":\s*([0-9.]+)', fh.read(200000))
        if m:
            out[f.stem.split("-")[1]] = float(m.group(1))
    return out


def pitcher_counts(r) -> list:
    """The counts the record doesn't carry already: strikeouts, walks less the intentional ones, intentional walks, strikes, contact and swings
    in the zone, the exit-velocity sums and balls behind them (flies, liners, grounders), outs in starts, outs. The page reads SIERA's strikeouts and walks here."""
    def g(k):
        v = getattr(r, k, 0)
        return 0.0 if v is None or pd.isna(v) else float(v)
    bb = int(g("BBn")); ub = min(bb, int(g("nUBB")))
    return [int(g("Kn")), ub, bb - ub, int(g("Strikes")), int(g("ZCon")), int(g("ZSw")), round(g("EVFBs"), 1), int(g("EVFBn")), round(g("EVLDs"), 1), int(g("EVLDn")),
            round(g("EVGBs"), 1), int(g("EVGBn")), int(g("outsS")), int(g("outs"))]


def build_pitchers(pit: pd.DataFrame, people: dict, days_p: dict, consts: dict) -> list:
    pit = pit[pit.BF >= MIN_BF_PITCHER].copy()
    pit["role"] = np.where(pit.GS / pit.G.replace(0, np.nan) >= STARTER_SHARE, "SP", "RP")
    rows = []
    for pid, r in pit.iterrows():
        info = people.get(int(pid))
        if not info:
            continue
        m = metric_values(r, PITCHER_METRICS)
        m["k"], m["bb"] = (None if pd.isna(r.K_pct) else round(float(r.K_pct), 1)), (None if pd.isna(r.BB_pct) else round(float(r.BB_pct), 1))
        m["kbb"] = None if pd.isna(r.K_pct) or pd.isna(r.BB_pct) else round(float(r.K_pct - r.BB_pct), 1)
        m["era"] = info["era"]
        ip = r.outs / 3
        sr = siera_raw(r.Kn, r.BBn, r.GBn, r.FBn_bb, r.PUn, r.BF)
        m["siera"] = round(sr + consts["sieraShift"], 2) if sr is not None else None
        bbl = {t: [int(r[f"n{t.upper()}"]), round(float(r[f"w{t.upper()}"] / r[f"n{t.upper()}"]), 3) if r[f"n{t.upper()}"] else None]
               for t in BB_TYPES} if "wBIP" in pit.columns else None
        for key, col in [("swstr", "SwStr_pct"), ("csw", "CSW_pct"), ("foul", "Foul_pct"), ("cstr", "CStr_pct"), ("zone", "Zone_pct"), ("osw", "OSwing_pct"), ("swing", "Swing_pct"),
                         ("zcon", "ZContact_pct"), ("fbv", "FBvelo"), ("ext", "Ext"), ("ev", "avg_EV"),
                         ("hh", "HardHit_pct"), ("brl", "Barrel_pct"), ("pu", "PU_pct"),
                         ("fstrk", "FStrk_pct"), ("b3strk", "B3Strk_pct"), ("s2whf", "S2Whf_pct"), ("s2sw", "S2Sw_pct"), ("s2zone", "S2Zone_pct"),
                         ("evfb", "EV_FB"), ("evld", "EV_LD"), ("evgb", "EV_GB")]:   # EV allowed by type (7 Oct 2026)
            m[key] = None if col not in r or pd.isna(r[col]) else round(float(r[col]), 1)
        sc = consts.get("stuff")
        stuff_rows = st_ = None
        m["xstrk"] = m["xswing"] = m["xosw"] = m["xzcon"] = m["xwhfa"] = None
        if sc and STUFF is not None and pid in STUFF["p"].index:
            s_ = STUFF["p"].loc[pid]
            m["swhf"], m["sbb"], _ = stuff_grade_type(s_.n, s_.w, s_.g, s_.p, s_.bw, s_.bg, s_.bp, sc, consts["lgERA"],
                                                               s_.f, s_.dd, s_.bf, s_.bd)
            m["pwhf"], m["pbb"], m["pitch"], m["sloc"] = pitching_grade(m["swhf"], m["sbb"], s_, sc, consts["lgERA"])
            st_ = [int(s_.n)] + [round(float(s_[k]), 2) for k in ("w", "g", "p", "f")] + [round(float(s_.dd), 3), int(s_.nl), round(float(s_.wl), 2), int(s_.nb), round(float(s_.gl), 2), round(float(s_.pl), 2)]
            st_ += [int(s_.nf), round(float(s_.fl), 2)]     # contacted pitches and the location foul chance on them, so a season reads what its days add up to
            if "cn" in s_ and s_.cn >= 1:                 # command (3 Oct 2026): the rates his pitches, where he threw them, deserve —
                r1 = lambda v: None if pd.isna(v) else round(float(v), 1)   # the app's xBB% / Command+ / Pitching uBB% run on these
                m["xstrk"], m["xswing"] = r1(100 * s_.ck / s_.cn), r1(100 * s_.cs / s_.cn)
                m["xosw"] = r1(100 * s_.cso / s_.co) if s_.co else None
                m["xzcon"] = r1(100 * (1 - s_.cwi / s_.csi)) if s_.csi else None
                m["xwhfa"] = r1(100 * s_.cw / s_.cs) if s_.cs else None
            t_ = STUFF["t"].loc[pid] if pid in STUFF["t"].index.get_level_values(0) else None
            if t_ is not None:                             # his arsenal: one row per pitch type, most-thrown first
                stuff_rows = []
                for pt, x in t_.sort_values("n", ascending=False).iterrows():
                    wp, bp, sp = stuff_grade(x.n, x.w, x.g, x.p, sc, consts["lgERA"], x.f, x.dd)
                    r1 = lambda v, k=1: None if pd.isna(v) else round(float(v), k)
                    stuff_rows.append([pt, int(x.n), r1(x.velo), r1(x.ivb), r1(x.hb), None if pd.isna(x.spin) else int(round(x.spin)),
                                       r1(100 * x.w / x.n), r1(100 * x.g / x.n), r1(100 * x.p / x.n), wp, bp, sp,
                                       r1(100 * x.wh / x.sw) if x.sw else None, r1(100 * x.gb / x.bip) if x.bip else None,
                                       r1(100 * x.pu / x.bip) if x.bip else None, int(x.sw), int(x.bip),
                                       r1(100 * x.f / x.n), r1(x.dd / x.n, 3) if sc.get("lgD") is not None else None,
                                       *pitch_loc_row(x, wp, bp, sc, consts["lgERA"]), *command_row(x),
                                       r1(100 * x.fl / x.nf) if "nf" in x and x.nf >= 5 and sc.get("lgFL") is not None else None,
                                       r1(100 * x.fw / x.nf) if "nf" in x and x.nf >= 5 and sc.get("lgFW") is not None else None,
                                       r1(100 * x.fo / x.nf) if "nf" in x and x.nf >= 5 else None,
                                       r1(100 * x.cst / x.n), r1(100 * (x.ck - x.cs) / x.cn) if "cn" in x and x.cn >= 5 else None])
        else:
            m["swhf"] = m["sbb"] = m["sloc"] = m["pwhf"] = m["pbb"] = m["pitch"] = None
        rows.append({
            "id": int(pid), "name": info["name"], "team": info["team"], "type": "P",
            "primary": r["role"], "pos": {r["role"]: int(r.G)}, "throws": r["throws"],
            "age": info["age"], "bf": int(r.BF), "ip": round(float(info["ip"] or 0), 3),
            "m": m,
            "ctx": {"G": int(r.G), "GS": int(r.GS), "K%": m["k"],
                    "BB%": m["bb"], "wOBA": None if pd.isna(r.wOBA) else round(float(r.wOBA), 3),
                    "Pitches": int(r.Pitches),
                    "IPs": round(float(r.outsS) / 3, 1), "IPr": round(float(r.outsR) / 3, 1),   # innings as starter / reliever
                    "bbl": bbl,                                                                  # balls in play and wOBA allowed by type
                    "PAw": int(r.wden) if "wden" in r else None, "HBP": int(r.HBP),           # wOBA plate appearances + HBP (underlying ERA)
                    "ne": pitcher_counts(r) if "nUBB" in pit.columns else None,                       # the strikeouts and walks behind SIERA first (pitcher_counts)
                    # every pitch's expected chances summed (25 Dec 2026), app.js's xSea: graded pitches, whiff, ground-ball, popup, foul and wOBA-on-contact chances; swings and the whiff chance
                    # with location; balls in play and the ground-ball and popup chances with location. The arsenal rows round, and leave a pitch blank under 5 swings or balls in play
                    "st": st_,
                    "arsenal": stuff_rows},     # per pitch type: STUFF_ARSENAL fields
        })
    return rows


def games_in(d: pd.DataFrame, end: str, sport: int = 1) -> dict:
    """{in, of, short}: how many of the season's finished games (MLB's schedule) are in the pitches, and the days the missing ones were played (22 Dec
    2026). A morning can start before Savant has posted all of last night: the site publishes what there is, and tools/whats_new.py has the day's
    later runs build it again. A day gone missing further back stops the publish (tools/check_numbers.py). sport: 11-14 for a minor-league level (25 Dec 2026)"""
    try:
        off = seasons.finals(seasons.dates(SEASON, sport)["start"], end, sport)
        have = {int(x) for x in d["game_pk"].dropna().unique()}
        miss = [day for day, pk in off if int(pk) not in have]
        if miss:
            log(f"  !! {len(miss)} of {len(off)} finished games aren't in yet: {', '.join(sorted(set(miss))[-5:])}")
        return {"in": len(off) - len(miss), "of": len(off), "short": sorted(set(miss))[-5:]}   # "short", not "days": build_alerts.py takes the first "days" in the file as the season's
    except Exception as e:                                  # noqa: BLE001 — MLB's schedule didn't answer: no count, the check skips it
        log(f"  (games count skipped: {type(e).__name__}: {e})")
        return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--end", default=str(dt.date.today() - dt.timedelta(days=1)))
    ap.add_argument("--statcast-parquet", help="use a saved pitch-level parquet instead of pybaseball")
    args = ap.parse_args()

    t0 = time.time()
    # the season this day belongs to: the new one's once 15 of its games are final, else the one before, which stops at its own last day
    global SEASON, SEASON_START
    SEASON = seasons.season_for(args.end); SEASON_START = f"{SEASON}-03-01"
    args.end = min(args.end, str(dt.date.fromisoformat(seasons.dates(SEASON)["end"]) + dt.timedelta(days=3)))
    log(f"season {SEASON}, through {args.end}")
    log("1/4 Statcast")
    d = pd.read_parquet(args.statcast_parquet) if args.statcast_parquet else load_statcast(args.end)
    d = pitch_flags(d)
    games = games_in(d, args.end)
    if GAME_TYPES == {"R"}:
        d = add_stuff(d, lambda: (log(f"  stuff: loading the {STUFF_YEARS} seasons before to train on"), load_prior_seasons(SEASON))[1], season=SEASON)
    hit = hitter_metrics(d)
    pit = pitcher_metrics(d)
    log(f"  {len(hit)} batters, {len(pit)} pitchers  ({time.time()-t0:.0f}s)")

    log("2/4 Savant leaderboards")
    sav = savant_batted_ball()
    xw = savant_xwoba()
    bsp = savant_bat_speed()

    log("3/4 MLB Stats API")
    hit_ids = hit[hit.PA >= MIN_PA_HITTER].index
    pit_ids = pit[pit.BF >= MIN_BF_PITCHER].index
    people = mlb_people(sorted(set(hit_ids) | set(pit_ids)))
    # a rebuild after the season: MLB's "current club" is next year's by then, or none (319 of 1,500 players read FA in a November rebuild, so home's Winter
    # moves said "From FA" and Bullpens lost their saves). The club he was on that season's last day, else his last one; hist/moves.js puts the winter on top
    if str(dt.date.today()) > seasons.dates(SEASON)["end"]:
        on = end_clubs(SEASON)
        for pid, q in people.items():
            q["team"] = on.get(pid) or q.get("seasonTeam") or q["team"]
    # minor-league games by position for hitters who spent part of the year down (ESPN counts them for eligibility)
    few = [i for i in hit_ids if i in people and sum(people[i]["pos"].values()) < MILB_MAX_MLB_GAMES]
    log(f"    minors positions for {len(few)} hitters")
    for pid, pos in milb_positions(few).items():
        people[pid]["milb"] = pos

    log("4/4 per-day rows + data.js")
    days_list = sorted(d["game_date"].astype(str).str[:10].unique())
    days = {day: i for i, day in enumerate(days_list)}
    days_h, days_p = daily(d, days)
    hitters = build_hitters(hit, sav, people, days_h, xw, bsp)
    # the reference bar follows the season (Sean's review, 13 Nov 2026): nobody has 300 PA in April, so the league the percentiles and the
    # xwOBA build-up measure against would be empty. 300 at 2,430 games, in step with the games before that: 1.85 PA a team game, which every
    # regular clears (it stopped at 50, so the first two weeks had nobody in the pool and the Leaderboard was blank; 22 Dec 2026)
    n_games = int(d.game_pk.nunique()) if "game_pk" in d.columns else 2430
    ref_min_pa = REF_MIN_PA if n_games >= 2430 else max(4, int(round(REF_MIN_PA * n_games / 2430)))
    if 50 <= ref_min_pa < REF_MIN_PA:
        ref_min_pa = int(round(ref_min_pa / 10) * 10)
    global CONST_MIN_BF
    CONST_MIN_BF = min(CONST_MIN_BF, ref_min_pa)              # ... and the league's rates come from everyone past it: only starters reach 20 batters in the first week
    consts = league_constants(pit[pit.BF >= CONST_MIN_BF], people)
    log(f"  league ERA {consts['lgERA']}, SIERA shift {consts['sieraShift']}")
    pitchers = build_pitchers(pit, people, days_p, consts)
    meta = {
        "season": SEASON, "through": str(d.game_date.max())[:10],
        "built": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "games": games,
        "hitterMetrics": [{"key": k, "label": l, "hib": h, "unit": u} for k, l, _, h, _, u in HITTER_METRICS],
        # pitcher list columns show the value itself, coloured by percentile (the Score column stays a percentile)
        "pitcherMetrics": [{"key": k, "label": l, "hib": h, "unit": u, "showValue": True} for k, l, _, h, _, u in PITCHER_METRICS]
                          + [{"key": "siera", "label": "SIERA", "hib": False, "dec": 2, "unit": "", "showValue": True},
                             {"key": "uera", "label": "uERA", "hib": False, "dec": 2, "unit": "", "showValue": True},          # uERA and u(K-BB%) are derived in the app
                             {"key": "ukb", "label": "u(K-BB%)", "hib": True, "dec": 1, "unit": "%", "showValue": True}],
        "defaultMin": DEFAULT_MIN,
        "refMinPA": ref_min_pa,
        "days": days_list,
        "dayFields": {"H": HITTER_DAY, "P": PITCHER_DAY},
        "pullLine": PULL_LINE,
        "hitterWeights": HITTER_SCORE_WEIGHTS,
        "pitcherWeights": PITCHER_SCORE_WEIGHTS,
        "hitterHeadline": {"key": "xwoba", "label": "xwOBA", "hib": True, "unit": ""},
        "hitterCard": [{"group": grp, "metrics": [{"key": k, "label": l, "hib": h, "dec": dc, "unit": u} for k, l, h, dc, u in ms]}
                       for grp, ms in HITTER_CARD],
        "hitterCardLeft": HITTER_CARD_LEFT,
        "hitterCardRules": HITTER_CARD_RULES,
        "hitterSub": {k: [{"key": kk, "label": l, "hib": h, "dec": dc, "unit": u} for kk, l, h, dc, u in v] for k, v in HITTER_SUB.items()},
        "airNoPU": True,          # Air% (season values and day rows) excludes popups
        "pitcherCard": [{"group": grp, "metrics": [{"key": k, "label": l, "hib": h, "dec": dc, "unit": u} for k, l, h, dc, u in ms]}
                        for grp, ms in PITCHER_CARD],
        "pitcherCardLeft": PITCHER_CARD_LEFT,
        "pitcherCardFold": PITCHER_CARD_FOLD,
        "pitcherSub": {k: [{"key": kk, "label": l, "hib": h, "dec": dc, "unit": u} for kk, l, h, dc, u in v] for k, v in PITCHER_SUB.items()},
        "consts": consts,
        "lgEras": league_eras(),   # each finished season's league ERA, to put a player's stored past-season ERA and SIERA on this season's scale
        "arsenalFields": STUFF_ARSENAL, "arsDayFields": ARS_DAY,
        "scoreNote": {
            "H": "xwOBA (Statcast expected wOBA from exit velocity and launch angle); the full season uses Savant's "
                 "published number, date windows and splits rebuild it from pitch-level data to within about .001",
            "blend": "wOBA percentile blend (Formula 1): 40.5% Barrel, 17.2% O-Contact, 16.9% Z-Contact, "
                     "11.6% Avg EV, 9.0% Z-minus-O Swing, 4.5% O-Swing (flipped), 0.2% Pull Air — re-ranked as a percentile",
            "P": "SIERA, lowest first",
        },
    }
    out = {"meta": meta, "players": hitters + pitchers}
    (HERE / "data.js").write_text("window.DRAFT_DATA = " + json.dumps(out, separators=(",", ":")) + ";\n")
    # game-by-game split rows, loaded by the page only when a date window or split is chosen
    pit_ids = {q["id"] for q in pitchers}
    days_out = {**{f"H{k}": v for k, v in days_h.items() if any(h["id"] == k for h in hitters)},
                **{f"P{k}": v for k, v in days_p.items() if k in pit_ids}}
    for k in pit_ids:
        games = people.get(k, {}).get("games") or []
        days_out[f"P{k}:er"] = [[days[dt], home, er] for dt, home, er in games if dt in days]
    try:
        write_arsenal_days(f"mlb-{SEASON}", {k: v for k, v in arsenal_daily(d, days).items() if k in pit_ids})
    except Exception as e:                                  # noqa: BLE001 — the per-day arsenal is a nicety; the table then stays season-long
        log(f"  !! arsenal by day skipped: {type(e).__name__}: {e}")
    # one file a side (20 Oct 2026, the speed pass): a hitters' window or split loads days-h.js, a pitchers' days-p.js (the :er rows ride
    # with the pitchers), and only a page that needs both (home) takes both; each merges into window.DRAFT_DAYS
    for side, name in (("H", "days-h.js"), ("P", "days-p.js")):
        part = {k: v for k, v in days_out.items() if k[0] == side}
        (HERE / name).write_text("window.DRAFT_DAYS = window.DRAFT_DAYS || {};\nObject.assign(window.DRAFT_DAYS, "
                                 + json.dumps(part, separators=(",", ":")) + ");\n")
    (HERE / "days.js").unlink(missing_ok=True)                 # the one file it was until then
    log(f"    data.js {(HERE / 'data.js').stat().st_size / 1e6:.1f} MB, days-h.js {(HERE / 'days-h.js').stat().st_size / 1e6:.1f} MB, "
        f"days-p.js {(HERE / 'days-p.js').stat().st_size / 1e6:.1f} MB")
    log(f"OK  {len(hitters)} hitters, {len(pitchers)} pitchers -> data.js  ({time.time()-t0:.0f}s)")


if __name__ == "__main__":
    main()
