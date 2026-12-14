"""Build regular-season xwOBA at 150+ PA from the same season's pitches.
The site ships integer billionths to avoid rounding before the final display.
"""

from pathlib import Path
import math, json
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
if HERE.name == "tools":
    HERE = HERE.parent
D = "whf osw zsw zcon ocon fcon ev90 strk zsn".split()
A = "adjIn adjOut adjWhiff adjFoul adjMiss shadow heart challenge protect discipline fastmiss softmiss start adjChaseTwo adjZTwo deep foulP adjFair".split()
C = "ev90 evfb evld evgb gb pu ld pfb gbp ldp pullp oppo spd left pull_air lift pull_side run ev hh brl brfb brld maxev ss".split()
T = "scatter avgla avgpull spread pullair pulledhard flush margin hardspread top airside".split()
H = "left avgpull avgla pullp oppo ev90 gb pu osw zsw whf adjIn adjOut adjWhiff heart shadow start fastmiss softmiss deep discipline protect fcon".split()


def contact(d):
    b = d[
        (d.type == "X")
        & (d.game_type == "R")
        & d.launch_speed.notna()
        & d.launch_angle.notna()
        & ~d.events.isin(["sac_bunt", "catcher_interf", "truncated_pa"])
    ]
    ev = b.launch_speed
    la = b.launch_angle
    pull = np.degrees(np.arctan2(b.hc_x - 125.42, 198.27 - b.hc_y)) * np.where(
        b.stand == "R", -1, 1
    )
    pull = pull.where(pull.abs() <= 50)
    air = la.between(10, 45)
    hard = ev >= 95
    # Smooth credit for high EV over a broad band of useful angles.
    lift = np.exp(-0.5 * ((la - 23) / 16) ** 2)
    q = pd.DataFrame(
        dict(
            year=b.game_year,
            id=b.batter,
            avgla=la,
            scatter=la,
            avgpull=pull,
            spread=pull,
            airborne=air,
            pullair=(air & (pull > 15)),
            pulledhard=(air & hard & (pull > 15)),
            flush=ev.clip(80, 115).sub(80) * lift,
            margin=(ev - 95).clip(lower=0),
            oppohard=(hard & air & (pull < -15)),
            hardangle=la.where(hard),
            hardspread=la.where(hard),
            core=la.between(5, 30),
            evhard=ev.where(air),
            even=ev,
            top=ev,
            gbEV=ev.where(la < 5),
            airside=pull.where(air),
        )
    )
    funcs = {c: "mean" for c in q.columns[2:]}
    for c in ["scatter", "spread", "hardspread"]:
        funcs[c] = "std"
    funcs["even"] = "std"
    g = q.groupby(["year", "id"])
    out = g.agg(funcs)
    out["top"] = g.top.quantile(0.75)
    return out.reset_index()


def process(d):
    d = d[
        ~d.description.isin(
            ["intent_ball", "pitchout", "automatic_ball", "automatic_strike"]
        )
        & d.plate_x.notna()
        & d.plate_z.notna()
        & d.release_speed.notna()
        & d.sz_top.gt(d.sz_bot)
    ].copy()
    x = d.plate_x.to_numpy() * np.where(d.stand == "R", -1, 1)
    z = 2 * ((d.plate_z - d.sz_bot) / (d.sz_top - d.sz_bot)).to_numpy() - 1
    dist = np.maximum(abs(x) / 0.83, abs(z))
    ds = np.digitize(dist, [0.62, 0.88, 1.06, 1.25, 1.5, 1.8])
    side = np.where(
        abs(x) / 0.83 > abs(z), np.where(x > 0, 0, 1), np.where(z > 0, 2, 3)
    )
    count = (d.strikes * 4 + d.balls).to_numpy()
    group = np.select(
        [
            d.pitch_type.isin(["FF", "SI", "FC", "FA"]),
            d.pitch_type.isin(["CH", "FS", "FO", "SC"]),
        ],
        [0, 1],
        default=2,
    )
    speed = (d.release_speed.to_numpy() > np.choose(group, [94, 86, 84])).astype(int)
    same = (d.stand == d.p_throws).to_numpy().astype(int)
    tid = (ds * 4 + side) * 12 + count
    adv = ((tid * 3 + group) * 2 + speed) * 2 + same
    wh = d.description.isin(
        [
            "swinging_strike",
            "swinging_strike_blocked",
            "foul_tip",
            "missed_bunt",
            "bunt_foul_tip",
        ]
    ).to_numpy()
    fo = d.description.isin(["foul", "foul_bunt"]).to_numpy()
    bip = d.type.eq("X").to_numpy()
    sw = wh | fo | bip

    def residual(y, eligible):
        def avg(keys):
            n = np.bincount(keys, weights=eligible)
            return (np.bincount(keys, weights=y * eligible)[keys], n[keys])

        t, m = avg(tid)
        u, n = avg(adv)
        expect = (u + 40 * (t + 5 * y[eligible].mean()) / (m + 5)) / (n + 40)
        return np.where(eligible, y - expect, np.nan)

    allp = sw | ~sw
    dsw = residual(sw, allp)
    dw = residual(wh, sw)
    df = residual(fo, fo | bip)
    tw = d.strikes.to_numpy() == 2
    strike = d.type.eq("S").to_numpy() | bip
    g = pd.DataFrame(
        dict(
            id=d.batter,
            year=d.game_year,
            adjIn=np.where(ds < 3, dsw, np.nan),
            adjOut=np.where(ds >= 3, dsw, np.nan),
            adjWhiff=dw,
            adjFoul=df,
            adjMiss=residual(wh, allp),
            shadow=np.where((ds >= 1) & (ds < 4), dsw, np.nan),
            heart=np.where(ds == 0, dsw, np.nan),
            challenge=np.where(tw, dsw, np.nan),
            protect=np.where(tw, dw, np.nan),
            discipline=np.where(~tw, dsw * np.where(ds < 3, 1, -1), np.nan),
            twoFoul=np.where(tw, df, np.nan),
            pitchStrike=residual(strike, allp),
            edgeTake=np.where(~sw & (ds >= 1) & (ds < 4), strike.astype(float), np.nan),
            foul=np.where(sw, fo.astype(float), np.nan),
            fastmiss=np.where(group == 0, dw, np.nan),
            softmiss=np.where(group != 0, dw, np.nan),
            start=np.where(count == 0, dsw, np.nan),
            adjChaseTwo=np.where((ds >= 3) & tw, dsw, np.nan),
            adjZTwo=np.where((ds < 3) & tw, dsw, np.nan),
            deep=np.where((ds >= 4), dsw, np.nan),
            highIn=np.where((x > 1.1) & (abs(z) < 1.6), 1.0, 0.0),
            pullInside=np.where(bip & (abs(x) < 1.5), x, np.nan),
            foulP=residual(fo, allp),
            adjFair=residual(bip, allp),
            take=residual(strike, ~sw),
            swingMiss=wh,
        )
    )
    return g.groupby(["year", "id"]).mean().reset_index()


PARK_CODES = [
    "ATH",
    "ATL",
    "AZ",
    "BAL",
    "BOS",
    "CHC",
    "CIN",
    "CLE",
    "COL",
    "CWS",
    "DET",
    "HOU",
    "KC",
    "LAA",
    "LAD",
    "MIA",
    "MIL",
    "MIN",
    "NYM",
    "NYY",
    "PHI",
    "PIT",
    "SD",
    "SEA",
    "SF",
    "STL",
    "TB",
    "TEX",
    "TOR",
    "WSH",
]
PARK_ALIAS = {"OAK": "ATH"}
_PARKS = None


def load_parks() -> dict | None:
    """the park table from hist/parks.js (None when it isn't there — then no park fields are written)"""
    global _PARKS
    if _PARKS is None:
        f = HERE / "hist" / "parks.js"
        try:
            _PARKS = (
                json.loads(f.read_text().split(" = ", 1)[1].strip().rstrip(";"))
                if f.exists()
                else False
            )
        except (ValueError, IndexError):
            _PARKS = False
    return _PARKS or None


def park_factor(parks: dict, code: str, year: int, side: str):
    """[hr, bab, xb, k, bb] for that park that season and batter side, or None (the latest season the venue has when the year is past it)"""
    ven = code
    for a, b, v in parks.get("venue", {}).get(code, []):
        if a <= year <= b:
            ven = v
            break
    Y = parks.get("f", {}).get(ven)
    if not Y:
        return None
    ys = sorted(int(k) for k in Y)
    yy = (
        year
        if str(year) in Y
        else (max(z for z in ys if z <= year) if any(z <= year for z in ys) else ys[0])
    )
    return Y[str(yy)].get(side)


def park_venue(parks: dict, code: str, year: int) -> str:
    """the venue key (a park in one configuration) for a club's code that season"""
    for a, b, v in parks.get("venue", {}).get(code, []):
        if a <= year <= b:
            return v
    return code


def park_cells(d: pd.DataFrame, year: int) -> pd.DataFrame:
    """Park-minus-neutral expectation for homers, other hits and non-HR bases per batted ball."""
    parks = load_parks()
    d["pkh"] = 0.0
    d["pkb"] = 0.0
    d["pkx"] = 0.0
    C = (parks or {}).get("cells")
    if not C or "pk" not in d.columns or "mixc" not in d.columns:
        return d
    edges = parks.get("edges") or [85, 92, 97, 102, 106]
    on = d["pk"].ge(0) & d["mixc"].ge(0) & d["mixc"].le(7)
    if not on.any():
        return d
    sub = d.loc[on]
    ev_ = pd.to_numeric(sub["launch_speed"], errors="coerce")
    band = np.where(
        ev_.notna(),
        np.searchsorted(edges, ev_.fillna(0).to_numpy(), side="right"),
        len(edges) + 1,
    )
    ven = {i: park_venue(parks, c, year) for i, c in enumerate(PARK_CODES)}
    # neutral = that season's league-average park: the cells pool a venue's seasons, so each season's mean cell value per typed ball in play
    # (the table's "centre"; the latest season's for one it doesn't have) comes off every ball, and a season's park effects sum to zero
    cen = parks.get("centre") or {}
    c0 = cen.get(str(year)) or (cen[max(cen, key=int)] if cen else [0.0, 0.0, 0.0])
    out = np.zeros((len(sub), 3))
    for j, (pk, side, bk, bd) in enumerate(
        zip(sub["pk"].to_numpy(), sub["stand"].to_numpy(), sub["mixc"].to_numpy(), band)
    ):
        cell = C.get(ven[int(pk)], {}).get(side, {}).get(str(int(bk)))
        if cell and cell[int(bd)]:
            out[j] = cell[int(bd)]
    out -= np.array(c0)
    d.loc[on, "pkh"] = out[:, 0]
    d.loc[on, "pkb"] = out[:, 1]
    d.loc[on, "pkx"] = out[:, 2]
    return d


def park_exposure(x, y):
    p = x[x.events.notna() & ~x.events.isin(["", "truncated_pa"])].copy()
    p["pk"] = (
        p.home_team.replace(PARK_ALIAS)
        .map({c: i for i, c in enumerate(PARK_CODES)})
        .fillna(-1)
        .astype(int)
    )
    angle = np.degrees(np.arctan2(p.hc_x - 125.42, 198.27 - p.hc_y)) * np.where(
        p.stand == "R", -1, 1
    )
    direction = np.select([angle > 16, angle < -16], [0, 2], default=1)
    p["mixc"] = np.select(
        [
            p.bb_type == "ground_ball",
            p.bb_type == "popup",
            (p.bb_type == "line_drive") & angle.notna(),
            (p.bb_type == "fly_ball") & angle.notna(),
        ],
        [0, 1, 2 + direction, 5 + direction],
        default=-1,
    )
    p = park_cells(p, y)
    pts = load_parks()
    effects = {
        (i, h): park_factor(pts, c, y, h)
        for i, c in enumerate(PARK_CODES)
        for h in ["L", "R"]
    }
    pk = np.array([effects.get(k) or [0] * 5 for k in zip(p.pk, p.stand)], dtype=float)
    p["pkk"] = pk[:, 3]
    p["pkbb"] = pk[:, 4]
    p["balls"] = p.type.eq("X")
    res = p.groupby("batter")[["balls", "pkh", "pkb", "pkx", "pkk", "pkbb"]].sum()
    res["pa"] = p.groupby("batter").size()
    res["pkk"] /= res.pa
    res["pkbb"] /= res.pa
    return res.rename_axis("id").reset_index()


def share(v):
    return 100 * v[0] / sum(v) if v and sum(v) else None


def prepare(records, raw):
    d = raw[raw.game_type == "R"].drop_duplicates(
        ["game_pk", "at_bat_number", "pitch_number"]
    )
    if d.game_year.nunique() != 1:
        raise ValueError("Supply a single year")
    y = int(d.game_year.iloc[0])
    if not load_parks():
        raise ValueError("Missing site/hist/parks.js")
    lines = []
    for p in records:
        if p["type"] != "H" or p["pa"] < 150:
            continue
        ctx = p["ctx"]
        mix = ctx["mix"]
        v = dict(
            year=y,
            id=p["id"],
            name=p["name"],
            pa=p["pa"],
            bbe=sum(mix),
            hbp=ctx["HBP"] / p["pa"],
        )
        v.update(
            {
                k: p["m"].get(k)
                for k in D + C
                if k not in ["pull_air", "lift", "pull_side", "run"]
            }
        )
        v.update(
            pfb=share(mix[5:8]),
            ldp=share(mix[2:5]),
            gbp=share(ctx["gbdir"]),
            left={"L": 1, "S": 0.7}.get(p["bats"], 0),
        )
        lines.append(v)
    data = pd.DataFrame(lines).sort_values("id")
    t = contact(d)
    a = process(d)
    pk = park_exposure(d, y)
    den = pk.balls
    pk = pk.assign(dhr=pk.pkh / den, dhit=pk.pkb / den, dbase=pk.pkx / den)
    for group, cols in [
        (t, ["year", "id"] + T),
        (a, ["year", "id"] + A),
        (pk, ["id", "pkk", "pkbb", "dhr", "dhit", "dbase"]),
    ]:
        data = data.merge(group[cols], how="left", validate="1:1")
    if data.dhr.isna().any():
        raise ValueError("Missing player exposure")
    return data


KEYS = ["K", "BB", "H", "HR", "BAB", "XB"]
PRIOR = [200, 100, 350, 50, 75, 50]


def center(m):
    return m - m.mean(axis=0)


def bound(m):
    m = m.copy()
    m[:, :5] = np.clip(m[:, :5], 0, 1)
    m[:, 5] = np.clip(m[:, 5], 1, 2)
    if np.any(m[:, :3].sum(axis=1) > 1):
        raise ValueError("Noncontact rate exceeds 100%")
    if not np.isfinite(m).all():
        raise ValueError("Nonfinite input")
    return m


def value(m):
    k, b, h, r, p, x = m.T
    return (
        0.69 * b
        + 0.72 * h
        + (1 - k - b - h) * (2.03 * r + (1 - r) * p * (0.88 + 0.37 * (x - 1)))
    )


def features(m):
    x = center(m.select_dtypes(include="number")).fillna(0)
    x["pull_air"] = x.evfb * x.pfb
    x["lift"] = -x.ev90 * x.gb
    x["pull_side"] = x.left * x.gbp
    x["run"] = x.spd * x.gb
    x = center(x)
    return x


def rates(m, context, coef, prior=PRIOR, hbp="expected"):
    if m.year.nunique() != 1 or m.id.duplicated().any():
        raise ValueError("Pass one season with one record per player")
    if len(m) < 2 or (m.pa <= 0).any() or (m.bbe <= 0).any():
        raise ValueError("A reference pool with positive PA and BBE is required")
    base = np.array([context[k] for k in KEYS])
    x = features(m)
    parts = []
    for j, k in enumerate(KEYS):
        n = m.pa.to_numpy() if j < 3 else m.bbe.to_numpy()
        rel = n / (n + prior[j])
        if k == "H" and hbp != "expected":
            if hbp == "average":
                diff = np.zeros(len(m))
            elif hbp == "observed":
                diff = (m.hbp.to_numpy() - base[j]) * rel
            else:
                raise ValueError("Unknown HBP mode")
        else:
            w = coef[k]
            dev = x[list(w)].to_numpy() @ np.array(list(w.values()))
            anchor = 420 if j < 3 else 275
            diff = dev * rel * (anchor + prior[j]) / anchor
        parts.append(base[j] + center(diff))
    return bound(np.column_stack(parts))


def park_rates(v, m):
    # Adjust expected counts per batted ball, without using the batter's hit totals.
    k, b, h, r, p, x = v.T
    nonhr = (1 - r) * p
    hr = np.clip(r + m.dhr.to_numpy(), 0, 1 - 1e-8)
    hits = np.clip(nonhr + m.dhit.to_numpy(), 1e-9, 1 - hr)
    total = nonhr * x + m.dbase.to_numpy()
    return bound(
        np.column_stack(
            [k + m.pkk / 100, b + m.pkbb / 100, h, hr, hits / (1 - hr), total / hits]
        )
    )


def shares(v, baseline):
    # Exact order-independent attribution across all six components.
    n = len(KEYS)
    z = [
        value(np.where([(b >> i) & 1 for i in range(n)], v, baseline))
        for b in range(2**n)
    ]
    s = np.zeros_like(v)
    for i in range(n):
        for b in range(2**n):
            if not (b >> i) & 1:
                s[:, i] += (z[b | (1 << i)] - z[b]) / (
                    n * math.comb(n - 1, b.bit_count())
                )
    np.testing.assert_allclose(s.sum(axis=1), z[-1] - z[0], atol=1e-12)
    return z[0], s


def ground(m):
    return 0.00045 * center(m.gb.to_numpy())


def score(m, context, coef, hbp="expected"):
    v = rates(m, context, coef, hbp=hbp)
    neutral = value(v) + ground(m)
    off = context["woba"] - neutral.mean()
    park = value(park_rates(v, m)) + ground(m)
    base, ss = shares(v, np.array([context[k] for k in KEYS]))
    q = m[["year", "id", "name", "pa"]].reset_index(drop=True).copy()
    q["neutral"] = neutral + off
    q["park_delta"] = park - neutral
    q["inclusive"] = park + off
    q["league_start"] = base + off
    for i, k in enumerate(KEYS):
        q[k + "_step"] = ss[:, i]
    for i, k in enumerate(KEYS):
        q["x" + k] = v[:, i]
    q["GB_step"] = ground(m)
    q["GB_rate"] = m.gb.to_numpy() / 100
    np.testing.assert_allclose(
        q.league_start + q.filter(regex="_step$").sum(axis=1), q.neutral, atol=1e-12
    )
    return q


WEIGHTS = {
    "K": {
        "whf": 0.0009832519820629564,
        "osw": -9.465244486636816e-05,
        "zsw": -0.00032019978222626446,
        "zcon": -0.0007016301028117333,
        "ocon": -0.0009119941125807937,
        "fcon": 0.0010809906712867245,
        "ev90": 0.0011953283194736453,
        "strk": 0.0018183621570933633,
        "zsn": -0.0006410186541315783,
        "adjIn": -0.0327683934511903,
        "adjOut": 0.026091878769827565,
        "adjWhiff": 0.05667226582257566,
        "adjFoul": 0.13247383207989846,
        "adjMiss": 0.11856764381996736,
        "shadow": -0.0053863010203698955,
        "heart": -0.04121835585541965,
        "challenge": -0.019346827495096194,
        "protect": 0.11756488863104819,
        "discipline": -0.05136608369726769,
        "fastmiss": 0.06722362029028936,
        "softmiss": 0.048679653620864884,
        "start": -0.02287647716408402,
        "adjChaseTwo": 0.01335664355444014,
        "adjZTwo": -0.18053503108445354,
        "deep": 0.025581506035562855,
        "foulP": 0.0045165141856755185,
        "adjFair": -0.13022896683870314,
    },
    "BB": {
        "whf": -0.00018742751610070936,
        "osw": -0.0009448063401279928,
        "zsw": -0.0003718628770370643,
        "zcon": -0.00020263972386072465,
        "ocon": 0.00011482652170974889,
        "fcon": 0.0007844888773792179,
        "ev90": 0.0009094731056632285,
        "strk": -0.0027295209371278636,
        "zsn": -0.0007776199282477583,
        "adjIn": -0.027708177122508955,
        "adjOut": -0.025408655700615953,
        "adjWhiff": 0.014020085180221428,
        "adjFoul": 0.017318226527224482,
        "adjMiss": -0.02830151231241087,
        "shadow": -0.025673246039008907,
        "heart": 0.0065616772868030086,
        "challenge": 0.007620315086955652,
        "protect": -0.020591080587914846,
        "discipline": 0.01698208350816933,
        "fastmiss": 0.0029941958804797475,
        "softmiss": 0.009541462689993754,
        "start": 0.05725959874721231,
        "adjChaseTwo": -0.000893408584142456,
        "adjZTwo": 0.026031994874278753,
        "deep": -0.03781630852863926,
        "foulP": -0.04083573032830586,
        "adjFair": -0.06570673801010482,
    },
    "HR": {
        "ev90": 0.0009139561146840306,
        "evfb": 0.000628030597054813,
        "evld": 6.968323452520433e-05,
        "evgb": -0.0007980741920433335,
        "gb": -0.0002620806961795109,
        "pu": 7.516750424212381e-05,
        "ld": -0.0004468490532808177,
        "pfb": -6.34519756818167e-05,
        "gbp": 0.00013472526793361907,
        "ldp": 0.00012200100407584136,
        "pullp": 1.0241122272011102e-05,
        "oppo": -0.000229777646219993,
        "spd": -0.00044825837225212614,
        "left": 0.0004377049203962681,
        "pull_air": 1.9937842097354246e-06,
        "lift": 4.772859484490797e-05,
        "pull_side": -0.00010242735756365772,
        "run": 3.589299095637351e-05,
        "ev": 0.0004598430562793151,
        "hh": 9.865785383590117e-05,
        "brl": 0.0004255667952948602,
        "brfb": -5.485117423704311e-05,
        "brld": 0.0003724037911527863,
        "maxev": 0.00024541333342328105,
        "ss": -7.930584168640048e-05,
        "scatter": 0.00023159543118506467,
        "avgla": 0.0006469570184246961,
        "avgpull": -0.00020624179394631821,
        "spread": 0.00028236011021152215,
        "pullair": 0.02374695064825247,
        "pulledhard": 0.00038379375828998734,
        "flush": 0.0013379240806118665,
        "margin": 0.0030264149830021006,
        "hardspread": 0.0011069722922208824,
        "top": 0.00024031115160029888,
        "airside": -0.00016117246548206469,
        "whf": 5.7135242507313344e-05,
        "osw": -8.008667662238361e-06,
        "zsw": -3.248617445189271e-05,
        "zcon": -7.634622093501734e-05,
        "ocon": -3.0583800753346657e-06,
        "fcon": 0.000130320555054271,
        "strk": -0.0001213847580426299,
        "zsn": -0.00016297828426625912,
    },
    "BAB": {
        "ev90": -0.00016434617620257906,
        "evfb": 7.129381399247291e-05,
        "evld": 0.0003922079008065446,
        "evgb": -7.935937251297588e-05,
        "gb": 0.00043956526690017747,
        "pu": -0.000502485340210716,
        "ld": 0.00048590277488176495,
        "pfb": -0.00026257345001908905,
        "gbp": -8.596426590284342e-05,
        "ldp": 0.00015577892577327252,
        "pullp": -0.00028705307808465854,
        "oppo": 0.00021921506568688782,
        "spd": 0.005538139432189596,
        "left": -0.002745071724448131,
        "pull_air": -9.609188905727285e-05,
        "lift": -4.495448250885977e-05,
        "pull_side": -0.0002052037717398499,
        "run": 5.704832223070825e-05,
        "ev": 6.8350617949320235e-06,
        "hh": 0.00016617214358786677,
        "brl": 0.0005681812643358597,
        "brfb": 0.00021847925862237682,
        "brld": 0.00010224164503248459,
        "maxev": 7.373014203090776e-05,
        "ss": 0.00040222201263225265,
        "scatter": -0.001792975332318768,
        "avgla": -0.0007598618007317414,
        "avgpull": -0.00030548280037307976,
        "spread": 0.001986352215273107,
        "pullair": -0.015973695809169318,
        "pulledhard": -0.06513840592089254,
        "flush": 0.0015792083345613625,
        "margin": 0.00071212269626704,
        "hardspread": 0.0008110422361345971,
        "top": -0.0004750650857005788,
        "airside": 6.865346908416778e-05,
        "whf": -5.1268664935659164e-05,
        "osw": 7.50172305394276e-05,
        "zsw": 6.957614580245019e-05,
        "zcon": 8.551782421468003e-05,
        "ocon": 0.0001176153608192501,
        "fcon": 0.0003280273762563445,
        "strk": 5.693044085968306e-05,
        "zsn": 2.0504345690679655e-07,
    },
    "XB": {
        "ev90": 0.00045473846983290695,
        "evfb": 0.000332514656253895,
        "evld": 7.030675812215753e-06,
        "evgb": -0.00021387081028689992,
        "gb": -0.0009135169042095524,
        "pu": 0.000625176624962195,
        "ld": 8.978944093871789e-05,
        "pfb": -0.00030681110743815433,
        "gbp": -6.7167631109928006e-06,
        "ldp": 0.000259276647471139,
        "pullp": 0.00030347094654833214,
        "oppo": -0.00037760750977488525,
        "spd": 0.012987231014377595,
        "left": 0.02096102057421555,
        "pull_air": -2.850966792093224e-05,
        "lift": -5.4100964935816756e-05,
        "pull_side": 1.3605211413652648e-05,
        "run": -0.0002284693260012733,
        "ev": -0.0009432490381476061,
        "hh": 0.0007045200541569774,
        "brl": 0.00045634624783671865,
        "brfb": -8.618516739365864e-05,
        "brld": 4.2254089840446164e-05,
        "maxev": 0.0009424338328154828,
        "ss": -0.00047176883039543467,
        "scatter": 0.0002106074370383367,
        "avgla": 0.0009034727445056838,
        "avgpull": 2.2629692236378214e-05,
        "spread": 0.0008250391098404068,
        "pullair": -0.020775618573813128,
        "pulledhard": 0.033603406280851414,
        "flush": 0.0010677716714641986,
        "margin": -0.0004965575520873553,
        "hardspread": 0.00010443640179421624,
        "top": 0.0004686640366244922,
        "airside": 0.0005890874436060452,
        "whf": 3.205889875771846e-05,
        "osw": -0.00019245003879803614,
        "zsw": -0.0002937071798834413,
        "zcon": 0.00011359307427298804,
        "ocon": 2.867256934959323e-05,
        "fcon": 0.0005580419706728049,
        "strk": 0.0006407858994993556,
        "zsn": -1.262580740387674e-05,
    },
    "H": {
        "left": -0.0021345281245001425,
        "avgpull": 8.2531824305471e-05,
        "avgla": 5.573441922673073e-05,
        "pullp": 7.547288373845892e-05,
        "oppo": -7.21502913203801e-06,
        "ev90": -6.39596225009879e-05,
        "gb": 9.585046269755446e-05,
        "pu": 5.8176714253925766e-05,
        "osw": 1.4447467203970756e-05,
        "zsw": 3.3801149308501655e-07,
        "whf": 2.239083392164469e-05,
        "adjIn": -0.0009378903710817978,
        "adjOut": -0.003673445943594402,
        "adjWhiff": -0.004341492679252611,
        "heart": -0.0046787920198553545,
        "shadow": 0.000799302942039942,
        "start": -0.0007076873575836113,
        "fastmiss": -0.004254147500673997,
        "softmiss": -0.0011910033640719735,
        "deep": -0.004495116845102352,
        "discipline": 0.007069214760313023,
        "protect": -0.0030851264278046317,
        "fcon": 0.00038901004320235355,
    },
}


def refresh(pitches, hitters, year):
    eligible = [p for p in hitters if p["pa"] >= 150]
    path = HERE / "hist" / "xw-skills.js"
    pack = json.loads(path.read_text().split("=", 1)[1].strip().rstrip(";"))
    key = str(year)
    if len(eligible) < 2:
        pack["years"][key] = {}
    else:
        d = pitches.assign(game_year=year)
        m = prepare(eligible, d)
        league = pack["league"]
        if key not in league:
            # Starting values for a new season until its league rates are calibrated.
            prior = sorted(k for k in league if int(k) < year)[-3:]
            league[key] = {
                k: float(np.mean([league[y][k] for y in prior]))
                for k in league[prior[-1]]
            }
        out = ball_score(m, league[key], d)
        pack["years"][key] = pack_season(out)
    path.write_text(
        "window.XW_SKILLS="
        + json.dumps(pack, separators=(",", ":"), allow_nan=False)
        + ";\n"
    )

def tracked_contact(d, m):
    mask = (d.type == "X") & (d.game_type == "R") & ~d.events.isin(
        ["sac_bunt", "catcher_interf", "truncated_pa"])
    b = d.loc[mask, ["batter","events","launch_speed","launch_angle","stand","hc_x","hc_y"]].copy()
    b = b.dropna(subset=["launch_angle","launch_speed"])
    b["right"] = (b.stand == "R").astype(int)
    b["pull"] = (np.degrees(np.arctan2(b.hc_x-125.42, 198.27-b.hc_y)) *
                 np.where(b.stand == "R", -1, 1)).clip(-48,48)
    b["speed"] = b.batter.map(m.set_index("id").spd).fillna(27.)
    return b


def predict_contact(b, path):
    """Portable histogram tree evaluation, including each missing-value branch."""
    model = json.loads(path.read_text())
    x = b[model["features"]].to_numpy(dtype=float).T
    pred = np.full(len(b), model["base"])
    # Process a vector of balls per node, with no runtime sklearn dependency.
    for tree in model["trees"]:
        stack = [(0, np.arange(len(b)))]
        while stack:
            idx, rows = stack.pop()
            node = tree[idx]
            if len(node) == 1:
                pred[rows] += node[0]
                continue
            col, threshold, left, right, missing_left = node
            vals = x[col, rows]
            go_left = vals <= threshold
            if missing_left:
                go_left |= np.isnan(vals)
            stack.extend(((left, rows[go_left]), (right, rows[~go_left])))
    return pred.clip(0, 2.03)


def ball_score(m, context, pitches):
    """Single-season expected discipline times average value per tracked ball."""
    year = int(m.year.iloc[0])
    b = tracked_contact(pitches, m)
    folder = HERE / "tools" / "directional"
    vintage = max(int(p.stem) for p in folder.glob("*.json")
                  if p.stem.isdigit() and int(p.stem) <= year)
    for suffix in ["", "-plain"]:
        b["contact"+suffix] = predict_contact(b, folder / f"{vintage}{suffix}.json")
    g = b.groupby("batter")
    n = m.id.map(g.size()).fillna(0).to_numpy()
    def average(col):
        return m.id.map(g[col].mean()).fillna(b[col].mean()).to_numpy()
    contact, plain = average("contact"), average("contact-plain")
    v = rates(m, context, WEIGHTS)
    k, bb, hp = v[:, :3].T
    def value(k, bb, hp, c):
        return .69*bb + .72*hp + (1-k-bb-hp)*c
    raw = value(k, bb, hp, contact)
    # Neutral league anchor. Convert park changes in non-HR hits and bases
    # to values using .88 per single and .37 per additional base.
    off = context["woba"] - raw.mean()
    pc = contact + 2.03*m.dhr.to_numpy() + .51*m.dhit.to_numpy() + .37*m.dbase.to_numpy()
    park = value(k + m.pkk.to_numpy()/100, bb + m.pkbb.to_numpy()/100, hp, pc)
    # Split the interaction between contact and opportunities evenly.
    avg_c = (contact + contact.mean())/2
    opp = 1 - k - bb - hp
    avg_opp = (opp + opp.mean())/2
    delta = contact - plain
    q = m[["year","id","name","pa"]].reset_index(drop=True).copy()
    q["neutral"], q["inclusive"] = raw+off, park+off
    q["league_start"] = value(k.mean(), bb.mean(), hp.mean(), contact.mean()) + off
    q["xK"], q["xBB"], q["xH"] = k, bb, hp
    q["contact"], q["plain"], q["tracked"] = contact, plain, n
    q["xBAB"] = v[:,4]  # separate xBABIP tab only
    q["K_step"] = -center(k)*avg_c
    q["BB_step"] = center(bb)*(.69-avg_c)
    q["H_step"] = center(hp)*(.72-avg_c)
    q["quality_step"] = center(plain)*avg_opp
    q["direction_step"] = center(delta)*avg_opp
    np.testing.assert_allclose(q.league_start + q.filter(regex="_step$").sum(axis=1),
                               q.neutral, atol=1e-12)
    return q


FIELDS = ("neutral inclusive league_start xK xBB xH contact xBAB plain "
          "K_step BB_step H_step quality_step direction_step tracked").split()


def pack_season(out):
    return {str(r.id): [int(r.pa)] + [round(getattr(r, k)*1e9) for k in FIELDS]
            for r in out.itertuples()}
