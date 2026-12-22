# Sean's Site — how it is built, where the numbers come from, and how to change it

Live: **https://seanvarg13.github.io/** · repo: `seanvarg13/seanvarg13.github.io`

A fantasy-baseball site Sean built for himself: percentile cards for every hitter and pitcher, leaderboards,
a draft board, a fantasy-points page, and a Baseball-Savant-style player page. He reads it on his phone from
the hosted copy, so **anything that is not published does not exist for him**.

This file is for whoever picks the work up. Read it before changing anything.

---

## 1. The one thing to understand first

This repo is **two things at once**:

1. **The published site.** `index.html`, `app.js`, `styles.css`, `data.js`, `days-h.js`, `days-p.js`, `fantasy.js`, `hist/*.js`
   at the repo root are what GitHub Pages serves. They are *build output* mirrored from a Mac.
2. **A mirror of the build scripts**, under `tools/`. Those are the real source of the data pipeline.

**The daily update is moving to GitHub Actions** so it runs whether or not the Mac is on:
`.github/workflows/daily.yml` runs `tools/cloud_daily.py` at 4:45 New York time — the same build scripts from
`tools/`, the same steps as the Mac's `daily_update.py`, published as a plain commit on top of `main` (never a
force-push), with the download caches kept between runs. GitHub starts scheduled runs late on busy mornings (hours, sometimes), so the workflow has backup times
through the morning and each scheduled run only goes if it is past 4:40 in New York and MLB's schedule shows a game finished
since one of the site's files last built (`tools/whats_new.py`, 20 Oct 2026; until then the test was `data.js` not being through
yesterday, which after the regular season rebuilt everything every morning — see §8). **That still wasn't enough** (27-28 Sep 2026: no scheduled run started before 10 am), so the real trigger is an
**outside timer**: cron-job.org POSTs a `workflow_dispatch` with `auto=1` (Sean's fine-grained token,
Actions read/write on this repo only, lives there, not here); `auto=1` makes a manual run ask the same "already live?"
question as a scheduled one. **It fires at 08:15 UTC** (4:15 New York in summer, 3:15 in winter, not the 4:45 it was meant to), and the
gate's "too early before 4:40" turned every one of its runs away until 20 Oct 2026; an `auto=1` run now counts from 3:00 New York
(every night game is final and on Savant by then) while the scheduled runs keep 4:40, which is what lets only the right one of the
8:45 / 9:45 UTC pair through across daylight saving. A Claude routine ("Site daily update kick", 4:50) checks and kicks it too, in season only (15 Feb - 14 Nov; it fires February through November and does nothing the rest of that time, since 10 Dec 2026); GitHub's schedule stays as the last backup. **The stale-checkout guard** (8 Oct 2026): a run's checkout is main as it was when the run began, so a `tools/` script merged mid-run used to be ignored and its old output published (4 Oct's data.js, 7-8 Oct's career.js); `cloud_daily.py` now adopts main's copy of every build script before each step (`adopt_main_tools`, compile-checked) and, before each publish, re-runs every step of the run whose script or an import (`DEPS`: build_history → build_data, build_milb → both) changed on main after it ran — from the first stale step on, twice at most. `tools/cloud.json` is the switch: `{"daily": true}` =
the cloud publishes and the Mac's job and publisher stand down (they read the file from `main`); `false` = the Mac
publishes and the schedule does nothing (a manual run still works: Actions → Daily update → Run workflow, with
optional `steps`, `rescore` years and `dry`; `steps` defaults to `auto`, which builds only what has new games — name the steps,
e.g. `mlb,minors`, to rebuild them anyway). The directional models are not in the repo: the Mac's publisher
uploads `model-workspace/*.joblib` and `versions.json` (the Python + package versions they were pickled with) to the
repo's **`models` release**, which the workflow downloads and pins against. **Retraining can run in the cloud too**
(30 Sep 2026): Actions → Retrain models (`.github/workflows/retrain.yml`) fetches every regular-season PA 2015-now
(`tools/models/fetch_pa.py`, past seasons cached), trains `model3.py` / `model_bs.py` under the release's pinned versions
(`MODEL_DIR`, `ANCHOR`, and `MONO=1` for the "harder is never worse" constraint on exit velocity — tried 30 Sep 2026 and put
back the same evening: same-season r vs wOBA .818 against the old models' .854, next season a tie; the workflow's `restore`
input takes a `models-prev-<date>` tag, puts those models back and rescores, no training), keeps the replaced
files on a `models-prev-<date>` release, uploads the new ones with `versions.json` saying `trained.by: github-actions`,
and then, in the same job, rescores every past season and postseason and rebuilds this one (`cloud_daily.py --rescore …`, then `--steps mlb`) — its own concurrency group, since a scheduled backup arriving in the daily group cancelled a queued retrain (30 Sep 2026). The Mac's publisher (`upload_models`) no longer
pushes an older model back over a newer one on the release — it fetches the newer one instead (its own kept in
`model-workspace/prev-<time>/`) and only sends `versions.json` with a model of its own.

**The switch is on (25 Sep 2026)**: a dry run and a real run matched the Mac's build (same players, same league
constants, 99.5% of values identical — the rest Statcast corrections the Mac's cache predates), so GitHub Actions
publishes every morning and the Mac's job stands down. The Mac setup below is still how the models are retrained and
uploaded, and the fallback if the switch is ever set back to `false`.

### The round trip — how an edit you make here actually takes effect

```
    this repo (main)                     Sean's Mac
    tools/build_data.py    --pull-->     draft-site/build_data.py     (sync_tools.py, before every build)
                                              |
                                              | build_data.py / build_milb.py / ... write data.js, days-h/p.js, hist/
                                              v
    root *.js, index.html  <--push--     draft-site-deploy/           (publish_github.py, force-push to main)
    tools/*                <--push--     the same scripts, mirrored back
```

* `tools/sync_tools.py` runs **first** in the daily job and again at the top of every publish. It compares the
  repo's copy of each script with the Mac's, using `.tools-mirror.json` (the git blob sha of every file as of
  the last publish) as the base for a three-way decision:
  * repo == local → nothing to do
  * local == last published → **the repo moved on, so the repo's copy is adopted on the Mac**
  * repo == last published → the Mac moved on, keep it; the next publish pushes it
  * both moved → **keep the Mac's file**, drop the repo's copy in `logs/tools-conflicts/` and say so loudly
* A pulled `.py` must `compile()` before it is installed, and whatever it replaces is kept in
  `logs/tools-backup/<timestamp>/`. A broken edit pushed from here cannot take the 5:30 job down.
* It only ever touches the exact paths in `FILES` at the top of `tools/sync_tools.py`. Adding a script to the
  mirror means adding a line there.

**So: to change the data pipeline, edit the file under `tools/` and push it to `main`.** It is picked up at the
next daily run or the next publish. To change the *site*, see the warning below.

### Editing the front end from here

`app.js`, `styles.css` and `themes.js` at the repo root **round-trip like the scripts** (they are in `FILES` in
`tools/sync_tools.py`): the published copies are byte-for-byte the Mac's `draft-site/` copies, so an edit merged to
`main` here is adopted on the Mac at the next sync and published back unchanged. Same three-way rules, backups
and conflict handling as the scripts; a `.js`/`.css` must be text and at least half the local file's size.

`index.html` does **not** round-trip — the published one is stamped (`?v=` hashes, `DRAFT_BUILD`), so it never
equals the Mac's template. Keep anything the page needs out of it: fonts, for one, are loaded by `themes.js`.
The stamps in the repo's `index.html`/`build.json` are rewritten by every publish; when merging here, recompute
them from the files (sha1 of the contents, first 10 hex) so the live page picks the change up at once.

Caveats: an edit lands on the Mac at its next sync (the 5:30 job, or the top of any publish), and a publish
started in the minutes between a merge here and that sync can still force-push the old copy back — check `main`
after a Mac publish if a change seems to have gone missing. If the Mac and the repo both changed a file since the
last publish, the Mac keeps its copy and the repo's lands in `logs/tools-conflicts/`.

---

## 2. Where things live

### On Sean's Mac — `~/Desktop/Fantasy Baseball/`

| path | what |
|---|---|
| `draft-site/` | the working tree: source, build scripts, generated data, `logs/`, `.cache/` |
| `draft-site-deploy/` | the git clone that is pushed to this repo — **generated, never edit** |
| `model-workspace/` | the trained models (`v3_dir.joblib`, `v3_ba.joblib`, `v3_slg.joblib`), their training scripts, and `pa_all.parquet` (every regular-season PA 2015-2026, ~30 MB) |
| `~/.pybaseball/cache` | pybaseball's Statcast day cache (large; only new days download) |
| `~/.github_token` | the publish token. Never in the repo, never printed. `~/.netlify_token` for the fallback |
| `~/Library/LaunchAgents/com.seanvargas.draftboard.plist` | the 5:30 am schedule |

### In this repo

| path | what |
|---|---|
| `index.html` | page shell; loads `defaults.js`, `themes.js`, `data.js`, `app.js` in that order |
| `app.js` | the whole front end, one IIFE, ~4,100 lines |
| `styles.css` | light + dark, every scheme |
| `themes.js` | colour schemes and fonts; sets scheme tokens on `<html>` before first paint |
| `defaults.js` | the site-wide Appearance default, written by `serve.py` |
| `data.js` | **generated** — `window.DRAFT_DATA`, the current season |
| `days-h.js`, `days-p.js` | **generated** — `window.DRAFT_DAYS`, per-game rows for splits and date windows, hitters' and pitchers' (with the `:er` rows) in a file each (16.6 / 12.0 MB since 20 Oct 2026; one `days.js` before), each loaded only when a view needs that side |
| `fantasy.js` | **generated** — official counting stats + game logs for the fantasy pages |
| `hist/` | **generated** — one file per past season/level, plus `index.js` (search index), `career.js`, `minors.js`; a finished season's day and arsenal files are gzipped, `hist/days-2025.js.gz` (§8, "The site under 1 GB") |
| `build.json` | `{build, at}` — the running page polls it and reloads itself when the id moves |
| `sw.js` | the service worker (28 Oct 2026): the versioned files from its cache, the page network first with the cached copy as the offline fallback; registered by `app.js` on the live site only (`registerSW`; `?sw=1` tries it anywhere); round-trips like `app.js` (`sync_tools.py`) |
| `manifest.json`, `icons/` | home-screen web app |
| `tools/` | the mirrored build scripts (see §5) |
| `docs/site-README.md` | the long-form manual Sean wrote the site against — more UI detail than this file |

---

## 3. The data: where every number comes from

### Sources

| source | what is taken | how |
|---|---|---|
| **Statcast (pitch level)** | every pitch: `description`, `zone`, `type`, `bb_type`, `launch_speed`, `launch_angle`, `hc_x/hc_y`, `release_speed`, `release_extension`, `bat_speed`, `woba_value`, `woba_denom`, `events`, `stand`, `p_throws`, `inning_topbot` | `pybaseball.statcast()` month by month, cached in `~/.pybaseball`. Spring/postseason go straight at Savant's `statcast_search/csv` day by day (pybaseball clips those dates), cached under `draft-site/.cache/savant` |
| **Savant batted-ball leaderboard** | `air_rate`, `pull_air_rate` → **Air%** and **Pull Air%** as Savant reports them | `leaderboard/batted-ball?type=batter&year=…&csv=true` |
| **Savant bat-tracking leaderboard** | `avg_bat_speed` | `leaderboard/bat-tracking?…&csv=true` |
| **Savant expected stats** | `est_woba`, `est_ba`, `est_slg` → Statcast's xwOBA/xBA/xSLG; not shown any more, only the stand-in for xBA/xSLG on a past season not yet rescored | `leaderboard/expected_statistics?type=batter&year=…&csv=true` |
| **Savant sprint speed** | `sprint_speed`, a feature of all three directional models | `pybaseball.statcast_sprint_speed(min_opp=5)` |
| **MLB Stats API** | names, teams, positions, games by position, official AB/IP/ERA/earned runs, per-game logs, bio + draft (`people/<id>?hydrate=draft`), minor-league lines | `statsapi.mlb.com/api/v1/...` |
| **Savant minors search** | Triple-A Statcast; AA/A+/A come from Gameday play-by-play (calls, batted-ball type and location, the zone rebuilt from Gameday's pitch plot, no tracking outside FSL parks) | `build_milb.py`, cached under `.cache/milb` |

Everything is fetched anonymously — no API keys anywhere in this pipeline.

### The build scripts

| script | writes | notes |
|---|---|---|
| `build_data.py [--end DATE]` | `data.js`, `days-h.js`, `days-p.js` | the current season. Every MLB player who played ships (`MIN_PA_HITTER` / `MIN_BF_PITCHER` = 1, since 24 Sep 2026 — a 12-BF start had left River Ryan off the site); league constants still come from 20+ BF (`CONST_MIN_BF`), and the minors keep a 20 floor. ~1-2 min on a warm cache. All the knobs (`SEASON`, `GAME_TYPES`, `DEFAULT_MIN`, `REF_MIN_PA`, `PULL_LINE`, metric lists, card layout, score weights) are constants at the top |
| `build_history.py [years…]` | `hist/mlb-YYYY.js` (+ days) | re-runs `build_data.py` season by season for 2015-2025. `build_history.py index` rebuilds `hist/index.js` (the search index). `spring 2026 2025` / `post 2025 2024` build those game types as their own datasets — but the site is regular
season only now: `indexReady()` in `app.js` drops them from the index, so nothing offers them. Rows are player × handedness × venue — no date dimension, so past seasons have splits but not date windows |
| `build_milb.py [aaa|aa|ap|a] [year]` | `hist/<level>-YYYY.js` | Triple-A has real Statcast; lower levels have batted-ball type and location, and the zone from Gameday's pitch plot (`plot_zone`). **No bat speed** in the minors; the directional models run with sprint speed blank (Triple-A only scores — nothing else is tracked) |
| `build_fantasy.py [years…]` | `fantasy.js`, `hist/fantasy-YYYY.js` | official counting stats + per-game logs for hitters (`hg`/`hgk`, with fielding and GWRBI per game) and pitchers (`gk`), home / away on both — the Fantasy Leaderboard / Trending sum these for any date range and split + Savant expected stats, plus ESPN's bonus categories: grand slams (the API's bases-loaded `r123` split), cycles (hitter game logs), game-winning RBI (the schedule's scoring plays: the RBI that put the winners ahead for good), fielding A / PO / OFA / DPT, pitcher TB / GIDP / pitches. Points are computed in the browser from the chosen scoring preset (`FCATS` in `app.js` lists every category), so an ESPN setting change needs no rebuild |
| `build_fantasy.py lines [years…]` | `hist/fantasy-lines.js` | every past season's official lines (2015 on, no game logs) for the card's Fantasy ▸ By season table; static, rebuilt by hand when a season ends |
| `build_career.py` | `hist/career.js`, `hist/minors.js` | season-by-season + career tables on every card. Reads the search index, so run it **after** `build_history.py index` |
| `build_similar.py` | `hist/similar.js` | every qualified MLB player-season 2015-now ranked within its season (+ under-the-line players ranked against them), hand / role and pitch mix — the cards' cross-season Similar line. Seconds; after `build_data.py` and after a rescore, non-fatal |
| `serve.py` | — | local server on :8787 with an "Update data" button; `--phone` binds to the LAN |

### Shapes

* `data.js` → `{meta, players}`. `meta` carries `season, through, built, hitterMetrics, pitcherMetrics, defaultMin,
  refMinPA, days, dayFields, pullLine, hitterWeights, pitcherWeights, hitterCard, hitterSub, pitcherCard,
  pitcherSub, consts, scoreNote` — i.e. **the card layout and the league constants ship with the data**, so adding
  a stat is usually a change in `build_data.py`'s constants plus a label in `app.js`.
* A player is `{id, name, team, type: "H"|"P", primary, pos, age, pa|bf, ab|ip, m: {…every metric…}, ctx: {…}}`.
* `days-h.js` / `days-p.js` → `window.DRAFT_DAYS["H592450"] = [[…], …]` (each `Object.assign`s its side in), one array per game day,
  fields named by `meta.dayFields.H` / `.P` (`HITTER_DAY` / `PITCHER_DAY` in `build_data.py`). Splits, date windows and the
  rolling chart all sum these rows. **Every file names its own layout since 20 Oct 2026**: data.js's `meta.dayFields` for this season,
  `"dayFields"` on a `hist/` file built since; a file without one is read by the lists as they stood that day (`LEGACY_DF` in `app.js`,
  `LEGACY_H` in `build_trends.py`). So a field can now leave the build — files built before keep it and are read by their own layout.
  `DF` in `app.js` follows the dataset in effect (`DS`); code reading another dataset's rows asks `dfOf(that one)`, and a span of seasons
  whose files disagree remaps its members' rows to every field any of them carries (`remapRows`).
* `meta.consts` (the `K()` accessor in `app.js`) = `{lgERA, fipC, sieraShift, bbw:{gb,ld,fb,pu,ut}, lgwOBA,
  wobaScale: 1.25, pa9, wbb, whbp}` — derived per dataset, so a past season uses its own.

---

## 4. Stat definitions

Rates are on the pitch/PA populations you would expect; what follows is only what is non-obvious.

**wOBA bookkeeping.** Statcast's `woba_value`/`woba_denom` are corrected first: reached-on-error, fielder's choice
and FC-out get numerator 0 and denominator 1; sac bunts, truncated PAs, catcher's interference and intentional
walks are dropped from both. Everything downstream (wOBA, xwOBA, the directional models, nERA) uses the corrected
pair.

**Air% / Pull Air%.** Taken from Savant's batted-ball leaderboard so they match the site Sean compares against.
The pipeline also computes its own from the stringer's `bb_type` + `hc_x/hc_y`: spray angle is
`degrees(atan2(hc_x − 125.42, 198.27 − hc_y))`, flipped for right-handed hitters to give **pull angle**, and a
ball is "pulled" beyond `PULL_LINE = 16°` (16 matches Savant's Pull Air% best). Card **Air%** excludes popups;
Savant's "air" includes them.

**Barrel% / Hard-Hit% / Sweet-Spot% / bat speed / Avg EV.** Barrels are `launch_speed_angle == 6`. Hard-hit is
EV ≥ 95. Sweet-spot is 9-31° full credit and 8° / 32° half credit (the rounded edges). Avg EV and EV90 skip
bunts, as Savant's do. Bat speed averages **competitive swings** — everything at or above the hitter's own 10th
percentile swing speed, which is Savant's roughly-hardest-90% rule.

**Since 11 Oct 2026 the site's xwOBA is talent xwOBA** (§8, "Talent xwOBA is the xwOBA"), and since 18 Oct 2026 it carries his parks unless a switch says park-neutral (§8, "xwOBA carries his parks"); since 23 Oct 2026 xSLG is built from the same skills (§8, "xSLG from skills"); what follows describes the batted-ball model, which
feeds it and still stands where talent can't be built. **xwOBA was the directional model, and only that** (Sean, 24 Sep 2026: "get rid of statcast xwoba completely").
Everywhere the site says xwOBA, xBA or xSLG — the headline, the rank, the leaderboards, the cards, the player page,
the rolling chart, the fantasy xPts — it means Sean's model (`xwd` / `dxba` / `dxslg` in `app.js`; the old
Statcast/Directional toggle and the `xws` column are gone). The build still carries Savant's `est_woba`/`est_ba`/
`est_slg`, but only as the stand-in for xBA/xSLG on a past season not yet rescored for them.

* Savant's xwOBA prices a batted ball by exit velocity and launch angle (plus sprint speed on weak contact) and
  is deliberately blind to *direction*. That under-prices a pulled fly ball and over-prices a hard ball hit the
  other way, which is exactly the effect Sean's hitting model is about — and why it was dropped.
* **dxwOBA** (`model-workspace/v3_dir.joblib`, trained by `tools/models/model3.py`) is a
  `HistGradientBoostingRegressor(max_iter=1200, learning_rate=0.04, max_leaf_nodes=63, min_samples_leaf=150,
  l2_regularization=1.0, early_stopping=True, validation_fraction=0.1)` over
  `[launch_speed, launch_angle, sprint_speed, pull_angle, spray_angle, stand_R]`, trained on every regular-season
  batted ball 2015-2026 with a **3-year recency half-life** (`exp(ln0.5·(2026−year)/3)`) — because the 2023 shift
  ban changed what a pulled grounder is worth and an equally-weighted fit is more than half shift-era. The target
  is **era-neutral**: the wOBA value divided by that season's league wOBA on contact, multiplied back by the
  current season's when scoring. Scoring 2026 off a fit through 2025: RMSE 0.3588, R² 0.606, level 0.999
  (Savant's xwOBAcon: RMSE 0.4246, R² 0.449).
* **dxBA / dxSLG** (`v3_ba.joblib`, `v3_slg.joblib`, `tools/models/model_bs.py`) are the same recipe against two
  more targets — whether the ball is a hit, and how many bases. Sacrifices are out of the BBE set. Calibration:
  dxBA level 0.998, dxSLG level 1.002; league dxBA .228 vs real BA .2272 / xBA .2293, dxSLG .3691 vs SLG .3650.
* In all three, only **tracked** balls in play are scored; an untracked one keeps its real result, and a
  strikeout/walk/HBP keeps its actual wOBA value. Per-PA contributions are summed into the day rows
  (`dnum`, `dbsum`, `dssum`) so splits and date windows re-derive them.
* Retraining needs `model-workspace/pa_all.parquet` and takes a couple of minutes; it is **not** part of the
  daily job, and the `.joblib` files are not in this repo (too large, and nothing here can run them).

**uK% / uBB% / uERA** (pitchers, computed in `app.js`, not in the build):
* **uK%** (`UKF` / `rateFit`, Sean 28 Sep 2026) = the league's K% moved by his Whiff% (+0.90 a point), Strike% (+0.89),
  Swing% (−0.52), Z-Contact% (−0.16), Chase% (−0.10) and Zone% (+0.05), each against the dataset's league rate
  (`lgRatesP`), fitted over every 100+ BF pitcher-season 2015-2026: 2.00 K% points from a 300+ BF pitcher's real K% vs
  2.21 for the old `−26.975 + 0.933·Whiff% + 0.409·Strike%` (`UK`, kept as the last fallback), same error fitted and
  unseen, weights steady across seasons. CSW% added nothing and muddled the weights; levels without Chase% / Z-Contact%
  use a four-rate fit. **uBB%** (`UBB` / `uBBFrom`, Sean 28 Sep 2026) = the league's BB% moved by his Strike%, Zone%, Chase%, Swing%,
  Z-Contact% and Whiff% each against the dataset's league rate (`lgRatesP`), a straight-line fit over every 100+ BF
  pitcher-season 2015-2026 (−1.01 BB% per Strike% point, +0.21 Zone%, +0.09 Chase%, −0.05 Swing%, −0.10 Z-Contact%,
  +0.06 Whiff%): 1.46 BB% points from a pitcher's real BB% vs 1.73 for the old walk-rate-at-his-Strike%-percentile, and
  better on next season's BB% than his own BB%. Strike% bands and a tree model did no better. Levels without Chase% /
  Z-Contact% use a four-rate fit, then Strike% alone. **Starters and relievers have their own weights for both** (Sean, 3 Oct 2026: the
  walk estimates "all overshooting", then "two separate models, one for sps and one for rps"): `UKF` / `UBB` lead with a `role: "SP"` and a
  `role: "RP"` fit (every 100+ BF pitcher-season 2021-2026 by his role that season, BF-weighted, centred on each season's 20+ BF league
  rates), the pooled fit last as the fallback; `rateFit` takes the role, `V()` carries `role: p.primary`, `impliedKBB` reads `pv.role ||
  pv.primary` (the game log's per-game rows and `stuffUeraCore`'s copy carry it too). At the same rates a reliever walks ~0.7 BB% more and
  strikes out a little less per whiff; the pooled fit had every regular starter ~0.3 BB% high (the 20 best control starters a point high)
  and relievers ~0.5 low. Leave-one-season-out 2024-26: starters' uBB% bias +0.21 / +0.30 / +0.32 → −0.07 / +0.04 / +0.06, error 0.92 /
  1.04 / 0.98 → 0.90 / 1.02 / 0.94; relievers' bias −0.5 → −0.1; uK% bias halved for both. The remaining compression (the lowest-walk
  starters still ~0.8 high, the wildest ~1.2 low) is the fit regressing the extremes, as an expectation should; curvature terms, CSW% /
  SwStr% and a tree model did no better. **Then the full fits, the same evening** (Sean: "get it as accurate as humanly and AIly possible
  ... use all years 2020-2026"): the role fits at the front of `UKF` / `UBB` now use the six rates plus CSW%, SwStr%, GB%, Popup%, FB velo,
  extension, Stuff+, Whiff+, Location+ and, uncentred (`raw`), the arsenal's location-aware xWhiff over his swings (`xwl`), fastball share
  (`fb`), pitch types thrown 5%+ (`ntypes`) and age — `arsenalExtras(p, t)` builds those from the season's arsenal (`xwl` from the day rows'
  `stnl` / `stwl` in a window), `V()` carries them as `ex`, `rateFit` leaves `raw` keys uncentred, `impliedKBB` merges `pv.ex` into the rates,
  `lgRatesP` carries the extra league rates. Ridge (λ 3), BF-weighted, every 100+ BF pitcher-season 2020-2026 with a Stuff+ grade, centred on
  each season's 20+ BF league; Pitching+ left out (= Stuff+ + Location+ − 100, it split the fit into ±2 offsetting weights). The six-rate
  role fits are next in line, the pooled 2015-2026 fits last, for a level or file without grades. Held out season by season 2021-2026:
  starters' K% error 1.55 → 1.37 and BB% 0.95 → 0.91, relievers' K% 2.33 → 2.13 and BB% 1.42 → 1.37; EV / HH / Brl% and a tree model added
  nothing. Inside Stuff uERA / Pitching uERA the model's whiff rate replaces his and SwStr% / CSW% move with it (`stuffUeraCore`), so the full
  fit sees one consistent set of expected rates. Wheeler 2026 reads K% 28.6 / BB% 7.1 against 29.9 / 7.3 (the six-rate fit: 26.3 / 8.5).
  **Plus the count-state rates, later that night** (Sean, on Wheeler 2025 reading 5 K% low and 2 BB% high: "is there anyway to improve the
  fit of both? ... without blending actual stats"): `pitch_flags` builds, from `balls` / `strikes`, the first pitch of a PA and whether it
  was a strike (`fp` / `fps`), three-ball pitches and the strikes among them (`b3` / `b3s`), two-strike pitches and their swings, whiffs and
  in-zone pitches (`s2` / `s2sw` / `s2wh` / `s2z`); `pitcher_metrics` turns them into `FStrk_pct`, `B3Strk_pct`, `S2Whf_pct`, `S2Sw_pct`,
  `S2Zone_pct` → `m.fstrk / b3strk / s2whf / s2sw / s2zone`, and `PITCHER_DAY` carries the eight sums so `V()` re-derives them in a window.
  Pitch-level process like Strike%, never the plate appearance's result. The front fits in `UKF` / `UBB` add the five (same recipe:
  ridge, by role, 2020-2026); held out season by season starters' K% error 1.37 → 1.12 and BB% 0.91 → 0.54, relievers' 2.13 → 1.75 and
  1.37 → 0.93; Wheeler 2025 reads 32.8 / 5.9 against 33.3 / 5.6. Tested and left out as too close to the result: the share of pitches thrown
  ahead / behind and the share of PAs reaching two strikes (they'd take starters to 0.83 / 0.38 — Sean can have them if he wants them).
  Files built before the fields fall through to the full fit without them, then the six-rate role fits, then the pooled ones; every
  season needs a rescore to carry them (dispatched 3 Oct 2026).
  **pERA and the projected rates (Sean, 3 Oct 2026: "take stuff+ and pitching+ and come up with one thing that projects a pitchers whiff
  rate gb% pu% by pitch and overall ... and also a pERA stat that shows players who maybe got fewer ks and more walks ... than they should have
  ... avoid biasing it too much where it isnt going to be applicable to next year")**: a pitcher's **next season** from this season's pitches.
  `NKF` / `NBB` are the full fits' inputs fitted to the *following* season's K% and BB% (pairs 2020 → 21 … 2025 → 26 with 100+ BF both years,
  by role, ridge λ 5, weighted by the smaller sample, each rate against its own season's league; process only — his actual K% / BB% as inputs
  were left out), trimmed to what held when each input was dropped in turn: the two-strike rates (whiffs, swings, zone) are **noise for next
  year's K%** (a sixth of his pitches) and are out; first-pitch and three-ball strike rates stay for BB% only. `nextKBB(pv)` runs them. Held
  out by target season: starters' next K% error 2.55 (his own K% 2.81, the same-season fit 2.83), BB% 1.27 (1.41 / 1.44); relievers' 3.42
  (4.00 / 3.82) and 1.86 (2.20 / 2.15). **Per pitch** (`PPITCH` / `projPitch` / `projRates`): each pitch's stuff-only and location-aware
  chances blended by what carried over to the same pitch type's rate the next season (pitcher × type with 100+ both years, 2020-26):
  whiff = .009 + .389 xWhiff + .584 xWhiff·loc, GB = 3.16 + .616 xGB + .306 xGB·loc, PU = .25 + .680 xPU + .274 xPU·loc — the spots carry
  the whiffs, stuff the batted balls, and the pitch's own last-year rate added nothing on top. Next-season error per pitch: whiff 5.6 points
  (its actual rate 6.3), GB 7.6 (8.9), PU 3.5 (4.0). Overall = whiffs by swings, GB / PU by balls in play (`stuffRates` / `pitchRates`
  through the same blend — day-row sums in a window). **pERA** = `stuffUeraCore(…, cal = null, next = true)`: `nextKBB`'s K% / BB% on the
  projected GB / PU mix through `underlyingERA`. Backtest 2021 → 22 … 2025 → 26, 100+ IP both years: next season's ERA r .439 / mean abs
  error .72 against ERA .267 / .96, FIP .355, SIERA .394, nERA .388. History: the lucky side regressed as advertised (Manoah '22, Gonsolin
  '22, Hendricks, Lauer '22, Matz '21, Abbott '25 …); the unlucky side is mixed (Cease '23 → '24 came back, Pfaadt / Bradley didn't) — the
  stat says what the pitches deserve, not that the pitches hold. In `app.js`: pool stats and sorted lists `pera nk nbb nwhf ngb npu` (lower
  negated like uERA; `NEXT_KEYS`), `statsFor` for an unlisted player, `metricValue`, sort keys, `SIDE_P` / `LB_EXTRA_P` columns pERA · pK% ·
  pBB% · pWhiff% · pGB% · pPU% (Stats panel group **Next season**; the Advanced column set carries pERA), `VS_P`, the glossary, and a **pERA
  card tab** (`BTABS_P` after Pitching+, `renderNextTab`: Pitch / Use / pWhiff / pGB / pPU each over this season's actual, All pitches, then
  the uERA box titled pERA — Exp = next season, Act = this one — and the projected mix). The keys are `n*` because `pwhf` / `pbb` are
  Pitching+'s halves. **Pitching uERA is this season's again** (it read next season's for an evening, PR #276); uERA / Stuff uERA /
  Pitching uERA are same-season reads, pERA is the forward one. A file without an arsenal has no pERA ("–").
* **uERA** (`underlyingERA`) puts those two rates on the balls he actually allowed: his ground-ball and popup
  shares stand, the air balls left over are split into line drives and fly balls at the *population's* ratio, and
  every ball in play is then worth the league's average wOBA for its type (`consts.bbw`). The resulting wOBA is
  put on the ERA scale as `lgERA + (xw − lgwOBA) / wobaScale · pa9`. So a high line-drive rate never punishes
  him, but putting the ball in the air does.

**xK%** (hitters; `XKH` / `xKFrom` / `lgRatesH` in `app.js`; Sean, 28 Sep 2026) = the league's K% moved by his Whiff% (+0.99 a
point), Z-Swing% (−0.21), O-Swing% (−0.27) and the strike rate of the pitches he sees (`strk`, +0.52), each against the
dataset's league rate (hitters with 20+ PA, PA-weighted), fitted over every 100+ PA hitter-season 2015-2026: 1.72 K% points
from a 300+ PA hitter's real K%, the same on unseen seasons. Z- / O-Contact added nothing once Whiff% is in, and per-pitch
swinging / called strike rates did worse. **Unlike uBB%, it does not beat his own K% at next season's** (2.76 vs 2.60
points; the two averaged 2.55) — it says what his swings and misses imply, not a forecast. Added to `V()` for every view;
a Leaderboard / Compare column (`LB_EXTRA_H`), the Spreadsheet Stats Plate Discipline table, and the hitter card's
Contact section right under K% (`PCT_COLS_H`; Sean, 28 Sep 2026).

**xwOBAcon** (hitters; set in `V()` beside `xk`; Sean, 28 Sep 2026) = (xwOBA × PA − wBB × BB) / BBE, his xwOBA on contact —
a Leaderboard / Compare column (`LB_EXTRA_H`). **pxwOBA** (xwOBA with his strikeouts moved to his xK%) was built the same day and
**removed everywhere on 30 Sep 2026** (Sean: "that stat is not needed"; it forecast no better than xwOBA) — saved column lists,
sorts and comparison picks drop `pxw` on load. Don't bring it back unasked.

**Arsenal Opt.** (pitchers; `arsenalOpt` / `aoptBase` in `app.js`; Sean, 28 Sep 2026: "how much the pitcher optimizes their
arsenal %s to throw pitches that ... get more swing and miss"): his pitches' xWhiff averaged by his real usage, minus the
same pitches averaged at a typical mix (the league's share of each pitch type among pitchers who throw it 3%+, scaled to his
arsenal), in whiff-per-swing points; pitches under 3% use ignored. Checked 2024-26: real Whiff% ≈ typical-mix xWhiff + ~1.0 ×
Arsenal Opt. (weight .94-1.06), and his real Whiff% tracks the mix-weighted xWhiff (r .77) far better than the typical-mix
one (.64). Full season only (`V()` sets `aopt` when no window / split). On the Stuff tab (with its percentile), a Leaderboard
column (`LB_EXTRA_P`) and a sortable Stuff+ board column (the pitcher's value on each of his rows). A whiff-only lens: a
sinkerballer leaning on his sinker for grounders reads negative by design.

**MLB-equivalent uERA** (the minors' rows in Season Stats, `milbU` / `MILB_X` in `app.js`): the level's Whiff%,
Strike%, GB% and Popup% shifted up to the majors by a fixed table per level, then uERA against that season's MLB pool.
The table comes from `tools/models/milb_translate.py` (same-season pairs at two levels, 2021 on, reliability-corrected
shifts, chained to MLB); re-run it by hand and paste the printed `MILB_X` when it goes stale.

**Mix wOBA** (`mixw`, hitters; built in `pitch_flags()` / `build_hitters`, re-derived from `mixsum` / `mixn` day
fields in a window): the average over his balls in play (bunts out) of the dataset's wOBA for each ball's bucket (GB,
PU, and LD / FB each pulled, straightaway or oppo — ground balls are one bucket on purpose: by direction they tracked
handedness and speed, not the mix). Per ball in play — walks and strikeouts don't enter it (Sean,
26 Sep 2026). Past seasons get it when rebuilt.

**Stuff+** (`add_stuff` / `stuff_grade` in `build_data.py`, `stuffFrom` in `app.js`; Sean, 26 Sep 2026): each pitch
graded on its traits alone — velocity, spin rate and axis, induced vertical / horizontal break (lefties mirrored), release
height and side, extension, arm angle, batter side, and velocity / break gaps to his primary fastball — plus, in the whiff
model only, **arsenal depth**: this pitch's usage and how many pitch types he throws 5%+ of the time that season (`use`,
`depth`, `STUFF_WHIFF_ONLY`; Sean, 27 Sep 2026 — first-half xWhiff → second-half Whiff% .655 → .679 on 2026; 10%+ .665,
"effective number" .674; command habits — zone / edge rate, location spread — tested and left out, they predicted worse);
**no location, no count**. **Since 2 Oct 2026** (Sean, after Kyle Bland's pitch-model thread: "add all of it in"; backtested
on 2025 / 2026 halves and 2024→25 / 2025→26 seasons, models trained only on earlier years): the **pitcher's hand** (`lefty` — the same
mirrored pitch gets ~2 more whiffs / 100 swings and ~3 more grounders / 100 BIP from a lefty) and **location-neutral VAA / HAA**
(`approach_angles`: the angle left after the plate height / side it crossed at, per pitch type) are inputs to every model, and two
models join: **foul** (P(foul | contact)) and **damage** (wOBA on a ball in play, regression). Batted-ball+ prices contact at
`STUFF_DMG` = half damage, half the GB / PU / air mix, and adds `kF` ERA per foul% point (contact per pitch × `STUFF_FOUL_RV` 0.085
runs × pitches per nine); `stuff_parts` in the build = `stuffParts` in `app.js`. Next-season r: runs saved per 100 pitches .40 →
.49, xwOBA allowed .44 → .53, K-BB% .45 → .56. Tested and left out: ball / called-strike chances (better within a season, worse
the next — command), seam-shifted-wake proxies, release point vs his fastball, grading vs all pitches. New sums: day fields
`stf / std / stbf / stbd`, arsenal-day `f / d`, `ctx.arsenal` `xfoul / xdmg`, `consts.stuff` `lgF / kF / lgD / dmg` and two more
numbers on each `types` entry; files built before them grade on whiff + type alone. Same day: `COLS` gained `home_team` — the
season being built had been graded without its park adjustment (only the training seasons had it).
**Fixed models + Pitching+ / Location+ (Sean, 3 Oct 2026: "add in the location aspect ... base it off all prior years ... the fixed
model", then "whiff+, bb+ and location+ ... feeds into pitching plus ... a separate model from the stuff plus, but still have both
predict whiff% and gb% and pu%")**: `tools/models/train_stuff.py` trains all the models (whiff, batted-ball type, foul, damage, whiff / batted-ball type again **with location**, and since the
same day the two command models below — eight in all) on 2020 (the first season with spin axis) through the last finished season and
saves `model-workspace/stuff_models.joblib`; `.github/workflows/train_stuff.yml` runs it under the release's pinned versions (16 Nov,
and by hand), keeps the replaced file on a `stuff-prev-<date>` release, uploads to the `models` release and rescores everything; the
daily workflow downloads it with the directional models and `add_stuff` → `load_stuff_models` grades with it (`_grade_stuff`;
`train_stuff_models` is the fallback when the file is missing — the old season-plus-two training). Build scripts pass `prior` as a
function so the training seasons aren't loaded unless needed; the minors / spring / postseason callers load only the reference season
when the file exists. Tested: 2020-25 grades 2026 as well as 2024-25 (same-season r Whiff / GB / PU .760 / .802 / .657 vs .771 /
.798 / .647, next season identical) and Stuff+ moves less year to year (r .861 vs .847). **Two families, both predicting Whiff% /
GB% / PU%**: Stuff+ = Whiff+ + Batted-ball+ − 100 from the stuff-only models (unchanged); **Pitching+** = the same from the
location-aware pair (`location_features`: lz = height as a share of the batter's zone, lx = side, + away from the batter — never
seen by the stuff models); **Location+** = Pitching+ − Stuff+ + 100. A location-aware chance is P(whiff | swing) / P(type | contact)
*at that spot* (over every pitch a ball in the dirt reads 80% whiff), so each is carried **with the stuff-only chance on the same
pitches**: swings `st_nl / st_wl / st_ws` (+ the type's `st_bwl / st_bws`), balls in play `st_nb / st_gl / st_pl / st_gs / st_ps` (+
`st_bgl / st_bpl / st_bgs / st_bps`); day fields `stnl stwl stws stbwl stbws stnb stgl stpl stgs stps stbgl stbpl stbgs stbps`,
arsenal-day `nl wl ws nb gl pl gs ps`, `ctx.arsenal` `xwhfl locp xgbl xpul pitp whfpl bbpl` (null under 5 swings / balls in play),
`consts.stuff` `lgWL lgWS lgGL lgPL lgGS lgPS` and `types[pt][6..11]`. `location_delta` (= `locDelta`) prices what location adds:
whiffs at kW over his swings, the GB / PU / air mix at kB over his balls in play; `pitching_grade` / `pitchingFrom` add it to the
Stuff+ halves → `m.pitch / pwhf / pbb / sloc` (card Stuff section: Stuff+, Whiff+, Batted-ball+, **Pitching+, Location+**, velo,
extension — `PITCHER_CARD` + `PCT_COLS_P`; Leaderboard columns in `LB_EXTRA_P`; Stuff tab and Stuff+ board columns Pitching+ /
Whiff+·loc / BB+·loc / Loc+ / xWhiff·loc / xGB·loc / xPU·loc, re-based against type like the stuff ones; `stuffPlusLoc` is the one
call for a summed row — V() and the game log). **Pitching uERA** (`puera`, Sean the same day: "give pitching plus a uERA") = Stuff uERA
with the Pitching+ rates — `pitchRates` (day sums `_stnl / _stwl` over swings, `_stnb / _stgl / _stpl` over balls in play in a window;
the arsenal's `xwhfl` by swings and `xgbl / xpul` by balls in play otherwise) through `stuffUeraCore`; pool stats, a Leaderboard /
Compare column (`LB_EXTRA_P`), `VS_P`, and a uERA box (`pitchUERA`). **Pitching+ is its own card tab** (Sean, 3 Oct 2026: "on a separate tab ... as
stuff+"): `BTABS_P` has `pitching` after `stuff`, and `renderStuffTab(p, st, g, "pitching")` draws the same table for the location
family (Pitching+, its halves, Location+, xWhiff / xGB / xPU) with Pitching uERA under it; the Stuff tab keeps the stuff-only
columns, Stuff uERA and Arsenal Opt. 2026: xWhiff·loc vs Whiff% r .847 (xWhiff .740); Location+ 100 ± 4. Tested the same
day and left out: the count (nothing on top of location), a run-value regressor in place of the component build (FanGraphs' recipe:
next-period r runs .50 → .39, K-BB .58 → .49), the primary fastball's own xWhiff as an input for the secondaries (+.005-.01).
`COLS` / `STUFF_TRAIN` / build_milb's `TRACK` carry `sz_top` / `sz_bot` for the location. **Park-adjusted** (Sean, 29 Sep 2026; `park_offsets` / `STUFF_PARK`): before grading, each pitch's
velocity, ride, run and spin are taken back to a neutral park — a two-way fixed-effects fit (pitch = his own pitch-type average that
season + the park × pitch type offset, alternated four times so home staffs don't bias their park), shrunk by n / (n + 400) and
centred per type. Found 29 Sep 2026: Coors takes ~2.4-2.9" of four-seam ride, Tampa / Miami / Houston / San Diego add ~0.5-1.1",
Rogers Centre ~0; on Jul-Aug 2026 the adjustment roughly halved each park's home − away gap in the model's whiff / ground-ball
chances. Only the model's inputs move — the arsenal table's velo / IVB / HB / spin stay as measured (`stuff_features(d, park=False)`).
Needs `home_team` (kept in `STUFF_TRAIN`); a frame without it (some minors data) grades unadjusted. Past seasons pick it up when
rescored. `HistGradientBoostingClassifier`s are **trained at every build** on this season plus the two before (`STUFF_YEARS`;
tested 26 Sep 2026 on 2026: a third season helped slightly, a fourth to sixth or recency weights added nothing) (no model
file): P(whiff | swing) and P(ground ball / popup / air ball | contact). They combine on uERA's weights: a Whiff% point is
0.933 K% points (`UK`), each K removes a ball in play worth the league BIP value (`kW` ≈ 0.10 ERA per point); a ball in
play is worth the league wOBA of its type, air balls at the league's line-drive share (`kB` ≈ 0.20 ERA per .010).
**Stuff+ = 100 + % of runs saved** = Whiff+ + Batted-ball+ − 100, **graded against pitch type only** (Sean, 27 Sep 2026:
"vs all pitches" removed everywhere): every pitch's baseline is the league's mean chances for its own type (`st_bw/bg/bp`,
day fields `stbw/stbg/stbp`, `stuff_grade_type` / `stuffFrom`), so 100 = an average four-seamer for a four-seamer and his
grade is his pitches' type-relative grades averaged by use — the Stuff tab's All pitches row and the headline are the same
number. Files built before that lack the baselines and grade against all pitches until rebuilt. **Strike+ and a location-aware
Pitching+ / Location+ were built and dropped the same day** (Sean: "i just dont know what the new ones are adding") — the
strike model mostly restated the Strike% already on the card; don't bring them back unasked. Whiffs carry more weight because their spread
is bigger (SD 8.4 vs 4.9 in 2026). Checks on 2026 with a 2025 fit: whiff AUC .64; pitcher xWhiff vs actual Whiff% r .67,
xGB vs GB% r .75; Stuff+ half-to-half r .91 (actual Whiff% .72). Day rows carry `stn/stw/stg/stp` so windows and splits
re-derive it; `ctx.arsenal` holds the per-pitch table (`meta.arsenalFields`); with a window or split the Stuff tab's table re-sums `hist/ars-<season>.js` instead (`arsenal_daily` / `arsenalView`: pitcher × day × hand × venue × pitch type, started flag included, ~8 MB, loaded only then — Sean, 26 Sep 2026). A failure in the step costs only the grades.
**The minors get Stuff+ too** (Sean, 27 Sep 2026): Triple-A, and Single-A's Florida State League parks (Gameday has no
tracking, so `fsl_tracking` in `build_milb.py` matches Savant's minors-search rows on game / PA / pitch number — the same
cached day files Triple-A reads). `add_milb_stuff` trains the models on that MLB season and the two before and passes the
MLB season as `ref` to `add_stuff`, so league means and each pitch type's baseline are MLB's: a minors Stuff+ is graded
against MLB pitches of its type. Past seasons (MLB or minors) get Stuff+ when rebuilt — the workflow's `rescore` input
takes years for MLB and `aaa-2025` / `a-2024` tokens for the minors. MLB 2015-2019 have no spin axis or arm angle, so
their grades are rougher. **Stuff uERA** (Stuff tab, `stuffUERA` in `app.js`): uERA with xWhiff / xGB / xPU in place of
his real Whiff% / GB% / PU%; walks and every rate but Whiff% from his actual numbers (the stuff model can't see strikes). It's also a
Leaderboard column (`suera`, `LB_EXTRA_P`; pool stats in `pool()` / `statsFor`, rates from `stuffRates`: day-row sums in a
window, the arsenal otherwise).

**Command models, xBB%, Pitching uBB% and Command+ — built and REMOVED the same evening (Sean, 3 Oct 2026: "get rid of the command models
entirely i dont want them, go back to what the bb% estimates were before"; earlier that evening: "would there be any way to incorporate a pitchers command and
ability to generate chases, stay in the zone and throw strikes and avoid balls in the model", "improve like the whiff gb pu models and
also be accurate towards like walk rates? i want to be able to make the pitching uera bb% more accurate", "ok yeah try that")**: two
more models in `train_stuff_models` (so the fixed file holds eight) — **swing**: P(swing) from the pitch's traits (the whiff model's
inputs) plus its spot (`lx` / `lz`), how far outside the zone it crossed (`edge`, feet; the plate's half-width plus a ball's radius,
the batter's own top and bottom) and the count (`balls` / `strikes`); **call**: P(called strike | taken) from type, spot, edge, count,
batter side and hand (`command_features`, `STUFF_CMD`, model keys `swing` / `call`, columns `scols` / `ccols`; pitchouts, intentional
balls and bunts out of the training). Per pitch (`_grade_stuff`): strike chance = P(swing) + (1 − P(swing)) · P(called), chase chance =
P(swing) out of the zone, swing-and-miss chance = P(swing) × the location whiff chance — summed as `st_cn / st_cs / st_ck / st_co /
st_cso / st_ci / st_csi / st_cwi / st_cw` (graded pitches, swing chances, strike chances, out-of-zone pitches and their swing chances,
in-zone pitches, their swing and swing-and-miss chances, swing-and-miss chances on every pitch), day fields `stcn … stcw`, arsenal-day
`cn cs ck co cso stk osz` (the last two: strikes and out-of-zone swings that happened on the graded pitches), `ctx.arsenal` `xstk stk
xchs chs` (per pitch type: xStrike% vs Strike%, xChase% vs Chase%), and on each pitcher `m.xstrk / xswing / xosw / xzcon / xwhfa` —
the Strike%, Swing%, Chase%, Z-Contact% and Whiff% his pitches deserved where he threw them (`build_pitchers`; a window or split
re-derives them in `V()`). `COLS` / `STUFF_TRAIN` carry `balls` / `strikes` (and `zone` for training); `build_milb.py` gives every
Gameday pitch the count it came in (the feed's count is the state after it), so Triple-A and the FSL parks get them too. In `app.js`:
**xBB%** (`xBBFrom`, `XBB_MAP`) = the uBB% fit run on those expected rates instead of his actual ones, each against the league's
expected rate (`lgRatesP` carries both; Zone% is his own); **Pitching uBB%** (`pubb`, `CMD_BLEND` 0.4) = 0.6 uBB% + 0.4 xBB%, the walk
rate inside Pitching uERA (`stuffUeraCore` / `impliedKBB` take a `bbX`; the pool's `puera`, `statsFor` and the tab's `pitchUERA` pass
`V(p).m.pubb`); **Command+** (`cmd`) = 100 + 100 · kBB · (lgBB − xBB) / lgERA with kBB = (wBB − lgB) / 100 / wobaScale · pa9 — a walk
priced against a ball in play on uERA's scale, 1 point = 1% of runs like Stuff+ (`cmdFill`, set on every `V()` for pitchers). All five
are `SIDE_P` / `LB_EXTRA_P` columns (Stats panel group "Command"; Command+ in the Stuff column set), Command+ in the Pitching+ tab's
sub-head. **xStrike% / xChase% were columns too, for an hour** (Leaderboard, the Pitching+ tab's pairs, the Stuff+ board) and came off
at Sean's say the same evening ("they look way too inaccurate" — the fixed models read a couple of points under this season's actual rates,
which the fit's league centring absorbs but a side-by-side pair doesn't); the rates stay on `m` / the arsenal / the day rows for xBB%.
**The app no longer reads any of it**: uERA and Pitching uERA both walk at the actual-rate uBB% as before, `impliedKBB` / `stuffUeraCore`
have no walk override, there is no xBB% / Pitching uBB% / Command+ column or Stats group, and saved column lists / sorts drop `xstrk xosw cmd
xbb pubb` on load. The build side (the two models in the fixed file, the `st_c*` sums, day fields, arsenal-day fields, `ctx.arsenal` `xstk stk
xchs chs`, `m.xstrk …`) is still there and inert — strip it at a future retrain if the file size matters. Don't bring any of it back unasked. **Backtest** (scratch `cmd.py`, models fitted on the two seasons before, 300+ BF, r / mean abs error in BB% points):
same season, xBB% alone .713 / 1.19 (2024), .625 / 1.28 (2025), .712 / 1.15 (2026) vs uBB% .833 / .93, .744 / 1.00, .802 / .98;
next season (2024 → 25, 2025 → 26) xBB% .561 / 1.29, .564 / 1.25 vs uBB% .603 / 1.27, .502 / 1.42 and his own BB% .558 / 1.40,
.563 / 1.43; the 0.6 / 0.4 blend .609 / 1.23, .558 / 1.29 next season at .816 / .735 / .799 same season (a half-and-half blend .606 /
1.23, .566 / 1.27 at .804 / .724 / .791 — the 0.4 weight keeps more of the same-season fit). Refitting uBB%'s weights on the expected
rates, or on both sets, did no better. The expected rates track the actual same-season (Strike% r .85-.88, Swing% .80-.82, Chase%
.73-.75, Z-Contact% .74-.82, Whiff% .76-.84); expected Strike% predicted next season's Strike% better than actual in 2025 → 26 (.685 vs
.603) and worse in 2024 → 25 (.651 vs .695). **For K% the expected rates added nothing** (uK% from them: same-season r .67 vs .90) and
a refit on both sets matched the site's uK%, so uK% is unchanged. Files built before the fields show "–" for the five columns and no
xStrike / xChase pairs, and Pitching uERA walks at uBB% there (`pubb` null → `impliedKBB`'s own).

**The expected whiff rate inside Stuff uERA / Pitching uERA is calibrated (Sean, 3 Oct 2026: Pitching uERA "gets close on the whiff rate ... but
it undershoots the k% very often")**: the models' expected Whiff% is compressed (its spread across 300+ BF pitchers is ~80% of the real
one — a tree model leans to the middle) and on a season the fixed models never saw it can sit off level (2026 read 2.6 points hot, so every
K% ran 2.6 high and the bottom-20 K% 5.8 high). uK% was fitted on real Whiff%, so `pool()` (`calOf`) centres the expected rate on the pool's
real league Whiff% and stretches it by the ratio of spreads (`sorted.calS` for the stuff rates, `sorted.calP` for the location ones; the
pool's 300+ BF pitchers, 20 needed) before `stuffUeraCore` hands it to `impliedKBB` — `statsFor`, the Stuff / Pitching+ tabs' boxes use the
same. Tested 2024-26 on 300+ BF pitchers: Pitching uERA's K% error 1.93 / 1.95 / 3.14 → 1.82 / 1.85 / 2.00 points, bias +0.25 / +0.23 /
+2.63 → −0.1, the top-20 K% undershoot 3.0-3.5 → 2.4-2.7 (what's left is the model's own compression beyond a linear stretch), next
season's K% r .72 / .66 vs .71 / .62 for uERA's own uK%; Stuff uERA the same shape. The displayed xWhiff pairs stay the models' raw numbers;
only the K estimate changes. Tested the same evening and declined by Sean: blending actual and expected Whiff% (0.3 / 0.7 beat either for
next season's Whiff%, r .77 vs .74 / .76; his gap over the model repeats at r .29) — "no dont do actual and expected blend"; an expected
swinging-strike rate (expected swing × expected whiff per swing) in place of the per-swing model — worse everywhere (same-season K% r .70 vs
.77, next-season Whiff% .68 vs .76), the swing model adds noise. His own K% stays the best forecast of next season's K% (r .75 / .67).

**Model candidates tested and left out, 3 Oct 2026** (Sean: "do all that but park factors for directional xwoba"; scratch `bt8.py` /
`dxw.py` / `framing.py`, every candidate scored on 2025 and 2026 same-season halves and 2025 → 2026 / 2024 → 2025 next-season):
*Stuff+* — seam-shifted wake done properly (the axis the movement implies against the measured axis, and movement per rpm),
the closest sibling pitch (movement + velo distance, its velo gap), monotonic velo / extension, batter quality (the batters' shrunk
whiff rates, scored faced or neutral): all within ±.01 of the current model. *Pitching+* — count-relative location with the distance
to the zone's edge (better same-season, worse next, the command pattern again), location consistency (nothing), batter quality
(+.02 same-season whiff and +.014 forward on 2026 halves, +.006 / +.009 next-season 2026, but −.009 forward on 2025 halves and
−.002 on 2024 → 2025, GB / PU a point lower throughout — not robust). *Directional xwOBA* — bat speed, swing length, attack angle,
direction and tilt (2024-25 fit, scored on 2026: RMSE .3589 vs .3600 for the same two seasons without them, hitter-level r .899 vs
.895, with one fewer training season), a weak / hard contact split for sprint speed (R² +.001); the calibration table by EV × LA ×
direction found hard fly balls to centre over-priced in 2025 (100-105 mph, 25-40°: predicted .661, actual .526, n 1,542 — the ball
and the season, not a feature; the per-season anchor absorbs most of it). *uBB%* — catchers' framing out of Strike% (a called-strike
model's residual per catcher-season, shrunk, credited by the pitches he caught): adjusted Strike% predicts next season's BB% at
r −.474 vs −.486 raw. None of it ships; don't re-run them unasked. What did ship is a display setting: **Table format ▸ Regress small
samples** (`state.tbl.shrink`, `shrinkM` / `priorMeans` in `V()`, `viewKey` carries `:rg`): in a window or split every listed rate is
pulled toward the reference pool's full-season average with w = n / (n + 120), n = PA or batters faced in the window. Off by default.

**BABIP luck** (hitters; `babip_stats` in `build_data.py`, `babipFrom` in `app.js`, day field `wbh`; Sean, 27 Sep 2026):
BABIP = non-HR hits / non-HR balls in play (Statcast's, so sac bunts count — a heavy bunter reads ~.005 under the
official figure); xBABIP = the directional xBA's expected hits less his HR, over the same balls; **BABIP luck** = his hits in
play above expected × the wOBA value of his own average hit in play, in wOBA points; **BIP reliance** = % of his wOBA
numerator from hits in play (how much a BABIP swing moves him; league ~30-90%, middle 58%). They live in the hitter card's
**BABIP bottom tab** (`renderBabipTab`; Sean, 27 Sep 2026: "a separate tab of its own") — not the percentile box, whose
height is locked (a BABIP section there made it scroll). Left: luck, Exp / Act / Diff for BABIP, AVG, SLG, wOBA on the card's
dates and splits, hits over expected, wOBA at expected BABIP. Right: reliance, where his wOBA comes from (official line,
linear weights `LW`), what a ±.030 BABIP swing does, and BABIP by season (`fantasy.js` + `hist/fantasy-lines.js`).
BABIP / xBABIP are leaderboard / Compare columns. Luck and
reliance are coloured as risk (hib false). Also: `mixsum` used to be truncated to an int in the day rows,
so every window / split Mix wOBA read far too low (full-season values were right) — fixed 27 Sep 2026; past seasons need a
rebuild to pick it up.

**Mix ERA** (`mixERA`): the ERA his batted-ball distribution *alone* is worth — same league-value-per-type
machinery, but K% and BB% held at the pool's, so it is the mix and nothing else. ~4.15 is average, lower is
better.

**Luck-neutral ERA / nERA** (`neutral_era` / `nera_value` in `build_data.py`, `nShares` / `neraOf` in `app.js`): his plate
appearances as shares of the wOBA denominator — walks (their wOBA value less the hit batters', so intentional walks stay out),
hit batters, ground balls, popups, air balls (liners and flies together), untyped balls, the strikeouts what's left — every ball
in play at the league's average wOBA for its type, put on the ERA scale the same way. Since 27 Nov 2026 with two fixes: the noisy
shares are pulled toward the season's league (`consts.nsh`) by his sample (walks 417 plate appearances of league average, popups
470, hit batters 1,098 — `NSH.k` / `NERA_PULL`), and his air balls and grounders are priced by his profile (per point of strikeout
share, ground-ball share of his balls in play and walk share: air −.00155 / +.00155 / +.00097, grounders −.00015 / −.00091 /
+.00061 — `NSH.air` / `NSH.gb`). BABIP and HR/FB luck wash out while a ground-ball profile keeps its value. A file without
`consts.nsh` prices the raw shares, which is the 23 Oct nERA to the cent; a single Game Logs outing keeps the raw shares too.
(uERA is nERA *on top of* process-implied K and BB.)

**WSGP** (`wsgpFrom`): the flat average of his Whiff%, Strike%, GB% and Popup% **percentiles** — the four rates a
pitcher owns before a ball is fielded. Percentiles are against whichever pool is in effect, so a split, a date
range or a past season re-ranks him within that pool.

**FIP / SIERA.** FIP uses a constant re-derived per dataset so the population averages its own ERA (official
earned runs over Statcast innings). SIERA is Swartz's 2011 form shifted by `sieraShift` for the same reason.

**Hitter rank** is the wOBA percentile blend: `brl 40.5, zcon 16.9, ocon 17.2, ev 11.6, zmo 9.0, osw 4.5,
pull 0.2` over percentiles (already flipped so 100 = best). **Pitcher rank (Rating)** is `PITCHER_SCORE_WEIGHTS` in `build_data.py`, shipped as `meta.pitcherWeights`: **Whiff% 55, Strike% 30, Mix wOBA 15** over percentiles (Sean's own call a few minutes after the 50 / 20 / 20 / 10 below; the pool
ranks Mix wOBA before the score and `placeIn` does too, and the card's Skills section is those three) (Sean, 4 Oct 2026: "the four skills in order of importance, ability to get Ks, avoid walks, get gbs,
and get popups" — process, not outcomes; 50 / 50 Whiff% / Strike% before). Backtest 2020-26 against next season's ESPN points per inning,
starters 100+ IP both years (relievers 40+): the old score r .51 / .47, this one .56 / .49; K% / BB% in place of Whiff% / Strike% would
be .61 but they're outcomes; SwStr% ≈ Whiff% (kept Whiff%); Chase% adds nothing to Strike% for next year's walks (r −.03 on what Strike%
leaves) and gets weight 0 in every best grid; Stuff+ and pK%−pBB% together would reach .66 but Sean wanted the plain four skills. `data.js`
was patched by hand the same day so the Rating changed before the next build.

**Percentile pools.** Hitters are always ranked against hitters with **300+ PA** (`REF_MIN_PA`), pro-rated inside
a date window or split; the Min PA box only controls who is *listed*. Pitchers use the Min IP pool. Percentiles
count ties at half (`insertPct`), and lower-is-better metrics are stored negated in the sorted arrays.

**Fallbacks.** Below Triple-A there is no directional xwOBA (nothing tracked to score), so there the hitters' headline and
rank are wOBA and the player page has no xwOBA row. Triple-A has it since 30 Sep 2026 (sprint speed blank). The directional
xBA/xSLG models do run in the minors (with sprint speed missing); where nothing is tracked (AA, `tracked < 5%`) they
fall back to BA/SLG (`PCT_FALL` in `app.js`). Past MLB seasons whose `hist/` file predates the xBA/xSLG rescore show
Statcast's xBA/xSLG under those names until it runs (their xwOBA is already directional); the minors never show
Statcast's.

---

## 5. `tools/` — what is mirrored

| file | on the Mac |
|---|---|
| `tools/build_data.py`, `build_history.py`, `build_milb.py`, `build_fantasy.py`, `build_career.py` | `draft-site/` |
| `tools/daily_update.py` | the 5:30 job |
| `tools/publish.py` | mirrors the site into `draft-site-deploy` and stamps cache-busting versions; also the Netlify uploader |
| `tools/publish_github.py` | the publisher in use — commits and force-pushes `main` |
| `tools/sync_tools.py` | the round trip described in §1 (scripts, `CLAUDE.md`, and the root `app.js` / `styles.css` / `themes.js`) |
| `tools/serve.py` | local dev server |
| `tools/install_schedule.sh` | installs/removes the launchd agent |
| `tools/models/model3.py`, `model_bs.py` | the directional models' training scripts, in `model-workspace/` |
| `tools/models/milb_translate.py` | fits `MILB_X` (the minors-to-MLB rate shifts) from `hist/`; repo only, run by hand |
| `tools/build_proj27.py` | the Mock Draft's 2027 projections → `hist/proj-2027.js`; repo only, run by hand |
| `tools/build_offseason.py` | the real 2027 projections (FanGraphs' Steamer / ZiPS) and ADP (NFBC, ESPN) once they're out → `hist/proj-2027.js` / `hist/adp-2027.js`, and the winter's moves (MLB's transaction log) → `hist/moves.js`; repo only, run by the twice-monthly off-season check (§8) |
| `tools/build_awards.py` | MVP / Cy Young / Rookie of the Year vote finishes → `hist/awards.js` from the Lahman database (SABR); repo only, run by hand each January |
| `tools/add_baserunning.py` | fills the Base Running numbers into already-built `data.js` / `hist/mlb-YYYY.js`; repo only, run by hand |
| `tools/whats_new.py` | the morning run's "anything new?" — MLB's schedule against each file's last game day; repo only, run by the workflow |
| `tools/build_home.cjs`, `tools/headless.cjs` | home's day-file lists → `hist/home.js`, by the site's own code in headless Chrome; repo only, run by `cloud_daily.py` |
| `tools/check_site.cjs` | the page check, every page at phone and desktop size; repo only, run on pull requests (`check.yml`) and before each cloud publish |
| `tools/build_injuries.py` | today's injured list from every club's 40-man roster → `hist/injuries.js`; repo only, run by `cloud_daily.py` |
| `tools/pack_hist.py` | gzips a finished season's `hist/days-*.js` / `hist/ars-*.js` into `.js.gz` and removes the plain copy; run by `cloud_daily.restamp()` and the Mac's `publish.py` |
| `tools/mock_check.cjs` | the Mock draft against Sean's real 2026 auction: plays N whole 14 × $200 auctions on the room's own logic in headless Chrome and sets them beside his draft (§8, "The Mock draft against Sean's 2026 auction"); repo only, run by hand after a change to the room's pricing or a big ranking refresh |
| `tools/mock_board2026.json` | the 2026 preseason ADP of every player Sean's room sold (FantasyPros' 2026 page, ESPN's column), which `mock_check.cjs` measures his room's nomination order against; static |

Not mirrored, on purpose: `github_site.json` / `netlify_site.json` (account config), `~/.github_token`,
`.cache/`, `logs/`, `*.joblib`, `pa_all.parquet`.

---

## 6. The schedule, and how publishing works

**`tools/daily_update.py`, every morning at 4:45** so the site is live by 5:30 (launchd agent
`com.seanvargas.draftboard`, installed by `install_schedule.sh`, whose `HOUR`/`MINUTE` set it; if the Mac is asleep it
runs at the next wake). Changing the time needs `bash install_schedule.sh` run once on the Mac — syncing the script
alone does not re-register the agent. In order:

1. `sync_tools.py` — adopt anything edited in this repo
2. `build_data.py --end <yesterday>` (MLB)
3. **publish** — so the site is current early rather than stale all morning
4. `build_milb.py aaa <year>`, then `aa ap a <year>`
5. `build_fantasy.py`, `build_history.py index`, `build_career.py`
6. **publish again**

`caffeinate` holds the Mac awake for the run. Log: `draft-site/logs/daily-<date>.log`, symlinked as
`logs/daily.log`, 30 days kept. MLB alone is ~25 min; the minors add an hour or more. Off days are cheap.

**`tools/publish_github.py`** (`python3 publish_github.py`):
1. `sync_tools.pull()` — so this push does not put an old script back over a fresh edit here
2. `publish.sync()` — copies the site files into `draft-site-deploy`, mirrors `tools/` + `CLAUDE.md` +
   `docs/site-README.md`, then **stamps** every asset reference in `index.html` with `?v=<sha1 of contents>` and
   writes `build.json`. The running page polls `build.json`; when the build id moves it reloads itself, which is
   how a phone's home-screen app picks up a publish instead of sitting on a week-old copy.
3. one commit, **force-pushed** to `main`, then waits for the Pages build and prints `LIVE <url>`

The history is **squashed to a single orphan commit on the first publish of each month** (and whenever the local
repo passes 1 GB), so `main`'s history is rewritten routinely and is not worth treating as a record. A merge
commit made here survives only as *content* — which is enough, because the content is mirrored back to the Mac.
`.nojekyll` is written on every publish. Netlify (`publish.py`) is the fallback when there is no GitHub token and
is deploy-limited.

---

## 7. Conventions Sean expects

* **Publish after every change.** On the Mac that is `python3 publish_github.py`; from a chat working on GitHub it
  is merging to `main` (with the stamps recomputed). He checks on his phone against the hosted copy; an
  unpublished change is invisible to him. Sean's main chat now works from GitHub, not the Mac.
* **Changes apply to mobile and desktop** unless he names one. `:root[data-view="mobile"]` overrides live at the
  end of `styles.css`. Position-sticky breaks on iOS under clipped ancestors — do not reach for it.
* **The player page's box height is locked.** "the height is perfect now, don't ever change unless i absolutely
  specify." Since the page became a card (§8) it takes the card's height (`sizePPage()`'s `#modal-body` branch); the
  `#xboard` branch below only runs if the page is ever drawn outside the modal again. `sizePPage()` sets `--ppage-top` from the page's offset **in the document** (`rect.top + scrollY`),
  not the viewport — measuring the viewport while the page is scrolled reads smaller every render and the boxes
  grow ~84px each time. That bug has been fixed twice; do not reintroduce it.
* Code style: dense, comment *why* not *what*, prose comments in Sean's voice, no ceremony. `app.js` is one IIFE
  with no build step, no framework, no dependencies. Keep it that way.
* The site must work offline-ish and load fast on a phone: `days-h.js` / `days-p.js` and `hist/*` load on demand only, and only the side a view needs.
* `README.md` (→ `docs/site-README.md` here) is the long-form manual and is kept up to date with real changes.
  It is deliberately **not** served by the site.

---

## 8. Open to-dos and known issues

**Everything dated before December 2026 is in `docs/HISTORY.md`** (moved word for word on 22 Dec 2026; this file had passed 960 KB). `grep` it for a
feature before changing one: it holds what Sean asked for, what was tried and what he had taken off. "§8" in a comment or an entry can mean either
file; a later entry wins. New entries go at the end of this section; move a finished month over when this one gets long.

**Standing rules** (each one's story is in the history):
* Don't bring back a look, a stat or a page he had removed unless he asks. Mock up a visual redesign before building it.
* Any later xwOBA change reports two lines beside the forecast r: Isaac Paredes by season, and the soft pull hitters' next-season bias.
* xnERA stays pure stuff and expectations: no actual strikeouts, walks or ERA in it (22 Dec 2026).
* A tap on a player opens his page as the popup from every page but the header search.
* Mock draft: nominations mostly follow the board, never a deep player early; prices come from his 2026 room (22 Dec 2026).
* Never put `filter` or `transform` on a scroller with sticky children (iOS stops painting its cells); keep a table's frame a `box-shadow` ring.
  Widen a selector with `:is()`, never by inserting a comma. A mid-line `//` swallows the code after it; use `/* */`.
* Removing and re-adding the home-screen app deletes what it saved: have him Export or turn on Sync first.
* Never pull a stat's season file or a day file onto a page that doesn't need it; phones pay for every one.

* **wOBA and xwOBA on the Fantasy splits; Pitch Efficiency (Sean, 19 Dec 2026)**: the hitters' Fantasy splits table has wOBA and xwOBA after Pts/PA (heat-mapped against the season's qualifiers). Pitchers get a **Pitch Efficiency** group — IP / start (`ipgs`: innings in games he started over starts, `ctx.IPs / ctx.GS`, a window sums the day rows whose `gs` flag is set; higher is better), Pitches / IP (`ppi`) and Pitches / PA (`ppa`, lower is better) — a card section (both sides, right column), a Leaderboard group, a rule-separated group on the Splits tab's Standard view, and the season table's IP/GS · P/IP · P/PA columns after Z-O (heat-mapped; `SBP_KEYS` in `tools/build_career.py` gained `ppi ppa ipgs`; `hist/career-bb.js`, `hist/c/*` and `hist/lg/*` regenerated with `build_career.py bb`-style `season_bb()` and `node tools/build_lg.cjs`). The season table's totals weight these by BF, so they're approximate for swingmen.

* **The draft room's boxes hold one size; the search box (Sean, 19 Dec 2026)**: on a wide room the clock box and the nomination / bid box are the Draft tab's size (three fifths of the width, left) on every tab (`box._fixTop` in `mkDraw`, inline `!important`), so they no longer stretch full width on Board / Settings. The search box shows only while the magnifier is open: the bar grows to hold it (it had been clipped behind the board), and a second tap closes it even with text in it and clears the filter.

* **The draft room's boxes full width off the Draft tab; the phone tables tidied (Sean, 21 Dec 2026)**: (1) on a wide room's Board and Settings tabs the clock box and the nomination / bid box run the page's width with 10px each side, level with the box under them, and a little taller than on the Draft tab (96 / 66px; `box._fixTop`, also called by `mkDrawLive`, whose refresh had dropped the size). The Draft tab keeps its left column. This replaces the 19 Dec three-fifths width. (2) On a phone's card tabs a table's frame is as wide as its table (a line had run past narrow ones); `freezeFirst(t)` freezes the first column of every tab table that had none (Season on the by-season tables, Player on Similar); Similar's heading read "[object HTMLSpanElement]"; Splits ▸ Standard has no empty over-header row; the Fantasy box has 12px of padding; text coloured `--stripe-line` (transparent on UNC — negative fantasy points were invisible) is `--neg-ink`, a fixed red.

* **xwOBA: line drives at 60%, pull credit by exit velocity (Sean, 22 Dec 2026: "a xwoba model that is better than the current one ... but doesnt sacrifice isaac paredes")**: two changes, in `app.js` and `tools/build_career.py` alike. (1) `XBAB.ld` 3.73 → **2.24**: LD% repeats at only r .33 and was credited at its same-season weight. (2) **`PULL_EV` −0.015** (`pullFit`): xHR/FB's Pull FB% weight (0.097) falls 0.015 a mph of EV90 over the league, never under 0 — a pulled fly ball is worth more to a soft hitter. Extra power is measured against the plain fit's home runs (`xhf0`), or it takes the credit straight back.
  - **Tests** (scratch `hx/`, the site's own `V()` on every hitter-season 2015-26, season-centred; live → new): first half → second half wOBA r .425 → .439 (better in 10 of 11 seasons), next season 300+ PA .569 → .576 (8 of 9), 100+ PA .479 → .484; the same season .833 → .828. Settings picked on 2015-20 alone also beat the live build on 2021-26 on all three forecasts. xBABIP → next season's BABIP .434 → .462.
  - **Paredes** 2022-26: .336 / .358 / .325 / .361 / .358 → .346 / .364 / .331 / .366 / .360; his next season against his xwOBA ran 6 points under-rated, now even (mean miss 23.9 → 22.7). His kind (bottom-third EV90, top-third Pull FB%, 189 pairs): 2.9 points under → 0.9.
  - **Any later xwOBA change must report these two lines** (Paredes by season, and the soft-pull group's next-season bias) beside the forecast r. Tested and refused for failing them: an EV90 term (+.004-.010 r, soft pullers 5-7 points under). Little or worse: other K% / BB% halves, HBP pulled to the league, Extra power scaled, blending in the ball-by-ball model. Hard pull hitters still run ~7 points over next season; no fix found.
  - Regenerated: `hist/career-bb.js`, `hist/c/*`, `hist/lg/*`, `hist/home.js`, `hist/topxw.js`.

* **Pull credit steeper with exit velocity (Sean, 22 Dec 2026: "fix the sluggers who pull a lot being too high")**: `PULL_EV = { at: 0.06, mph: -0.03 }` — the Pull FB% weight in xHR/FB is 0.06 at the league's EV90 and loses 0.03 a mph over it, zero from 2 mph over (was 0.097 − 0.015 a mph). `TW_HF.w.pfb` 0.097 stays only for the plain home runs Extra power is measured against. Tests (scratch `hx/`): next season's wOBA r .576 → .579 (8 of 9 seasons), second half .439 → .442 (10 of 11), 100+ PA .484 → .487 (10 of 11), same season .828 → .828; both 2015-20 and 2021-26 improve.
  - **Hard pull hitters** (top-third EV90 and Pull FB%, 269 pairs) ran 6.7 points over next season, now 5.2. About 5 of that is ordinary regression any high xwOBA has (next season = 0.73 × this one); beyond it they were 1.8 ± 1.9 over, now 0.8. Pushing the raw number to zero would underrate them for the season they had — don't.
  - **Paredes** 2022-26: .346 / .364 / .331 / .366 / .360 → .345 / .367 / .334 / .366 / .361; next-season lean −0.2 → −1.5 points, mean miss 22.7 → 23.0 (23.9 before 22 Dec). Soft pull hitters 0.9 → 0.8 under.

* **xnERA purely stuff and expectations (Sean, 22 Dec 2026: "i want xnERA to be purely stuff related and expectations, is there a way to keep that?")**: the review found xnERA forecasting worse than nERA (next ERA r .350 against .409). Offered and refused by that ask: blending his actual K% / BB% in (.430). Built instead, with no strikeouts, walks, whiffs, hit batters or ERA of his in it:
  - **xK%** (`XKS`, the Stuff side's bar / column / build-up and xnERA alike) = the league's K% + .426 xWhiff% + .382 stuff-only xWhiff% + .410 expected called strikes + .463 expected Foul% of contact, each against the league's; xBB% left it. Fitted to the next season's K%.
  - **Walks**: xBB% (his strike rates: the one input read off what he threw rather than off a model) at half its distance from the league's (`XBW`, `xbHalf`); the xBB% bar itself is unchanged. **Hit batters**: the league's rate. Batted balls: the models' GB / PU as before. No sample-size pull, no beats-his-stuff credit.
  - Every pitcher-season 2015-26, back-to-back 200+ BF (2,261 pairs, scratch `py/`): next ERA r .350 → **.387** (better in 10 of 11 seasons), next nERA .540 → **.632** (11 of 11); since 2021 .360 → .423 and .569 → .688, against nERA's .416 / .656. xK% → next K% .668 → .688. The spread is narrower (400+ BF sd .53 → .44): stuff alone separates pitchers less than results do. The Stuff models' folds have seen some of the following season's pitches, so expect live seasons a little under this.
  - nERA re-tested the same day (K%, GB%, walk and popup pulls, the contact-by-profile slopes): nothing better than .002; left alone. Hitters' xwOBA: ~100 one-at-a-time changes, none worth taking.
  - Regenerated: `hist/xngap.js` (the season table's xnERA), `hist/lg/*`.

* **The Mock draft's auction prices rebuilt on his 2026 room (Sean, 22 Dec 2026: "review the mock draft bidding logic and ensure it is as accurate as possible for my draft in 2026")**: the earlier fits matched the n-th dearest price, not who it went to. Set against his 2026 prices by board spot and kind (`tools/mock_board2026.json`), starters at spots 13-100 sold ~35% over his room, hitters at 31-60 for $14 against $19, his $70 ace came out $47, and the curve pooled his 2025 and 2026 drafts (14 Dec).
  - **`$` value** (`mkValues`, read by `mkMarket` and the $ column): his 2026 room's average price at that board spot for that kind (`MK_SLOT`) averaged geometrically with the price of his kind's n-th dearest (`MK_NTH`), scaled to the room's money. Relievers by their own order alone (his 15 Dec ask: Miller $17, Smith $13 …). 2026 only.
  - **A lot's price** (`mkNominate`): his $ × this draft's draw (`MK_SPREAD`, the spread his room's prices had at that spot; partly the draw that sets when he comes up) × the computer teams' money left (`mkInflation`, your seat left out) × bias; a cheap player is $1 or a small fight (`MK_FIGHT`). The second-keenest team that can afford him goes to that price. This replaces `MK_POOLED`, `MK_CAL`, `MK_FIT`, `MK_PAID`, `mkPace`, `mkRpMul` / `mkSpMul`, slips, wars and the star ceiling, so **the entries above that tune those are history** and `tools/mock_paid.cjs` no longer applies.
  - **60 drafts, real / mock**: spots 1-4 $83.5 / 84.0, 5-12 48.0 / 44.5, 13-30 29.2 / 30.5, 31-60 17.9 / 18.1, 61-100 10.2 / 10.3, 101-150 5.3 / 5.4, 151-200 2.4 / 2.4; top-20 average 50.5 / 50.0; $1 players 157 / 154; the $ column within ~$1 of the average paid at every stretch. `mock_check.cjs` prints this table; to re-fit, change `MK_SLOT` / `MK_NTH` / `MK_SPREAD`, not a correction on top.
  - **Still apart, on purpose**: nominations follow the board (his asks of 10-15 Dec), so lots 101-150 average $5.2 against $7.1; starters take 29% of the money against 32% because the 2027 board has one in its top 12 where 2026's had three.

* **The 20 Oct recommendations, the speed pass and the off-season refresh (items 4 and 6 of the same list)**:
  - **The day rows, one file a side and leaner**: `days.js` (31.2 MB, 8.1 MB over the wire) is `days-h.js` (16.6 MB, 3.7 gzipped) and
    `days-p.js` (12.0 MB, 3.7), and a view loads only the side it needs (`CUR.ready(t)` / `CUR.load(t)` / `ensureDays(t)`, `daysIn`, `sideOf(g)`;
    the list's `ensureView(side)`, `V()` and the pool / rank keys by side; Game Logs and Movers ask for theirs; home takes both). Opening one of this
    season's cards no longer loads any (`ensureHist(CUR.key)` had been calling `ensureDays()`: every player page fetched and parsed the whole 31 MB
    file); a filter or Game Logs loads his side. Eleven fields nothing read left the rows: `evbk` (EV by Mix bucket), `xhgb xhld xhfb xhpu` (expected
    hits by type; `ctx.xbt` keeps its shape with the second element null) and the command sums `stco stcso stci stcsi stcwi stcw` (`stcn stcs stck`
    stay, xCalled reads them). Past seasons' files keep them and are read by `LEGACY_DF` (§3). Checked with the old and new code side by side
    (scratch `speed/eq.js`): every player's `V()` under seven windows and splits, the pools, a past season, the postseason, two spans of seasons
    (one file of each layout) and the outing pool came out identical, the game logs identical but for the retired fields; home, a 30-day hitters'
    and pitchers' Leaderboard, Judge vs LHP and Skenes' game log render the same text; each page loads only its file (scratch `speed/loads.js`).
    `build_trends.py` reads the new files — and stops adding `evbk`'s bucket codes to the exit velocities (League Trends' EV90 read ~101 for
    every season, 103.5-105 now; the page is off the menus). Build side: `HITTER_DAY` / `PITCHER_DAY` without the eleven, `build_history.py` /
    `build_milb.py` write `"dayFields"`, `cloud_daily.py` / `publish.py` publish the two files, `data.js` and the two files were made from the
    current `days.js` the same way (scratch `speed/split.py`). The frozen `/xyz/` copy (3 Oct) loads both files (`DAYS_FILES` in `xyz/app.js`,
    ready once both are in): every field it reads sits before the eleven in the old layout, so its own reads and past seasons' rows keep their
    places. A day file that fails to download is
    tried twice more (1.5 s, 3 s) and then left until a reload (`loadDays`, `daysBad` by side — a pitchers' failure no longer stops a hitters'
    view); before, every redraw asked for it again, ~40 requests a second for as long as the page stayed open (scratch `speed/fail.js`). A span
    of seasons with a date window or last-N (Filters ▸ Multiple seasons) renders exactly as before with only its side's file in (`speed/span.js`).
  - **Dead code out**: every top-level declaration in `app.js` nothing referenced, round by round until none were left (ESLint's no-unused-vars
    + a TypeScript cut, scratch `prune/prune.js`): 60 of them, 79 KB — the old cards (`renderCard`, `renderHitterCard`, `renderPitcherCard`,
    `renderRawStats`, `renderSavantPlate`, Player apps), `pctRows`, `bandTiles`, `condensedBar`, `pageFilters`, `bioLines` / `moreBio`,
    `sideSwitch`, `gameLog` / `gamePitches` / `seasonPitches`, `renderKConv`, `renderXkBreakdown`, `renderWhiffCheck` / `WGAP`,
    `renderAsStarter`, `showPageCard` and the like (git has them, before this entry's merge). The unreachable renderers that are still
    referenced (`renderTrends`, `renderCallups`, Compare, `renderPlanner`, `renderClaude` …) stay, as before. In `styles.css`, the 508 rules
    whose selectors need a class or id nothing in `app.js` / `themes.js` / `index.html` produces (a prefix built in code counts as produced;
    scratch `cssprune/analyze.py`): 56 KB, 42 of them `.phcond`. Checked by every element's full computed style (custom properties included,
    sorted by name — the browser lists custom properties in an order that follows which ones the sheet declares) before and after in 92
    states (scratch `cssprune/cs2.js`): 28 pages, card tabs, menus and dialogs on a phone and a desktop, 18 of them in dark mode too. app.js 1.31 MB → 1.23 (411 → 391 KB gzipped),
    styles.css 699 → 642 KB (124 → 116).
  - **18 Dec 2026**: NFBC's ADP refreshed (106 drafts, 850 matched) and FanRanked's (760).
  - **16 Nov 2026**: NFBC's ADP is in (30 drafts since 1 Oct; 818 players matched, an `nfbc` source at weight 2 in `hist/adp-2027.js`); ESPN still has no 2027 game.
  - **The off-season refresh**: `tools/build_offseason.py` — `check`, `proj` (FanGraphs' Steamer, and ZiPS once out: every category they project,
    averaged per PA / per out, Steamer's playing time; build_proj27.py's Marcel fills the rest and the players they don't project → `hist/proj-2027.js`
    with `systems`), `nfbc` (NFBC's ADP from its drafts since 1 Oct 2026, 20+ needed → an `nfbc` source, weight 2, in `hist/adp-2027.js`),
    `espn` (ESPN's own ADP once its 2027 game opens → `espnadp`, weight 2). Each writes only when its source has 2027 data. On 20 Oct: FanGraphs
    still served 2026 (its page title says the season; the API answers a Safari user agent, a bare "Mozilla/5.0" gets Cloudflare's challenge), NFBC
    had no drafts since 1 Oct, ESPN had no 2027 game. Exercised with this year's Steamer / ZiPS and last winter's NFBC drafts standing in (1,084
    of 1,337 players matched) and the Mock Draft loaded with them. The Mock Draft's projection note names the systems once they're in. A
    **scheduled task, "Off-season data check"**, fires into this session on the 1st and 15th, November through March, 8:41 New York: it runs the
    check and any step that's out, publishes, tells Sean in a line, looks for SABR's Lahman release with 2026 in January-March (`build_awards.py`'s
    `FILES` then point at the new Box files), says nothing when nothing is new, and disables itself once everything is in.
  - **With the other chat's work of the same day** (merged on top of it): `hist/home.js` is built from both day files (`window.__homeData` asks
    for both; home uses the file until both are in, then computes the lists itself as before); the Movers page asks for both, its hitters'
    table waits for `days-h.js` and its pitchers' (`pitchMovers`) for `days-p.js`, each with its own "Loading…"; the gzipped past seasons' day
    files go through `ensureScript`'s gz path and are read by `LEGACY_DF` as the plain ones were; `pack_hist.py` looks only in `hist/`, so this
    season's two files at the root stay plain whatever the season. None of the 508 stylesheet rules is one the merged code can reach (the
    analysis re-run on it), and nothing `app.js` gained references a removed declaration (ESLint's no-undef on the merged file).

* **xK% is four expected inputs (Sean, 1 Dec 2026: "a model for xk% that uses xWhiff xcalled strikes xfoul and xbb")**: `xKStuff` (the Stuff-side xK% bar and column, xnERA and both build-ups) = the league's K% + `XKS` weights × (his − the league's) on xWhiff% .9125, expected called strikes .4692, expected Foul% of contact .4345 and xBB% −.3328 (`lgXw()` carries the league means `xnc / xnf / xnb`); ridge over every 100+ BF pitcher-season 2020-26 (scratch `t5/w.py`). Held out by season: same-season K% error 3.21 (old stuff-side fit 3.54), next season 3.81 (3.96; his own K% 3.74). The Raw side's `XKM` is unchanged. 2026: Schlittler 26.0, Cavalli 23.3, Skenes 24.6, Anderson 21.5. xnERA's xK% follows; the xK% build-up's group table (`renderXkFit`) still shows the old fit's inputs on the Stuff side and needs a four-row version if he wants it.

* **Off-season check, 1 Dec 2026**: `moves` rewrote hist/moves.js (274 players, 97 to a new club); `nfbc` refreshed from 57 drafts (827 matched). ESPN has no 2027 game yet; FanGraphs still Steamer only.

* **Sean's 2027 auction recap drives the Mock draft's computer teams (Sean, 1 Dec 2026: five screenshots of his real 14 × $200 auction, 350 lots in nomination order with the price: "Incorporate this into the cpu bidding behavior")**:
  **`hist/auction-2027.js`** (`window.DRAFT_AUC27 = {teams, budget, spots, p: {type+id: [lot, price, name]}}`) from `tools/build_auction27.py` (repo only, run by hand on the transcribed recap; names matched to `data.js`, 344 of 350 — Steele, Pepiot, Aidan Miller, Carpio, Westburg and Musgrove have no 2026 MLB line, so they're not in the pool). Where his typed prices and the screenshots disagreed the screenshots won (Langeliers $13, Wetherholt $8). In `app.js`: `mkRecap(x)` / `mkRecapPrice(r)` scale a recapped player's price to the room's money over the $1 floor; `mkMarket` and `mkDollars` (the $ column) return it; `mkNominate` uses it as the price all teams centre on — no rank `calib`, no pace brake, no slip / war for a recapped player, a smaller room mood (σ·0.25-0.45 tier), team noise / style / budget limits unchanged; `mkAiNominate` takes the available recapped player with the lowest lot number (the next one or two, by |gauss|·1.4), then the board's order for anyone he never saw. `mkReady` and `mkEnsure` load the file. Players not in the recap keep the old ADP curve. Three simulated 14 × $200 auctions (every seat bid by the computer): mean absolute miss against the recap's price 1.0-1.3 dollars on the ~250 recapped players who were drafted, 75-78 players at $10+ . The six-step calibration entries of 28-30 Nov (`calib` ranks, pace) are the fallback for unrecapped players only.
  **Mock draft | History beside the picker (Sean, 1 Dec 2026)**: the Mock draft page's bar is the page picker, then **Mock draft** and **History** (`mkTabs`, the open one pressed) on every view — setup, the draft's card, the history list and an opened past draft; History is how you switch between prior results and a new mock draft (Mock draft goes to a new draft's setup, or to the card of the one in progress).
  **Timing-neutral prices (Sean, 1 Dec 2026: "if a player gets nominated much earlier than he should ... I don't want him to go for $20 more ... and if later, not for less")**: a recapped player's computer-team price no longer takes the room's inflation (`infl` is 1) and the money-per-open-spot factor is held to 0.8-1.25, so he sells for about his recap price whenever he's nominated; the unrecapped keep the old inflation.
  **Mock draft | History is a switch of its own (Sean, 1 Dec 2026)**: not in the Fantasy bar any more — `mkSwitch(hist)` draws a centred two-button segment (`.mkswitch`) under the bar on every Mock draft view, both always showing, the open one filled; the bar keeps the page picker and Return to draft / See the results.
  **History is a table (Sean, 1 Dec 2026)**: one row a finished draft — Name (its start time unless renamed; opens the draft) · Started · Ended (`d.ended`, set in `mkFinish`; "–" on a draft kept before it) · Rename / Delete · a ★ column at the far end that pins it to the top (starred first, then newest).
  **Variability kept (Sean, 1 Dec 2026: "i like how they currently behave being decently variable")**: the money-per-open-spot clamp is back to 0.5-2 for every player; the timing fix is only that a recapped player takes no room inflation. Room mood, team noise, style and budget limits are as before.
  **Back in the bar, set apart (Sean, 1 Dec 2026: "where and what it previously was, just ... separated")**: `mkTabs` is the bar's buttons again (the `mkSwitch` row is gone), Mock draft | History to the right of the page picker with a 16px gap and a rule before them (`.mksep`); on a phone one dropdown button ("Mock draft ▾" / "History ▾", `ddOpenOn`) in their place.
  **A bar of its own (Sean, 1 Dec 2026, from a screenshot: "technically connected ... I want white space between them")**: Mock draft | History is a second `.sbviews` bar (`mkBarWith`, `.mkbar2`) in the page-picker row with 16px of page ground between the two framed bars; the rule and gap of the earlier version are gone.
  **The recap pricing is out (Sean, 1 Dec 2026: "eliminate any of the draft logic changes that we made this morning ... Aaron Judge went for $147 ... Misiorowski's default is listed as $10")**: `mkRecap` / `mkRecapPrice`, the recap branches in `mkMarket` / `mkDollars` / `mkNominate` / `mkAiNominate` and the file's load are gone — a lot's price and the nomination order are the 30 Nov logic again (ADP rank curve, `calib`, pace, inflation). A recapped player's own price made Misiorowski a $10 default (he went $10 in that league) and let Judge reach $147 (his $92 under the room's mood and a team's pull). `hist/auction-2027.js` and `tools/build_auction27.py` stay in the repo, unread. The History table and the Mock draft | History bar stay.

* **The draft room's fantasy boxes are a band of their own (Sean, 2 Dec 2026, Aranda's popup showing only the Summary with the boxes clipped away)**: in `pageHead` the Summary stays in the plate and the fantasy tiles (`pbfant`, scrolling sideways) go in a second `.mplate.pbfantband` under it, so the band's height clip can't hide them.

* **The queue is the draft board's table (Sean, 2 Dec 2026: "make the queue table look identical to the draft board table ... let me nominate in the same way")**: `mkTable(true)` draws the queue as the player list's own table (ADP · Player · Tm · Pos · Proj · $) over his queued players in his order, with ↑ / × in the action cell, and the same Draft / Nominate button on his turn (`myTurn`, offline Draft included).

* **Down-fill and ranks on every fantasy box (Sean, 2 Dec 2026: "make every box be per total and per their position(s)", "down fill their position like espn does and not upfill")**: the Fantasy tab's points-per-PA and PA-per-game tiles carry the position ranks too (every ranked tile now shows overall and at each position). **`mkAssign`** is ESPN's way: players in pick order each take the first open starting slot that fits, scanning C, 1B, 2B, 3B, SS, 2B/SS, 1B/3B, OF, UTIL, P, else the bench, and stay put; the old matching is `mkAssignMax`, still the judge of whether a pick is allowed (`mkCanAdd`, `mkFillsStarter`) and the fallback layout when greedy can't seat everyone.

* **Queue: ↑ ↓ × in columns of their own (Sean, 2 Dec 2026)**: the queue table's move-up, move-down and remove buttons are three narrow columns (`td.mkqc`) after the action cell.

* **Mock draft home, and a naming window when a draft finishes (Sean, 2 Dec 2026)**: the Mock draft | History pair is off every page. The Mock draft page opens on a home (`mkDrawHome`, `mkScreen`): **New mock draft** (the setup), **History**, and, with a draft paused, Return to draft / Simulate the rest / End this draft. Setup and History each get a **‹ Mock draft home** button in the bar. When a draft finishes in the room, `mkNameWin` opens over it — a name box (placeholder = the date-and-time name), **Save name** or **Keep default name** — then leaves the room for the home page; the finished draft lives in History only (`mk` is cleared once its room closes, so it can no longer be rewound there).

* **Fuentes and Taylor as starters on Rankings (Sean, 2 Dec 2026)**: `RANK_SP` (800311 Didier Fuentes, 691799 Grant Taylor) in `app.js` puts SP first in `pitcherRoles`, so Rankings, Draft mode, the Fantasy lists and the Mock draft's eligibility list them as SPs (the Mock draft already forced Fuentes via `MK_SP`).

* **Tier headers flush (Sean, 2 Dec 2026)**: a stuck tier bar (`li.tier > .th`) sticks at `top: 0` with no cover shadow, so no row shows above it, and every tier bar has a 3px top border in the table-frame colour.

* **"Tier 1:" bars (Sean, 2 Dec 2026)**: the tier bars read bold "Tier 1: <name>" (no white T1 box); an unnamed tier shows no name ("add a name" while editing).

* **Move N… over the rankings room (Sean, 2 Dec 2026)**: the tier picker (`#modal`) drew at z 50 under the fixed rankings room, so Move 5… seemed dead; under `body.rankroom` it is z 75 (a phone: fixed, full screen, dimmed).

* **Mock draft setup and History are full pages with just an × (Sean, 2 Dec 2026)**: `body.mkhubon` (set in `renderMock` while History or a new draft's setup shows) makes `main.wrap` a fixed full-screen sheet over the site header and bottom bar; the picker bar and ‹ Mock draft home button are replaced by a single × at the top right (`mkXRow`) that goes back to the Mock draft home. Not done yet: History's by-roster / bid-order / price-order views, why drafts ended with End draft weren't saved, auto-sim when your roster is full.

* **Mock draft History views, ended drafts saved, auto-sim (Sean, 2 Dec 2026)**: an opened draft in History has a switch — One team · All rosters (every team's roster table) · Bid / Pick order (everyone in the order bid or picked) · By price (cost, or projection in a snake). Ending a draft early (every End button) now keeps it in History with the picks so far (`mkKeepEnded`) — before, only finished drafts were saved, so ended ones vanished. When your own roster has no open spots in a live mock, `mkTick` runs `mkSimRest` so the draft finishes and saves (`mk.autoSim`).

* **Flip through teams in History (Sean, 2 Dec 2026)**: the One team view has ‹ Prev / Next › buttons and a team select over the roster table (wraps around).

* **Raw Skill, with fold-outs under it and Z-O (Sean, 2 Dec 2026)**: the pitcher card's Process section ends Z-O · **Raw Skill** (`rawsk`, `RAWSK_M`) = half the whiff side (his Whiff% and Foul% of contact percentiles averaged) and half his Strike% percentile, a 0-100 number whose bubble is itself (pool `pct.rawsk`, `placeIn`, `statsFor`). Both rows are fold-outs (▸ / ▾ on the name): Z-O opens Z-Contact% and Chase%, Raw Skill opens Whiff%, Foul% of contact and Strike%, each with its own percentile bar. Both sides of the Raw / Stuff switch use the raw inputs. Not a Leaderboard column.

* **Mock draft fixes (Sean, 3 Dec 2026)**: (1) History save hardened — a draft kept in History drops its bid history / values (the bulk of its size) and the "latest mock" copy is no longer written, and `mkHistSave` never drops the newest draft when storage is full (it removes the oldest unpinned first). (2) The Queue tab is the draft board's table (ADP · Player · Tm · Pos · Proj · $ · ☆ / Draft); an **Edit** button turns it into name · next-year position(s) · ↑ ↓ × only, **Done** goes back (`mkUI.qedit`). (3) Simulating the rest (the full-roster auto-sim and Simulate the rest) is silent (`mkSimming` mutes `mkSnd`) and shows a "Simulating the draft… please wait" window, painted before the work starts.

* **The mock room before the ESPN-style redesign is saved (Sean, 4 Dec 2026: "save the current output from this screenshot ... so that we can immediately go back to this")**: **`docs/mock-room-classic-revert.patch`** is the diff of `app.js`, `styles.css` and `tools/check_site.cjs` from main at 7f9b3ad (PR #1006, the room as it was) to main on 4 Dec 2026 after PR #1018. To go back: `git apply -R docs/mock-room-classic-revert.patch` (checked clean on that main), then restamp and publish. That room: the clock, "$ left · max bid" and Settings on one line, no team strip, the framed lot box with Skip, search / sort / position pills over the table, ADP · Player · Proj · $ columns, six bottom tabs. A branch or tag could not be created through the proxy, which is why it is a patch; a later change to those files may stop it applying cleanly, so apply it soon after any edit or re-diff against 7f9b3ad.

* **The Mock draft against Sean's 2026 auction (Sean, 9 Dec 2026: "go through and review the current mock draft logic and ensure that it matches the draft
  behavior that i sent you from the prior season. i want this review because the rankings have been adjusted a bit so i want to ensure it goes as my draft
  did")**: **`tools/mock_check.cjs`** (repo only, `node tools/mock_check.cjs [N=20]`, ~11 s a draft) plays N whole 14 × $200 auctions on the room's own logic
  in headless Chrome and sets them beside his real draft. Each draft goes through `window.__mkSim` in `app.js`, with every seat bid by the computer and
  nothing saved; `window.__mkBoard` lists the pool. His draft is `hist/auction-2027.js` in nomination order, plus the six players it can't match (Pepiot
  $13 at lot 93 and five $1s). The tool compares:
  - the n-th dearest price
  - price bands
  - money spent by lot
  - average price by stage of the draft
  - the hitter / starter / reliever split

  Each line shows where the real draft falls among the simulated ones; the 0th or 100th percentile marks a behaviour the room doesn't reproduce. What the
  re-ranked board had broken, and what changed:
  - **Ohtani was the second player.** The hitters-only lists (RotoGraphs', Pitcher List's) and the category lists rank his bat alone, so he had dropped
    to ADP 2 behind Crow-Armstrong, who became the room's ~$110 player. A two-way player's ADP is now the better of the lists' rank and the projection's
    (`mkPool`), since the projection counts his pitching. Ohtani: ADP 1, $98 in the $ column, $100-137 in the room (median $114), nominated in the first two lots in 18 of
    20 drafts (first in 12). His room paid $108.
  - **Prices by rank** (`calib` in `mkNominate`). ADP 5-10 had sold $5-10 over his 5th-10th prices, and ADP 91-150 had sold 20-40% over what his room
    paid at those ranks. Re-fitted: ADP 5 .85, 6-16 .71, 17-40 .79, 41-60 .84, 61-90 .77, 91-120 .80, 121-150 .90 (1-4, 151-260 unchanged). The n-th dearest
    player now sells within about $1 of his n-th price from rank 30 down (within $3 from rank 15); at the top: rank 3 $79 vs his $74, rank 8 $51 vs $45, rank 10 $47 vs $43.
  - **The cheap end.** The computer teams spent down to $1 a spot as soon as they could. So the room sold the last ~182 players at $1 (his 157), with only
    11 at $2 (his 34). Each team now holds back $1 for every four open spots past the first (the cap on its price in `mkNominate`). The reserve runs out
    as the roster fills, and its leftovers are the few dollars a real room leaves on the table: ~$15 a draft, his $20. Now: $1 155, $2 34.
  - **Nominations** (`mkAiNominate`). His first 14 lots went strictly down the top (Ohtani, Judge, Soto, Skenes, Witt), so the first T lots take
    |gauss| × 1.5 (2.5 after). From lot ~50 on he mixed in cheap targets: 22% of his lots 51-100 and 34% of 101-150 sold for $4 or less. So from lot 3T,
    ~15% of nominations are a cheap player 60-200 spots down the board, one the nominating team would start. Sean had asked on 27 Nov 2026 for
    "nothing extreme", and these sell for $1-4. (History since 10 Dec 2026: it threw deep players out mid-draft, see the next entry.)
  - **Pace** (`mkCum`). It now reads his draft in lot order (`MK_LOTS`). It used to read his prices sorted high to low, which put the target 4-6 points
    ahead of his room between lots 25 and 100.
  - **Simulate the rest, two bugs.**
    - It stopped around lot 170 with half the rosters empty whenever your own seat's $1 nomination sold on the spot (`mkAutoSell`: late in a draft
      nobody can top $1).
    - When that sale was the last lot, it fell through to `mkSkip` and sold the same player twice (26 players, −$1).

    Fixed: the loop counts an instant sale as progress and continues, and `mkSkip` won't sell once the draft is done.
  - **The page check's Mock draft step** had failed since 4 Dec 2026 (#1049): it expected Return to draft to bring the room back paused, but it comes
    back with the clock running. It now expects that, and it tests the top box's own Pause / Resume.
  - **Still apart from his room** (20 drafts):
    - The 7th-8th prices run ~$6 high (his 46 / 45).
    - His room kept good players for late lots (Freeman, Perez, Riley at $16-17 past lot 100), so his lots 101-150 averaged $7.1 against the room's $5.9.
    - The room drafts ~3 more relievers and ~5 fewer starters than his room, and starters take 30.5% of the money against his 32.1%. This comes from the
      2027 board, which ranks fewer starters near the top; left as the rankings' call.

* **No mock board refresh in the off-season; the Mock draft's nominations and prices re-fitted (Sean, 10 Dec 2026: "get rid of the agent we have now
  set up to daily update the mock draft board ... keep it so the daily data updates are only during season ... get the mock draft behavior to line up
  with the 2026 draft, get it as close as possible to reality", then "get rid of the random crazy out of order nominations. Like it doesn't have to be
  exactly in order of the board or even close to that. But Heriberto Hernandez and Chase Meidroth and Sean Burke shouldn't get nominated early like
  they did in my mock")**:
  - **The scheduled task** "Site daily update kick" lost its off-season branch: from 15 Nov to 14 Feb it no longer re-reads the public 2027 rankings
    and ADP into `hist/adp-2027.js` every morning or searches for new lists. It fires February through November (`50 4 * 2-11 *`, New York) and
    still kicks the daily update in season. The twice-monthly "Off-season data check" (Steamer / ZiPS, NFBC and ESPN ADP, awards, moves) and
    `moves.yml` (the winter's signings each morning) are unchanged. The ranking scrapers stay in `tools/build_offseason.py`, run by hand only.
  - **Nominations** (`mkAiNominate`, `mkNomKey`, `mkNomZ`). The 9 Dec rule above is gone. It drew one nomination in seven, from lot 42 on, from
    60-200 places down the board, which is how Burke (ADP 158), Hernández (204) and Meidroth (239) came up at lots 45-70: about 11 nominations a draft
    in the first 120 lots came from 30+ places down. Now:
    - **His place**: each player has a place in this draft's order: his ADP, times a draw fixed for him for the whole draft. A reliever's place
      starts from the geometric mean of his ADP and the rank his $ puts him at (his room nominated the closers mid-draft); a starter's from his
      ADP × 0.85.
    - **The draw**: a normal z from a hash of the draft's start time (`mk.started`) and his key, so a resumed draft keeps it.
      - z below 0 moves him up by at most a quarter: × exp(0.15 z), with z floored at −2.
      - z above 0 moves him back by × exp(z), saturating at 3×. The top ~35 barely move (the factor ramps in with the place).
    - **Each lot**: a team takes |gauss| places from the top of that order (× 1 in the first round of lots, × 2 after). A team down to its last
      dollars still nominates a starter it needs, as before.
    - **What it gives**: a good player can slip a long way, as Freeman, Riley and Seager did in his room (lots 104-124, $16-17), but a deep one never
      jumps the queue. In 60 test drafts no nomination by lot 150 had an ADP past 2 × the lot + 30 (it was 7.8 a draft).
      - Burke's earliest lot was 90 (median ~155), Hernández's 140 (~210), Meidroth's 156 (~240).
      - About one ADP 150-172 player a draft comes up in lots 87-98, at $2-6, like the $2-4 players his room took there (Ponce, Adell, Happ, Uribe).
  - **Prices**, fitted with `tools/mock_check.cjs` (16 drafts a try, ~40 tries; it now also counts deep players thrown out early):
    - **Calibration**: smooth in log ADP (`MK_CAL` / `mkCalib`). The old steps (0.9 up to ADP 150, 2.7 after) priced ADP 151-160 above ADP 140-150,
      which showed once nominations stopped following the board: Bryson Stott, ADP 155, sold for $17 at lot 108.
    - **Room mood**: wider for ADP 43-224 (σ 0.37, held to −45% / +50%). His room paid $3 for Arozarena and $17 for Freeman.
    - **Pace** (`mkPace`): the money still in the room against what his room had left after the same number of lots, raised to the 1.5th power
      and held to 0.6-1.5. It now works both ways. It applies to everyone after the first 3T lots; a star who slips meets it too.
    - **Starters past ADP 10**: × 1.05.
  - **Against his auction** (60 drafts; real / now / before):
    - Top-20 average: 50.5 / 51.4 / 53.2. Ohtani: 108 / 109-120 (the three batches' medians) / 114.
    - Price bands: $5-9 38 / 39 / 54; $3-4 33 / 33 / 27; $10-19 50 / 47 / 43; $1 157 / 149 / 155.
    - Starters: 32.1% / 31.6% / 30.5% of the money, 103 / 100 / 98 players. Relievers: 36 / 38 / 39.
  - **Still apart**:
    - Lots 101-150 average $5.4 against his $7.1, and lots 151-200 $3.0 against $2.2. His room left more good players to lots 100-150 by throwing
      cheap ones out in lots 43-100 (Santillan $1 at lot 59), which is the thing the new order won't do.
    - The 7th price is ~$50 against his $46.
    - The $20-29 band holds 19 players against his 13.

* **The Mock draft follows the board with his room's share of surprises; the $ column is the room's price (Sean, 10 Dec 2026: "So now is the mock
  draft experience and behavior almost identical to the real draft results?", then "try and narrow down all the remaining gaps", "make it so it like
  mostly goes by the general draft board order, obviously certain things can happen ... I'm also not sure if a guy going earlier than his draft board
  slot suggests should be causing his price to be much higher than the board says. Idk if that happened in my real draft, and if it did then keep it",
  and "keep it at the level the real draft had it at, because when I did the mock at a certain point it felt everyone was going way too early")**:
  - **What his draft did**: **`tools/mock_board2026.json`** holds the 2026 preseason ADP of each player his room sold. It comes from FantasyPros'
    2026 ADP page: ESPN's column, or the average where ESPN has none; 344 lots, read 10 Dec 2026. ESPN's own 2026 ADP has since been reset, and
    NFBC no longer serves 2026.
    - **Coming up early**: 17% of his room's top-150 players came up 15%+ before their slot. A player's slot is his ADP's rank among the players
      sold, set against the lot he went in.
    - **What early cost**: those players went for 29% (board 1-60) and 50% (61-150) more than players of the same slot. Players on slot went for
      about the same, and players 15%+ late for ~10% less.
    - **The mock he played**: it brought 39% of the top 150 up early, for only +5% / +21%. It had the early nominations without the reason behind them.
  - **The order** (`mkNomKey`): the board, with every player moved by his draw for the draft (`mkNomZ`).
    - **Buzz**: a draw under −0.7 (`mkBuzz`, about one player in four, 0 to 1.8) brings him up as much as 40% early, × exp(−0.3 × buzz).
    - **Slips**: a draw over 0 lets him slip, × exp(0.4 z). This ramps in over the top 35 and saturates at 1.5× his rank.
    - **Pitchers**: starters and relievers are keyed at their ADP like everyone else.
    - **Each lot** takes |gauss| × 1.2 places down the order (× 1 in the first round of lots).
  - **The price** (`mkNominate`): every team's price is multiplied by exp(tb × (0.5 × buzz − 0.05 × max(0, z))), where tb is 0.75 at ADP 1, rising
    to 1 by ADP 29.
    - A hot player costs up to ~2.5× in the rare cases; one the room is cold on costs a few percent less.
    - `MK_CAL` was re-fitted for it: ADP 4-16 a few points lower, 28-40 held at 0.7.
    - The pace (`mkPace`) is cubed. It was the 1.5th power, and following the board spends the money faster through lots 51-100.
  - **Against his auction** (60 drafts; real / now):

    | Measure | Real | Now |
    |---|---|---|
    | Top 150 coming up 15%+ early | 17% | 16% |
    | Top 150 within 15% of their slot | 29% | 58% |
    | Early premium, board 1-60 | +29% | +23% |
    | Early premium, board 61-150 | +50% | +54% |
    | Top-20 average | $50.5 | $51.4 |
    | Ohtani | $108 | ~$114 |
    | Spent by lot 100 | 76.9% | 79.5% |
    | Lots 101-150 average | $7.1 | $5.8 |
    | $1 players | 157 | 151 |

    No deep players are thrown out early (by lot 150, ADP past 2 × the lot + 30): 0 a draft. Earliest lots: Burke 105, Hernández 130, Meidroth 186.
  - **Still apart, and why**:
    - **Lots 51-150**: his room threw cheap players out in lots 51-100 (22% of them went for $4 or less, against the mock's 6%). That put good
      players later and left money for lots 101-150. Sean declined the sleeper version of that the same day ("don't add the deep sleeper things
      anymore"), and following the board keeps it out. So the mock's money goes ~3 points faster by lot 100, and lots 101-150 sell $1.3 cheaper.
    - **The 7th price** runs ~$52 against his $46: his 6th was $58, then a cliff.
    - **Pitchers**: his room drafted 103 starters to the mock's 98, and 36 relievers to its 40.
  - **The $ column is the room's price** (`MK_PAID` / `mkPaidMul`, `mkDollars(set, room)`): the curve × the room's average price over it, by ADP and
    kind (hitters / starters / relievers), fitted on those 60 drafts and interpolated in log ADP.
    - **Accuracy**: within ~$1 of the average paid all along the board. Ohtani reads $117 (paid ~$114), Crow-Armstrong $82, Witt $79, Skubal $72.
      Before, it read $98 for Ohtani and $58 for Soto, where the room paid ~$114 and ~$41.
    - **What still uses the curve**: computer teams still bid off the curve, and Draft mode's auction values (`aucBase`) keep the plain curve.
    - **Re-fitting**: after a pricing change, run `node tools/mock_check.cjs 60 sims.json`, then `node tools/mock_paid.cjs sims.json`.
  - **`tools/mock_check.cjs`** now also prints the $ column against what was paid, how closely nominations follow the board, and the early / late
    price, each beside his room. It no longer crashes after its profile: it loads `hist/auction-2027.js` once, since `require` caches it.
  - **History**: the 10 Dec entry above's "Nominations" bullets (slips to 3×, the reliever geometric mean, starters 15% sooner, × 2 after the first
    round, the room pace's 1.5th power) describe the room before this.

* **Classic is the default look again (Sean, 10 Dec 2026: "the big soft changes to everything recently, I want to revert back")**: `DRAFT_LOOK` in `themes.js` defaults to Classic (class `oldlook`, the site as it was before 17 Nov 2026); the Manrope look is Appearance ▸ Look ▸ New, stored as `draft2027.look = "new"` (a device that had picked Classic keeps Classic). Nothing else changed.

* **Soft passes and shadows taken out (Sean, 10 Dec 2026: "Make the tables like that too, like revert everything", "Shadows too")**: out of `styles.css` — the 5 Dec trial blocks that restyled the Leaderboard, home's and the player page's tables (rounded frames, history-style headers, soft pills), the soft Leaders bar / draft-prep links / desktop header buttons, and the 17 Nov "no soft shadows" block, so tables and boxes carry their shadows again. The Mock draft room's own soft styling and all functionality are untouched.

* **Mock draft buttons square (Sean, 10 Dec 2026: "Make the mock draft buttons all square formatted too")**: a final block at the end of `styles.css` sets `border-radius: 0 !important` on every button, pill, tab, select, input and window in the Mock draft page and room (`#mkroom`, `.mkset`, `.mkcard`, `.mkbar2` …), over the 5 Dec soft blocks. This includes the Queue and Rewind pills.

* **Banded Rank and Player cells (Sean, 10 Dec 2026)**: on the Leaders page the frozen Rk / Player cells of an even row take the row band (`#eceff4`) like every other column.

* **Square page top corners (Sean, 10 Dec 2026)**: the page card (`main.wrap` and its boards) has no rounded top corners where it meets the header, on every page.

* **Mock draft, round 3 (Sean, 10 Dec 2026: squares, shadows, no outer box, popup in the site's format, header overlap)**: the setup page and History (`body.mkhubon main.wrap`) and everything in the room (`#mkroom *`) have no rounded corners; the room's boxes (top box, list frame, ticker picks, side panes, windows, tab bar) have the soft table shadow; the box round the Draft board / Queue switch and the filter / search row (`.mkbar`) is gone. The setup page's header had been showing (its hide rule lost on specificity) and the page scrolled under it; it is hidden with a stronger rule and the × row has a ground. The browser's confirm for "End this mock draft?" is `siteConfirm(msg, okLabel, onOk)` in `app.js`, a square in-site window (× / Cancel / Escape / backdrop close it); the Delete-preset and Stop-syncing confirms still use the browser's.

* **Zero soft-edged buttons (Sean, 10 Dec 2026)**: a last rule at the end of `styles.css` squares every button, input, select, pill, segment and `[class*="btn"|"pill"]` element site-wide (radio / checkbox / range excepted).

* **No inner fold in the draft room's top box (Sean, 10 Dec 2026)**: the round-3 shadow rule had reached a row inside the timer box and drew a line between the clock and the money; everything inside `.mktop` but the Pause button has no shadow now.

* **Draft room in one face (Sean, 10 Dec 2026)**: every element of the room, the Mock draft setup / History pages and the in-site confirm window uses `--display` (Barlow Condensed), the face of "Paused".

* **Draft room tabs, names only (Sean, 10 Dec 2026)**: the room's bottom tab bar has no icons and no separate boxes — a flat row of names, 32px tall, so the board gets the room.

* **Filters row boxed again (Sean, 10 Dec 2026)**: the Draft board / Queue + position + search row in the room has its 2px navy box and shadow back (reverses the round-3 removal).

* **Draft room top box and tabs (Sean, 10 Dec 2026)**: the cream "Draft · teams · type" strip under the timer box is hidden (it was the odd fold); the timer box is 77px before and after the draft starts, with Start now in Pause's spot (Pause is hidden until the draft starts, `mkpre` class); the bottom tabs are 76px tall, names only. Checked headless on a phone screenshot.

* **Draft room tabs, gap, budget (Sean, 10 Dec 2026)**: the room's bottom tabs are 76px again (the earlier 76px rule had lost to the 32px names-only rule on specificity; the new block has 70 roots and 60 ids), the top box has 12px under it before the lot box, and `.mkbudget` ("$X left · max $Y", auction) is pinned inside the 77px top box at its foot, so it shows while paused. Tab height checked headless; the auction budget placement was not screenshotted (the headless draft was a snake).

* **Draft room tabs back to the icon tabs; one side margin; top box bottom border (Sean, 10 Dec 2026)**: the three names-only / 32px / 76px `.mknavb` override blocks of today are out of `styles.css`, so the tab bar is the icon-over-word bar again. The room's top box has a 2px navy bottom border, and its direct children (ticker, top box, main) share a 10px left / right margin so their edges align (headless: all 10 to 380 at 390 wide). The gap under the top box and the budget line stay.

* **Draft room phone: shorter tabs, even filter row (Sean, 10 Dec 2026)**: the room's bottom tab buttons are 38px (icons 20px, was 48 / 26); the filters box has 4px of padding above and below, and the Draft board | Queue switch, the Position menu and the search button are all 44px tall. Block at the end of `styles.css`.

* **Draft room tabs, icons back to 26px (Sean, 10 Dec 2026)**: buttons 42px, content top-aligned so the space under the labels is gone; icons 26px again.

* **Draft room, 11 Dec 2026**: filters row controls 40px (box ~49px, the nomination box's height); tab buttons 48px with 8px of space above the icon and label.

* **Draft room filters box, 11 Dec 2026**: the box is 49px tall, border-box, no padding above or below the 37px controls, so it matches the nomination box.

* **Draft room filters box shows again (Sean, 11 Dec 2026)**: the 49px box had `min-height: 0` in a flex column, so it shrank to a sliver; it is `flex: 0 0 49px` with a 49px minimum.

* **Air round the draft room's filters box (Sean, 11 Dec 2026)**: the 49px filters box has 10px of margin above and below it.

* **Queue is its own tab in the phone draft room (Sean, 11 Dec 2026)**: the room's bottom tabs are Players · Queue · Teams · Board · Settings; the Draft board | Queue switch is gone from the list pane (`mkUI.tab === "queue"` draws the queue table in `mkListPane`).

* **Draft room gaps and tabs (Sean, 11 Dec 2026)**: every stacked box in the room (timer box, lot box, filters box, table frame) has the same 10px gap above it and none below; the bottom tabs are one non-wrapping row of equal cells with nowrap labels at 11px. Not checked on a phone by screenshot.

* **The draft room's filters bar is gone (Sean, 11 Dec 2026)**: the timer box is one row, Pause / Resume / Start now at the left, the clock in the middle, the Position menu and search button (44px, Pause's height) at the right (`mkListPane` puts them in `.mkfctl` inside the top box, `mkUI._fctl` keeps them across live redraws; an open search box takes a row under them). The auction's "$ left · max $" is a line under the timer again (`.mkbline`; the earlier one sat in the title strip, which is hidden). The draft board is that much taller. Not checked on a phone.

* **The timer box back; the filters box under the nomination box (Sean, 11 Dec 2026)**: the previous entry is undone except the money line under the clock (`.mkbline`, pinned at the box's foot). The Position / search box is back between the nomination box and the board, 49px like the nomination box; the timer box, nomination box, filters box and board are all 10px apart.

* **Start now in Pause's spot before the draft (Sean, 11 Dec 2026)**: during the pre-draft minute the room's Pause button reads Start now and starts the draft (`mkGo`).

* **The room's boxes 10px apart on every tab; the money readable; one Start now (Sean, 11 Dec 2026, phone screenshots)**: the timer box no longer keeps a 12px bottom margin (it had stacked on the next box's 10px), the Queue / Teams / Board / Settings pane sits 10px under the nomination box, the "$ left · max $" line is navy under the clock (it had been white, behind the clock) with the box grown to fit, and the pre-draft Start now is only Pause's button (a second one in `.mkbtns` had sat behind it, and the `mkpre` class's grid rules had shrunk the clock). Checked by headless phone screenshots before, during and on Settings.

* **The money line not bold (Sean, 11 Dec 2026)**: the room's "$ left · max $" under the clock is regular weight.

* **Your nomination keeps its outline (Sean, 11 Dec 2026)**: the light-blue "Your nomination" box (`.mkauc.mkmyturn`) has the room's 2px navy border and shadow like the other boxes.

* **Every draft board box one size (Sean, 11 Dec 2026)**: the room's board cells (`.mkbc`) are all 52px tall (`grid-auto-rows`, the team-name row its own height), the price, name and team each one line cut short with "…" if long.

* **Draft board | Queue switch back in the filters bar (Sean, 11 Dec 2026)**: on a phone the room's Position / search box leads with a Draft board | Queue switch (`.mkqsw`, `mkListPane`) in the player card's Regular Season / Playoffs dress — the band's blue strip with 5px round the buttons, the picked one navy with white type, the other plain white words — with no outline. It sets the same `mkUI.tab` as the Players / Queue tabs.

* **Teams and Budget are two tabs (Sean, 11 Dec 2026)**: a phone's draft room tabs are Players · Queue · Teams (each team's roster, the old Roster view) · Budget (every team's money, the old Budget view) · Board · Settings; the Roster / Budget switch is gone (`mkTeamsMob` unused).

* **The Draft board | Queue switch white (Sean, 11 Dec 2026)**: its strip is white and the unpicked side navy text; the picked side stays navy with white type.

* **Queue off the bottom tabs (Sean, 11 Dec 2026)**: a phone's draft room tabs are Players · Teams · Budget · Board · Settings; the Draft board | Queue switch in the filters bar flips the list in place and the Players tab stays lit (`mkUI.plView`; an old `mkUI.tab` of queue becomes Players with the queue shown).

* **All Pos and search as tall as the switch (Sean, 11 Dec 2026)**: in the room's filters bar the position menu and the search button are 40px, the Draft board | Queue switch's height.

* **The season table's totals rows like the season rows; portrait on phones (Sean, 11 Dec 2026)**: in the season table the N Yrs and 162 Game Avg rows keep the white gap columns open (no band colour, no lines in them) and draw black cell lines (`--xl`) like the season rows, the last row closed with a black line under it (block at the end of `styles.css`). `manifest.json` asks for `"orientation": "portrait"` and `lockPortrait()` in `app.js` locks a phone's screen where the browser allows it (Android's installed app); iOS lets no web page lock rotation, so on an iPhone only Control Center's Portrait Orientation Lock keeps it upright.

* **Fantasy boxes square (Sean, 11 Dec 2026)**: the fantasy tiles on the Fantasy tab and in the draft room popup's band (`.fanttile`, `.fanttiles`, `.fantbox`, `.pbfant`) have no rounded corners.

* **All Pos and search the switch buttons' height, for real (Sean, 11 Dec 2026)**: on his iPhone the Draft board / Queue buttons came out shorter than All Pos and search (the 40px match was to the switch's strip, not its buttons); the three buttons are all set to 32px outright (`.mkqswb`, `.mkfbtn`, `.mkfsearch`), the strip round the switch 40px.

* **The phone draft room's Teams and Budget tabs (Sean, 11 Dec 2026)**: Teams is shaped like Players — a 49px filters box with a Roster | Picks switch (the Draft board | Queue dress) and a team menu (`ddOpenOn`, "Your team" or any team), then one framed table box: the team's roster by slot (Slot · Player · Tm · Proj · $) or its picks in order (Pick / # · Player · Tm · Pos · Proj · $), no outer box (`mkTeamPane`, `mkUI.teamView` "roster" / "picks", `mkUI.boardTeam`). Budget drops its inner frame; the teams' money table sits straight in the outer box (`.mkbudgetw`). A list's scroll is kept only on the same tab / view / team.

* **No zoom on a phone, for real (Sean, 11 Dec 2026, the draft room zoomed in and cut off at the top)**: `themes.js`'s `applyView()` rewrote the viewport tag on load and every resize as `width=device-width, initial-scale=1, viewport-fit=cover`, dropping the `maximum-scale=1, user-scalable=no` the room had set on 6 Dec — so a pinch zoomed again. It writes the no-zoom tag now (only when it changes). `app.js` also cancels `gestureend` and any two-finger `touchmove`, and snaps a page that got zoomed anyway back to 1 (`unzoom` on the visual viewport's resize); a phone's `html` / `body` are `touch-action: pan-x pan-y` (no pinch, no double-tap zoom). Portrait-only still isn't possible on an iPhone from a web page (§8 11 Dec entry).

* **The phone draft room's Board tab in the Queue's shape (Sean, 11 Dec 2026: "make it be structured like the queue so if ... a team had only made say 2 picks the table is not the full screen length")**: the Draft board | Picks switch is its own filters box (`.mkqsw`), then one framed box (`mkBoardPane`): Picks (`.mkpicklist`) is as long as its picks, the draft board (`.mkboardlist`, its `.mkboardw` scrolling inside) fills the screen and keeps its scroll across picks. The Teams tab's Picks view already sized to its rows.

* **By month on the Splits tab (Sean, 11 Dec 2026: "add in the splits tab for fantasy a by month split and have it show xwoba wOBA ops and fantasy points per game and per PA for each month")**: under a hitter's Fantasy splits table, `splitMonths(p, all, w, y)` draws a **By month** table — Month (March folded into Mar/Apr, October into Sep/Oct) · G · PA · wOBA · xwOBA · OPS · Pts/G · Pts/PA, then a Full season band row. G, PA, OPS and the points come from his official game logs that month under the card's scoring preset; wOBA and xwOBA are `V()` under a window of his first to last game that month (xwOBA regressed on the month's sample like any date window), xwOBA filled by its place among the season's 300+ PA hitters. Hitters only; the last three MLB seasons (the fantasy files' game logs).

* **The wide draft room's boxes lined up (Sean, 12 Dec 2026: "the ends of the boxes are all aligned", the Roster / Budget view its own box, equal gaps, "paused and timer ... centered and directly over the budget and max bid", the budget shown once)**: a block at the end of `styles.css` (`#mkroom.mkwd`, 260 `:not(#wc…)` ids to outrank the older passes): the timer box, nomination box and the filters / table column share one left and right edge with 10px between them; the timer box is a centred column — Paused / the clock, then "$ left · max $" under it, once (the title strip and `.mkbudget` copies are hidden), Pause / Resume / Start now kept at the right; the right column is two boxes — the Roster view | Budget view switch, then one table box — with its top and bottom level with the left column's.

* **Team view | Pick view on the wide room's Roster view (Sean, 12 Dec 2026)**: under Roster view the right column shows the phone's Teams pane (`mkTeamPane(true)`): a Team view | Pick view switch (`mkUI.teamSub`) and a team menu over one table, the roster by slot or the team's picks in order.

* **The Playing time box follows the card's filters (Sean, 13 Dec 2026: "the playing time box also gets adjusted by the filters like time period or PA")**: `hist/lineups.js` carries `dt` (the season's game dates) and, per hitter, `gm` — four numbers a game: day index, slot (1-9 started, 0 off the bench, −1 on the roster without playing), PA, and the starting pitcher's hand (1 L, 2 R, 0 unknown) + 3 at home (`tools/build_lineups.py`; ~740 KB, this season only). `luOf` re-sums the box from those rows under a date range, Last N days, Last N PA (counted back from the end) and the card's vs LHP / RHP and home / away splits, and the head says which ("Playing time · 2026 · last 50 PA"); the Last 15 strip stays his club's last 15 games. Past seasons have no rows and stay whole. A view with no games says so.

* **The Mock draft board is NFBC and FanRanked alone, Ohtani locked at #1 (Sean, 14 Dec 2026: "a consensus of both nfc and fanranked adps with shohei ohtani locked at #1")**: `hist/adp-2027.js` has `only: ["nfbc", "fanranked"]`, and `mkPool` skips every other list's vote. **nfbc** is NFC's own table (nfc.shgn.com, 97 drafts); **fanranked** (`build_offseason.py fanranked`, from `www.fanranked.com/api/adp/board`, last-30-days ADP = NFBC and Fantrax averaged; 760 players matched) — equal weight, the board's ADP the weighted median of the two, the projection still placing anyone neither names. A two-way player's ADP is 0 (Ohtani is #1 whatever the lists say). The other lists stay in the file, unread; delete `only` to bring them back. Refresh both with `build_offseason.py nfbc` and `fanranked`.

* **The second tier priced up (Sean, 14 Dec 2026: "it goes from high price to basically immediately $20 ... nick kurtz ... over $30 in my draft")**: `tools/mock_check.cjs` (8 drafts) showed the room selling ADP 4-35 at 0.7-0.9 of his draft's n-th prices (ADP 7-10 averaged $30 against his $44, 4th-12th prices $8-15 under) and 29 players at $20-29 against his 13, with only 3 at $60+ and 5 at $30-39. `MK_CAL` was lifted for ADP 1-40 (1-4 1.1, 5 1.0, 6 .96, 7 .9, 10 .85, 16 .88, 28 .8, 40 .72) and trimmed for 55-105 (.74 / .8 / .9 / .97) so the money still adds up. Now: 4th-12th prices within ~$4-10 of his (4th $64 vs 70, 7th $53 vs 46), top-20 average $51.3 (his $50.5), $60+ 4, $40-59 7, $30-39 11, $20-29 18 (his 13). The $5-9 band reads ~59 against his 38; left. The $ column (`MK_PAID`) should be re-fitted with `node tools/mock_check.cjs 60 sims.json` then `node tools/mock_paid.cjs sims.json`.

* **Fix: the Ohtani lock caught every hitter who also pitches (14 Dec 2026)**: `x.two` is set for any hitter with a pitcher entry in the pool (Sanoja, Vaughn …), so the lock put them at #1-#15 and Crow-Armstrong at #39. The lock is Ohtani's MLB id (660271) alone. The same-day price lift of `MK_CAL` was fitted on that broken board and is re-fitted below.

* **Prices re-fitted on the NFC + FanRanked board; nominations closer to the board; the $ column re-fitted (Sean, 14 Dec 2026: "less like way up the board nominations ... mostly in line", "refit the $ column as well as fix the mid tier count")**: `MK_CAL` lifted for ADP 1-40 and trimmed for 75-165 (`mock_check.cjs`, 8 drafts: the 4th-12th prices within ~$5 of his, top-20 average $51, $60+ 4-5, $40-59 8, $30-39 9-10, $20-29 13-16); nominations key moves players less (`mkNomKey`: buzz .15, slip .22; |gauss| × .9 places down the order after the first round); the room's reserve is $1 per six open spots (was four). **$ column** (`MK_PAID`) re-fitted on 30 drafts (`mock_paid.cjs`): ADP 1-4 $84.6, 5-12 $46.6, 13-30 $29.9 against the average paid within ~$1. **Still apart**: the $5-9 band holds ~55-60 players against his 38 and the room sells ~125 at $1 against his 157 — the money-pacing brake pushes any price I take off the middle back into it; left.

* **The Mock draft's prices fitted band by band to his 2026 auction (Sean, 14-15 Dec 2026: "rework it so it is precisely aligned and make sure to keep working until you get it to be damn near exactly aligned", and with the recap PDF: "a lot of the players in that like 40-70 range still went for teens and a couple even in the 20s ... they are all going for like $7 in that range")**:
  - **Why the 40-70 range sold for ~$7**: the cubed room pace (`mkPace`) overrode the price curve, and the reserve and the bench halving starved the late lots — by lot 150 every team had ~$17 for 13 spots and a $1-per-3-spots reserve capped every bid at $1.
  - **The room pace is off** (`room = 1`): the nominations follow the board where his room's didn't, so comparing money left by lot pushed money back into the middle. The reserve is $1 per eight open spots (`/ 8`).
  - **`MK_FIT`** (beside `MK_CAL`, multiplied in `mkCalib`): a per-slot correction fitted with `tools/mock_check.cjs` runs so each sorted price matches his n-th dearest, smoothed between neighbouring nodes so the board stays smooth (Soto ~$40, Misiorowski ~$38, Chourio ~$37).
  - **Narrower spread through the middle**: per-team noise σ 0.12 past ADP 6 (0.2 at the top and tail), room mood σ 0.08 for ADP 7-224, the hot-player premium capped at 1.3× to ADP 60 and 1.35× after, bidding wars 3% of late lots. Starters × 1.35 past ADP 10, relievers' pooled adjust 1.1, and nominations bring starters up a little sooner (× 0.62 on the key) and relievers later (× 1.6).
  - **30 drafts against his auction**: every price band inside the sims' 10th-90th range ($60+ 5 / 5, $40-59 7 / 8, $30-39 12 / 12, $20-29 19 / 13, $10-19 44 / 50, $5-9 43 / 38, $3-4 30 / 33, $2 36 / 34, $1 157 / 157); 1st-12th prices in range (7th $52 / $46); top-20 average $50.4 / $50.5; money by position H 64.7 / 63.9, SP 31.1 / 32.1, RP 4.2 / 4.0; no deep player nominated early.
  - **Still apart**: the room drafts ~97 starters / 39 relievers against his 103 / 36 (the 2027 board ranks fewer starters); lots 15-100 sell a little higher and 101-150 lower than his because his room threw cheap players out mid-draft and the mock follows the board.
  - **`MK_PAID`** re-fitted on those 30 drafts (`tools/mock_paid.cjs`): the $ column within ~$1 of the average paid at every stretch.

* **The $20-29 band trimmed (Sean, 15 Dec 2026: "can you still fix the 20-29 and 10-19")**: `MK_FIT` lowered for ADP 26-62 (26 1.07, 31 1.05, 38 1.0, 45 1.0, 53 1.16, 62 1.2) and raised for 91-113 (1.45 / 1.5 / 1.32) so the money moves later. 30 drafts against his auction: $20-29 17 (his 13, was 19), $10-19 54 (his 50, was 44), $5-9 37 (38), top-20 average $49.6 ($50.5); every band but $3-4 (27 vs 33) inside the sims' 10th-90th. `MK_PAID` re-fitted. **Undone the same day** (Sean: "just go back to 'mock before'"): `MK_FIT` and `MK_PAID` are the 14-15 Dec band-by-band fit again.

* **Relievers top-heavy (Sean, 15 Dec 2026: "mason miller a tad more than he went for last year ... Cade smith 75-80% of what mason miller did ... Louis Varland and Duran a decent bit and then the much later relievers go for less ... keep the reliever share the same")**: `mkRpMul` multiplies a reliever's 0.42 by his rank among relievers by ADP (`MK_RPT`): 1st 1.3, 2nd 1.25, 3rd 1.3, 4th 1.75, 5th-13th 0.66, the rest unchanged. 12 drafts: Miller ~$17.5 (his room $16), Smith ~$14, Duran / Varland ~$11, the next closers $3-4 (were $4-7); relievers' share of the money 4.2% median against his 4.0% (4.1% before).

* **Hader up, Smith ~$12 (Sean, 15 Dec 2026)**: `MK_RPT` = 1.3, 1.15, 1.3, 1.75, **1.4** (the 5th reliever by ADP, Hader), then 0.6 for 6th-13th. 8 drafts: Miller ~$18.5, Smith ~$12, Varland / Duran ~$10-11, Hader ~$9 (was ~$4), the next closers $2.5-3.5; relievers' share 4.1% (his 4.0%).

* **Pitchers nominated at their ADP (Sean, 15 Dec 2026: "rps end up not getting nominated close to their adp and then there ends up being a cluster up top")**: `mkNomKey` no longer keys relievers at 1.6× and starters at 0.62× their ADP; every pitcher's place in the order is his own ADP (with the same per-draft draw as everyone). Relievers come up earlier, so `mkRpMul`'s base is 0.38 (was 0.42) to keep their prices: 8 drafts, Miller ~$18, Smith ~$14, Varland ~$11, Hader / Duran ~$9-10, RP share 4.1% (his 4.0%).

* **FanGraphs' 2027 projections under the season table (Sean, 16 Dec 2026: "a new table below the season stats table that is the various projections that fangraphs also includes ... the identical columns we have in our season stats table")**: `projBlock(p)` in `app.js` (after `seasonBlock`, drawn under it on his page and in the popup) is a "2027 projections" table in the season table's dress and with its columns (`SB_H` / `SB_P`, group rules, Pos), a row per FanGraphs system that projects him. Data: **`hist/fgproj-2027.js`** (`window.DRAFT_FGPROJ = {year, sys: [[key, label]], hk, pk, H: {id: {sysIndex: [...]}}, P: …}`, ~1.4 MB, loaded on a player page, value-free in `ensureScript`) from **`tools/build_fgproj.py`** (repo only, run by hand; reads FanGraphs' `/api/projections` through `build_offseason.fg_rows` for Steamer, ZiPS, ZiPS DC, THE BAT, THE BAT X, ATC, Depth Charts and OOPSY, keeping the ones that are out). On 16 Dec 2026: Steamer, Depth Charts and OOPSY. Columns FanGraphs doesn't project (xwOBA, HR/FB, bWAR; nERA, SIERA, Z-O, PU%, Whiff%, xBB%) read "–". Re-run the script when ZiPS / THE BAT / ATC come out (the off-season check should).

* **No gap over the projections table (Sean, 16 Dec 2026: "get rid of that weird white space")**: `.sblock.fgproj` inherited the season block's 160-350px top space; it sits 28px under the key now.

* **The Mock draft's Proj column is FanGraphs' projected rate (Sean, 16 Dec 2026: "the proj column instead shows the players average projected woba across the three services ... for pitchers ... k-bb%")**: `mkProjRate(x)` (before `mkPer`) averages a hitter's wOBA or a pitcher's K-BB% over every system in `hist/fgproj-2027.js` (Steamer, Depth Charts, OOPSY on 16 Dec; ZiPS, THE BAT, ATC … join the average and the player page's projections table as soon as `tools/build_fgproj.py` is re-run once they're out). `mkPer` shows it wherever Proj shows (player list, queue, My team, team rosters); a player no system projects keeps his points per game / start (`mkPer0`). The board's order, prices and the Sort by Proj option still use projected points under your scoring; team totals stay points.

* **The player up for bid goes to the top of the draft board (Sean, 16 Dec 2026)**: in an auction the nominated player's row (`tr.mknom`, set in `mkTable`, re-synced by `mkDrawLive`) moves to the top of the room's player list and is pale yellow with his Proj bold and an UP FOR BID tag; no size change (design G's spill past the rows was taken back: it glitched the list).

* **RT Sports in the Mock draft's ADP (Sean, 16 Dec 2026)**: `build_offseason.py rtsports` reads RT Sports' 2027 rankings page (points rules, ADP column; 222 of 229 matched) into `hist/adp-2027.js` as source `rtsports`, weight 2, — **taken back the same hour** (Sean: "revert the draft board change"): `only` is `nfbc · fanranked` again; the rtsports source stays in the file, unread, and the script stays.

* **No Your players on home (Sean, 16 Dec 2026: "get rid of this your players thing")**: home's watch-list / league-team table is no longer drawn (`if (false && rows.length)` in `renderHome`).

* **The player popup full screen on a desktop (Sean, 16 Dec 2026: "take up the full page and just has an x in the top corner")**: `#xboard.xpop` fills the whole window on a desktop from under the site header to the foot, no frame or shadow, the header still showing; the draft and rankings rooms keep their inset window. Block at the end of `styles.css`.

* **Desktop popup: header usable, navy player header (Sean, 16 Dec 2026)**: while a player popup is up on a desktop the site header sits above its backdrop (z 80) and the backdrop is clear, so the header isn't faded and can be clicked; the popup's sticky bar and band are dark navy `#0c2340`. Rooms unchanged.

* **Navy popup header in white (Sean, 16 Dec 2026)**: in the desktop popup the header's text, rules and dividers are white; the buttons and xwOBA pills keep their own colours.

* **Bio and Playing time side by side (Sean, 16 Dec 2026)**: on a desktop the two boxes sit in one centred row (`.pbboxrow` in `playerView`); a phone stacks them as before.

* **Bio / Playing time level (Sean, 16 Dec 2026)**: on a desktop the two boxes start at the same height and stretch to match; the season table sits 40px under them.

* **Popup controls (Sean, 16 Dec 2026)**: on the navy desktop popup the Year / Level / Filters cells are split by 1px navy lines, and the bar and the × carry a dark shadow.

* **Table shadows back (Sean, 16 Dec 2026)**: every table box and the Bio / Playing time boxes carry a soft drop shadow (a `filter`, so it adds to their frame ring rather than replacing it).

* **Hitter card sections 4 left / 3 right (Sean, 16 Dec 2026: "either equal or +1 on the left")**: `PCT_COLS_H` left = Results · Batted-Ball Quality · Swing Decisions · Contact, right = Batted-Ball Distribution · Expected ISO · Expected BABIP. Pitchers were already 2 / 2 (Process · Swing & Miss | Command · Batted Ball), unchanged.

* **Filter chips stay dark in the navy popup (Sean, 16 Dec 2026)**: the white-text rule for the navy desktop popup header no longer reaches the filter chips ("last 100 PA ×"); their text is near-black.

* **Fantasy is the Mock draft; a Depth charts tab (Sean, 16 Dec 2026)**: Rankings / Draft mode, the Fantasy leaderboard, Scoring settings and League are off the menus and routes (`#rankings`, `#draft`, `#fantasy…`, `#league…` land on the Mock draft; their code stays). The header is Home · Leaders · Pitching+ · Movers · Mock draft · Depth charts · Settings; Depth charts is Bullpens · Lineups · Rotations in one page picker (`DEPTH_PAGES`; `#depth/lin`, `#depth/rot` are the existing projected lineups and rotations). The phone's bottom bar is Home · Leaders · Mock draft · Depth charts · Settings and scrolls sideways when the tabs don't fit. Fantasy points stay on the Leaderboard as the Fantasy column set (Filters ▸ Stats), scored with the current preset.

* **Header buttons as tabs (Sean, 16 Dec 2026, design B of the header-button canvas)**: on a desktop the header's pages are plain white words 28px apart with no boxes; the current page is the band's ink, bold, with a 5px ink bar at the header's foot on the red rule; hover shows a faint white bar. The block at the end of `styles.css`. A phone is unchanged.

* **No `filter` on table scrollers (Sean, 16 Dec 2026, Gausman's season table on his iPhone drawing blank cells past K%)**: the 16 Dec "Table shadows back" `filter: drop-shadow` on every table scroller made iOS Safari stop painting a sticky-column table's cells partway across. The filter is on the Bio / Playing time boxes (`.pbinfo`) only; tables keep their frame ring. Never put `filter` (or `transform`) on a scroller with sticky children.

* **No page picker on the Mock draft home (Sean, 17 Dec 2026: "doesn't have that useless mock draft button up top anymore")**: `mkDrawHome` no longer draws `mkChrome`'s picker bar; the page opens on the Mock draft heading.

* **The Mock draft home with a draft desk (Sean, 17 Dec 2026)**: with no draft, the home is "Mock draft" at the left, New mock draft and History side by side under it (outlined, shadowed), and an original cartoon of three made-up analysts at a "Sean's Draft Desk" under a Draft Night board in the space below (`.mkdesk`, an inline SVG in `mkDrawHome`). Not a likeness of anyone real or ESPN's set.

* **Navy outline on the Mock draft home's buttons (Sean, 17 Dec 2026)**: New mock draft and History have a 2px dark navy (`#0c2340`) border.

* **Mock draft Trends (Sean, 17 Dec 2026: "a new button on the mock draft page ... shows data on all the players for all the mocks that have been done ... flip between snakes and auctions and then also filter on time frames")**: the Mock draft home has a third button, **Trends** (`mkHview = "trends"`, `mkDrawTrends`, a full screen with the × like History). It reads every draft in History (`mkHist()`, finished and ended), with a bar: Auction | Snake, All time · Last 30 days · Last 7 days · Last 5 drafts, All · Hitters · SP · RP (`mkTr`). Summary boxes: drafts, your average spend on hitters / SP / RP (auctions) or your average first pick (snakes), your average finish by starters' projected points (`mkHRows`). Table, sortable: Avg $ / Avg pick, Low / High (Earliest / Latest), Avg lot / Avg round, Drafted (n of N), You bought / You took, your average, Vs room (auction), the current $ column (`mkDollars(mkSet, true)`) and ADP. Auctions add **Your money left, by lot** (after lots 25 / 50 / 100 / 150, your share of the budget unspent against the room's). Drafts deleted from History drop out.

* **The Mock draft board is Cockcroft's alone (Sean, 17 Dec 2026: "since we draft on espn ... use his rankings ... dated to december 2 ... make sure the mock draft bidding behavior is updated")**: `hist/adp-2027.js`'s `espn300` source is Tristan H. Cockcroft's 2027 points-league top 300 as updated 2 Dec 2026 (the same ESPN story id 35437997; 298 of 300 matched by ESPN id through `hist/ids.js`, else name + club — Teruaki Sato and Kaima Taira have no MLB line and are left out), `only: ["espn300"]`, so the board's ADP is his rank; the projection still places anyone he doesn't list, and Ohtani stays locked at #1. His list ranks starters higher than Sean's 2026 room paid them, so the starters-past-ADP-10 price multiplier in `mkNominate` is 0.92 (was 1.35): 12 drafts, starters ~34% of the money (his room 32%), top-20 average ~$49 ($50.5), Ohtani ~$103, every price band near his. Skubal (Cockcroft's #3) tops starters at ~$90 against the $70 the room's best starter went for. `MK_PAID` re-fitted on 30 drafts (`mock_paid.cjs`). To go back to NFBC + FanRanked: `only: ["nfbc", "fanranked"]` and the multiplier 1.35.

* **Pitcher prices fitted to his league on Cockcroft's board (Sean, 17 Dec 2026: "close the remaining gaps")**: starters are priced by their rank among starters (`MK_SPT` / `mkSpMul` in `app.js`: the 1st ×0.83, 2nd ×0.9, 3rd ×0.95, the rest past ADP 10 ×0.88); the top reliever's `MK_RPT` is 1.15 (was 1.3); `MK_FIT` lifted for ADP 6-18 and 91-138 and trimmed for 53-80; per-team price noise σ 0.24 for ADP 41-224 (was 0.12). 30 drafts against his auction: dearest starter $70 (his $70, was ~$84), starters 32.7% of the money (32.1%), top reliever $17 ($16), #1-#4 prices $106 / 94 / 75 / 69 ($108 / 92 / 74 / 70), top-20 average $48.8 ($50.5). `MK_PAID` re-fitted. **Still apart**: the room buys ~46 relievers to his 36 (keying deep relievers later in the nomination order didn't move it — teams fill their pitcher slots with whoever's left), and ~63 players go for $10-19 against his 50 with ~31 at $5-9 against 38 (lots 51-100 sell ~$1.5 high, the money pace pulls it back there).

* **The $ column is the price curve again (Sean, 17 Dec 2026, the room's list reading Schlittler $42, Judge $35, then into the $20s: "I'd like the $ values to kinda sorta match the price curve")**: `mkDollars` no longer multiplies by `MK_PAID` (the room's average paid, which pulled ADP 6-20 to 0.75-0.86 of the curve and lifted 75-150 to 1.2-1.6×, flattening the column). The $ column is his league's n-th price for the player's ADP rank, scaled to teams × budget, with the relievers' `mkRpMul`. The computer teams' bidding is unchanged. `MK_PAID` / `mkPaidMul` stay in `app.js`, unused.

* **Back to the NFBC + FanRanked board (Sean, 17 Dec 2026: "let's not use his rankings, let's use the consensus one we previously had")**: `hist/adp-2027.js` `only: ["nfbc", "fanranked"]` again (Cockcroft's `espn300` stays in the file, unread), and `mkSpMul` is ×1.35 for starters past ADP 10 as before the switch (`MK_SPT` unused). The other 17 Dec fits (`MK_FIT`, `MK_RPT[0]` 1.15, noise σ 0.24) stay.

* **RT Sports joins the Mock draft board (Sean, 17 Dec 2026: "add rt sports points leagues adp and make it equally weighted between the three")**: `hist/adp-2027.js` `only: ["nfbc", "fanranked", "rtsports"]`, each weight 1, so a player's ADP is the median of the three (RT Sports' points-rules ADP, 222 players, read 16 Dec by `build_offseason.py rtsports`; a player it doesn't list is ranked on the other two). Prices were not re-fitted for the new board.

* **Prices re-fitted on the three-source board (Sean, 17 Dec 2026: "re run the price check")**: `tools/mock_check.cjs` (14-16 drafts a try): `MK_FIT` lowered for ADP 8-91 (0.8-1.06) and raised for 101-188 (1.35-1.5, 163 1.15, 188 0.95); the computer teams' reserve is $1 per three open spots past the first (`/ 3`, was eight). Against his auction: top-20 average $50.9 ($50.5), #1-#6 and #10-#12 inside the sims' range, money spent by lot 100 79.6% (his 76.9%, was 81.7%), lots 101-150 $6.6 ($7.1, was $5.5), lots 51-100 $11.7 ($10.5). Still apart: the 7th price ~$53 ($46), $3-4 players ~19 (33), $1 ~168 (157), lots 151-200 $1.5 ($2.2), ~96 starters (103) — the board-following nominations spend the money before the tail.

* **The pitchers' season table: SIERA, nERA, xnERA, no ERA (Sean, 18 Dec 2026)**: `SB_P` starts SIERA · nERA · xnERA · Z-O (ERA out; the projections table under it follows). A season's xnERA is nERA − his `hist/xngap.js` gap (`sbpOf` sets `bp.xnera`), BF-weighted in the totals. An hour-earlier change to the Leaderboard's Standard set was reverted.

* **SIERA and xnERA heat-mapped in the season table (Sean, 18 Dec 2026)**: `SB_HEAT_P` / `SB_LO_P` carry both (lower = better), their pools in `sbPoolP` among each season's qualified pitchers; `hist/lg/*` rebuilt. The Leaderboard's Standard set is back as it was (rating, xnERA, ERA …).

* **Splits tab: two bars (Sean, 18 Dec 2026: "the first bar allowing us to select the stat type ... the second is like by month handedness")**: `renderSplitsTab` on both cards has a stat bar — **Standard** (the season table's columns a split can carry: hitters wOBA · xwOBA | G PA HR R RBI | BB% K% | BABIP | AVG OBP SLG OPS ISO; pitchers SIERA · nERA · xnERA · Z-O | G GS IP | K% BB% K-BB% PU% GB% | Whiff% xBB%, SIERA / nERA / xnERA / K-BB% / xwOBA heat-mapped against the season's qualifiers), **Fantasy** and **Raw** (the old two) — and a split bar (`.spby`): **Platoon**, **Home / Away**, **Month** (Mar/Apr … Sep/Oct, from the game logs), **Starter / Reliever** for a pitcher who did both; `state.spMode` / `state.spBy`, per visit. Counts and the slash line from the official game logs (hand splits estimated from each day's Statcast rows), rates `V()` in that split or month window, xnERA from the pool's stats there. Month needs the fantasy game logs (last three MLB seasons). `splitMonths` stays in `app.js`, unused.

* **The season table's xnERA matches the header (Sean, 18 Dec 2026, Logan Webb)**: `hist/xngap.js` had been built from the xnERA of 25 Nov (beats-his-stuff, the sample pull, stuff-only rates); it is rebuilt from today's xnERA by `window.__xnGap(year)` in `app.js` (the pool's own `st.xnera`, every MLB season 2015-26; scratch `/tmp/claude-0/xg.cjs`). Rebuild it the same way after any xnERA change.

* **Prices re-fitted on the 18 Dec board, and the off-season check re-fits them (Sean, 18 Dec 2026: "when this review gets done and updates happen the mock draft bidding logic also gets properly updated")**: `MK_FIT` lowered for ADP 45-91 (0.68-0.97) and raised for 101-246 (1.25-1.6, 216 1.2, 246 0.8), checked with `tools/mock_check.cjs` (12 drafts): every price band but $3-4 / $2 inside the sims' 10th-90th, lots 51-150 averages in range, top-20 average $51.5 (his $50.5). Still apart: the 7th price (~$53 vs $46), $3-4 players ~15 (33), lots 151-200 ~$1.4 ($2.2) — the room is out of money by then. The "Off-season data check" now runs `mock_check.cjs` whenever it refreshes an ADP source and adjusts `MK_FIT` until the bands sit back in range before publishing.

* **Your picks green in the draft room (Sean, 18 Dec 2026, red, then green, then "faint like the navy", then a shade darker: 20%; the picks list runs the box's full width)**: every pick or win of yours on the Picks list (`li.me`) and your row in the Teams / results / History tables (`tr.mkmine`, which had been the faint blue accent wash) is a faint green (10%), the Picks rows with a soft green bar at the left, on every row.

* **Mock draft home: no picture, one centred column (Sean, 18 Dec 2026)**: the draft-desk cartoon is gone; the home's buttons (New mock draft / Return to draft …, History, Trends) stack in one centred 320px column with a real drop shadow, the heading and note centred.

* **A ceiling on the stars' auction prices (Sean, 18 Dec 2026, a mock with Crow-Armstrong $154 and Ohtani $136: "way too exorbitant")**: in `mkNominate` no computer team values a top-40 player past his $ (`mkMarket`, with any bias) × 1.2 for the top ADP and × 1.3 after, times a 0.92-1.08 draw. 12 drafts: #1 price 94-117 (his room $108), #2 77-103 ($92), top-20 average $49.5 ($50.5); Crow-Armstrong 77-103 (was up to 138+).

* **Full screen in the draft room (Sean, 18 Dec 2026)**: the room's Settings window has a Full screen On / Off button (the browser's Fullscreen API on the page; leaving the room exits it). An iPhone's Safari can't put a page full screen, so there it reads "Not here" with a note to add the site to the Home Screen, which already runs without Safari's bars.
  **Desktop only (Sean, 18 Dec 2026)**: the Full screen row isn't drawn on a phone (`data-view="mobile"`).
  The test is a mouse-driven device (`(hover: hover) and (pointer: fine)`), not `data-view`: the room forces the phone layout on a desktop too (`mkForceMobile`), which had hidden the row there.
  **The test is the device, not the pointer (Sean, 18 Dec 2026, still missing on his computer)**: the row shows unless the browser is an iPhone, iPad or Android phone (user agent, and an iPad posing as a Mac by touch points).

* **Clean-up (Sean, 22 Dec 2026: "Delete any other left over useless code and stuff and clean up the site")**: nothing a reader sees changed.
  - **`app.js`** 1.78 → 1.69 MB: the unreachable pages (League Trends, Call-up Watch, Compare, Weekly Planner, Claude rankings, Eligibility, Notes, the Pitching+ board), every `if (false)` / constant-off branch (`XN_STUFF`, `EXTRAS`, `SB_CLUB_ROWS`, `TW_WIN_ON`, `PHONE_ALL` …) and what only they used (`MILB_X`, `MILB_EQ`, `splitMonths` …). The four pages hidden on 16 Dec 2026 followed the same day (next entry).
  - **`styles.css`** 1.58 → 1.01 MB: rules whose class or page no longer exists, declarations a stronger rule with the same selector always beat, and the specificity padding rewritten at the same weight — `:root` × N is `:root:not(._._…)` (one `._` a root) and `:not(#a1):not(#a2)…` is `:not(#_#_…)` (one `#_` an id). Write new overrides that way. `_` is never a real class or id.
  - **Files**: `hist/trends.js` + `tools/build_trends.py` and its steps in the daily job, `hist/talent.js` (226 KB loaded on every visit for the retired `ppn` / `tra9`), `hist/claude-2027.js`, `tools/mock_paid.cjs`, `icons/logo-tile.png`, 21 stray screenshots. All in git before this commit.
  - **`tools/check_site.cjs`** passes in full again (40 steps): its Mock draft and bar steps still expected the November room. `MAXWAIT` shortens its waits, `ONLY=^(home|mock)` picks steps (keep `home`, it opens the site).
  - **How it was checked**: every element's computed style (208 properties, before / after pseudo-elements too) under the old and new stylesheet in 400+ page states — phone and desktop, light and dark, four colour schemes, both looks — no difference; page content old against new in 36 states, the same.

* **The four hidden pages are gone, and a phone redraws far less (Sean, 22 Dec 2026: "get rid of those hidden pages too", "Any other improvements the site can make?")**:
  - **Out**: Rankings / Draft mode, the Fantasy leaderboard, Scoring settings and the League page (hidden 16 Dec), with their styles, `hist/ids.js`, `tools/build_ids.py` (and its step in the daily job) and `tools/league_fixture.cjs`; also the card's Watch button (home's list it fed went on 16 Dec). `app.js` 1.69 → 1.45 MB, `styles.css` 1.01 → 0.95 MB. Their old links land on the Mock draft. Home's draft-prep links are Mock draft and Bullpens (two had pointed at the removed pages).
  - **Nothing saved is touched**: his rankings lists, drafted players, league and scoring presets stay in the browser and in `SYNC_KEYS`; the card's and the Mock draft's scoring menus still offer his saved presets, but nothing on the site edits one any more. To bring a page back: git, before this commit.
  - **One redraw for a bunch of files** (`drawSoon`, called by `ensureScript`): a player's page asks for twenty-odd files and each one redrew the whole page. The files the page is waiting on (his career, a season, day rows) still draw at once; the garnish (`hist/lg/*`, lineups, Similar, awards, `xngap` …) shares a redraw at most every 0.7 s. On a phone-speed test (Chrome slowed 4×) the time frozen on Judge's page fell from ~11 s to 2-3 s and on Skenes's from ~9 s to 2-3 s, the season table no later. A new file nothing waits on goes in that list.
  - **The Leaderboard** no longer counts players at every position for a menu that hasn't shown since October (`renderTabs`, `renderFilterPanel` out): its rows are up in ~1.7 s against ~2.8 s in the same test.
  - The day files on the Leaderboard and player pages are the 4-second background warm-up (28 Oct 2026), on purpose — not a page asking for them.
  - `tools/check_site.cjs` takes `VIEW=phone` or `VIEW=desktop`, so the two sizes can run side by side.

* **Movers and Bullpens open faster; dark mode readable again (Sean, 22 Dec 2026: "Ok so 3, what about any formatting and template / theme changes too")**:
  - **Movers** (~3 s → ~1.3 s on the phone-speed test): `hist/home.js` also carries the page's two tables at its default 30-day window (`mv`, `mvPack` / `mvStored`; 39 KB, ~9 gzipped), drawn until the day file and last season's file are in, then the live rows take over (the same rows). A name tapped before that opens his window once they're in (`flawPopSoon`). The daily build writes it with the rest (`window.__homeData` now also waits for last season's file).
  - **Bullpens** (~3.5 s → ~2.4 s): outings read straight off the file's rows; expected points per start rebuild only his starts (`fantFill`); `V()` sums a window's rows with plain loops instead of a closure per field, which every date range and Last-N view gains from; `offSeason()` asks the clock once a minute. Checked against the live site: Leaderboard, Recent, Fantasy columns, Movers in four views, Bullpens and three players' every tab, row for row the same.
  - **Dark mode**: the row band was a fixed near-white (10 Dec), so every other row's white names couldn't be read. It is `--rowband` now, with a dark value; use it for any banded row. The Committee chip and the page-size menu were white on white / navy on black.
  - **Phone**: the season table sits 26px under Bio / Playing time (the 16 Dec row wrapper had left 156px), and the Lineups / Rotations tables line up with their bar (12px each side).
  - **Desktop Movers' Δ column was invisible** in every mode: it used `--stripe-line`, which is clear on Carolina blue. It is `--delta-ink`, red, lighter in the dark. Never colour text with `--stripe-line`.
  - **Theme options mocked up, A was built, see the next entry**: A navy bars, B today's light blue with navy type on it, C white bars. White type on Carolina blue is 2.4 to 1 contrast (4.5 is the readable minimum); navy on it is about 6.

* **Navy bars: Carolina navy is the default theme (Sean, 22 Dec 2026: "Do option A")**: navy carries every bar, header, table head and the player banner on a phone and a desktop alike; Carolina blue (navy type on it) marks only what's picked — the current page, the sorted column, the page number, Regular Season | Playoffs, the Settings tab, Job safe — and the thin rules on navy.
  - **Where**: the `unc-navy` scheme in `themes.js` (its `phsep` token keeps the phone's header and the bars' outline navy), with its picked states in the `data-scheme="unc-navy"` block at the end of `styles.css`. A new picked state on a band needs a line there, or it draws navy on navy.
  - **Every device moves to it once** (`draft2027.navy1`, as the UNC move did); a colour he set in the customizer stays saved there. The light-blue look is still the `unc` scheme: to go back, make it the default in `themes.js` and `defaults.js` with a new one-time flag.
  - **One name size**: Movers, Bullpens and Depth charts names are 13px like the Leaderboard's and home's (they were 15).
  - **Dark mode, the draft room and the Fantasy boxes**: both are drawn on white, so they take the light palette inside (`#mkroom`, `.fanttiles`); their type had been near-white on white.
  - Checked with a contrast scan (every piece of text against its ground) over ~50 page states a size, light and dark: nothing on a bar under 2.6 to 1. What's left under it is white type on the pale middle of the heat map, as before.

* **The design round (Sean, 22 Dec 2026: "Do 2, 3, 4, 5, 6, 7" of seven suggestions; the first, Bio under the season table on a phone, he left out)**:
  - **Heat map**: `pctStyle` keeps deepening past the 95th (to `rgb(140,13,27)`) and under the 5th (to navy), where Savant's scale stops; the percentile bars and the header's pills stay Savant's. The Leaderboard's other columns take a light wash (`softHeat`, `--soft`, class `softheat`, none in the middle fifth); Table format ▸ **Light heat map** turns it off (`state.tbl.soft`), **Full heat map** is the old switch.
  - **Mock draft home** (`mkHomeBoxes`): under the buttons, his last five drafts (top player, share spent on hitters, finish) and the top of the board (15, 10 on a phone; $ when his room is an auction). An opened past draft's view buttons were cut in half; fixed.
  - **Table headers keep a stat's own capitals** (xwOBA, nERA, wRC+, Player): one rule at the end of `styles.css` takes `text-transform` off every `th`, the Mock draft room's too. Type headers in `app.js` the way they should read.
  - **Lineups / Rotations tinted** by projected wOBA (bats) and ERA (starters), FanGraphs' 2027 systems averaged, against the clubs' projected regulars; no system projects xwOBA or nERA. The one-club tables have the column.
  - **Pitchers' Workload box** beside Bio (`workBox`, the Playing time box's twin): starts, innings, IP / start, pitches an inning and a batter with percentiles, pitches and batters a start, and the last ten pitch counts when `fantasy.js` is already in (it never fetches it). The season and projections tables run the full width of the boxes above on a desktop.
  - **Settings ▸ Appearance**: the long paragraphs are a line each.

* **One soft shadow on every table (Sean, 22 Dec 2026: "add it to all of them")**: home's tables, the season and projections tables, every table in the player page's tabs and the Mock draft's History / Trends had none; they carry the Leaderboard's `0 4px 16px rgba(0,0,0,.12), 0 1px 3px rgba(0,0,0,.08)` beside their own frame lines (block at the end of `styles.css`; a `box-shadow`, never a `filter`). The tab boxes (`.btabbody .rollbox`) no longer clip, which had cut it off at the sides; `.btabbody` still does. The Flat look keeps none.

* **Regular Season | Playoffs is a bar of its own (Sean, 22 Dec 2026: "make the regular season and playoff ... selector separate from the rest of the ... standard stats table")**: `viewBar` with class `sbkind` in `seasonBlock`, just under a hitter's Standard / Batted Ball … bar, in that bar's dress. Both bars sit under the title ("Standard batting") and over the table (his ask an hour later; `box.prepend(hd)`) (picked side white). The strip on the table's top edge (`.sbtabs`) and the code that sized it to the table are gone; its old CSS rules match nothing.

* **An opened draft in History is one scrolling page (Sean, 22 Dec 2026: "make the draft history for each draft be full tables and the page requires scrolling")**: under `body.mkhone` (set in `mkDrawHist`, cleared by `renderMock`) the page (`main.wrap`) scrolls and every table is whole, in all four views; the one-screen flex page before it had squashed All rosters' tables to slivers. A team or view change keeps the scroll, another draft opens at its top (`mkHlast`). The × row stays at the top on the page's own ground (it had been a grey strip on History, Trends and setup too). The list of drafts and Trends still scroll inside their one table.

* **The review's mistakes fixed; the draft room and player pages lighter (Sean, 22 Dec 2026: "them all except show me what 13 looks like before doing it and also same with 14", of 26 recommendations)**:
  - **Speed**: 61 `#mkroom:has(.mkmain.split)` rules, `tr:has(+ tr.tot)` and a few `body:has(…)` / `html:has(…)` made every text change restyle the whole page: 85 ms a clock tick in the draft room, 97% of a phone-speed processor. They are classes now (`mksplit` on the room, `btot` / `bgap` on a table's row, `data-pg` and `mkhistpg` on `<html>`, `mkroomon` for the room's dropdowns): 0.4 ms a tick, 12%. Player pages do about 30% less work. **Never write a `:has()` that starts at `:root`, `html`, `body`, `#mkroom` or a table row**; set a class where the page is drawn.
  - **Mock draft**: a hitter who threw a mop-up inning, or a pitcher who batted once, is one player in `mkPool` (both only with 100+ PA and 80+ batters faced). 35 hitters had carried 50-70 points of a made-up relief season: Javier Sanoja was 68th and sold for $17, now $1.
  - **Year over year**: a pitcher's expected rates are on each season's own level (`xAdj` in that season's dataset), so they match the xnERA tab; a hitter's pieces are the xwOBA tab's park-neutral numbers with Parks a row of its own.
  - **Walk rate** (`renderBBBuild`) is the xBB% formula itself, ending on the site's xBB% (`BBCONV` is gone). A hand split has no IP / start.
  - **Below Triple-A** there is no xwOBA anywhere (it had repeated the wOBA); a player with no MLB seasons shows his minors lines without asking.
  - **Glossary** (`GL_LIST`) and **How this page works** rewritten to what the site shows, in American spelling; every printed "colour" is "color".

## 9. Things only Sean can do

Nothing in this repo runs. Ask him to run these on the Mac, and to publish afterwards:

```
python3 build_data.py --end YYYY-MM-DD    # rebuild today's numbers
python3 build_history.py 2024 2023        # rebuild past seasons
python3 build_history.py index            # search index (run build_career.py after)
python3 sync_tools.py --dry               # show what this repo would change on the Mac
python3 publish_github.py                 # publish
tail -f logs/daily.log                    # watch the 5:30 job
```

If a script edited here does not seem to have taken effect, have him check the top of `logs/daily.log` for the
`sync_tools:` lines — "updated …" means it was adopted, "keeping the local one" means the Mac's copy had also
changed and the repo's copy is sitting in `logs/tools-conflicts/`.

## 10. The football site moved out

The fantasy football site Sean asked for on 13 Oct 2026 lived in `football/` here for a few hours, then got a repo of its own (Sean: "make
it so the baseball and football apps/sites are two different ones not one intertwined one"): **`seanvarg13/fantasy-football`**, live at
https://seanvarg13.github.io/fantasy-football/, with its own CLAUDE.md, build scripts, update workflow and home-screen app. Nothing here
links to it; `football/index.html` is only a forwarding page for an old bookmark. Football work happens in that repo, not this one.

## 11. The basketball site is its own repo

Sean asked for a fantasy basketball site on 16 Oct 2026 ("ok could we make a basketball site too"): **`seanvarg13/fantasy-basketball`**,
live at https://seanvarg13.github.io/fantasy-basketball/, with its own CLAUDE.md, build scripts (pbpstats + ESPN), nightly update and
home-screen app — built like the football one, as a repo of its own (Sean created the empty repo and turned Pages on by hand; neither this
session's GitHub credential nor the workflow token may create repositories or Pages sites). Nothing here links to it. Basketball work
happens in that repo, not this one.

**The home-screen icons** (Sean, 16 Oct 2026, from two photos — "a black figure out jake bauers how he looks here", "the black figure of braylon
mullins" — then "crop the player as a png", "make those silhouettes, and also make the baseball and basketballs cartoonish", "make sure the
silhouettes are clean", "add an outline to bauers too and make both of them have a shadow", "bauers have an all sides shadow so the white doesnt
blend in with the baseball", and finally "i simply want the baseball and basketball to be more cartoonish like the above images", "dont have the
shadow at the bottom or below the balls"): `icons/icon-{512,192,180,32}.png` here (Bauers, the baseball) and in the basketball repo (Mullins'
jump shot, the basketball). The figures are SAM cut-outs of his photos smoothed on a fine grid (scratch `/tmp/claude-0/sil/bauers-smooth.png`,
`mullins-hires-cut.png`), drawn black with a thin cream outline — Bauers 98% of the icon's height and bottom-bled with a shadow on every side,
Mullins 94% centred with a drop shadow — over the sites' Carolina blue. The balls are drawn after his two reference drawings (scratch
`icons2.py`): the baseball a flat cream ball with a soft highlight blob at the upper left, a shaded crescent at the lower right and two thick red
seams with V stitches, no outline; the basketball cel-shaded — a lighter region over the top right, a darker shadow side at the lower left and
under the lower seam, a mid rim band — with thick black seams in the reference's perspective, a light edge on one side and a grey bevel on the
other. No ground shadow under either (asked for, then taken off). iOS keeps the icon it saved: remove the web app and add it again to see a new
one — **and removing it deletes everything the app stored** (17 Oct 2026: Sean's saved rankings lists were gone from his phone the day after the
icon change; a home-screen web app has its own localStorage, separate from Safari's, and a re-added app starts empty — rankings, tiers, drafted
players, fantasy presets, Appearance). Never suggest remove-and-re-add again without saying so and having him Export his lists (Rankings lists ▸
Export) or turn Sync across devices on first. The sync pull itself can no longer drop the lists: `syncNow` keeps this device's saved lists when
the gist's copy is empty or missing (and pushes them back), and backs up the copy it replaces the way `save()` does, so Rankings lists' Restore
line can bring them back.
