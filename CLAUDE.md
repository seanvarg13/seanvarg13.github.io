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
| `hist/` | **generated** — one file per past season/level, plus `index.js` (search index), `career.js`, `minors.js`, `ids.js` (the League tab's player-ID crosswalk); a finished season's day and arsenal files are gzipped, `hist/days-2025.js.gz` (§8, "The site under 1 GB") |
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
| `build_trends.py` | `hist/trends.js` | League Trends: every MLB season's league totals (hitting rates pooled over every pitch / swing / batted ball from `hist/mlb-YYYY.js` rows + this season's `days-h.js`) and per pitch type from each pitcher's `ctx.arsenal` (usage, velo, IVB, HB, spin, Whiff%, xWhiff, GB%). A few seconds; runs after `build_data.py` (and after a rescore), non-fatal |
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
| `tools/build_data.py`, `build_history.py`, `build_milb.py`, `build_fantasy.py`, `build_career.py`, `build_trends.py` | `draft-site/` |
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
| `tools/build_ids.py` | the League tab's player-ID crosswalk (ESPN / Fantrax ids → MLB ids) → `hist/ids.js`, from Smart Fantasy Baseball's Player ID map; repo only, run by `cloud_daily.py` with the MLB build (weekly) |
| `tools/league_fixture.cjs` | a made-up ESPN fantasy league for testing the League tab; repo only, used by `check_site.cjs` |
| `tools/mock_check.cjs` | the Mock draft against Sean's real 2026 auction: plays N whole 14 × $200 auctions on the room's own logic in headless Chrome and sets them beside his draft (§8, "The Mock draft against Sean's 2026 auction"); repo only, run by hand after a change to the room's pricing or a big ranking refresh |
| `tools/mock_paid.cjs` | re-fits `MK_PAID`, the Mock draft's $ column as the room's average price, from drafts `mock_check.cjs` saves (`node tools/mock_check.cjs 60 sims.json`, then `node tools/mock_paid.cjs sims.json`); repo only, run by hand after a change to the room's pricing |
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

* **Historical rescore — scheduled.** Sean said go (25 Sep 2026). `daily_update.py` now ends with a self-checking
  step: after the final publish it rebuilds every past MLB season whose `hist/mlb-YYYY.js` has no numeric `dxba`
  (`build_history.py <years>`, then `build_career.py`, then publishes). ~2 hours the first time, a no-op after.
  Until it has run, those seasons show Statcast's xBA/xSLG under the site's names. The minors have no directional
  xwOBA, so their lists lead with wOBA.
* **The percentile sections have no run values, fielding (OAA), sprint speed or spin.** Not in this data.
  Acknowledged gap, not a bug.
* **The player page is a popup card** (Sean, 24 Sep 2026: "identical in every measure"): `renderExplore()` opens his
  card in the site's one `#modal` via `showPageCard()`, with classes `pagecard` (no ×) and `pagebg` (white with interlocking square double spirals, each chained into the next, whole chains alternating navy and light blue — two masks, `--swirl-a` / `--swirl-b`, Sean 26 Sep 2026; since 27 Sep drawn by `buildSwirl()` in `app.js` as an SVG in `--swirl-img` with each navy / light-blue hand-off faded through the mid colour, colours from the theme, the masks the fallback —
  pattern — Sean, 26 Sep 2026: "I don't really like the slant design" — masked in the theme's colours, instead of the dimmed list). Same element, classes and
  `playerView()` as a card off a list, so a change to one is a change to the other.
* **One lifted look** (Sean, 28 Sep 2026, from cron-job.org's screenshot): every card, panel, dropdown, button and tile that
  stands off the page has square corners (Sean, 28 Sep 2026 evening: "hard and not soft" — every radius in `styles.css` is 0
  but true circles, 50%) and a plain navy border, **no shadow** (Sean: "instead of the shadows just do a border"): 2px on
  cards, panels and dropdowns (`--lift-line`), 1px on buttons and tiles (`--lift-edge`); `--lift-card` / `--lift-menu` /
  `--lift-btn` are `none` (the block near the end of `styles.css`). The soft all-round shadow of that morning is gone, and so is every other drop / offset shadow in the stylesheet
  (`--shadow` is `none`; Sean: "eliminate the shadow stuff and just do regular borders") — only thin rings round bubbles /
  headshots and inset marker lines are left. Don't add shadows back unasked. A down-right shadow
  and a bevel were tried the same afternoon and dropped — Sean: the morning's version "looks better". Don't bring the
  bevel back unasked. Also from that pass: the card's × is a navy button like the rest, Star is outlined (secondary) while
  Filters stays solid, 6px between the card's band and its first section, the phone's card tabs are one sideways-sliding row
  (faded at the right edge, the picked tab scrolled into view in `renderBelow`), and dark mode darkens the swirl and the
  white ground under it.
* **The minimal pass** (Sean, 28 Sep 2026: "I like the minimalistic look", then "do all of them"): the list toolbar wraps
  onto a second line instead of scrolling off the edge; the list's foot is one line (the colour scale, then Colour key ·
  Stat glossary · How this page works as links that open in the text window, then the layout switch — `renderChrome`'s
  notes); the pager is plain numbers with only the current page filled navy; the pattern behind pages runs at 20%, both
  layers; borders are 2px navy for the outer card and 1px inside it; the sorted column's values are bold, not boxed. The
  block at the end of `styles.css`.
* **The minimal pass, second round** (Sean, 29 Sep 2026: "do all of those changes"): the block at the very end of
  `styles.css` plus a few `app.js` changes. No stylesheet capitals or wide tracking anywhere (`text-transform` /
  `letter-spacing` forced off site-wide), semibold buttons and headings; the swirl at 8% with Appearance ▸ Background pattern
  (per device, `draft2027.pattern`, class `nopattern` on `<html>`); the header's pages are plain words, current one underlined,
  and a **More** menu (made in `app.js`, a third `NAV_GROUPS` entry, filled in `renderChrome`) holds Appearance, Colour key,
  Stat glossary, How this page works and the layout switch — nothing sits under the lists any more; the list toolbar is
  position + **Filters** (typing in its minimum box redraws the list, not the panel — `state.keepPop`, so the cursor stays; one dropdown, `GRP_TABS` as tabs across its top — Filters · Stats · Splits · Dates · Table
  format, the last used opens first; since 30 Sep 2026 one fixed size, `#pop.grppop` + `--pop-top` from `placePop`, tabs and
  the `popfoot` buttons pinned, the middle scrolling; minimum beside Sort by; One / Multiple seasons first in the season row so
  it never moves; the column order a drag-and-arrows list, `.olist`); desktop rows ~38px, a
  phone's second line just the team. Card: bottom tabs Compare · Season Stats · Stuff
  (pitchers) · Game Logs · Fantasy · Mix (hitters) / More (nERA, uERA; members as a small row under the strip) — Spreadsheet
  Stats, Rolling and the hitters' BABIP tab were taken off the strip (Sean, 30 Sep 2026; their renderers are still in `app.js`); Poor / Average / Great only on the first chart (`pctSvg`'s `scale`); section names in the charts as written, not
  capitals; plain initials, a ▾ on the season picker, a plain ×. Home opens on one line (no title, search or buttons).
  **Taken back the same night** (Sean, 30 Sep 2026: "why'd you get rid of the light blue ... and not actual buttons"): the
  pager's pale-blue strip and the card's tabs as centred outlined buttons (picked one light blue) stay — don't flatten them
  again unasked; the Stats / More members are a centred row of the same buttons.
* **The minimal pass, third round** (Sean, 29 Sep 2026): list rows' second line is his positions · PA (team and hand in the
  name's tooltip); rate cells drop the % (the header carries it, `colLab`); the Leaderboard opens on 8 stats (`LB_SLIM`, set once
  over any saved list via `state.lb.slim`, which also stops the old column migrations re-adding theirs); the card's stat line is
  PA · G / IP · G / GS (`sampleParts`); no "Every page" tiles on home; Rankings' list bar shares the toolbar's row (its own row
  on a phone); Fantasy's positions are one pill beside Hitters / Pitchers and its search sits in the Filters fold; panel section
  names are small grey labels.
* **The minimal pass, fourth round** (Sean, 30 Sep 2026: "ok to all of those changes"): no initials tile when there's no
  headshot (an empty tile of the same size); the card's "full season" note only shows when a filter is on; **on a desktop the
  card's percentile box stops at its charts** (`sizePPage`: `min(natural, the old fill-the-card height)`), so the tab strip sits
  right under them — Sean approved closing that gap, the card itself keeps its size; every heading inside the card's tabs
  (`.rollname`, `.secname`, `.cgroup`) in the title's type; the Leaderboard / Trending have no summary line beside Filters
  (`#tsum` hidden); a row's season only shows in a span of seasons; Per page lives in Filters ▸ Order and minimum
  (`perPageField`; Fantasy keeps its pager's); Fantasy's note is just its "More about these numbers" link until opened; "Games
  through …" moved from the desktop header (`.stamp` hidden) to the foot of the More menu; the sorted column (`.hot`, Fantasy's
  `.fsorted`) was a light tint of its percentile colour with navy digits (undone 30 Sep 2026 evening: full colour again).
* **The minimal pass, fifth round** (Sean, 30 Sep 2026: "do all of those"): the card's Star is a ☆ / ★ right after the name
  (`.staricon`, the panel unchanged); the season picker sits under the name as "2026 ▾ MLB" (`.ptitle.pinline`, "Percentiles"
  dropped; no title column / row of its own); cards open on Season Stats and Compare is the strip's last tab (`pbtabReset` puts a
  saved Compare back to Stats once per visit); the list toolbar is one button — the position picker is the Filters dropdown's
  first tab (`GRP_TABS` starts with `positions`; the button reads "SS · Filters" when a position is picked); the pager has no « /
  »; no "Rank" / "Rk" over the rank numbers; Fantasy's four page buttons are one pill (`.fpage`); Compare moved from the header
  into the Leaderboards menu (the header is Home · Fantasy · Leaderboards · More); the credit line under every page and the home
  page's data note are at the end of the Stat glossary (`.gcredit`; `creditLine` is gone); Game Logs have no group-label row
  (`tr.ggrp` hidden, the rules between groups stay). A toolbar dropdown closes on a page change. Later that night: the card's Filters button sits at the end of the PA · G line (`.hstrip`, which must stay
  `overflow: visible` — the desktop Filters panel hangs out of it), and the band's bottom rule is navy (`--rule`).
* **The minimal pass, sixth round** (Sean, 30 Sep 2026: "I like everything but 3-5"): the card's info line drops the season (the
  picker says it); **Filters is dressed as the Hitting / Pitching switch** (a one-button `.seg`, `.phfilt`, pressed while open) and a
  two-way player's switch moves beside it at the end of the PA · G line (on a phone that line runs under the ×, `margin-right: -44px`),
  so the band is a row shorter; **Share** was a small link beside the star (removed in the eighth round); the
  page behind a popup card was hidden while it was up and **shown again the same night** (Sean: "i actually dont want the stuff
  disappearing behind the player card") — don't hide it again unasked; **tapping a bar opens a note** under it (`statPop`: the glossary line, the league middle from the pool's sorted list, last
  season's value and percentile); ▲ / ▼ after a value for a 5+ point percentile move on last season were tried and **dropped the same
  night** (Sean: "get rid of the up and down arrows") — the tap note still gives last season. A pinned section name on a phone (`.secstick`) was tried and taken
  back the same night (Sean didn't like the headers staying) — don't bring it back unasked. Not done at his say: the headshot frame, a narrower label
  column, darker middle bubbles, swiping between players.
* **The minimal pass, seventh round** (Sean, 30 Sep 2026: "I like these all except don't do 1 yet"): **thin frames** — the list
  card, popup card, its tabs' box, home cards, the header and band rules at 1px (`--lift-line` too); **section rules** under the
  percentile charts' and the card tabs' headings a thin grey (`--secrule`; `svsecrule` is a 1px rect); **recent players** — the
  header search, tapped empty, lists the last 5 cards opened (`noteRecent` in `playerView`, `draft2027.recent`, per device);
  **press and hold a column name** on the lists for its note (`holdNote` / `colNote`: glossary + the pool's middle; a tap still
  sorts); **filter chips** on the card — each filter in effect (dates, hand, home / away, SP / RP) a chip with its own × in `.mrank`;
  **swipe down to close** a popup card on a phone (from the band, or anywhere once scrolled to the top; closes only — swiping between
  players was declined); **home** is the leaders card plus Your players only once something is starred; the leaders card links to the
  Leaderboard, and each list's name (xwOBA → / Stuff+ → / uERA →) opens its full list — hitters by xwOBA, the Stuff+ board, pitchers by
  uERA (Sean: "from the home page I can access the leaderboard"). **Taken back within the
  hour** (Sean: "go back to the old leaderboards table format and old format for all tables"): one-line list rows (Pos / PA
  columns), Show more instead of page numbers, one-line home rows and Game Logs' last-10 view — the lists have two-line rows and
  numbered pages again, Fantasy its pagers, Game Logs every game. Don't bring those back unasked. Idea 1 (the info line up on
  the season line) is only in the Card Header Comparison artifact, not built.
* **Desktop lists without the white card** (Sean, 30 Sep 2026: on the Stuff+ board "get rid of the outer box, it feels
  pointless", then on the Leaderboard "stick the filters button into the blue bar ... make the leaderboard itself bigger and get
  rid of the outer white stuff"): on a desktop the **Leaderboard and Trending** have no white card round the list — Filters (`#tbtns`)
  moves into the pager's blue bar (`seatFilters`, called from `renderPager` and put back in the toolbar before the bar is cleared,
  on a phone and on every other page; `body.filtbar`), the toolbar row hides unless it carries a note, and the table takes the room.
  The **Stuff+ board, League Trends, Call-up Watch and Weekly Planner** lose both the white card and the board's own frame
  (`#pitchboard`): their filters sit on the ground over the table. Rankings, Draft board, Fantasy, Eligibility and every phone
  layout keep the card. **Centred** (Sean, 30 Sep 2026): the Leaderboard / Trending table sits with equal space under the header
  and above the bottom — on a desktop 18px each (the empty toolbar row and the card's bottom padding go), on a phone the two 10px
  gaps plus the home-bar strip split evenly (`margin-top: 10px + inset / 2`, no bottom margin).
  **Phones too** (Sean, the same evening: "keep that and actually apply it to mobile"): Filters in the blue bar and no white card on
  a phone's Leaderboard / Trending, 10px round the table. In the bar, Filters keeps the toolbar's look — white, thin light-blue
  outline, light blue while open or in effect (`#pagertop .tbtns .tbtn`), not the pager's navy page button.
* **The minimal pass, eighth round** (Sean, 30 Sep 2026: "i like all of these, instead of 5 lets actually get rid of the share"):
  **Rankings and the Draft board** get the Leaderboard's treatment (`inBarModes`, the `body.filtbar` rules name them; the toolbar
  row stays while Rankings' list bar is in it), **Eligibility** loses its white card; **Fantasy's Leaderboard / Trending** keep
  only the page pill and Filters, seated in the pager's blue bar (`box._fbar`, put back by `renderFTable` after every redraw) —
  scoring, season, Hitters / Pitchers and position are the Filters fold's first row (`.fsetup`), What if keeps them on its bar;
  the **Stuff+ board family** wears the Leaderboard's pale header; the card's **level shows only when it says something**
  (`lvWorth` in `pageTitle`: a year with other levels, a minors season or a postseason one — "2026 ▾" alone otherwise); **Share is
  gone**; **idea 1**: team, positions, bats and age ride on the season line (`.mlinein`, "age" dropped), a row saved; the pager's
  numbers only show with more than one page (they already did); the **Filters dropdown's foot** is one "Clear" link (`popFoot`;
  changes apply as made, × closes); the **home page's data line** is small and grey.
* **Desktop card scrolls as one** (Sean, 30 Sep 2026: the tab strip "always visible at the bottom ... i dont like that"): the
  percentile box on a desktop card is its charts' full height (`sizePPage`'s `#modal-body` branch sets the natural height, no cap),
  so it never scrolls on its own and the tab strip sits under the last section, reached by scrolling the card like a phone's.
  This supersedes the locked-height / fill-the-card rule for the popup card and the player page on a desktop.
* **Desktop rows drawn like a phone's** (Sean, 30 Sep 2026: "on the phone i see the row separator on the red highlighted cell,
  and the player name cell looks slightly different"): on a desktop the sorted column's fill (`.hot`) stops at its row (margin
  −3px, the row's padding, instead of −8px), so each row's rule runs through the red; the rank and name cells fill the row's height
  with the phone's thin `--hair` rule down the name's right side (the box-shadow divider went); Fantasy's `td.fsorted` clips its
  fill to the padding box (no white side borders) so its rules show too. A scaled-up desktop type size was tried for a minute and
  dropped — it was the rules and the name cell he meant, not the sizes.
* **Second recommendations pass, 1 Oct 2026** (Sean: "2, 3, 4, and 7"): **Similar** — under the percentile charts, the five qualifiers most like
  him **in style and in skill both** (`similarRow` / `SIM`, Sean the same day: "similar players both stylistically and skill wise"): the
  average of two mean percentile gaps — style (hitters: Air%, GB%, PU%, Pull Air%, Chase%, Z-Swing%, Whiff%, K%, BB%, plus his batting side;
  pitchers: GB%, PU%, Zone%, Chase%, Swing%, FB velo, extension, his pitch mix from `ctx.arsenal` counted as two stats, plus his hand) and
  skill (hitters: xwOBA, EV, Brl%, HH%, EV90, bat speed, Z-Contact%; pitchers: Stuff+, Whiff%, Strike%, K-BB%, uERA); same pool / view /
  split; a name's tooltip gives both matches; it opens his card the way this one was opened. **Across seasons** (Sean, the same day: "player
  and year ... it doesn't have to be a player from that same year"): a full-season MLB card matches against every qualified player-season
  2015-now from **`hist/similar.js`** (`tools/build_similar.py`, run after `build_data.py` / a rescore by `cloud_daily.py` and
  `daily_update.py`, mirrored by `sync_tools.py`: each season's 300+ PA / 150+ BF qualifiers ranked within their own season, plus anyone
  100+ PA / 50+ BF ranked against them so his own card can be matched from, a qualified flag, hand with a pitcher's -SP / -RP role, the
  pitch mix) — `similarAcross` in `app.js`; each player once (his closest season), shown "Name 'YY", a tap opens that season (as a popup when tapped inside one); hand +8 and
  role +15 go straight onto the style gap. A window, split, minors / spring / October card or an unlisted season keeps the same-season match. **Call-up Watch** hitters get MLB wOBA and MLB K% (his line + `MILB_EQ`'s shift), and untracked
  levels show "–" for EV / Brl% / HH% instead of 0.0. **Team search** — a team code or name ("NYY", "Dodgers") in the header search lists
  this season's roster first, hitters then pitchers by playing time (`searchHits`), then any name matches. **A phone's pager drops its
  "1–25 of 534"** (`.pcount`), leaving the bar to Filters, Season / Recent and the pages.
* **Recommendations pass, 1 Oct 2026** (Sean: "do 2, 3, 4, 5, 6, 7, 8"): **Trending folded into the Leaderboard** — a Season / Recent
  switch beside Filters in the blue bar (`recentSwitch`, seated by `seatFilters`; `#trending` still works), the same on Fantasy's
  Leaderboard (Season / Recent beside the page pill, which no longer lists Trending), and both Trending entries are gone from the menus
  (Leaderboards: Leaderboard · Stuff+ · League Trends · Call-up Watch · Compare). **"vs MLB" on a minors card** (**removed the same day** — Sean: "get rid of the mlb mode", a .384 AAA wOBA beside a 39th MLB percentile read as wrong; don't bring it back unasked; `MILB_EQ` stays for Call-up Watch) — a `vs AA | vs MLB`
  switch after Filters (`.vsmlb`, `draft2027.vsmlb` per device): each card stat plus its level's shift (`MILB_EQ`, every card stat for
  hitters and pitchers, from `card_shifts()` in `tools/models/milb_translate.py` — the same reliability-corrected same-season pairs as
  `MILB_X`, chained to MLB; re-run and paste when stale) placed among that season's MLB qualifiers (`mlbEqFor` in `renderPctPanel`); a stat
  a level doesn't carry has no shift (no bubble); values shown are his own. **Off-season** (`offSeason()`, 1 Nov – 15 Mar New York
  time): home leads with a "<next year> draft prep" card (Rankings · Draft board · Eligibility) and the Weekly Planner leaves the Fantasy
  menu; the daily workflow's scheduled / `auto=1` runs stand down 15 Nov – 14 Feb (a plain manual run still builds). **Call-up Watch**
  hitters have Z-Con%. The card's Fantasy tab has no "Edit scoring" link. The card's filter chips hide while the Filters panel is open.
  **Found and fixed:** `hist/aaa-2022.js` had 409 hitters with a wOBA over 1 — Savant's 2022 minors rows leave `woba_denom` blank on about
  half the plate appearances (the value is there), so wOBA was divided by a fraction of his PAs; `load_milb` now gives every counting PA its
  denominator (and its value from the event, `WOBA_W`, when blank) and logs "wOBA bookkeeping repaired …" — rebuilt with `rescore: aaa-2022`.
* **Savant's percentile bars, centred** (Sean, 1 Oct 2026: "make it baseballsavant style and go back to the length we previously
  had. But now center them"): `pctSvg` is the 9 am 30 Sep drawing again — 20px bar, 10 / 50 / 90 ticks, dashed rules, Poor / Average
  / Great over the first chart, Savant's bubble, labels and values in `--svtext`, a 2px light-blue rule under each section name (the
  end-of-file `:root:root:root:root .svpct` rules) — at its old length on every screen (the phone's 1 Oct widening is undone), with
  the rows' block (dashed label column through the value) moved 20 left so it sits 40 in from each side (`IND`, `pctLabelW` guards a
  label wider than its column). Section names stay where they were. This supersedes the "studio look" notes below.
* **The band's facts row** (Sean, 1 Oct 2026: option C of the Card Header Rows page): the season line is "2026 ▾ · team · positions";
  under it one row of small grey labels over values in the name's face — HT, WT, B/T, AGE (`.hbio`, from `bio()`, refilled by
  `fillBio` when MLB's record arrives; B/T falls back to the hand the data carries), then PA · G or IP · G / GS (`renderStrip` /
  `fact`), Filters at the end. On a phone the bio facts are a line of their own above the playing time.
  **The season line** (Sean, 1 Oct 2026: "his stats that year like their avg obp and slugging %"): a row of its own under the facts,
  his official line for the card's season (`seasonLine`, `hist/career.js` — the TOT row for a traded player): AVG / OBP / SLG / OPS
  (Sean: just the slash line and OPS), or uERA (the card's) / ERA / K% / BB% / SV (K and BB over batters faced; W-L and WHIP dropped, Sean 1 Oct 2026),
  and the playing time is PA or IP alone (no G / GS); MLB regular seasons only, the full season whatever the card's filters (`.hstats`).
  **On a phone** (Sean, 1 Oct 2026: the four ragged rows "just looks so weird"): name, season line, then HT / WT / B/T / AGE with
  Filters pushed right beside the headshot; under them one row across the band (`.hrow`, moved there in `renderPlate`) — the playing
  time and the season line spread edge to edge over a thin rule. **A desktop** (Sean, 1 Oct 2026): first row HT / WT / B/T / AGE
  and Filters, second row PA or IP then the season line (the playing-time fact moved into `.hstats`).
  Same day: Swing Decisions back at the top of the right column (`PCT_COLS_H`), and `pctSvg`'s `top` is −2, not −12 — at the title's
  size the section names were sliced off at the top.
* **The card's line and Fantasy tab follow its filters** (Sean, 2 Oct 2026: "when i filter by a given date range the player stats on
  his header update and on the fantasy tab ... points/game and points per pa update"): `fViewLine(p)` sums the season's game logs
  (`fGamesOf` / `fWindow` / `fSum`, the same as Spreadsheet Stats' Standard row) for the card's dates, hand, home / away and SP / RP.
  `seasonLine` shows that line's AVG / OBP / SLG / OPS (pitchers: ERA, K%, BB%, SV over those games; uERA is the view's already),
  and `renderFantasyTab` scores it — points, per game, per PA, games, per start / relief — with the view's name in the sub-head and no
  season ranks. Last three MLB seasons only (where the fantasy files have game logs); an older season's line hides under a filter.
  The By season table's row for the card's season is that filtered line too (marked with the view, e.g. "2026 · May 1 – Sep 27"), and
  the table has **PA/G** behind PA, the Total row carrying PA and PA/G (Sean, 2 Oct 2026).
* **1 Oct 2026** (Sean): **Base Running is off the card** (`PCT_COLS_H`; Sprint Speed / SB / SB Att. / SB% stay Leaderboard / Compare
  columns and in the data); **a phone's percentile bars run wider** — `pctSvg` sits 8 in from each side instead of 20 and gives the
  labels 6 of indent instead of 40 (`SM` / `IND`), ~37% more bar at 390px wide; the bars and bubbles themselves are unchanged (he
  decided against going back to the Savant ones). Height / weight placement is open: four options in the Card Header Rows artifact.
* **Card layout, ninth pass** (Sean, 30 Sep 2026): a hitter's **Swing Decisions** sat under Batted-Ball Quality in the left (back on the right since 1 Oct 2026)
  column (`PCT_COLS_H`), so the two columns are even on a desktop (a phone's stacked order is unchanged); the first section
  heading starts right under the band on a desktop too (`pctSvg`'s `top` is −12 whenever there's no sample line); the card's
  season line ends with his **height and weight** (`htWt`, from `bio()` — MLB's people record, filled in when it arrives,
  `.mlinein[data-bio]`); the Fantasy tab lost its points-by-category table (tiles, then By season with points / per game /
  per PA); a pitcher's strip has **uERA** where More was and no nERA (`BTABS_P`; `renderLuckBox` stays in `app.js`); on a phone
  the tab row says Stats, the tabs are tighter, and when the row fits it sits centred with no fade (`.btabs.fits`, measured in
  `renderBelow`), else it slides as before.
* **Minors: Triple-A xwOBA and Double-A zones** (Sean, 30 Sep 2026: "AAA doesnt have xWOBA just xba and xslg", and TJStats' Double-A
  card): `build_milb.py` no longer stubs the directional xwOBA — Triple-A scores it with sprint speed blank (as xBA / xSLG always
  did), and Call-up Watch ranks Triple-A hitters by it (`xw` column). Below Triple-A the zone comes from Gameday's pitch plot
  (`plot_zone`, 96% in / out agreement with Statcast on Triple-A), so Zone%, Z-Swing%, O-Swing%, Z- / O-Contact% and the rates
  built on them exist there; the card notes say so. TJBat+ is TJStats' own, not built. Past seasons pick both up when rebuilt
  (`rescore` with `aaa-2025` / `aa-2024` … tokens). **`cloud_daily.py` publishes only the files its run wrote** (mtime since
  start) — it used to put back every `hist/` file from its checkout, which would undo a second run rebuilding them alongside.
* **Base Running** (hitter card until 1 Oct 2026, when it came off the card; Sean, 30 Sep 2026): Sprint Speed (Savant's, ft/s, 5+
  competitive runs — `sprint_speeds()`, the model's own feature), SB, SB Att. (SB + CS) and SB% (none without an attempt), official
  from the MLB Stats API's season line (`mlb_people` → `baserunning()` in `build_data.py`, `m.spd / sb / sba / sbp`). Percentiles like
  any card stat (300+ PA pool); also Leaderboard / Compare columns (`LB_EXTRA_H`, `SIDE_H`; `int: true` prints the counts whole).
  **Full season only** — a date window or split has no rows for them, so the section drops out. Files built before 30 Sep 2026 got
  them from `tools/add_baserunning.py` (Savant's sprint leaderboard + the Stats API's season lines, patched into `data.js` and
  `hist/mlb-YYYY.js` without a rebuild; rerun it if a file rebuilt by older code loses them). The minors have none
  (`build_milb.py` blanks `sprint_speeds`, and its people carry no steals).
* **Phone header is one line** (Sean, 28 Sep 2026): site name, search and a ☰ Menu button (`.navtog`, made in `app.js`
  because `index.html` doesn't round-trip); the page buttons (`.modes`) open under it in a two-column grid and close on a
  pick, a page change or a tap elsewhere. Desktop keeps its single row. The swirl pattern behind cards and list pages
  runs at 20% since the minimal pass (45% before; it competed with them).
* **days.js is warmed in the background** (Sean, 28 Sep 2026: faster filters on a phone): ~4 s after the site settles it is
  `fetch`ed into the browser cache (not run) so the first date range or split parses from cache instead of downloading
  ~5 MB; skipped under data saver. Splitting it by player doesn't work — a card in a window or split is ranked against the
  whole pool in that window — and a columnar repack saved only ~8%. The phone's Menu panel shows the "through" date.
* **Stylesheet cleanups are checked by computed style**, not by eye: the scratch harness records every element's computed
  style in ~45 states (phone / desktop, light / dark, every page and card tab) and a cleanup must leave all of them identical.
* **A phone's list rows slide sideways under the frozen rank and name**; those two run the row's full height (over its
  padding, the block at the end of `styles.css`) so the sorted column's fill, stretched over the padding too, slides under
  them — before, it poked out above and below the name as red bars (Sean's phone screenshot, 30 Sep 2026). The frozen Rk /
  Player header cells keep a solid `--surface-2` ground (the pale-header rule had made them see-through, so column names ran
  under "Player" and read on top of it).
* **iPhone home bar** (Sean's 17, 30 Sep 2026): on a phone the standing list card and the popup card stop
  `env(safe-area-inset-bottom)` above the bottom (index.html's `viewport-fit=cover` makes it non-zero), other pages get it as
  body padding, and the credit line is hidden on the standing-card pages (it would sit in that strip). Headless tests report
  0 for it — check with the rule's env() swapped for 34px.
* **A phone card only moves up and down** (Sean, 28 Sep 2026: "scroll it left and right for no reason"): `.cardscroll` clips
  sideways overflow, doesn't bounce, and takes `touch-action: pan-y pinch-zoom`; the tab row, stat strip and tables are
  scrollers of their own and still slide. Keep anything wide inside its own `overflow-x: auto` box.
* **Closing a card keeps the list's place** (`listAt` / `noteList()` in `render()`; the Fantasy table's rows call `noteList()`
  themselves, since they open the card with `renderModal()` and skip the render that would note it — fixed 28 Sep 2026): the rows' scroll, sideways scroll and page scroll are
  noted while no card is up and put back when one closes — on a phone the list is redrawn under the card and started over.
* **The list pages share the pattern** (Sean, 26 Sep 2026): Leaderboard, Trending, Rankings, Draft board, Fantasy,
  Eligibility and Compare put the same white + spiral pattern behind the page (`body[data-mode=…]::before` / `::after`, fixed) and
  gather `main.wrap` — filters, table, notes — into one white card with a plain navy border (no shadow). The table / boards inside keep their own navy frame (a
  single-frame version, inner borders dropped, was tried the same evening and Sean didn't like it). Taking the white card away (the pattern straight behind buttons, table and notes) was tried on
  28 Sep 2026 and undone within the hour — Sean agreed the card looks better; don't remove it unasked.
  The card **stands still** (Sean: "I don't want the white box itself to scroll at all"): it fills the screen from under
  the header to an 18px gap (10px on the phone), the page never scrolls, and only the rows' box (`.board-scroll`, Fantasy
  `.fscroll`) moves — filters, pager and column header frozen above it. On the phone, Fantasy keeps the page scroll (its
  filters would leave the table no room).
* **Stuff+ leaderboard** (Leaderboards ▸ Stuff+ — named "Pitch Stuff+" until 28 Sep 2026, `#pitches`, `renderPitchBoard` in `app.js`; Sean, 27 Sep 2026):
  every pitcher's pitches as their own rows from `ctx.arsenal`, graded against their own type (Stuff+ / Whiff+ / BB+),
  filtered by pitch type, hand, SP / RP and a pitch minimum, every column sortable, a name opens his card on the Stuff tab.
  Full season only. The section and the menu entry are made in `app.js` (`pitchBoardEl`) because `index.html` doesn't
  round-trip. Its standing-card CSS is the `[data-mode="pitches"]` block at the end of `styles.css`.
* **League Trends** (Leaderboards ▸ League Trends, `#trends`, `renderTrends` in `app.js`; Sean, 29 Sep 2026: "league wide
  trends by year ... to see how the landscapes change"): reads `hist/trends.js` (`build_trends.py`) on demand. Hitting: pick a
  group (plate discipline / batted balls / quality of contact / results), a row per season, each column coloured by the
  season's rank among them (red highest, blue lowest — no good / bad); pitching: pick a stat, a column per pitch type. Tapping a
  column header draws it as a line above the table (`trendChart`, plain SVG, the part season hollow). Drawn in the Stuff+ board's
  section (`#pitchboard`) and standing-card CSS (every `[data-mode="pitches"]` rule also names `trends`). No Stuff+ by pitch: it's
  graded against each season's own type average, so the league is 100 every year. Savant has since relabelled old sweepers, so
  ST exists (small) before 2023.
* **Weekly Planner** (Fantasy ▸ Weekly Planner, `#planner`, `renderPlanner` / `pwSchedule` in `app.js`; Sean, 29 Sep 2026): the
  Monday–Sunday week (‹ Prev / Next ›, `pw.off` weeks from this one, New York time) fetched **live from the MLB Stats API in the
  browser** (`schedule?sportId=1&gameType=R&…&hydrate=probablePitcher,team` — it sends `Access-Control-Allow-Origin: *`; nothing is
  built), cached per week in memory. Starred players (`state.stars`, keys type+id) or everyone. Three tables: two-start pitchers
  (everyone), pitchers (probable starts, or a reliever's club games × his relief-appearance rate), hitters (club games and the
  opposing probable starters' hands from `throws`). Projected points = starts × points per start / games × points per game (this
  season's `fantasy.js` under the current preset). Team codes match the site's (the API's abbreviations: AZ, ATH, CWS, WSH…).
  Probables appear a few days ahead, so a later week fills in as it nears. Same `#pitchboard` standing card as the Stuff+ board.
* **Call-up Watch** (Leaderboards ▸ Call-up Watch, `#callups`, `renderCallups` / `cuRows` in `app.js`; Sean, 29 Sep 2026): this
  season's minor leaguers at one level (`hist/<aaa|aa|ap|a>-<season>.js`, loaded on demand). Pitchers ranked by **MLB-equivalent
  uERA** — the level's Whiff% / Strike% / GB% / PU% shifted by `MILB_X` and placed in this season's MLB SP or RP pool (`placeIn`),
  the same number as Season Stats' minors rows — as a chip coloured by that MLB percentile, with minors Stuff+ (tracked levels
  only), K%, BB%, Whiff%, Strike%, GB%, FB velo, ERA; hitters by wOBA (no directional xwOBA in the minors) with K%, BB%, Whiff%,
  Chase%, EV, EV90, Brl%, HH%. Filters: side, level, SP / RP, age, minimum BF / PA, "no MLB time yet" (an id with an MLB line
  this season is tagged MLB). A name opens his card on that level's season (`state.x.ds`). Same `#pitchboard` section and
  standing-card CSS as the Stuff+ board (the `[data-mode="pitches"]` rules name `trends` and `callups` too).
* **Game Logs tab** (pitcher card, `renderGamesTab` / `gameLog` / `gamePitches` in `app.js`; Sean, 29 Sep 2026: "his stuff+ by
  start/relief appearance"): every appearance of the card's season from the day rows (days.js, or `hist/days-<season>.js`),
  whatever the card's dates or splits — Stuff+ that day (`stuffFrom` on the day's `stn…stbp`) against his season, a dot chart
  of it (starts filled, relief hollow), a log, oldest first, in three blocks under group labels with a rule
  between (Sean, 29 Sep 2026): **Stuff** (date, Stuff+, Δ) · **Start results** (IP, ER, K%, BB%, **uERA** — that day's rates through
  `impliedKBB` / `underlyingERA` on its balls in play, the one heat-mapped result, a chip coloured by its percentile among the
  season's pitchers like Season Stats' uERA; raw K / BB, K-BB% and the luck column dropped) · **Underlying** (Whiff%, Strike%, GB%,
  PU% — Zone% / Chase% dropped; Sean, 29 Sep 2026), no text colouring, group labels centred on the Leaderboard pager strip's pale blue (light blue at 24% on white) over the pale
  grey column-name row, the whole log — and the pitch and luck tables under it (`.gframe`) — in the Leaderboard table's thin navy frame; the Season row frozen at the log's foot (sticky bottom), grey and bold. The tab is called **Game Logs** (key `games`) — the date pinned, opening
  scrolled to the picked (latest) game; the rest scrolls sideways on a phone, the picked game's rates as box-score tiles over his season, and
  **BIP luck**: the day's wOBA on each batted-ball type (`wgb/wld/wfb/wpu` over `gb/ld/fbt/pu`) against the league's value
  for the type (`consts.bbw`), in runs (÷ `wobaScale`), + = unlucky. Tapping a game shows each pitch that day graded against
  its type beside his season, every metric the arsenal file carries (Stuff+ / Whiff+ / BB+, use, velo, IVB, HB, spin, xWhiff /
  Whiff%, xGB / GB%, xPU / PU%; counts in the tooltips; `hist/ars-<season>.js`; under 5 of a pitch isn't graded) and the luck by type.
* **Hitter Game Logs tab** (hitter card, first of `BTABS_H`, `renderHitGamesTab` / `hitGameLog` in `app.js`; Sean, 29 Sep 2026):
  every game of the card's season from the day rows (via `gameDays`), oldest first, in the pitchers' dress — **Game** (date,
  xwOBA as a chip coloured against the season's 300+ PA hitters' xwOBA) · **Results** (PA, H, HR, BB, K, wOBA, luck = (wOBA −
  xwOBA) runs, + = the results beat the contact) · **Contact** (EV, max EV, barrels, HH%) · **Discipline** (Whiff%, Chase%), Season row
  frozen at the foot. Tap a game: tiles over his season, every tracked ball's exit velocity (the day rows' `evs` lists), and
  its luck with BABIP vs xBABIP. `state.hGameDay` is the picked game.
* **Postseason game logs** (Sean, 30 Sep 2026): both Game Logs tabs sit in `renderGameLogs`, which puts a Regular season /
  Postseason switch (spring training taken off the same day) over the log for the game types he has that year (`gameKinds`, from the index entry's
  `e.k` — the index's `seasons` list drops spring / post, so don't check it). The card stays on its season; the log reads that
  game type's dataset and day file (`hist/days-<year>-post.js` …), chips ranked against that year's regular season (`kindPool`).
  `state.glKind` resets when a new player's card opens. Spring / October files built before `hr` / `dbsum` were appended to the
  day rows show HR as "–" until rebuilt (`rescore` with `post-2025` / `spring-2025` tokens); spring has no directional xwOBA.
* **xwOBA − wOBA** (`xwdiff`, hitters; Sean, 27 Sep 2026): a Leaderboard / Trending column (added once to saved column sets
  via `state.lb.xwdAdded`), signed (+ = unlucky). `LB_EXTRA_H` lists the hitter stats that are columns without being on
  the card (xwdiff, babip, xbabip, bluck, brel); `fmt()` prints `sign: true` metrics as +.024 / −.018.
* **Spreadsheet Stats tab follows the card's filters** (Sean, 28 Sep 2026: "like fangraphs", then "a separate tab from season
  stats"): `renderViewStats` shows the card's view (dates, hand, home / away, SP / RP) as FanGraphs-style Standard / Advanced /
  Batted Ball / Plate Discipline tables (`VS_H` / `VS_P`), the full season's row under it when a filter is on; Season Stats
  stays the season-by-season table. Standard
  is the official box score summed game by game (`fGamesOf` / `fWindow` / `fSum`, last three MLB seasons only; a hand split
  shares games out by the day's pitch data, so estimates); the rest is `V(p).m` plus the pool's uERA / Stuff uERA.
* **The home page is a dashboard** (`renderHome`, Sean, 28 Sep 2026: "a legit home page"): a hero card (games through / updated,
  a player search, the most-used pages; a name anywhere on it pops his card up over the home page — `openCard` sets
  `state.expanded`, and `renderModal`'s `listMode` includes home — Sean, 28 Sep 2026), then cards for starred players and the season's
  xwOBA / Stuff+ / uERA leaders, and every page as tiles (`HOME_SECS` + `SHORT` blurbs). Only data.js is
  used so it opens fast; it sits on the swirl pattern like the list pages (CSS `.hub.home`).
* **Draft Mode is gone** (Sean, 28 Sep 2026: "serves no purpose anymore with the homepage"): `renderHub`, its menu entry
  (also stripped in `app.js` for the Mac's template) and its home tile; `#draftmode` lands on the home page. The Fantasy
  menu's group key is still `draftmode` (index.html's `#modesel`), but it's never a page.
* **Rankings and the Draft board list everyone** (Sean, 28 Sep 2026: "see everyone who can get drafted"): `noMin()` makes
  `effMin` 0 there and hides the Min box / Minimum section; percentiles still rank against the 300+ PA / BF pool.
* **Stuff+ table header is pinned on both axes** (28 Sep 2026): Fantasy-table rules (`.ftable th.n/.who { top: auto }`, a flex
  `th.who`, the phone's unstuck header) had let rows slide up past it; the `:root:root .pbtable` block at the end of
  `styles.css` pins the whole header and gives # (44px) and Pitcher their own sticky spots. The `.pbtable` is also an `.ftable`,
  so a Fantasy-table change can reach it — check both.
* **Appearance is a settings list** (Sean, 28 Sep 2026: "make it look cleaner"): `renderAppearance` builds one `.aset` row per
  setting (name + note left, control right; stacked on a phone), scheme swatches (banner with "Sean's Site" + four colour
  dots, blurb as a tooltip), the page on the pattern like the lists. The font name is `.ffname` — `.fhead` is taken by the
  Fantasy table's floating header.
* **Fantasy, calmer** (Sean, 28 Sep 2026: "funky and somewhat overwhelming"): dates / window, hand, home / away, the points basis
  and the minimum fold behind a Filters button with a one-line summary (`fFilterSummary`); only the sorted column and Trend / Δ
  are heat-coloured; the note is two lines with "More about these numbers"; "Edit scoring" dropped (the Scoring settings tab
  does it); `#fboard` has no frame of its own, the table has the 1px one; the phone's page tabs are a 2×2 grid.
* **Leaderboard colouring follows Fantasy's** (Sean, 28 Sep 2026: "give the table this same formatting color wise"): with the
  colour scale off (the default), only the column you sort by is filled edge to edge (xwOBA − wOBA was too, until Sean said not to) with their
  percentile colour (`.hot`, stretched over the row's padding), the rest plain; the heat-off / sorted-tint rules skip `.hot`.
  Trending rows had no headline percentile (`placeIn` only covered the listed stats) — the pool now keeps a sorted list for
  the headline too.
* **Leaderboard / Trending / Rankings / Draft board wear Fantasy's controls** (Sean, 28 Sep 2026): the toolbar buttons are
  Fantasy's tabs — white with a thin light-blue outline, filled light blue while open or in effect, 34px (Fantasy's Filters
  button too; solid light blue and then a navy outline were tried the same evening), the header row thin (~24px on desktop), and `#colhead` is Fantasy's pale header — small grey labels, the sorted one
  in blue, a light-blue rule under it. The Stuff+ board keeps its navy header.
* **Card tables in the same dress** (Sean, 28 Sep 2026): every table in a card's bottom tabs has the pale header; in
  Spreadsheet Stats a stat his card ranks is filled with its percentile colour (`pctOf` in `renderViewStats`, from the pool's
  `st.pct`), like the Stuff table's grades. The card's bottom tabs are outlined white with the picked one light blue; the
  Filters button on the band stays navy (a light-blue one vanishes on the light-blue band).
* **The card's header band wears the Leaderboard's colours** (Sean, 28 Sep 2026): `.mplate` is the pager strip's pale blue
  (light blue at 24% on white) with a 2px light-blue rule instead of the solid band and navy rule; Star and Filters are the
  Leaderboard's outlined buttons (Filters filled light blue while open).
* **The card's band text follows the scheme** (Sean, 30 Sep 2026, on Titans: white text on the pale band): `.phead` remaps
  `--accent-2-ink` / `--accent-2-dim` / `--band-ink` / `--tab-ink` to `--ink` / `--ink-2`, since the band is pale now in every
  scheme; Star / Filters text is `--ink`. Carolina (whose accent-2-ink is its ink) is unchanged.
* **Don't restyle the percentile bars unasked**: a Leaderboard-table version of them was tried and taken back the same
  evening (Sean, 28 Sep 2026: "i didnt want you to touch any of the percentile bar metrics"). **Restyled at his request on
  30 Sep 2026** from the Percentile Bar Studio page (seven concepts; he picked the Savant bar as drawn there, "precisely"):
  `pctSvg` draws a 17px bar on a faint track (`--pctrack`), no 10/50/90 ticks, no dashed rules between rows, no Poor / Average /
  Great row, a 23px bubble with a white ring (navy digits from 38 to 62); section names in the condensed face, grey, over a 2px
  navy rule (since the same evening in the card title's type: 600 navy, 24px / 19px on a phone, like `.pthd`); labels bold navy, values plain (`.svval`). Same row pitch, so the box height is unchanged. **Taken back the same evening** (Sean: "back to the baseballsavant style percentile bars they just look better"): `pctSvg`
  is Savant's again — 20px bar, 10/50/90 ticks, dashed rules, Poor / Average / Great on the first chart — keeping only the
  section names in the title's type and the bubble digits centred by `dy`. Don't restyle them again unasked. **And back again, adjusted** (Sean, later that evening: "go back one update ... make it so the height of them is the same
  as these savant ones and make the circle text always white"): the studio bar once more, but 20px tall like Savant's and white
  digits in every bubble (no navy middle). **Final (Sean, the same night: "never mind just keep the savant ones ... make the bubbles for them the savant
  style too"):** Savant's bars and Savant's bubbles (r 10, 2px ring, white digits), exactly as before the studio page; only the
  section names in the title's type and the digits centred by `dy` differ. Leave them. **Reset (Sean, that night: "equal to whatever it was at 9am this morning"):** `pctSvg` is byte-for-byte the 9 am
  version (main at 89710a8) — bars, bubble, and its digits at `y: 1` in Savant's Roboto Condensed (a 100 at 10px, `.c3`); only
  the section names keep the title's type. `themes.js` loads Roboto Condensed 700 for those digits alone. Leave all of it. **Then, the same night, the studio look at Savant's size** (Sean: "the percentile bar style you gave me again but ...
  the same height as the savant style and ... the bubble ... font style height and fit exactly the same"): `pctSvg` is the 9 am
  code minus the 10 / 50 / 90 ticks, the dashed rules and the Poor / Average / Great row; labels bold navy, values plain
  (`.svval`), a faint track, a navy rule under each section name. The 20px bar and the bubble (r 10, 2px ring, white Roboto
  Condensed digits at `y: 1`, a 100 at 10px) are Savant's, untouched.
* **Type and ground** (Sean, 30 Sep 2026, same page): the whole site is **Barlow Condensed** (`--display`: headings, names, big
  numbers) + **Source Sans 3** (`--body`: everything else), loaded by `themes.js` (`F.studio`, the only font); Roboto
  Condensed is gone. **The swirl is gone**: `nopattern` is always on and the Appearance row is removed; pages sit on
  `--ground`, a pale tint of the scheme's `--accent-2` (pale Carolina blue on the default scheme). Don't bring the swirl back unasked.
* **No bold** (Sean, 30 Sep 2026, after the Font Studio page — he kept Barlow Condensed + Source Sans 3): one rule at the very end
  of `styles.css` sets every element to weight 400 except the percentile bubbles' digits (`.svnum`, Savant's Roboto Condensed 700).
  Bold was brought back for an hour (all but the card's stat names and the lists' numbers) and dropped again — Sean: "keep
  everything unbolded ... more minimalistic". Don't reintroduce bold unasked.
* **Heat maps share the bars' scale** (Sean, 30 Sep 2026: "the darkest red isn't dark anymore"): `pctStyle` takes its colour from
  `savantStyle` (Savant's #3661ad / #b4cfd1 / #d82129 in Lab), so a table cell and a bar at the same percentile match, and the
  sorted column (`.hot`, Fantasy's `.fsorted`) is its full colour again — the light tint from the fourth minimal pass is gone.
* **Projections and Buy low / Sell high were built and removed the same day** (Sean, 28 Sep 2026: "I don't need those") —
  the pages, the home cards, `tools/build_proj.py` and `proj.js` are gone. Don't bring them back unasked.
* **Starts / relief split** (Sean, 26 Sep 2026): a pitcher who both started and relieved (`ctx.GS > 0` and `G > GS`)
  gets a third split on his card, `state.split.role` = all / sp / rp. `V()` keeps the day rows whose `gs` flag matches,
  earned runs follow the same days, and a past season reads its day-by-day file for it (`byDay` in `histDataset`).
* `hist/` files built before a field was appended to `HITTER_DAY`/`PITCHER_DAY` lack it; `app.js` checks
  `indexOf(...) < 0` before using one. Keep doing that.
* **Fantasy Leaderboard / Trending** (Sean, 26 Sep 2026): the header menu is now just "Fantasy". Points total, per game (hitters' Pts/PA right beside Pts/G in every basis; on the card's Fantasy tab a points-per-PA tile, Per PA column and By season Pts/PA, the tile and the By season column heat-coloured against this season's qualified hitters — Sean, 29 Sep 2026: the card, not the leaderboard),
  per AB / PA, per start / relief app / IP, per week (weeks he played in); dates, vs LHP / RHP, home / away; expected
  points — hitters xPts (H / TB from dxBA / dxSLG, R and RBI × xwOBA/wOBA), pitchers nPts (luck-neutral) and uPts
  (uK / uBB / uERA). **The card's Fantasy tab works for any season** (Sean, 30 Sep 2026): a season without game logs — an
  older card, or a player with no 2026 games — is scored from his official line in `hist/fantasy-lines.js` (`fromLine` in
  `renderFantasyTab`: points, per game, per PA, categories and By season; no ranks, per-start tiles or game log; per PA coloured
  against this season's qualified hitters). Hand splits share each game's official line out by that day's Statcast rows (`fDayShares`), so
  vs L + vs R = the whole. See `docs/site-README.md` § Fantasy points.
* **Saved settings sync through a secret gist** (Sean, 26 Sep 2026): fantasy presets, stars, drafted, rankings, tiers
  and ranking sets (`SYNC_KEYS` in `app.js`) — Appearance ▸ Sync across devices, a gist-only GitHub key per device.
  Anything new that should follow him between devices goes in `SYNC_KEYS`; per-device UI state and Appearance don't.
* **Spring training Stuff+** (Sean, 29 Sep 2026): `build_history.py spring <year>` grades spring pitches with the last three MLB
  seasons' models against the last MLB season's pitch types (like the minors; `ref=`), park-adjusted within spring. Spring
  tracking is near-complete (2026: 1,039 of 1,045 pitchers have velocity). `cloud_daily.py` rebuilds and publishes this spring's
  file every morning through February and March, and `rescore` takes `spring-2026` tokens. The site stays regular season only,
  except the Stuff+ board's **Games: Spring training** option (`pb.src`, `springKey`: next year's spring once built, else this
  one's), which reads `hist/mlb-<year>-spring.js`; a name opens his spring card as the list popup (`state.cardDs` = the spring key; `renderModal` keeps it only on that board). EV-based stats are thinner there.

* **Taken back the same day** (Sean, 30 Sep 2026: "we won't show anything postseason related except game logs and then for spring
  let's just show nothing"): the card title offers regular seasons only (`pageTitle` reads `entry.s`, not `e.k`; a saved
  `state.cardDs` on a spring / PS key falls back to its regular season in `renderModal`), the Stuff+ board has no Games pill
  (`pb.src` is forced to the season), and Game Logs' switch is Regular season / Postseason only. The builds, `kindPool` and the
  rest of the machinery below stay, so bringing either back is a UI change. Don't show spring training anywhere unasked.
* **Postseason and spring on the cards** (Sean, 30 Sep 2026: "a dropdown on the MLB and say PS and spring training ST"): the
  card title's level dropdown (`pageTitle`) offers **MLB PS** / **MLB ST** beside MLB for any year he has them — `indexReady()`
  keeps each player's spring / postseason seasons aside in `e.k` instead of dropping them, `KIND_TAG` gives the short labels.
  Those percentiles are **against that year's regular-season qualifiers** (full season, same hand / venue split): `pool()` hands a
  spring / postseason dataset to `kindPool`, which takes the regular season's reference arrays (`regularOf`) and places every
  spring / October line among them; the dataset's `consts` are the regular season's too. A card waits for the regular season's
  file before ranking. Build: `build_history.py post <year>` grades postseason Stuff+ on that year's regular season and the two
  before; `cloud_daily.py` rebuilds this year's postseason every morning Sep–Nov (the minors step's index then offers it), and a
  `rescore` run now rebuilds the index too (`post-2026` / `spring-2027` tokens).

* **Leaderboard spans of seasons** (Filters ▸ Season and level: Season [from] to [to], then **Combined** — one line per player,
  every season in the span summed from rows — or **Each season** — every player-season its own line with a Year column;
  `lbKey` / `multiKey` / `multiDataset`). Combined players carry no season numbers of their own, so `dirInfo()` for a span asks
  its member seasons — before 30 Sep 2026 a combined span quietly led with wOBA instead of xwOBA. The season row wraps on a phone
  (`#lbseason`). Since 30 Sep 2026 a **Multiple seasons** button turns the span on / off (on from the latest season it starts two
  seasons back); the "to" pill and Combined / Each season only show while it's on. The pager, search and column ticks redraw the rows
  through `inListView` (`renderRows` / `renderColhead` step into the Leaderboard's dataset and split themselves) — they used to fall
  back to this season, so page 2 of a span showed 2026. `multiDataset` waits for the search index (which seasons are built): a span
  built before it arrived knew only 2026 and was cached that way (fixed 30 Sep 2026). Each season's directional xwOBA keeps **its
  own season's scale** in a span (`dirFor(p)`: an each-season player uses `p.src`'s `dirInfo`; a combined line's rows have `dnum`
  scaled part by part and the span's scale is 1) — one averaged scale had shown Gary Sánchez 2016 at .407 in a span vs .422 on his
  card (Sean, 30 Sep 2026). The name line carries the season (`.yr`: a player-season's year, a combined
  player's own seasons in the span), so the Year column is no longer automatic (only when ticked in Table).
* **Fantasy points as list columns** (Sean, 1 Oct 2026: "on the fantasy rankings and draft board ... points per game and points per
  PA"): Pts / Pts/G / Pts/PA (hitters) and Pts / Pts/G / Pts/IP / Pts/GS (pitchers) in every list page's Filters ▸ Stats, their own "Fantasy points" group in `renderColPick` (`FANT_H` /
  `FANT_P`, in `LB_EXTRA_H` / `_P`), shown as values, sortable. `fantFill` puts them on `V(p).m` from the official season line
  (`fantasy.js` / `hist/fantasy-<y>.js`, loaded by `colsFor` when a points column is ticked) under the current preset; `fsave` bumps
  `fantGen` and clears the pools so a scoring change re-scores. Full season of the last three MLB seasons only (a window, split,
  span or minors season reads "–").
* **Mock Draft** (Fantasy ▸ Mock Draft, `#mock`, `renderMock` and the `mk*` block before `NAV_GROUPS` in `app.js`; Sean, 2 Oct 2026:
  "practice mock drafts ... snake and auction ... function very very similar to espns ... allow pausing"): a draft room against computer
  teams on the Stuff+ board's standing card (every `[data-mode="planner"]` CSS rule also names `mock`; the room's own block is at the end
  of `styles.css`). Setup: snake / auction, 4-16 teams, your slot (or random), seconds per pick, or cap / nomination / bid seconds, AI
  speed, roster spots per slot (C, 1B, 2B, 3B, SS, 2B/SS, 1B/3B, OF, UTIL, SP, RP, P, Bench). Room: clock + Pause / End, player list
  (search, position pills, sort by ADP / your Proj / $, Draft or Nominate, ☆ queue), My team (slots filled by a bipartite matching,
  `mkAssign`), Board, Picks, Queue; auction panel with +$1 / +$5 / custom bids. At zero you get your queue's first player who fits, else
  the best available. Computer teams pick by ADP with noise and roster need (`mkAiChoice`), nominate from the top values and bid up to a
  private price around the player's $ (`mkTick`). Settings `draft2027.mock`, the draft in progress `draft2027.mockdraft` (comes back
  paused; leaving the page pauses it). **The 2027 ADP** (`mkPool`): the site's projection — 2024-26 official lines (`fantasy.js` +
  `hist/fantasy-lines.js`) under ESPN standard scoring, weighted .5 / .3 / .2, regressed toward the league rate, playing time weighted
  .6 / .25 / .15, aged — ranked by value over replacement (10 teams, default roster), then the **median** with the early 2027 lists in
  **`hist/adp-2027.js`** (hand-built 2 Oct 2026 from ESPN's top 50, Yahoo's top 25, CBS's position ranks and RotoWire's first 2027
  draft by position; keyed type+id — Ohtani the hitter and pitcher share an MLB id; position lists are placed where that position's
  n-th player falls in the projection). Those lists are category-based. Refresh the file when ESPN publishes 2027 ADP (its API had no
  2027 season on 2 Oct). The
  Proj column (and the final standings) use the **Scoring** picked at setup from the saved Fantasy presets (`mkScoring`, `mkSet.scoring`).
  **Default roster** (Sean, 2 Oct 2026, his league): C, 1B, 2B, 3B, SS, 2B/SS, 1B/3B, 4 OF, 2 UTIL, 8 P, no SP / RP, 4 bench (25); a saved roster
  that still equals the old ESPN default (`MK_OLDDEF`) moves to it on load, one he changed stays. The setup's reset link says Default.
  Same day: the draft slot is a row of buttons (Random, 1…N); a **Timer** button in the room's top bar changes the pick / nomination /
  bid clocks, the AI speed and the scoring mid-draft (a running clock longer than the new length is cut to it).
  **Later that day** (Sean: a 60-second countdown, sound alerts, "auction values ... very low for the top players"): the room opens on
  a one-minute countdown (`status: "pre"`, `mk.pre`; Start now skips it; no Draft / Nominate buttons until it ends — `mkGo`). Sounds
  are Web Audio tones (`mkSnd`, no files; the context opens on a tap — Start draft or any press in the room — as iOS needs): a chime at
  the start, a two-tone alert whenever you go on the clock or have to nominate, a tick in each of the last three seconds of every bid,
  of your own pick / nomination clock and of the countdown (`mkTicks`), a gavel when a player sells (a brighter one when you win him),
  a soft click for other picks; 🔊 / 🔇 in the top bar (`mkSet.sound`). Auction $ re-priced: replacement is the best player left
  after the **starters** are filled (benches out — `mkVOR(..., false)`); ESPN's 2026 values were tried as the curve the same day.
  **Final (Sean, 2 Oct 2026: "make the rankings based on the 2027 rankings and then do the $ auction values ... based on what my drafts
  experience was like ... ohtani should be the only crazy player, then maybe 1 or 2 above 60/70 and the rest of the tippity top tier
  guys ... 50-70")**: the **ADP is the 2027 lists' median** (`mkPool`) — the projection is no longer a vote; it only places players
  no list names, never ahead of the listed ones at their rank (+60). CBS / RotoWire DH lists are matched against **DH-only** hitters
  (matched against every hitter, RotoWire's DH #3 Yandy Díaz came out ADP 3). **$ = the price for his ADP rank** (`mkDollars`) on
  `MK_PRICE`: Sean's league's 2026 auction (`MK_MKT`, every price paid, 14 × $200 × 25, 191 of 350 at $1-2) with its top 26 smoothed
  (`MK_TOP`: 104, 76, 70, 67, 65 … 32; Ohtani $102 in a 14 × $200 room at Sean's ask). `mkCurve` maps the top ranks rank for rank (the stars are the same few in any room), deeper
  ranks at the same fraction of the pool, then shares the money over $1 a spot to the room's teams × cap: 14 × $200 gives Ohtani $102,
  Witt $75, then $69-50 for the next ten; 10 × $260 Ohtani $130. The $ column is the computer teams' market too (`mkMarket`), so
  what you see is what the room thinks. Proj stays the site's projection under your scoring.
  **Computer bidding** (Sean, 2 Oct 2026: "make the actual auction behave similarly" to his league): a team's price = the $ for his
  ADP × the room's mood on that lot (one draw for every team, `exp(0.22 · tier · gauss)` held to 1 − .3 tier … 1 + .35 tier, tier .4 for ADP 1 rising to 1 by ADP 2 × teams — a superstar swings least — Sean: "make it so the auction is random so it doesnt
  go exactly based on auction values adp every time") × 0.8 × inflation (`mkInflation`: money left vs what the best open players are worth) × its style (`MK_STYLES` / `mkStyleMul`:
  stars-and-scrubs, balanced, bargain, early spender, pitching- / hitting-heavy) × noise (σ 0.2) × its money per open spot; half for a
  player who'd only fill the bench. Stars are nominated first (any of the top 8 open), later a mix of the top 15 and $1 fliers; bids jump $3-10 while far under a
  price, then go up $1.
  **⏩ Skip** (Sean, 2 Oct 2026: "if I know I don't want a player I can fast forward through his bidding process"): beside Bid in the
  auction panel, `mkSkip` lets the computer teams bid the lot out at once with the clock's own logic (`mkBidders` / `mkAiRaise`, shared
  with `mkTick`) and sells him; a bid of yours that's still high stands until someone tops it.
  **On a phone** (Sean, 2 Oct 2026: the list "is only taking up 35% of the screen"): one frame instead of two, the clock bar and the
  list's search / sort / positions a line each (positions slide sideways), tighter rows, no bid-history line — the rows get ~61% of the
  screen between lots and ~46% while one is up for bid (they had ~33%). The block after the minimal passes' at the end of `styles.css`.
  **2027 projections drive the rankings** (Sean, 2 Oct 2026: "these rankings feel very odd and wrong, maybe use like some sort of 2027
  projection system ... fangraphs or zips or oopsy"): Steamer / ZiPS / OOPSY 2027 aren't published in October and FanGraphs is behind
  Cloudflare from the cloud, so **`tools/build_proj27.py` → `hist/proj-2027.js`** (repo only, run by hand; rerun after the season's
  last fantasy build) projects every official category: Marcel (2024-26 weighted 5 / 4 / 3, pitchers 3 / 2 / 1, regressed with 1200
  weighted PA / 600 weighted outs of the league rate, aged +0.6% a year under 29 / −0.3% over), a hitter's H and TB halfway to
  Savant's xBA / xSLG × AB (extra-base hits scaled to match), a pitcher's ER halfway to xERA, QS / RW / RL counted from 2026's game logs,
  and playing time that keeps a regular's lost season from sinking him (≥ 85% of his two fullest seasons; a young everyday player ≥ 560
  PA, a young starter ≥ 140 IP; caps 700 PA / 200 IP / 72 IP relief). `mkPool` scores those lines with the room's preset (`mine`, the
  Proj column) and **the ADP is value over replacement under the room's own scoring, teams and roster** (`mk.set`, else `mkSet`) —
  every team in a league drafts for the same scoring. The early expert lists (`hist/adp-2027.js`) are no longer read (category-based,
  which is what read odd); the $ curve is unchanged and follows the new order. ESPN standard, 14 × $200, Sean's roster: Soto $98,
  Misiorowski $72, Ohtani (hitter) $66, Skubal $63 … — eight P slots a team make aces valuable. Swap in Steamer / ZiPS when they're out
  (November) by writing the same file shape.
  **Ohtani is one player** (Sean, 2 Oct 2026: "ohtani should be valued as a pitcher and hitter thats why he should be $98 value guy and
  the rest are not too close"): `mkPool` folds a two-way player's pitcher entry into his hitter entry (points summed, `x.two` keeps the
  pitching part, the room tags him "DH + P"); he fills one hitter slot. 14 × $200: Ohtani $98, Soto $72, Misiorowski $66, Skubal $63.
  **Steady bid panel** (Sean, 2 Oct 2026: the bid and Skip buttons "dont move when new bids are made" and a new bid shouldn't reset
  the typed bid): `mkDrawLive` refreshes the panel in place (`w._refresh`, same lot) instead of rebuilding it; the price, high bidder and
  +$ buttons have fixed widths with tabular digits and the bid history its own line; the typed bid is kept in `mkUI.cust` per lot (and
  its focus) across full redraws, cleared once it's placed; Enter in the box bids. **Teams tab** (same day: "see the current budget and
  max bid for every team"): a side / phone tab listing every team's money left, max bid ($1 kept for each other open spot), spots left
  and projected points, the high bidder marked; a name opens that team's roster.
  **Cards pop up in the room** (Sean, 2 Oct 2026: "when i click on a player let it give a pop up window that i can exit ... similar
  players ... just another pop up window"): `renderModal`'s `listMode` includes `mock`, so a name opens the popup card over the draft
  (the clock keeps running); and on every popup page a cross-season Similar name opens that season's card as the popup (`state.cardDs`,
  the hist file loaded first — a placeholder `p0` shows "Loading 2019 season…") instead of going to `#player`. × goes back to the page.
  **Default roster has two UTIL** (Sean, 2 Oct 2026; `MK_OLDDEF` lists both earlier defaults so a saved copy of either moves up).
  **Louder** (Sean, 2 Oct 2026: "make the auction or pick sounds much louder"): `mkAudio` builds a compressor + 2.5× master gain once,
  every cue is a square tone with a triangle an octave under at 3-4× the old level (`mkSnd`'s `two`), your-turn plays twice, and on an
  iPhone `navigator.audioSession.type = "playback"` puts the sounds on the media channel (louder, and not silenced by the mute switch).
* **Positions shown are where he played that season** (`playedLabel`: positions with a tenth of his games, most first, up to three;
  SP / RP by that season's starts and relief), on the Leaderboard, Trending and cards; next year's fantasy eligibility (`posLabel`)
  only on Rankings, the Draft board, Eligibility and Fantasy (`posShown`; Sean, 30 Sep 2026).

* **The "xyz layout" (Sean, 3 Oct 2026: "save the current site so i can go back to it if i want, call it xyz layout")**: the site as
  it stood that afternoon is the branch **`xyz-layout`** (a tag could not be pushed through the proxy) and a live copy at **`/xyz/`** — `xyz/index.html` (with `<base href="/">`
  so it reads the live `data.js`, `days.js`, `hist/` and `build.json`) plus its own `app.js`, `styles.css`, `themes.js`,
  `defaults.js`. It is frozen: the daily build and `sync_tools` don't touch `xyz/` (a Mac publish that mirrors the whole deploy
  folder could drop it — the branch is the real backup). The redesign that replaced it is below.

* **Header and Leaderboard column tabs** (Sean, 3 Oct 2026, after a full redesign prototype he liked but didn't take: "keep the
  current site design and format as is ... introduce some of the functionality"): the header is **Home · Leaders · Stuff+ · Fantasy**
  (`pitchBoardEl` puts the Stuff+ link in the header and moves Fantasy after it; `NAV_GROUPS`'s leaderboard group is labelled Leaders
  and no longer claims `pitches`; More is a quiet ⋯ at the end with the same menu); the Leaderboard / Recent have **column-set tabs**
  — Hitters / Pitchers, then Standard · Advanced · Batted ball · Plate discipline (· Stuff for pitchers) — `LB_SETS` / `renderLbTabs`
  (called from `renderColheadIn`), the row `#lbtabs` between the pager bar and `#bscroll`; a tab writes the same column list as
  Filters ▸ Stats (`setColKeys`), a list matching no tab shows a Custom tab that opens Filters ▸ Stats, and `state.lb.tabs` moves a
  never-customised `LB_SLIM` list to Standard once. `LB_SETS` sits by `LB_SLIM` at the top because that migration runs at load.
  Cards stay popups; the rows keep scrolling inside the standing card. The prototype itself is a Claude artifact, not in the repo.
  **Then, the same day** (Sean, on the Stuff+ board: "i like this look for this page ... make the leaderboards page like this too, so now
  everybody is on the one page and it scrolls"): the Leaderboard / Recent list **everyone** (`onePage()` makes `pageWindow` one page, so
  no page numbers), the filter row (Filters, Season / Recent, the count "267 hitters · 2026 · 300+ PA" at the right) sits on the ground
  with no blue bar, the column tabs + rows' box are the one framed table, and a note (`.lbnote`, in `#notes` from `renderChrome`) sits
  under it — the block at the end of `styles.css`. Rankings / Draft board keep their pager.
  **And again** (Sean, the same hour: "get all of this stuff to be in the upper area where filters is ... separate the filters to be
  their own individual buttons ... for like standard advanced etc make that one button of itself ... dates has the capability to filter
  by like most recent PAs or days"): on the Leaderboard / Recent the one Filters button is **six** — Position · Filters · Stats · Splits ·
  Dates · Table format (`renderToolButtons` under `onePage()`, each opening the same dropdown on its tab; `placePop` anchors to the open
  tab's button; Dates says the window in effect, `datesLabel`); the Hitters / Pitchers switch and the column sets ride in that same row
  (`renderLbTabs` is called from `renderPager` and puts `#lbtabs` before the count), the sets as **one pill** (`pillSelect`, "Standard ▾",
  Custom when the list matches none — tapping Custom opens Filters ▸ Stats); the rows' box is the whole framed table. The **Dates tab**'s
  Last N days / Last N PA show the number box and nothing else (one-tap presets were tried and taken out the same hour at Sean's say), and the listing minimum inside a
  window is **`listMin`** — Last N lists anyone with ¾ of N, a date range / last N days scales the Min box by the window's share of the
  season's game days (a full-season 300 had listed nobody over 30 days); Recent keeps its own "at least" box. The count line says the
  window's minimum ("292 hitters · 2026 · 49+ PA in the window").
  **Then** (Sean, the same hour, from a screenshot of the Position dropdown): the dropdown shows **no tab row** on the Leaderboard /
  Recent (`popBody` skips `grpTabs()` under `onePage()`, class `notabs`) since the buttons are the tabs; the **Season / Recent switch is
  gone** from the bar (`seatFilters` removes it everywhere — the Dates presets cover a recent window; `#trending` still works by hash);
  the **Hitters / Pitchers switch is gone** (the Position button has them). The row is the six buttons, the Standard ▾ pill, the count.
  **Same hour**: the **Min PA / IP box rides in that row** too (Sean: "add in the min PA box to that top area instead of one of the
  filter pop up boxes ... for pitchers ofc make it innings"): `renderPager` keeps `#minfield` in `#pagertop` across redraws (it parks
  it rather than removing it, and never moves it when it's already after the buttons, so typing keeps the cursor), `parkControls`
  leaves it there, and the Filters panel's Order and minimum row has no Min box or Per page on the Leaderboard; the label is Min IP for
  pitchers (`renderMin` / `sampleLabel`). The Stats panel lists the **Pitching+ family as its own group** — Pitching+, Whiff+ (loc),
  Batted-ball+ (loc), Location+, Pitching uERA — whatever the card's data carries (Sean: "i dont see any of the pitching+ stats").
* **Command (Sean, 3 Oct 2026)**: see §4 — two more models (swing, called strike) give every pitch a strike chance and a chase chance
  from where it was thrown and the count; **xBB%** is the walk rate those spots deserve, **Pitching uBB%** (0.6 uBB% + 0.4 xBB%) is what
  Pitching uERA walked, **Command+** was xBB% as a share of runs against the league. **All of it came off the site the same evening**
  (Sean: xStrike / xChase "way too inaccurate", then "get rid of the command models entirely"): both uERAs walk at the old uBB% again and
  no column remains; the build's sums are inert. Don't bring any of it back unasked. Needs the models retrained (Actions → Train Stuff+ models) and every
  season rescored; a file built before the fields reads "–" and keeps the old Pitching uERA walks.

* **Home, 3 Oct 2026** (Sean: "not make it the starred players ... leaderboard for both xwoba and pitching uERA and then also add a
  trending for hitters of last 100 PAs and then last 50 IP for pitchers by pitching uERA", then "get rid of Sean's Site on it too",
  "make the leaderboard have the same column headers format as the stuff+ table"): `renderHome` draws two cards — **leaders**
  (xwOBA, 300+ PA; Pitching uERA, 100+ IP, `puOf` from the pool's stats) and **Trending** (xwOBA over each hitter's last 100 PA, 75+ in
  the window; Pitching uERA over each pitcher's last 50 IP, 37.5+) from the day rows through `withWindow`, "Loading game-by-game
  data…" until `ensureDays()` has days.js, then it redraws itself; each list's name opens the Leaderboard with that position, sort and
  window. No starred-players card. The header's **wordmark is hidden** (`header.top .wordmark { display: none }`) — Home is in the nav.
  The Leaderboard's column names wear the Stuff+ table's header format (11px, 8px above and below; the end of `styles.css`), and the
  rows' box has a 1px navy outline. **The home lists fill the screen** (Sean, the same hour: a desktop had the bottom third blank): a
  phone shows five rows a list, a desktop as many as its height holds (`N` in `renderHome`, 5-15, 50px a row under a 310px allowance).
  The Stuff+ table has the same navy outline and the Leaderboard's rows are as tall as its (46px, `min-height: 45px` on `.row-main`;
  Sean, the same hour). A list row's second line leads with the **team** (`.teaml`, Sean: "add the team in like the stuff+ table has").

* **The format pass, 3 Oct 2026** (Sean picked items 1-8 and 10-15 of a recommendations list; **9, a stat strip under the card's
  band, was mocked up and declined** — "oh no dont do that"; don't bring it back unasked). The block at the end of `styles.css`
  ("the format pass"): **one frame** — every table, card and popup in a 1px outline of `--frame` (navy; `#4d6ea3` in dark mode, where
  the navy vanished); **one table skin** — the Fantasy page, the Stuff+ board, the Leaderboard and every card table (Season Stats,
  Game Logs, Stuff, Fantasy, uERA) have 11px grey column names on the pale ground over a grey hairline (the 2px light-blue rule is
  gone), 13px tabular cells, 46px rows (the card's own rules carry `#modal`, so the skin's do too); the Leaderboard's cells at 13px;
  a ▾ / ▴ on the sorted column name (`#colhead .h[aria-sort]::after`); **fewer blues** — button, pill, segment and card-tab outlines
  are grey (`--line-soft`), light blue only while active or open, the home lists' links in `--ink-2`; the phone's Leaderboard filter
  row is one sideways-sliding line; Similar is plain names with dots between; the home lists' team line 11px and value 13.5px. In
  `app.js`: the Stuff+ board's rate cells drop the % (the headers say Use% / xWhiff% / xGB% / xPU% / …·loc%) and **colour only the
  sorted + column** (`pb.heat`, a "Colour: sorted / all" pill); the pitchers' headline column is **Rating** (was "Score"; the tooltip
  carries `scoreNote.P`); **Table format left the Leaderboard's row for the ⋯ menu** (`renderChrome`, `placePop` hangs it under the
  first button); home has a third card, **Last game day** (the latest day in `meta.days`: the best xwOBA games with 3+ PA from
  `hitGameLog`, the best starts by Stuff+ with 3+ IP from `gameLog`), the three cards side by side from 1180px (`.hgrid`, names 13px there).
  **Table headers are navy with white text** (Sean, the same evening: "make the tables headers be navy and white text"): the block
  after the format pass in `styles.css` — `#colhead`, `.ftable th`, the Stuff+ board, every card table and the game log (whose own rule
  carries `:is(#modal, #xboard)`, so the override does too); the sorted column name is light blue on the navy.
  **Then** (Sean, the same evening): **no ▾ on the sorted column name** — the Leaderboard's header row keeps the two-line height it had
  with it (13px above and below, ~40px); and the **card's tables are compact again** (12.5px cells, 5px padding, ~30px rows, the navy
  header 6px above and below) — Sean: "way too big for what is needed for the player card". The 46px rows stay on the lists.

* **One Pitching+, the whiff check, Skills first (Sean, 4 Oct 2026: "get rid of stuff+ and pitching+ being separate and just have one
  pitching+ stat that basically alerts pitchers that are getting more whiffs than their stuff and command would indicate and are likely to
  regress next year ... and then also an indicator for the other case ... on the pitcher player cards make the first section called Skills
  and then add in gb% and popup% and mix woba and yeah change mix era to mix woba")**: **Pitching+ is the one grade shown** — the card's
  Stuff section is Pitching+ · Whiff+ · Batted-ball+ · Location+ · velo · extension (`PITCHER_CARD` / `PITCHER_SUB["pitch"]` in the build,
  `PCT_COLS_P`; `data.js` patched by hand), the Stuff tab is gone (`BTABS_P`: Pitching+ · pERA · Game Logs · uERA), the header link and the
  board (`#pitches`) say Pitching+ and the board's columns are the location family only (`pb.sort` falls back to `pitp`), Game Logs grade
  each outing and each pitch of a day by Pitching+ (`gameLog` reads `stuffPlusLoc(g).pitch`; `gamePitches` adds `locDelta` on the day's
  `nl / wl / … / ps` sums via `withTypeBase`; `seasonPitches` reads `pitp / whfpl / bbpl / xwhfl …`), home's last-game-day list is "Pitching+
  that start", Similar's skill list uses `pitch`, the Leaderboard column set is **Pitching+** (`LB_SETS`), and saved lists / sorts drop
  `stuff swhf sbb suera aopt` on load. Stuff+ is still **built** (the models, day sums, `m.stuff / swhf / sbb`, Stuff uERA and Arsenal Opt.
  in `app.js`) — it's inside Pitching+ and the Pitching+ tab's sub-head says "stuff alone N" — just not a card metric, column or tab. Don't
  bring the separate Stuff+ views back unasked. **The whiff check** (`renderWhiffCheck` / `wgapVerdict` under the Pitching+ tab's table, and
  the column **Whiff vs proj.** `wgap` in `SIDE_P` / `LB_EXTRA_P` / `NEXT_KEYS`, pool stat + percentiles, lower = better, signed): his
  Whiff% minus `projRates(p).xw` (pWhiff%, the next-season projection that never sees his actual rate). History 2020-26, 300+ BF both
  years (scratch `wgap.py`): 2-4 over → 76% lost whiffs next year, −2.0 (K% −2.2); 4+ over → 96%, −3.7 (K% −3.5); 2-4 under → 82% gained,
  +1.8 (K% +1.3); within 2 → coin flip; slope −.67 (two thirds of the gap comes back); r with next year's whiff change −.45. Verdicts:
  ≥ +2 "Likely to regress", ≤ −2 "Likely to improve", else "In line", each with its history line. Kyle Bradish 2025 (34.8% on 126 BF vs a
  25.8% projection) → 23.6% in 2026, and his 2026 card reads "Likely to improve · −3.7". **Skills** is the card's first section: Whiff%,
  Strike%, GB%, Popup%, **Mix wOBA** (`mixw` for pitchers: `mixWOBA` in `app.js`, the league's wOBA per ball in play for his mix with the
  air balls split at the pool's line-drive share, lower = better; pool stat + `statsFor` + `metricValue` + sort, the hitters' `m.mixw`
  untouched); Batted Ball is GB% · Popup% · Mix wOBA and Mix ERA is a column only (still in `PITCHER_CARD`'s Batted ball group for the pool).
  The glossary's `mixw` entry covers both sides.

* **pERA, Pitching uERA and the Game Logs tabs off the cards (Sean, 4 Oct 2026: "Get rid of pERA and pitching+ uERA I simply just want
  expected whiffs GBs and pus. And no need for game logs on pitcher or hitter player cards")**: `BTABS_P` is Pitching+ · uERA, `BTABS_H` is
  Mix; the Pitching+ tab shows the table (xWhiff / xGB / xPU against actual, per pitch and in all) and the whiff check, no uERA box under it;
  the Leaderboard's Projected group is pWhiff% · pGB% · pPU% · Whiff vs proj. (`NEXT_KEYS`); `RETIRED_P` (`stuff swhf sbb suera aopt puera
  pera nk nbb`) keeps those keys out of the Sort by list, `LB_EXTRA_P` / `LB_SETS` / `VS_P` no longer name them, and saved lists drop them on
  load. Home's leader and trending lists are **uERA** (`puOf` reads `st.uera`). Everything is still computed (`renderNextTab`,
  `renderGameLogs`, `pitchUERA`, the pool's `pera / nk / nbb / puera`) — a UI change brings any of it back; don't, unasked.

* **Expected = the Pitching+ model's own numbers (Sean, 4 Oct 2026, Ian Seymour's card: "his expected whiffs are 26.9 not 25.1")**: the
  whiff check and the xWhiff% / xGB% / xPU% columns (`nwhf / ngb / npu`, group "Expected (Pitching+)") read `projRates(p)` = `pitchRates(p)`,
  the location-aware model's rates on his swings / balls in play — the same numbers as the Pitching+ tab's All pitches row. The two-model
  next-season blend (`PPITCH` / `projPitch`, still in the per-pitch `renderNextTab`) had read a point or two off the table and confused the
  page. The whiff check's history is on this gap (scratch `wgap2.py`): 2-4 over → 77% lost whiffs, −2.2 (K% −2.3); 4+ → 100%, −3.9 (K%
  −4.6); 2+ under → 73% gained, +1.5 (K% +0.9); within 2 → −0.7, the league's drift. The models themselves are unchanged (the fixed file
  trained through 2025); Seymour's four-seam reads 23.0 expected / 26.0 actual, his changeup 35.4 / 38.4.

* **nERA where uERA was (Sean, 4 Oct 2026: "get rid of uERA and just go with a luck neutral ERA called nERA and place that on the player
  card where uERA was")**: the band's season line reads nERA (the view's `V(p).m.nera` under a filter, `p.m.nera` otherwise), the card's tab
  strip is Pitching+ · nERA (`renderLuckBox`; `BTABS_P`), Season Stats' last column is **nERA** (the season's own, chipped by its percentile
  among that season's pitchers — `uera(season)` now returns `V(q).m.nera` / `pct.nera`; a minors line shows its level's own through `milbN`,
  the MLB-equivalent uERA column is gone from there, `milbU` stays for Call-up Watch), home's pitcher lists are nERA (`puOf`), the Standard
  column set ends in nERA, `uera` is in `RETIRED_P` and dropped from saved lists, Similar's skill list uses `nera`, and `uera` left
  `PITCHER_CARD`'s Expected & contact (uK% / uBB% / u(K-BB%) stay as columns). uERA is still computed everywhere underneath. **The overnight
  cloud build regenerated `data.js` from a checkout older than the day's PRs** (its `--steps mlb` ran last in a rescore job started at 20:45),
  which put the 50 / 50 weights and the old card layout back on the live site for a few minutes; `data.js` was re-patched by hand. A rescore
  run's final MLB build uses the `tools/` it started with — merge `tools/` changes before dispatching one, or re-patch `data.js` after.

* **xRating (Sean, 4 Oct 2026: "an xRating, that has the same weights but uses xwhiff, strike%, and then the expected mix woba from
  pitching+")**: `meta.pitcherWeights` over the percentiles of the Pitching+ model's expected Whiff% (`nwhf`), his Strike% and **xMix wOBA**
  (`nmix` = `mixOfShares(xg, xp, sorted)`: the Mix wOBA his expected GB% / PU% imply, air balls at the pool's line-drive share, lower =
  better) — pool stat `xrat` + percentiles + sorted (the pool's `PK` block and `statsFor`; the key map `X = { whf: "nwhf", mixw: "nmix" }`
  so a weights change in the build carries over), columns xRating / xMix wOBA (`SIDE_P` / `LB_EXTRA_P` / `NEXT_KEYS`), a "Rating N ·
  xRating N" line on the Pitching+ tab above the whiff check (`.xrating`; names a gap of 8+). Backtest 2015-26 starters, 15+ GS
  (scratch `xrat.py`): next season's points per start r .52 vs the Rating's .54 (same season .66 vs .73), year to year .79 vs .73, and
  Rating − xRating predicts next year's Rating change at slope −.44 (half the gap closes). Bubic 2025: Rating 84, xRating 67 → 2026
  Rating 56. The Rating itself is unchanged.

* **As a starter, and xRating beside the Rating (Sean, 4 Oct 2026: "pitchers are relievers in year 1 and then become starters in year 2
  ... is there a way to basically translate that ... And in the tables put xRating right next to rating")**: a reliever's Pitching+ tab
  carries an **As a starter** line (`renderAsStarter` / `AS_SP` / `asStarter`): his xWhiff, Pitching+ and FB velo moved by the
  reliever-to-starter effect from history — every RP → SP pair 2015-26 (102) against RP → RP (1,724), scratch `role.py`: the next-season fit
  for the movers minus the fit for the stayers, at his value (xWhiff 3.47 − .19x, Pitching+ 27.17 − .32x, Stuff+ 27.29 − .32x, velo
  15.30 − .17x — a −0.9 whiff point, −4 to −7 Pitching+ and −0.6 mph for a typical reliever, more the better his reliever numbers; Strike% goes the
  other way, +0.4 to +0.5 (`role3.py`: Zone% +0.7, first-pitch strikes +1.0, three-ball strikes +3.0, Chase% flat, BB% −1.1 — a starter
  paces himself; `strk: [1.38, −.015]` in `AS_SP`, on the line and in the starter xRating); Location+ doesn't move; the mix barely does and is carried for completeness — `role2.py`: xGB% 4.42 − .120x ≈ −0.8, xPU% +0.1, xMix wOBA
  .0629 − .167x ≈ +.001, shown on the line and in the starter xRating) — and his **xRating among starters** (the translated xWhiff, his Strike% and expected mix placed in
  the SP pool). Bubic 2024: xWhiff 27.7 → 25.9 (2025 actual 25.1), Pitching+ 106 → 100 (actual 96.5), xRating 86 → 77 among starters.
  The reverse (SP → RP: +1.3 whiff, +6.5 Pitching+, +1.1 mph) isn't shown. **xRating is the first column** of every pitcher column set
  (`LB_SETS`, right after the Rating headline) and `state.lb.xratFront` moves it to the front of saved lists once.

* **The SP / RP split on the Pitching+ tab (Sean, 4 Oct 2026: "make it so the pitching+ stuff and xwhiff xgb and xpu work for the RP and sp
  splits for guys who did both")**: it always was wired (`arsenalView` filters the arsenal day rows by the started flag) but had been
  broken since the location family shipped — `meta.arsDayFields` carries **`gs` twice** (the started flag at index 3 and the stuff-only
  ground-ball chance sum `gs` in `nl wl ws nb gl pl gs ps`), `Object.fromEntries` keeps the later index, so the role filter compared a
  probability sum with 0 / 1 ("As SP" read "No graded pitches", "As RP" summed a few dozen pitches). `arsenalView` now reads the flag at
  `ARS_F.indexOf("gs")` (`gsI`); the sums still use the later `gs` for the chance. Don't rename either field — every `hist/ars-*.js`
  carries the list. Under a role split the tab's head, table, xWhiff / xGB / xPU pairs, the whiff check and the Rating · xRating line all
  follow (the day rows' sums in `V()`, the pool in that split).

* **xSkills (Sean, 4 Oct 2026: "below skills can you put xSkills which is their xwhiff, strike%, and expected mix woba")**: the pitcher
  card's second section (`PCT_COLS_P`), xWhiff% · Strike% · xMix wOBA — the xRating's inputs, ranked off the pool's `nwhf` / `nmix` stats
  (their percentiles come from the pool's PK block, so a window or split re-ranks them like everything else).

* **All as SP (Sean, 4 Oct 2026: "for pitchers who did a bit of both SP and RP can you normalize their RP xWhiff and xgb and xpu for them as a
  starter if the filter is on starter. So again still show all their innings but just show it as they were a starter")**: a fourth Role option
  for `bothRoles(p)` pitchers, `state.split.role = "spn"`. `roleOf` returns it; `roleFilt` (−1 / 1 / 0 for the day filter — spn keeps every
  day), `roleNorm` and `roleWord` ("all innings as SP") sit beside it, and the two game-log filters (`fViewLine`, the Fantasy tab) treat it as
  all. `V()` sums, beside the raw day rows, `tN.stwl / stgl / stpl` with the relief days' sums (`gs` flag 0) moved by `spNorm(k, sum, n)` =
  `(1 + b)·sum + a·n / 100` from `AS_SP`'s xwl / xgb / xpu — and hands those to `_stwl / _stgl / _stpl`, so `pitchRates` → `projRates` →
  nwhf / ngb / npu / nmix / xrat / wgap (the pool's PK block, `statsFor`, xSkills, the whiff check, the Rating · xRating line) all read the
  normalized rates; `stuffPlusLoc` keeps the raw sums, so Pitching+ / Location+ don't move. `arsenalView` does the same per pitch type
  (`wlN / glN / plN` beside `wl / gl / pl`; `locDelta` prices the raw spots), so the Pitching+ table's xWhiff / xGB / xPU per pitch and the
  All pitches row match. A `.spnorm` note under the tab says what moved. Under the mode the whole pool is normalized the same way (every
  pitcher's relief days), which is the reference the percentiles want. Montero 2026 (25 GS of 32 G): xWhiff 22.4 → 22.3, xGB 41.0 → 40.9.

* **Zone & Chase is the walk formula (Sean, 4 Oct 2026: "replace strike % zone % and chase % with the stats in that formula with a 0.82 r^2")**:
  the pitcher card's Zone & Chase section is BB% · Strike% · **1st-pitch Strike%** · **3-ball Strike%** (`PCT_COLS_P`; `fstrk` / `b3strk`, built
  since 3 Oct 2026, now card metrics through `PITCHER_CARD`'s Zone & chase group — `data.js` patched by hand — so the pool ranks them; labels in
  `OUTCOME_LABEL_P`, glossary entries, `SHORT`, the Stats panel's Discipline group). Why (scratch `bbstrk.js`, every 100+ BF pitcher-season
  2020-26, BF-weighted): BB% on Strike% alone R² .58 (error 1.67 points); on Strike% + first-pitch + three-ball strike rates R² .82 (1.09). At
  the same Strike% a higher-whiff pitcher walks more (+0.12 BB% per Whiff% point: Strike% counts whiffs and fouls, which bunch in two-strike
  counts, and PAs that don't end on contact run to three balls — K% and BB% are uncorrelated raw, r .28 at fixed Strike%); the residual's
  correlation with three-ball strike rate is −.70, with Zone% / Chase% / Swing% under .06. The "walks beyond Strike%" residual repeats year to
  year at r .49 (half skill, half noise); three-ball strike rate itself at .39. Zone% / Chase% stay fold-outs under Strike% (`PITCHER_SUB`) and
  columns. Files built before the count-state fields show "–" for the two bars.
  **xBB% (Sean, the same hour: "below bb% add xBB%")**: the formula itself as a card metric right under BB% — `xBBFormula(m)` / `XBBF`
  (61.762 − 0.545·Strike% − 0.026·1st-pitch Strike% − 0.229·3-ball Strike%, the pooled BF-weighted fit; the SP / RP fits were within 0.1 of
  it), set on `V(p).m` for every pitcher view like the hitters' xK%, key **`xbbf`** (`xbb` was the command models' walk rate and the
  saved-list migration still drops that key), a `SIDE_P` def (lower = better) so the pool ranks it, glossary / `OUTCOME_LABEL_P` / `SHORT` /
  Stats-panel Discipline entries. Misiorowski 2025: 11.0 actual vs 7.9 expected; 2026: 6.6 vs 5.4. Null without the count-state fields.
  **Then the columns rebalanced (Sean, the same hour: "put that section on the right side ... get rid of the stuff models ... just make it
  fastball velo and extension ... put results below xSkills")**: `PCT_COLS_P` left = Skills · xSkills · Results · Swing & Miss, right = Zone &
  Chase · Batted Ball · Stuff (Fastball velo, Extension only — Pitching+ / Whiff+ / Batted-ball+ / Location+ live on the Pitching+ tab and
  stay columns). Ten rows a column. **xSkills is xWhiff% · xBB% · xMix wOBA** (Sean, the same hour: "replace strike% with xBB%") — the
  xRating's own inputs are unchanged (Strike%, as the Rating).
  **xK% (Sean, the same evening: "an xK% in the xSkills and base the whiff% in the model on their xWhiff%")**: the K% formula (scratch
  `bbstrk.js` / `kconv*.js`: K% = −26.03 + 0.583·Whiff% + 0.552·Strike% + 0.367·2-strike Whiff% − 0.174·2-strike Swing%, every 100+ BF
  pitcher-season 2020-26, BF-weighted, R² .80 / error 2.4 against Whiff% alone .71 / 2.8) run with **the Pitching+ model's expected whiff
  rate** (`projRates(p).xw`) in place of his and his two-strike whiff rate scaled by the same ratio; Strike% and the two-strike swing rate
  his own — `xKFormula(m, xw)` / `XKF`, key **`xkf`** (the hitters' xK% is `xk`), computed where `nwhf` is (the pool's PK block, `statsFor`'s
  `nx`) since it needs `projRates`, so it's in `NEXT_KEYS` (Stats group "Expected (Pitching+)", the sort-key path), a `SIDE_P` def, labels /
  glossary / `SHORT`, and **xSkills is xWhiff% · xK% · xBB% · xMix wOBA** (eleven rows on the left, ten on the right). What the K% residual
  is: it correlates with called strikes / Strike% / Zone% (+.34), two-strike zone rate (+.26) and two-strike whiff rate (+.19), walks −.24 — a
  whiff is a strikeout only with two strikes; it repeats year to year at r .49 (odd / even game days within 2026: .19, so a single season is
  half noise), a career BF-weighted version at .52, and it regresses at exactly K%'s own rate (next K% = 4.4 + .77·K% − .04·gap), so it is a
  **trait, not a regression flag** — Wheeler +2 to +3 every year (Strike% 64-67, two-strike whiffs ≥ his overall, two-strike zone 42-47%),
  Hunter Brown / Skenes / Cole / Misiorowski +2 to +3 career; Wandy Peralta −3.7, Grant Holmes −3.0, Sánchez −2.4, Valdez −1.9, Webb −1.6
  (sinker / contact pitchers who pitch to contact once ahead). A process-only model of the gap (two-strike zone, FB share, chase, Z-Contact,
  best-pitch gap, zone, count strikes, velo) reaches r .45 same-season / .36 next and misses Wheeler and Webb entirely — their trait is in
  sequencing / called third strikes the build doesn't keep. Candidate fields for a later build: two-strike called-strike rate, two-strike foul
  rate, put-away pitch share. Sasaki 2026: K% 23.6, xK% 29.1 (xWhiff 34.4 vs 29.7 actual; two-strike whiffs 25.5 under his overall).
  **Then the most accurate version (Sean, the same evening: "make it so xK% is whatever formula gives you the most accurate version", "make
  xskills just use xk, xbb, and mix xwoba", "make the weight for xskills 55%/35%/10%")**: `XKM` / `xKModel(m, xw, xws)` — scratch `xkfit.js`,
  every 100+ BF pitcher-season 2020-26, each input centred on its season's 100+ BF league, ridge λ 3, held out season by season (300+ BF
  scored). With his actual whiff rates the best same-season fit (all rates + stuff, rmse 1.43) is uK% in all but name and forecasts next
  year's K% no better than his own K% (3.61 vs 3.55); with the whiff side **expected** — `projRates(p).xw` (location-aware, over swings) and
  `stuffRates(p).xw` (stuff-only), no actual Whiff% / CSW% / SwStr% / two-strike whiff — plus Strike%, Swing%, Z-Contact%, Zone%, Chase%,
  first-pitch / three-ball strike rates, two-strike swing and zone rates, FB velo, extension, Pitching+ and Location+ it reads 1.95 same-season
  and **3.40 next season, the only version that beats his own K% at next year's** (the 4-stat xWhiff form 3.75, Whiff% alone 3.62); SP / RP
  fits were no better than pooled. Three tiers (full → without the stuff grades → `xw strk swing zcon zone osw` for the minors) through
  `rateFit(…, "k", XKM, L)` with `L = lgRatesP()` (now carrying `pitch`) plus `lgXw()` — the dataset's BF-weighted expected whiff rates over
  every 20+ BF pitcher, cached per `viewKey`. Centring on the league is what takes the 2026 model's hot calibration out (Sasaki 29.1 → 26.3).
  **xSkills is xK% · xBB% · xMix wOBA** and the **xRating is their percentiles at 55 / 35 / 10** (`XRW`; the pool's xrat block, `statsFor`,
  the `.xrating` line and glossary say so; the Rating keeps `meta.pitcherWeights`). `renderAsStarter` re-runs xK% / xBB% on the translated
  inputs (both whiff rates by `xwl`'s effect, Strike%, `fstrk` +1.0 / `b3strk` +3.0 from role3.py as plain shifts in `AS_SP`, velo,
  Pitching+) for the starter xRating and shows them on the line. 2026: Sasaki K% 23.6 / xK% 26.3, Wheeler 29.9 / 27.9, Webb 25.7 / 30.0,
  Devin Williams 28.3 / 33.3.
  **And then same-season accuracy over forecasting (Sean, minutes later: "i dont care as much about its ability to predict future seasons, i
  want the highest correlation for current season. My goal is to find guys that are true underperformers and weed out guys that are true
  overperformers or frauds")**: `XKM` is the actual-rate fit — Whiff%, CSW%, SwStr%, two-strike Whiff%, Strike%, Swing%, Z-Contact%, Zone%,
  Chase%, first-pitch / three-ball strike rates, two-strike swing and zone rates, GB%, PU%, FB velo, extension, Pitching+, Location+, Stuff+
  and both expected whiff rates (small weights), pooled, centred on the season's league, ridge λ 3: held out season by season rmse 1.42 /
  mean error 1.12 on 300+ BF pitchers, in-sample r .954 (the expected-whiff version 1.95, Whiff% alone 2.36; by-role fits no better). Tiers
  without the stuff grades (1.54) and the six basic rates (1.99). So K% − xK% is pure conversion now — and it repeats (Wheeler over, Webb
  under, every year), so the glossary says it's what he does, not what he'll stop doing; the whiff check stays the luck read. The As-a-starter
  line moves his actual whiff rates by the `xwl` effect too (`wr`) so the starter xK% is consistent. 2026: Sasaki 25.0, Wheeler 28.7, Webb
  27.9, Devin Williams 29.3.
  **Significance (Sean: "figure out the statistical significance of guys like tyler phillips, roki sasaki, skeens, wheeler, jacob webb";
  scratch `sig.js`)**: a season's K% − xK% gap has variance ≈ 0.76 + 763 / BF (sd 1.8 at 300 BF, 1.4 at 600), the 0.76 being the spread of true
  conversion talent (sd 0.87; 0.82 from the year-to-year covariance), so one season is about ¼ talent. Career gaps weighted by 1 / noise, with
  z: Hunter Brown +2.5 (4.6), Skenes +2.5 (4.0, p < .001), Mason Miller +2.6 (2.8), Cade Smith +2.2 (2.3); Wandy Peralta −2.7 (−3.9), Phillips
  −2.5 (−2.9, p .004), Webb −2.1 (−2.6, p .008), Valdez −1.2 (−2.9), Sánchez −1.2 (−2.4); Wheeler +0.4 (z 1.0 — his over-performance against
  Whiff% alone is fully explained by the fit's called strikes / two-strike rates), Cole +0.3, Sasaki −1.1 (z −1.0, two seasons; his 2026 halves
  split 32 / 26 on whiffs — noise), Misiorowski +0.1, Warren −0.7. Shrunk talent (gap × 0.76 / (0.76 + SE²)): Brown +1.8, Skenes +1.6, Peralta
  −1.6, Phillips −1.2, Webb −1.1, Sasaki −0.4.
  **Foul% — the mechanism (Sean, 4 Oct 2026: "do not use career differences. There has to be something that can explain this kind of like
  how with bb% there were more specific things that explained bb% compared to just strike %")**: scratch `mech.js` / `mech2.js` correlated
  the fit's leftover K% with everything the build carries that wasn't in it (per-pitch foul, in-play and called-strike rates from the day
  rows, two-strike pitch share, pitches / PA, HBP, fastball / breaking / offspeed share, best-pitch whiff and its gap over his average,
  fastball whiff, pitch-mix entropy, pitch count): only **foul rate** (+.43) and its mirror the in-play rate (−.42) move it; called strikes
  −.01, the arsenal shape under .14. Contact that goes foul keeps the strikeout alive, a ball in play ends the PA. With Foul% in the fit,
  held out season by season: rmse 1.42 → **0.63** (mean error 0.50; foul share of contact 0.61, two-strike share alone 1.02), and the named
  gaps vanish — Skenes 2026 +3.1 → +0.9 (foul 21.0% vs league 18.3), Webb 2025 −3.7 → +0.3 (17.6), Phillips 2025 −4.2 → +0.2 (13.7), Wandy
  Peralta 2025 −3.5 → −0.6, Valdez / Sánchez to ~0; Mason Miller stays +3 (hitters can't foul off 103). Foul% repeats year to year at r .56
  (Strike% .59, in-play rate .75) and runs with Swing% (.75), Zone% (.48), fastball share (.27), breaking share (−.22). **Shipped**: the build's
  `pitcher_metrics` flags `foul = strike & ~whiff & ~bip & ~cs` → `Foul_pct` → `m.foul`; `data.js` and `hist/mlb-2020…2025.js` patched
  from their day rows (scratch `patchfoul.js`: strk − cs − whf − bip over pit); `V()` re-derives it in a window / split; `lgRatesP` carries
  it; `XKM` leads with the two Foul% tiers (full, no-stuff) and keeps the three without it for older files; **Foul%** is a `SIDE_P` metric
  (Leaderboard column, Stats ▸ Discipline, glossary), not on the card. 2026 cards: Skenes K% 28.1 / xK% 27.2, Webb 25.7 / 26.3, Phillips
  18.8 / 19.3, Sasaki 23.6 / 24.6, Wheeler 29.9 / 29.7. The career-gap significance numbers above are of the pre-Foul% fit and are history.
  **Strikes section, no xSkills, Mix xwOBA (Sean, 4 Oct 2026: "a player card section that shows called strikes, whiffs, and then foul strikes
  ... the way that that k% model does", "get rid of the xskills section and just put the three things under xskills under skills", "for xmix
  woba call it mix xwoba")**: `PITCHER_CARD` gains a **Strikes** group — `cstr` **Called Strike%** (called strikes per pitch; the build's
  `CStr_pct` = CS / Pitches, `V()` from `t.cs / t.pit`, and `csw − swstr` on a file built before it), `swstr` SwStr%, `foul` Foul% — the
  three strikes that keep a plate appearance alive, as xK% reads them (`data.js` patched; Foul% left `SIDE_P` for the card). `PCT_COLS_P`:
  left = **Skills** (Whiff%, Strike%, Mix wOBA, xK%, xBB%, Mix xwOBA) · Swing & Miss (11 rows), right = Zone & Chase · Results ·
  Batted Ball · Stuff (12). **Then no Strikes section** (Sean, the same hour: "dont add a new section just add the called strikes, whiffs,
  and foul strike thing to the swing and miss section and also add xk% to that too"): **Swing & Miss** is K% · xK% · Whiff% · Called Strike% ·
  SwStr% · Foul% (the three defs live in the build's Swing & miss group; `data.js` re-patched), 12 rows a column. **Then Skills is xK% ·
  xBB% · Mix xwOBA alone** (Sean, the same hour, from a screenshot: "get rid of the top 3") — Whiff%, Strike% and Mix wOBA still show in Swing &
  Miss, Zone & Chase and Batted Ball; 9 rows left, 12 right. **Then Mix wOBA, not Mix xwOBA** (Sean, a minute later: "keep it to xK%, xBB%, and mix woba"):
  Skills = xK% · xBB% · Mix wOBA; Mix xwOBA stays a column and the xRating's third input.
* **Rating on the expected rates, xRating on the stuff (Sean, 4 Oct 2026: "make rating xK%, xBB%, and mix woba", "xrating xK% but if possible
  using their stuff expected whiff rates and stuff expected foul rates ... use xBB% as standard and the use mix xwoba based on their stuff")**:
  `PITCHER_SCORE_WEIGHTS` / `meta.pitcherWeights` = **xK% 55, xBB% 35, Mix wOBA 10** (`data.js` + `scoreNote.P` patched; the Whiff% 55 /
  Strike% 30 / Mix wOBA 15 Rating lasted the day). xK% isn't on `m`, so `pool()` ranks it before the score (`pjs0` / `srs0`, re-used by the PK
  block) and `placeIn` places it first (`xk0`). **Stuff xK%** (`xks`, `xKStuff(m, xw, xws, xf)`): the same K% fit with the whiff side
  expected — the Pitching+ model's xWhiff for Whiff%, swings × xWhiff for SwStr%, called strikes + that for CSW%, two-strike whiffs scaled, and
  Foul% = the contact left (swings × (1 − xWhiff)) × the stuff model's foul chance on contact (`foulChance(p)`: `_stf / _stn` day sums in a
  window — `V()` now carries `_stf` — else the arsenal's `xfoul` by pitches); the expected whiff and foul levels are centred on the league's
  actual ones first (`lgXw()` now also carries `xfp`, the league's expected fouls per pitch) since the fixed models read 2026 ~2 points hot.
  Scratch `xks.js`, 300+ BF 2020-26: same-season r .87 with K% (xK% .99, Whiff% .87), next season's K% rmse 3.39 vs his own 3.55 and xK%'s
  3.55, and K% − Stuff xK% predicts next year's K% change at r −.36 (K% − xK%: −.07) — the forward read. **xRating = Stuff xK% 55, xBB% 35,
  Mix xwOBA 10** (`XRW`); the `.xrating` line, glossary (`xks`, `xrat`), `renderAsStarter` (Stuff xK% on the translated inputs), `NEXT_KEYS`,
  `SIDE_P` / `LB_EXTRA_P` column "Stuff xK%", the sort-key path. Note `patchfoul.js` re-serialised `data.js`, so its numbers are plain JSON
  (55, not 55.0) — match loosely when patching. **The centring came out an hour later** (Sean, on Skenes's card: "the model says his expected
  whiff% is 29.1% not 26.1%"): `xKStuff` takes the expected whiff and foul rates as the site shows them, so on a season the fixed models read
  hot every Stuff xK% sits ~2 points above K% (2026); the xRating is percentiles and is unchanged by it. `lgXw().xfp` is unused now.

* **Expected fouls with location (Sean, 4 Oct 2026: "factor in the sequencing location and count for expected foul balls to see if that improves
  it accuracy wise", then "ok do it")**: a ninth model in the fixed file, **`foul_loc`** = P(foul | contact) from the pitch's traits plus where it
  crossed (`lcols`, the location whiff model's inputs), trained in `train_stuff_models` beside the stuff-only foul model (which Stuff+ /
  Batted-ball+ keep). Backtest (scratch `foulseq.py`, models on 2020-24, 300+ BF pitchers, foul per contact): stuff only r .754 / .692 (2025 /
  2026), + location .787 / .740, + count .779 / .727, + count + the pitch before (type, velo change, spot moved, what it did, pitch number)
  .782 / .729, sequencing alone .755 / .709; next season (2025 → 26) .667 → .689 (his own rate .704); the residual repeats at r .33 instead of
  .39. **Count and sequencing add nothing on top of location and aren't shipped.** Skenes 2026: actual 56.9 (95th), stuff 52.4 (75th), with
  location 54.1 (86th) — about 40% of his gap; Wheeler matches percentile for percentile either way; Mason Miller 2026 (57.2 actual vs 54
  expected under every version) is what no pitch-level model gets. The chance is P(foul | contact) *at that spot*, so like the location whiff
  chance it's carried over the pitches actually contacted with the stuff-only chance on the same pitches: `st_nf / st_fl / st_fs`, day fields
  **`stnf stfl stfs`** (appended), arsenal-day `nf fl fs` (appended), `ctx.arsenal` **`xfoull`** (null under 5 contacted), `consts.stuff`
  `lgFL / lgFS`. `foulChance(p)` in `app.js` reads `_stfl / _stnf` (V() carries them) else the arsenal's `xfoull` weighted by each pitch's
  contact (`sw × (1 − whf)`), and falls back to the stuff-only `_stf / _stn` / `xfoul` on a file built before it — so **Pitching+ xK%** (the
  column and card label for `xks` since the same day; the key is unchanged) and the xRating move only once the models are retrained (Actions →
  Train Stuff+ models, dispatched 4 Oct 2026 with the rescore) and every season rescored. Until then the live numbers are the stuff-only ones.
* **The card, 4 Oct 2026 (Sean: "keep the skills section, for swing and miss just show k% and xk%, for zone and chase just show bb% and xbb% and
  call it walk avoidance, keep batted ball, no need to show results, (and also i dont care about saves showing on the header show k-bb% there),
  under stuff show instead the pitching+ xk%, show their regular xbb%, and show their pitching+ mix xwoba, and you can keep fastball velocity and
  also show their pitching+ as well")**: `PCT_COLS_P` left = Skills (xK% · xBB% · Mix wOBA) · Swing & Miss (K% · xK%) · **Walk Avoidance** (BB% ·
  xBB%); right = Batted Ball (GB% · Popup% · Mix wOBA) · **Stuff** (Pitching+ xK% · xBB% · **Pitching+ Mix xwOBA** · Fastball Velo · Pitching+) —
  the xRating's three inputs with his velo and grade, the stuff-side read of Skills. Results, Whiff%, Called Strike% / SwStr% / Foul%, Strike%,
  the count-state strike rates and Extension are off the card (still columns). The band's season line is nERA · ERA · K% · BB% · **K-BB%** (SV
  gone), in a window too (`seasonLine`). `OUTCOME_LABEL_P` labels `xks` "Pitching+ xK%" and `nmix` "Pitching+ Mix xwOBA" on the card (the
  column says Mix xwOBA).
* **x(K-BB)% (Sean, 4 Oct 2026: "under skills can you add in x(K-BB)% above mix woba, and also add x(K-BB)% to the leaderboards")**: `xkbb` =
  xK% − xBB% (both fits on his process), computed where xK% is (the pool's `PK` block, `statsFor`), in `NEXT_KEYS` (so the sort-key path and
  the Stats panel's Expected group carry it), a `SIDE_P` def (higher is better), labels / `SHORT` / glossary; Skills = xK% · xBB% · **x(K-BB)%** ·
  Mix wOBA; the Standard and Advanced pitcher column sets carry it after K-BB% / nERA, and `state.lb.xkbbAdd` slots it after K-BB% in a saved
  pitcher list once (so a saved Standard list stays Standard).
* **Rating = x(K-BB)% 80 / Mix wOBA 20 (Sean, 4 Oct 2026: "how does a weighting of x(k-bb)% and mix woba trend with ... points per start or ip",
  then "switch it to this instead and make it the most optimal weighting of the two")**: scratch `kbbrate.py` — every 100+ BF pitcher-season
  2020-26, ESPN standard points, percentiles within season × role, starters 15+ GS by points per start and per inning, relievers 40+ IP by
  points per inning, same season and next (368 / 460 pairs). The 55 / 35 / 10 Rating: SP pts/start r .791 / .563, RP pts/IP .664 / .468;
  x(K-BB)% 80 / Mix 20: .796 / .578 and .689 / .483 (SP pts/IP .817 / .568 → .830 / .589) — ahead in every cut, and 80 / 20 is the best split
  of the two on the mean of all six (85 / 15 a hair behind, 70 / 30 and 90 / 10 both worse). Why: x(K-BB)% weights xK% and xBB% by their own
  spreads (~75 / 25), and the free xK% / xBB% / Mix grid wanted 70-80 / 10-15 / 10-15 — xBB% alone is only r .46 / .25 with points. The gains
  are second-decimal; relievers' last-year points still beat any process rating at next year's (.64, saves and holds are role).
  `PITCHER_SCORE_WEIGHTS` / `meta.pitcherWeights` = `{xkbb: 80, mixw: 20}` (`data.js` + `scoreNote.P` patched); `pool()` ranks x(K-BB)% before
  the score (`xk0s` → `pct.xkbb`) and `placeIn` does too (`xkbb0`). **The xRating keeps the Rating's shape**: `XRW = {xkbbs: 80, nmix: 20}` with
  **`xkbbs` = Pitching+ x(K-BB)%** (Pitching+ xK% − xBB%; PK block, `statsFor`, `NEXT_KEYS`, `SIDE_P` column, glossary; `renderAsStarter`
  places it in the SP pool from the translated xK% and xBB%), so the Rating · xRating line compares like with like. Skenes 2026: Rating 86 ·
  xRating 69 (was 83 · 67); Wheeler 92 · 92; Misiorowski 96 · 91.
* **Results section (Sean, 4 Oct 2026: "add results section that goes up top that has the x(K-bb)% mix woba, and then his rating", then minutes
  later "get rid of results and in skills show just x(k-bb)%, mix woba and rating")**: then "for skills could you instead do xk%, xbb%, and x(k-bb)%"): the
  pitcher card opens on **Skills** — xK% · xBB% · x(K-BB)% (`PCT_COLS_P`; left = Skills · Swing & Miss · Walk Avoidance, right = Batted Ball ·
  Stuff, 7 / 7 rows). The Rating row (`RATING_M`, key `rating`) stayed wired but is off the card. **Stuff is Pitching+ xK% · xBB% · Pitching+
  Mix xwOBA** (Sean, the same night: "under stuff get rid of fastball velo and pitching+ and add in xRating", then "get rid of x(K-BB)% in skills,
  get rid of xrating in stuff, and add a rating section at the end with rating and xrating"): **Skills = xK% · xBB%**, and a **Rating** section
  closes the right column — Rating · xRating, both bubbles the number itself (`rating` via `RATING_M`; `xrat` gets `int: true` on the card).
  **Then (Sean, minutes later: "under skills add in mix woba", "move stuff to below skills and call it Expected Skills", "ok in skills only show
  x(K-BB)% and mix woba, and in xSkills only show the x(K-BB)% and mix xwoba for that too. And maybe in the pitching+ tab show the breakdown of
  the xK% and then obviously include the xBB% there too")**: left = **Skills** (x(K-BB)% · Mix wOBA — the Rating's inputs) · **xSkills**
  (Pitching+ x(K-BB)% · Mix xwOBA — the xRating's, labelled "x(K-BB)%" / "Mix xwOBA" on the card via `OUTCOME_LABEL_P`) · Swing & Miss (K% ·
  xK%); right = Walk Avoidance (BB% · xBB%) · Batted Ball · Rating (Rating · xRating). 6 / 7 rows. The **xK% breakdown** (`renderXkBreakdown`,
  `.xkbd`, on the Pitching+ tab under the Rating · xRating line): K% · xK% · Pitching+ xK% and xBB% in a line, then a table of the strike rates
  the K% fit reads — Whiff%, SwStr%, CSW%, 2-strike Whiff%, Foul% — actual beside what the stuff and spots say (the same substitutions as
  `xKStuff`), with the gap; xBB% is one number because the walk formula has no stuff side. The Rating row is special-cased in `renderPctPanel` (`RATING_M`, key `rating`, not a column): its value
  is `st.score` and, since the Rating is already a percentile blend, the bubble is the number itself (the tap note's league middle is 50);
  `OUTCOME_LABEL_P` / glossary carry `rating`.
* **Expected fouls with the batter's swing (Sean, 4 Oct 2026: "i just really want his and other players foul ball data to be accurate because it
  clearly is missing something since he clearly gets a lot of foul balls", then "ok implement this new foul ball model")**: Skenes's Pitching+ xK%
  sat 2-4 points under his xK% every year and the whole gap was fouls (actual foul per contact 59.7 / 55.1 / 57.3 against the stuff model's
  ~52-53; the whiff substitution nets to zero). A tenth model in the fixed file, **`foul_sw`** = P(foul | contact) from the pitch's traits, its
  spot and the **batter's swing** on it — `STUFF_SWING`: bat speed, swing length, attack angle / direction, swing-path tilt and the intercept
  point (bat tracking, 2024 on; `COLS` / `STUFF_TRAIN` carry them, `swing_features`), trained on the contact that has bat tracking (`fwcols` =
  the location model's inputs + the seven). Backtest (scratch `fetch2.py` re-reads 2024-26 from pybaseball's cache with the columns,
  `foulsw.py` scores each season with models trained on the other two; 300+ BF, foul per contact): location .741 / .773 / .734 (2026 / 2025
  / 2024) → **.766 / .787 / .762**, swing alone .737 / .753 / .726, and the spread of expected rates widens toward the real one (sd 2.6-2.8 →
  2.9-3.1 against 3.5). Skenes: 2024 59.3 actual, 52.8 → 56.0; 2025 54.3, 53.8 → 54.3; 2026 56.9, 54.1 → 55.1. Sasaki 2025 44.8: 52.0 → 47.2;
  Mason Miller 2025 61.2: 57.2 → 60.5; Phillips 2025 39.9: 45.8 → 44.8. It credits a pitcher for the defensive swings his pitches draw, which
  is a step closer to results than the whiff model — by Sean's choice. Per pitch, `_grade_stuff` grades a contacted pitch with a tracked
  swing by this model and the rest by the location model, so seasons before 2024 read the location number: `st_fw` (over `st_nf`), day field
  **`stfw`** (appended), arsenal-day `fw`, `ctx.arsenal` **`xfoulw`**, `consts.stuff` `lgFW`. `foulChance(p)` in `app.js` prefers `_stfw` /
  `xfoulw`, then the location pair, then stuff-only. Needs Train Stuff+ models + a rescore (queued behind the location one, 4 Oct 2026).
  Estimate before it lands (scratch, the backtest models on the 2026 SP pool): Skenes Pitching+ xK% 24.8 → ~26.5, xRating 69 → ~74.
 `nmix`'s label is **Mix xwOBA** everywhere (lower is better, as before). 2026 Skenes: Called 13.5 (6th pct),
  SwStr 14.4 (87th), Foul 21.0 (91st).

* **xK% and xBB% tabs (Sean, 4 Oct 2026: "a tab that shows the same expected strikeout percentile bars that we had before when we showed
  everything with like the formulas. and then also have that tab show the like pitching+ expected k stuff too and make that percentile bars as
  well", "a tab for expected bb% as well that has all those same percentile bars")**: `BTABS_P` is Pitching+ · **xK%** · **xBB%** · nERA. Both
  draw the card's percentile bars (`pctColumns` — the section drawing factored out of `renderPctPanel`, which keeps the ResizeObserver reset and
  the Similar row; `renderPctTab` wraps it with a note, `.pcttab`). **xK%** (`XK_COLS_P`): Strikeouts (K% · xK% · Pitching+ xK%), Strikes — actual
  (Whiff%, Called Strike%, SwStr%, CSW%, 2-strike Whiff%, Foul%), Strikes — Pitching+ expected (xWhiff%, **xSwStr% · xCSW% · x2-strike Whiff% ·
  xFoul%** — new pool stats `nswstr / ncsw / ns2whf / nfoul` from `xkParts`, the one place the Pitching+ xK% substitutions live now; `xKStuff`
  and `renderXkBreakdown` read it too; in `NEXT_KEYS`, the PK block, `statsFor`, `SIDE_P`, `SHORT`, the glossary), then Plate (Strike%, Swing%,
  Zone%, Chase%, Z-Contact%), Counts (1st-pitch / 3-ball Strike%, 2-strike Swing% / Zone% — `s2whf / s2sw / s2zone` got `SIDE_P` defs so the pool
  ranks them) and Stuff (velo, extension, Pitching+, Location+). **xBB%** (`XBB_COLS_P`): Walks (BB% · xBB% · uBB%), The formula (Strike%,
  1st-pitch, 3-ball), Zone & Chase, Whiffs. The sort-key path reads any `NEXT_KEYS` member off the pool's stats now.

* **Expected Called Strike% (Sean, 4 Oct 2026: "is the expected called strikes not a stable thing in the stuff/pitching model", then "ok we can add
  it to everything, and thus itll be added to the xk% calculation from pitching+")**: `ncstr` = the command models' called-strike chance per pitch
  (P(take) × P(called | taken) from the pitch's traits, spot and count — the build's `xstrk − xswing` for a season, the day rows' `stck − stcs`
  over `stcn` in a window via `m.xcraw`), **centred on the league's actual called-strike rate** (`xCalled(m)`; `lgRatesP` carries `cstr` and the
  raw `xcstr`), set on `V(p).m` beside `xbbf`. Why it's worth having (300+ BF pitchers 2023-26): same-season r with actual .68-.73, year to year
  .72-.74 against actual's .58-.65, forecasts next year's actual at .43-.55; the residual (framing, umpires, sequencing) repeats at .37-.53. The
  fixed models read 2025-26 ~0.5-0.8 points hot, which is what made xStrike% look wrong beside Strike% on 3 Oct — the centring takes that out.
  **It is inside Pitching+ xK%**: `xkParts` uses it for CSW% (expected called + expected swinging strikes) in place of his actual called-strike
  rate, so `xks` → `xkbbs` → the xRating move with it (Skenes 2026 Pitching+ xK% 26.7 with the location foul model's rescore in). A `SIDE_P` def
  (percentiles from the pool like any `m` stat, a Leaderboard column), a bar on the xK% tab after xWhiff%, a Called Strike% row in the Pitching+
  tab's breakdown, labels / `SHORT` / glossary. Files without the command sums (built before 3 Oct 2026) fall back to his actual rate. The
  expected swing rate stays unused for SwStr% (tested 3 Oct 2026: expected swing × expected whiff was worse everywhere).

* **The card regrouped, Raw / Stuff, Filters as a window (Sean, 4 Oct 2026, from Skubal's card: "a top one with skills that shows xk% and xbb%
  ... swing and miss ... walk avoidance ... batted ball ... a rating one with the rating, x(k-bb)%, and mix woba ... a switch for either raw or
  stuff and then the stuff one shows all the same stuff but based on the stuff models"; approved from a mockup, then "keep the stuff models
  expected stuff to just x...", and the Filters box "a pop up window that just has a clear button ... hit x in the right or click outside of it
  to exit ... doesn't ... shift down the player card")**: `PCT_COLS_P` (Raw) = Skills (xK% · xBB%) · Swing & Miss (K% · xK%) · Walk Avoidance
  (BB% · xBB%) | Batted Ball (GB% · Popup% · Mix wOBA) · Rating (Rating · x(K-BB)% · Mix wOBA); `PCT_COLS_PS` (Stuff) = the same sections off
  the Pitching+ models — Pitching+ xK%, xBB%, xGB% / xPU% / Mix xwOBA, xRating / Pitching+ x(K-BB)% / Mix xwOBA — labelled plain xK% / x(K-BB)%
  (`STUFF_LABELS`). `state.cardSide` (per device, `cardSide` in prefs), `sideSwitch()`: beside Filters on both — a desktop's horizontal, a
  phone's **vertical** (`.phside.vert`, Raw over Stuff; Sean, the same hour: "vertical so raw is on top and stuff is below and that way it can
  just exist next to it"), **to the left of Filters, each button the size of the Filters button** (Sean, minutes later, then 5 Oct 2026: "each of raw and stuff to be as
  big, so technically it should be twice as tall"; `playerHead` copies the Filters segment's width and the Filters button's height onto each
  button in a rAF, so real fonts match too; the row bottom-aligns beside the taller switch, so Filters is level with Stuff and Raw sits above (Sean, 5 Oct 2026) — the mobile `.phside.vert` rules at the end of
  `styles.css`). **Filters is a window** (`.phmodal` transparent backdrop + `.phwin.pop`, appended to `document.body` by `playerHead`,
  removed at the top of every `render`) **in the Leaderboard dropdown's dress** (Sean: "the same format as the filters button is on like the
  leaderboards"): hung under the Filters button (`place`, like `placePop` — a phone's spans the screen 8px in, re-placed on resize via
  `ov._place`), the small `.pop-close` × top right, the same `.phgrid` in a `.pop-body` (date inputs get a hair border so an empty iOS one shows),
  the split warning / days note, and a `.popfoot` with one "Clear" link (full season, every split); a tap anywhere else or Escape closes it (the
  document handlers test `.phmodal` / `.phwin`, on a phone too); nothing is put in the plate, so the card never shifts — `.phfilt.phpop` and
  its CSS are unused. xSkills is gone as a section (Stuff mode's
  Rating is it). **The xK% tab pairs the rates side by side** (Sean, same hour: "every stat that is being compared next to each other ... horizontally"):
  left column **Actual** (K%, xK%, Whiff%, Called Strike%, SwStr%, CSW%, 2-strike Whiff%, Foul%), right column **Pitching+ expected** (K%, Pitching+
  xK%, xWhiff%, xCalled Strike%, …) row for row — K% heads both so they align, and `pctColumns(…, { scaleAll: true })` puts the Poor / Average /
  Great scale on both charts (`pctChart`'s third argument) since the scale row is what had offset them; Plate under the left, Counts and Stuff
  under the right. A phone stacks the two.
* **No 2-strike Whiff% in xK% (Sean, 5 Oct 2026: "Cade Cavalli is a case where last year his whiffs were high but his xk% was low simply
  because his 2 strike whiff was low but then this year that flipped because his skill of getting whiffs translated")**: `XKM`'s five tiers are
  refit without `s2whf` (scratch `xkrefit.js`, same recipe — every 100+ BF pitcher-season 2020-26 centred on its season's league, ridge λ 3,
  pooled); 2-strike Swing% and Zone% stay. A whiff with two strikes is the strikeout itself, so it was a result in the fit and a season's run
  of them read as skill. Held out season by season: same-season rmse 0.63 → 1.04, next season's K% 3.57 → 3.49. Cavalli 2025 K% − xK% +0.1 →
  −1.6 (2026 K% 28.3, xK% 27.7), Wheeler 2025 0.0 → +1.9, Jacob Webb 2026 −0.7 → −1.9, Skenes 2026 xK% 27.0 / Pitching+ xK% 27.3. Pitching+
  xK% moves with it (`xkParts` still computes the scaled two-strike rate, unused by the fit); the xK% tab's pairs and the Pitching+ tab's
  breakdown no longer show 2-strike Whiff% (`s2whf` / `ns2whf` stay pool stats and columns). The Rating and xRating follow.
* **xK% off the card, Whiff% in its place (Sean, 5 Oct 2026: "completely eliminate the xK% and just translate it to whiff% and so the stuff
  xK% just becomes stuff xWhiff% or I guess the pitching+ one", "in swing and miss k%, whiff%, called strike%, and foul%", "in the walk
  avoidance show bb% xbb% and then show the inputs to xbb% below xbb%", then "not show called strikes. So just whiff% and fouls")**:
  `PCT_COLS_P` (Raw) = Skills (Whiff% · xBB%) · Swing & Miss (K% · Whiff% · Foul%) · Batted Ball | Walk Avoidance (BB% · xBB% · Strike% ·
  1st-pitch Strike% · 3-ball Strike%) · Rating (Rating · x(K-BB)% · Mix wOBA); `PCT_COLS_PS` (Stuff) the same with the Pitching+ model's
  xWhiff% (`nwhf`) and xFoul% (`nfoul`), labelled plain "xWhiff%" / "xFoul%" (`STUFF_LABELS`). Walk Avoidance moved to the right column so
  the columns stay level (8 / 8). The card tab `xk` is titled **Whiff%** and its pairs drop the K% fits (Actual: K%, Whiff%, Called Strike%,
  SwStr%, CSW%, Foul% against the Pitching+ expected ones); the Pitching+ tab's breakdown is headed "Strikes" (K% · Whiff% vs xWhiff% · xBB%).
  xK% / Pitching+ xK% are still computed — the Rating runs on x(K-BB)% 80 / Mix wOBA 20 and the xRating on Pitching+ x(K-BB)% as before,
  both Rating sections still show x(K-BB)% — and stay Leaderboard columns. If Sean wants the Rating itself rebuilt on Whiff%, that is a
  separate change.
* **xK% back, and xK% − Whiff% (Sean, 5 Oct 2026, an hour later: "go back to showing the xK% on the skills area and also add it to swing and
  miss too ... K%, xK%, and then add in whiff too, and add in xK%- whiff% as a stat too. I'll use that to identify guys that maybe could k more
  next year. And then go back to the xk% tab that has all of the k% inputs")**: `PCT_COLS_P` = Skills (xK% · xBB%) · **Swing & Miss (K% · xK% ·
  Whiff% · xK% − Whiff%)** · Batted Ball | Walk Avoidance · Rating; `PCT_COLS_PS` the same with Pitching+ xK%, xWhiff% and Pitching+ xK% −
  xWhiff%. **`xkw`** = xK% − Whiff% and **`xkws`** = Pitching+ xK% − xWhiff% (the pool's PK block, `statsFor`, `NEXT_KEYS`, `SIDE_P` defs with
  `sign: true`, `SHORT` / `OUTCOME_LABEL_P` / `STUFF_LABELS` / glossary; higher = converts beyond his whiffs). The xK% tab is back as it was
  (K% fits in both columns) and the Pitching+ breakdown is headed "xK% breakdown" again. Why the gap (scratch `conv.js`, K% beyond the K% his
  Whiff% alone implies, 2020-26): year to year r .47 / .53 / .57 at 200 / 300 / 500+ BF, about half of it carries (next K% = 0.75 × Whiff% +
  0.6 × gap); talent sd 1.65 K% points against noise sd 2.3 at 300 BF, so one 300-BF season is a third talent; Foul% is the piece that explains
  it best (r .47) and persists best, called strikes and Strike% next, two-strike whiffs no better forward than anything. Career gaps: Pivetta
  +4.1, Sale +4.0, Joe Ryan +3.8, Cole +3.8, Wheeler +3.6 every year; Tyler Anderson −4.2, Montgomery −3.4, Corbin / Gibson −2.5. For finding
  breakouts, a whiff-based gap beats xK% − K% (r with next year's K% change .30 vs .20; 39-46% of the 4+ point jumpers flagged vs 23%).
  Cavalli 2025: Whiff% 27.9, xK% 19.9, gap −8.
* **Raw / Stuff as one dropdown, the two-way switch in Filters, minors Walk Avoidance (Sean, 5 Oct 2026: "put the hitting and pitching button
  in the filters box so that you can eliminate that weird empty space gap ... make it one singular button ... the same style as like the mlb/aaa/AA
  button thing is and also how the year is ... add the walk avoidance percentile bars for the minor leagues too")**: Raw / Stuff was a
  `titleSelect` ("Raw ▾", the season picker's dress) for an hour, then **a button in the Filters button's own dress, right beside it**
  (Sean: "make it look exactly like the filters button"): `.segbtn.small.phfilt.phsidebtn` in a `.seg.phfiltseg.phsideseg`, appended to
  `.phtog` after Filters, the pick list hung under it by `ddList` — to the right of Filters on both layouts — `sideSwitch()` is unused; the
  vertical two-button switch had made the phone's bio row twice as tall and left a blank over the bio. A two-way player's Hitting / Pitching
  `.seg` is taken off the plate in `playerHead` and put at the top of the Filters window (`.phtwo`, captioned). **Minors**: Triple-A already
  showed Walk Avoidance in full; Double-A and below read no 1st-pitch / 3-ball strike rates (so no xBB%) because `load_feed`'s per-game cache
  (`.cache/milb/feeds/<pk>.csv.gz`) was written before the count was kept (3 Oct 2026) and was reused as long as it had a zone — it now refetches
  a game whose file has no `balls` column. A rescore of `aa-2026 ap-2026 a-2026` was dispatched after the merge (every game of those levels is
  fetched again, so it takes a while); older feed-level seasons pick it up when rescored.
* **2-strike Whiff% back in xK%, and the gap is Whiff% − xK% (Sean, 5 Oct 2026: "do the formula that uses two strike whiff for xk%. And make
  the formula actually whiff% - xK% instead of the other way around")**: `XKM` is the morning's fit again (the five tiers with `s2whf`, held-out
  same-season rmse 0.63), the xK% tab's pairs and the Pitching+ breakdown show 2-strike Whiff% / x2-strike Whiff% again, and `xkw` = **Whiff%
  − xK%** (`xkws` = xWhiff% − Pitching+ xK%), labels, glossary and `SHORT` flipped with it; both are in `LB_EXTRA_P` (the Stats panel offered them but `lbOrder` draws only the extras it names, so the ticked column never showed — Sean, 5 Oct 2026) — high on a high Whiff% is the breakout shape
  (Cavalli 2025: +9.7; his 2026 card reads −0.1 on the Raw side, +3.7 on the Stuff side). The refit without it (`xkrefit.js`) is history; the
  glossary says xK% is the same-season read and Whiff% − xK% the forward one.

* **No xK% on the card; Whiff% with a fold-out, and Control (Sean, 5 Oct 2026: "no xK% at all. Let's just use whiff rate ... show K%, then whiff
  rate. Then below Whiff rate have a drop down with overall whiff rate, 2 strike whiff rate, foul%, and called strike percentage ... in skills
  show whiff rate and ... an average of their strike percentile and their 3 ball strike percentile ... walk avoidance ... bb%, strike%, and 3 ball
  strike %")**: `PCT_COLS_P` = Skills (Whiff% · **Control**) · Swing & Miss (K% · Whiff% ▸ 2-strike Whiff%, Foul%, Called Strike%) · Batted Ball |
  Walk Avoidance (BB% · Strike% · 3-ball Strike%) · Rating; `PCT_COLS_PS` the same on the Pitching+ expected rates (xWhiff% ▸ x2-strike Whiff%,
  xFoul%, xCalled Strike%). **Control** (`ctrl`, `CTRL_M`) = the mean of his Strike% and 3-ball Strike% percentiles, a 0-100 number whose
  bubble is itself like the Rating's — on the pool's stats (`ctrlOf` in `pool()`) and `placeIn`'s return; a card row only, not a column.
  **Fold-outs in the Savant bars**: a `PCT_COLS_*` entry may be `{ k, sub: [...] }` — `rowsOf` in `pctColumns` draws the parent with ▸ / ▾
  before its name (`r.fold`, `state.open["card:<k>"]`) and, open, its sub rows after it (`r.sub`, `.svsub` lighter); in `pctSvg` tapping the
  name toggles, the bar still opens the note; `specKeys` flattens a spec for Compare and the column picker. xK% / Whiff% − xK% stay columns and
  (PR #334). **Then** (Sean, minutes later: "no need to show called strikes actually. And we can get rid of the xk% and xbb% tabs"): the fold-out is
  2-strike Whiff% · Foul% (xFoul% on the Stuff side) and `BTABS_P` is Pitching+ · nERA — `renderPctTab`, `XK_COLS_P` / `XBB_COLS_P` and the
  `pick === "xk" / "xbb"` branches stay in `app.js`, unreachable; a saved `pbtab` of xk / xbb falls back to Stats.
* **The helmet ground and the Raya dress — built and taken back the same day (5 Oct 2026)**: the Ohio State helmet ground (a silver page
  ground with buckeye-leaf stickers drawn by a `buildHelmet()`, then the real white round stickers, then no stickers; Appearance ▸ Background)
  and the Raya dress from the Raya Dress Mock page (no frames or fills, weight-300 type, tracked uppercase labels, one accent, the sorted
  column coloured as ink — PRs #337-#341) are **gone**: Sean, after an iPhone recording of the Leaderboard dragging, "go back to the previous
  layout and theme and format". `styles.css`, `themes.js` and the look of `app.js` are the fold-out state of PR #336 again (the no-bold 400
  rule, the navy table headers, the frames, the pale ground). Two things found along the way stay fixed: never `position: relative` body's
  children wholesale (the helmet block did, which unpinned the sticky header and dropped every fixed dropdown into the page flow), and a
  sticky name cell inherits the row's background, so a selected row's must be opaque. Don't bring the stickers, the swirl or the dress back
  unasked.
  **The real slowness was JavaScript** (Sean's iPhone recording: the pitchers' Leaderboard drew, froze ~2.5 s and drew again) — kept:
  `ensureScript`'s onload emptied the value and pool caches for *every* lazy file, so the search index arriving a few seconds after the
  Leaderboard threw the pool away and recomputed it (~1.2 s on a desktop, 3-4 s on a phone). It now keeps the caches for files that carry
  no values (`hist/index.js`, `career`, `similar`, `minors`, `trends`, `adp-` / `proj-`, `fantasy-lines`); day rows, seasons, levels,
  arsenal and fantasy files still clear them. `fitNameCol` measured every row's team line with a computed style + `offsetWidth` (a forced
  layout per row) — it measures off the canvas now, and `textWidth` sets the canvas font only when it changes; `xKModel` merges the league
  rates once per view (`xKLeague`) instead of per pitcher. Profile (scratch `prof.js`, CDP sampling): the Leaderboard render 1.74 s → 1.20 s
  on a desktop, once instead of twice; what's left is `pool()` itself (~0.7 s: `placeIn` for every listed pitcher under the reference
  minimum, the PK block's fits — the xK% / expected-rate work of 4 Oct), the next thing to cut if a phone still drags.
  **And the day file** (Sean, the same hour: "it is still dragging, why is that happening now if it didn't happen this morning"): `days.js`
  is 24 MB since the 4 Oct rescore (the location / swing foul sums and command sums on every day row; 14 MB before), Home's Trending card
  runs it on every fresh load, parsing it blocks a phone's main thread for seconds, and its arrival emptied every value and pool cache — so a
  list opened in that window drew, froze while the file parsed and the pool recomputed, and drew again. Every publish today also reloaded his
  phone through `build.json`, so he hit that cold path over and over where the morning's page had been warm. Now: `ensureDays`' onload drops
  only the **provisional** caches — values, pools and ranks computed under a window / split / combined span (`provisional.val / pool / rank`,
  marked in `V()`, `pool()` and the rank cache; the pool and rank keys carry `daysReady()` only when `needsRows()`), a full-season value or
  pool being the same with or without the day rows — and Home asks for the file 1.2 s after it paints, on idle, and only while still on Home.
  Trimming `days.js` itself (the inert command sums `stcn…stcw` are a third of each pitcher row) is the next lever.

* **Reset to yesterday 11am (Sean, 5 Oct 2026: first "factory reset everything to how it was at 7:10am this morning" — done for ten
  minutes as main at b435851 — then "scratch that, can you bring it back to yesterday at 11am")**: `app.js`, `styles.css`, `themes.js`
  and `defaults.js` are byte-for-byte main at 20be21a (the 4 Oct 10:34 data build; the last front-end merge before 11am EDT was PR #291 at
  7:16): the card of that morning — Swing & Miss / Zone & Chase / Batted Ball / Stuff, tabs Season Stats · Pitching+ · nERA · Fantasy ·
  Compare, the band's SV — and the **Rating is Whiff% 55 / Strike% 30 / Mix wOBA 15 again**: `data.js`'s `pitcherWeights` / `scoreNote.P`
  patched back (the old app.js can't rank `xkbb`, so the x(K-BB)% 80 / Mix wOBA 20 weights would have broken the score) and
  `PITCHER_SCORE_WEIGHTS` in `tools/build_data.py` set to match so the morning build keeps it. Everything else of 4-5 Oct in this file after
  PR #291 (xK% on the card, x(K-BB)%, Stuff xK%, the Raw / Stuff switch, the Filters window, fold-outs, Control, the xK% / xBB% tabs, the
  helmet, the dress, the speed fixes) is **history on the site** — still in git, and the build-side additions (foul models, day fields,
  the extra card-group defs in `PITCHER_CARD`) stay since the old app.js ignores fields it doesn't name. Re-apply any of it only when asked.

* **The lag, found and fixed on the 11am-yesterday front end (Sean, 5 Oct 2026: "It's still super laggy can you fix that, what caused that?")**:
  with the front end put back to Saturday 11am and still dragging, the cause had to be in the data and the page's own habits, and a
  4×-throttled headless profile (scratch `tl.js` / `prof12.js` / `profhome.js`) showed exactly where: (1) `ensureScript` emptied every value /
  pool / rank cache when **any** lazy file landed, so the search index arriving ~3 s after the pitchers' Leaderboard made the page recompute
  the whole pool and redraw — a 3.3 s freeze on a phone right after the 4 s first draw; (2) **Home parses `days.js`** (24 MB since the
  2-4 Oct rescores: 18 → 24 MB from the location / swing-foul / command sums — every float is already 2 dp, so the size is the field
  count, not precision) on every cold load for its Trending card, and the **Last game day** card then ran a full game log for every one of
  ~1,300 players to find one day — 5.4 s blocked; (3) in `pool()`, `impliedKBB` / `nextKBB` copied the whole metric object (`Object.assign`)
  for every rate fit, four times per pitcher, which was most of the pool's time; (4) `fitNameCol` forced a layout per row. And every publish
  reloads his phone through `build.json`, so each of the day's ~15 publishes put him on that cold path — the "it didn't lag this morning"
  was a warm page. Fixed in `app.js` (same patches as PRs #342 / #345, re-applied to this version, plus the home card): `ensureScript`
  keeps the caches for value-free files (`index`, `career`, `similar`, `minors`, `trends`, `adp-` / `proj-`, `fantasy-lines`);
  `days.js` arriving drops only the **provisional** caches (values / pools / ranks computed under a window or split before it was in —
  `provisional.val / pool / rank`, the pool and rank keys carry `daysReady()` only under `needsRows()`); Home asks for the file 1.2 s after
  it paints, on idle, only while still on Home; `gameLog(p, onlyDay)` / `hitGameLog(p, onlyDay)` and the last-game-day card first checks
  who has a row that day; `rateFit(m, lg, fits, L, role, ex)` reads the arsenal inputs beside `m` instead of copying it (`impliedKBB`,
  `nextKBB`, `uBBFrom` pass `ex`); `fitNameCol` measures the team line on the canvas and `textWidth` sets the font once. Headless at 4×
  CPU: Leaderboard first draw 4.1 → 3.6 s, the second freeze 3.3 → 0.3 s, Home's day-file freeze 5.4 → 1.7 s; desktop Leaderboard render
  1.44 → 0.84 s (pool 0.94 → 0.34 s). Every one of the 539 listed pitchers' rows (Rating, xRating, nERA, uK%, uBB%, xWhiff%, Mix …) is
  byte-identical before and after. What's left is the first draw itself (700 rows built and laid out, ~0.8 s desktop) and the 24 MB parse
  (~1 s on a phone, once per publish) — the next levers are drawing the rows in chunks and trimming the inert command sums (`stcn…stcw`,
  1.5 MB) and the rest of the day fields the site doesn't read.

* **A phone's Leaderboard pages again, and the pool places on demand (Sean, 5 Oct 2026: "So on mobile maybe we add back in the pages
  aspect?")**: `phonePages()` = `onePage()` on a phone — `pageWindow` pages at `state.pageSize || 25` there (a desktop still lists everyone),
  the page numbers sit on a line of their own under the filter row (`.pnavrow`, inserted after `#pagertop` by `renderPager`, removed on each
  redraw; CSS at the end of `styles.css`), the count reads "1–25 of 193", and Filters ▸ Order carries Per page on a phone. The six buttons,
  the Standard pill and the Min box are unchanged. **Lazy placement**: `pool()` used to run `placeIn` for every listed-under-reference player
  and the whole tail up front (~650 pitchers, a third of the pool's time); `res.stats.get` now places one the first time anyone asks and keeps
  it — nothing iterates the map (checked), `rankIn` already fell back to `placeIn`. Headless at 4× CPU, phone view, pitchers' Leaderboard
  first draw 3.4 → 1.3 s; desktop render 0.84 → ~0.6 s; all 539 rows byte-identical again.

* **The morning's pitcher card is back on the fast front end (Sean, 5 Oct 2026: "With the page currently can you make the player card back to
  how it was for pitchers most recently with the available stats and whatnot now")**: `app.js` is PR #345's (the PR #336 card — Skills:
  Whiff% · Control, Swing & Miss: K% · Whiff% ▸ 2-strike Whiff% / Foul%, Batted Ball, Walk Avoidance: BB% · Strike% · 3-ball Strike%, Rating:
  Rating · x(K-BB)% · Mix wOBA, the Raw ▾ / Stuff dropdown, the Filters window, tabs Pitching+ · nERA, K-BB% on the band — plus that PR's
  cache guard, provisional caches, Home deferral, canvas `fitNameCol` and `xKLeague`) with the rest of today's work re-applied on top:
  copy-free `rateFit(…, ex)`, `gameLog` / `hitGameLog(p, onlyDay)`, `phonePages()` and the `.pnavrow`, lazy `stats.get` placement.
  `styles.css` is PR #336's (the card's fold-out / window / switch rules) plus the phone pager block. The **Rating is x(K-BB)% 80 / Mix wOBA
  20 again** (this app.js ranks `xkbb` before the score): `data.js`'s `pitcherWeights` / `scoreNote.P` and `PITCHER_SCORE_WEIGHTS` in
  `tools/build_data.py` put back. The two "reset" entries above are history as of this one; the lag entries still describe the live code.
  Headless phone view at 4× CPU: pitchers' Leaderboard first draw ~2.0 s (the xK% fits in the PK block are heavier than yesterday-11am's
  pool), 25 rows a page, no script errors; Skenes's card draws every section with bubbles and the Raw ▾ switch.

* **Raya type, lines and spacing (Sean, 5 Oct 2026: "make it so the site has the raya font size and font and their line widths and their
  spacing as well")**: the Raya Dress Mock's typography on the site as it stands, not the dress — the block at the end of `styles.css`
  ("Raya type, lines and spacing"): every element at weight 300 (`themes.js` loads Barlow Condensed 300 and Source Sans 3 300 now) with the
  numbers (`.pct .score .hchip b .hval td .svval …`) at 400 so they read; names and headings 300 with 0.01em tracking; the small labels — nav
  words, column names, section names, buttons, tabs, pills, the band's bio labels, the Min / Standard pills — Source Sans 3 11px, tracked
  0.14em, uppercase (the one place the no-capitals rule is reversed); the bars' section names 11px tracked 0.16em; a list row's name 16px in
  the condensed face over an 11px tracked team line; the band's fact values 18px over 10px tracked labels. **Lines**: one hairline
  (`--raya-hair`, ink at 12%) between rows, under the column names, under the card tabs' headings and the phone band's row. **Spacing**: nav
  gap 22px and 6px / 2px padding, column names 10px above and below, card tabs 14px apart, buttons 8px side padding and 30px tall, the
  Leaderboard's filter row 10px / 12px. Kept as they were: the frames, the navy table headers (their words now tracked), the sorted column's
  fill, the light-blue accent, the pale ground. The dress's own colours / frame removal / `hotInk` stay out — don't bring them back unasked.

* **Seasonal effects (Sean, 31 Oct 2026: "add like seasonal theme affects, like a Halloween option Xmas winter spring summer thanksgiving fall Easter
  etc")**: Settings ▸ Appearance ▸ **Seasonal effects**, per device (`draft2027.season`): **Auto** (the default — the season New York's date says),
  **Off**, or any one of twelve kept on: Halloween, Fall, Thanksgiving, Christmas, Winter, New Year's, Valentine's Day, St. Patrick's Day, Spring,
  Easter, Summer, Fourth of July. Auto (`seasonFor`): Jan 1-7 New Year's, Feb 7-14 Valentine's, Mar 14-17 St. Patrick's, Easter Sunday's week
  (`easterOf`, the Gregorian computus), Jul 1-5 the Fourth, Oct 15-31 Halloween, Thanksgiving's week (the 4th Thursday, −6 / +3), Dec 1-26
  Christmas, then spring / summer / fall by the equinoxes and solstices (Mar 20, Jun 21, Sep 22) and winter. **The effect** (`seasonFx` in `app.js`,
  before the boot line): a canvas (`canvas.seasonfx`, fixed over the page at z-index 55 — under the header, the bottom bar and every popup —
  `pointer-events: none`) of 11 drifting emoji on a phone, 17 on a desktop, each drawn once to an offscreen sprite, 50-80% opacity, swaying and
  falling (hearts, summer and the Fourth rise), ~30 fps; stopped while the tab is hidden, never drawn under `prefers-reduced-motion`, re-checked
  every 30 minutes so Auto turns over at midnight. Nothing on the page moves or changes colour; `<html data-season>` names the season for any
  later styling. `window.__seasonFx()` reports the state (for a test).

* **Fall foliage and a leaf header (Sean, 31 Oct 2026: "Can the fall theme have fall foliage falling and also have the page header be like fall
  leaves")**: the Fall season (`SEASONS.fall`) drops 2.2× the particles (`dense`, 24 on a phone, 37 on a desktop) and, beside the 🍂 / 🍁 emoji,
  maple leaves drawn on the canvas in six autumn colours (`leaf:<colour>` entries; `sprite()` draws the leaf path with a darker vein). While
  `<html data-season="fall">` the site header — a desktop's band and a phone's top bar — is an orange-to-rust gradient strewn with maple leaves (an
  inline SVG tile, 220 × 64), the buttons, search box and date pill unchanged, the phone bar's icons with a soft shadow; the block at the end of
  `styles.css` (44 roots). Auto shows it from 22 Sep to the end of November outside Halloween and Thanksgiving weeks; picking Fall shows it any time.

* **Winter snowfall (Sean, 31 Oct 2026: "And then winter have snow falling")**: the Winter season (`SEASONS.winter`) is snow — 3.5× the particles
  (39 on a phone, 60 on a desktop), almost all soft flakes (`snow` entries: a 6-12px pale icy-blue disc with a white glint, drawn in `sprite()` so it
  shows on a white page), a ❄️ now and then, falling slower and swaying less than the leaves (`sz`, `slow`). Christmas keeps its own mix.

* **Five fixes (Sean, 2 Nov 2026: "There is still that one column on the leaderboard that has no border between them", "make the blue above the
  header be the same theme as the header", "no window border for the bottom tabs when one is selected", "I don't need that random line bar above
  the bottom tabs", the header's foot rule "very quickly goes away and comes back" as it scrolls)**: (1) a sorted stat column sits inside the row's
  `.pcts` wrapper, which the 1 Nov row-line rule (direct children only) skipped — every filled cell there draws the line now. (2) The header's
  background colour is `--hdrc` (`HDR.sync`: the header art's first colour, the fall leaves' rust `#9c3412`, else the band) behind any art; a phone's
  `html` is that colour (the top bounce and the iPhone's status bar), the page's ground past the middle (`footSync`'s `pgfoot`, every page now); the
  `theme-color` meta follows it (`themes.js` reads `--hdrc` too). (3) The open card tab's box (`.btabbody`) has no frame, corner, shadow or ground.
  (4) No stripe over `.pbelow2`. (5) **The band's foot rule is `.pgrule`** (`pgRule()` in `app.js`, called from `bleedBar`): a 5px sticky element
  right after `.cardtop`, its `top` the bar's sticky top + height, its margins matched to the band — it rides under the Summary and pins under the bar,
  moved by the browser with no script in the scroll, so the iPhone's late scroll events can't leave a frame without it; while it's there the band's
  3px border / 2px shadow and the stuck bar's shadow are off (the block at the end of `styles.css`). `stickSync` still toggles `stuck`, unused for
  the rule. Checked headless on both layouts, page and popup: rule-to-bar distance falls 99 → 0 and stays 0.

* **The strip under the iPhone's status bar is one colour (Sean, 9 Nov 2026, after iOS 27.2: "with the new iOS 27.2 update it's now like this
  fuzzy thing")**: iOS 27.2 blurs whatever a home-screen web app draws under its status bar, and the phone header's art (the fall leaves, any header
  theme) ran up into that strip and came out as a smear. On a phone `header.top::before` paints the strip (the safe-area inset + 8px) in the header's
  own colour (`--hdrc`, the art's first colour, else `--band2`), fading into the art just below; `.phtop` sits over it (`z-index: 1`). The art starts
  where the logo, date pill and search do. The block at the end of `styles.css`.

* **The status bar is iOS's own again (Sean, 9 Nov 2026, the leaf header still smeared under the status bar after the fix above: "It is still fuzzy or
  blurred")**: iOS 27.2 blurs and lightens the top of a home-screen web app that draws under a translucent status bar — whatever is painted there, a
  solid colour included — so painting the strip wasn't enough. `apple-mobile-web-app-status-bar-style` is `default` again (`index.html`, and
  `themes.js`'s `apply()`, which had re-set it to `black-translucent`): iOS draws its own status bar, filled from `theme-color` (the header's colour,
  `--hdrc`), and the page starts under it, so nothing of the site sits under the blur. `env(safe-area-inset-top)` reads 0 there, so the header's top
  padding and the popups' top inset fall away by themselves; the `::before` strip of the entry above is harmless at that size. The 2 Nov "status bar
  in the header's colour" entry is history. iOS reads the setting at launch: swipe the app closed and reopen it.


* **Calmer effects, grouped colours, small-window shrinkage (Sean, 12 Nov 2026: "implement all of the changes" from the review of both sites)**: seasonal heaps are capped at 3-8 a page and absent on Settings, whose falling canvas is off too (the canvas is 70% opaque elsewhere); a desktop player page puts the Bio and Playing time boxes side by side; the customizer's roles sit under "Bands and buttons / Text / Tables and borders / Page" headings (`CZ_GROUP`); Settings headings take the heading colour. **In a date window or split** (`I.win` on the talent inputs) the actual K% / BB% halves, the HBP rate and the xBABIP drivers are pulled toward the league by `PA / 300` below 300 PA (full seasons untouched, so the season table still agrees). The header pill reads "Final thru Sep 27" in the off-season and Settings shows the last build time (red in season when over 36 h old). Not done: re-centring past seasons' xBA / the model's xSLG (needs a data rebuild), the league-aware filters, the 2027 projection model, trade / keeper values, the daily-actions home page, the watchlist.

* **League-aware lists, a watchlist, "Your players" on home, a trade analyzer (Sean, 12 Nov 2026: "finish the rest of the items")**: whenever a connected league is read, `lgCacheOwn` keeps who owns whom (`draft2027.lgown`: MLB ids taken / mine, per device); the Leaderboard marks his players **MINE** and taken ones **owned** after the name (`ownOf`, `.lgb`), and Filters ▸ Position has **My league: Everyone / Available / My team** (`lgFilt`, `draft2027.lgf`). **Watch** (`draft2027.watch`, in `SYNC_KEYS`) is a ☆ / ★ button in the player page's control row; home's **Your players** table lists the watched and league-team players with IL status and their xwOBA / nERA heat. The League tab gains a **Trade** view (`lgTradeView`): two sides, 2027 projected points under the league's scoring (`lgProj`), ages, and the net. Not done: re-centring past xBA (needs a rebuild), the tested 2027 projection model, the simple stat set, the shared desktop layout, CSS consolidation and lazy sections (each a risky refactor with no safe payoff today).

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

* **The Raya dress is back, as a test (Sean, 5 Oct 2026: "can you go back to the raya theme as a test for now and ill see how i like
  that since itll not be slow now")**: `styles.css` is PR #341's (241c65d — the PR #336 card rules, the `:root.helmet` silver ground
  `#d4d7dc` / `#1b1e23` dark with the stickers disabled, and the full "The Raya dress" block: weight 300 with the numbers at 400, tracked
  uppercase labels, hairlines for frames, buttons as words, one accent `--raya`, the header on paper) plus the phone pager's `.pnavrow`
  rules (page numbers as plain words, the current one in `--raya`); `app.js` carries the dress patch again (`hotInk` paints the sorted
  column's digits in the percentile colour instead of filling the cell, `buildHelmet()` sets `helmet` + `nopattern` on `<html>` in place
  of `buildSwirl`) on top of the fast front end with the morning's pitcher card. This supersedes the "Raya type, lines and spacing" entry
  (PR #352) and the "built and taken back" note's don't-bring-back line for the dress — Sean asked for it. The old look is one revert away:
  `styles.css` / `app.js` from PR #352's merge (or PR #351's for the look without the Raya type). The slowness that made him drop it on
  the 5th was the JavaScript, not the dress (the lag entries above).

* **Back to the prior format (Sean, 5 Oct 2026, minutes after the dress went live: "go back to the prior format with the prior font and
  spacing and line width")**: `app.js`, `styles.css`, `themes.js` and `defaults.js` are PR #351's merge (7649174) byte for byte — the fast
  front end with the morning's pitcher card and the phone pager, weight-400 Barlow Condensed / Source Sans 3, the frames, the navy table
  headers, the pale ground, no Raya type block and no dress. The two entries above (Raya type, PR #352; the dress test, PR #353) are
  history. Don't bring the dress or the Raya type back unasked.

* **K% / BB% drivers tab (Sean, 5 Oct 2026: "a tab for each pitcher that has this table that shows share of what is the variance and what is
  explained and then gives the players metric for that stat with a heatmap based on how it impacts the k%/bb%")**: `BTABS_P` is Pitching+ ·
  **K% / BB%** · nERA (`renderDriversTab`, `DRIVERS` in `app.js`; CSS `.drivers` at the end of `styles.css`). Two tables from scratch
  `kbb_lmg.js` — every 100+ BF pitcher-season 2020-26 (3,397), each stat centred on its season's BF-weighted league, BF-weighted OLS, each
  stat's share of R² by the LMG / Shapley decomposition (the R² gain averaged over every order of entry, so Whiff% and 2-strike Whiff% split
  their common ground fairly): **K%** (R² .962, rmse 1.03) Whiff% 40.1 · 2-strike Whiff% 36.2 · Foul% 7.3 · Chase% 4.8 · Called Strike% 4.3 ·
  2-strike Zone% 1.3 · Zone% 1.1 · 2-strike Swing% 1.0; **BB%** (R² .849, rmse 0.99) 3-ball Strike% 29.6 · Strike% 20.5 · Swing% 8.6 · 1st-pitch
  Strike% 8.2 · Zone% 7.1 · Chase% 5.8 · Whiff% 2.8 · Z-Contact% 2.3. Columns: share of variance, share of what's explained (share / R²),
  His (the view's `V(p).m`), League (`lgRatesP()`), Effect = weight × (his − league) in K% / BB% points (two decimals for BB%), the His and
  Effect cells painted by his percentile on that stat among the pool's reference list (`pl.ref`, oriented by the weight's sign × the target's
  good direction, so red = pushes K% up / BB% down); a "The fit" row (R², his actual, the league, the league + every effect = what the fit says)
  and a head line "K% 28.1 · the fit says 26.6 (+1.5)". Same-season fits, so the two-strike / three-ball rates sit close to the outcome; the
  note says Whiff% and Strike% are what carry forward. A file without a stat shows "–" and no effect for that row.
* **Walk Avoidance under Swing & Miss (Sean, 5 Oct 2026: "put walk avoidance below swing and miss and in front of batted ball")**: `PCT_COLS_P` /
  `PCT_COLS_PS` left = Skills · Swing & Miss · Walk Avoidance, right = Batted Ball · Rating (a phone stacks them in that order).
* **The K% / BB% tab's Stuff side (Sean, 5 Oct 2026: "when it switches between raw and stuff could you make the stuff be based on his pitching+
  expectations")**: under Raw ▾ / Stuff (`stuffSide()`), `renderDriversTab` swaps the whiff-side inputs for the Pitching+ models' expected rates
  (`XK`: whf → `nwhf`, s2whf → `ns2whf`, foul → `nfoul` from the pool's stats, cstr → `ncstr` on `m`), labelled xWhiff% / x2-strike Whiff% /
  xFoul% / xCalled Strike%; Strike%, the count-state rates, Zone%, Chase%, Swing% and Z-Contact% stay his own. Each expected rate is set
  against the pool's **own expected league** (BF-weighted over `pl.ref`), not the actual one, since the fixed models read a season they never saw
  a point or two off; the percentile colour ranks him on the expected rate among the pool. The head says "— on the Pitching+ expected rates"
  and a note explains. Skenes 2026: Raw fit 26.6, Stuff fit 23.5 against K% 28.1.
* **The K% / BB% tab on the fits' full inputs (Sean, 5 Oct 2026: "is this not the same as the xk% we had yesterday", "can it include all of the
  same inputs")**: the rows are now **xK%'s own 23 inputs** (`XKM`: Whiff%, CSW%, SwStr%, 2-strike Whiff%, Foul%, Strike%, Swing%, Z-Contact%,
  Zone%, Chase%, 1st-pitch / 3-ball Strike%, 2-strike Swing% / Zone%, GB%, PU%, FB velo, extension, Pitching+, Location+, Stuff+, both expected
  whiff rates) and **uBB%'s 24** (`UBB`, by his role — the raw inputs xwl / fastball share / pitch types / age shown against the pool's mean, a
  Constant row carrying the fit's constant plus what those means are worth) at the site's own weights, so the last cell of each table **is** the
  card's xK% (Stuff side: Pitching+ xK%, via `xkParts`' expected whiffs / CSW% / SwStr% / 2-strike whiffs / fouls, labelled x…) and uBB%
  (`st.xkf / xks / ubb`); `pickFit` chooses the tier `rateFit` would, so an older file gets the tier it carries. The shares are by sampled
  Shapley (3,000 orders, scratch `kbb_full.js`, every 100+ BF pitcher-season 2020-26 with an arsenal, centred per season, BF-weighted): K% R² .976
  — 2-strike Whiff% 13.2 · CSW% 13.1 · Whiff% 10.4 · SwStr% 9.6 · Z-Contact% 7.4 · Foul% 7.2 · xWhiff% 6.6 · Pitching+ 6.0 · Stuff+ 5.9 ·
  stuff xWhiff% 5.7 · velo 2.6 · the rest under 2; BB% R² .875 — 3-ball Strike% 25.7 · Strike% 16.1 · Swing% 8.9 · 1st-pitch 6.3 · Zone% 5.7 ·
  Chase% 5.1 · the rest under 3. Near-duplicates (CSW% / SwStr% / Whiff%) share the credit, which is what the LMG split is for. `DRIVERS` /
  `DRV_LABEL` / `DRV_XLAB`; the BB% table is the same on both sides (uBB% has no expected side). The eight-input fits of the first version are
  history. Skenes 2026: K% 28.1 · xK% 27.2 / Pitching+ xK% 27.5; BB% 6.9 · uBB% 7.0.
* **Strikeout composite, Rating and xRating on it (Sean, 5 Oct 2026: "under skills have instead whiff do an average percentile of whiff two strike
  whiff and foul balls and then make rating be about that and then xrating be the same thing just with the stuff models driving whiffs and fouls")**:
  **Strikeout** (`kskl`, `KSKL_M`) = his Whiff%, 2-strike Whiff% and Foul% percentiles averaged, a 0-100 number whose bubble is itself like Control —
  built in `pool()` as `pct.kskl` (with `pct.ctrl`) before the score, on each stats entry (`s.kskl`, `s.pct.kskl / ctrl`) and in `placeIn`;
  **xStrikeout** (`ksklx`, `KSKLX_M`) = the same on the Pitching+ expected rates (`nwhf / ns2whf / nfoul` percentiles), set after the PK block.
  **Rating = Strikeout 60 / Control 20 / Mix wOBA 20** (`PITCHER_SCORE_WEIGHTS` / `meta.pitcherWeights` / `scoreNote.P`, `data.js` patched by hand) —
  the 60 / 20 / 20 keeps the old 80 / 20 skills-vs-mix split with the K side and the walk side at roughly x(K-BB)%'s own 75 / 25 (not backtested
  against points; `kbbrate.py` can be re-run on it). **xRating = xStrikeout 60 / Control 20 / Mix xwOBA 20** (`XRW`; `renderAsStarter`'s starter
  xRating places the translated xWhiff%, the scaled x2-strike Whiff%, his xFoul%, the translated Strike% / 3-ball Strike% and the mix in the SP pool).
  Card: Skills = Strikeout · Control (Stuff side xStrikeout · Control); the Rating section is Rating · Mix wOBA (xRating · Mix xwOBA) — x(K-BB)% /
  Pitching+ x(K-BB)% are no longer Rating inputs and left the section (still columns, still computed). The Rating · xRating line, glossary (`rating`,
  `xrat`, `kskl`, `ksklx`) updated. Next-season test behind the choice (scratch `nextk.js`, pairs 2020→26, 100+ BF both years, held out by year):
  Whiff% + Foul% + Called Strike% forecasts next K% as well as K% itself (r .681 vs .683); 2-strike Whiff% adds nothing forward (.643 → .644) but
  Sean chose it for the skill read; Strike% + 3-ball Strike% .516 vs BB% alone .545. Skenes 2026: Strikeout 84 · Control 74 · Rating 82 · xRating 70.
* **Results, not Rating; no K% / BB% in the skill sections (Sean, 5 Oct 2026: "have the rating section become results and just have k%, bb%, and
  k-bb%. And then in swing and miss get rid of k% and in walk avoidance add in first pitch strike %. Also eliminate bb% from walk avoidance")**:
  `PCT_COLS_P` / `PCT_COLS_PS` left = Skills (Strikeout / xStrikeout · Control) · Swing & Miss (Whiff% / xWhiff% ▸ 2-strike Whiff%, Foul%) · Walk
  Avoidance (Strike% · 1st-pitch Strike% · 3-ball Strike%); right = Batted Ball · **Results** (K% · BB% · K-BB%, his actual outcomes on both sides).
  The Rating and xRating left the card's bars (the Pitching+ tab's Rating · xRating line and the Leaderboard columns still carry them).
* **The Raya type and the mock's bars (Sean, 5 Oct 2026, from a phone screenshot of the Raya Dress Mock: "give the site this exact font, this font
  size, the raya spacing as well ... make the percentile bars and sections on the player page and card look precisely like this, even give the
  percentile bubble this exact look")**: PR #352's "Raya type, lines and spacing" block is back at the end of `styles.css` (weight 300 with the
  numbers at 400, the small labels 11px tracked uppercase, hairlines, Raya's gaps; `themes.js` loads the 300 weights again) — the dress itself
  (frames off, silver ground, `hotInk`) stays out. **`pctSvg` is the mock's `.sec` / `.bar` / `.trk` / `.bub`** (artifact "Raya Dress Mock"): a section
  is 14px over an 11px tracked-uppercase grey name, 10px, 30px rows, 8px under; a row is a 112px left-aligned label (100 on a phone, `W < 700`),
  a 44px (40) right-aligned value at weight 400, 10px gaps, a 20px flat track (`--raya-pctrack` #eceef2 / #2e333b dark) to 14px short of the
  right edge, the fill to his percentile, a 22px bubble centred on it (circle r 10 + 2px `--surface` ring, white Roboto Condensed 700 10.5px
  digits); no 10 / 50 / 90 ticks, no dashed rules; Poor / Average / Great a 10px tracked grey line on the track's span above the first section
  (`scale`). The SVG carries class `raya`; the "The Raya mock's bars" CSS block at the end of `styles.css` holds its type and colours (the
  site-wide no-capitals rule needs `!important` on the tracking / uppercase). The sample line, fold-outs (▸ / ▾ on the name) and the tap note are
  unchanged. Savant's drawing before this is PR #360's `pctSvg`. The "don't restyle the bars unasked" rule stands; this was asked.
* **Swing & Miss flat (Sean, 6 Oct 2026: "make it so swing and miss shows all three without a drop down")**: Whiff% · 2-strike Whiff% · Foul% as
  three plain rows (xWhiff% · x2-strike Whiff% · xFoul% on the Stuff side); the fold-out machinery stays in `pctColumns` / `pctSvg`, unused.
* **Stuff+ back, Pitching+ and the xRating off the site (Sean, 6 Oct 2026: "get rid of pitching+ entirely and just go back to stuff+ and let's not
  even do an xrating or a stuff filter on the player card at all, lets just have a stuff+ tab that shows expected whiff rates and gb% and pop up%
  for the pitchers stuff")**: the header link, the board (`#pitches`: Stuff+ / Whiff+ / BB+ / xWhiff% / xGB% / xPU%, `pb.sort` falls back to
  `stuffp`), the Leaderboard's column set (**Stuff+**: Stuff+ · Whiff+ · Batted-ball+ · velo · extension; `LB_SETS`), the Stats panel group, home's
  "Stuff+ that start" (`gameLog`'s `st` is the stuff-only grade again) and Similar's skill list (`stuff`) are the stuff-only family. **No xRating
  column** (out of every column set and `LB_EXTRA_P`; `xrat`, the Pitching+ family `pitch / pwhf / pbb / sloc`, `xks / xkbbs / xkws` and the
  expected (Pitching+) columns `nwhf ngb npu nmix wgap nswstr ncsw ns2whf nfoul ncstr` are in `RETIRED_P` and dropped from saved lists on load;
  the `xratFront` migration is gone). **The card**: `BTABS_P` = Stuff+ · K% / BB% · nERA, the Raw / Stuff dropdown is gone (`stuffSide()` is
  false; `PCT_COLS_PS` stays for the record), and the **Stuff+ tab** is `renderStuffTab(p, st, g)` in stuff mode — the arsenal table (Stuff+ /
  Whiff+ / BB+ against type, xWhiff / xGB / xPU over actual, All pitches) and nothing under it (`EXTRAS = false` turns off Arsenal Opt. and
  Stuff uERA; the whiff check, Rating · xRating line and xK% breakdown were Pitching+'s). Still computed underneath: Pitching+, xRating, the
  expected rates (the K% / BB% tab's K% rows still list Pitching+ / Location+ / the expected whiff rates, since they are xK%'s inputs).
* **The card's bars tidied, the sections reshaped, Rating = nERA (Sean, 6 Oct 2026, from Gavin Williams's card: "the percentile bar goes a
  little bit too far to the right ... make the percentile in the bubble centered ... the actual metric centered on the bar and ... the metric name
  centered ... all the font color ... black ... skills section instead just k-bb% and then mix wOBA and make the rating just be their nERA ...
  get rid of the results section and put k% back at the top of swing and miss and bb% at the top of walk avoidance ... call walk avoidance
  command ... after k% and bb% ... a line break")**: `pctSvg` ends the track 30px short of the right edge (`RM`, was the mock's 14, so a 100
  bubble sits inside the card), puts the label / value at the row's centre (`y: cy` — `.svpct text` is `dominant-baseline: middle`, the mock's
  baseline offset had sat them 5px low) and the bubble's digits at `y: 0.5`; a spec entry **`"|"`** is a line break — `rowsOf` makes a
  `{ gap: true }` row, `pctSvg` leaves 12px (`BRK`), `specKeys` and the classic meters skip it, a group drops leading / trailing breaks. Type on the
  bars is black (`--raya-pctink` #000, #f2f3f5 dark; the block at the end of `styles.css`). `PCT_COLS_P` = Skills (K-BB% · Mix wOBA) · Swing & Miss
  (K% | Whiff% · 2-strike Whiff% · Foul%) | **Command** (BB% | Strike% · 1st-pitch · 3-ball) · Batted Ball; no Results. **Rating = the nERA
  percentile** (`PITCHER_SCORE_WEIGHTS` / `meta.pitcherWeights` `{nera: 100}`, `data.js` patched, `scoreNote.P`, glossary); Strikeout / Control /
  xStrikeout stay computed (`kskl / ctrl / ksklx` on the pool's stats) but are off the card.
* **The Raya type off again, the mock's bars kept (Sean, 6 Oct 2026: "keep the percentile bars how they are currently but go back to the old
  spacing and font and everything format wise before I had you go back to the raya one just now")**: the "Raya type, lines and spacing" block is
  out of `styles.css` once more (PR #351's weight-400 type, buttons, nav, column names and hairlines); the two bar blocks at the end ("The Raya
  mock's bars", the black type) stay, and `themes.js` keeps loading the 300 weights so the bars' light labels and section names draw the same.
* **Back to PR #359 with the new bars (Sean, 6 Oct 2026: "I meant this version [PR #359] but with the current bars look and that's the only
  thing to keep from current")**: `app.js`, `styles.css`, `data.js` and `tools/build_data.py` are PR #359's merge (778258a — Skills = Strikeout ·
  Control, Swing & Miss K% · Whiff% ▸ 2-strike / Foul%, Walk Avoidance BB% · Strike% · 3-ball, Batted Ball, Rating = Rating · Mix wOBA; the
  Rating Strikeout 60 / Control 20 / Mix wOBA 20 and the xRating on the stuff models; the Raw / Stuff dropdown; tabs Pitching+ · K% / BB% · nERA;
  the Pitching+ header link, board and column sets; the pre-Raya type and format) with **`pctSvg` and the two bar CSS blocks from PRs #361 /
  #364** on top (the mock's geometry, the track ending 30px short, centred text, black type, "|" breaks supported but unused) and `themes.js`
  keeping the 300 weights loaded. Everything of PRs #360-#365 beyond the bars (Results, Command, K-BB% Skills, Rating = nERA, Stuff+ in place of
  Pitching+, the flat Swing & Miss, the Raya type) is history. The entries above for those PRs describe code that is no longer live.
* **PR #366 undone (Sean, 6 Oct 2026, minutes later: "No sorry the formatting of that not the site")**: he meant PR #359's *format* (the pre-Raya
  type) with the current site, which is what PR #365 already was — `app.js`, `styles.css`, `themes.js`, `data.js` and `tools/build_data.py` are PR
  #365's merge (7011960) again: Skills = K-BB% · Mix wOBA, Swing & Miss K% | Whiff% · 2-strike Whiff% · Foul%, Command BB% | Strike% · 1st-pitch ·
  3-ball, Batted Ball, Rating = nERA, Stuff+ in place of Pitching+, no xRating or Raw / Stuff switch, the mock's bars, the pre-Raya format. The
  entry above (PR #366) is history.
* **No Raya anywhere (Sean, 6 Oct 2026: "I don't want any of the raya stuff back here anymore")**: the card's bars keep only the geometry he liked
  (the flat 20px track ending 30px short, the fill to his percentile, the 22px bubble with its ring and Roboto Condensed digits, label / value / bubble
  centred on the row, the line breaks); their type is the site's own again — section names in the title face (`--display`, 19px, `y: 28`, 14 over /
  10 under), labels and values in `--body` at 400, no tracking, no capitals, black — the "the card's bars" block at the end of `styles.css`;
  `themes.js` loads the 400+ weights only. Nothing Raya is left in the stylesheet or the font list. Don't bring any of it back unasked.
* **Savant's bars back, the content kept, nERA as the pitchers' headline (Sean, 6 Oct 2026: "make it formatting wise what it was at 6pm today.
  And then keep the content what it is now, and also make the nERA show their actual nERA not their percentile and also make it default to sort by
  the lowest nERA")**: 6pm New York was the site between PR #354 (18:38) and #355 — the pre-Raya format with Savant's bars — so `pctSvg` is PR
  #359's Savant drawing again (ticks, dashed rules, Poor / Average / Great, the section names in the title type), with the "|" line breaks kept
  as 12px of air (`r.gap`), and the bar CSS blocks are gone from `styles.css`; the sections stay as PR #364 left them (Skills K-BB% · Mix wOBA,
  Swing & Miss K% | …, Command BB% | …, Batted Ball). **The pitchers' headline column is his nERA itself** (`nv.toFixed(2)`, coloured by its
  percentile, the column / Sort by option "nERA"; `val()` sorts the `score` key by the value, lowest first on the default "desc" — the percentile
  had tied every under-minimum pitcher at 100), and `nera` left the Standard / Advanced column sets (`state.lb.neraHead` drops it from a saved
  list once). The Rating (score) is still the nERA percentile underneath.
* **Expected fouls on the Stuff+ tab and board (Sean, 6 Oct 2026: "add expected fouls to stuff+")**: an **xFoul** pair after xPU — the foul
  model's share of contact that goes foul for each pitch (`xFoulOf`: the swing-aware `xfoulw`, else the location `xfoull`, else the stuff-only
  `xfoul`) over his actual fouls per contact; All pitches weights the chances by each pitch's contacted swings (`sw × (1 − whf)`). The build now
  counts the fouls that happened on the contacted pitches — `fo` in the per-pitcher × type sums, **`foul`** appended to `STUFF_ARSENAL` (fouls per
  contact, null under 5 contacted) and **`fo`** appended to `ARS_DAY`, so `arsenalView` carries `xfoul / xfoull / xfoulw / foul` in a window or
  split. Until a build carries them, the per-pitch actual reads "–" and the All pitches actual falls back to his season's Foul% ÷ (Swing% × contact
  share) from the card's own rates (Jax 2026: 51.3% expected / 47.3% actual; four-seam 67.0% expected, sinker 49, changeup 45, sweeper 46). The
  Stuff+ board has the same **xFoul%** column (`xfoul`, sortable).
* **Foul% of contact on the card (Sean, 6 Oct 2026: "show on the swing and miss section the fouls at that percentile and not on the like 15% or
  21% scale")**: `fpc` = Foul% ÷ (Swing% × (1 − Whiff%)), the share of his contact that goes foul (`foulPerContact`, set on `V(p).m` beside `xbbf`
  for every pitcher view, so a window / split re-derives it), a `SIDE_P` def (the pool ranks it; `LB_EXTRA_P` so it draws as a column; Stats ▸
  Discipline), glossary / `SHORT` / `OUTCOME_LABEL_P` "Foul% of contact". Swing & Miss is K% | Whiff% · 2-strike Whiff% · **Foul% of contact**
  (`PCT_COLS_P`); the per-pitch `foul` stays a column and the Stuff side's `nfoul` is unchanged. League ~51%; Jax 2026 47.3 (14th), Henderson 59.1
  (99th). Why it's the scale that matters (scratch `kconv3.js`, every 100+ BF pitcher-season 2020-26): K% beyond what Whiff% alone implies
  (K% = −0.8 + 0.926·Whiff%) correlates with fouls per contact at r .57 and Called Strike% at .33; the two together fit it at r .81 (gap = −40.7 +
  0.51·foul/contact + 0.90·Called Strike%), that prediction repeats year to year at .57 (the gap itself .47) and forecasts next year's gap at .45;
  the predicted-low third runs 2.0 under this year and 1.3 under the next (72% still under), the high third 2.6 over → 1.4 over (70%).
* **Called Strike% in Swing & Miss (Sean, 6 Oct 2026: "add called strikes to the whiff or swing and miss section")**: `PCT_COLS_P` Swing & Miss =
  K% | Whiff% · 2-strike Whiff% · **Called Strike%** · Foul% of contact (`cstr`, already a card metric in the build's Swing & miss group);
  `PCT_COLS_PS` carries `ncstr` in the same spot. The four whiff-to-strikeout dials in one place: fouls per contact (+0.5 K% a point), called
  strikes (+0.8), two-strike finishing (+0.36 per point of 2-strike Whiff% over overall) and BB% (−0.35) — together 85% of a season's K% beyond
  what Whiff% implies (scratch `kconv4.js`; deGrom 2021 +7.3 actual / +6.8 fit, Pérez 2026 +0.1 / −0.7).
* **Pitching+ back, the Raw / Stuff switch back, the Stuff side on the Pitching+ models, xnERA (Sean, 6 Oct 2026: "make stuff+ back into pitching+
  with the addition of the location and command thing. And then can we add back the raw vs stuff button ... for the swing and miss stuff you use all
  the expected whiff expected two strike whiff expected called strikes and expected fouls from the pitching+ model, and also use expected batted ball
  stuff from it too ... an XK% too and then use that to come up with a k-bb% and a mix xwoba that lets you create a stuff nERA and just call that
  xnERA. And put that next to nERA on the leaderboard and then also with the stuff vs raw button when stuff is selected in the header replace nERA
  with xnERA")**: PR #363 reversed except the xRating — the header link, the board (`#pitches`: Pitching+ / Whiff+ / BB+ / Loc+ / xWhiff·loc /
  xGB·loc / xPU·loc / xFoul, `pb.sort` falls back to `pitp`), the Leaderboard column set **Pitching+** (`pitch pwhf pbb sloc nwhf ngb npu fbv ext`),
  the Stats panel group, home's "Pitching+ that start", Similar's skill list (`pitch`), `BTABS_P` = Pitching+ · K% / BB% · nERA (the Pitching+ tab's
  table now carries the xFoul pair too; the Rating · xRating line and As a starter stay off — `xr = null`, `asSP = null`); `RETIRED_P` / the saved-list
  migration are `suera aopt puera pera nk nbb uera xrat stuff swhf sbb`. **Raw ▾ / Stuff** (`stuffSide()`, the `.phsidebtn` dropdown in `playerHead`) is
  back; **`PCT_COLS_PS`** = Skills (x(K-BB)% = `xkbbs` · Mix xwOBA) · Swing & Miss (**xK%** = `xks` | xWhiff% · x2-strike Whiff% · xCalled Strike% ·
  **xFoul% of contact**) | Command (**xBB%** | Strike% · 1st-pitch · 3-ball, his own) · Batted Ball (xGB% · xPU% · Mix xwOBA). New pool stats (the PK
  block, `statsFor`, `NEXT_KEYS`, `SIDE_P`, `LB_EXTRA_P`, labels / `SHORT` / `STUFF_LABELS` / glossary): **`nfpc`** = `foulChance(p)`, the foul models'
  share of contact going foul (the Stuff side of `fpc`); **`xnera`** = `expectedNERA(pv, xks, xbbf, nmix)` — nERA's bookkeeping (`underlyingERA`'s:
  BB × wBB + HBP × wHBP + BIP × the per-ball wOBA, on the ERA scale) with Pitching+ xK%, xBB% and Mix xwOBA in place of his K%, BB% and mix — **centred**
  so the pool's BF-weighted xnERA averages its nERA (`sorted.xneraShift`; raw it sat 0.52 under for everyone on 2026, the fixed models reading the season
  ~2 K% points hot), lower = better (negated in the sorted list like `nmix`). 2026 starters: r .78 with nERA, sd .51 vs .67. **Leaderboard**: `xnera` is
  the first column of the Standard and Advanced pitcher sets, right after the nERA headline (`state.lb.xneraFront` moves it to the front of saved lists
  once). **Header**: `seasonLine` shows xnERA (the pool's `st.xnera`) in nERA's place while the Stuff side is on, in a window too. Jax 2026: nERA 3.65,
  xnERA 3.68; Skubal 2.82 / 2.25; Sánchez 2.85 / 2.85; Glasnow 2.79 / 3.27.
* **No K% / BB% tab (Sean, 6 Oct 2026: "get rid of the k% /bb% tab on the pitcher card as well")**: `BTABS_P` = Pitching+ · nERA; `renderDriversTab`
  and `DRIVERS` stay in `app.js`, unreachable; a saved `pbtab` of drivers falls back to Stats.
* **The Stuff+ / Pitching+ models retrained with 2026 in (Sean, 6 Oct 2026: "train it on 2026 then to get that to be better ... This way we aren't
  inflating things")**: Actions → Train Stuff+ models dispatched with `through=2026` (run 37429519220; the workflow's default through is the last
  finished season, i.e. 2025 until November). Why: the fixed models trained through 2025 read 2026 hot — the league's Pitching+ xK% 25.2 against
  K% 21.8, xWhiff% 27.5 against 24.6, x(K-BB)% 16.8 against 13.4 (193 listed pitchers) — so an expected value sat ~3 points above the same actual
  value and a pitcher's Stuff-side percentile ran 10 points under his Raw one at the same number (Messick: K-BB% 19.3 = 84th, Pitching+ x(K-BB)%
  19.6 = 75th). Training on 2020-26 puts the 2026 level on the actual; the compression (expected spread ~77-81% of the real one) stays — a tree
  model regresses to the middle. The `xneraShift` centring stays in place (it goes to ~0 on a season the models have seen). Every season and the
  postseasons are rescored by the same run.
* **Whiffs to strikeouts on the Pitching+ tab (Sean, 6 Oct 2026: "that table you've given me with whiff %, called strike %, and foul % can you add
  that ... to the pitching+ tab. And then make it so when you switch between raw and stuff the stuff shows what's expected ... an overall row and for
  each aspect I'd also like to see the +/- impact on the k-to-whiff gap")**: `renderKConv(p, st, R0, stuff)` under the Pitching+ tab's arsenal table
  (before the whiff check; CSS `.kconv` at the end of `styles.css`): a row per pitch (15+ thrown) — Use, Whiff%, Called Strike% (per pitch), Fouls
  per contact, **Δ called** = .779 × his share of pitches × (the pitch's rate − league), **Δ fouls** = .569 × its share of his contact × (rate −
  league), so the pitch rows add to the All pitches row (his season rates: `m.whf / cstr / fpc`); then the four-dial summary — fouls, called strikes,
  **two-strike finishing** (.357 × (2-strike Whiff% − Whiff%)), **walks** (−.348 × (BB% − league)), the four together, and the actual gap K% − (−0.8 +
  0.926·Whiff%) (`KCONV` / `kImplied`, scratch `kconv4.js`: the four explain 85% of the gap 2020-26). Δ cells heat-coloured (`pctStyle` at 50 + 12·Δ).
  **The Stuff side** reads the Pitching+ models: per pitch `xwhfl`, `xcstr` + the league's actual − expected called-strike offset (`xCalled`'s
  centring), `xFoulOf`; overall `st.nwhf / m.ncstr / st.nfpc / st.ns2whf / m.xbbf` and `st.xks` against the K% its xWhiff% implies. League rates from
  `lgRatesP()` (20+ BF, so BB% reads 8.9 there). **Build**: the arsenal row gains **`cstr`** (called strikes per pitch, %) and **`xcstr`** (the command
  models' called-strike chance per pitch, `(ck − cs) / cn`, null under 5), appended to `STUFF_ARSENAL`; `ARS_DAY` gains **`cst`** (called strikes that
  happened) so `arsenalView` carries both in a window / split. Until a build carries them the per-pitch Called / Foul columns and their Δs read "–"
  and only the overall row is filled (the retrain run of 07:25 UTC started before this merge, so its rescore carries `foul` but not `cstr` / `xcstr`;
  the next daily build carries all three for 2026, past seasons at the next rescore). Skenes 2026: fouls +3.5, called −2.1, two-strike −0.2, walks
  +0.7 → +2.0 against an actual +2.8; Imanaga 2026: +0.6 / −2.0 / −1.5 / +1.3 → −1.7 against −2.4.
* **Spring tab (Sean, 6 Oct 2026: "a tab about pitching+ but for spring training. As a way to get earlier indicators on arsenal and stuff and
  pitching+ changes", then "go ahead")**: a pitcher card's strip is Pitching+ · **Spring** · nERA while a spring the card can speak to is built —
  next year's `hist/mlb-<y>-spring.js` once it exists, else this year's, on a regular-season MLB card of that year or the one before
  (`springFor`; `indexReady()` now keeps the built spring / postseason keys in `ix.kinds`, which `springKey` reads too). `renderSpringTab`:
  a head line (BF · pitches · G, then what moved from last season to camp — FB velo ±0.5+, Stuff+ / Pitching+ ±3+, a **new** pitch (5+
  spring pitches, under 2% the year before), a **dropped** one (5%+ the year before, gone from 40+ spring pitches), a usage swing of 8+
  points) and a table in the Pitching+ tab's dress: per pitch, rows Spring 'YY · 'YY−1 season · Δ · 'YY season (once that regular season
  is built — so a March read can be checked in October), columns Use, Velo, IVB, HB, Spin, Stuff+, Pitching+ (each against its own type in
  its own file's league — `relOf` on the spring file's own `consts`), xWhiff / xGB / xPU (location-aware where the file has them), the
  actual Whiff / GB / PU dimmed with the swing / ball-in-play counts in the tooltip, Pitches; the Δ row coloured where a direction is a
  verdict (velo, the grades, the expected rates). All pitches = the card's own grades and his season rates. Full spring vs full season,
  whatever the card's filters. CSS `.springbox` at the end of `styles.css`. The **Pitching+ board's Games: Spring training pill is back**
  (`pb.src`, the forcing line is gone). Why only the physical columns matter (2026, 67 pitchers 60+ spring BF vs 200+ regular BF, spring →
  season r): FB velo .87, Stuff+ .64, GB% .60, Whiff% .40, Strike% .39 — a median spring is 27 BF / ~110 pitches. The 2026 spring file
  predates the location models (17-field arsenal rows), so Pitching+ reads "–" there until a `spring-2026` rescore (dispatched after the
  6 Oct retrain finished); next spring's file is built with them from the first morning.
* **The 2026 retrain landed (run 37429519220, 6 Oct 2026, 10:27 UTC; every season and the postseasons rescored)** — and it only half fixed
  the level: over the league's swings (20+ BF pitchers, from the arsenal rows) the location whiff model reads 2026 at 27.2 against an
  actual 25.1 (+2.0; it was +3.1 trained through 2025), the stuff-only one 25.8 (+0.7), xGB·loc 44.0 vs 42.4; and on the training seasons
  it runs **cold early and hot late** — 2020 −1.2, 2021 −1.1, 2022-25 within ±0.3, 2026 +2.0. The models have no season input, so a
  2026 pitch that looks like a 2022 pitch is priced at 2022's whiff rate while hitters whiffed less on it this year (whatever the cause —
  the ball, the ABS challenge zone, hitters adapting). The compression (expected sd ~0.8 of the real) is as before, so a Stuff-side
  percentile still sits under the Raw one at the same number (Messick K-BB% 84th vs Pitching+ x(K-BB)% 73rd; Skenes 90 / 81). Options
  not taken yet: a season feature in `train_stuff.py` (a new season scores at the last one's level), or centring the displayed expected
  rates on the season's actual league (`xneraShift` / `xCalled` already do this for xnERA and called strikes; Sean declined it for xWhiff on
  4 Oct).
* **Strikeout profile (Sean, 6 Oct 2026: "identifies the pitchers k archetype and why they are like this and what the true skill is and what's
  noise")**: `renderKArchetype(p, st, g)` at the top of the Pitching+ tab's lower half (before Whiffs to strikeouts; CSS `.karch`). The archetype
  name from his whiff percentile and the gap between his K% and what Whiff% alone implies (`kImplied`): 75th+ whiffs → "Pure swing-and-miss" /
  "Swing-and-miss, and finishes" (gap ≥ +1.5) / "Swing-and-miss that leaks strikeouts" (≤ −1.5); 40-75th → the biggest dial names it ("Foul-ball
  finisher", "Called-strike collector", "Two-strike closer", "Strike-thrower"; negative: "Balls in play, not fouls", "No called strikes", "Can't
  finish with two strikes", "Walks eat his strikeouts"; else "Average whiffs, average conversion"); under 40th → "Pitch-to-contact" with the same
  qualifiers; "· chase-driven" (Chase% 70th+) or "in the zone" (Zone% 70th+), "velocity" (85th+). A why line (K% and whiff percentiles, the gap,
  every dial beyond ±0.5 with his rate vs the league's), then the table: Whiff% (0.926 K% a point), 2-strike finishing (2-strike Whiff% − Whiff%,
  ranked among the pool's reference list), Called Strike%, Foul% of contact, BB% (`KCONV` weights) and K% — His, League, Pct, Effect, **Skill**
  (league + w × (his − league)), **Noise** ((1 − w) × (his − league)), **Repeats** (w = BF / (BF + k)). `KREL` k from every consecutive pair of
  100+ BF pitcher-seasons 2020-26 (scratch `karch.js`: talent variance = the between-season covariance, noise = c / BF): K% 128, Whiff% 97,
  2-strike finishing 818, Called Strike% 171, Foul% of contact 198, BB% 261 — so at 300 BF Whiff% is 76% skill, fouls 60%, called strikes 64%,
  walks 54%, two-strike finishing 27%. The note gives his skill K% (K% shrunk on its own k) and the dials' sum. On the Stuff side the same table
  reads the Pitching+ expected rates with an Actual column and Act − exp (what the models don't see) in place of Skill / Noise. Skenes 2026:
  "Swing-and-miss, and finishes · chase-driven, velocity", K% 28.1, skill K% 27.2, fouls +3.5 (78% skill at 712 BF), called strikes −2.1;
  Henderson: "Foul-ball finisher", fouls +4.6 of which +2.8 is noise at 371 BF; Phillips: "Balls in play, not fouls"; Imanaga: "Swing-and-miss
  that leaks strikeouts" (called strikes −2.0, two-strike finishing −1.3, 3rd percentile but 46% skill).
* **The strikeout profile and the dials in the minors (Sean, 6 Oct 2026: "add these functionalities to the minor league pitchers too")**: every
  level carries the inputs (Gameday gives calls, swings, fouls, the count), so a Triple-A / FSL card's Pitching+ tab already drew both under its
  arsenal table; Double-A and below returned at "no arsenal". `renderStuffTab` now shows, with no arsenal rows, a level note plus `renderKArchetype`
  and `renderKConv(p, st, [], …)`, and `renderKConv` draws the four-dial summary alone when it gets no rows (a note says the league is the level's
  20+ BF pitchers and the weights are MLB's). The profile's note on a minors card says the skill / noise split uses MLB's reliability, so Skill is an
  upper bound there. DeBerry (AA 2026): "Average whiffs, average conversion", two-strike finishing +1.9 of which +3.1 is noise at 582 BF.
* **Every minors season 2021-26 carries the count-state / called-strike / foul fields (6 Oct 2026)**: two rescore runs (37466634801: aaa-2022..2025
  + aa / ap / a-2025; 37481424671: aa / ap / a 2021-2024, every Gameday feed refetched for the count) put `cstr / foul / s2whf / fstrk / b3strk` on every
  pitcher in every `hist/<aaa|aa|ap|a>-YYYY.js`, so the minors' Swing & Miss / Command bars, the strikeout profile and the four dials read on past seasons too.
* **Claude rankings (Sean, 6 Oct 2026: "a ranking of starting pitchers for 2027 using both last years knowledge as well as player history
  including both majors and minors ... make sure ian seymour and didier fuentes are included as starters ... a separate page under fantasy and
  call it claude rankings, and for each player add a comments section", then "also factor in like the pitching+ model and maybe even anyone that
  performed well down the stretch")**: Fantasy ▸ **Claude rankings** (`#claude`, `renderClaude` in `app.js`, the Stuff+ board's standing card —
  every `[data-mode="mock"]` CSS rule also names `claude`; `.cltable` rules at the end of `styles.css`) reads **`hist/claude-2027.js`**
  (`window.DRAFT_CLAUDE27`, 110 starters, hand-built — not part of any build): a row per pitcher (tier, projected ESPN points, per start, starts,
  the 2026 line, the Aug 1-on nERA / K%), tap a row for his comment (56 hand-written for the top of the list plus Seymour, Fuentes, Meyer, Sheehan,
  Ohtani, Glasnow, Sasaki, Pepiot; the rest built from the same numbers — archetype, dials, stretch run, flaws, 2024-25 and minors lines), a name
  opens his card; search, Total points / Per start order, Show all comments. **How it was built** (scratch `scrape.js` → `assemble.js` → `rank.js`
  → `comments.js` + `claude27.js`): the site's own Leaderboard scraped headless for every pitcher's 2024 / 2025 / 2026 and Aug 1-on 2026 pool
  numbers (nERA, xnERA, xK%, Pitching+ family, called strikes, fouls per contact …), starts-only ESPN points per start from the fantasy files,
  the Marcel projection (`hist/proj-2027.js`), and the minors files. Points per start = 40% history (2026 / 25 / 24 at .5 / .3 / .2 by starts,
  regressed with 12 starts of league) + 40% 2026 process (xnERA .45, nERA .25, Pitching+ x(K-BB)% .30, the Aug 1-on nERA .30 where 25+ IP — the
  pts/start-per-nERA scale is a fit over 2026 starters, 26.23 − 4.10·nERA; shrunk by BF toward his history) + 20% Marcel; age 34+ −0.25 a year,
  ≤ 25 +0.25; no 2026 season (Pepiot, Berríos, Priester) −0.5 and 80% of the starts; starts = 95% of max(Marcel GS, .75 / .25 of 2026 / 2025 GS),
  cap 32; total = per start × starts; tiers at 375 / 330 / 298 / 272 / 250. Seymour and Fuentes are ranked as starters (27 GS) with the
  reliever-to-starter translation (`AS_SP`: a whiff point, half a run) — Fuentes' per-start value is a judgment call (11.4) since the formula's
  shrink toward league on 300 relief BF was too hard on stuff that reads top-15. Rebuild by hand after the season's last build (re-run the four
  scripts) or when Sean asks; the comments are prose and date quickly.
  **Scored under his own preset (Sean, minutes later: "I have a scoring saved in fantasy ... make it based on that scoring")**: each row carries
  his projected per-start stat line (`line`: starts-only 2024-26 game logs weighted .5 / .3 / .2 — every `gk` field plus QS / NH; a synthetic
  line from his rates for a pitcher without ten starts) and that line's ESPN points (`espn`); `renderClaude` scores the line with `fPts` under
  `fpreset()` and scales it by `pps / espn`, so the ranking's process adjustments carry into any scoring, re-ranks, and a **Scoring** pill on the
  bar switches the Fantasy preset (the same `fstore.current` the Fantasy page uses). The stored `pps` / `pts` / `rk` are the ESPN-standard ones.
* **The warm pass (Sean, 6 Oct 2026, after a Clutch Time screenshot — "my site has a rigid thin feel to it" — then "convert the site to the
  formatting and theme that you believe for the use case would be most optimal, easiest to understand and view and use, and most functional.
  All the power to you here")**: the look, not the layout — every page keeps its structure, columns, bars and numbers. **This supersedes the
  earlier "don't bring back unasked" rules on bold, rounded corners, air-instead-of-borders and the pale-blue ground; Sean asked.** The block
  at the very end of `styles.css` ("The warm pass", every selector prefixed with six `:root` so it wins over every earlier pass — delete the
  block and the `warm` scheme to go back) plus a **`warm` colour scheme in `themes.js`** (the scheme sets its tokens inline on `<html>`, which
  beat a stylesheet override — so the pass's colours live there: an off-white ground `#f3f2ee`, surfaces `#fbfaf7`, ink `#141414`, hairlines
  `#e4e2db`, every accent / rule / band / button token the ink or the hairline; dark `#15161a` / `#1d1e23` / `#f2f1ec` / `#2f3036`). It is the
  **default scheme** (`DEFAULTS.scheme`, `defaults.js`) and `themes.js` moves every device to it once (`draft2027.warm1`, the saved scheme
  cleared); a scheme picked after that stays, and the UNC / Titans / … schemes are still in Appearance. **What it does**: type is the hierarchy
  — names, headings, the sorted number and the band's values 700 in the condensed face (list names 19px, the card title 34px / 27px phone), body
  500, labels 600 (the site-wide "no bold" rule is overridden); small labels (column names, the bars' section names, the card's facts, home's
  section lines) are 11px grey tracked uppercase — the one reversal of the no-capitals rule; **no navy header bars or frames** — table headers
  are the surface with a hairline under them, the outer page card and the boards have hairline borders and 16-20px corners, the dropdowns and
  the Filters window 16px with a soft shadow, the popup card 24px; **pills** — every button, tab, pill and pager number is a 36px+ hairline
  pill, the pressed one filled ink with ground-coloured text; the header sits on the ground with a hairline, the pages as plain words with the
  current one underlined, the search a pill; list rows 56px with a hairline between; **the sorted column** keeps its fill on a desktop (8px
  corners, 4px in from the row) and on a phone shows **bold coloured digits on a clear ground** — `paint()` now sets `--heat` to the cell's
  colour and the phone rule reads it; **the percentile bars** keep Savant's geometry but lose the 10 / 50 / 90 ticks and dashed rules (`.svtick`
  / `.svdash` hidden), the track and fill get 2.5-3px `rx`, labels in the ink at 600, values 700 condensed, section names the small grey label.
  `themes.js` loads Barlow Condensed 800 too. **Found and fixed the same hour**: since the nERA-headline change (6 Oct, PR #367) the pitchers'
  headline cell's paint / `hot` / `sorted` code sat inside a mid-line `//` comment, so the nERA column was never coloured or marked sorted; the
  comment is on its own lines now. Headless phone + desktop, light + dark: Leaderboard, home, a card, the Pitching+ board, Fantasy, Claude
  rankings, the Filters window — no script errors. Mocks of the direction (a literal Clutch Time take, then "now vs warmer" for the Leaderboard
  and the card) are the "Clutch Time Mock" canvas, not in the repo.
* **Standard rows on the card; three pages gone; the scroll fixed (Sean, 6 Oct 2026: "the leaderboard isnt allowing me to scroll at all ·
  you can eliminate the league trends, call up watch and compare · get rid of the savant bars and classic bars and just make the website
  standard whatever you feel is easiest on the eyes and easiest to understand when immediately looking at the player card")**: (1) the warm
  pass had put `overflow: hidden` on the rows' scrollers (`#bscroll` / `.board-scroll` / `.pbscroll` / `.fscroll`) for the rounded corners,
  which froze every list — they keep the radius and lose the overflow rule; never set overflow on a scroller for its corners. (2) **League
  Trends, Call-up Watch and Compare are off the menus and routes** (`pitchBoardEl` no longer adds their entries and removes a Compare one,
  `NAV_GROUPS`'s Leaders group is `leaderboard · trending`, `readMode` sends `#trends` / `#callups` / `#compare` home, `BTABS` has no Compare
  tab); `renderTrends`, `renderCallups`, the Compare page and the card's compare branch stay in `app.js`, unreachable. (3) **The card's
  percentile sections are plain HTML rows** — `pctRows(groups, head)` in place of both `pctSvg` (Savant's charts) and the classic meters:
  a `Percentile · Value` head on the first column, each section a small grey tracked name over a hairline, each row = the stat name (600),
  a 10px rounded track filled to his percentile in Savant's colour, the percentile as a 24px coloured pill at the end of the track
  (`pctStyle`), and his value bold in the condensed face at the right; fold-outs (▸ / ▾ on the name), "|" line breaks and the tap note
  (`statPop` — the host carries `.svchart`) as before; no ticks, bubbles or Poor / Average / Great. CSS `.pctstd / .prowhead / .psec /
  .prow / .ptrk / .pfill / .ppct / .pval` at the end of `styles.css`. The Appearance switch "Percentile bars" is gone and `state.bars` is
  unused (`paintBar` is one scale); `pctSvg` / `pctChart` / `meterRow` stay for the record. Every earlier bar note in this file (Savant's
  bars, the studio bar, the mock's bars, "don't restyle the bars unasked") is history as of this entry.
* **The Pitching+ tab, simplified; softer edges (Sean, 6 Oct 2026: "the rest of the tables look a bit busy/hard to understand", "if you think the
  player cards should have softer edges thats great too ... make the entire site layout in the most optimal and easy to understand fashion")**:
  under the arsenal table the tab now shows only the **strikeout profile** in a plain form — the archetype as the heading, one line that adds up
  ("K% 30.0 — the whiffs alone say 28.6, the rest is +1.4"), and five rows in the card's dress (Whiff%, 2-strike finishing, Called Strike%, Foul%
  of contact, BB%: his rate vs the league and percentile under the name, the K%-point effect as a coloured pill, "mostly skill / half skill /
  mostly noise" from `KREL` at his BF), then the whiff check. The **xK% breakdown** table and the **Whiffs to strikeouts** tables (per-pitch Δ
  called / Δ fouls, the four-dial summary) are off the tab (`renderXkBreakdown`, `renderKConv` stay in `app.js`, as does the profile's old
  seven-column table — replaced inside `renderKArchetype`; CSS `.ksum / .krows / .krow / .kpill`). Softer edges: the card's tab boxes, tables and
  the Stuff+ grades get 8-14px corners, headshots are round. **NPB**: asked whether the site could carry Japanese-league data (Imai, Murakami) —
  no: the MLB Stats API lists Nippon Professional Baseball as sport 31 but serves no teams, schedule or player lines for it (checked 6 Oct 2026),
  Statcast has nothing, and NPB's Hawk-Eye data isn't public; their MLB seasons are on the site like anyone's.
* **xCalled on the Pitching+ tab (Sean, 6 Oct 2026: "add expected called strikes to the pitching+ tab as well")**: an **xCalled** pair after xFoul in
  `renderStuffTab`'s Pitching+ table — the command models' called-strike chance per pitch (the arsenal's `xcstr`, `arsenalView`'s in a window /
  split) plus `xCalled`'s league centring (`lgRatesP().cstr − .xcstr`, the models read the newest season a little hot) over his actual called
  strikes per pitch (`cstr`); All pitches = `m.ncstr` over `m.cstr`. Sale 2026: slider 15.7 expected / 17.6 actual, sinker 25.4 / 26.3, all
  16.9 / 17.4; Imanaga: splitter 7.6 / 6.7, all 14.0 / 13.6 — the model expects a splitter-heavy mix to collect few called strikes, so his gap
  to Sale is the arsenal's design, not sequencing luck. Files built before 6 Oct 2026 read "–" per pitch.
* **Savant's bars back, Skills = Whiff% · xBB%, a plain Leaders link, home's 2027 starters, the K% equation (Sean, 6 Oct 2026: "can you go
  back to these percentile bars. and then for the skills can you make that be whiff% and then make it some sort of xBB% based on their strike
  rate first strike rate third strike rate", "redesign the layout of the website the home page ... the site header", "i still want to see the
  table that shows how each input contributes to their k% ... easier to understand than before")**: `pctColumns` draws `pctChart` (the Savant
  charts in the warm pass's dress — the plain `pctRows` of PR #385 stay in `app.js`, unused); `PCT_COLS_P` Skills = **Whiff% · xBB%** (`xbbf`, the
  Strike% / 1st-pitch / 3-ball fit) and `PCT_COLS_PS` xWhiff% · xBB%. **Header**: the Leaderboards menu had one entry left, so `pitchBoardEl` hides
  `#lbsel` and puts a plain **Leaders** link to `#leaderboard` in its place (Home · Leaders · Pitching+ · Fantasy ▾ · ⋯). **Home**: a **2027
  starters** card between the leaders and Trending — the Claude rankings' top rows scored under the current fantasy preset (`fPts(wP, r.line) ·
  pps / espn · GS`), a name opens his card, "Claude rankings →" opens the page. **Pitching+ tab**: `renderKArchetype` is an equation, not a
  table — "K% 30.0 = 28.6 from whiffs alone (31.7%) + 1.4 from how they turn into strikeouts", then one row per dial (fouls on contact, called
  strikes, finishing with two strikes, walks: his rate · league · percentile, a ± pill in K% points coloured by its sign, and "mostly skill /
  half skill / mostly noise" from `KREL` at his BF), a **The four dials** total and an **Everything else** remainder (sequencing, luck), and the
  skill-K% note (`.ksum / .krow / .khead / .ktot / .krest`). The `.rollhd` gets 1px of left padding — the tracked small caps' first letter was
  clipped by the box.
* **The K% build-up, no scale row, no prose (Sean, 6 Oct 2026: "get rid of the poor average great label for the percentile bars", "show
  their whiff %, then show what k% that whiff translates to, then show the process of how each component adds or subtracts to their k rate until
  it lands at the ultimate k rate ... i like the column that says repeats or noise or skill", "i dont think we need any of that wording below")**:
  `pctColumns` draws every chart with `scale = false` (the Poor / Average / Great row is gone; `pctSvg` still takes the flag). The Pitching+ tab's
  strikeout profile (`renderKArchetype`) is a **running K% table**: columns Step · K% pts · K% · Repeats? — Whiff% first (his rate, league,
  percentile, "→ a 28.6 K% on whiffs alone", the running K% = `kImplied`), then each dial (fouls on contact, called strikes, two-strike finishing,
  walks) as a signed coloured pill moving the running K%, then Everything else (the gap the four don't explain) and the final row K% = his K%
  with the whole gap as its pill; the Repeats? word from `KREL` at his BF. The sum line, the skill-K% note, the whiff check (`renderWhiffCheck`
  stays in `app.js`) and the "Pitching+ is Stuff+'s twin" note are off the tab. On the Stuff side the first row is the expected Whiff% and the
  last xK%, with his actual K% in the sub-line. CSS `.krun / .kstart / .krest / .ktot` at the end of `styles.css`; a phone wraps the sub-lines.
* **No line breaks on the card (Sean, 6 Oct 2026: "get rid of the line break for k% and the rest of its area and bb% and its area")**: the `"|"`
  entries left `PCT_COLS_P` / `PCT_COLS_PS` — Swing & Miss is K% · Whiff% · 2-strike Whiff% · Called Strike% · Foul% of contact and Command BB% ·
  Strike% · 1st-pitch · 3-ball in one run each; the break machinery stays in `rowsOf` / `pctSvg`, unused.
* **The proposed layout, built (Sean, 6 Oct 2026, from the "Proposed" boards on the Clutch Time Mock canvas: "Implement both of those they
  look good")**: **Leaderboard** — the six filter buttons are one control row: a **Hitters · SP · RP** segment (`.posseg` in `renderToolButtons`
  under `onePage()`; Hitters tapped again opens the Position tab for a sub-position and reads it, e.g. "SS"; SP / RP through `togglePos`), one
  **Filters** button (its dropdown shows the tab row again — Position · Filters · Stats · Splits · Dates · Table format — `popBody` no longer skips
  `grpTabs()`), the **Standard ▾** pill and a **Season ▾** pill (`lbSeasonPill`: the same pick as the Filters tab's Season row; a span reads
  "2024–26 ▾" and opens that tab); the count and the Min PA / IP box sit on a quiet second line (`.lbbreak` flex break in `renderPager`; a phone
  wraps the row instead of scrolling it). **Result / Process bands** over the column names (`#colband`, a second grid with the header's template,
  drawn in `renderColheadIn`; `RESULT_KEYS` says which columns are outcomes, every contiguous run gets one word; the Result band's rule is ink).
  The **headline cell** (`.score.hero`) is the value in its percentile colour over a small percentile pill (`.ppill`), not a filled cell; the
  other sorted columns keep their fill. **Card** — the bio is plain words on the season line ("2026 ▾ · LAD · SP · LHP · 29 · 6'3" 240";
  `.hbio.inline`, `fillBio` writes text for it, refilled when MLB's record arrives), the band's numbers are **four tiles** with their percentiles
  (`bandTiles`: a pitcher's nERA with ERA beside it (xnERA on the Stuff side), K%, BB%, K-BB% with IP; a hitter's xwOBA with wOBA, AVG, OBP, SLG
  with OPS and PA; a level without the official line gets K% / BB% / Brl% from the card's own rates), and **Filters / Raw ▾ sit on a row under
  the tiles** (`.phctl`) with the view's name at the right ("Full season" or the window / split). The `.hstrip` facts row, the `.hrow` and the
  `.hstats` line are gone from the band (`seasonLine` still builds the line; the tiles read it). `finish()` keeps the tiles and the control row
  out of `.phleft` so they span the band (desktop grid areas `left right / tiles / ctl`). The Arsenal YoY tab on the mock is **not built** —
  Sean asked to wait on the year-over-year arsenal comparison. CSS: the block "the proposed layout, built" at the end of `styles.css`.
* **A phone's Leaderboard starts higher (Sean, 6 Oct 2026, from a phone screenshot: "how far down the leaderboard starts")**: under `phonePages()`
  the Min PA / IP box rides on the control row after the Standard ▾ and Season ▾ pills (no `.lbbreak` on a phone), the count "1–25 of 539" shares
  the `.pnavrow` line with the page numbers (count left, pages right), the Result / Process band row (`#colband`) is hidden on a phone and the
  column-name row is a little shorter — the first row sits ~190px higher. A desktop is unchanged.
* **Tighter still on a phone (Sean, 6 Oct 2026: the table "takes up like 55% of the page")**: the phone's control row is one sideways-sliding line
  again (segment · Filters · Standard ▾ · Season ▾ · Min, 32px tall), the count / page-number line is 28px, the column-name row shorter and the
  page's top margin 6px — the first row sits ~120px under the site header and a 390 × 844 phone shows twelve rows. Desktop unchanged.
* **A narrower name column on a phone (Sean, 6 Oct 2026: "lower the size of the player name column so I can see a bit more")**: on a phone
  `fitNameCol` holds the name column to 124-150px (a longer name ellipsises), the name is 16px, the rank column 24px (the two `--rankw` setters),
  the stat columns 42px and the column names 10px with light tracking — four stat columns show beside the name at 390px instead of two and a half.
  Desktop unchanged.
* **A phone's controls fold into Filters; the header aligned; names fit (Sean, 6 Oct 2026: "move the hitters rp sp custom and year into the
  filters button instead also the column headers are misaligned also could we make the default width what it is in the second screenshot and
  figure a way to fit the names in there")**: under `phonePages()` the control row is **one Filters button** ("Hitters · Filters", "SP · Filters" —
  `posBtnLabel`) and the Min box; the Hitters / SP / RP choice is the dropdown's Position tab, the **Standard ▾ pill sits at the top of its Stats
  tab** (`lbSetPill`, factored out of `renderLbTabs`; `.lbpills` in `popBody`) and the season is the Filters tab's own Season row (a season pill
  there was tried and dropped as a duplicate). **The misalignment**: the rows' grid gave the name track `minmax(--namew, 1fr)`, so a row with a long
  name grew its track past the header's 150px and every column name sat left of its column (Pete Crow-Armstrong's page: header 150 / row 176).
  On a phone the name track is a fixed `var(--namew)` (150px, `fitNameCol` lo = hi = 150), `.who` clips, and `renderRowsIn` steps a name that
  doesn't fit down to 14px then 12.5px (`.name` is `display: block` so it measures and ellipsises) — Pete Crow-Armstrong fits at 12.5px. Desktop
  keeps the six-button row and the stretching name column.
* **Rating = Whiff% 50 / xBB% 50; the Leaderboard is part of the page (Sean, 6 Oct 2026: "add back a ranking stat for pitchers that is the
  average percentile of their skills thing so whiff and xbb", "we don't need to make it so the leaderboard is like a separate window on the
  page")**: `PITCHER_SCORE_WEIGHTS` / `meta.pitcherWeights` = `{whf: 50, xbbf: 50}` (`data.js` + `scoreNote.P` patched, `tools/build_data.py`) —
  the two Skills percentiles averaged (xBB% is on `m`, so the pool has its percentile before the score). **Rating is a column**: a `SIDE_P` def
  `rating` read off the pool's stats (`metricValue` → `st.score`, the row's percentile `st.scorePct`, the sort key in `val`), first in `LB_EXTRA_P`
  and the Standard / Advanced pitcher sets (`state.lb.ratingFront` moves it to the front of a saved list once), a Result band; and the first row of
  the card's **Skills** (`PCT_COLS_P` / `_PS`: Rating · Whiff% · xBB%, the bubble the number itself via `RATING_M`). The pitchers' **headline nERA
  cell is coloured by nERA's own percentile** (`st.pct.nera`), not the Rating's. **No standing card on the Leaderboard / Recent** (both views): the
  block at the end of `styles.css` lets the html / body and `main.wrap` scroll, the rows' box has no height, frame, radius or ground of its own
  (rows sit on the page ground, alternate rows on the surface), and the column names stick under the site header (`.colwrap` sticky at
  `--header-h`). Rankings, the Draft board and Fantasy keep their standing card. This supersedes the "stands still" rule of 26 Sep for those two
  pages. Beware once more: a `//` comment appended to a line that continues with code swallows the code — use `/* */` mid-line.
* **One page with Show more, the filters frozen, no window (Sean, 6 Oct 2026: "could you just make it one big page with a show more option / And I
  don't like how ... the filters stuff scrolls away plus make them freeze paned too", then "I like how you've handled the highlighted or sorted
  column as is now")**: PR #395's page-scrolling Leaderboard is undone — the control row, the count and the column names are fixed again and only
  the rows' box (`#bscroll`) scrolls, as every other list — but **frameless**: `#bscroll` / `.board-scroll` have no border, radius or own ground,
  the column names sit on the page ground (`#colhead` / `.colwrap`), the rows alternate ground / surface (the block "the Leaderboard without the
  window dress" at the end of `styles.css`). On a phone the page numbers are gone: `pageWindow` under `phonePages()` returns a cumulative window
  (`end` = the first `state.page` pages, `more` while there are more), `renderRowsIn` appends a **Show more · 25 of 539** pill (`.showmore`) under
  the rows (`state.page++` then `renderRows()`, the scroll kept), and the `.pnavrow` line holds only the count ("25 of 539"). The pill is
  `position: sticky; left: 0` with `width: min(100%, 100vw − 24px)`, so it stays centred in the visible part of the sideways-scrolling rows box.
  The sorted column's fill and the headline's value-over-pill are unchanged. Desktop still lists everyone.
* **No window on a phone, banded thinner rows, a shorter name column (Sean, 6 Oct 2026, from a screenshot: "It still looks like it's a window
  ... the 50 of 223 can be moved up and we can eliminate that unnecessary gap ... make it so the rows are banded ... make them thinner a bit and
  make the player column much less long")**: the block at the end of `styles.css` — on a phone the Leaderboard / Recent `main.wrap` has no
  hairline, radius, surface or side padding (the warm pass's `!important` card rule needed a six-root mobile override), the count line sits
  right over the column names (no `.pnavrow` margin, `#colhead` padding 0, the `.h` cells 6px) and the header cells have no surface ground;
  **bands** on both layouts — every even `#rows > .row`'s `.row-main` (the rows are `li.row` wrappers, so `nth-child` goes on the `li`) is
  ink at 4% on the ground (`color-mix`), the surface tint of the hour before was invisible, and the hairline between rows is gone (the bands
  are the rules); rows **44px on a phone, 50 on a desktop** (`box-sizing: border-box` — without it the 4px padding made 52 — and the
  value-over-pill headline cell loses its padding / border on a phone, which had set the row at 52); the phone's **name column is 116px**
  (`fitNameCol` lo = hi = 116, the grid's `--namew` default, a 22px rank column), the name 15px stepping down to 13 then 11.5px in
  `renderRowsIn` before it ellipsises, the team line 9.5px.
* **Page numbers back on a phone, on the count line (Sean, 6 Oct 2026: "actually do the pages and put it in the upper gap on the right, but
  don't make it super space taking up")**: the Show more pill of PR #396 is gone (`pageWindow` pages a phone at 25 again, `renderRowsIn` appends
  nothing, `.showmore` CSS removed); `renderPager`'s `.pnavrow` holds the count at the left ("1–25 of 193") and the page numbers at the right
  (‹ 1 2 … 8 ›) as 22px pills on a 22px line (the block at the end of `styles.css`), so the rows start where they did.
* **Rating off the card; the sorted nERA is the value alone (Sean, 6 Oct 2026: "get rid of rating on the player card and when nera is sorted on
  make it show the stat as big and red like the other columns dont have like the percentile thing below it")**: `PCT_COLS_P` / `_PS` Skills =
  Whiff% · xBB% (xWhiff% · xBB%) — the Rating stays a Leaderboard column and the pool's score; the headline cell keeps `.hero` (the value in its
  percentile colour, big) but appends no `.ppill`. Found alongside: the `sorted` / `brk` classes on that cell had sat behind a mid-line `//`
  comment since PR #390 — the third time; it's a `/* */` now.
* **Card and Leaderboard tidy, 6 Oct 2026 (Sean, from two phone screenshots: "get rid of rating on the player card and when nera is sorted on
  make it show the stat as big and red like the other columns dont have like the percentile thing below it"; the tiles "just keep the lower text
  to be the percentile of the metric and that's it"; "make the avg and obp be color mapped in the same way"; "put the bio stuff below the year
  on its own line"; "get rid of the order by here that'll simply be determined by what the user selects to sort ... put the page number stuff on
  the same level as the sp filters button is and then add the 1-50 of 233 onto that same level"; "in the area where the order by was put the min
  IP filter in there")**: `PCT_COLS_P` / `_PS` Skills = Whiff% · xBB% (xWhiff% · xBB%), the Rating a column and the pool's score only; the sorted
  headline cell keeps `.hero` (the value big in its percentile colour) and appends no `.ppill` — and the `sorted` / `brk` classes on it had sat
  behind a mid-line `//` since PR #390 (the third time; `/* */` now). **Tiles**: the line under the number is the ordinal percentile alone (no ERA /
  wOBA / OPS / PA / IP), so they're ~30px shorter; **AVG and OBP are coloured** — `slashPct(g, idx, v)` places the official value among the pool's
  300+ PA hitters' `hist/career.js` TOT lines that season (AVG idx 14, OBP 15; cached per season / pool; 20+ needed), since neither is a card
  metric. **Bio**: team · positions · B/T · age · height weight are a `.hbioline` under the year inside the title (`.mlinein` + `.hbio.inline`
  moved there), not on the season line. **Filters panel**: the Leaderboard's Filters tab has no Sort by (the column tapped sorts; the headline
  is the default) and the section is "Minimum" with the Min PA / IP box and Per page — `renderPager` keeps no Min box in the top row
  (`mfKeep` null) and the Filters panel's `minNode` no longer skips `onePage()`. **A phone's bar** is Filters · "1–25 of 193" · ‹ 1 2 … 8 › on
  one line (`.pnav.inbar`, 24px pills pushed right; the `.pnavrow` is gone), so the first row sits another ~20px higher. Desktop: the count line
  under the controls now carries only the count.
* **The K% build-up in five plain columns (Sean, 6 Oct 2026, from Yamamoto's card: "the significant amount of words makes it tougher for me to
  understand, maybe instead just show the stat and the league avg then the impact to k% and then the updated k%")**: `renderKArchetype`'s table
  (`.krows.kfive`) is Step · His · Lg · ± K% · K% — Whiff% (→ the K% whiffs alone imply), Fouls / contact, Called Strike%, 2-strike Whiff% (the
  rate itself, its effect still on the gap over his overall), BB%, Everything else, K% (his against the league's, the pill the whole gap) — no
  sub-lines, percentiles or Repeats? column; the one-line explanations are the rows' tooltips. The Stuff side prefixes x. CSS at the end of
  `styles.css`; the archetype heading is unchanged.
* **Two-strike finishing as the gap (Sean, 6 Oct 2026: "do like the gap one ... their 2 strike whiff minus their actual whiff")**: the K% table's
  row is **2-strike finishing** — His = 2-strike Whiff% − Whiff%, signed (Misiorowski −0.6), Lg the league's gap (−0.7) — in place of the raw
  two-strike rate; `num(v, sgn)` prints that row signed.
* **The His column coloured (Sean, 6 Oct 2026: "On the his column can you heat map those stats in the same way the +/- K is")**: each His cell of
  the K% table is a pill in his percentile colour on that stat among the pool (`pct.whf / fpc / cstr / bb / k`, the two-strike gap's place among
  the reference list; `num(v, sgn, pc)`, `.knum.khis`); the Lg column stays plain. The `.kstart .kpill` blank-pill rule now skips `.khis`.
* **A subtotal row (Sean, 6 Oct 2026: "add a row above everything else and basically just make it the subtotal of the four process oriented
  inputs to the k whiff gap")**: **The four together** (`.krow.ksub`) — the fouls, called strikes, two-strike finishing and walks pills summed,
  with the running K% at that point — sits between BB% and Everything else; Misiorowski +4.8 of a +4.2 gap, so Everything else reads −0.7.
* **± K% pills coloured by sign (Sean, 6 Oct 2026, Schlittler's two-strike finishing: "why is the +0.4 in the light blue color if his finishing
  is above league avg")**: they had been coloured on the percentile scale at 50 + 12 × the effect, and Savant's middle is a pale teal, so a small
  plus read as a minus. `signStyle(v)` in `renderKArchetype`: neutral grey at 0, red deepening with a plus and blue with a minus, full at ±2.5
  K% points (white digits past ~±1.1). Everything else keeps its flat grey pill (the `.krest` rule); the His pills stay on the percentile scale.
* **The subtotal row, tinted and without a running K% (Sean, 6 Oct 2026: "not show the k% there since it is directly above ... make the row color
  different so it clearly stands out as a subtotal")**: `.krow.ksub` carries only the four-dial pill (its K% cell is blank — the BB% row above
  already shows it) on a grey band (ink at 6% on the surface, 8px corners, bled 10px into the table's padding).
* **LHP / RHP in the bio, IP for nERA on the band (Sean, 6 Oct 2026: "change the bio for pitchers to just show LHP or RHP instead of B/T L/R",
  "instead of nERA show IP and don't make IP heat mapped at all")**: `fillBio`'s inline branch prints a pitcher's hand as LHP / RHP (MLB's
  `throws`, else the data's) and no B/T; hitters keep B/T. `bandTiles`' first pitcher tile is **IP** (the official line's, else `fmtIP` of the
  view's innings — so a window / split reads its own), no colour and no percentile under it; K% · BB% · K-BB% follow as before. nERA (xnERA on the
  Stuff side) left the band — it's still the headline of the Leaderboard and the card's nERA tab; `seasonLine` still builds it.
  **Then two lines** (Sean, minutes later: "put their age and height and weight on the line right below that first line where team position and
  throwing arm is"): the `.hbioline` reads team · positions · LHP / RHP (a hitter's B/T) and, under it, age · height weight as a block `.hbio2`
  inside the inline bio (`fillBio`; CSS at the end of `styles.css`) — "MIL · SP · RHP" over "24 · 6'4\" 197".
* **The ± K% pills go white sooner on the red side (Sean, 6 Oct 2026: the ink "on the dark ish red" was hard to read; then "don't make all red heat
  maps white text")**: `signStyle` switches to white digits at t > 0.25 for a plus (about +0.6 K% and up) and keeps 0.45 for a minus; the faintest
  reds and the His pills keep `pctStyle`'s own contrast rule. An all-red-is-white version lasted a few minutes (PR #409).
  **Then the scale itself (Sean, from Wheeler's card: "I'm still seeing the black on dark red that I can't really read")**: `pctStyle` picks its
  ink by luminance — white on any fill under 0.35 (the mid reds from about the 70th percentile up, the blues from about the 30th down), dark on
  the pale ends and the teal middle. By contrast ratio alone dark ink had won on the mid reds (a 5.8 : 3.1 margin at the 75th), which is what he
  couldn't read. Every heat-mapped cell, tile and pill shares the scale, so the Leaderboard's sorted column changes with it.
* **Filters / Raw in the band's top-right corner (Sean, 6 Oct 2026: "move filters and raw vs stuff up above the boxes ... so that we can move the
  header border up", then "put the filters and raw stuff buttons in that blank space in the top right")**: the `.phctl` row is a **column of two
  26px buttons** (Filters ▾ over Raw ▾, the same width) in the empty corner beside his year and bio lines — on a phone absolutely placed
  (`right: 12px; top: 50px`, under the ×; the year / bio block takes 100px of right padding and an 80px minimum height so the tiles clear it),
  on a desktop the grid's `right` area (`left right / tiles tiles`, 34px down); the view's name shows under them only when a filter is on
  ("Full season" is gone). The tiles follow, so the band ends right under them: 224 → 191px on a phone, 252 → 206 on a desktop. The
  above-the-tiles row of the hour before (PR #412) is history. The block at the end of `styles.css`.
* **The K% table's last rows pared (Sean, 6 Oct 2026: "in the everything else row only show the 1.6 don't show the k% and then in the k% row
  only show the last two columns of the final +/- and the final k%")**: Everything else carries only its pill (its K% cell blank like the
  subtotal's), and the K% row's His / Lg cells are emptied after the row is built (`.knum.kblank`) so it reads just the whole gap and his K%.
* **No tiles; the old facts row back at the band's foot (Sean, 6 Oct 2026: "let's get rid of the boxes and put the stats that we had before back at
  the bottom of the header and do it in the same format they were there in")**: `playerHead` builds a `.hrow` from the strip's PA / IP fact and the
  season line's facts (nERA · ERA · K% · BB% · K-BB%, or AVG · OBP · SLG · OPS) — small tracked labels over condensed numbers, spread across the
  band under a hairline on a phone, left-aligned with 28px gaps on a desktop (grid `left right / row row`; `finish()` keeps it out of `.phleft`
  like the tiles were) — and `bandTiles` is no longer called (it stays in `app.js`). The corner Filters / Raw column and the two-line bio stay.
  Band 191 → 166px on a phone, 206 → 174 on a desktop. CSS at the end of `styles.css` (the phone's old `.hrow` rule's −46px margin is undone).
* **The Titans palette (Sean, 6 Oct 2026: "make the websites main color palette or theme the Tennessee titans color scheme")**: the `titans`
  scheme in `themes.js` is rebuilt in the warm pass's full token shape — light: a cool silver ground `#eef1f5`, surfaces `#fbfcfe`, Titans navy
  `#0c2340` for type, buttons and the pressed pill, Titans blue `#4b92db` as `accent-2` (active fills, the band's blue), hairlines `#d6dde8`,
  the red `#c8102e` stripe-line under the band; dark: `#0b1628` / `#112138` / `#edf3fa`, buttons Titans blue with navy ink. It also sets the warm
  pass's own tokens (`ground line-soft frame secrule accent-ink band-ink svtext svrule pctrack`), which `styles.css`'s warm block hard-codes to its
  off-white values and a scheme must override inline. It is the **default scheme** (`DEFAULTS.scheme`, `defaults.js`) and `themes.js` moves every
  device to it once (`draft2027.titans1`, the saved scheme cleared), as the warm pass did; Warm, UNC and the rest stay in Appearance. The
  percentile colours are Savant's and unchanged.
  **The white jersey (Sean, minutes later: "do it kind of like the titans white jerseys where white is the main color, the light blue is
  secondary, and the red is tertiary")**: the `titans` light tokens are white first — ground, surfaces, band and pop `#ffffff`, `surface-2`
  `#f3f6fa`, hairlines `#dde4ed` — with Titans light blue `#4b92db` as `accent`, `accent-2`, `btn` and `tab-fill` (every pressed pill, button
  and active fill, white text on it) and the red `#c8102e` only as the stripe under the band; type stays navy. The warm block's pressed-control
  rules (`.btn.on`, the page pills, `.btab.on`, the Hitters / SP / RP segment …) filled with `var(--ink)` and so stayed navy; they read
  `var(--btn, var(--ink))` / `var(--btn-ink, var(--ground))` now, the same colours on Warm. Dark mode is the navy one above.
* **The less-slop pass (Sean, 6 Oct 2026, from the Less Slop Mock canvas: "Do you have any recommendations for making this look less like AI
  slop", then "go with those recommendations ... keep the current percentile bars and ... make it so the navy blue is the titans light blue")**:
  the block at the end of `styles.css` plus three separator changes in `app.js`. (1) **Labels**: no tracked uppercase anywhere — column names,
  facts, the bars' section names, panel labels are sentence case at normal tracking (column names 12px / 600, fact labels 11px, section names
  15px bold ink in the body face — `.svsecname` included). (2) **Controls**: 4px corners on every button, pill, tab and page number, 6px on
  cards, menus and the popup card (the 999px / 16-24px of the warm pass are gone); the Leaderboard's Hitters / SP / RP is one segmented control
  outlined in light blue, the picked one filled. (3) **Light-blue bands with the red stripe** (`--band2` = `--accent-2`): the site header (nav
  words white, the current page underlined white, the search white-edged), the Leaderboard's column-name row (white names, the sorted one
  underlined in ink; the Result / Process band row is hidden) and the card's band (white name / year / bio / facts, the Filters and Raw buttons
  white-outlined on it). (4) **Rows**: names 15px / 600 in the body face, the team line 12px ink-2, no banding (a hairline between rows),
  numbers right-aligned in tabular figures; the sorted nERA keeps its big condensed colour. (5) **Commas, not interpuncts**: "MIL, SP, RHP" /
  "Age 24, 6-4, 197" on the card (`fillBio`, the `.mline`), "MIL, SP, 174.2 IP" on the rows (the `::before` separators), "SP filters (1)" on a
  phone's button. (6) **Facts** as a six-column grid with hairline dividers on the band. The percentile bars are untouched. Dark mode keeps
  the Titans dark tokens; the bands read `--accent-2` there too.
* **Quieter rows, the bands kept (Sean, 6 Oct 2026: "the font and spacing or lack thereof just feels very busy to me, and also
  please keep the banded rows")**: the less-slop pass's two no-banding rules are gone (the even rows are ink at 4% on the ground again,
  no hairline between rows), and the block at the end of `styles.css` ("quieter rows") calms the Leaderboard's type: names 15px / 500
  (14.5 on a phone) in the body face, the team line one 11.5px muted line ("HOU, DH, OF, 691 PA" — `display: block` with inline children
  and no right margin, so the commas sit tight; it ellipsises instead of wrapping), the numbers 13px / 400 with 10px of right padding,
  the sorted headline 18px / 700, column names 11.5px / 500, the rank muted at 11px, rows 52px on a desktop / 48 on a phone. The
  light-blue bands, the red stripe, the 4px controls and the comma separators of the less-slop pass stay.
* **Names over values, Carolina blue, IP / PA for the rank, two-line names (Sean, 6 Oct 2026: "make it so the column headers are in line
  with the values", "change the blue to a bit of a lighter shade like maybe the unc blue", "get rid of the ranking ... put innings pitched
  there and then have the player column just be their name with their first name on the first row and last name on the second row")**:
  (1) the Leaderboard's column names and value cells are both **centred** with no side padding (the names had been right-aligned against the
  cell's padding while the digits sat centred); the Player name stays left (`.h.left`). (2) The `titans` scheme's blue is **Carolina blue
  `#7bafd4`** in place of Titans' `#4b92db` — accent, accent-2 (the bands), buttons, tab fill, the wash — light and dark; white type on it as
  before, type stays navy. (3) **On the Leaderboard / Recent** (`onePage()`) the line under the name is **"SP · 174.2 IP"** — positions, a thin light middle
  dot (`\00a0\00b7\00a0`, weight 300 at 70%, the Leaderboard-only `::before` at the end of `styles.css`), playing time; the team is the
  name's tooltip (Sean, from his screenshot: "go back to this with the rank and then only have under the player name the position and the
  IP/PA ... like 'SP • 134.1 IP' but make the dot obviously thinner"). Two versions lasted an hour each before it: the rank column replaced by
  his IP / PA with the name split first over last, then on one line — both undone; Rankings / Draft board keep the team first. A sorted-column
  fill Savant's way (every sorted column a full-height coloured cell at the ordinary digit size) was built the same hour and **not shipped** —
  Sean: "scratch that I like how it currently is" (the big coloured headline value).
* **The phone band tightened (Sean, 6 Oct 2026, from Sale's card: "make it so the bottom stats on the header are more spaced out and center
  aligned ... put the raw stuff button next to the filters button and ... move the bottom stats up and make the header's height a bit
  less")**: on a phone Filters ▾ and Raw ▾ sit side by side (84px each) on the year's line, right of the year (`.phctl` absolute at top 28px,
  `.pthd` padded 180px on the right; the bio lines run full width under them), the year block has no minimum height, and the facts row runs
  into the plate's 58px right padding (`margin-right: −46px`) so it spans the band, each fact centred in an equal share — `grid-auto-flow:
  column` with `1fr` auto columns on both layouts, so five hitter facts or six pitcher facts split evenly (a desktop's five had left a blank
  sixth). Band 174 → 165px on a 390px phone. The block at the end of `styles.css`.
* **Filters over Raw in the corner, lower (Sean, 7 Oct 2026: "put the filters button where the raw stuff button is and then put the raw stuff
  button below the filters button and move them both down slightly so they aren't directly hugging the exit button")**: on a phone `.phctl` is a
  column again at the band's right edge (Filters ▾ over Raw ▾, 84px each), 48px down from the plate's top so there is air under the ×; the year /
  bio block keeps 96px of right padding and an 84px minimum height so the facts row clears Raw. The side-by-side row of the entry above is history.
* **The sorted column's name lit, red-ruled, every sorted column bold (Sean, 7 Oct 2026: "make the navy underline on the highlighted column be red
  and maybe make it highlight the whole box of the stat that is being highlighted and bold the text of that stat ... make them all bold just like
  nERA does")**: `#colhead .h[aria-sort]` / `.sorted` is white at 22% on the blue band, bold, with a 3px `--stripe-line` red rule (the ink rule of
  the less-slop pass is overridden); `.pct.hot` / `.score.hot` (and `.sorted`) digits are 700 on both layouts — the quieter-rows 400 had taken the
  bold off every sorted column but the headline. The block at the end of `styles.css`.
* **Filters and Raw: white, black type, a red square outline (Sean, 7 Oct 2026: after a preview with light-blue text, "black text on the white
  button with a red border for raw and filters"; "hard edges not soft")**: the card's two corner buttons on both layouts — `#ffffff` ground,
  `#111111` type at 600, a 1.5px `--stripe-line` red border, no radius (the inner `.segbtn` of the Raw `.seg` has no border of its own). The block
  at the end of `styles.css`.
* **The level picker beside the year on a phone (Sean, 7 Oct 2026, Brandyn Garcia's card: "players who played at multiple levels and show the
  level on the card have it go below the year, make it right next to the year")**: the phone's `.pthd` no longer wraps and carries no right padding
  of its own (the corner buttons start below it; the bio lines keep the 96px), and the level select's `.tsl` is 20px against the year's 27 so
  "2026 ▾ MLB ▾" fits before the buttons at 390px. The block at the end of `styles.css`.
* **The list stays put under a card on a phone (Sean, 7 Oct 2026: "when I'm on the leaderboard and select a player card the leaderboard jumps
  back to the top while I'm on the player card and then when I exit it jumps back to where I was")**: the phone rule that shows the page under a
  popup card (`body.modal-open.cardpop main { display: block }`, undoing the plain modal's `display: none`) had turned the list pages' flex
  standing card into a block, so the rows' box grew to every row (no scroll position to keep) and sprang back on close. Those pages
  (Leaderboard / Recent / Rankings / Draft board / Pitching+ board / Claude rankings / Mock / Planner) keep `main.wrap` as flex under a card
  (the rule right after it in `styles.css`), and `render()` puts the noted list scroll back when a card opens as well as when it closes, so
  nothing moves either way. Headless: the rows' box reads 498 before, under and after a card.
* **A shorter phone band (Sean, 7 Oct 2026: "get rid of the lines that separate the stats at the bottom of the players header ... move that part up
  a bit and clear more header space ... move the raw and filters buttons back up vertically a bit if necessary")**: no rule over the facts row and
  no dividers between the facts, the row 2px under the bio, the corner buttons at 36px from the plate's top, the year / bio block 68px at least,
  8px of bottom padding. Band 182 → 152px on a 390px phone. The block at the end of `styles.css`.
* **The facts' top rule back; Raw / Stuff inside Filters (Sean, 7 Oct 2026: "put back the border on top of the stats we don't need the one in
  between them, and let's move raw vs stuff to the filters buttons")**: the phone's facts row has its hairline over it again (no dividers); the
  corner holds **Filters alone** — `playerHead` no longer builds the Raw ▾ dropdown, it builds a Raw / Stuff `.seg` (`sideSeg`) and puts it at the
  top of the Filters window under a "Raw / Stuff" caption (`.phtwo.phside2`, after a two-way player's Hitting / Pitching switch), the pressed side
  filled with `--btn`. Picking a side still sets `state.cardSide` and re-renders. Both layouts.
* **The filter chips under the Filters button (Sean, 7 Oct 2026, Devers's last-100-PA card: "that filter description box below the filter button
  not where it is now")**: `playerHead` moves the `.mrank` chip row (`.fchip` ×) into the `.phctl` corner under Filters (`.mrank.inctl`,
  right-aligned, the chips white with a red outline like the button) instead of leaving it as a row over the facts; the small `.phview` name
  only shows for a view with no chips. Both layouts.
* **The facts' dividers back; the bio's second line is height · weight · age (Sean, 7 Oct 2026: "make it so the lines in between the stats at the
  bottom come back and get rid of their age saying age just have it be their age and have the age come after height and weight and have a • in
  between")**: the phone's facts have their hairline dividers again (the top rule stayed), and `fillBio`'s second line reads "6-4 · 195 · 36" —
  a thin middle dot between, no "Age" word, the age last. A star removal / age-beside-the-name version was started and withdrawn the same hour.
* **Dots through the whole bio, both lines one size (Sean, 7 Oct 2026: "between any part of the bio that is different have a • between instead of a
  comma. And have the second row be the same size font as the first")**: the card's bio reads "PHI · SP · RHP" over "6-4 · 195 · 36" — `mline`
  and `fillBio` join with a thin middle dot, not a comma (the Leaderboard rows keep their commas), and `.hbio2` inherits the first line's size and
  weight (13px / 500; 12px on a phone). The block at the end of `styles.css`.
* **Filters as a word, not a button (Sean, 7 Oct 2026: "making the filters thing not a button anymore but just it says filters with the arrow in
  white and then brings the drop down box for them")**: the card's corner Filters control is plain white "Filters ▾" text on the band (14px / 600,
  no ground, border or shadow; underlined while the window is open) — the block at the end of `styles.css` on the `.phfiltseg` / `.phfilt`
  rules; the window it opens and the chips under it (white, red outline) are unchanged. Both layouts.
* **No note under the Mix tab's table (Sean, 7 Oct 2026, from Lowe's card: "I don't need all this text here at the bottom")**: `renderMixTab`'s
  "Each bar: where his share …" paragraph is gone; the table and the Mix wOBA row are unchanged.
* **Bigger Filters, Raw ▾ as a word beside it, one bio colour, red card tabs (Sean, 7 Oct 2026: "make the filters word be bigger and also take
  the stuff and raw out of filters and do the same thing with it, also make the rhp and b/t r/l the same color as the other bio stuff";
  "make the bottom page tabs/buttons be red text bold like in the leaderboard red bold text and give it a red outline for the button too")**:
  the corner's Filters ▾ is 17px; **Raw ▾ / Stuff ▾** is a white word under it again (`playerHead`: `.phsidebtn` in a `.seg.phfiltseg.phsideseg`,
  the pick list hung by `ddList` — the Filters window no longer holds a Raw / Stuff segment; the `.phside2` CSS is unused); every part of the
  bio (`.mlinein`, `.hbio.inline`, `.hbio2`) is `--onband-dim` at 400; the card's tab strip (`.btabs .btab`) is white with red (`--stripe-line`)
  bold text and a 1.5px red square outline, the picked tab filled red with white text. The block at the end of `styles.css`.
* **The card's tabs blue (Sean, 7 Oct 2026: "make the tab buttons at the bottom blue with bold white text with a red outline")**: `.btabs .btab` is
  the scheme's light blue (`--accent-2`) with bold white text and the 1.5px red square outline; the picked tab is filled navy (`--ink`) so it still
  reads as picked. The block at the end of `styles.css` (the red-text version of the entry above lasted minutes).
* **Filters 21px, Raw ▾ under it on both layouts, the bio solid white (Sean, 7 Oct 2026: "make it so filters is bigger text and again but the raw
  stuff button below it and then make the bio stuff not translucent white")**: the corner's Filters ▾ is 21px (`!important` — the warm pass's
  14px button rule had held it) over a 16px Raw ▾ (`.phtog` is a right-aligned column on a desktop too), and every bio line is `#ffffff`, not
  `--onband-dim`. The block at the end of `styles.css`.
* **The card's tabs in the lit column name's dress (Sean, 7 Oct 2026, from a crop of the Leaderboard's sorted column name: "make the tab buttons
  look like this but obviously extend the red outline all the way around")**: `.btabs .btab` is the blue band with bold white text and a 3px red
  (`--stripe-line`) outline on every side; the picked tab carries the same 22% white wash the lit column name does (`color-mix`). The navy-picked
  version of the entry above is history. The block at the end of `styles.css`.
* **Raw ▾ at Filters' size; "Age 36 · 6-4 · 195" (Sean, 7 Oct 2026: "for pitchers make the raw button the same size as filters", "put the players
  age before their height and weight and add in the word Age again")**: the corner's Raw ▾ is 21px like Filters ▾, and `fillBio`'s second line
  leads with "Age N" before height · weight.
* **Filters ▾ and Raw ▾ both 16px (Sean, 7 Oct 2026: "make the filters and raw buttons the size that the raw button was prior to me asking you to
  change its size")**: the corner's two words share the 16px Raw ▾ had before PR #440. The block at the end of `styles.css`.
* **The card's tabs plain again (Sean, 7 Oct 2026: "make the bottom buttons at the player page card back to just the navy outline white color with
  navy text and no bold")**: `.btabs .btab` is white with a 1px navy (`--ink`) outline, 4px corners and navy text at weight 400; the picked tab is
  the scheme's light-blue button fill with white text. The weight needed an id-anchored rule (`:is(#modal, #xboard) .btabs .btab`) because the
  warm pass's 600-weight control rule carries `#colhead .h` inside its `:is()`, which gives the whole rule id specificity. The blue / red-outlined
  tabs of the entries above are history. The block at the end of `styles.css`.
* **The sorted column on a desktop is the value in its colour (Sean, 7 Oct 2026: "on desktop version ... the highlighted column shows the stat
  in red and not this heat map thingy", "basically what desktop currently does for nERA")**: every sorted column on a desktop's Leaderboard /
  Recent draws like the nERA headline — a clear ground, the value 19px bold in the condensed face in its percentile colour (`--heat`, which
  `paint()` sets on every cell) — instead of the filled cell with its 8px corners; the phone had this since the warm pass. The block at the end
  of `styles.css`.
* **The frozen Rk / Player header cells opaque again (Sean, 7 Oct 2026, scrolled sideways on a desktop: "Year" slid under "Player")**: the
  light-blue band pass had made every column-name cell transparent, so the sliding names drew through the two sticky ones. They carry the band
  colour (`--band2`) and `z-index: 3` now — the block at the end of `styles.css`.
* **Home, design A (Sean, 7 Oct 2026, from the Home Page Designs canvas — five mocks, three desktop and two phone: "I like design A")**: `renderHome`
  leads with **Last game day** as one full-width card (`.hcard.hlead`, `.hbig` rows: a round headshot, the name 20px in the condensed face, a line of
  what he did that day — team · H-AB · HR · BB · K · barrels · max EV for a hitter, team · IP · ER · K · BB · whiff% for a start — and the value 26px in
  its percentile colour: xwOBA against the season's 300+ PA hitters, Pitching+ against the 100+ IP pitchers' season grades, `heat` → `--heat` + class
  `heat`), five rows a side (four on a phone), then three compact cards in the `.hgrid`: **2026 leaders** (5 by xwOBA over 4 by nERA, stacked),
  **Trending** (last 100 PA / last 50 IP, the same shape) and **2027 starters** (9 rows); the compact lists' values are 17px condensed and coloured the
  same way. The `two()` side-by-side columns are only in the lead card now. CSS at the end of `styles.css`; the lead rows need `grid-area: auto` on
  the name / value because the `.hlist` rules pin `.hval` to a grid area the lead rows don't have.
* **Movers in place of the 2027 starters on home (Sean, 7 Oct 2026: "instead of the Claude rankings could you add the movers thing that you have in
  C")**: the third compact card is **Movers** — the biggest percentile jumps over the last 30 days (`win30`: from = the last game day − 29) against
  the full season; hitters by xwOBA (75+ PA in the window, placed among the window's 75+ PA hitters; the season percentile among the 300+ PA pool),
  pitchers by nERA (20+ IP in the window among the window's 20+ IP pitchers; the season one among 100+ IP), five and four rows sorted by the gain,
  each a "was → now" pair of pills (`.hpill`, the now pill in its percentile colour) with "team · his window number over N PA / IP" under the name
  (`.hmovers`); "Leaderboard →" opens the Leaderboard on that window. The 2027 starters card is gone from home (the Claude rankings page is still
  under Fantasy). The card waits for days.js like Trending does.
* **Every home list in the lead card's dress, four a list (Sean, 7 Oct 2026: "make all of the tables in this format where it shows the player
  headshot", "show the top 4 for each, instead of the current 5 for hitters one and 3 for pitchers")**: `list()` and the Movers' `mlist` build
  `.hbig` rows like the lead card's — headshot, the name in the condensed face, team (and the window line) under it, the value or the "was → now"
  pills at the right — so no `.hlist` is drawn on home any more (its CSS stays); `NH = NP = 4` for the leaders, Trending and Movers (the lead card
  keeps five / four). CSS at the end of `styles.css`.
* **The band tidied, the star feature off the site (Sean, 7 Oct 2026, from Reynolds's card: "5 is good with me and 3 and 4 as well and also get rid
  of the star feature across the site that's not needed anymore")**: the filter chip under Filters is quiet — white, a thin `--onband-line` edge, ink
  text, a muted × (`.phctl .mrank.inctl .fchip`); on a phone Filters ▾ / Raw ▾ sit level with the × (`.phctl` at `top: 8px; right: 52px`, the × at
  8px / 8px) and the headshot is 60px (was 74); **no stars** — `playerHead` removes the card's ☆ / ★, the lists draw no row star, `#rankstars` /
  `#draftstars` are hidden with `state.starOnly` false, the Weekly Planner is always Everyone (its Starred / Everyone pill is gone, `pw.scope` forced
  to `all`), and `.staricon` / `.rowstar` are `display: none`. `state.stars` and `SYNC_KEYS`' `stars` stay (saved data, harmless). The block at the end
  of `styles.css`.
* **The Pitching+ board in the Leaderboard's dress (Sean, 7 Oct 2026: "make the pitching+ table look exactly like the leaderboards one")**: the
  block at the end of `styles.css`, every selector anchored on `#pitchboard` (the warm pass's `:is()` rules carry `#colhead` / `#bscroll`, so a
  class-only rule loses to them whatever its root count): the column names on the blue band (`--band2`, white, 11.5px / 500, 40px tall) with the
  sorted one lit (white at 22%, bold, the 3px red rule) like `#colhead`; rows 52px (48 on a phone) banded ink-at-4% on the ground with no cell
  rules, no frame or radius round the rows' box, no divider after the sticky Pitcher column; names 15px / 500 in the body face over the muted
  "PHI · RP · LHP" line; numbers 13px / 400 tabular; the **sorted + column** draws like a Leaderboard's sorted column — the value 19px bold
  condensed in its percentile colour on a clear ground (`plus()` in `renderPitchBoard` gives the sorted cell class `hot` and `--heat` instead
  of a fill; "Colour: all" still fills the other + cells), and `td.plus` loses the softer-edges 8px radius there (it had turned the banded cells
  into pills).
* **The Pitching+ model's five fixes (Sean, 7 Oct 2026, after "are there any improvements that can be made to the pitching+ model": "Ok do all
  of that"; scratch `pmodel.js` on the season files 2020-26)**: (1) **the season's level** — the fixed models have no season input and read a whole
  year hot or cold (2026 +2.1 whiff points / +1.6 GB even trained through it, 2020-21 −1.1): `xLevel()` in `app.js` is the league's actual −
  expected gap per dataset on the same pitches (20+ BF pitchers' arsenal rows, swing- / ball-in-play- / contact-weighted, 2,000+ needed; both
  families, GB / PU and the foul chance too), and `pitchRates` / `stuffRates` / `foulChance` are wrappers that put it on the raw sums
  (`pitchRatesRaw` …), `xAdj(r)` puts it on an arsenal row — the board, the Pitching+ tab's rows and `seasonPitches` go through it — so every
  expected rate shown, and everything downstream (nwhf / ngb / npu / nmix / xks / xnERA / xStrikeout / the Stuff side of the card), sits on the
  season's actual league; the grades (Pitching+ / Stuff+ / Location+) cancel the level by construction and don't move. Wheeler 2026 xWhiff 30.7 →
  28.7 against 30.9. The build side: `stuff_features` now carries **`season`** (year − 2020) and **`relsd`** (release-point spread per pitcher ×
  season × pitch type, feet) in every model, so after the next retrain the level follows the year itself (an unseen season scores at the last
  one's). (2) **Location+ shrunk by pitches** — per pitch, `LOC_K` 70: the location delta × n / (n + 70) in `xAdj` (and the board / tab / season
  rows), since a pitch's Pitching+ repeated year to year at r .66 on 5-50 pitches against Stuff+'s .89 (the spots were the noise; .92 at 400+);
  the pitcher's grade is untouched. Alvarado's cutter (365) Loc+ 114 → 112. (3) **The fair whiff gap** — `wgap` (Whiff vs exp., a column again
  via `LB_EXTRA_P`) is his Whiff% minus the expected rate stretched to the real spread (`sorted.calP`'s centre and ratio — expected sd was 0.80
  of actual every season, so the top whiff pitchers always read "over"); `xe(i)` in the pool's PK block, `xe0` in `statsFor`. (4) **A blended
  forecast** — **`pjwhf`** Proj. Whiff% = the average of his actual and that stretched expected rate (next season r .76-.81 vs .74-.76 for
  either alone, 2021-26 pairs): `NEXT_KEYS`, `SIDE_P`, `LB_EXTRA_P`, `SHORT`, glossary. (5) **New inputs for the next retrain** — besides
  `season` / `relsd`, `seq_features` → `STUFF_SEQ` (`pv_same`, `pv_dvelo`, `pv_dloc`: the pitch before in the plate appearance — same type, the
  velo gap, how far the spot moved) in the **location family only** (`lcols` / `lbcols`: whiff_loc, bb_loc, foul_loc; Stuff+ stays the pitch
  alone); `pitch_number` joins `COLS`, `game_pk` / `at_bat_number` / `pitch_number` join `STUFF_TRAIN`; NaN on a PA's first pitch or a frame
  without the numbering (the minors). Catcher framing was left out — the catcher's id isn't in the frames. The whole training path was run on a
  synthetic 16,000-pitch frame here (scratch `synth_train.py`): every model trains with the new columns and a frame without `pitch_number`
  still scores. **Needs Actions → Train Stuff+ models with `through=2026`** then the rescore it runs — dispatched after the 2020-25 rescore of
  the same day (which carries the per-pitch `cstr` / `xcstr` to past seasons for the xCalled pairs). Until it lands the app-side four are live
  and the models are the 6 Oct ones.
* **EV by batted-ball type; FB% and LD% in Air%'s place (Sean, 7 Oct 2026: "in batted ball quality could we add a percentile bar that shows avg
  ev on fly balls, avg ev on line drives, and avg ev on gbs", "in batted ball distribution replace air % with two bars one for fly ball % and one
  for line drive %"; asked with Aranda in mind — "did arandas ev by batted ball type change at all? or did he just get lucky and hit a ton of LDs
  last year")**: **build** — `pitch_flags` splits the EV-eligible balls (tracked, no bunt) by the stringer's type into `evfbs / evfbn / evlds /
  evldn / evgbs / evgbn` (sums and counts), `hitter_metrics` → `EV_FB / EV_LD / EV_GB`, `HITTER_METRICS` **`evfb / evld / evgb`** ("EV on FB / LD /
  GB", so they're Leaderboard columns too), `HITTER_CARD`'s Batted-ball quality group carries them after Avg EV, and the six sums are appended to
  `HITTER_DAY` (the day aggregation guards a frame without the flags; `pack` keeps the sums' decimals) so a window / split re-derives them. **App** —
  `V()` re-derives `evfb / evld / evgb` from the day sums (null on a file built before them); `PCT_COLS_H` Batted-Ball Quality = Avg EV · **EV on
  FB · EV on LD · EV on GB** · Barrel% · Bat Speed · Hard-Hit% · 90th% EV · Max EV, and Batted-Ball Distribution = **FB% · LD%** · Popup% · GB% ·
  Pull Air% · Mix wOBA — `BB_DIST` (the group the app draws "everywhere", which is also what puts the keys in the pool's metric list: the Air%
  fold-out that had held FB% / LD% is deleted at load, so without this the two rows silently drew nothing) is FB% / LD% / Popup% / GB% / Pull Air%;
  Air% stays a Leaderboard column; labels (`OUTCOME_LABEL`, `SHORT`), glossary (`evfb / evld / evgb / fb / ld`), `NEEDS_EV`. Until a build
  carries the sums the three EV rows don't draw (a key with no value is skipped) — a `steps=mlb` run was dispatched after the merge for 2026,
  past seasons at the next rescore. **Why LD% is the noise** (scratch `aranda.js`, 300+ PA hitters, consecutive seasons 2021-26, n 994): year to year
  LD% r .33 against FB% .72, GB% .74, Avg EV .78, EV90 .89, Brl% .79, HH% .80, BABIP .39, wOBA .46; the top-20 LD% hitters each season drop ~3.5-4.5
  LD points the next year (29.5 → 26 against a 24 league) and ~.02 of wOBA. Aranda: 2025 LD% 30.5 (99th), BABIP .409 / xBABIP .382, wOBA .386, EV
  93.0 (94th), HH% 54.1 (96th), EV90 106.9; 2026 LD% 27.5 (still 92nd), BABIP .340 / xBABIP .323, wOBA .349, EV 91.1 (84th), HH% 45.9 (80th),
  EV90 104.0 (47th) — the line-drive rate came down as it does, and the contact itself got softer with it. EV by type for 2025 needs the rescore.
* **EV allowed by batted-ball type on the pitcher card (Sean, 7 Oct 2026: "Can you add the gb fb and LD exit velo to the batted ball section")**:
  the hitters' EV on FB / LD / GB from the pitcher's side. **Build**: `pitch_flags`' six sums serve both sides; `pitcher_metrics` → `EV_FB /
  EV_LD / EV_GB` (nan on a frame without the flags); `build_pitchers` → `m.evfb / evld / evgb` (a column the frame lacks reads None);
  `PITCHER_CARD`'s Batted ball group carries the three (lower is better for a pitcher — the defs ride in `meta.pitcherCard`, so the card needs
  the new `data.js` before the rows draw); `PITCHER_DAY` gains `evfbs evfbn evlds evldn evgbs evgbn` (appended, the day agg guarded) so a window /
  split re-derives them. **App**: the pitcher `V()` branch re-derives the three from the day sums (null on a file built before them);
  `PCT_COLS_P` Batted Ball = GB% · Popup% · Mix wOBA · **EV on GB · EV on FB · EV on LD**, and `PCT_COLS_PS` the same three actual rows after
  xGB% / xPU% / Mix xwOBA (no model prices exit velocity, so the Stuff side shows his own, like Command's strike rates); the glossary entries read on
  both sides. Checked on a synthetic Statcast frame through `pitch_flags` → `pitcher_metrics` → `daily` → `build_pitchers` (scratch `synth_pev.py`:
  the day rows re-derive the season numbers, a frame without the flags still builds) and headless on Wheeler's card with a hand-patched `data.js`
  (both sides draw the rows; a window drops them without error until `days.js` carries the sums). `steps=mlb` dispatched after the merge; past
  seasons at the next rescore. The card's right column runs 10 rows to the left's 7 now.
* **EV by batted-ball type moves to the Mix tab; Air% back; the Mix tab is a table (Sean, 8 Oct 2026: "go back to not having avg ev by batted
  ball type and also just have air % / But in the batted ball mix section let's add those in there / make the batted ball mix tab be a table where it
  shows the batted ball types in the way it does now and sorts them or orders them by wOBA and then have the players percentage of batted balls that
  are that type in one column and then their avg EV in another and for each of them have them be heat mapped but don't do like a circle one just make
  the text bolded and heat mapped color wise")**: the two card entries above are history on the cards — `PCT_COLS_H` Batted-Ball Quality is Avg EV ·
  Barrel% · Bat Speed · Hard-Hit% · 90th% EV · Max EV and Distribution is Air% · Popup% · GB% · Pull Air% · Mix wOBA again (`BB_DIST` and the build's
  `HITTER_CARD` groups as before 7 Oct), and the pitcher card's Batted Ball is GB% · Popup% · Mix wOBA (`PCT_COLS_P` / `_PS`); `evfb / evld / evgb`
  stay built and stay Leaderboard columns on both sides (`HITTER_METRICS`, `PITCHER_CARD`'s Batted ball group). **The Mix tab** (`renderMixTab`) is a
  table in the card-table dress (`table.ubt.mixt`; CSS at the end of `styles.css`): a row per bucket, dearest first — Lg wOBA (the dataset's value
  for that kind of ball), **Share** (his balls in play in it) and **Avg EV** (his exit velocity on them) — the share and the EV in bold type coloured
  by his percentile among the pool's qualifiers (`pctStyle(pct).bg` as the text colour, no chips, bars or bubbles; the share's direction by the
  bucket's value against the league's per-ball wOBA, as the bars had it; EV higher = better; an EV on under 5 balls stays uncoloured, the pool's
  reference needs 20), then the Mix wOBA foot row (value coloured by its percentile, the ordinal beside it). **Build**: `pitch_flags` gives every
  ball its Mix bucket as a code (`mixc`, the `MIX_COLS` index, −1 outside the mix), `hitter_metrics` → `MXS<i> / MXN<i>` (EV sum and tracked
  balls per bucket), `build_hitters` → **`ctx.mixev`** = `[[n, avg EV] | null]` in `MIX_COLS` order, and `HITTER_DAY` gains **`evbk`** — a list
  beside `evs` with each exit velocity's bucket (~0.5 MB on days.js, against 16 sum fields at ~5 MB) — so `V()` re-derives `ctx.mixev` in a window or
  split (`hasBk`; the sums skip the list field, as does `build_trends.py`). A file built before it reads "–" in the EV column (a window on this
  season until the next build, past seasons until a rescore). Checked on a synthetic frame (scratch `synth_mix.py`: the day rows re-derive
  `ctx.mixev`, a frame without `mixc` still builds) and headless on Aranda's card with a hand-patched `data.js` (scratch `patch_mixev.py` / `mix.js`:
  the table, the colours, the window's "–", Wheeler's three Batted Ball rows). `steps=mlb` dispatched after the merge. The 7 Oct Savant pull for
  Aranda stands (2025 EV on LD 96.5 / FB 94.3 / GB 91.0; 2026 95.8 / 92.6 / 86.7).
* **The bars Mix tab back, with Avg EV by type under it (Sean, 8 Oct 2026, an hour later: "go back to the prior percentile bar batted ball mix
  table / And then below it can you just show avg ev by FB LD and GB")**: `renderMixTab` is the grid of the day before again (bucket · percentile
  bar · share · Lg wOBA chip, dearest first, the Mix wOBA line) and under a divider an **Avg EV** block — Fly balls · Line drives · Ground balls,
  each his percentile bar among the pool's qualifiers (`st.pct.evfb / evld / evgb`, else placed among `pl.ref`), his EV and the league's mean
  (`.mv.lg`) — from `m.evfb / evld / evgb` (a window or split re-derives them from the day sums; no block on a file built before 7 Oct 2026).
  The table of PR #453 and its CSS are gone; its build side (`mixc`, `ctx.mixev`, the day rows' `evbk` list, ~0.5 MB) stays built and unread —
  strip it at a future trim of `days.js`. Aranda 2026: FB 92.6 (54th) · LD 95.8 (79th) · GB 86.7 (62nd) against 92.1 / 93.9 / 86.0.
* **His page from the lists; the Baseball-Reference band and season table (Sean, 8 Oct 2026, from the Player Page Designs canvas — "that is perfect
  implement that", "make it so the bottom tabs at each player card page are still there at the bottom")**: a name on the Leaderboard / Recent, Rankings,
  the Draft board, the Pitching+ board, Fantasy, home and the Claude rankings goes to **his page** (`openPlayer(p, { ds, win, split, tab })` →
  `#player/<id>`, the list's window and split carried over) instead of popping a card up; `markBack()` notes the list page, its scroll and its rows'
  box, and the page's **‹ Back to leaderboard** button (`goBack`; `backRestore` is read at the end of `render()`) puts the list back exactly as it was
  left. The page (`playerView` with `page: true`, drawn straight into `#xboard` — no modal, no frame; `showPageCard` is unused) is **`pageHead`**: the
  site's band full width with B-Ref's bio — the photo in a tile, the name, Position(s) (`POS_WORD`), Bats • Throws (only the hands the data knows),
  height and weight with the metric in brackets, Born with the age (MLB's record carries `born / city / debut / full / nick` now; `bio()` sets `false`
  when the fetch fails, so the page stops saying Loading), Team (a link that filters the Leaderboard by his team), a **More bio, draft info ▾** fold
  (full name, nickname, birthplace, drafted, debut; `bioMore`), the controls on the band's top line (Back, the season picker, Filters ▾ / Raw ▾ —
  `filtersTog` / `filtersWindow`, pulled out of `playerHead` so both bands share them; the window hangs under whichever Filters button is on screen —
  and the filter chips, `viewChips`), and the **Summary** line at the band's foot (`summaryBlock`: this season and his career — hitters wOBA · xwOBA |
  PA · AB · H · HR | R · RBI · SB | BA · OBP · SLG · OPS, pitchers nERA · ERA | W · L · G · GS · IP | H · HR · BB · K | WHIP · K% · BB% · K-BB%; the band
  says the full season whatever the card's filters; a phone drops the `.pbx` columns; a career nERA isn't built, so it reads "–"). Then
  **`seasonBlock`**, B-Ref's Standard batting / pitching table in the site's dress (`.sbt`: gridlines, the column names on the light-blue band, Season /
  Age / Team frozen at the left with a heavier rule, the current season tinted, **bold = his career best in that column** (100+ PA / BF seasons — the
  site has no league leaders or All-Star flags, so not B-Ref's bold / ★), the totals N Yrs · 162 Game Avg (a pitcher's per 162 team games, 60 for 2020)
  · each club (a traded year's clubs from career.js's HT / PT rows) · each league (`AL_TEAMS`) in grey-banded groups; an **In Split** row under the
  current season when a date filter or split is on — the official line from the fantasy game logs (`fViewLine`) with the view's wOBA / xwOBA (pitchers:
  FIP, Whiff%, Strike%, GB% from `V(p).m`); **Show minors** interleaves the minor-league lines with a Lev column (`sbMinors`); a phone shows the last
  three seasons until **All N seasons ▾** (`sbAll`, sticky inside the wide cell); Glossary opens the glossary), the percentile bars (`.ppage.pageflow`,
  natural height, the page's width) and the tabs (`BTABS` is Fantasy alone — Season Stats is the table now — and the strip opens closed). **A phone's
  band condenses** once scrolled (`condensedBar` → `.phcond`, a fixed bar `condSync` shows while `.pagehead` is off the top; the site header is static
  on a phone's player page): Back · the year · Filters ▾, the name, position • bats • throws, this season's wOBA · xwOBA · BA · OBP · SLG · OPS
  (pitchers nERA · ERA · K% · BB% · K-BB%). `hist/career.js` carries the **directional xwOBA** per season now (`build_career.py` writes `xwoba_dir`;
  the file was patched in place the same day — 7,367 rows). Still popups: the Mock Draft room and the Pitching+ board's spring cards (`renderModal`).
  Not built (B-Ref has them): the Postseason switch over the table and the Standard / Advanced column-set pills — per-season site stats beyond what
  career.js carries would need the season files. CSS: the block at the end of `styles.css` (six roots, over every earlier pass).
* **Back only from a list (Sean, 8 Oct 2026, from Eldridge's page after a search: "could you get rid of the home button ... i just want the back to the
  leaderboard button if i selected the player while on a leaderboard page")**: `markBack()` notes a list page only (`BACK_MODES`: Leaderboard / Recent,
  Rankings, Draft board, Pitching+ board, Fantasy, Claude rankings, Planner, Eligibility) and clears `backAt` otherwise; the header search clears it too,
  and `backButton` draws nothing without one — no "‹ Home" on a searched page or one opened from home.
* **EV by batted-ball type vs xwOBAcon (Sean, 8 Oct 2026: "which one correlates best with xWOBACON")**: 300+ PA hitter-seasons 2023-26 (1,123; the
  seasons that carry `evfb / evld / evgb`), xwOBAcon = (xwOBA × PA − wBB × BB) / BBE: **EV on fly balls r .775** (next season's xwOBAcon .660), Avg EV .687
  (.577), EV on line drives .581 (.537), EV on ground balls .247 (.209); EV90 .716, Hard-Hit% .725, Barrel% .865. The three together add nothing over FB
  EV alone (R² .600 → .602); FB EV repeats year to year at r .755 (LD .683, GB .652, Avg EV .787).
* **The desktop's condensed band, the bars at their old width, no controls row without a Back (Sean, 8 Oct 2026: "i want the desktop version to
  have the same condensed header when i scroll down", "the percentile bars got longer than they were prior to this change, can you revert them back
  to the same size", "now that you got rid of the home button this blank space is not needed. Keep it for when the back to the leaderboard is
  needed but thats it")**: `condensedBar` draws on both layouts — a desktop's is one row (`.phcond.desk`: Back, the name over the position line,
  the season's six tiles, the year and Filters / Raw at the right) pinned under the sticky site header (`condSync` sets its `top` from
  `header.top`'s bottom; z-index 15 so the nav menus open over it), a phone's is the three-line bar as before at the top of the screen;
  `condAsk` runs on scroll and resize, and `playerView` calls `condSync()` right after appending the bar so a Filters window opened from the bar
  finds it shown — `place` hangs the window under the whole bar (`bt.closest(".phcond")`), not the button inside it. **The bars' box is the popup
  card's 860px again**, centred (`#xboard .ppage.pageflow { width: min(100%, var(--pbox-w)) }` — the full-width page had stretched each chart
  from 406 to 547px at 1300 wide). **No Back → no row**: `pageHead` gives the plate `nobk` when `backAt` is null on a desktop, and the controls
  (the year, Filters / Raw, the filter chips) sit absolutely in the band's top-right corner over its empty side, the photo and bio starting at the
  top (band 367 → 321px); a phone keeps the row, since its year and Filters are the row's two ends, now one line (the popup era's 96px right
  padding and 68px minimum on `.ptitle.pinline` are cleared under `.pbctl`). **A page opened from anywhere starts at the top**: `render()` scrolls
  to 0 when the player page's key (`state.x` type + id + ds, `pageKey`) differs from the last render's, not only on `pageOpened` — the search,
  a Similar name and the boards set the hash directly, and a page opened while scrolled down (the page used to be a popup) opened scrolled.
  **The Summary's first pair heat-mapped** (Sean, the same hour, from a crop of the Mix tab's Lg wOBA chips: "heat map these two like this"): wOBA
  and xwOBA (a pitcher's nERA, and xnERA on the Stuff side) on both the season and the Career rows are `.uchip.pbchip` pills — `paintBar` in the
  percentile colour among the **full season's** pool (`full(() => pool(g))`, `insertPct` on `pl.sorted.woba / xwd / nera / xnera`; the career value
  placed in the same pool, so a career .318 reads 43rd among this season's 300+ PA hitters), white digits with the Mix tab's faint shadow, the
  ordinal in the tooltip; a career nERA isn't built, so that cell stays "–".
* **EV on fly balls in Avg EV's place on the hitter bars (Sean, 8 Oct 2026: "on the hitter percentile bars then can we swap avg ev with fly ball
  ev")**: `PCT_COLS_H` Batted-Ball Quality = **EV on FB** · Barrel% · Bat Speed · Hard-Hit% · 90th% EV · Max EV (`evfb`, ranked by the pool since
  `meta.hitterMetrics` carries it; a file built before 7 Oct 2026 has no value, so the row is skipped there). Avg EV stays a Leaderboard column
  and in the build's card group; LD / GB EV stay on the Mix tab. The pick follows the finding above: FB EV tracks xwOBAcon at r .78 against Avg
  EV's .69 and repeats year to year nearly as well (.76 vs .79).
* **The condensed bar: a Career row, the pills, position codes (Sean, 8 Oct 2026, from Kurtz's desktop bar: "add one more row and have it be their
  career stats, and then heat map the woba and xwoba here", "make their position be the labels of like 1B, OF, DH, 2B, SS, etc")**: `condensedBar`'s
  tiles are the Summary block's own cells — a row-label tile first (the year over "Career", `.pctile.lab`), then per stat the label, the season's
  value and his career's (`.pcc`), the wOBA / xwOBA (nERA / xnERA) pills cloned over as `.pcchip` (a career nERA isn't built, so that cell is "–");
  every value row a fixed height (22px desktop / 18px phone) so pills and plain numbers line up; `.pctiles.two` adds the label column. The position
  line reads the codes (`playedLabel`: "DH, 1B • Bats: Left"), not the words. Both layouts; the desktop bar ~60 → ~82px, the phone's 141 → ~160.
* **The season table at B-Ref's dimensions, a Playoffs tab, the club rows folded (Sean, 8 Oct 2026, beside Trout's B-Ref page: "make it so the
  table fits on the entire page easily like this baseball reference one does ... the same dimensions as theirs does cause i like how theirs fits
  cleanly", "add in the postseason and regular season ability thing", "for the bottom of our table could you make only the career and 162 game avg
  ones show and then make the others show with a drop down arrow")**: `.sbt` is its own width (`width: auto`, the `.sbscroll` frame `max-content`
  hugging it, a phone's still the screen's width and scrolling), 13px cells 5px of padding wide and 28px tall, 12.5px column names 30px tall — the
  block at the end of `styles.css`. **Regular Season / Playoffs** (`sbKind`, `.sbtabs` / `.sbtab` on the table's top edge): the Playoffs view reads
  **`postLines(p)`** — MLB's official postseason lines fetched in the browser like the bio (`people/<id>/stats?stats=yearByYear&gameType=P&group=
  hitting|pitching`, `PSTATS` by type+id: null while loading, false on a failure, a traded October's clubs combined as TOT through `sbCombine`;
  `TEAM_BY_ID` inverts `TEAM_ID` for the codes) — the official columns only (no wOBA / xwOBA, FIP or the site's rates), an N Yrs row, no 162-game
  average, club rows, In Split row, bolding or minors; "Loading his postseason games…" / "No postseason games." / "Couldn't load…" notes. **The
  fold** (`sbMore`, `tr.sbmore`): under 162 Game Avg a "▸ By team and league" row; the per-club and per-league rows (and their grey gaps) draw only
  once it's opened. Headless with the Stats API mocked; the live call works like `bio()`'s (same host, CORS open).
* **The season table boxy like B-Ref, the column names centred, the totals rows on the band (Sean, 8 Oct 2026: "can you make it boxy like
  baseball reference and also center each column header and make the bottom totals rows blue as well")**: the block at the end of `styles.css` —
  the `.sbscroll` frame and the Regular Season / Playoffs tabs have square corners and a firmer edge (ink at 22%), the gridlines are ink at 16%,
  every column name is centred (Season / Age / Team included — `th.l` too), the frozen Team column ends in a 2px ink rule, and every totals row
  (`tr.tot`: N Yrs, 162 Game Avg, and the club / league rows under the fold) sits on the light-blue band (`--band2`) in bold white type with
  white separators, a 2px ink rule over the first; the grey gap rows are 6px of surface. Both layouts.
* **A phone's tabs in B-Ref's dress, every season on a phone, a Pos column (Sean, 8 Oct 2026, beside Trout's B-Ref page: "make the regular
  season and playoff button look like this", "get rid of the show all 8 seasons thing just make it show all seasons by default", "add a column
  to the end that shows all the positions they played that year")**: the phone's Regular Season / Playoffs tabs are a full-width strip in the
  table's frame (surface-2, the picked tab a 44px block in the button blue with white 16px type, the other plain words — the block at the end
  of `styles.css`); a phone lists every season (`sbAll`, the "All N seasons ▾" row and the `tr.sball` rules are gone); and the table ends in
  **Pos** — a hitter's every position that season, most games first, the games in the tooltip (OF for LF / CF / RF, DH included), a pitcher's
  SP / RP by his starts and relief outings (`posOf`; the totals and In Split rows blank, "–" where nothing is known). **Build**:
  `build_career.py` hydrates the API's `fielding` group too — `mlb_positions` turns its yearByYear rows into "OF:97,3B:45,DH:4,2B:3" per
  season (a traded year has a row per club per position and a combined row only for a position he played with both clubs: the combined row
  wins, the clubs' rows are summed otherwise) and appends it to every hitting row **after our numbers**; `minors()` fetches fielding with the
  minors lines, `minors_positions` keys them by season / level / club, `with_adv` appends them to the minors' hitting rows, and a per-player
  cache without the field is fetched once more. `rawLines` reads a row by **fixed index** now (season, team, the keys, two extra counts, our
  numbers, positions), so a field appended at the end moves nothing; `postLines` asks for `hitting,fielding` and folds the October positions
  the same way. Both files were patched in place the same day (scratch `patch_pos.py`: 17,039 of 17,073 MLB hitting rows and 51,112 of
  67,528 minors rows — the rest are pitchers' batting lines or seasons with no games in the field; career.js 3.3 → 3.5 MB, minors.js
  13.9 → 14.6 MB).
* **The hitters' season table is FanGraphs' dashboard (Sean, 8 Oct 2026, from Ohtani's FanGraphs table: "make it so these are the stats that the
  table shows, and include the line breaks as well")**: `SB_H` = G · PA · HR · R · RBI · SB | BB% · K% · ISO · BABIP | AVG · OBP · SLG · wOBA · xwOBA ·
  wRC+ | BsR | Off · Def · WAR, then Pos — a 2px rule after each group (`SB_BRK`, the group's last column `.ge`; the block at the end of `styles.css`).
  BB% / K% / ISO / BABIP come from the official counts (`sbVal`; the 162 Game Avg row takes its rates from the unscaled total, `l.rc`). **wRC+, BsR,
  Off, Def, WAR are FanGraphs' own**, served by MLB's Stats API `sabermetrics` stat (Off = batting + baseRunning, Def = fielding + positional; Ohtani
  2024 179 / 9.8 / 79.2 / −17.2 / 8.9, FanGraphs to the tenth — a few older seasons sit a tenth or a wRC+ point off FanGraphs' current page).
  `build_career.py` fetches one league-wide request per season (`sabr_season`, `stats?stats=sabermetrics&group=hitting&season=Y&playerPool=ALL`)
  and, for each traded season, the player's own split by club (`sabr_clubs`), cached in `.cache/sabr/` with the current season refetched every run;
  it appends `[wRC+, BsR, Off, Def, WAR, wOBA]` to every hitting row after the positions and to every `HT` club row. `rawLines` / the club parse
  read it as `c.sab`; `sbCombine` sums the runs and WAR and PA-weights wRC+ (a piece with PA but no numbers blanks the total). **wOBA** is the
  site's where the season is built, FanGraphs' before 2015 (`sbWoba`). Playoffs, minors and In Split rows show "–" for the FanGraphs five (the
  Playoffs view drops them). `hist/career.js` patched in place the same day (scratch `patch_sab.py`: every hitting row, all 2,677 club rows;
  3.5 → ~4 MB). Pitchers' table unchanged. Same hour: **Avg EV back on the hitter bars** in EV on FB's place (Sean: "swap fb EV with regular avg EV").
* **fWAR / bWAR first, wOBA / xwOBA and Sprint heat-mapped, HR/FB, % signs; the overnight build's stale checkout (Sean, 8 Oct 2026: "get rid of
  off and def and bsr ... war first ... label it as fWAR and then add in baseball references war ... bWAR", "put wOBA and xwOBA first and heat
  map them", "before babip and after iso ... hr/fb", "sprint speed where bsr was and heat map it ... stolen bases ... after sprint speed", "make
  the line breaks extend to the headers too", "for walk and k percentages ... add in the %")**: `SB_H` = fWAR | bWAR | wOBA xwOBA | G PA HR R RBI
  | BB% K% ISO HR/FB BABIP | AVG OBP SLG wRC+ | Sprint SB | Pos (WAR first and wOBA / xwOBA right after it, each its own group, since both were
  asked to lead); Off / Def / BsR are gone (still in `sab`). **wOBA, xwOBA and Sprint are pills** (`.sbchip`, `paintBar`) placed among that
  season's qualified hitters (300+ PA, 110 in 2020) from the career record (`sbPool(y)`); the totals rows among every qualified season 2015 on
  (`sbPool(0)`). Every rate in the season table (both sides) prints its % sign (`sbFmt`). The group rules run through the blue header and the
  totals rows in the ink. **Build**: `build_career.py` appends `[bWAR, sprint speed, fly balls]` to every hitting row after `sab` (index 23) and
  every `HT` club row (index 21) — bWAR from Baseball-Reference's `war_daily_bat.txt` summed per stint (`bref_war`, cached a day, `BREF_TEAM` maps
  its club codes; if it can't be fetched the last career.js's numbers carry over), sprint speed from our season files' `m.spd`, fly balls +
  popups from MLB's `yearByYearAdvanced` (hydrated with the people call; HR/FB = HR / that, so a sum reads right — a few points above FanGraphs'
  BIS-counted HR/FB). `sbCombine` adds bWAR and fly balls and PA-weights sprint; the 162 Game Avg scales bWAR. The Playoffs view drops fWAR /
  bWAR / wRC+ / Sprint / HR/FB. **The Summary's career wOBA / xwOBA had read `sab` (153.747 / 2.745)**: `summaryBlock` read the row's last
  field, which stopped being our numbers once fields were appended; it reads the fixed index (`2 + RAW_H.length + 2`) now. **And the overnight
  cloud build (a9a3e6e) ran the pre-#462 `build_career.py`** — its checkout predated the merge — and rewrote career.js / minors.js without the
  positions or the FanGraphs numbers, which is why wRC+ and WAR went blank on the live site; both files were patched back (scratch
  `patch_ext.py`: positions and `sab` from PR #463's files, 2026 refetched, then the new field: bWAR 17,057 of 17,073 rows, every 2015+
  qualified season's sprint speed, fly balls on every row). The next daily run uses the new script.
* **OPS in the table, the WARs after SB; the cloud build's guard (Sean, 8 Oct 2026: "add ops after slg and before wrc+ and also put both fwar and bwar
  after sb and only have a line break before fWAR and one after bWAR not in between the two", "yeah add the guard to the cloud build")**: `SB_H` = wOBA
  xwOBA | G PA HR R RBI | BB% K% ISO HR/FB BABIP | AVG OBP SLG OPS wRC+ | Sprint SB | fWAR bWAR | Pos (the Playoffs view: … | AVG OBP SLG OPS | SB |
  Pos). The guard is in §1: `adopt_main_tools` / `RAN` / `DEPS` in `tools/cloud_daily.py`, tested on a scratch repo (a step built with V1 of a
  script, V2 merged before the publish → the step re-ran with V2 and main got V2's output).
* **The season table's heat map fills the cell (Sean, 8 Oct 2026: "switch it over so the heat map is just the fill color of the entire cell and not
  this like circle thing")**: wOBA / xwOBA / Sprint cells are painted whole (`td.sbheat`, `pctStyle`'s fill and ink set `!important` inline so the
  totals rows' band colour gives way), bold; the `.sbchip` pills and their CSS are gone. The percentile is the cell's tooltip.
* **The condensed bar takes over from the Summary block (Sean, 8 Oct 2026: "the condensed version of the header shows up once i get to this
  point of scrolling ... so that the header doesn't show up over the table ... make it so the header is the same height as that part too ...
  desktop as well as mobile")**: `condSync` shows `.phcond` once the band's Summary block (`.pbsum`) reaches the top — its top at the sticky site
  header's bottom on a desktop, the screen's top on a phone — instead of once the whole band is gone, and sets the bar's height to the Summary
  block's top → the band's foot (desktop ~105px, phone ~91), so the bar's bottom lands where the band's was and never covers the table. A phone's
  bar is one line — ‹ Back (when there's a list), the name, the year, Filters — over the season / career tiles (the position line is dropped
  there; a desktop keeps it under the name). CSS: the block at the end of `styles.css`.
* **A phone's player band tidied (Sean, 8 Oct 2026, from Jo Adell's page: "make the positions just be the abbreviations and then put the filters and
  year on the right side and then get rid of that top space ... fix the head shot and the wOBA and xwoba glitches")**: on a phone the bio's position
  line reads the codes (`playedLabel`: "Positions: OF, DH"; a desktop keeps the words); with no Back the controls row is gone — `pageHead` gives the
  plate `nobkm` and puts `.pbctl` (the year over Filters, a pitcher's Raw ▾ under that) floated right at the top of `.pbtext`, which is block flow
  there so the name and bio wrap round it; the headshot fills its 96 × 128 tile (a 10-root phone card rule had held every band `.mug` at 60px, so
  the photo sat as a stamp at the tile's foot); the Summary's wOBA / xwOBA (nERA / xnERA) pills sit in 1.35fr columns at 13.5px with no minimum
  width (they had been 48px pills in 38px columns, running into each other and into PA), and `.pbmain` / `.pbsum` stretch the band's width. With
  a Back the row stays (Back left, year and Filters right). The block at the end of `styles.css`.
* **Barrel% by batted-ball type on the Mix tab (Sean, 8 Oct 2026: "on the mix tab can you add barrel rate by each category too so fb, ld, and gb")**:
  under the Avg EV block a **Barrel%** block — Fly balls · Line drives · Ground balls, his percentile bar, his rate and the league's (`typeBlock` in
  `renderMixTab`, which now draws both blocks). **Build**: `pitch_flags` counts the barrels among each type's EV-eligible balls (`brfb / brld /
  brgb`, over `evfbn / evldn / evgbn`), `hitter_metrics` → `BRL_FB / BRL_LD / BRL_GB`, `HITTER_METRICS` **`brfb / brld / brgb`** (so the pool ranks
  them and they're Leaderboard columns), and the three counts are appended to `HITTER_DAY` after `evbk` so a window re-derives them in `V()`. A
  ground-ball barrel needs a grounder at 8°+ of launch, so that row reads near zero for everyone. Until a build carries them the block doesn't
  draw (a `steps=mlb` run was dispatched after the merge; past seasons at the next rescore). **Found alongside**: since the EV-by-type change
  (7 Oct 2026) a `//` comment on `V()`'s hitter line had swallowed `brl` and `pull`, so a hitter's Barrel% and Pull Air% were missing under any
  date window or split — the fourth time a mid-line `//` has eaten code; it's `/* */` now.
  **The ground-ball row came off the same day** (Sean: "get rid of gb% barrel rate too"): the block is Fly balls · Line drives; `brgb` is
  still built and stays a Leaderboard column.
* **His page stays put on a year or a filter (Sean, 8 Oct 2026: "make the site basically stay in the spot i was at and not shoot me back up to
  the top of a player page when i adjust the filters or change the year")**: `render()` scrolled to the top whenever the page's key changed, and
  the key carried the season, so every year picked started over at the top; the key is type + id now (`pageKeyOf`) — another season of the same
  player is the same page. And a rebuild that has to load first (that season's file, or the day rows for a window / split) drew a short
  placeholder, which pulled the window up to it: those placeholders carry class `pgload` (in `renderExplore` and `playerView`), and while one is
  up `render()` holds `#xboard` at the height it had (`heldH`, cleared once the real page is drawn), so `keepScroll` puts the reader back where
  they were. A page opened from a list, the search, a Similar name or a board still starts at the top.
* **League leaders in the season table, gold records, air above it (Sean, 8 Oct 2026, after a preview of the condensed bar as the page's header —
  declined, "it is fine how it is" — "add in some blank space between where standard batting starts and the end of the header", "get rid of this
  bottom text below the standard hitting stats and do the thing baseballreference does with the bold indicates the player led the league and
  italics indicates they led the MLB", "make the bottom two blue rows have bolded font and make it gold like profootballreference does if it is an
  all time mlb record", "have the three rows of text below the table that indicates the bold italics and gold labeling, but only have that")**:
  the career-best bolding is gone; a season row's cell is **bold** when he led his league (AL / NL by `leagueOf`) and **bold italic** when he led
  MLB (`td.lead` / `td.mlblead`, the title says which) — `sbLeaders(H, y)` takes every player's season line from `hist/career.js` (`mlbLine`, the
  row parse factored out of `rawLines`; a traded player leads MLB on his TOT line and a league on his clubs in it, `clubLine` / `sbCombine` when he
  changed clubs inside one), counts (`SB_COUNT`: G, PA, HR, R, RBI, SB, fWAR, bWAR; W, L, G, GS, IP, H, HR, BB, K) lead by the most, rates by the
  better end (`SB_BEST_LO`) among lines with 3.1 PA / 1 IP per team game (162, 60 in 2020). Only seasons from 2015 (`SB_LEAD_FROM`): career.js
  holds every MLB player since 2015 with his whole career, so an earlier season misses whoever had retired. The N Yrs and 162 Game Avg rows are
  bold; a career-row cell is **gold** (`td.record`, #e8c547) at or past MLB's all-time career record (`SB_RECORD`, Baseball-Reference's: G, PA,
  HR, R, RBI, SB, AVG / OBP / SLG / OPS with 3,000+ PA; W, L, G, GS, IP, H, HR, BB, K, ERA / WHIP with 1,000+ IP) — no active player is near one,
  so it doesn't fire yet. Under the table only the three-line key (`.sbkey`); the Postseason note and the rest of the old note are gone. 34px of
  air above "Standard batting" (26 on a phone). Checked: Ohtani 2024 NL HR / RBI / OPS, MLB runs; Judge 2022 MLB across the board; Skenes 2025
  MLB ERA, 2024 unqualified.
* **The club and league rows always shown, a blue gap; total WAR for a two-way player (Sean, 8 Oct 2026: "dont make the by league or team splits a
  drop down anymore, and format them exactly like this row spacing wise", from B-Ref's foot; "have the row gap be blue instead of white"; "for bwar
  and fwar include all war so like include both pitching and hitting for ohtani")**: `seasonBlock` draws N Yrs · 162 Game Avg, a gap, every club
  (`TEAM (n Yrs)`), a gap, every league — no "By team and league" fold (`sbMore` is gone). Every totals row is bold at the season rows' 28px; the gap
  rows are 10px of the band blue a shade deeper (`color-mix` of `--ink` 18% into `--band2`). **WAR**: `build_career.py` appends his pitching WAR
  `[FanGraphs, Baseball-Reference]` (or null) to every hitting row after the `[bWAR, sprint, fly balls]` array (index 24) and to every `HT` club
  row (index 22) — FanGraphs' from MLB's sabermetrics stat, `group=pitching` (`sabr_pitch_season`, one league-wide request a season, cached in
  `.cache/sabr/pitch-<y>.json`; `sabr_pitch_clubs` for a traded season's clubs), B-Ref's from `war_daily_pitch.txt` (`bref_war(…, kind="pitch")`,
  per stint). In `app.js` `mlbLine` / `clubLine` / the club parse read it as `c.pw`, `sbVal`'s fWAR / bWAR are batting + pitching (a line that
  batted but lacks its batting WAR stays blank), `sbCombine` sums it, the 162-game average scales it — so the league leaders count it too.
  `hist/career.js` was patched in place the same day (scratch `patch_pw.py`; 7,368 hitting rows have a pitching WAR — most of them pitchers' own
  at-bats). The app counts it only on a line with **100+ PA** (`SB_TWO_PA`): Ohtani's seasons (2020: 175 PA) and position players' mop-up innings, not
  a pitcher's batting line, which would otherwise lead the league in WAR. Ohtani: B-Ref 2021 4.9 + 4.1 = 9.0, 2022 3.4 + 6.3 = 9.6, 2023 6.1 + 3.8;
  FanGraphs 2023 6.6 + 2.3 = 8.9.
* **The totals' rules and gaps, no heat on them, more air (Sean, 8 Oct 2026, from Ohtani's page on his phone: "make it so the line break after like
  9 yrs and whatnot carries all the way down and don't heat map any of the bottom totals rows and make the gap blue be the same shade of blue as the
  rest and also make it so the white space gap between the header and standard batting is like 3x as big")**: the gap rows are built cell for cell
  like a row (`gap()` in `seasonBlock`: the label cell spanning Season / Age / Team, a cell per column with `ge` where a group ends, Pos), so the
  2px ink rule after the label and every group rule run unbroken from the column names through the totals, the gaps and the club / league rows;
  `tr.tot td.sbl` carries the ink rule (it was white); the gaps are `--band2`, the totals' own blue, with no inner lines; N Yrs and 162 Game Avg
  have no heat map (wOBA / xwOBA / Sprint plain there); "Standard batting" starts 102px under the band (78 on a phone).
* **Season and Team frozen, Age fades (Sean, 8 Oct 2026, from B-Ref on his phone: "do what baseball reference did with age where like when you scroll
  it fades and you just see the year and team")**: in the season table only Season (`.f1`, left 0) and Team (`.f3`, left `--sbw1` — Season's width)
  are sticky; Age (`.f2`) is an ordinary cell between them, so as the table scrolls sideways it slides under the two and Team ends up against Season.
  `seasonBlock` sets `--sbage` on the table from the scroller's `scrollLeft` (1 → 0 over Age's own width, `--sbw2`) and Age's opacity follows it.
  The totals / gap label cells span all three and stay frozen as before. Both layouts.
* **A phone's Regular Season / Playoffs at B-Ref's size (Sean, 8 Oct 2026: "make regular season and playoffs the same size as baseball reference
  has")**: 30px tall (was 44), 13.5px regular weight (was 16px / 600), 12px of side padding, 5px of strip round them — "Regular Season" 121 × 30.
  The desktop tabs were already 30px.
* **The totals' gaps plain again, twice the air, the key's words styled (Sean, 8 Oct 2026: "as far as the bottom totals line breaks I guess actually
  you had it right the first time now that I look at baseball reference", "the standard batting and header gap can you double that size", "bold
  and italicize the words bold italics")**: the gap rows are one cell across the table again (`gap()` in `seasonBlock`), so no rules run through
  them, and the totals' label cell has its white rule back; the gaps stay the band blue and the totals stay unheated (PR #473's other two
  changes). "Standard batting" starts 204px under the band (156 on a phone). The key's "Bold italic" is `b i` at 700 italic (the site-wide
  weight rule had reset the `<i>`).
* **The totals' labels in B-Ref's place (Sean, 8 Oct 2026, beside Devers's B-Ref table: "make the bottom subtotals do what baseball reference
  does")**: a totals row is three cells like a season row — an empty Season (`.f1`) and Age (`.f2`, `.sbl0`), and the label in the frozen Team
  cell (`td.sbl.f3`, the text a `.sblab` span absolutely placed at its right, spilling left over the empty cells). The one cell spanning Season /
  Age / Team had stayed Age wider than the frozen pair once Age faded, so on a scrolled phone it covered G and its rule sat a column right of the
  rows' rule; now every total sits under its column and the frozen rule runs straight down. A long label ("162 Game Avg") can run off the left
  edge when scrolled, as B-Ref's does.
* **The totals' gaps as B-Ref draws them (Sean, 8 Oct 2026: "make the break between sections in the total area be exactly like baseball
  references")**: B-Ref's gap is a 9px strip a shade darker than its totals rows (#ddd under #eee), no column rules, its frozen-column edge
  running straight through. `gap()` in `seasonBlock` is the frozen cells (`.f1` / `.f2` / `.f3`) plus one cell across the rest; the CSS at the end
  of `styles.css` makes it 9px of the band blue with 9% ink mixed in, every border off but the 2px ink rule on the Team cell.
* **The season table's four views (Sean, 8 Oct 2026: "add in a bar that allows the ability to switch between the stats we currently have, a batted
  ball quality table, a batted ball distribution table, and a plate discipline table", "put that bar ... somewhere towards the bottom of that white
  space")**: a hitter's page has a `.sbviews` bar over the table's title — **Standard** (the FanGraphs line as before) · **Batted Ball Quality** (BBE |
  Avg EV, EV90, Max EV | Hard-Hit%, Barrel%, Sweet-Spot% | FB / LD / GB EV | Bat Speed) · **Batted Ball Distribution** (BBE | GB%, LD%, FB%, PU% | Air%,
  Pull Air% | Pull%, Cent%, Oppo% | Mix wOBA) · **Plate Discipline** (PA | K%, BB% | Swing%, Z-Swing%, O-Swing% | Contact%, Z-Contact%, O-Contact%,
  Whiff%) — `sbTable` (per device, `draft2027.sbtable`), `SB_VIEWS`, `SBX` (column → key, direction, PA- or BBE-weighted), `SBX_COLS` / `SBX_BRK`
  in `app.js`; the title follows the pick. Every season cell with a direction is heat-mapped among that season's qualified hitters (`sbxPool`: 300+
  PA, 110 in 2020); Cent% / Oppo% / Swing% have none; the totals aren't heat-mapped. Totals: rates weighted by BBE (discipline by PA), Max EV the
  max, BBE summed (scaled in the 162 Game Avg); a club / league total that includes a traded season reads "–" (`sbxCombine`: a traded season's
  clubs have no Statcast line of their own). Regular season only — Playoffs switches back to Standard. The In Split row reads the view's own
  numbers (`V(p).m`). **Data**: `hist/career-bb.js` (`window.DRAFT_CAREER_BB = {keys, p: {id: {year: [BBE, …keys]}}}`, ~1.1 MB, every MLB hitter-
  season 2015 on from `data.js` and `hist/mlb-*.js`) written by `season_bb()` at the top of `build_career.py` (or alone: `build_career.py bb`),
  loaded only when a Statcast table is picked (value-free in `ensureScript`'s list). Append keys at the end of `SBX_KEYS` only. Bat speed starts 2023,
  EV by batted-ball type 2023. Pitchers' pages have no bar yet. The space over the table is 140px + the bar (64px + the 2 × 2 bar on a phone),
  so the title sits about where it did.
* **No white line under the totals' gaps (Sean, 8 Oct 2026: "you added a white line underneath the spacing on the totals while baseball reference
  doesn't have that")**: each totals row draws its white rule on its top edge (`border-collapse: separate`), so the row right after a gap showed one
  under the strip; `.sbt tr.gap + tr td` has no top border now.
* **ISO behind OPS (Sean, 8 Oct 2026: "move iso to behind ops on the standard table")**: `SB_H` = wOBA xwOBA | G PA HR R RBI | BB% K% HR/FB BABIP |
  AVG OBP SLG OPS ISO wRC+ | Sprint SB | fWAR bWAR | Pos.
* **2.5× the space above the table switch (Sean, 8 Oct 2026: "2.5x the white space gap between the header and that box with the different table
  selections")**: a hitter's `.sblock:has(.sbviews)` starts 350px under the band (was 140), 160px on a phone (was 64). Pitchers' pages (no bar) keep
  204 / 156.
* **HR/FB is FanGraphs' (Sean, 8 Oct 2026: "James Woods hr to fb ratio was 30% last year and 26% this year ... those are what fangraphs states")**:
  the season table's fly-ball count was MLB's (`flyOuts + flyHits + popOuts + popHits` from `yearByYearAdvanced`) — Statcast's stringer calls,
  which call more balls line drives and fewer fly balls than FanGraphs' (Sports Info Solutions) data: Wood 2025 86 fly balls against FanGraphs'
  101 (Statcast LD% 27.6 vs FanGraphs' 23.7), so his HR/FB read 36.0% against 30.7%; the league ran ~13% against FanGraphs' ~11-12%.
  `build_career.py` now reads FanGraphs' `FB` per player-season from `fangraphs.com/api/leaders/major-league/data` (`fg_fly`, keyed by
  `xMLBAMID`, cached in `.cache/sabr/fg-fb-<y>.json`, this season refetched after 18 hours; reachable from the cloud on 8 Oct 2026) into the
  hitting rows' `[bWAR, sprint, fly balls]` array (`fb_season`), and a traded season's club rows get MLB's club count scaled to FanGraphs'
  total (`fb_for`); MLB's count is the fallback when FanGraphs has none. `hist/career.js` patched in place the same day (scratch
  `patch_fgfb.py`: 16,991 season rows, 2,012 club rows). Wood: 2024 20.5%, 2025 30.7%, 2026 26.8%. Rerun of the FB EV analysis on the new counts:
  FB EV vs HR/FB r .814, Barrel% .847, FB EV + Barrel% R² .737 — unchanged; Cruz 2024-25 now reads 3-5 points under what his contact predicts.
* **HR/FB is Savant's, with line-drive homers as fly balls (Sean, 8 Oct 2026, an hour after the FanGraphs switch: "Let's do savants version")**:
  the FanGraphs counts above are gone (`fg_fly` removed). The fly-ball count is MLB's again (`flyOuts + flyHits + popOuts + popHits`, Statcast's
  calls) **plus his home runs Statcast calls line drives or ground balls** (`ld_hr`: one Savant `statcast_search/csv` request a season —
  `hfAB=home\.\.run|`, `hfBBT=line\.\.drive|ground\.\.ball|`, `type=details`, a row per homer, counted by `batter` — cached in
  `.cache/sabr/ldhr-<y>.json`, this season refetched after 18 hours; seasons before 2015 add nothing). Without them a liner over the fence counted
  on top of the ratio and not under it. `fb_season` adds them to a season's count; `fb_for` gives a traded season's clubs their share by fly balls.
  `hist/career.js` rebuilt from the pre-FanGraphs file plus the homers (scratch `patch_ldhr.py`: 3,533 season rows, 673 club rows). Wood: 2024
  23.7%, 2025 34.8% (31 / 89), 2026 32.3% (30 / 93); Judge 2025 30.6%, Ohtani 2025 32.4%, Cruz 2025 21.3%. League 12.9-13.3% 2024-26 (FanGraphs'
  run ~1.5-2 points lower: they call more balls fly balls). Statcast's first two seasons call far more homers liners (2015: 2,174; 2016:
  1,869; 2021 on: 424-602), which is why they're counted — it keeps those seasons' ratios consistent with their own fly-ball calls.
* **HR / FB by season on the Mix tab (Sean, 8 Oct 2026: "include a table that shows a players hr to fb ratio by year as well as their avg fb ev and
  barrel rate and then their expected hr to fb ratio ... regardless of what year is currently filtered on show all years")**: under the mix and the
  EV / Barrel% blocks, `hrfbTable(p)` — every MLB season of his (Season · Team · HR · FB · HR/FB · FB EV · Barrel% · xHR/FB · Diff, then Career),
  whatever season or filter the card is on, from `hist/career.js` (HR, the Savant fly-ball count with his line-drive homers) and `hist/career-bb.js`
  (FB EV, Barrel%, EV90, BBE), both loaded by the table. **xHR/FB** (`xHrfb` / `XHRFB`) = that season's league HR/FB moved by his contact against
  the league's (`hrfbLeague(y)`: FB-weighted over the season's 300+ PA hitters, 110 in 2020): **+0.779 per mph of FB EV and +0.738 per Barrel% point**
  from 2023 (where EV by type exists), **+1.037 per Barrel% point and +0.499 per mph of EV90** before. Fitted over every 300+ PA hitter-season,
  each centred on its season so the ball's year doesn't read as his (scratch `xhrfb.js`): r .862 / rmse 3.0 points (2023 on), .860 / 3.4 (all);
  next season's HR/FB r .68 from xHR/FB against .65 from his own HR/FB. HR/FB, FB EV, Barrel% and xHR/FB are heat-mapped (whole cell) among
  that season's qualified hitters on seasons of 100+ PA; Diff = HR/FB − xHR/FB, red when he out-homered his contact, blue under. Career: HR / FB
  summed, FB EV weighted by fly balls, Barrel% by BBE, xHR/FB weighted by fly balls over the seasons that have one, Diff over those same seasons.
  CSS `.hrfbbox / .hrfbt` at the end of `styles.css`. Wood: 2025 34.8% vs 24.0% (+10.9), 2026 32.3% vs 27.8%; Cruz 2024-25 21.0 / 21.3% vs 22.1 /
  23.9%, 2026 33.3% vs 23.0%.
  **The Barrel% column is FB Brl%** (Sean, the same night: "make the barrel % be barrel % on fly balls only"): barrels per fly ball, `brfb`
  appended to `SBX_KEYS` in `build_career.py` (so `hist/career-bb.js` carries it), heat-mapped against `hrfbLeague`'s `arr.brfb`, the Career cell
  weighted by fly balls; every season 2015-2026 carries it since the 8 Oct rescore (run 37855360025).
  **xHR/FB refit on fly-ball barrels (Sean, 8-9 Oct 2026: "it really should only factor in fly ball barrel rate")**: `XHRFB.c` = +0.373 a mph of
  FB EV, +0.391 a point of Barrel% on fly balls, +0.217 a point of Barrel% on line drives (a homer Statcast calls a liner sits in the fly-ball
  count), each against that season's FB-weighted league (`hrfbLeague` carries `brfb` / `brld`); `brld` appended to `SBX_KEYS` after `brfb`.
  Scratch `xhrfb2.js`, every 300+ PA hitter-season 2015-26 (3,321), held out by season: r .877 / rmse 3.29 against .856 / 3.54 for the old FB
  EV + overall Barrel% fit (`XHRFB.a`), next season's HR/FB r .652 against .655 (own HR/FB .614), the leftover repeating year to year at .17
  against .24. FB Brl% alone .855 / 3.54; FB EV + FB Brl% .864 / 3.45 but next season .623 — LD Brl% is what brings the forecast back; Pull
  Air% / Pull% added ≤ .003 same-season and cost forecast; bat speed nothing. `a` / `b` stay as fallbacks for a file without the rates. Wood
  2025 34.8% vs 27.8%, 2026 32.3 vs 31.4; Cruz 2024-25 21.0 / 21.3 vs 24.3 / 26.2, 2026 33.3 vs 26.7; Judge 2024 34.1 vs 31.8; Ohtani 2024 30.2 vs 28.8.
* **Fly-ball power on the Leaderboard (Sean, 8 Oct 2026: "on the overall leaderboards page could you add FB EV, FB barrel rate, and then a
  composite average score of the percentile of both and also add expected hr to fb ratio there too")**: four hitter columns, in the **Batted
  ball** set right after Avg EV (`LB_SETS`; `state.lb.fbAdd` moves a saved list that still equals the old Batted ball set) and in
  `LB_EXTRA_H` — **FB EV** (`evfb`) and **FB Brl%** (`brfb`, built since 8 Oct 2026, so 2026 only until a rescore), whose defs come from
  `meta.hitterMetrics` (`lbOrder` now looks there too, since neither is a card metric); **FB Power** (`fbq`) = the two percentiles averaged
  among the 300+ PA pool, a 0-100 number coloured as itself (`pct.fbq` in `pool()`'s hitter block and `placeIn`, `metricValue` reads
  `st.pct.fbq`); **xHR/FB** (`xhrfb`) = the Mix tab's `xHrfb` on his view's FB EV / Barrel% / EV90 against that season's `hrfbLeague` —
  `hrfbFill` in `V()` (beside `fantFill`), regular MLB seasons 2015 on, needing `hist/career.js` + `career-bb.js`, which `colsFor` asks for
  only while the column is showing; `hxKey` puts their arrival in the pool / rank keys under the same condition, so a player page loading
  career.js doesn't throw its pool away. SIDE_H defs, glossary entries; SHORT `evfb` / `brfb` read "FB EV" / "FB Brl". Filters ▸ Stats (`renderColPick`) lists the four right after Avg EV —
  `evfb` / `brfb` are meta defs, not card metrics, so the picker had no box for them (fixed the same evening).
* **B-Ref's table everywhere (Sean, 9 Oct 2026, from the "B-Ref Style Tables" canvas: "I want that for everything that all looks absolutely
  amazing")**: the season table's dress on the Leaderboard / Recent, the Pitching+ board and the card's Pitching+ and Mix tabs. **Card tabs and
  board**: `brTable(groups, heads, cls)` in `app.js` (before `renderStuffTab`) builds a `table.sbt.brt` in a `.sbscroll.brscroll` — an over-header
  row naming each group of columns (the band 9% darker), centred column names, a 2px ink rule where a group ends (`ends`, put on each row's cells by
  `fin()`), `gap()` for the darker strip, totals as `tr.tot` band rows; `PAIRH` / `pair` make every expected / actual pair two columns, **Exp** and
  **Act** (Act in grey, class `xact` — `.act` is the Draft board's sticky column, don't reuse it); `heatTd` fills a whole cell with `pctStyle`.
  The Pitching+ tab's arsenal (Pitch: Type, #, Use% | Shape | Grades vs type | Whiff% · GB% · PU% · Foul% · Called% Exp / Act, All pitches a band
  row), the K% build-up (`renderKArchetype`: Step · His · Lg · ± K% · K%, His filled by his percentile, ± by `signStyle`, the four together /
  everything else / K% as band rows — still no K% on the first two and no His / Lg on the last), the Mix tab (`renderMixTab`: Batted ball · Balls ·
  Share (filled) · Pctile · wOBA on it (filled cheapest blue → dearest red), Mix wOBA the band row; **Contact by type**: Avg EV and Barrel% His / Lg
  for FB · LD · GB) and HR / FB by season (Actual | Fly-ball contact | Expected, the career an "N Yrs" band row). Their headings are `.brbox >
  .rollhd .rollname` at the season table title's size. The **Pitching+ board** (`pitchBoardBody`): `table.sbt.brt.pbt` (no longer `.ftable` /
  `.pbtable`) — Rk and Pitcher frozen (`f1` / `f3`, `--sbw1` measured), Tm · Role · T columns (the name line under the name is gone), both header
  rows pinned (`--overh`), every column but the pitcher's facts sorts (Act columns sort by the actual rate), the sorted header lit with the red rule,
  the sorted + column filled whole (Colour: all fills all four grades), a **League** band row (every pitch the filters let through, whatever the
  minimum: grades by pitches, whiffs by swings, GB / PU by balls in play, fouls by contact). **The Leaderboard / Recent** (`body.brlb` while
  `onePage()`): one 28px line a row (30 on a phone), gridlines, no banding (the bands asked for on 6 Oct give way to B-Ref's plain rows), **Tm**
  after the name (`.brtm`), **PA / IP** before the headline (`.brpt`), **Pos** at the end (`.brpos`, `posShown`), the meta line under the name
  hidden; the Result / Process band (`#colband`) is the over-header on both layouts, a run split at a user break; `brEnds` puts the 2px rule at
  the end of each run (and after Tm and PA); the sorted column fills its cells (`paint()` sets `--heatfg` beside `--heat`) at the ordinary 13px,
  bold — the big coloured headline digits are gone there; a value equal to the best in the qualified pool is **bold italic** (`brLeaders`, cached
  per view); a **Qualified avg (N)** band row under a gap closes the last page (`brTotRows`: the reference pool, rates weighted by PA / batters
  faced, PA / IP the plain mean). The grid template under `body.brlb` adds the three columns, so every `.grid` there (`#colhead`, `#colband`, the
  rows, the gap and totals rows) carries the same cell count. The CSS is the two blocks at the end of `styles.css`; card / board rules are prefixed
  `:is(#xboard, #modal, #pitchboard)` because a warm-pass `:is(#colhead .h, …, .rollname)` rule carries id specificity. Rankings / Draft board
  keep their old rows (`brOn()` is `onePage()` only). The canvas also mocks the season table at 21px rows ("Season table — thinner rows",
  a row-height tweak) — not built; Sean asked what it would look like.
* **The phone Leaderboard as the canvas drew it (Sean, 9 Oct 2026, beside the canvas's "Leaderboard — phone" board: "make it so it looks like the
  first image")**: a **title** over the table on both layouts — `#lbtitle` ("Standard batting" / "Advanced pitching" / "Your batting" for a custom
  list, from `lbSetName()`, then "by xwOBA" / the sorted column) over a red rule, placed before `#bscroll` by `renderColheadIn`; on a phone the table
  is a **framed box 12px in from each side**, the Result / Process over-header is hidden, the **Rk header cell is opaque and frozen** (the sliding
  column names had shown through it), and the columns run **Rk · Player · headline · stats · PA · Tm · Pos** — CSS `order` on the grid's items
  (the headline header carries `.brsc`) with a phone template to match (headline 54px, stats 50px, PA 50, Tm 42, Pos 96). Desktop keeps Tm / PA
  before the headline. The block at the end of `styles.css`.
* **The season table's xwOBA is the bars' xwOBA; only xwOBA heat-mapped (Sean, 9 Oct 2026, Bellinger 2019: the table read .431 against .442 on
  the bars — "make it so the xwoba that shows on the table ... is the same as the one in the percentile bars", "only xwoba is heatmapped not
  woba")**: the bars show the directional model re-anchored to its season (`seasonXwDir`: `xwoba_dir` × `dirInfo().scale`, the season's
  PA-weighted wOBA over its PA-weighted raw model value — 1.087 in 2015 falling to ~1.00 in 2026, ~1.04-1.10 in Triple-A), while
  `hist/career.js` / `minors.js` carried the raw `xwoba_dir`. `build_career.py` now writes the scaled value (`dir_scale` per dataset, `xw_of`,
  the same 20-hitter / model-on test as `dirInfo`), and both files were patched in place the same day (scratch `xwscale.py`: 7,538 MLB rows,
  4,747 Triple-A rows, from each season file's raw value so a re-run never compounds). The season table's career / club / league totals,
  its xwOBA heat pools and the Summary's career xwOBA all read those rows, so they move with it (Bellinger career .341 → .345). **wOBA is
  plain** in the season table (`SB_HEAT` is xwOBA and Sprint) and in the band's Summary / the condensed bar (only xwOBA is a pill; a
  pitcher's nERA / xnERA pills are unchanged).
* **The Leaderboard's column names grow to fit (Sean, 9 Oct 2026, from a phone screenshot of his own list — "Pull Air%", "Bat speed", "FB Brl%"
  cut off: "make it so the header row auto adjusts its height")**: under `body.brlb` every `#colhead .h` is at least 30px and as tall as its
  wrapped, centred text, and the row takes the tallest (40px for two-line names on a 390px phone; a desktop's one-line names stay 30). The
  block at the end of `styles.css`.
* **Home in B-Ref tables (Sean, 9 Oct 2026, from the Home boards on the B-Ref Style Tables canvas: "implement all of those home page ones", and
  "for the trending table ... add the actual PA ... and add IP too")**: `renderHome` draws sections (`section()`: a 26px title, a grey note and a
  link over the red rule, `.hsec` / `.hsech` / `.hsecb`) of `brTable` tables (`table()` in `renderHome`: a `colgroup` of widths, the flexible
  Player column, `.htb` fixed layout, a label band row or group names over the column names, group rules, the value column filled by
  `heatTd`). **Last game day** leads full width: hitters Rk · Player · Tm | Box (H-AB, HR, BB, K) | Contact (Brl, Max EV) | xwOBA, starts Rk ·
  Player · Tm | Box (IP, ER, K, BB) | Whiff% | Pitching+; a phone keeps Player · Tm · H-AB · HR · Brl · xwOBA and Player · Tm · IP · ER · K · P+.
  Then three across from 1180px (one column below / on a phone): **leaders** (PA · wOBA · xwOBA; IP · ERA · nERA), **Trending** (PA in the last
  100 · xwOBA; IP in the last 50 · nERA) and **Movers** (xwOBA / nERA and PA / IP in the 30 days, then Was · Now as filled percentile cells and a
  red +Δ; a phone drops the window value and sample). The headshot rows (`.hbig`) aren't drawn on home any more; their CSS stays. The card /
  board B-Ref rules' `:is(#xboard, #modal, #pitchboard)` prefix now carries `#hub` too. CSS: the block at the end of `styles.css`.
* **The season table's tabs and rules in red (Sean, 9 Oct 2026, Bregman's page: "make the upper grey be light blue and the regular season and
  playoff buttons be the red ... make the line breaks red too")**: in `.sblock` the Regular Season / Playoffs strip is the light-blue band on both
  layouts, the picked tab filled `--stripe-line` red with white type, the other plain white words; every 2px rule in the season table (after Team,
  between groups, over the totals, down the gaps) is the stripe red. The block at the end of `styles.css`; the other B-Ref tables keep navy rules.
* **Sprint plain, a rule after K% (Sean, 9 Oct 2026: "get rid of the heat map on sprint speed", "put a line break in between k% and hr to fb
  ratio")**: `SB_HEAT` is xwOBA alone, and `SB_BRK.H` has HR/FB, so the season table reads wOBA xwOBA | G PA HR R RBI | BB% K% | HR/FB BABIP |
  AVG OBP SLG OPS ISO wRC+ | Sprint SB | fWAR bWAR | Pos.
* **FB% / LD% / Pull FB% in Batted-Ball Distribution (Sean, 9 Oct 2026: "in batted ball distribution change air % to fb% and ld% / And make pull
  air % pull fb %")**: the hitter card's section is FB% · LD% · Popup% · GB% · **Pull FB%** · Mix wOBA (`BB_DIST`, `PCT_COLS_H`); **Pull FB%**
  (`pullfb`) = his pulled fly balls over his fly balls from the Mix buckets (`ctx.mix`: fb_p / (fb_p + fb_c + fb_o), popups and line drives out),
  set in `V()` beside xK% so a window / split re-derives it from the day rows; glossary / `SHORT`. The season table's Batted Ball Distribution
  view is BBE | GB% LD% FB% PU% | Pull FB% | Pull% Cent% Oppo% | Mix wOBA (Air% / Pull Air% out); `build_career.py` appends **`pullfb`** to
  `SBX_KEYS` (computed from `ctx.mix` in `season_bb`), and `hist/career-bb.js` was regenerated the same day (`build_career.py bb`; it also picked
  up the rescored seasons' EV / barrels by type that the old file lacked). Air% / Pull Air% stay Leaderboard columns.
* **The frozen Rk / Player cells ruled (Sean, 9 Oct 2026, from a phone screenshot: "fix the rank and name to have the border")**: the two sticky
  cells are opaque so the sliding columns pass under them, which also covered the row's bottom hairline; each now draws its own (an inset
  1px box-shadow in the row rule's colour, no layout shift) — the block at the end of `styles.css`. Both layouts.
* **xBABIP and xHR/FB tabs; the Mix tab's bars back (Sean, 9 Oct 2026: "create an xBABIP tab and then also create an xHR/FB tab too", "for batted
  ball mix tab go back to the percentile bar charts you had before")**: `BTABS_H` = Mix · xBABIP · xHR/FB (`renderBelow`'s groups give each its own
  button). **Mix** is the bars grid of before the B-Ref pass (`renderMixTab` from 549bee0: the buckets' percentile bars, Lg wOBA chips, Mix wOBA, Avg EV
  and Barrel% by type) with no HR / FB table under it. **xBABIP** (`renderXbabipTab`): a build-up in the K% build-up's dress (`buildUp`, a shared
  helper) on the card's view — the pool's PA-weighted league xBABIP, moved by `XBAB` (a fit of xBABIP over every 300+ PA hitter-season 2015-26 on seven
  drivers, each against its season's league, held out by season r .767, scratch `xbfit.js`: per point of LD% +3.68 BABIP points, Popup% −2.89, a mph
  of GB EV +2.00, LD EV +1.26, a ft/s of sprint +5.92, Oppo% +0.58, FB% −0.77), the seven together, Rest of his contact (what the directional model sees
  beyond them), xBABIP, Luck (BABIP − xBABIP, repeats at r .15), BABIP; then **BABIP by season** (`babipSeasons`: BABIP · xBABIP · Diff | LD% · PU% · GB EV
  · LD EV · Oppo% | Sprint, heat-mapped among each season's qualifiers via `sbxPool`, the career row BBE-weighted). `build_career.py` appends **`babip`,
  `xbabip`, `spd`** to `SBX_KEYS` (3 decimals for the first two) and `hist/career-bb.js` was regenerated. Wood 2026: league .291, popups +15, GB EV +9,
  LD% +8, LD EV +8, oppo +4, the seven +45, xBABIP .340, luck +4, BABIP .344. **xHR/FB** (`renderXhrfbTab`): the HR/FB build-up for the card's season
  (his latest if the card is on one he has no line for; full season, from the career files) — league HR/FB, then FB EV / FB Brl% / LD Brl% at `XHRFB`'s
  weights (the fallback fits' inputs on older files), xHR/FB, Luck, HR/FB — then `hrfbTable` (moved off the Mix tab). `hrfbLeague` keeps sorted `brld` /
  `ev90` too, for the build-up's heat.
* **Banded rows on every table (Sean, 9 Oct 2026: "make every table have banded rows too")**: the block at the end of `styles.css` — `--band-row`
  (ink at 6% over the surface) on every even data row: the `#rows` lists (Leaderboard / Recent / Rankings / Draft board, `li.row` but not the
  `brgap` / `brtot` rows, the frozen Rk / Player cells too — `!important`, over the B-Ref pass's plain even rows) and every `<table>` (`tbody
  tr:nth-child(even)` but not `tot` / `gap` / `cur` / `ftot` / `fcur` rows, and not a cell carrying its own fill — `.heat`, `.sbheat`, `.hheat`, `.hot`,
  `.fsorted`, `.record`; inline heat colours win anyway since the table rule isn't `!important`). Checked on the Leaderboard, the Pitching+ board, Fantasy,
  home, the season table and the Pitching+ tab, phone and desktop.
* **No banded rows; the season table's foot is N Yrs and 162 Game Avg alone (Sean, 9 Oct 2026: "get rid of the banded rows and also get rid of
  the non total career/years and 162 game total rows at the bottom")**: the "Banded rows on every table" block is gone from `styles.css` (the
  entry above is history — rows are plain again everywhere), and `seasonBlock` draws no club (`WSH (3 Yrs)`) or league (`NL (3 Yrs)`) rows or the
  gaps between them — the block stays in `app.js` behind `SB_CLUB_ROWS = false`.
* **No red rule under the lit column name (Sean, 9 Oct 2026, from home: "the top row of the heatmapped column has that weird line there, can you
  get rid of that it happens on every table")**: the sorted / lit header cell on every table (the Leaderboard's `#colhead`, the Pitching+ board,
  home's and the card's B-Ref tables, `th.lit`) keeps its white wash and bold but no 3px `--stripe-line` under-rule — one `box-shadow: none` block
  at the end of `styles.css` over the four rules that drew it.
* **His page's head is design A; only name / year / Filters pin (Sean, 9 Oct 2026, from the Player Header Redesigns canvas: "I like A can you do
  that for both desktop and phone and on the desktop version don't include the like summary quality playing time things", "what gets pinned is the
  name year and filters ... and nothing else", "make sure that the header is the only thing you take from a ... Keep [the table selection box] how
  it is now")**: `pageHead` builds a white head, no band (`.pagehead.pha`, `.m` / `.d`): a phone has a row of Back / the year / Filters (Raw for a
  pitcher) over the photo beside the name and `bioLines`; a desktop puts Back over the name and the year / Filters in the top-right corner (`.pharow`),
  the bio lines in two columns. The year and Filters are square outlined buttons. **The Summary is a table** (`summaryBlock` → `table.pbst` inside
  `.pbsum`): the column names on the blue band, gridlines, a red rule where a group ends (`ge`), xwOBA (a pitcher's nERA / xnERA) filled with its
  percentile colour (`heatTd`), `.pbx` columns off a phone. There is no over-header group row on either layout. **Scrolling**: `condensedBar` is
  now `.phpin`, a white bar with the name, the year and Filters only. `condSync` slides it in (an 0.18 s transform and fade) once the head's
  name goes under the top: a phone's screen top, or under a desktop's sticky site header. A redraw while it shows keeps it in place (`pinOn` /
  `pinKey`, `noanim`), and the Filters window hangs under it (`place` runs `condSync` first, then measures the bar's `style.top + offsetHeight`,
  since a sliding bar's rect is mid-transform). The old tile bar (`.phcond`, `.pctiles`) is gone from the page, so the condensed-bar entries
  above are history. The season table's switcher, the Regular Season / Playoffs tabs and the space over them are unchanged (an hour-long version that
  merged them into one strip was taken back). CSS: the "design A" block at the end of `styles.css`.
  **Same day**: (1) **with the minors in, the season table freezes Season and Lev** (Sean, from B-Ref's Register Batting on his phone: "when the
  table includes minor leagues could you make it do this when I scroll"). The header is Season · Age · Lev · Team · …, Lev is the `f3` cell and the
  club scrolls under it, the way B-Ref freezes Year / Lg with Aff sliding. Totals labels sit in the Lev cell. Without the minors, Team stays the frozen
  second column. (2) **Every table's column names are bold** (Sean: "bold all of the table headers"): one rule at the end of `styles.css`
  covers every `<th>` and `#colhead .h`. Its `:is(#xboard, #modal, #hub, body)` carries id weight, so it beats the per-table passes' `!important` font
  shorthands. (3) **The pitchers' 162 Game Avg rates** read the unscaled line (`l.rc`) like the hitters' do. They had divided the scaled K and BB by the
  unscaled BF (Skenes's K% read 10.0%).
* **Design A's head taken back, the pinned bar kept (Sean, 9 Oct 2026, an hour after PR #504: "Actually scratch the header changes")**: `pageHead`
  and `summaryBlock` are PR #503's again: the blue band, the bio, and the Summary line with its xwOBA pills. The design A CSS (`.pha`, `.pbst`) is out of
  `styles.css`. Kept from PR #504: the pinned name / year / Filters bar (`.phpin`, `condensedBar` / `condSync`, which watch the band's own `h2`), the
  minors' Season + Lev freeze, the bold table headers and the pitchers' 162 Game Avg fix. The entry above describes the head as it was for that hour.
* **The pinned bar carries the band's blue Summary (Sean, 9 Oct 2026: "make it so the blue summary stats show instead of the white ones ... when you
  scroll and then also make it so that the name and filter and years button show above it")**: `condensedBar` appends the band's own `summaryBlock`
  inside a `.phead .phpinband > .mplate.pbio`, so it wears the band's colours, pills and red stripe, under the white name / year / Filters row. `condSync`
  turns the bar on as the band's `.pbsum` reaches the bottom of that row. The pinned Summary then sits exactly where the band's was, so there's no
  slide (the transform is off when the bar carries it). Phone 135px, desktop 153px. His screenshot of the white stat tiles was the PR #503 bar.
* **A Baserunning table; Sprint and SB off Standard (Sean, 9 Oct 2026: "get rid of the sprint speed and steals from the standard table and add in a new
  baserunning table and on that one heat map the sprint speed")**: `SB_H` drops Sprint and SB, so Standard reads … OPS ISO wRC+ | fWAR bWAR | Pos.
  `SB_VIEWS` gains **Baserunning** (`br`): G PA | SB CS SB% | Sprint | BsR | Pos (`SBX_COLS.br` / `SBX_BRK.br`).
  - **SB** is the official count.
  - **CS** is his steal attempts minus SB. The attempts are `m.sba` from the season files, appended to `SBX_KEYS` as **`sba`** (so `hist/career-bb.js`
    carries it — regenerated the same day); `sbxCombine` sums it, and the 162-game average scales it.
  - **SB%** is SB over attempts.
  - **Sprint** is filled with its percentile colour among that season's qualified hitters (`sbPool`), in this view only.
  - **BsR** is FanGraphs' baserunning runs (`sab[1]`, `SB_SAB.BsR`), summed in the totals and scaled per 162 games.
  Regular season only, like the Statcast views. Seasons before 2015 and the minors read "–" for CS / SB%.
* **The pinned name row is blue too (Sean, 9 Oct 2026: "make the upper white part be blue")**: `.phpin` and its `.phpinrow` are on `--band2` with a white
  name, so the pinned bar reads as one blue block like the band: the name and the white year / level / Filters buttons over the Summary, with the
  red stripe under it.
* **A red line between the pinned name row and the Summary; lazy files retry (Sean, 9 Oct 2026: "add a line break of red between it and the bottom
  part and also add back in the career stats")**: `.phpinrow` has a 2px `--stripe-line` rule under it, and the pinned Summary drops the band's hairline.
  The career stats had vanished on his phone because `hist/career.js` (4.6 MB) failed to download once, and `ensureScript` marked it failed for the
  whole visit. The season table then said "hasn't been built", and the Summary had no Career row or HR / OBP / OPS. `ensureScript` now tries a failed
  file twice more (1.5 s, then 3 s; `tries`), and the season table's note says "Couldn't load his career stats. Try again", with a button, instead
  of blaming the build.
* **HR / FB by season regrouped (Sean, 9 Oct 2026: "put the fly ball contact ev and brl% with the hr and fb and then put the actual hr to fb ratio with
  the expected and differential")**: `hrfbTable` is Season · Team | **Fly-ball contact**: HR · FB · FB EV · FB Brl% | **HR / FB**: HR/FB · xHR/FB · Diff,
  and the career row follows the same order. Same day: percentile bars in the HR/FB build-up were previewed (screenshots only) and declined — "it's
  fine how it is" — so the build-up keeps its heat-filled His cells.
  **Then the contact first** (Sean, the same hour: "put the contact Ev and brl% first and then have the hr and fb fall into the second section and go
  first"): Season · Team | **Fly-ball contact**: FB EV · FB Brl% | **HR / FB**: HR · FB · HR/FB · xHR/FB · Diff.
* **The pitchers' season table (Sean, 9 Oct 2026: "ERA, FIP, nERA, and SIERA then a line break / Then G, GS, IP, line break / Then k%, bb%, popup%, gb%
  then a line break / Then whiff% and xBB% and then a line break and the position one at the end")**: `SB_P` = ERA FIP nERA SIERA | G GS IP | K% BB%
  PU% GB% | Whiff% xBB% | Pos (`SB_BRK.P`). W, L, H, HR, BB, K, WHIP, K-BB% and Strike% are off it.
  - **Where the numbers come from:** nERA, SIERA, PU% and the three strike rates for xBB% have no home in `hist/career.js`. `build_career.py`'s
    `season_bb` now also writes every pitcher-season from `data.js` and `hist/mlb-*.js` into `hist/career-bb.js` as `pkeys` / `pp` (`SBP_KEYS`:
    nera, siera, pu, strk, fstrk, b3strk). `seasonBlock` attaches them as `l.bp` (`sbpOf`).
  - **xBB%** is `XBBF` run on those strike rates. The totals weight `bp` by batters faced (`sbCombine` returns `bp`), and the 162 Game Avg carries it.
  - **In Split row:** reads the view's `V(p).m`.
  - **Playoffs view:** ERA | G GS IP | K% BB%.
  - **Before 2015:** seasons read "–" for the Statcast columns.
  - **Phone pinned row:** a pitcher's four buttons are tighter there so his name fits.
* **No pinned bar on scroll (Sean, 9 Oct 2026: "ok maybe we actually just get rid of the scrolling headers and not have that at all")**: his page
  no longer pins anything as it scrolls. `playerView` doesn't append `condensedBar` or call `condSync`, so the band, the Summary and the season
  table just scroll with the page, and Filters lives on the band alone. `condensedBar` / `condSync` and the `.phpin` CSS stay in `app.js` /
  `styles.css`, unused (`condSync` finds no bar and returns). The pinned-bar entries above (PRs #504-#509) are history.
* **The B-Ref tables' foot without the blue strip, red rules (Sean, 9 Oct 2026, the xHR/FB tab: "get rid of that weird blue thing separating the
  table and their totals rows", "make the line breaks red")**: every `brTable` table (the card's xHR/FB, xBABIP, Mix and Pitching+ tables, the
  Pitching+ board, home) hides its `tr.gap` row. The first totals row after it draws a 2px stripe-red rule on its top instead. Every group rule
  (`.ge`) and the frozen column's edge (`.f3`) are stripe red, as on the season table. CSS only: the block at the end of `styles.css`. `gap()` still
  builds the row, so taking the block out brings the strip back.
* **The BABIP build-up trimmed (Sean, 9 Oct 2026: "make the blue seven together go away and then make the rest of his contact be a white column and say
  Rest of Contact and then after that just have the luck and final row")**: `renderXbabipTab` draws the seven drivers, then **Rest of Contact** as a plain
  row (± = xBABIP − the running total; its running BABIP is his xBABIP, the tooltip says so), then the Luck and BABIP band rows. "The seven together" and
  the xBABIP band row are gone.
* **HR / FB by season: the raw counts first (Sean, 9 Oct 2026: "put the raw hr and fb columns first and then have the rest in the current order")**:
  `hrfbTable` is Season · Team | **Raw**: HR · FB | **Fly-ball contact**: FB EV · FB Brl% | **HR / FB**: HR/FB · xHR/FB · Diff; the career row
  follows the same order.
* **No "More bio, draft info" button (Sean, 9 Oct 2026: "get rid of the more bio draft info button")**: `pageHead` no longer draws the `.pbmore`
  fold; the bio lines end at Team. `moreBio` and `bioMore` stay in `app.js`, unused. Band 245px on a phone, 317 on a desktop.
* **His page's own filters area; the season table's tab strip ends with the table (Sean, 9 Oct 2026: "fill that blank space with a filters area that
  has every filter included in the filters button as well as the year and levels ones too", "on desktop get rid of this weird blue line that just comes
  out for no reason when the table is done")**: `pageFilters(p, o)` sits between the band and the season table (`playerView`, page branch). It is a
  framed box with a blue head ("Filters", Clear) holding Season and Level (`pageTitle(p, o)._picks.mk()`, the same picks as the band's year), Hitting /
  Pitching for a two-way player (`typeSeg`), Raw / Stuff for a pitcher, and the Filters window's cells. Those come from `filterGrid(p, open, grid,
  short)`, factored out of `filtersWindow`: From, To, Last N, hand, home / away, starts / relief. The cells are one wrapping row on a desktop and
  stacked on a phone. The space over the season table shrinks to 40px (24 on a phone) when the area is there. The band's year and Filters button
  stay. On a desktop `seasonBlock` sets the Regular Season / Playoffs strip's width to the table's (`sc.offsetWidth`, a ResizeObserver on the
  table), so the blue strip no longer runs past the table's right edge. CSS: the "filters area" block at the end of `styles.css`.
* **The BABIP build-up's ± column adds up (Sean, 9 Oct 2026: "I'm also getting lost with this math in the +/- column")**: two things had made it
  read wrong. Each ± was rounded on its own, so a row could show a ± that didn't take the BABIP above it to the one on its row. And the last row's ±
  was his BABIP against the league's *actual* BABIP, a different starting point from the build-up's league xBABIP. Now every ± is the step between
  the rounded running BABIPs (`step` / `R3` in `renderXbabipTab`), Luck carries his BABIP as its running number, and the BABIP row's ± is the whole
  trip from the start (= the sum of every ± above it). The league's actual BABIP is in that row's tooltip. Schwarber 2026: .291 start, steps
  summing to −11, BABIP .280.
* **Tap a build-up step for its note (Sean, 9 Oct 2026: "within babip what is 'rest of contact' could you add a note to it so if you click rest of
  contact a note pops up explaining it")**: in `buildUp` (the xBABIP and xHR/FB tabs) every step with a tooltip draws its name as a button with a
  dotted underline (`noteCell`, `.knotebtn`). A tap opens the note in a full-width row under it (`tr.knote`) and a second tap closes it; a phone has
  no hover. Rest of Contact's note says what it is: the part of his xBABIP the seven straight-line drivers don't capture — exact angles, where each
  ball went, the hard-and-well-aimed combinations. CSS at the end of `styles.css`.
* **The filters area off; the year / level / Filters fixed on the screen as boxy buttons (Sean, 9 Oct 2026: "get rid of the filters box and make it so
  the year, filters, and when applicable the level box stay in the exact same spot on your screen even when you scroll. so theyre not like actually
  part of the header theyre just fixed in that location on the desktop and phone ... make them boxy buttons like this")**: `pageFilters` is no longer
  drawn (it stays in `app.js`; so do `filterGrid` and the `.pgfilt` CSS). `pageHead` puts the year, the level (only when `lvWorth`, i.e. he has more
  than one that year or it's a minors / postseason season; from `pageTitle(p, o)._picks`) and `filtersTog` (Filters ▾, and Raw ▾ for a pitcher) in a
  `.pgfix` group. `pinFix()` (after each player-page render, on resize, and from the Filters window's `place`) leaves a same-size `.pgfixph`
  placeholder in the band and fixes the group at its spot's document position, clamped 8px inside the screen. The group sits where it first draws at
  the top of the page and never moves as the page scrolls, over whatever passes under it. Desktop: one row at the band's top-right, under the sticky
  header. Phone: right-aligned, wrapping to two rows for a pitcher (`max-width: 196px`). The buttons are the Home / Away kind: white, a 1px `#c3d3e3`
  edge, square, navy bold condensed type, 40px (34 on a phone); Filters goes blue while its window is open. The space over the season table is the
  350 / 160px of before again. The CSS block is at the end of `styles.css`.
* **A phone pitcher's fixed group is year over Filters (Sean, 9 Oct 2026: "for pitchers on the phone can you do just year and filters and have the level
  and raw vs stuff go in the filters and put them both on the far right one on top of each other in that style")**: on a phone a pitcher's `.pgfix`
  (class `stack`) holds only the year and Filters, one over the other at the same width, at the far right. The level (when `lvWorth`) and a Raw / Stuff
  segment go into the Filters window: `filtersWindow(p, twoWay, extra)` draws each `[caption, node]` of `extra` under Hitting / Pitching, and
  `filtersTog(p, noSide)` leaves out its Raw ▾. Hitters, and every desktop, are unchanged.
* **One sticky filter bar over the band (Sean, 9 Oct 2026: "make it so there is a single row header above the player card header that just has all the
  filter buttons and scrolls down with you lets do that instead")**: `pageHead` puts the `.pgfix` group (year, level when `lvWorth`, Filters ▾, a
  pitcher's Raw ▾ — on a phone too; the phone-pitcher stack of the entry above is history, `slim` is false) in a `.pgbar` that it hands back as
  `top._bar`, and `playerView` puts it before the band. The bar is `position: sticky`: at `--header-h` under a desktop's sticky site header, at 0 on a
  phone, where the header doesn't stick on this page. It is a white row, right-aligned, with a thin blue-grey rule under it. The fixed-spot pinning is
  gone: `pinFix` returns when the group is in the bar, and `playerView` no longer calls it. The Filters window's `place` looks for `.pgbar .phfilt`
  first. CSS at the end of `styles.css`.
* **A phone's site header sticks on the player page again (Sean, 9 Oct 2026: "make it so the menu and search bar still scroll down with you on
  mobile")**: the `position: static` the phone's `body[data-mode="player"] header.top` had for the old condensed bar is overridden to sticky at
  0 (z-index 60). The filter bar sticks right under it at `--header-h`, and goes down with the header when the Menu is open. The block is at the end of
  `styles.css`.
* **The filter bar full width with his name (Sean, 9 Oct 2026: "on desktop can you make it go across the screen fully and add the player name to it and
  do the same for mobile")**: `.pgbar` leads with `.pgbname` (his name, bold condensed, 24px / 18px on a phone, ellipsised) and the buttons at the
  right. `bleedBar()` (after each player-page render and on resize) gives the bar negative side margins as wide as the page's gaps to the screen's
  edges and the same as padding, so it spans `clientWidth` (no sideways scroll) while its contents line up with the page. On a phone the buttons
  are a little tighter (7px padding, 14px type) so a pitcher's four fit beside his name.
* **The filter bar in the header's blue (Sean, 9 Oct 2026: "make it blue and not white so it fits with the regular header")**: `.pgbar` is on
  `--band2` with a 3px stripe-red rule under it like the site header's, his name white; the year / level / Filters / Raw buttons stay the white boxy
  ones, with white edges.
* **The site header over the filter bar (Sean, 9 Oct 2026: "make it so the menu search goes over the new filter header thing")**: on the player
  page `header.top` is z-index 60 on every layout. The header's menus and the search list sit inside its stacking context, and at the desktop's
  20 they drew under the sticky `.pgbar`'s 40. The block is at the end of `styles.css`.
* **B-Ref's table dimensions, K-BB% for pitchers, no FIP, an Awards column (Sean, 9 Oct 2026: "make the tables have baseball references dimensions
  and font sizes and row heights and then also for pitchers after k% and bb% add in k-bb and heatmap it", "after positions like an awards column",
  "for pitchers get rid of FIP")**:
  - **Sizing**: every B-Ref-dressed table (his season table, the card tabs' tables, the Pitching+ board, home) and the Leaderboard's rows use
    B-Ref's `stats_table` numbers, read off its stylesheet. That is 11px Verdana, line-height 1.25, 3px of side padding, ~23px rows, and column
    names in the same 11px bold. The In Split row grows to its two lines, and the gap strips keep their height. The block is at the end of
    `styles.css`.
  - **Pitchers' season table**: `SB_P` = ERA nERA SIERA | G GS IP | K% BB% **K-BB%** PU% GB% | Whiff% xBB% | Pos | Awards.
    - FIP is gone.
    - K-BB% is filled with its percentile colour among that season's qualified pitchers (`sbPoolP`: an inning per team game, 60 in 2020, from
      `hist/career.js`; `SB_HEAT_P`).
  - **Awards** (both sides, regular season only) come from MLB's record of his awards. `awardsOf(p)` fetches
    `people/<id>/awards` in the browser like the bio and holds them in `AWARDS` by id. It shows "…" while loading and blank on a failure.
    - Kept: MVP, CYA, ROY, AS, GG, PG, SS, HA (Hank Aaron), REL (Reliever of the Year), CPOY, MLB1 / MLB2 (All-MLB), WS MVP, LCS MVP and RC
      (Clemente), in that order, with the full names in the tooltip.
    - Left out: weekly / monthly awards, the minors and team awards.
    - Winners only: MLB's record has no vote finishes, so there is no B-Ref "MVP-1". Judge 2022: MVP, AS, SS, HA, MLB1.
* **One header, no headshot (Sean, 9 Oct 2026: "maybe we get rid of the headshot and then can we condense all of the information into one
  header with the stats of the selected year and the filters buttons")**: his page's head is now one blue block.
  - **The sticky bar**: his name (the page's `h2#modal-title`, 28px; 20px on a phone, wrapping to two lines rather than cutting off) and the
    year / level / Filters / Raw buttons. It runs straight into the band with no rule between them. Once the band has scrolled up under it,
    the bar shows the red rule itself (`stickSync`, class `stuck`).
  - **The band** (`.pbio.pbone`) has no photo and no second name. It holds:
    - one bio line (`bioStrip`): positions, the team (a link to its Leaderboard; the club's code on a phone), B/T for a hitter or LHP / RHP for
      a pitcher, height and weight, and **his age in the season shown** (June 30, B-Ref's way). Born, "(majors)" and the separate lines are gone.
    - Back and the filter chips at that line's right, when there are any.
    - the **selected year's line alone** (`summaryBlock(p, st, true)`, class `yonly`): no "Summary" / year label column and no Career row,
      since the career is the season table's N Yrs row. It still shows the full season whatever the filters (the In Split row has the
      filtered line).
  - `bioLines`, the headshot's `.pbphoto` and the old `nobk` / `nobkm` layouts stay in `app.js` / `styles.css`, unused. CSS: the "one header"
    block at the end of `styles.css`.
* **The bio line sticks with the bar (Sean, 9 Oct 2026: "make the bio stuff scroll with it too")**: `pageHead` puts the bio row (`.pbrow1`:
  `bioStrip` plus Back and the filter chips) inside the sticky `.pgbar`, on a full-width second line under the name and buttons (the bar
  wraps; the name is `flex-basis: 0` so a long one shrinks or wraps to two lines beside the buttons rather than taking its own line). The
  band under the bar is the selected year's line alone, which scrolls away; the bar's red rule shows once it has (`stickSync`). CSS: the
  "bio line in the sticky bar" block at the end of `styles.css`.
* **The Pitching+ tab's pitch column frozen (Sean, 9 Oct 2026, Messick's card: "make the pitch in this table be freeze paned")**: the arsenal
  table's Type column (its head, every pitch's name and All pitches) carries `f1`, so it stays at the left as the table slides sideways, with the
  season table's 2px stripe-red edge (the block at the end of `styles.css`). The over-header's group names slide with the columns.
  **"Pitch" freezes with it** (Sean, the same hour: "like the pitch type"): the over-header's Pitch group is the Type column alone and its cell
  carries `f1`; # and Use% are a **Usage** group of their own.
* **The K% build-up without "The four together", the leftover split in two (Sean, 9 Oct 2026, Messick's card: "get rid of the row that says
  the four together and then make everything else white ... split into like actual predictable stuff and also pure luck ... make them both
  white")**: `renderKArchetype`'s table runs Whiff% · the four dials · **Everything else, repeatable** · **Everything else, luck** (plain rows
  that keep the running K% going), then the K% band row. The split is the leftover's own reliability, `KREL.rest` = 497 (scratch `krest.js`:
  K% − the K% Whiff% implies − the four dials, every 100+ BF pitcher-season 2020-26 against its season's 20+ BF league; year to year r .35,
  talent sd 0.67 K% points, noise 225 / BF, and next season's leftover = 1.02 × the shrunk value): repeatable = BF / (BF + 497) of it (38% at
  300 BF, 58% at 700), luck the rest. The Stuff side keeps one plain "Everything else" row (the models' leftover isn't sampling luck).
* **A walk build-up, Actual before Expected, a percentiles title (Sean, 9 Oct 2026: "below that could you have a table that is the same but is
  for walk rate", "in the pitching plus table put actual before expected", "above the percentile bar stuff could you include a 2026 MLB
  Percentiles header that is centered")**:
  - **Walk rate** (`renderBBBuild` / `BBCONV`, under the K% build-up on the Pitching+ tab, MLB and minors): BB% from what his Strike% alone
    implies (the league's BB% − 0.786 a point of Strike% over the league's), then 1st-pitch Strike% +0.028, 3-ball Strike% −0.202, Whiff%
    +0.107, Zone% +0.134 a point over the league (each on what Strike% leaves; scratch `bbfit.js`, every 100+ BF pitcher-season 2020-26 against its
    season's 20+ BF league, BF-weighted: Strike% alone R² .58, with the four .84), then Everything else, repeatable / luck at the leftover's own
    reliability (`BBCONV.rest` 929, `bbrest.js`: next season = 1.01 × the shrunk value), the BB% band row last. The ± pills are coloured the K%
    table's way turned over (fewer walks red). No stuff model for walks, so both sides read his actual rates.
  - **Act before Exp** on the Pitching+ tab's arsenal table (`PAIRH`, the tab's own `pair`; Act stays grey). The Pitching+ board keeps Exp first.
  - **"2026 MLB Percentiles"** (`h3.pcthd`, the dataset's season, level and kind) centred over the bars on his page, in the season table title's type.
* **The year and level are picked in the percentiles title (Sean, 9 Oct 2026: "make it so that is where you filter by the year and by level so we
  no longer need the year button in the header or the level button just filters and then for pitchers raw vs stuff")**: the sticky bar holds
  Filters ▾ (and a pitcher's Raw ▾) only; `pageHead` hands the season picks over as `top._picks` and `playerView` builds the title from them —
  "2026 ▾ MLB ▾ Percentiles", the year a boxy button, the level a button when `lvWorth` (another level that year, a minors or postseason season)
  and a plain word otherwise (`.pclv`). The CSS is the end of `styles.css` (the `.dd` wrapper's dotted rule and height are cleared there).
* **The headshot back in the bar (Sean, 9 Oct 2026, Messick's page: "add the head shot to the far left and then have the name next to it and push
  the bio stuff over with the name")**: the sticky bar (`.pgbar.pgbar3`) is the round headshot (`.pgbmug`, 64px / 50px on a phone) · a column of
  the name over the bio row (`.pgbtxt`: `h2.pgbname`, then `.pbrow1` with the bio, Back and the chips) · Filters / Raw at the right. `bioStrip`
  wraps every item with its dot in a nowrap `.pbit`, and the line sits a dot's width left of a clipping box, so whichever item starts a line
  loses its dot — a bio that wraps never shows a dot at either end of a line. CSS at the end of `styles.css`.
  **Plain words with Savant's dots (Sean, the same night: "like what we used to have where it just has the dots below if there is a filter ability
  there")**: the title's year and level are plain heading words, no box and no ▾; a word wears the light-blue dotted rule under it (the old `.tsl`
  radial-gradient) only when it has another choice — the year when he has more than one season (`ddList`'s `.solo` otherwise), the level when
  `lvWorth`. The block at the end of `styles.css`.
* **The Career row back under the year's line (Sean, 9 Oct 2026: "on the header where it has the current year stats can you add back the career
  stats below it too")**: the band's Summary is `summaryBlock(p, st)` again — the "Summary" label column, the season's row and the Career row
  (a pitcher's career nERA isn't built, so it reads "–"). The `yonly` mode stays in `summaryBlock`, unused.
* **Vote finishes in the Awards column (Sean, 10 Oct 2026: "show like mvp-1, mvp-8, cya-1, cya-5, roy-1, roy-4, etc and bold any award they won or
  came in first for", then "just show the voting results and award win and hold the win in the awards column I don't need a separate page")**:
  MLB's record (`people/<id>/awards`) has winners only, so the placings come from the **Lahman database's vote shares** (SABR's 2025 release,
  `AwardsSharePlayers.csv` from its Box folder — Baseball-Reference wasn't fetched): `tools/build_awards.py` (repo only, run by hand once SABR
  publishes each January's update; its Box file ids are the 2025 release's and change with a new one) ranks every vote-getter within award × year
  × league by points (a tie shares the better place), maps Lahman ids to MLB ids by birth date and last name against the Stats API's season
  rosters (1990 on: 1,190 players, 2,963 finishes; 7 pre-2015 names unmatched) and writes **`hist/awards.js`** (`window.DRAFT_VOTES = {id: {year:
  [["MVP", 2], ["ROY", 1]]}}`, 68 KB, value-free in `ensureScript`, loaded by `seasonBlock` on a regular-season table). `seasonAwards(awd, id, y)`
  merges it with MLB's winners: MVP / CYA / ROY read "MVP-2" where Lahman has a place (plain "MVP" for a season it hasn't reached — 2026 until
  the January 2027 release), every award he won is **bold** (`td.awd b`), a lower finish plain, the tooltip names the place ("MVP voting: 12th").
  Judge 2017: MVP-2, **ROY-1**, **AS**, **SS**; Skenes 2024: MVP-19, CYA-3, **ROY-1**, **AS**, **MLB1**. No voting page (asked, then dropped).
* **Expected K% / BB% marked in the build-ups (Sean, 10 Oct 2026, Misiorowski's Pitching+ tab: "after the everything else repeatables k% can you
  highlight it in yellow and bold it and after it put like the words expected k% and expected bb% ... make the text literally just to the right of
  it don't adjust the table at all")**: the running K% / BB% on the "Everything else, repeatable" row (the rate his process says, before the luck
  row) is bold on yellow (`td.krk.kexp`, `expMark` in `app.js`, Raw side only — the Stuff side's single "Everything else" row ends at xK%), and the
  words hang off its right edge as an absolutely placed `::after` (`data-exp`), so no column moves; the K% / BB% tables' scroller and the
  `.stuffbox` are `overflow: visible` so it shows. On a phone (~40px of room there) the words stay on one line and the tables' own box scrolls
  sideways to them (`.brscroll:has(.kbuild)` is `overflow-x: auto` under `data-view="mobile"`; Sean, the same morning: "I like how it looks where
  expected k% is one row I just want to be able to scroll that way on mobile too" — a stacked "Exp." / "K%" lasted an hour). The page itself
  stays 390px wide. The block at the end of `styles.css`.
* **Expected BABIP marked; the BABIP row bold (Sean, 10 Oct 2026, Conine's xBABIP tab: "do the same thing for the xbabip table and make the luck row
  blue and bold the bottom babip row")**: `buildUp` gains `mark(word)` (→ `expMark`) and `tag(cls)`; `renderXbabipTab` marks the running BABIP after
  Rest of Contact (= his xBABIP) yellow with "Expected BABIP" to its right (a phone scrolls the table's box to it, as the K% / BB% tables do) and
  tags the bottom BABIP row `kfinal`, bold throughout including its label. The Luck row was already on the blue band and is unchanged.
  **xHR/FB the same way (Sean, minutes later: "get rid of the bolded xHR/FB row and do the same ... highlight bold text with the final one in LD
  brl% and then make luck white and make the bottom row bolded")**: `renderXhrfbTab` has no xHR/FB band row; the running HR/FB after LD Brl% is
  marked "Expected HR/FB", Luck is a plain white row (± = HR/FB − that running number, carrying it to his HR/FB), and the HR/FB band row is
  `kfinal`. A season without the contact numbers still shows its "xHR/FB –" band row.
* **The K% / BB% tables scroll to their words on an iPhone too (Sean, 10 Oct 2026: "make the pitcher k and bb tables the exact same way you did for
  xbabip and xhr/fb with how I can now scroll")**: an iPhone doesn't count the absolutely placed "Expected …" label in a scroller's width, and the K% /
  BB% tables are narrower than a phone, so they never scrolled there (xBABIP / xHR/FB did only because those tables are wider than the screen). On a
  phone a `table.kbuild` holding a `td.kexp` carries a transparent 120px right border that the words sit in, so the table itself is wider and its box
  scrolls on every browser. The block at the end of `styles.css`.
* **The xBABIP Luck row plain (Sean, 10 Oct 2026: "make the luck column be white again and not bolded blue")**: `renderXbabipTab` draws Luck as a
  plain row (`b.row`) between the marked Expected BABIP and the bold BABIP band row, as the xHR/FB tab's Luck is; the PR #543 blue Luck row is history.
* **Boxy buttons everywhere (Sean, 10 Oct 2026: "make all of the sites buttons be the like boxy mix instead of the softer edges ones")**: the
  block at the end of `styles.css` (20 roots) sets `border-radius: 0 !important` on every button, pill, tab, segment, page number, search box
  and input — the less-slop pass's 4px corners and the warm pass's pills give way to the player page's square year / Filters look. Cards, menus,
  the popup and the circles (headshots, the bars' bubbles) keep theirs.
* **A Batted Ball Quality tab (Sean, 10 Oct 2026: "add a tab that is batted ball quality that shows these numbers and then also has a subgroup of
  babip showing xbabip percentile bar and babip percentile bar and then hr/fb which shows xhr/fb and actual hr/fb")**: `BTABS_H` = Mix · **Batted Ball
  Quality** · xBABIP · xHR/FB (`renderBbqTab`, key `bbq`), drawn in the Mix tab's percentile-bar grid: Avg EV by type (FB · LD · GB), Barrel% by type
  (FB · LD), **BABIP** (xBABIP · BABIP, the card's view ranked among the pool's qualifiers, Lg the qualifiers' mean) and **HR/FB** (xHR/FB · HR/FB for
  the card's MLB regular season from `hist/career.js` + `career-bb.js`, ranked among that season's qualified hitters via `hrfbLeague`, Lg the league
  HR/FB; full season whatever the filters). **Then in the card's own charts** (Sean, the same evening, from the card's Results / Batted-Ball Quality
  bars: "make the batted ball quality tab look like this and have it have sections of Fly Balls which has fly ball ev and barrel % then line drives
  with the same metrics and then gbs which just has gb ev and then have the babip and hr/fb one", "get rid of the same batted ball quality stats at
  the bottom of the batted ball mix tab"): `renderBbqTab` builds the rows by hand for `pctChart` in a `.pctcols` pair — left Fly Balls (Avg EV ·
  Barrel%) · Line Drives (Avg EV · Barrel%) · Ground Balls (Avg EV), right BABIP (xBABIP · BABIP) · HR/FB (xHR/FB · HR/FB); a phone stacks them. The
  Mix tab's Avg EV / Barrel% blocks are off (`typeBlock` stays, behind `if (false)`).
* **Rest of Contact split by batted-ball type (Sean, 10 Oct 2026: "with rest of contact in xbabip is there a way to break any of those down into
  broader categories", then "keep the current 7 the way they are ... and then split out rest of contact")**: the xBABIP build-up keeps its seven
  driver rows and replaces the single Rest of Contact row with **Ground-ball contact · Line-drive contact · Fly-ball contact · Everything else**.
  Each type's row: His / Lg = his expected hit rate on that type's non-HR balls in play against the qualified hitters' (heat by his percentile
  among them, 10+ balls), ± = his share of that type × (his rate − the league's), less what the rows above already credited to it (GB EV, Sprint
  and Oppo% on grounders, LD EV on liners; fly balls have no row above). Everything else (popups, the mix priced exactly rather than on the
  straight lines, untyped balls) is the remainder, so the rows still end on his xBABIP (marked "Expected BABIP"). **Build**: `pa_rows` keeps, per
  type, the directional xBA less home runs (`xhgb xhld xhfb xhpu`) and the non-HR balls in play (`bngb bnld bnfb bnpu`), appended to
  `HITTER_DAY`, so they add up to xBABIP's own numerator / denominator (checked on a synthetic frame, scratch `synth_xbt.py`); `build_hitters`
  writes **`ctx.xbt`** = `[[balls, expected hits]]` in GB / LD / FB / PU order (`XBT` in `app.js`), and `V()` re-derives it from the day rows in a
  window or split. A file built before the fields shows the single Rest of Contact row. 2026 carries it from the next build; past seasons at a rescore.
* **Direction rows on the Batted Ball Quality tab (Sean, 10 Oct 2026: "for fly balls in that tab can you add pull %, and then for line drives can
  you add pull %, also center %, and oppo %, and then for gbs can you add oppo %")**: `renderBbqTab` adds Fly Balls ▸ Pull%, Line Drives ▸ Pull% ·
  Center% · Oppo% and Ground Balls ▸ Oppo%, each his share of that type ranked among the pool's qualifiers (10+ balls, 20 qualifiers needed).
  Fly balls and liners come from the Mix buckets (`ctx.mix`); grounders from a new **`ctx.gbdir`** = `[pulled, straightaway, oppo]` (the build's
  `gbp / gbc / gbo` flags in `pitch_flags`, appended to `HITTER_DAY`, re-derived in `V()` in a window). Coloured for BABIP and power, from
  Savant's 2025 non-HR balls in play: a pulled liner is a hit .659 against .589 centre / .588 oppo (pulled stays best at equal EV up to ~105 mph),
  so LD Pull% reads red when high and LD Center% / Oppo% blue when high; an oppo grounder is a hit .354 against .306 centre / .198 pulled, at every
  EV band (lefties' oppo grounders .428), so GB Oppo% reads red when high. The grounder row shows once a build carries `gbdir` (2026 at the next
  `steps=mlb` run, past seasons at a rescore).
  **Then (Sean, the same evening: "remove direction from line drives since it really doesnt appear to matter", "for grounders basically just show
  pull rate and make it so higher pull rate for gbs is bad and lower better")**: Line Drives is Avg EV · Barrel% with no direction row, and Ground
  Balls is Avg EV · **Pull%** (`gbpull`, from `ctx.gbdir`, its percentile turned over so a low pull rate reads red). Fly Balls keeps Pull%.
* **Pull FB% is a share of all balls in play (Sean, 10 Oct 2026: "i dont want the % of fbs pulled i want the % of total batted balls that were
  pulled fly balls")**: the card's Batted-Ball Distribution bar `pullfb` (set in `V()`) is pulled fly balls over every ball in the Mix buckets
  (`ctx.mix`, bunts out), and so is the season table's Batted Ball Distribution column — `season_bb` in `tools/build_career.py` divides by the whole
  mix, and `hist/career-bb.js` was regenerated (`build_career.py bb`; only `pullfb` changed). Raleigh 2025 / 2026: 20.4 / 19.6. The Batted Ball
  Quality tab's **Fly Balls ▸ Pull%** stays the share of his fly balls that were pulled (Sean: "in the batted ball quality tab i want it to remain
  what it is"), 45.2 for Raleigh 2026.
* **xHR/FB on a minors card (Sean, 10 Oct 2026: "the xhr/fb tab does not update for minor leagues at all like the xbabip tab does")**: on a
  minors dataset `renderXhrfbTab` builds the HR/FB build-up from the card's own level, season and view instead of his MLB career line —
  `hrfbView(p)`: home runs from the day rows (`V()`'s hitter ctx carries `HR` in a window / split; the full season sums `rowsOf`), fly balls
  = his fly balls + popups from the Mix buckets (a minors file can't tell which homers were liners, so they aren't added the way MLB's count
  adds them), FB EV / FB Brl% / LD Brl% off `V(p).m`; `hrfbLevel(g)` = the same numbers over the card's reference pool (FB-weighted, 20
  qualifiers needed), cached per `viewKey`. Same `XHRFB` weights against the level's league. Double-A and below have no tracked contact, so
  they show League → HR/FB with "no expected HR/FB". The HR / FB by season table under it stays his MLB seasons. Tibbs (AAA 2026): league
  14.1%, xHR/FB 24.8%, HR/FB 22.7%; last 150 PA 19.0 / 23.5.
* **Pull share of fly balls in xHR/FB (Sean, 10 Oct 2026, on Liam Hicks's 2026: "can you add the pull rate into the formula? and see if it works/cases
  where it really would")**: `XHRFB.d` = +0.332 a mph of FB EV, +0.401 a point of FB Brl%, +0.218 a point of LD Brl%, **+0.094 a point of Pull FB%**
  (`pfb` = the share of his fly balls he pulled, `pfbOf(o)` = pullfb / fb, since `pullfb` is a share of every ball in play), each against the
  season's FB-weighted league; `hrfbFit(bx, lg)` picks the tier (d → c → a → b) for `xHrfb` and both build-ups, `sbxOf` / `hrfbFill` / `hrfbView`
  carry `pfb`, `hrfbLeague` / `hrfbLevel` average it, and the build-up has a **Pull FB%** step after LD Brl%. Scratch `xhrfb3.js` / `xhrfb4.js`,
  every 300+ PA hitter-season 2015-26: held out by season r .883 / rmse 3.21 against .877 / 3.29; on a hitter's year-to-year change r .740 against
  .718, and for the 442 pairs whose pulled share moved 10+ points the miss on his HR/FB change drops 3.73 → 3.30 points; next season's HR/FB r .640
  against .652 (it explains the season, it doesn't forecast better). Pull share's Savant Pull Air% / Pull% versions did a little less; a pull × FB EV
  term (pull worth more on softer fly balls: +0.165 a point at 86 mph, +0.059 at 95) matched it on the changes and runs negative for slap hitters,
  so it's out. Within a hitter's own change a pulled-share point is worth ~0.15. Hicks: 2025 pulled 28.6% → xHR/FB 5.7% (HR/FB 7.7%), 2026 35.1%
  → 7.5% (12.0%) — the pull change is ~0.6-1 point of HR/FB (~1-1.5 homers), the rest of his jump is volume and luck. Most raised in 2026:
  Arenado (50% pulled) 11.6 → 14.3, Paredes 8.0 → 10.6; most lowered: Turang (8%) 15.1 → 13.6.
* **LD Pull% in the xBABIP build-up; what the contact rows are (Sean, 11 Oct 2026: "can you add LD Direction or maybe call it LD Pull %? And then
  for grounders and fly balls what explains the contact one for them")**: `XBAB` is eight drivers — **LD Pull%** (`ldp`, the share of his line
  drives pulled, from `ctx.mix`: ld_p / (ld_p + ld_c + ld_o)) after LD EV, refit with it (scratch `xbfit8.js`, same 3,321 hitter-seasons: ld 3.64,
  pu −3.16, evgb 2.13, evld 1.18, ldp 0.27, spd 5.90, oppo 0.84, fb −0.93; held out r .767 → .769). Line-drive contact now subtracts LD EV and LD
  Pull%. The type rows' notes say what's left in each (scratch `typex.js` / `resyty.js`, every 300+ PA hitter-season 2015-26): a grounder's
  expected hit rate is mostly speed and EV (R² .45 with Oppo%), its leftover the angle (low and hard vs a chopper) and where in the infield,
  repeating at r .22; a liner's leftover beyond EV and pull is the angle inside the band and which liners he hit, r .05 (noise); a fly ball's
  in-park hit rate is flat across FB EV (~.11-.12 — hard ones leave or are caught at the track), the leftover is bloops and flares, r .19. The
  "Everything else" note says eight.
* **One Noise row (Sean, 11 Oct 2026: "group those into everything else and call everything else noise")**: the xBABIP build-up runs the eight
  drivers, then a single **Noise** row (the step to his xBABIP, marked "Expected BABIP"), Luck, BABIP — the Ground-ball / Line-drive / Fly-ball
  contact rows and "Everything else" of the two entries above are gone (their leftovers repeat at r .22 / .05 / .19). `ctx.xbt` and the day
  fields stay built and unread.
* **Sprint scaled by grounders (Sean, 11 Oct 2026: "How real is the sprint speed adjustment to babip? ... Matt Olson's -12", then "Yeah I'd like it
  to scale")**: speed is real (actual BABIP takes 6.2 points a ft/s against the model's 5.9, and BABIP − xBABIP doesn't track speed, r .03) but it
  works through grounders only — a grounder's expected hit rate gains ~12.6 points a ft/s, a liner or fly ball ~0. The Sprint row is now
  `XBAB.spd` 13.58 × (his sprint − the league's) × his GB% / 100, the others refit with it (scratch `spd2.js`: ld 3.67, pu −3.14, evgb 2.15, evld 1.23,
  ldp 0.26, oppo 0.84, fb −0.91; held out r .769 → .771). 2026: Olson −12 → −11, Witt +16 → +13, Schwarber −10 → −7; the difference goes to Noise.
* **Sprint = speed's measured mechanism (Sean, 11 Oct 2026: "re evaluate and see if the sprint speed impact on total babip is truly as big", "only
  about 83% of grounders it may apply to and then that is likely also only say 40-50% of non homer batted balls")**: every 2024-26 grounder from
  Savant's play-by-play (scratch `gbsav2.py` / `gbyrs.py` / `spdre.py`, 812 hitter-seasons, the fielder from `hit_location`): speed moves the infield
  hit rate +.014 a ft/s with batting side and grounder EV held equal (side: an all-lefty hitter −.022, the short throw from the right side; the
  league .088, infield hit rate repeating at r .46) and nothing else — grounders reaching the outfield +.0005 a ft/s, liners / fly balls ~0. 83% of
  grounders are fielded in the infield. The row is `XBAB.spd` = 14 × 0.83 × (his sprint − the league's) × his grounders' share of his non-HR balls
  in play (`gbShare`, from `ctx.xbt`; GB% for a file without it) — 5.1 BABIP points a ft/s at the league's 44%, against actual BABIP's 5.0
  (side-controlled) and the model's 5.4; the other weights refit with it fixed (scratch `spd3.js`: ld 3.64, pu −3.15, evgb 2.11, evld 1.20, ldp
  0.27, oppo 0.86, fb −0.94; held out r .770). 2026: Simpson +15, Witt +12, Elly +6, Ohtani +2, Schwarber −7, Olson −10, Alonso −13. Elly's
  realized infield hits run under his speed three years running (43 on 463 against ~53); that lands in Luck, not Sprint.
* **The Fantasy tables in B-Ref's dress (Sean, 11 Oct 2026: "make all of the fantasy tables be the baseball reference table design that we have for
  everything else")**: every table under Fantasy is a `table.sbt.brt` now — the column names on the band, gridlines, 11px Verdana rows, a 2px red
  rule where a group ends, heat filling whole cells.
  - **Fantasy page** (`renderFTable`, class `fbt`): Rk · Player frozen (`f1` / `f3`, `--sbw1` measured), Tm and Pos their own columns (the name line
    under the name is gone), the column names `sortbtn`s with the sorted one lit (`th.lit`), the sorted column and Trend / Δ filled by `heatTd`;
    the rows' box is `.fscroll.brscroll` with its header pinned on a desktop; a phone keeps the floating copy of the header (`fFloatHead`, now
    `sbt brt fbt fhead-table`, given the same `--sbw1`).
  - **Claude rankings** (`cltbl`, plus `pbt` for the Pitching+ board's pinned headers): Rk · Pitcher frozen, Tm · Age, over-header groups
    "2027 projection" / "2026", Proj pts and Pts/GS filled; a row still opens his comment (`clcomment`), a name opens his page.
  - **Weekly Planner** (`pwt`, built by `brTable`): Pitcher / Hitter · Tm · Role or Pos as columns, projected points bold.
  - **The card's Fantasy tab**: By season (`fantyrs`, the current season `cur`, Total a band row, Pts/PA filled) and the game log (`fantlog`).
  - **Mock Draft room**: the player list (`mktable`: ADP · Player · Tm · Pos · Proj · $ · action), Teams (`mkteams`), a team's roster (`mkteam`,
    with a Slot / Player / Proj / $ header now) and the final standings (`mkdone`).
  CSS: every `:is(#xboard, #modal, #pitchboard, #hub)` B-Ref rule now names `#fboard` too, and the block "The Fantasy tables in B-Ref's dress" at
  the end of `styles.css`. The old `.ftable` / `.pwtable` / `.cltable` rules stay but no table carries those classes on these pages. Headless phone
  and desktop on each (the planner with a mocked schedule).

* **Talent xwOBA (Sean, 11 Oct 2026: "a true talent xwoba ... based purely on their talent and completely removes noise ... batted ball mix, k
  rate, bb rate, xbabip minus luck and noise, and xHR/fb rate", then "add it to the leaderboard and add a build tab for it ... after xwoba on the
  player page stat table ... a percentile bar above xwoba ... for every season")**: wOBA rebuilt from expected rates only — **xK%** (the hitter
  fit, `xKFrom`), **xBB%** (`TW_XBB`: the league's BB% moved by Chase% −0.448 a point, Z-Swing% −0.030, O-Contact% +0.034, Z-Contact% −0.113,
  the share of his pitches in the zone −0.539 — pitchers attack a hitter without power — and EV90 +0.056; every 300+ PA hitter-season 2015-26
  against its season, held out by season r .86 / 1.5 points), his own **HBP** rate, **xHR/FB** (`XHRFB` against the dataset's own HR over fly
  balls + popups) on his fly balls + popups per ball in play (the Mix buckets), the **eight-driver xBABIP** (`XBAB`, the xBABIP tab stopped
  before Noise / Luck) on the other balls in play, and the directional model's **extra bases per hit** ((xSLG − 4·HR) / (xBA − HR)), at linear
  weights `TW` (BB .69, HBP .72, 1B .88, 2B 1.25, HR 2.03), each dataset scaled so its 300+ PA hitters average their real wOBA
  (`talentLeague`, full-season league per `DS.key`; `talentCore`, `talentOf(p, v)` on the view in `V()` → `m.txw`, and `v.tal` keeps the
  pieces). **Talent proj.** (`txwp`) = league wOBA + (talent − league) × PA / (PA + 300). Tested (scratch `twcore.js` / `twtest.js`, 1,819
  back-to-back 300+ PA seasons 2015-26): next season's wOBA r .536 against xwOBA .437 and wOBA .479; year to year .663 (xwOBA .539); the
  projection's regression of 300 PA forecasts best (xwOBA needs 525); its pieces repeat better than the rates they replace (xK% .85 / K% .83,
  xBB% .78 / BB% .71, the drivers' xBABIP .60 / BABIP .41, xHR/FB .74 / HR/FB .62). Where: `SIDE_H` / `LB_EXTRA_H` columns **Talent xwOBA**
  and **Talent proj.**, first in the hitters' Standard and Advanced sets after the xwOBA headline (`state.lb.twAdd` moves a saved list that
  still equals either set once), Filters ▸ Stats after wOBA; the card's Results bar above xwOBA (`PCT_COLS_H`); a **Talent** card tab
  (`BTABS_H`, `renderTalentTab`): the build-up from the league's pieces swapping in his one at a time (xK%, xBB%, HBP, xHR/FB, fly balls,
  xBABIP, extra bases — `twRaw`) to his talent xwOBA (marked yellow), then Next season (full season only), and a **Talent vs actual** table
  (K%, BB%, HR/FB, BABIP, bases per hit, wOBA, xwOBA); and the season table's **Talent xwOBA** column after xwOBA (`SB_H`, `SBX["Talent
  xwOBA"]`, heat-mapped among the season's qualifiers, the totals by PA over the seasons that have one, In Split from the view; not in
  Playoffs) from `hist/career-bb.js` **`txw`** (appended to `SBX_KEYS`; `build_career.py`'s `talent_league` / `talent_of` are the same
  arithmetic on each season file — 7,530 of 7,539 hitter-seasons 2015-26, within .0005 of the app). **Data**: the build now writes `m.zsn`
  (Zone% seen, `ZoneSeen_pct`), `ctx.HR` and `ctx.HBP` on every hitter and appends **`hbp`** to `HITTER_DAY` (so a window re-derives the HBP
  rate; older files use the season's); `V()` re-derives `zsn` from `zpit` / `opit`. `data.js`, every `hist/mlb-YYYY.js` and every minors file
  were patched in place the same day (scratch `patchtw.js`: zone% seen and HR from the day files, HBP from `career.js` / `minors.js`). The
  minors read on the level's own league with MLB's weights; Double-A and below have no tracked contact, so no talent xwOBA. A span of seasons
  has none either.
* **Talent xwOBA takes half his actual K% and BB%; richer xK% / xBB% tested (Sean, 11 Oct 2026: "Yeah sure", to blending them, then "not sure if
  there is a better xk and xbb model or not but look at that too")**: talent xwOBA's K% piece is half his K%, half xK% (`XKH`), and its BB% piece
  half his BB%, half xBB% (`TW_XBB`) — `TW.act` 0.5 in `app.js` (`talentCore` keeps the fits as `xkFit` / `xbbFit`), `TW_ACT` in
  `tools/build_career.py` (`talent_of`), `hist/career-bb.js` regenerated. Why (scratch `twk.js`, the same 1,819 back-to-back 300+ PA pairs): K% and
  BB% settle faster than anything else a hitter does — next season's K% r .831 from his K%, .806 from xK%, .834 half and half (best 70 / 30, .836);
  BB% .712 / .711 / .735 (best 50 / 50); talent xwOBA's next-season wOBA r .536 → .542, and 300 PA is still the projection's best regression. The
  Talent tab's build-up steps read K% / BB% (the tooltip gives both halves); its Talent vs actual table shows the fits, xK% / xBB%, against his
  rates. **Tested and left out** (scratch `xkb.js` / `twn.js`; season-centred, held out by season; hitter fouls per contact = (swings − whiffs −
  balls in play) / (swings − whiffs) from the day rows): an xK% with fouls per contact added (whf .854, zsw −.282, osw −.284, strk .597, fpc .498)
  is much better same-season (r .931 → .967, 2.16 → 1.51 points) and next season (.806 → .823), and an xBB% with fouls per contact, Whiff% and
  Barrel% a little better (.873 → .895 same, .709 → .726 next) — but both make talent xwOBA worse (.528 / .533): a hitter who fouls a lot strikes
  out more, yet those extra strikeouts cost him nothing in next season's wOBA (next wOBA on talent + the new − old xK% gap: weight 0.0000, where
  his actual K% − xK% carries −.0011 a point). P/PA, strike rate seen, age, pitches-seen zone rates and fits trained on next season's rate added
  ≤ .01. The splits of extra bases into doubles / triples (.522), HBP shrunk or set to the league (.533; HBP repeats at r .65) and pieces of
  BABIP noise / luck put back (+.004, not talent) were tested the same day and left out. The site's displayed hitter xK% is unchanged.
* **Talent xwOBA's HR piece on exit velocity alone (Sean, 11 Oct 2026: "represent the skills a player has that lead to production ... hitting fly
  balls and ignoring the intricate launch angles within those fly balls", then "ship #1")**: inside talent xwOBA, xHR/FB = the season's HR / (fly
  balls + popups) + 0.104 + 1.365 a mph of FB EV + 0.828 a mph of EV90 + 0.096 a point of Pull FB% (the share of his fly balls pulled), each against
  the season's 300+ PA hitters PA-weighted (`TW_HF` / `L.twh` in `app.js`, `TW_HF` / `L["twh"]` in `tools/build_career.py`; `XHRFB` the fallback
  for a file without FB EV / EV90) — no barrels, a launch-angle window inside the fly ball. Every 300+ PA hitter-season 2015-26 (scratch `tw3.js`):
  a season's HR/FB r .845 against the barrel fit's .883 but next season's .690 against .668; talent xwOBA's next-season wOBA r (held out by season)
  .551 → .556, year to year .682 → .709. The xHR/FB tab keeps the barrel fit (it explains the season). `hist/career-bb.js` regenerated; app and
  build agree within .0005 over 7,530 seasons. **Tested the same day and not shipped**: the extra-bases piece rebuilt from skill rates instead of
  the directional model (−.008 — the per-ball model knows something about doubles the rates don't); sprint speed beyond its BABIP role (+) and
  overall Pull% (−) as extra steps (+.009 together, weights fitted on next season); age in Talent proj. (+.01, aging rather than a skill). Every other
  skill stat (Whiff%, chase, contact, Barrel%, LD%, FB%, FB EV …) added nothing on top of talent xwOBA for next season's wOBA. Sean can have the
  speed / pull steps or the age term if he asks.
* **GB Pull% in xBABIP (Sean, 11 Oct 2026: "add in ground ball direction to the xbabip formula since that isnt really something noisy like the
  specific launch angle within a line drive")**: `XBAB` is nine drivers — **GB Pull%** (`gbp`, the share of his grounders pulled, `ctx.gbdir`)
  after GB EV, scaled like Sprint by his grounders' share of his non-HR balls in play (it only touches grounders): ld 3.74, pu −3.14, evgb 2.03,
  **gbp −0.95**, evld 1.21, ldp 0.28, spd 14 × 0.83 (fixed), oppo 0.40, fb −0.73. Fitted on every 2015-26 grounder from Savant's play-by-play
  (scratch `gbdirfetch.py` / `gbfit.js`, `hc_x / hc_y` through the build's own pull line — 2026 matches the build's `gbdir` exactly), every
  300+ PA hitter-season (3,321), held out by season r .770 → .775; the weight is steady across the shift ban (−0.90 for 2015-22, −0.99 for
  2023-26); overall Oppo% falls .86 → .40 because it had been carrying the grounders' direction; next season's BABIP from the drivers r .386 →
  .389; talent xwOBA (which uses the same drivers — `TW_XBAB` in `tools/build_career.py`, `talentCore` in `app.js`) forecasts next season's
  wOBA at r .5476 against .5473. **Data**: `hist/mlb-2015…2025.js` patched in place the same day with `ctx.gbdir` from that play-by-play
  (scratch `patchgbdir.js`; their day rows still lack `gbp / gbc / gbo`, so a date window or split on a past season shows "–" for the row until
  a rescore); `build_career.py` appends **`gbp`** to `SBX_KEYS` and the BABIP-by-season table has a GB Pull% column; `hist/career-bb.js`
  regenerated (app and build talent xwOBA agree within .0005 over 7,530 seasons). The Noise row's note now says what's left: angles, where liners
  and fly balls went. Kody Clemens 2026 (78.3% of grounders pulled against 61.1%): −6 BABIP points, Noise −18 → −14.
* **GB Pull% weighted by batter side (Sean, 11 Oct 2026: "factor in the batter side for the xbabip model since it clearly makes a difference")**:
  every 2024-26 grounder from Savant (scratch `dirfetch.py` / `dirbb.py`, 155,000 grounders, 89,000 liners), the same hitter-season's oppo −
  pull BABIP: righty +.089, lefty +.261 (a lefty's pulled grounder .170 BABIP, his oppo one .429; a righty's .215 / .306). `XBAB.gbp` is now only
  the sign and **`XBAB_GBP`** / `xbabW(k, bats)` give his side's weight — **righty −0.61, lefty −1.48, switch hitter 70% lefty** (he bats left
  against the right-handers he mostly faces), from `p.bats`; the other drivers refit with it (scratch `gbside.js`: ld 3.73, pu −3.16, evgb 2.05,
  evld 1.24, ldp 0.29, oppo 0.41, fb −0.72; held out r .7751 → .7769, next season's BABIP .3658 → .3672; a separate lefty level term and centring
  each side on its own league added nothing). Talent xwOBA carries it (`twInputs(…, bats)`, `TW_XBAB_GBP` in `tools/build_career.py`): next
  season's wOBA r .5476 → .5488. The row's Lg is still the whole league's GB Pull% (61% in 2026; righties 56, lefties 65). `hist/career-bb.js`
  regenerated, app and build within .0005. Line drives: pulling is best for both sides (same hitter, pull − oppo +.06 BABIP, +.11 wOBA), so LD
  Pull% stays one weight. Kody Clemens (bats left) 2026: GB Pull% −11 BABIP points, Noise −10.
* **The desktop Leaderboard in a window again; one Filters button (Sean, 11 Oct 2026: "i dont really like the look of this not being a separate
  window can you make it like that again, and then also make it so there is no hitters rp sp stuff since that is in the filters button")**: on a
  desktop the Leaderboard / Recent `main.wrap` is a card again — a hairline frame (ink at 22%), 6px corners, the surface, 14px / 18px of padding —
  and the rows' box `#bscroll` has its own hairline frame and hugs its columns (`width: max-content`, at most the card's width), as a phone's has
  been since 9 Oct; only the rows scroll, as before (the block at the end of `styles.css`). `renderToolButtons` under `onePage()` draws one
  Filters button on both layouts, labelled with who's listed ("Hitters filters", "SP filters (1)" — `posBtnLabel`); the desktop's Hitters · SP ·
  RP segment (`.posseg`) is gone, the choice being the dropdown's Position tab. The Standard ▾ and season pills stay beside it.
  **Then only the table** (Sean, minutes later: "make it so the only window is for the leaderboard itself"): the card round the page is gone again
  (`main.wrap` frameless as before); the framed, column-hugging `#bscroll` is the one window. Filters, the pills, the count and the title sit on
  the page ground over it.
  **Centred, a border and a shadow** (Sean, the same evening: "can you center the table on the page and give it a border and shadow"): the
  rows' box sits in the middle of the page on a desktop (`margin: 0 auto`), with a firmer 1px edge (ink at 45%), the surface behind it and a
  soft shadow on both layouts — the one shadow on the site, asked for. Filters, the count and the title stay at the left.
  **The controls over the table** (Sean, minutes later: "make it so the other label and the filter buttons above are over the table"): on a
  desktop `#board` is `width: fit-content` and centred, so it takes the table's width — Filters, the count and the title start at the table's
  left edge and the title's red rule runs the table's width (capped at the page's, where a wide list scrolls inside its box).
* **The header's page words evened out (Sean, 11 Oct 2026: "could you fix how this header looks button wise")**: on a desktop Home · Leaders ·
  Pitching+ · Fantasy ▾ · ⋯ are one white condensed 17px / 600 with 22px between them (they had 2-3px); Fantasy's word has the links' weight (it
  was 500) with its ▾ 3px after it, the ⋯ menu is its dots alone (no ▾), the current page's white rule sits under its word only, and the search
  box is 28px clear of the words. A phone's ☰ Menu is untouched. The block at the end of `styles.css`; its rules name `.modes > a` /
  `.modes > .modesel` but set no `display` (an `inline-flex` there showed the hidden Leaderboards menu and Appearance link).
  **Then buttons** (Sean, minutes later: "can you make them buttons"): each page is a square button on the blue band — a 1px white edge, white
  words, 32px tall like the search box, 8px apart, padding 14px; the current page filled white with navy words (no underline), hover and an open
  menu a white wash; the search box sits 26px after the ⋯ (the header's own gap). The next block at the end of `styles.css`.
* **The Leaderboard's dropdown and top row slimmed (Sean, 11 Oct 2026: "get rid of the filters tab here, put the year stuff in the dates as well as the
  minimum pa, and then i dont need the team filter box ... make the grey text that says what the table is filtered on go next to the filter buttons,
  and get rid of the year one ... put the like custom advanced batted ball stuff in the stats tab ... select advanced and it selects all of the advanced
  stats ... move the header of the table the your batting up and make the table a bit taller")**: on the Leaderboard / Recent (`onePage()`, both
  layouts) the Filters dropdown's tabs are Position · Stats · Splits · Dates · Table format — `grpTabsNow` drops `filters`, a saved `panel` /
  `panelTab` of filters opens Dates (`renderModal`), and the button opens on Position by default. **Dates** leads with Season and level (`#lbseason`,
  One / Multiple seasons in a row, the year and level pickers beside "Season") and ends with **Minimum** (the Min PA / IP box, Per page on a phone,
  the pool note; Recent's own minimum there too). **Position** starts with the name search (`#searchbox`); there is no team box — a team picked from a
  player's page shows as a "NYY ×" chip there to clear it. **Stats** starts with the column sets as buttons (`lbSetButtons` / `lbApplySet`: Standard ·
  Advanced · Batted ball · Plate discipline (· Pitching+ for pitchers), one tap ticks that set; a pressed, disabled Custom when the ticks match none).
  The row above the table is the Filters button with the count right beside it ("267 hitters · 2026 · 300+ PA"); the Standard ▾ and season pills are
  gone from it (`renderLbTabs` removes its row under `onePage()`; `lbSetPill` / `lbSeasonPill` stay in `app.js`, unused there), and the title sits right
  under that row, so the table starts ~50px higher and is that much taller. Rankings / Draft board keep their Filters tab. CSS: the blocks at the end
  of `styles.css`.
* **A phone's Leaderboard lists everyone again (Sean, 11 Oct 2026: "on the phone can you make it table wise include the whole dataset so we dont need
  the page buttons, be prepared to keep them in just in case i do not like the speed")**: `PHONE_ALL = true` in `app.js` (beside `phonePages`) makes
  `pageWindow` one page on a phone too, so there are no page numbers, the count reads "267 hitters · 2026 · 300+ PA", and Dates ▸ Minimum has no Per
  page. **To put the pages back, set `PHONE_ALL = false`** — everything else is unchanged. Kept fast: each phone row carries `content-visibility:
  auto; contain-intrinsic-size: auto 23px` (the real row height, so a restored scroll lands right), so rows off the screen skip layout and paint;
  `fitNameCol` returns at once on a phone (its width is fixed at 116px — reading styles there forced a layout of every row); and the phone's
  long-name step-down measures on a canvas (`textWidth`) instead of reading each row back. Headless at 4× CPU, switching to all 541 pitchers:
  ~6 s listing everyone before these, ~3.4 s after, against ~1.1 s for 25 a page.
  **Then pages again, the numbers under the table** (Sean, minutes later: "on mobile have separate pages and ... make the page buttons be locked in at
  the bottom of the table so they're always there and make it so that is where you scroll between pages and select how many per page"):
  `PHONE_ALL = false`; a phone's page size is `phSize()` = `state.lb.phSize` (25 by default, 25 / 50 / 100 / All, kept apart from Rankings'
  `pageSize`), and `renderPager` draws the ‹ 1 2 … › numbers and a **Per page** select into `#pagerbot` (class `phbot`) — the bar right under the
  rows' box, inside the table's frame, always on screen since only the rows scroll. The top line keeps the count ("1–25 of 267"); Dates ▸ Minimum has
  no Per page. The content-visibility rows and the canvas name-fit stay (they help a 100 / All page too). CSS at the end of `styles.css`.
* **The Filters row midway (Sean, 11 Oct 2026: "make the filter button have equal distance between the red line and the your batting")**: the gap from
  the header's red line to the Filters button equals the gap from the button's foot to the title's capitals — ~8px on a phone (`#pagertop`
  padding-top 4px, `#lbtitle` margin-top 2px), ~12px on a desktop (`#pagertop` margin-top −6px, `#lbtitle` margin-top 5px; the title's box sits
  ~3px above its caps). The block at the end of `styles.css`.
* **Stat columns as wide as their names (Sean, 11 Oct 2026, from a phone screenshot of "FB Power", "xHR/FB%" running into "BABIP", "xBABIP":
  "make it so stuff like this gets auto fixed column width wise")**: on the Leaderboard / Recent (`brOn()`) each stat column is as wide as the
  longest word of its name needs — `statCols(ms, base)` measures it on the canvas in the header's 11px bold Verdana, + 10px, never under the old
  width (50px on a phone, 56 / 72 on a desktop), memoised per column list — and `setStatCols` puts the string on the header, every row and the
  Qualified avg / gap rows as `--statcols`, which both `body.brlb .grid` templates read in place of `repeat(var(--n), …)` (the fallback when it's
  unset). A two-word name still wraps ("FB Power" stays 50px); one that can't ("xHR/FB%" 66, "Hard-Hit%" 74, "xwOBA−wOBA" 100) gets its room.
  Headless on a phone and a desktop, every column set plus a custom one: no header overflows and every column name sits on its column.
* **The phone's page bar is the table's last row (Sean, 11 Oct 2026, from his phone: "make it like it would be another row of the table with the
  buttons inside and make it grey colored ... right now it looks like a separate part of the table")**: `renderPager` moves `#pagerbot` into
  `#bscroll` after `#rows` while it's the phone bar (and back after the box otherwise), where it is `position: sticky` at the box's foot and left
  edge — one grey row (ink at 9% on the surface) the width of the visible box with a row hairline over it, 36px with 26px page buttons and Per
  page. The box loses its 14px bottom padding (the blank strip under the last row) and hugs its rows when they don't fill it (`flex: 0 1 auto`
  under `:has(> #pagerbot.phbot)`). Scrolling, the bar stays at the box's foot; at the end the last row sits right on it. The block at the end of
  `styles.css`.
* **"Hitting Leaderboard" / "Pitchers Leaderboard" (Sean, 11 Oct 2026: "get rid of the your batting and make it say 'Hitting Leaderboard' for cases
  when hitters are selected and make it say 'Pitchers Leaderboard' when pitchers are selected")**: `#lbtitle`'s heading (`renderColheadIn`) is one of
  the two, whatever the column set; the grey "by xwOBA" / sorted-column note beside it stays. `lbSetName()` no longer names the title.
* **Every table framed like the Leaderboard (Sean, 11 Oct 2026: "make it so that all tables are the same format with the outline and shadow")**:
  the scroller round each table — his season table and the card tabs' B-Ref tables (`.sbscroll` / `.brscroll`), the Pitching+ board, Fantasy,
  the Claude rankings and the planner (`.fscroll` / `.pbscroll`), home's tables, the older card tables (`.stuffscroll` / `.rawscroll`),
  Rankings / the Draft board (`.board-scroll`) — has `#bscroll`'s 1px edge (ink at 45%), the surface behind it and the same soft shadow. One
  rule at the end of `styles.css`, anchored on `:is(#xboard, #modal, #pitchboard, #hub, #fboard, #board)`.
* **Talent xwOBA is the xwOBA (Sean, 11 Oct 2026: "could we maybe get rid of talent xWOBA and then simply just make talent xWOBA the actual xWOBA
  ... before doing this can we see how first half talent xwoba predicts second half woba", then "yes make talent xwoba the new xwoba")**: the test
  (scratch `half.js` / `halfstat.js`, the site's own code in a headless page, every hitter-season 2015-26 split at its middle game day, each column
  centred on its season): 2,411 hitter-seasons with 150+ PA in both halves, second-half wOBA from first-half talent xwOBA r .424 against the
  directional model's .367 and wOBA's .313 (100+ PA a half .410 / .353; 200+ .457 / .400), ahead in all eleven seasons, the two averaged .406;
  Talent proj. .431. **In `app.js`**: `V()` sets `m.xwd` / `m.xwoba` to the talent number wherever `talentOf` builds one (and `xwdiff` from it),
  keeping the batted-ball model's own as **`m.dxw`** (xwOBAcon is computed before the swap and stays on the model) — so the hitters' headline,
  rank, percentiles, Leaderboard, home lists, Similar, the card's bar and the Summary all read talent; a span of seasons, a level with no
  tracked contact, or a dataset without a qualified pool keeps the model's number. The **Talent xwOBA** column / bar / season-table column are
  gone (`txw` dropped from saved lists on load; `SB_H` is wOBA · xwOBA · …, the xwOBA column reads `hist/career-bb.js` `txw` through `sbVal`,
  falling back to the model's for a minors line or an unbuilt season, heat-mapped against `sbxPool(…, "txw")`; the season leaders read it once
  career-bb.js is in — `SB_LEADS` keys on it); the Summary's Career xwOBA is talent PA-weighted over his seasons; **Talent proj.** is
  **xwOBA proj.** (`txwp`); the card's **Talent** tab is the **xwOBA** tab (key `talent`; "xwOBA build-up", its "Expected vs actual" table ends
  with "Batted-ball model" = `m.dxw`); the glossary's xwOBA entry describes the build. Per-game xwOBA (Game Logs, home's Last game day) and the
  cross-season Similar file (`hist/similar.js`) stay the batted-ball model — a game is too small to build talent from. Judge 2026: xwOBA .389
  (model .407, wOBA .369) on the list, the card, the Summary and the season table alike.

* **The pooled projection for call-ups (Sean, 12 Oct 2026: "could you build the pooled projection, obviously we have to be careful bc the AAA
  average was 0.346 which is much higher than the mlb avg of 0.327")**: a hitter with 30+ Triple-A PA in a regular MLB season 2022 on gets
  **xwOBA proj.** (`txwp`) built from both lines (`aaaFill` / `AAAP` in `app.js`, after `hrfbFill` in `V()`'s return):
  lgMLB + (PA_mlb × (xwOBA − lgMLB) + PA_aaa × (0.6 × (xwOBA_aaa − lgAAA) − .035) + 300 × −.030) / (PA_mlb + PA_aaa + 300). His Triple-A xwOBA is
  measured against the Triple-A league and only 0.6 of that edge carries, less 35 points (a league-average Triple-A hitter is about .035 under
  MLB average); the regression's 300 PA sit 30 points under the MLB league, where call-ups land, not at it. Fitted held out by season (scratch
  `pool6.js` / `pool7.js`) on every hitter with 30+ Triple-A PA 2022-25 against his next MLB season's wOBA (100+ PA, 613): error 42.7 → 37.5 wOBA
  points, bias +19 → 0 (the MLB-only number ran 19 points high on call-ups), r .14 → .21; for those with MLB time too (478) r .19 → .24; age
  added nothing; Triple-A PA counting more or less than MLB ones gained ~.01 of r and was left at 1 for plainness. Triple-A performance itself
  barely ranks call-ups (r ~.1 for Triple-A-only players — they're a pre-selected group); most of the gain is the level. The MLB-only number is
  kept as `txwm`. **Data**: `hist/aaa-tw.js` (`window.DRAFT_AAA_TW = {lg: {year: wOBA}, p: {id: {year: [PA, txw]}}}`, 86 KB, value-free in
  `ensureScript`) from `aaa_talent()` in `tools/build_career.py` (run with `main()`, or alone as `build_career.py aaa`; the same `talent_of` on
  each `hist/aaa-YYYY.js`, within .00005 of the app), loaded by `colsFor` while the xwOBA proj. column shows and by the xwOBA tab; the pool / rank
  keys carry its arrival (`hxKey`'s `:ap`). The **xwOBA tab** shows a "Triple-A · N PA" row (his Triple-A xwOBA, the league's, → its MLB
  equivalent) before the Next season band, whose note gives the three parts and the MLB-only number. Full season only — a window or split keeps
  the MLB-only arithmetic. Leo Bernal 2026: 102 MLB PA at .352, 432 Triple-A PA at .381 (league .346) → MLB-equivalent .313 → pooled .312 (MLB
  alone .334). 342 of 2026's MLB hitters have 30+ Triple-A PA.
* **Rehab stints aren't pooled (Sean, 12 Oct 2026, on Vinnie Pasquantino: "played in AAA last year bc of a rehab assignment but the projection
  is treating him like he was called up so it's deflating his projection")**: `aaa_talent()` in `tools/build_career.py` reads MLB's transaction
  log (`tx_season`: one league-wide `transactions?sportId=1` request a season, reduced to {pid: [rehab, other]}, cached in
  `.cache/sabr/tx-<y>.json`, this season refetched after 18 hours). A season with a "rehab assignment" and no option, recall, contract
  selection, outright, minor-league contract or assignment to the minors (`TX_CALL`) is rehab-only, and its `hist/aaa-tw.js` entry carries a
  third element `1`. `aaaFill` in `app.js` leaves those out (`v.aaaRehab`), so he projects as the MLB regular he is, and the xwOBA tab shows a
  "Triple-A · N PA rehab" row with nothing pooled. 179 Triple-A hitter-seasons 2022-26 are rehab-only (Pasquantino 2026: 32 PA → xwOBA proj.
  .334 → .347; Jackson Holliday 2026 too). Refitting the pooled projection without them (scratch `aaa/refit.js`) gave the same weights (0.6,
  −.035, −.030). Found alongside, not changed: the regular MLB-only xwOBA proj. runs ~11 points high in level for regulars (250+ PA, no
  Triple-A, 2022-25 → next season: bias +11.5), so regulars' and call-ups' projections aren't on quite the same footing — a −.030 prior for
  everyone zeroes it (rank order within the regulars barely moves); offered to Sean, not built.
* **One regression for every projection (Sean, 12 Oct 2026: "Sure, this ends up being a more accurate projection when you test correct")**:
  xwOBA proj. (`txwp`) for everyone is now his PA at his xwOBA plus **250 PA at 30 points under the league** (`TW.k` 250, `TW.p0` −.030 in
  `app.js`; `talentOf` and `aaaFill` both read them), where it was 300 PA at the league itself. The league is its 300+ PA regulars, and a hitter
  regresses toward everyone who plays: every 100+ PA hitter 2015-25 against his next season's wOBA (100+ PA, 3,699; scratch `prior.js`, held out
  by season — −.030 won 10 of 11 folds, −.025 the other; 250 PA all 11): error 38.3 → 36.1 wOBA points, bias +11.8 → −0.7, r .488 → .497; 250+ PA
  regulars with no Triple-A time (2022-25, 901): error 34.9 → 32.6, bias +11.5 → +1.4. The call-ups' pooled formula already used −.030 (fitted at
  300 PA; 250 scores them the same, 37.3), so regulars and call-ups are on the same footing now. Every projection drops ~8-15 points; order among
  regulars barely moves. 2026: Pasquantino .339, Spencer Jones .327, Leo Bernal .313, Judge (285 PA) .346.
* **A phone's ☰ Menu as buttons; a span that can't load says so (Sean, 12 Oct 2026, from his phone: "Could we change how these buttons on the
  menu looks")**: the open menu's pages are a two-column grid of square buttons in the desktop header's dress — a 1px white edge, white condensed
  17px words centred, 42px tall, 8px apart — the current page filled white with navy words (no underline), Fantasy ▾ / More ▾ the same buttons.
  The block at the end of `styles.css`; its selectors carry `:not([hidden]):not(.modes-aux)` because forcing `display` on every `.modes` child had
  un-hidden the old Leaders ▾ menu (`#lbsel`, hidden by `pitchBoardEl`) and the Appearance link. **And** his screenshot sat on "Loading those
  seasons…" with an empty table: a span of seasons waits for every member's file, and a member that failed its three tries (`ensureScript`) left
  it there for good. The Leaderboard's empty note now counts ("Loading those seasons… 2 of 4") and, when a member failed, reads "Couldn't load
  2024. Try again" — the button clears `failed` / `tries` for those files and the span's `multiCache` entry and redraws (headless: 2024 blocked →
  the message; unblocked + Try again → 25 rows).
* **Every table's line breaks red (Sean, 12 Oct 2026: "make it so the line breaks on EVERY single table in this site is red and not the navy
  blue")**: the B-Ref tables (season table, card tabs, Pitching+ board, home, Fantasy) were already stripe red; the Leaderboard / Recent grid
  (`body.brlb`) still drew navy on its group rules (`.ge`: the Result / Process over-header, Tm, PA / IP, a user break), the headline column's
  edge (`.score`) and, on a phone, the frozen Player column's edge (`.who`, `.h.left`). The block at the end of `styles.css` makes them
  `--stripe-line`. Checked by a headless sweep of every page and every player-page tab on both layouts for any 1.5px+ dark-blue cell border:
  none left.
* **Talent xwOBA on a span of seasons (Sean, 12 Oct 2026: "when I go to the leaderboard xwoba is still based on that old xwoba model not the talent
  noise free one we made")**: single seasons, date windows and splits already read talent, but Filters ▸ Multiple seasons still showed the batted-ball
  model (`talentOf` returned null under `DS.multi`). Now **Each season** reads that season's talent xwOBA (`withDataset(p.src, …)` on `p.real`), a
  **Combined** line is his seasons' talent xwOBA weighted by their PA in the view (`p.parts`, each part's `V(q)` on its own dataset — the season
  table's career row does the same: Judge 2015-26 .418, 2024-26 .428 where the model had .457), and a **last-N** window inside a span is scored on
  his latest season's league. A combined line has no xwOBA proj. (`txwp` null; the V() line guards a null so it isn't printed as .000).
* **xBB% sees intentional walks and fouls (Sean, 12 Oct 2026: "certain hitters like cal Raleigh and peak ohtani and even yordan walk more than
  their chase rates suggest, I wonder if they are more feared and get more waste pitches", then "What if you did just general foul rate", "Ok add
  those two into it")**: the hitters' xBB% (talent xwOBA's walk piece, `TW_XBB` in `app.js` and `tools/build_career.py`) adds **intentional walks
  per 100 PA** (`ibbr`, +1.109 a point — BB% counts them and no swing rate can see them) and **fouls per contact** (`fcon` = (swings − whiffs −
  balls in play) / (swings − whiffs), +0.177 a point — a foul keeps the plate appearance going and gives ball four more chances); the rest refit:
  Chase% −0.413, Z-Swing% −0.067, O-Contact% +0.017, Z-Contact% −0.047, Zone% seen −0.446, EV90 +0.011 (EV90 had been standing in for the feared
  slugger the IBB rate now carries). Scratch `fear/` (every 2015-26 pitch from pybaseball's cache, 3,036 300+ PA hitter-seasons, held out by
  season): r .863 → .903, error 1.49 → 1.26 BB% points (2026 .871 → .914, 1.41 → 1.17), next season's BB% r .719 → .736, talent xwOBA's
  next-season wOBA r .5489 → .5499. The gap between BB% and the old xBB% repeated at r .38 — for Ohtani, Yordan and Judge it was nearly all
  intentional walks (their gaps without them +1.4 → −0.3, +2.0 → +0.4, +2.4 → +0.8); Raleigh's was fouls with two strikes and his three-ball
  laying off. **Tested and left out**: "waste pitches" (feared hitters do see more pitches far off the plate, r .31 with xwOBA, but Zone% seen and
  Chase% already carry it — distance outside the zone and waste% added nothing), zone rate with three balls, chase rate with three balls, two-strike
  fouls, calls on taken edge pitches (repeats at .64, ABS-era called balls up) and xwOBA as a "fear" term — each explained more of a season (r up to
  .951) but forecast next year's BB% and wOBA no better or worse. **Data**: `data.js` and every `hist/mlb-YYYY.js` were patched in place (scratch
  `fear/patchfc.js`: `m.fcon` from each season's day rows, `ctx.IBB` / `m.ibbr` from Statcast's `intent_walk` events); `build_data.py` now writes
  `FoulCon_pct` → `m.fcon`, `IBB` → `ctx.IBB` / `m.ibbr`, and appends **`ibb`** to `HITTER_DAY` (a window re-derives `fcon` from `sw` / `whf` /
  `bip` and `ibbr` from `ibb`, or his season rate on a file without it — `V()`); `hist/career-bb.js` regenerated (`build_career.py bb`). The fit
  without the two (`TW_XBB0`) stands where a file or level doesn't carry them (the minors), so their numbers don't move. Yordan 2026 xBB% 11.8
  → 16.5 (BB% 15.8), xwOBA .432 → .439; Ohtani 12.6, Soto 15.3, Raleigh 11.1 (13.6).
* **An xK% / xBB% tab (Sean, 12 Oct 2026: "a tab that shows the build up of xBB% as well as xK% and also how they compare to league avg and how
  that component contributes to the build up. Essentially the identical table that the other tabs have")**: `BTABS_H` ends with **xK% / xBB%**
  (`renderXkBbTab`, key `xkbb`). There are two `buildUp` tables in the other tabs' dress: Step · His · Lg · ± · running rate.
  - **xK%** starts at the league's K% (20+ PA hitters, `lgRatesH`), plus `XKH`'s −0.08 constant. Then come Whiff%, Z-Swing%, Chase% and Strike%
    seen at their weights, landing on the card's xK%, which is marked yellow "Expected K%". Then Luck, and the K% band row.
  - **xBB%** starts at the 300+ PA hitters' BB% (`talentLeague`). Then come `TW_XBB`'s eight inputs (`TW_XBB0`'s six on a file without IBB and
    fouls), landing on `tal.xbbFit` ("Expected BB%"). Then Luck and BB%.
  - **Colours:** His cells are coloured so red is good for him, and so are the ± pills. The K% table's ± is turned over: `buildUp` takes a `flip`
    argument.
  - Every step's name opens its weight and a one-line note.
  - **Checked:** Yordan 2026 xK% 15.1 / xBB% 16.5 (IBB +4.9 of it); Judge 29.4 / 14.8.
* **Buttons lifted like the tables (Sean, 12 Oct 2026, from the Leaderboard's Filters: "make it so even the filter button here has a shadow and do so
  for other buttons like this too")**: these controls get a smaller version of the tables' soft shadow (`0 2px 8px` at 14% plus `0 1px 2px` at 10%):
  - the lists' Filters and toolbar buttons (`.tbtn`, `.btn`)
  - the boards' pills, Draft, and each segment as one piece (`.seg`)
  - the player page's Filters / Raw and the season table's view bar (`.sbviews`)
  - the card's tabs (`.btab`)

  Page numbers, links and anything inside a table, a segment or a dropdown stay flat. One rule at the end of `styles.css`.
* **What makes wOBA differ from xwOBA (Sean, 12 Oct 2026: "In the expected vs actual wOBA table can you also add a piece that shows which pieces
  contribute the most to his wOBA being different than his xwoba")**: the xwOBA tab's **Expected vs actual** table has a **± wOBA** column, and its
  piece rows are sorted biggest effect first.
  - **How it's worked out:** each piece of the xwOBA build is swapped from what the build uses to what actually happened: K% and BB% (the build
    uses half his rate and half the fit), HR/FB, BABIP, and bases per non-HR hit. Each swap's change in wOBA is averaged over every order of
    swapping, so no piece gets extra credit for going first and the shares add up exactly.
  - **An Intentional walks row:** his IBB per 100 PA beside the league's. Intentional walks count in BB% but not in wOBA, and the build's scale
    already takes out the league's share. Yordan 2026: −10 points of a −10 gap.
  - **Everything else:** what's left between the all-actual rebuild and his real wOBA (fixed linear weights, triples, sacrifice flies, the scale).
  - **Totals:** every number is rounded to whole wOBA points so the column adds to the wOBA row's gap, with the rounding's odd point in Everything
    else. The wOBA row carries the gap uncoloured, and the pieces are coloured by sign (red = raised his wOBA).
  - **Checked:** 45 qualified 2026 hitters, Everything else averages 1.9 points (max 4); Judge's −7 is the outlier.
  - **Yordan 2026:** BABIP +17, IBB −10, HR/FB −7, K% −5 → −10.
  - **Judge 2026:** bases per hit −20, HR/FB +11, BABIP −3, IBB −3 → −23. The build's expected bases per hit (1.62) is high because his talent HR/FB
    sits under his actual one, which leaves more of his xSLG for non-HR hits.
  - Diff no longer prints "−0.00".
* **BABIP noise / luck rows and a Share column (Sean, 12 Oct 2026: "include luck and noise in that too so add a row for that", "an additional column
  showing how much each piece truly contributes to the woba vs xwoba gap")**: in the xwOBA tab's Expected vs actual table:
  - **BABIP is two rows**, as on the xBABIP tab:
    - **BABIP noise**: the drivers' xBABIP → the directional model's `m.xbabip`.
    - **BABIP luck**: `m.xbabip` → his BABIP.
    - With the other pieces held, wOBA is a straight line in BABIP, so BABIP's ± splits by the two steps' sizes.
  - **Share** (the last column) is each row's part of all the movement between xwOBA and wOBA, whichever way it pushed: |±| over the sum of every
    row's |±|. The rows add to 100%, and the ± column carries the direction.
    - A signed share of the net gap was tried first and read −160% where two pieces pulled against each other.
    - It reads "–" when the rows move less than 2 points in all.
  - **Yordan 2026:** BABIP noise +16 (36%), IBB −10 (23%), HR/FB −7 (16%), K% −5 (11%), luck +1.
  - **Judge 2026:** BABIP luck −20 (25%), bases per hit −20 (25%), noise +17 (22%), HR/FB +11 (14%).
* **The Intentional walks row relabelled (Sean, 12 Oct 2026, Yordan's xwOBA tab: "Why are more intentional walks than expected hurting yordans
  woba vs xwoba here im confused", then "Yeah relabel it")**: the row is **Intentional walks (not in wOBA)**, and its note says it's bookkeeping,
  not something he did. wOBA leaves intentional walks out entirely. His xwOBA's walk piece runs on his BB%, which counts them, at a walk's value,
  and the scale takes out only the league's share. So the more he's walked on purpose beyond the league's rate, the higher his xwOBA sits over his
  wOBA. xwOBA itself is unchanged; taking intentional walks out of its walk piece was the other option, not taken. Every piece's name in the
  Expected vs actual table now opens its note on a tap, as the build-ups' steps do (`noteTd`, `.knotebtn` / `tr.knote`). The note's text is
  pinned to the visible width, since the table scrolls sideways on a phone.


* **The 2027 ADP is the published lists' median again (Sean, 13 Oct 2026: "Are there any new rankings public for 2027 that you can
  incorporate into a mock draft board")**: `hist/adp-2027.js` (`window.DRAFT_ADP27`, `ranks` keyed type+id, `sources` with a `weight`)
  now carries **Baseball America's top 350** (James Anderson, 10 Oct, draft-and-hold) and **NBC's top 450** (13 Jul, at half weight — it
  predates the second half) as overall ranks beside the 2 Oct entries (ESPN's top 50, Yahoo's top 25, CBS's and RotoWire's position
  lists); 452 players, built by scratch `adp/build.py` (names matched to `data.js` by type, team as the tiebreaker; a player with no 2026
  MLB line — Steele, Westburg, Pablo López, the prospects — is skipped, since the pool has no projection for him anyway). `mkPool` is
  the 2 Oct median code again with weights: a listed player's ADP is the weighted median of his overall ranks and, for a position list,
  where that position's n-th player falls in the projection's order; the projection (value over replacement under the room's scoring)
  only places the players no list names, behind the listed ones at his rank (+60 cap, as before). Proj and the $ curve are unchanged;
  `mkEnsure` loads the file, the setup screen's "Where the 2027 ADP comes from" lists the sources and dates. Still category-based lists,
  so a closer sits higher than a points room would put him — the note says so. The NFBC's first Draft Champions rooms for 2027 are
  open (three drafts as of 2 Oct, no public ADP table yet); when a real 2027 ADP is published, add it to the file as an overall source.
  Skenes reads ADP 42 (BA 54, NBC 29, CBS SP16, RotoWire SP17); Ohtani 1, Crow-Armstrong 2, Witt 3, Elly 4, Misiorowski 5.

* **The Leaderboard pops his page up again (Sean, 13 Oct 2026: "with the leaderboard could we actually make it so when you click on a player it
  does open up a pop up window of their player page and not takes you to their player page, similar to what we once had")**: on the
  Leaderboard / Recent (`POP_MODES`) `openPlayer` no longer goes to `#player/<id>` — it sets `state.x` (and the list's window / split, as
  before), notes the list (`xPopList`) and sets `xPop`; `renderNow` draws the list as ever, then `renderExplore()` into **`#xboard` shown as a
  fixed window over it** (class `xpop`, a `.xpopbg` backdrop, `body.xpopon`), so it is his whole page — the sticky bar, band, season table,
  bars and tabs — not the old card. The bar gets a **×** (`.xpopx`) in place of Back; ×, the backdrop or Escape close it (`closeXPop`, which
  hands `xPopList` to `backRestore` so the rows' box is where it was), and any hash change drops it. Inside it: the sticky bar sticks to the
  window's top, `bleedBar` measures against the window, `stickSync` follows its scroll (the window scroll listener is `capture`), a redraw of
  the same player keeps the window's scroll, `playerwide` stays off so the list behind keeps its width, and the bio / postseason fetches and
  the two-way switch redraw it (`pageNow()` = player mode or the popup). Desktop: 24px from the top and bottom, up to 1,180px wide; a phone:
  full screen. Rankings, the Draft board, the Pitching+ board, Fantasy, home and the Claude rankings still go to his page; the search inside
  the popup goes to the full page (a Similar name did too until 21 Oct 2026; it stays in the popup now, below). CSS at the end of `styles.css`.

* **The popup's band edge to edge (Sean, 13 Oct 2026, Wheeler's popup on his phone: "make it so the like stats header there extends the full
  screen and not have those white margin things")**: `#xboard.xpop`'s side padding (20px, 12px on a phone) had inset the blue band and its
  Summary while the sticky bar above it bleeds to the edges; `.pagehead` in the popup takes the same negative side margins, so the band spans the
  popup's full width (a phone's whole screen) and the Summary sits where the full page puts it. The block at the end of `styles.css`.
* **No white pulled over the popup's bar (Sean, 13 Oct 2026, Sale's popup on his phone: "when I scroll up this white thing doesn't
  happen")**: iOS rubber-banded `#xboard.xpop` past its top and showed its white ground above the sticky bar; the popup's
  `overscroll-behavior` is `none` (was `contain`, which only stops the scroll chaining to the list, not the element's own bounce).
* **A Bio box between the band and the table switch (Sean, 13 Oct 2026, Elly's popup: "in the white space here can you include a box that is
  equidistant from the header and the type of stats box that has like the bio stats that baseball references page had")**: `bioBox(p, b)` in
  `app.js`, appended by `playerView` between the band and `seasonBlock` on his page and in the popup. It is framed like the tables, with a band-blue
  "Bio" head over a red rule. Inside are B-Ref's lines from MLB's record (`bio()`):
  - his full name in bold
  - Position(s), Bats • Throws, and height / weight with the metric
  - Born: date in city (current age)
  - Draft: team, round, the pick overall (or "Undrafted (signed as an amateur free agent)"), and School when the draft names one
  - Debut and Nickname
  - Team (level)

  It says "Loading MLB's record…" until the fetch lands. Spacing: 72px of air above and below on a desktop (box width up to 680px, one column),
  36px on a phone. The `.sblock`'s margin under the box is cut so the gap to the switch (a pitcher's table title) matches; the 350 / 160px
  space of before is gone wherever the box is. The block is at the end of `styles.css`.
* **The popup's × over Filters / Raw (Sean, 13 Oct 2026: "scratch the bio adjustment ... the bio stats get split into two rows bc the x pushed the
  filters ... make it so the x button gets placed above the filters or raw vs stuff button and all that changes is the height of the freeze paned
  header")**: the forced second bio row of an hour before (`.pbbrk`) is gone. In the popup `pageHead` wraps the × and the `.pgfix` group in a
  right-hand column (`.pgright`): the × at its top right, Filters / Raw under it. The bar grows a little taller and the bio keeps the full page's
  width. `bleedBar` also stopped double-insetting a phone's popup (its own 12px padding plus the bleed's 12), so the bar's contents start 12px
  in as on the full page; that had cost the bio 22px of room there.
* **The × on a strip of its own (Sean, 13 Oct 2026, Snell's popup: "make it so the player head shot name and bio are in the same position in
  comparison to the filters and raw vs stuff button when there is the x and when there isn't so essentially just shift all of it down to make room
  for the x")**: the `.pgright` column of the entry above is gone. In the popup the sticky bar carries class `xbar`: 52px of top padding (44 on a
  phone) and the × absolutely placed in it at the top right (`bleedBar` sets its `right` to the bar's own right padding, so it lines up over
  Raw / Filters). Everything under it — headshot, name, bio, Filters / Raw — lays out exactly as on the full page, moved down 42px on a desktop and
  36px on a phone. Same pass: the Bio box's draft line reads "Competitive Balance Round A" where MLB's record says round "C-A".
* **Red outlines, three bold awards, nERA heat-mapped (Sean, 13 Oct 2026: "for all of the boxes and tables could you make the outer outline be red",
  "for the awards column only like Roy mvp cy young wins get bolded not ss or as etc", "for pitchers can you heat map ... their nERA")**:
  - **Outlines**: every table's scroller, the Leaderboard's rows box, the season table's switch, the Bio box and the desktop popup had a
    `--stripe-line` red outline for an hour. It was **taken back** the same day (Sean: "reverse the red outline edit I don't like how that
    looks"), so they're the grey 45%-ink edge again. Don't bring the red outlines back unasked.
  - **Awards**: `seasonAwards` bolds a win only for MVP / CYA / ROY (`BIG3`); AS, SS, GG and the rest are plain even when won.
  - **nERA heat**: the pitchers' season table fills nERA by its percentile among that season's qualified pitchers (an inning per team game).
    `sbPoolP` reads nERA from `hist/career-bb.js`'s `pp`, negated, and caches per season and per whether that file is in yet. `SB_HEAT_P` is
    K-BB% and nERA; `SB_LO_P` turns nERA over.

* **The filter chips on the ×'s row (Sean, 13 Oct 2026, Baty's popup with "last 100 PA ×" under his bio: "make it go on the same row as the X. And
  even in cases where there is no X have it do the same thing")**: `pageHead` puts `viewChips` (class `pgchips`) straight in the sticky bar and gives
  the bar the `xbar` strip; `bleedBar` places them at the strip's right, left of the × in the popup (`right` = the bar's right padding + the ×'s
  width + 10px), at the right edge on the full page. One line, centred on the ×'s line, sliding sideways if a set is too long. The headshot, name,
  bio and Filters / Raw keep their places: in the popup nothing moves when a chip appears; on the full page the bar grows the same strip (36px on a
  phone, 42 on a desktop) only while a filter is on. Back stays at the bio line's right.
* **The pre-Verdana table font, on trial (Sean, 13 Oct 2026: "can you try that old font style as of oct 9 I may want to reverse it so be prepared")**:
  the "Baseball-Reference's table dimensions" block of 9 Oct (11px Verdana, 23px rows, 3px padding on every B-Ref table and the Leaderboard's
  rows / column names) is out of `styles.css`; the tables are back in the site's own type and sizes (Source Sans 3 / the condensed face, ~28-30px
  rows — fewer rows a screen on a phone, long names ellipsised), the same table design otherwise. The block's one non-font rule (the awards
  column left-aligned, no wrap) stays. `statCols` now measures the Leaderboard's column widths in the header's own computed font (read once per
  layout, `headFont`) instead of a fixed Verdana string, so they fit either way. **To go back to Verdana: revert this PR** (the block is
  the 19 lines removed from just before "/* One header (Sean, 9 Oct 2026").
* **The In Split row's xwOBA / nERA heat-mapped in its window (Sean, 13 Oct 2026, Wheeler's last-50-IP page: "make it so the in split rows nERA and
  for hitters xwOBA get heat mapped by the split time frame")**: `seasonBlock`'s `splitRow` fills the In Split row's xwOBA (a hitter) or nERA (a
  pitcher) cell with its percentile colour from the card's own view stats (`o.st.pct.xwd`, else the headline key; `pct.nera`) — the same pool the
  percentile bars rank him in under the filter, so the cell and the bar agree (Baty last 100 PA: .387, 96th). The tooltip says "Nth percentile in
  this window". The other In Split cells stay plain.
* **The menu's buttons in the Filters / Raw dress (Sean, 13 Oct 2026, the phone's ☰ Menu open over Wheeler's page: "make the menu buttons the
  same style as the filters and raw vs stuff ones are")**: the phone's open menu (Home · Leaders · Pitching+ · Fantasy ▾ · More ▾), its ☰ Menu / ×
  Close toggle and a desktop's header pages are white with navy bold condensed words, a 1px white edge, square, with the buttons' soft lift — the
  player page's Filters / Raw look. The current page is filled navy with white words (it had been the white one); an open Fantasy ▾ / More ▾ and a
  hover take the Filters button's pale hover. The block at the end of `styles.css`; the earlier white-outline blocks for both stay underneath.
* **The season table's tabs framed; no bounce in any table (Sean, 14 Oct 2026, Bauers's popup: "make the top part of this table have the
  outline too ... get rid of the like bouncy thing ... make sure none of the tables on the site have that")**: the Regular Season / Playoffs
  strip (`.sblock .sbtabs`) has the table's 45%-ink edge and soft shadow (clipped at its foot, so it runs into the table's own), and every box a
  table scrolls in (`.sbscroll`, `.brscroll`, `.fscroll`, `.pbscroll`, `#bscroll`, `.board-scroll`, the game-log, planner, HR/FB, compare and Mock
  boxes, home's tables) is `overscroll-behavior-x: none` — iOS's sideways rubber-band is gone (`contain`, which several had, keeps the bounce).
  The standing list boxes, the only scrollers on their pages, are `overscroll-behavior-y: none` too; Fantasy's box on a phone still hands vertical
  scrolls to the page. The block at the end of `styles.css`.
* **Column names as big as the cells (Sean, 14 Oct 2026, Eldridge's season table: "why does it feel like the column header font sizes are
  smaller than the in table text like the SF looks bigger than Team")**: every table's `<th>` ran 0.5-1.5px under its cells (the phone's season
  table 11px over 12px). Every column name now takes its table's own size (`tr:not(.over) > th { font-size: inherit }`, id-anchored so it beats
  the B-Ref passes); the over-header's group names keep 11.5px. The card tabs' B-Ref tables, whose cells were a fixed 12.5px, read the table's
  size too (13px desktop / 12px phone). The Leaderboard's column names are 13px like its values. The block at the end of `styles.css`.
* **Baseball-Reference's table type back, the Source Sans tables saved behind a switch (Sean, 14 Oct 2026: "go back to the baseball reference
  style of the table again, save what this current format is though I might want to switch back again")**: the 9 Oct Verdana block (11px
  Verdana, ~23px rows, 3px padding on every B-Ref table and the Leaderboard's rows / column names) is back at the end of `styles.css`, every
  rule under `:root:not(.tsans)` with more roots than the 14 Oct column-name rule, so it wins on names and cells alike. **To switch back to the
  Source Sans tables of 13-14 Oct, set `TABLE_SANS = true` at the top of `themes.js`** (it puts class `tsans` on `<html>`); nothing else
  changes. `statCols` measures in the header's computed font, so the Leaderboard's column widths fit either way.
* **The B-Ref tables in Source Sans (Sean, 14 Oct 2026, minutes later: "keep everything about the table the same but go back to the most recent
  font, don't change the table font size or any of the spacing")**: the restored block's `font-family` is `var(--body)` (Source Sans 3) in place of
  Verdana; every size, row height and padding is still B-Ref's (11px, 23px rows, 3px). `TABLE_SANS` in `themes.js` still switches to the 13-14 Oct
  tables (bigger type and rows) as well.
* **fWAR / bWAR on the pitchers' season table (Sean, 14 Oct 2026: "at the end of the pitcher tables after the whiff and xbb section can you add the
  same fwar and bwar section that position players have right before the position and awards section")**: `SB_P` ends … | Whiff% xBB% | **fWAR
  bWAR** | Pos | Awards (`SB_BRK.P` has fWAR, so the rules sit before fWAR and after bWAR), his **pitching** WAR — FanGraphs' (MLB's sabermetrics
  stat, `group=pitching`) and Baseball-Reference's (`war_daily_pitch.txt`). Regular season only (Playoffs drops them); the totals add up (blank if a
  piece he pitched in lacks it), the 162 Game Avg scales them, and they count for the league leaders (`SB_COUNT.P`, `SB_BEST_HI.P`). **Data**:
  `build_career.py` appends to every pitching row `""` (the slot a hitter's positions take, so the index lines up) then `[fWAR, bWAR]` (`pw_for`),
  and to every `PT` club row `[fWAR, bWAR]` after ER / BF (`sabr_pitch_clubs` + the stint's B-Ref number); a failed B-Ref fetch carries the last
  build's pitching bWAR over, as for batting. In `app.js` `mlbLine` reads it at `base + 4`, `clubLine` / `seasonBlock`'s club parse at `ex[2]`,
  `sbVal` / `sbCombine` handle it. `hist/career.js` was patched in place the same day with FanGraphs' numbers (12,619 pitching seasons, 2,596
  club rows; scratch `pwar/`) and bWAR where a hitter row already carried it; the next `build_career.py` run (the daily's minors step, dispatched
  after the merge) fills Baseball-Reference's for every season.
* **The minors step had been failing since 12 Oct 2026 — fixed 14 Oct**: `hist/aaa-tw.js` (the pooled projection's file) matched the `aaa-*.js`
  globs in `build_history.build_index` and `build_career.py`'s minors loop, which then read it as a season (`KeyError: 'players'`), so every daily
  minors step (search index, career files, fantasy) stopped at the index. `season_file(f)` in `build_history.py` keeps only `<level>-YYYY[-kind]`
  files and `build_career.py` skips a non-year stem. Name any new `hist/` file so it doesn't start with `mlb-`, `aaa-`, `aa-`, `ap-` or `a-`.
* **The tables at 12px (Sean, 14 Oct 2026: "would it work if you made the font size 12 and changed nothing else", then "yeah do it")**: the B-Ref
  block's type (cells, column names, the Leaderboard's rows and over-header) is 12px instead of 11px; row heights (23px) and padding unchanged, the
  tables ~7% wider (Judge's season table 888 → 953px). Checked headless: nothing clipped, every row still 23px.
* **Back to the Source Sans tables (Sean, 14 Oct 2026: "go back to the prior format ... the one from oct 9 but had the same size header font as the
  regular text ... the one we just had before we went to the baseball reference style")**: `TABLE_SANS = true` in `themes.js` — the 13-14 Oct tables
  (column names the size of their cells: 12px on a phone's season table, 13px on a desktop and the Leaderboard; ~28-30px rows). The B-Ref block
  (12px, 23px rows) stays in `styles.css` under `:root:not(.tsans)`; set `TABLE_SANS = false` to bring it back.
* **And back to the B-Ref tables (Sean, 14 Oct 2026, minutes later: "never mind go back to the baseball reference style")**: `TABLE_SANS = false` —
  the 12px Source Sans B-Ref tables with 23px rows. The entry above is history.
* **Appearance ▸ Tables (Sean, 14 Oct 2026: "a button switch in the appearance tab that allows me to switch between the current b ref styles and
  that oct 9th style with the header and table font being the same size")**: a Baseball-Reference / Classic segment, per device —
  `window.DRAFT_TABLES` in `themes.js` (`get` / `set` / `own` / `clear`, localStorage `draft2027.tables`) puts class `tsans` on `<html>` for Classic
  before first paint; `TABLE_SANS` is now only the site default (false = B-Ref). Picking one clears the Leaderboard's measured column widths
  (`headFont`, `statColsMemo`) so they re-fit in the new type; "Follow the site default" clears the device's pick too. The empty "Percentile bars"
  row (its control came off on 6 Oct) is gone from Appearance.
* **Heat on the Pitching+ tab's expected rates; the Spring and nERA tabs as B-Ref tables (Sean, 14 Oct 2026: "heat map the expected whiff rates gb
  rates and pop up rates on the pitching+ table", "update the spring tab to basically be a table in the format I attached and also make it so for each
  pitch it is a new table with headers again", "make the nERA table follow that same format")**: on the Pitching+ tab each pitch's **Exp** Whiff% /
  GB% / PU% cell is filled by its percentile among the league's pitches **of the same type** that season (every pitcher's 30+ of it, after the same
  `xAdj` level shift as the table — `typeXPct` / `typeXCache` per dataset; higher = red for all three, they're all good for a pitcher); Act, Foul%,
  Called% and the All pitches band row stay plain. **Spring** (`renderSpringTab`): a heading per pitch (with a "new pitch" / "dropped" tag) over its own
  `brTable` — Season (frozen) | Usage: # · Use% | Shape: Velo · IVB · HB · Spin | Grades vs type: Stuff+ · Pitching+ | Whiff% · GB% · PU% as Act / Exp
  pairs — rows Spring 'YY, 'YY−1 season, Change (faint band; velo, grades and expected rates heat-filled by direction) and the 'YY season once built,
  then an All pitches table; class `springbr` (the old `.springbox` card frame and `.springt` table are unused). **nERA** (`renderLuckBox`): Type |
  Balls in play: BIP · Share | wOBA allowed: His · Lg · Diff (Diff filled: red = the type has gone his way, blue = hurt him), and an "All balls in
  play" band row (his wOBA and the league's at his mix). CSS at the end of `styles.css`.
* **The card's tabs in the Filters / Raw dress (Sean, 14 Oct 2026, from a crop of the two buttons: "make the bottom of player page/card buttons be in
  this format")**: `.btabs .btab` on his page and the popup is white, square, navy 700 18px condensed type (16px on a phone), 40px tall (36), a 1px
  `#c3d3e3` edge and the buttons' soft lift; the picked tab is filled the band's blue with white type, as Filters is while its window is open. The
  block at the end of `styles.css`; the earlier tab dresses (red outline, light blue, navy outline) are history.
* **Whiff / GB / PU heat by pitch type, actual too (Sean, 14 Oct 2026: "for each pitches heat maps for whiff rates gb rates and pop up rates, make
  sure it is heatmapped for that pitch specifically not for all pitches in general")**: `typePct(ds, adj, row, key)` (replaces `typeXPct`) ranks a
  pitch's rate among every pitcher's pitches **of the same type** in a dataset (30+ thrown) — expected (`xwhfl` / `xgbl` / `xpul`, or the stuff-only
  keys) and now **actual** (`whf` / `gb` / `pu`, only on pitches with 20+ swings / 15+ balls in play, `TYPE_MIN`, in the pool and on the cell). The
  Pitching+ tab fills both Act and Exp per pitch (pool through `xAdj`, `adj` true); the Spring tab fills them per row, the spring row against last
  season's pitches (else this season's) and each season's row against its own, on raw rows. All pitches / totals rows stay plain; higher = red.
* **A phone's card tabs in the Filters / Raw type size (Sean, 14 Oct 2026: "the buttons can be bigger than the filters and raw I just want the font
  size to be the same")**: on a phone `.btabs .btab` is 14px type like the sticky bar's buttons, keeping its own 38px height and 11px padding (a
  36px / 7px version lasted minutes). A desktop's were already 18px both.
* **Foul% and Called% heat on Exp only (Sean, 14 Oct 2026: "also show the heat maps for fouls and called strikes, but only show the heat maps for the
  expected column not the actual")**: on the Pitching+ tab each pitch's expected Foul% (`xFoulOf`, pool key `xfo`) and expected Called% (`xcstr`, ranked
  raw — the league centring is one shift for every pitch) are filled by `typePct` among the league's pitches of the same type, higher = red (both help a
  strikeout); their Act cells stay plain grey. Whiff% / GB% / PU% keep heat on both Act and Exp.
* **Heat on Exp only, everywhere (Sean, 14 Oct 2026: "make it so all of whiff gb popup called and foul only have a heat map for expected and not
  actual")**: the Pitching+ tab's Act cells (Whiff% / GB% / PU% / Foul% / Called%) and the Spring tab's Act cells are all plain grey; only the Exp
  cells carry `typePct`'s by-pitch-type heat. The actual keys stay in `typePct`'s pool (unused) in case they're wanted back.
* **Heat on Act, not Exp (Sean, 14 Oct 2026, an hour later: "put the heat map on the actual instead of the expected")**: the Pitching+ tab's Act cells
  (Whiff% / GB% / PU% / Foul% / Called%) are filled by `typePct` among the league's pitches of the same type (`ap`; `foul` and `cstr` joined the pool,
  foul needs 20+ swings like Whiff%), the Exp cells plain; the Spring tab's Act cells the same and its Change row colours the actual deltas instead of the
  expected ones. The entry above (Exp only) is history.
* **The pitchers' 162 Game Avg per games on the active roster (Sean, 14 Oct 2026: "for the pitchers 162 game average make the calculations
  based on how many days they were on the active roster and pro rate those stats to if they were on it for 162 days")**: it had scaled his
  career by 162 team games for every season he pitched (60 in 2020), so a September call-up or an IL year counted as a full one. Now each
  season counts the **team games he spent on the active roster** — every regular-season box score lists the whole active staff (`pitchers` +
  `bullpen`), so a full season on the roster is 162 and the row is his career × 162 / the sum (never fewer than the games he pitched). **Build**:
  `active_season(y, fresh)` in `tools/build_career.py` (one slim box-score request a game, `fields=teams,away,home,pitchers,bullpen`, 24
  threads, ~90 s a season; a finished season cached as `.cache/sabr/act-<y>.json` `{ok, p: {pid: games}}`, this season's per-game lists in
  `act-<y>-games.json` so a daily run fetches only new games) appends the count to every pitching row after `[fWAR, bWAR]` (index 20; `null`
  before 2009 — 2008's box scores list ~10 pitchers a side, earlier ones fewer — a season whose median team-game lists under 11 is left out, and the app counts
  such a season as a full one). `hist/career.js` patched in place the same day. **App**: `mlbLine` reads it as `c.ag`; `seasonBlock`'s `actOf`;
  the row's tooltip gives the games. Wheeler 2025: 118 games on the roster (IL from mid-August), Skenes 2025 162, Cole 2025 none.

* **Expected BABIP = the nine drivers; Noise + luck one row (Sean, 15 Oct 2026: "make it so the expected babip is everything that comes before
  noise and before luck and make noise and luck one row")**: the xBABIP tab's build-up marks the running BABIP after FB% (the last driver)
  yellow "Expected BABIP", then one **Noise + luck** row carries it to his BABIP, then the BABIP band row. The row's note splits it: the
  directional model's xBABIP (`m.xbabip`, the old stop between Noise and Luck) minus the drivers' number is what the model sees, his BABIP
  minus the model's is luck. Davis 2015: expected .286, Noise + luck +33 (+28 / +5), BABIP .319. Only the build-up changed: the xBABIP bar,
  column and BABIP-by-season table are still the model's.

* **The drivers' xBABIP is the xBABIP (Sean, 15 Oct 2026: "let's keep the drivers only one then. Make sure for everything that mentions xBABIP
  though like in batted ball quality and in the xwoba build up it uses the drivers version of xBABIP and not the noise inclusive one")**: the
  nine-driver number (the build-up before Noise / Luck) is `m.xbabip` everywhere — `V()` swaps it in right after the talent block (the way talent
  xwOBA replaced xwOBA), keeping the batted-ball model's own as **`m.xbabipm`**; `xbabDrivers(I, L)` (factored out of `talentCore`) and
  `driversOf(p, v)` (the view's inputs against `talentLeague()`'s full-season league, as `talentOf`) build it, `v.xbd` keeps the pieces. So the
  Leaderboard / Compare column, the pool's percentiles, the Batted Ball Quality tab's BABIP bars, the In Split rows and the xwOBA tab all read it;
  **BABIP luck** (`bluck`) is re-priced on the new gap at the same wOBA value per hit (scaled from the build's; the talent value per hit over his
  non-HR balls in play when the model's gap rounds to zero). The **xBABIP tab** reads the same pieces (`pv.xbd`: the League row is the model's
  PA-weighted league, the Lg column the full-season league, each step `dv[k]`), so Expected BABIP equals the card's bar exactly, in a window too;
  one **Luck** row follows (no model mention). The **xwOBA tab**'s Expected vs actual has one BABIP row (drivers → BABIP; the noise / luck pair of
  12 Oct is gone). **BABIP by season** reads **`xbabd`** from `hist/career-bb.js` (appended to `SBX_KEYS`; `xbab_drivers(i, L)` factored out of
  `talent_of` in `build_career.py`; the file regenerated — 7,535 of 7,539 seasons carry it; `xbabip` there stays the model's). A game log's luck
  line still names the batted-ball model (a game is too small for the drivers); a combined span of seasons keeps the model's number. Glossary
  entries for `xbabip` / `bluck` rewritten. **Why** (scratch `xbn/`, every 300+ PA hitter-season 2015-26, 3,321): model − drivers (the noise)
  mean |gap| 14 BABIP points, sd 18, 38% of seasons over 15; BABIP − drivers 22 / sd 28; BABIP − model 19 / sd 24. The noise repeats year to year
  at r .18 (luck .19; next year's = 0.18 × this year's; of 823 seasons with 15+ of it, 63% keep the sign, 27% stay 15+ the same way) and tracks
  no stat the files carry above r .23; a career-average noise spreads 9.3 points against 7.0 from chance, so ~6 points of it per hitter is real
  (Belt / Greene / Morel +26, Straw / Khris Davis / Nicky Lopez −24) — a "repeatable" slice from his own history (n / (n + 1,800) balls in play)
  is the one refinement left, not built. The drivers' number repeats at .56 (model .42, BABIP .37) and forecasts next season's BABIP at r .369 /
  mean error 26.6 (model .347 / 28.7); the model explains the same season better (r .76 vs .62). Davis 2015: .286 (model .314, BABIP .319).

* **The xHR/FB and xBABIP tabs follow the card's filters; In Split rows on both by-season tables (Sean, 15 Oct 2026, Henry Bolte's popup on
  Aug 1 – Sep 27: "Allow the top table to be on the given filter split and allow the second table to add an additional row for the given split
  from the filters and do the same for xbabip as well make that go to the split from the filters")**: `renderXhrfbTab`'s MLB branch builds
  the HR/FB build-up on the view whenever a date window or split is on (`winIdx() || splitActive()`), the way the minors branch always did —
  `hrfbView(p)` (his HR from the day rows, fly balls + popups from the Mix buckets, FB EV / FB Brl% / LD Brl% / Pull FB% off `V(p).m`) against
  `hrfbLevel("H")` (the same numbers over the card's reference pool in that view; it now keeps each hitter's xHR/FB in `arr.x` for the heat), the
  sub-head naming the view and "against the qualified hitters in this view"; a card with no filter keeps the full-season build-up from the career
  files. A window has no Savant fly-ball count, so his line-drive homers aren't counted in there (the HR/FB row's tooltip says so; a point or so
  of HR/FB). **In Split rows** (`tr.insplit`, the season table's lead and tint): `hrfbTable` adds one under the card's season — HR, FB, FB EV,
  FB Brl%, HR/FB, xHR/FB (= the build-up's Expected HR/FB) and Diff from the view, each cell ranked among the window's qualified hitters — and
  `babipSeasons(p, g)` one with the view's BABIP, the nine drivers' xBABIP in that view (`V(p).m.xbabip`, = the build-up's Expected BABIP),
  Diff and the drivers (`xbabVal`, hoisted out of `renderXbabipTab`; sprint speed the season's), ranked among `pool(g).ref` in the view; a
  season he has no MLB line for (a minors card) gets the row at the foot, labelled with the level; the totals rows leave it out. The xBABIP
  build-up already followed the view. Bolte Aug 1 – Sep 27: 8 HR on 22, xHR/FB 29.3% against 36.4%; xBABIP .359 against .420.

* **Park factors: the stadium's effect on his wOBA, and a park-neutral xwOBA (Sean, 15 Oct 2026: "In the xwoba tab on the actual vs expected
  table could you add a stadium impact that accounts for all stadium related impacts to their woba like hr to fb impact babip impact elevation
  environment etc"; "I'd like the xwoba to be stadium adjusted actually so can we add in stadium impacts, but I'd also like it to be stadium
  neutral if that makes sense so it can measure just pure true skill not stadium impacted")**:
  - **The table** — `hist/parks.js` (`window.DRAFT_PARKS`, 30 KB, `tools/build_parks.py`, repo only, run by hand each winter and after a park
    changes): per venue × season × batter side, the park's residual on what happened *given the contact* — a park-blind outcome model (out /
    1B / 2B / 3B / HR from EV, launch angle, pull angle and batter side, `HistGradientBoostingClassifier` on every tracked ball in play 2015-26,
    every park pooled) scores each ball, and a venue-season-side is its mean (actual − expected) per unit: **HR per fly ball + popup** (points),
    **non-HR hits per non-HR ball in play** (BABIP points), **bases per non-HR hit**, each centred on that season's league; **K% and BB% per PA**
    against the batter's and the pitcher's own season rate away from the park (both sides pooled). A venue is a park in one configuration
    (`VENUE`: Truist 2017, Globe Life Field 2020, Steinbrenner Field 2025, Sutter Health Park 2025, Buffalo 2020 / the three-park 2021 / the
    renovated Rogers Centre 2023, Camden's left field 2022-24 and 2025, loanDepot's fences 2020, Tal's Hill gone 2017, Comerica's fences 2023,
    Chase's humidor 2018); a season's factor pools the venue's seasons Y−2..Y (the nearest three when fewer exist) shrunk by n / (n + k), k
    from the variance decomposition (the per-unit noise over the spread of the true park effects: ~120 fly balls, 1,200 balls in play, 220
    hits, 700 PA for K%, 2,900 for BB%; the true spreads 1.9 HR/FB points, 9.6 BABIP points, .06 bases, 1.5 K% points, 0.5 BB%). Cross-checked
    against Savant's 3-year park factors by side (2026): HR r .81, BACON .79, SO .83, BB .61, 2B .76 — a different method (theirs is home vs
    away totals, this is given the contact), so the levels differ while the parks line up. 2024-26: Coors BABIP +26 / +22 points (L / R),
    Fenway +12 / +18, Oracle HR −3.0 / −0.7, Dodger +1.2 / +2.3, Citizens Bank +2.8 / +2.2, T-Mobile K% +3.5 and BABIP −15, Busch K% −1.9.
    Every park's `home_team` comes with the pitch, so the park is the nominal home team's (the odd neutral-site game counts as its). The inputs
    themselves barely move with the park (a hitter's FB EV at Coors reads −0.7 mph against his elsewhere, Detroit +0.9, LD% at Coors +2 — mostly
    tracking calibration; not adjusted).
  - **Per hitter** — `m.pkhr / pkbab / pkxb / pkk / pkbb`: his parks' residuals weighted by his fly balls + popups, non-HR balls in play, non-HR
    hits and PA there, by the side he hit from (a switch hitter by each PA's), and `ctx.pk3` = his top three parks by PA. `build_data.py`
    (`park_fields`, from the day rows + `load_parks()`; `PARK_CODES` / `PARK_ALIAS`) writes them, and **`pk`** — the park's index in the table's
    `codes` — is appended to `HITTER_DAY`, so `V()` re-derives the exposure in a window (`parkExposure`; the table loads with days.js or when a
    window first needs it, and its arrival empties only the provisional caches). `data.js`, every `hist/mlb-YYYY.js` and every day file were
    patched in place from the PA data (scratch `park/patch_pk.py`; the past seasons' day rows, 77 fields, are padded with nulls to the global
    field list's 82 and `pk` sits at 82 — `V()`'s row loop skips a null like a missing field). `tools/build_career.py`'s `talent_of` takes
    the same halves (`m.pkk / pkbb`), and `hist/career-bb.js` was regenerated (4,815 of 7,530 seasons moved, almost all by a point or two).
  - **xwOBA is park-neutral**: `talentCore`'s actual K% / BB% halves are his rates less his parks' effect on them (the contact pieces are read
    off his contact and don't carry the park). **xwOBA in his parks** (`xwpk`, column "xwOBA, his parks" in `SIDE_H` / `LB_EXTRA_H` / Filters ▸
    Stats after xwOBA proj., `talentCore`'s `rawPk`) is the same pieces with his parks' residual put back on each — a Rockie a few points up,
    a Giant down. The **xwOBA tab**: an "In his parks" row under the marked xwOBA (the Next season band still steps from xwOBA), and
    **Stadium** as a piece in Expected vs actual — the actual pieces enter park-neutral and a Stadium toggle in the Shapley swap puts the parks
    back, so the piece rows say what he did beyond the park and the Stadium row what the parks did (Expected "neutral", Actual his top park and
    share; the note lists the five residuals and where he hit; a piece's Diff cell names the park-neutral actual its ± is priced on). Tovar
    2026: xwOBA .282, in his parks .296 (Coors 48% of his PA: BABIP +9 points, HR/FB +0.3, K% −0.8), wOBA .270 — Stadium +14 of a −12 gap,
    HR/FB −13, BABIP −9. Judge 2025: Stadium −1 (Yankee Stadium HR +0.7 but BABIP −6). Glossary `xwpk`, the xwOBA entry.

* **Park-neutral outcomes, ball by ball (Sean, 15 Oct 2026: "what would a 98 mph line drive x launch angle do in a neutral stadium / Like I
  want the outcome to be stadium neutral, so for all of the ones in history in coors or t mobile etc I want them to be adjusted to neutral and
  then that be what the xbabip and xhr/fb is based on")**: what was already neutral — the directional model's per-ball expectations (every park
  pooled, no park input: the league-average park for that ball) and the xBABIP drivers (they read his contact, not where it landed) — stays;
  what wasn't — his actual HR/FB, BABIP and bases per hit (so the Luck rows, which a Rockie's park sat inside) and the HR fits' targets — is
  neutralized ball by ball now.
  - **The cells** (`tools/build_parks.py` `cells()`, `hist/parks.js` v2 `cells` / `edges` / `buckets` / `centre`, 147 KB): a second outcome
    model beside the park-blind one, the same inputs (EV, launch angle, pull angle, side) plus the season and **the venue as a category**
    (`HistGradientBoostingClassifier`, every tracked ball 2015-26, 1.38M); each ball's park effect = aware(ball, its park) − blind(ball) on
    P(HR), P(non-HR hit) and expected non-HR bases, averaged into cells per venue × batter side × Mix bucket (the build's eight: GB, PU, LD and
    FB each pulled / straightaway / the other way) × exit-velocity band (<85, 85-92, 92-97, 97-102, 102-106, 106+, plus the bucket's all-band
    mean for a ball with no exit velocity), a cell's deviation from its bucket's mean shrunk by n / (n + 60), and **centred per season** (the
    mean cell value per typed ball in play that season comes off every ball, so neutral is that season's league-average park and a season's
    effects sum to zero — uncentred, the pooled cells drifted +0.2 HR/FB points / +0.5 BABIP points league-wide in 2025-26). What they say:
    Coors turns a 97-106 mph fly ball into a homer 7 points more often than neutral (+.07) and gives a 97-102 mph fly ball .06 more hits; Oracle
    takes 6-8 points off the same fly balls; Fenway gives a 92-102 mph fly ball ~.10 more hits (the Monster's doubles) and takes 5-6 HR points off
    102+; T-Mobile takes .02-.03 off every fly ball's hit chance; Yankee Stadium adds 3 HR points to a 92-102 mph fly ball and takes 3-4 off
    102+ (the porches against the deep middle). The exact per-ball effects (both models' difference ball by ball) and the cells agree per
    hitter-season at r .77 on HR / .83 on hits — the rest is the two trees' disagreement on a given ball, which the cells average out, so the
    cells are what ships (the build, the patch and the app all read the same table). The venue-mean factors (`f`) stay for K% / BB% per PA.
  - **Build**: `park_cells` in `build_data.py` gives every PA-ending ball in play its cell's three numbers less the season's centre (`pkh` /
    `pkb` / `pkx` per pitch, 0 outside the thirty parks or without the table), `daily()` sums them, **`pkh pkb pkx` are appended to
    `HITTER_DAY`** (3 dp), and `park_fields` turns a season's sums into `m.pkhr / pkbab / pkxb` through `park_neutral`: his HR/FB, BABIP and
    bases per non-HR hit less the same balls' at a neutral park — a home run the park gave is a non-HR ball in play at neutral (the neutral
    BABIP's denominator gains it), a hit it gave comes off the hits; `pkk / pkbb` and `ctx.pk3` as before. `data.js`, every `hist/mlb-YYYY.js`
    and every day file were patched in place from the PA data (scratch `neutral/patch_neutral.py`; `meta.dayFields.H` 83 → 86), and `app.js`
    `V()` re-derives the three from the window's rows (`parkNeutral`, the same arithmetic) with the venue-mean exposure as the fallback for
    rows without the sums.
  - **The fits refit on park-neutral home runs** (scratch `neutral/refit.py`, the same recipes as before): `XHRFB.d` evfb .332 → .345, brfb
    .401 → .394, brld .218 → .219, pfb .094 (held out by season r .883 → .892, rmse 3.21 → 3.06, next season's HR/FB r .640 → .647); talent
    xwOBA's `TW_HF` c .104 → .096, evfb 1.365 → 1.364, ev90 .828 → .822, pfb .096 → .097 (.834 → .843, next season .674 → .682) — in `app.js`
    and `tools/build_career.py` (`TW_XHRFB[0]`, `TW_HF`), `hist/career-bb.js` regenerated with **`pkhr` / `pkbab`** appended to `SBX_KEYS`.
  - **The outputs themselves are park-neutral (Sean, an hour later: "Do you get that? Like I want stadium impacts stripped out of the outputs
    per say")** — the first cut had kept the raw BABIP / HR/FB as the final numbers with a Stadium row under them; that lasted an hour. Now
    **`m.babip` is park-neutral in `V()`** (the raw one stays as `m.babipr`): his balls in play at a neutral park, everywhere the site reads
    BABIP — the Leaderboard column, the pool's percentiles, the Batted Ball Quality bars, the tabs, the by-season tables, the season table's
    BABIP column (`sbVal`, via each line's `bx.pkbab`; the totals through `sbxCombine`, the In Split row through the view's) — and **HR/FB** is
    park-neutral wherever it shows (the xHR/FB tab, HR / FB by season, the Batted Ball Quality bar, the season table's column, the heat pools
    `hrfbLeague` / `hrfbLevel` / `sbxPool("babipn")`). The xBABIP / xHR/FB build-ups run League → drivers → Expected (marked) → Luck → the
    park-neutral number as the band row, and a **note under the table** gives his raw number and what his parks added ("In his parks he hit
    .267: +12 points, Coors Field 48%"); the by-season tables keep the **Park** column as what his parks added (raw = shown + Park) with Diff =
    shown − expected; the xwOBA tab's Expected vs actual has every actual piece park-neutral, its **wOBA row is his park-neutral wOBA** (his wOBA
    less what the parks did to his actual pieces, `pkEff`) and an **In his parks** row after it carries his raw wOBA and the park's ± (the Stadium
    piece inside the Shapley swap is gone with it); **BABIP luck** (`bluck`) is on the neutral BABIP. The `kneut` second mark and the Stadium rows
    are out of the tabs (`expMark` keeps its class argument). Glossary `babip` / `xbabip` / `bluck` / `xhrfb` say so. Tovar 2026 (Coors 48% of
    his PA): BABIP .255 (his parks .267, +12), HR/FB 8.4% (9.4%, +1.0), wOBA .253 at a neutral park (.270, +17); the season table's 2026 line
    BABIP .257 (official counts) / HR/FB 8.4%, the career row .304 / 10.5%; Aug 1 – Sep 27 from the day rows: BABIP .328 (+13 at his parks).
    Judge 2025: BABIP .382 (raw .376, Yankee Stadium −6), HR/FB 29.5% (30.6%, +1.1). The league's 300+ PA hitters' park effects average ~0.

* **The pitcher side's round trip, 15 Oct 2026 — all back as it was (Sean: "Can you get rid of the p stuff and just bring back the stuff vs raw
  and bring back everything I had you eliminate")**: after the model audit (scratch `audit/`; its findings are in §4's entries and the report under
  that folder) Sean asked for skill only on the pitcher side ("I want to only measure and include stats that are truly predictive, measures of skill,
  and not luck or noise at all ... eliminate on the pitchers side everything that is not true skill"). PR #633 made pERA the headline, the Rating the
  p(K-BB)% percentile, the card one skill-only set and every list skill-only; an hour later ("I still want the old generic expected stats ... put back
  the stuff that was in there under the raw button and then keep what you have right now under skills") PR #634 put everything back and left the
  skill set as the card's second side (Skills ▾ in Stuff's place) and a Skills column set; an hour after that this entry's ask undid that too.
  `app.js` is PR #632's again byte for byte but for one line in the saved-list migration (`pkbb` in the `gone` list, `state.lb.skillGone` putting a
  pitcher list either Skills set had written back to Standard once): nERA the headline, the Whiff% 50 / xBB% 50 Rating (`PITCHER_SCORE_WEIGHTS`,
  `data.js`), the Raw ▾ / Stuff ▾ dropdown with the Stuff side's xK% / xWhiff% / x2-strike Whiff% / xCalled Strike% / xFoul% of contact / xBB% /
  xGB% / xPU% / Mix xwOBA and xnERA on the band, the Pitching+ tab's Act / Exp pairs, xCalled pair and the K% / BB% build-ups, the Leaderboard's
  sets and picker, home, the season table, the Recent defaults and the Pitching+ board. pERA / pK% / pBB% stay in `RETIRED_P` (computed on the
  pool, not listed), as since 4 Oct. **What the audit found about them, for the record** (year to year 300+ BF both seasons; first half → second
  half 2021-26): pK% repeats .84 / predicts the second half .71 against K%'s .72 / .65; pBB% .60 / .53 vs BB% .55 / .48; Proj. Whiff% .82 / .78 vs
  Whiff% .75 / .74; xGB% .90 / .74 vs GB% .77 / .68; xPU% .87 / .56 vs PU% .61 / .47; pERA (the pERA machinery) repeats .69 vs nERA .52 and predicts
  next season's ERA / nERA / points per inning .41 / .61 / .56 against .35 / .54 / .49 (starters 150+ BF); a p(K-BB)% Rating would forecast next
  season's points per start at .61 against the Whiff% / xBB% Rating's .50; of pitchers whose K% ran 4+ points over their pK%, 90% struck out fewer
  the next year (−4.0 on average), 2-4 over 82% (−2.4), 2-4 under 75% rose (+2.3); BB% 2+ over pBB% fell 84% of the time (−2.6), 2+ under rose
  90% (+1.7). The expected called-strike rate was the one expected rate that forecasts worse than the raw stat (next season's called-strike rate
  r .49 against .63 for his own; its leftover — the catcher, his own deception, the umpire — repeats at .4-.5). The noisiest Raw rows at 300 BF:
  3-ball Strike% .35, 1st-pitch .51, BB% .55, PU% .61, Strike% .62, Called .63. Sean knows all of it and chose the site as it was; don't bring the
  Skills side, the pERA headline or a p(K-BB)% Rating back unasked.

* **The card's tabs copy the bar's Filters ▾ / Raw ▾, and so does the popup's × (Sean, 15 Oct 2026, Messick's card on his phone: "I'd like the
  text boldness size and everything to be identical", then "the bottom four to copy the filters and raw button not the other way around / And also
  make the x button the same style as well")**: the type already matched (700 Barlow Condensed, 18px on a desktop / 14px on a phone, line-height 1);
  the block at the end of `styles.css` gives `.btabs .btab` the bar's box — 40px / 36px tall, 14px / 7px of side padding, **no shadow** (the
  tabs' lift is gone; the bar's buttons never had one — a version that lifted the bar's buttons instead lasted an hour, PR #636) — and makes the
  popup's × (`.pgbar.xbar > .xpopx`) the same button, square at the height, white with the navy × in that type. Checked by computed style in the
  popup on both layouts: every property equal but the edge colour, which stays white on the blue bar and `#c3d3e3` on the white tab strip, where a
  white edge would vanish. The `box-shadow: none` rule carries `:not(#pop *)` for a second id, since the 12 Oct "Buttons lifted" rule's own
  `:not(#pop *)` gives it two.

* **The phone's page bar and column-name row even at 44px, the arrows always drawn (Sean, 16 Oct 2026, from the pitchers' Leaderboard on his
  phone: "make the bottom bar slightly taller and make it so the back and forward arrows never disappear when scrolling through pages as well and
  you can make the header row slightly taller too to make sure the bottom bar and header row are even height")**: the block at the end of
  `styles.css` — `#pagerbot.phbot` is 44px (was 36) with 30px buttons and select, `body.brlb #colhead .h` has a 44px minimum (the names had sat
  at 23+), and a disabled ‹ / › on the first / last page keeps its full ink, edge and surface (the `.pbtn:disabled` 40% opacity had faded it),
  only the cursor saying it's inert. Headless: bar 44, header row 44, buttons 30, arrows at opacity 1 on pages 1 and 2. Desktop unchanged.

* **A bigger ×, bigger tab buttons with the shadow back, the text as it was (Sean, 16 Oct 2026: "make the x a little bit bigger, and then make the
  bottom tabs the actual button itself a bit bigger and give it back the shadow, but don't make the text bigger")**: the block at the end of
  `styles.css` — the popup's × is 46px (42 on a phone; the bar's strip over the buttons grows to 58 / 52px of top padding and the filter chips' row
  to the ×'s height), and `.btabs .btab` is 46px tall with 18px of side padding (42 / 11 on a phone) with the soft lift again; their type stays
  Filters ▾'s 18px / 14px 700 condensed. Headless: × 46 / 42, tabs 46 / 42, Filters 40 / 36, the four tabs on one row at 390px.

* **Blue below the bars (Sean, 16 Oct 2026, Messick's Spring tab: "After the similar players stuff, have a red line break like at the bottom of the
  player header and then make everything below it blue. And then keep the buttons how they are (maybe increase the button size a bit but don't touch
  the text) and then when the tab pops up it looks how it does but the stuff outside of the tab below the red line area is the blue color")**: the
  block at the end of `styles.css` — on his page and in the popup the `.pbelow2` section (the tab strip and the open tab's white box) sits on the
  band's blue (`--band2`) under a 3px stripe-red rule right after the Similar row, bleeding to the screen's edges the way the band does (the desktop
  page's `min(6vw, 96px)`, the popup's 20 / 12px, a phone page already edge to edge); the white tab box keeps its 860px width, centred
  (`.btabbody`). The tabs are 50px / 46px tall on a phone, type unchanged. The card in `#modal` (the Mock Draft room, the board's spring cards) is
  untouched. Headless on page and popup, phone and desktop: the section spans the viewport, the box 860 / 364px.

* **The picked tab in the open-Filters dress, the × at its old size, blue to the foot (Sean, 16 Oct 2026, Tolle's popup: "Make it so the bottom tabs
  when selected have the same behavior as the filters button and also make the box of the x the same height and length as it originally was same
  dimensions just give it this style it has now and even make the x the same size it was before too and then also make the white at the bottom be
  blue too")**: the block at the end of `styles.css` — the picked tab is filled the band's blue with white type and a **1px white edge**, as Filters
  is while its window is open (its edge had been the blue, so on the blue ground it read as a bare word); the popup's × is its original 34px box
  (30 on a phone) with the 24px / 22px `--body` glyph, in the white box with the navy × (the strip over the bar is 52 / 44px again, the chips' row
  34 / 30); the popup's 28px bottom padding is inside the blue section (plus the home-bar inset on a phone), and on a desktop page the body's 48px
  bottom padding is the blue's own, so nothing white shows under it. Headless: 0-1px under the blue on page and popup, both layouts.

* **The tabs' outline exactly Filters' (Sean, 16 Oct 2026, Ohtani's popup: "The bottom buttons outline style looks a bit different than the
  filter and raw, I think it might be something to do with the shadow or whatever but make it the same")**: on the blue ground a white edge reads,
  so `.btabs .btab` takes the bar's buttons' 1px white edge and no shadow (the block at the end of `styles.css`); the blue-grey edge and the lift
  are gone. Computed style on both layouts: edge and shadow equal to Filters ▾ / Raw ▾ and the ×; the tabs keep their own 50 / 46px height.

* **Blue under the home bar on a phone's full page too (Sean, 16 Oct 2026, Jensen's page: "I'm still seeing the bottom white area")**: the
  phone body's bottom padding for the iPhone's home-bar inset (`env(safe-area-inset-bottom)`, 34px on his phone, 0 headless — which is why the
  13 Oct-style check missed it) sat under the blue section as a white strip. On the player page it's 0 and `.pbelow2` carries the inset in its
  own padding (`calc(24px + env(...))`), as the popup already did; the wrapper's and `#xboard`'s bottom margin / padding / border are 0 there too
  (a last pixel of white). Checked headless with every `env(safe-area-inset-bottom)` swapped for 34px: 0px under the blue. The block at the
  end of `styles.css`.

* **The page's own bounce blue on a phone (Sean, 16 Oct 2026: the white "doesn't show up when I select a player page from the leaderboard but
  when I just search a player it still does")**: the popup can't bounce (`overscroll-behavior: none`), the full page can, and iOS paints the pull
  past the foot with the document's canvas — body's white ground, since `html` has none and body's propagates to it. On a phone's player page
  `html` (`:root[data-view="mobile"]:has(body[data-mode="player"])`) takes the band's blue, so both bounces are blue (the top one meets the blue
  header) while body keeps its white under the bars and tables. The block at the end of `styles.css`.

* **xwOBA proj. with his last two seasons and an age curve (Sean, 16 Oct 2026: "you had a prior recommendation under (1) for the projected xwoba
  for the next year and it involved stuff like age and other stuff, can you implement that")**: `projFill(v, p)` in `app.js` (in place of `aaaFill`,
  the last step of every hitter `V()`) builds `txwp` from this season's talent xwOBA against its league **plus his last two seasons' talent against
  their own leagues, weighted by PA × .4 (last season) / .2 (the one before)** (`TWP.w`; `hist/career-bb.js` now carries **`pa`**, appended to
  `SBX_KEYS`, and a top-level **`lg`** = each season's talent league wOBA — `season_bb` in `tools/build_career.py`, the file regenerated), the Triple-A
  line where there is one (the 12 Oct pooling, unchanged), everyone's 250 PA at 30 points under the league, and then **an age curve** (`ageAdj`): a
  piecewise line in his age this season (knots 24 / 27 / 30 / 33) fitted on what the multi-season projection missed by age — 21 +13, 23 +6, 25 +2,
  26 0, 28 −2, 30 −5, 32 −9, 34 −12, 36 −14 wOBA points (ages clamped to 19-41). Scratch `audit/h_proj.py` / `h_age2.py`, every 100+ PA hitter-season
  2015-25 against his next season's wOBA (100+ PA, 3,699 pairs), held out by season: r .499 → .513 with the two seasons → .522 with the curve, error
  36.8 → 36.2 wOBA points; 300+ PA both years .555 → .558 / 30.5 → 29.8. Full season of a regular MLB season only; a window, split, minors season or
  span keeps the one-season arithmetic (`talentOf`'s, kept as `m.txwm`). `colsFor` loads career-bb.js (and aaa-tw.js) while the column shows and the
  pool / rank key carries their arrival (`hxKey`); until it's in, the one-season number plus the age curve shows and the fill runs again. The **xwOBA
  tab** has a row per prior season ("2025 · 679 PA": his talent vs that league, →), the Triple-A row, a **Regression** row and an **Age N** row stepping
  to the Next season band. Judge 2026 (age 34, 285 PA at .391; 2025 .422 on 679, 2024 .455 on 704): regressed .386, age −12 → .374 (the one-season
  number .354). Yordan .400, Trout (34) .344.

* **The Expected vs actual table: Actual first and heat-mapped, Diff kept, the IBB row, no Batted-ball model row (Sean, 16 Oct 2026, Wood's
  xwOBA tab on his phone: "make intentional walks be IBB", then "keep the diff column ... get rid of the batted ball model row at the bottom ...
  put the actual column before expected and heat map the actual column too"; a Diff-less version lasted an hour)**: the table is Piece · **Actual** ·
  Expected · Diff · ± wOBA · Share. The Actual cell of every piece but IBB, and the wOBA row's, is filled with his percentile on that park-neutral
  value among the pool's qualifiers (`ACT_OF` / `ACT_DIR` / `pcA` / `actTd` in `renderTalentTab`: each qualifier's own K% / BB% / HR/FB / BABIP /
  bases per non-HR hit less his parks' effect, K% turned over so red is good, 20 needed); the intentional walks row is labelled **IBB** (its note
  still says they're not in wOBA); the In his parks row reads his raw wOBA, then the park share, the park's ± and its points; the Batted-ball
  model row (the directional model's xwOBA beside his) is gone — `m.dxw` is still built. A note row spans six.
  **HBP and extra bases re-examined the same day** (Sean: "I'm also curious about hbp in xwoba ... Also the extra bases component too"; scratch
  `audit/h_hbp_xb.py` / `h_xb2.py`, 1,819 / 3,699 pairs as above): HBP rate repeats at r .65 (k ~270 PA), moves xwOBA by 6 points (sd) and no
  process explains it (a skills fit r .19) — league, shrunk or fitted versions change the projection by ≤ .001, so it stays his own rate. The
  extra-bases piece (xSLG / xBA with the talent xHR taken out) tracks his actual bases per non-HR hit at only r .18 same-season / .03 next —
  it is mostly the talent-HR − actual-HR gap (r −.52), a power residual — yet it carries forecast value (league in its place: next-season r
  .551 → .536; actual HR instead of xHR .537; a skills fit .544); half model / half his actual bases per hit is the one version that measures
  better (.557 / projection .562, RMSE 30.1 → 29.8), second-decimal. Not shipped; offered.
* **The projection is its own table on the xwOBA tab (Sean, 16 Oct 2026, Wood's build-up on his phone: "Can you make the projection piece a
  separate third table so it doesn't make the xwoba build up table too long")**: the xwOBA build-up ends at xwOBA (and In his parks); a second
  `buildUp` in `renderTalentTab`, **Next season · 2027**, starts from an "xwOBA · 2026" row and carries the prior-season rows, the Triple-A /
  rehab rows, Regression, Age and the Next season band (the single-season fallback band too), between the build-up and Expected vs actual. Drawn
  only when there is a projection (`hasProj`: a regular MLB full season, no window or split).
* **xwOBA's HR piece is the barrel fit (Sean, 16 Oct 2026, Anthony's 2025 build-up reading xHR/FB 23.7% against the xHR/FB tab's 26.9%:
  "switch it so both include barrel %")**: `talentCore` prices his fly balls with `XHRFB` (FB EV, FB Brl%, LD Brl%, Pull FB% — the xHR/FB tab's
  own fit, through `hrfbFit` against `L.hr`) instead of the exit-velocity-only `TW_HF` of 11 Oct; `TW_USE_EV = false` in `app.js` and
  `tools/build_career.py` (`TW_HF` stays for the record, `true` puts it back). `hist/career-bb.js` and `hist/aaa-tw.js` regenerated; app and
  file agree (Anthony 2026 .321, Wood .386, Judge .394, Soto .398). The build-up's xHR/FB and the tab's can still sit a few tenths apart: the
  build is over fly balls + popups (its league 13.9% in 2026), the tab over Savant's fly-ball count (13.7%) — the step's note says so. The 11 Oct
  test had the EV-only fit a hair better at next season's wOBA (r .556 vs .551); Sean took the consistency.

* **Fixing the flaw on home (Sean, 16 Oct 2026: "guys that are very elite at a few skills and have like one or two things holding them back like
  Garrett Mitchell (gb rate or k rate), James wood (same thing), Roman Anthony (same thing) ... an indicator thing like the movers table where it shows
  players like that that have recently improved on the big flaw skill that's holding them back")**: a fourth home section under the three-across grid
  (`renderHome`, after Movers; class `hflaw` on an `hlead2` section), from the day rows like Movers (`loading` until days.js is in). For every hitter
  with 200+ PA (`FX.minPA` — Anthony's 242) the xwOBA build-up's pieces off `V(p).tal` on the full season — K% (`xk`), BB% (`xbb`), xHR/FB (`xhf`),
  fly balls (`fbs`), xBABIP (`xbab`), extra bases (`tph`); HBP left out — each swapped alone into the league's set and priced in wOBA points
  (`twRaw` × the league scale, as the tab's build-up does). **Elite** = his two best pieces worth +30 together (`FX.elite`); the **flaw** = his two
  worst pieces at −10 or under (`FX.flaw` — "one or two things"). Then under the last 30 days (Movers' `win30`, 75+ PA) the same pieces from the
  window's `V(p).tal` (talent is built against the full-season league in a window too), **If it held** = his season build with only that flaw piece at
  the window's value, the row's flaw the one that gained most, the gain ≥ 5 points (`FX.gain`), ranked by it, five rows (four on a phone). Desktop:
  Player · Tm · Elite at (the two best pieces' words) | The flaw: Piece · Season · Last 30 | xwOBA: Season · If it held (filled by its place among the
  season's 300+ PA xwOBAs) · Δ; a phone: Player · Flaw ("K% 29.6% → 21.0%") · xwOBA · If held · Δ; a name opens his xwOBA tab; a note under the table
  says the rules. On 27 Sep 2026 it reads Goodman (K% 29.6 → 21.0, +38), Sanoja (xHR/FB), Betts (xHR/FB), Schwarber (K%), Mayo (K%); Mitchell is 12th
  (K% 32.0 → 29.2, +12 — his fly-ball share went the other way), Wood and Anthony qualify as candidates but neither flaw moved in the window (Wood's
  fly-ball share 26% → 8%, Anthony's K% up), so they're off it — the card says who moved, not who should. A window piece on ~100 PA is noisy by nature
  (a K% half his actual rate; xHR/FB on ~30 fly balls); the "if it held" number takes the rest of his game as it is.

* **Fixing the flaw is a page (Sean, 16 Oct 2026, from the card on his phone: "make it so I can expand the fixing the flaw table and see the whole
  table of it, like maybe make it its own page and it'll have its own button page on the menu")**: the card's arithmetic is `flawRows()` (before
  `renderHome`; `FX` / `FX_PCS` / `flawNote` beside it, cached per dataset and whether days.js is in), and **`#flaws`** (`renderFlaws`, mode `flaws`,
  in the Pitching+ board's standing card like the Claude rankings — every `[data-mode="claude"]` rule in `styles.css` names `flaws` too) lists every
  row it ranks: a `brTable` (`pbt flawt`, Rk and Player frozen) with Rk · Player · Tm · Elite at | The flaw: Piece · Season · Last 30 · PA | xwOBA:
  Season · If it held (filled) · Δ, on a phone Rk · Player · Flaw · xwOBA · If held · Δ; the count line says "33 hitters · 111 elite with a flaw";
  a name opens his page on the xwOBA tab; the rules note under it. The page asks for the day rows itself (`ensureDays`, "Loading game-by-game
  data…" until then). **The header** has a **Fixing the flaw** button after Pitching+ (`pitchBoardEl`; `readMode`, `renderNow`'s `pitches` set,
  `listMode`, `BACK_MODES`), and home's card keeps its five / four rows with a "Full list →" link to the page in the Leaderboard link's place.

* **The page's windows, the bars popup, the build-up's names, centred (Sean, 16 Oct 2026, from the page on his desktop: "this can be a thing where it
  can recognize players over the past months or x days", "when i select the player ... a pop up window that shows ... at the top his season long xwoba,
  then below his k% and then below that all of the inputs that go into his k% and for all of them have it be the percentile bars", "for the skills he is
  elite at show that for the skills in the xwoba build up ... xbabip and xhr/fb for garrett mitchell", "make it look like the leaderboards one where it
  is centered on the page")**: `flawRows(winId)` takes a window — `FX_WINS` (last 14 / 30 / 45 / 60 / 90 days from the last game day, last 100 / 150
  PA), a pill on the page (`fxSet.win`, `draft2027.flaws`; `fxWin` scales the window's minimum: 75 PA for 30 days, 40-150 by length, ¾ of N for a
  last-N) — the home card stays on 30 days; the **Elite at** column and the popup's words are the build-up's own piece names (`FX_PCS`: K%, BB%,
  xHR/FB, Fly ball%, xBABIP, XB/hit — "xHR/FB, xBABIP" for Mitchell), the row keeps `elite` = his two best pieces. **A name opens `flawPop`** (a
  `.phmodal.fxmodal` over the page, `.fxwin`: × / backdrop / Escape close; his name in the head opens his xwOBA tab): two `pctChart`s side by side
  (stacked on a phone) — **Full season** (percentiles among the 300+ PA hitters) and the window (among hitters at the window's minimum) — each with
  xwOBA, then the flaw piece and the inputs the build reads for it (`FX_IN`: K% → K%, xK%, Whiff%, Z-Swing%, Chase%, Strike% seen; BB% → BB%, xBB%, the
  eight xBB% inputs; xHR/FB → FB EV, FB Brl%, LD Brl%, Pull FB%; Fly ball% → FB%, Popup%, LD%, GB%; xBABIP → the nine drivers; XB/hit → xSLG, xBA, Brl%,
  EV90), then each elite piece the same way; `fxVal` reads `V(q).m` or the talent pieces (`@` keys), sprint is the season's in a window. **Centred**:
  the page is a `.flawpage` (`width: fit-content; margin: 0 auto` on a desktop, the pill / count, a `#lbtitle`-style title and the note at `width: 0;
  min-width: 100%` so the table sets the width), the table's box scrolling inside it. CSS: the block at the end of `styles.css`.

* **Credibility and this season vs last (Sean, 16 Oct 2026: "give me the ability to see which ones are most credible first or up top and also allow
  me to be able to compare this season vs last too", "make sure to keep the if it held piece though i love that")**: every row carries **Credible**
  (`cred`, a heat-filled column on both layouts) = the flaw piece's reliability at the window's PA, n / (n + k) with `FX_K` (K% 60, BB% 120, fly-ball
  share 110, xBABIP 220, xHR/FB 250, XB/hit 300), then **last season as a witness** (the page always asks for `hist/mlb-<Y−1>.js`): his prior-season
  value already past the midpoint of the move lifts it halfway to certain ("backs the move", the cell's tooltip and the popup's head), one on the far
  side of this season's value cuts it to 70% ("the other way"), in between leaves it. An **Order** pill — **Most credible** (the default: gain × cred,
  `fxSet.sort`) or Biggest gain. **This season vs last** is the window pill's last entry (`winId "prev"`): the base is last season's full-season
  pieces on that season's league (`withDataset(fxPrevDS())`, 200+ PA, matched to this season's players by id), the move is this season's full
  season (200+ PA), the columns read 2025 / 2026, the Elite at / flaw are 2025's, "If it held" = his 2025 build with the piece at its 2026 value, the
  credibility this season's PA alone (no witness); the popup's two charts are 2025 (among 2025's 300+ PA hitters, `r.base`) and 2026. "Loading the
  2025 season…" until the file is in. 27 Sep 2026: last 30 days by credibility Goodman 62%, Schwarber 67%, Mayo 63%, Neto 68%; 2026 vs 2025 Blaze
  Alexander (K% 30.7 → 21.1, 83%), Varsho (26.6 → 18.7, 90%), Arenado (xHR/FB 6.6 → 13.9), Trout (K% 29.6 → 24.4, 91%).

* **The flaw popup carries the card's sections and each split's xwOBA build-up; the pieces are the fits (Sean, 16 Oct 2026, Cagliano's popup:
  "below that it also shows batted ball mix, batted ball quality, etc all of the stuff on the player card ... for both splits. And then it at the
  bottom it also shows this table breakout of their xwoba for both splits", then "for the flaws once again only use the skills in the xwoba build
  up, so instead of k% use xk% etc")**: `flawPop`'s `chart()` appends every `PCT_COLS_H` section (Results, Batted-Ball Quality, Swing Decisions,
  Contact, Batted-Ball Distribution — `cardSecs`, rows resolved the card's way: the metric defs, `expKeys()`, `metricValue`, `OUTCOME_LABEL`)
  under the xwOBA / flaw / elite sections, each split ranked among the same hitters as the rows above, and under each chart the split's xwOBA
  build-up (`.fxbuild`) — **`xwBuildUp(p, v, title)`**, the build-up table factored out of `renderTalentTab` (League → the seven pieces → xwOBA
  marked → In his parks on the view's `V(p).tal`; the tab calls it and keeps the projection and Expected vs actual tables). The mark's yellow
  cell and word have popup rules at the end of `styles.css` (the card's are anchored on `#xboard` / `#modal`). **The strikeout and walk pieces
  are xK% and xBB%** (`FX_PCS`'s fifth entry names the key on `tal`: `xkFit` / `xbbFit`), not the half-and-half the build blends: a piece's
  effect is the fit's gap to the league's own fit (`lgv`: the league's K% − 0.08, `L.bb`) carried into the build's piece, and If it held moves
  the build's piece by the fit's change (`c.own[k] + (now − was)`), so his season xwOBA stays his; the witness reads the fit too; the popup's
  K% / BB% sections lead with xK% / xBB%. Goodman, last 30 days: xK% 27.9 → 20.6, +32.

* **Mix xBABIP (Sean, 16 Oct 2026: "in batted ball distribution can you add in Mix xBABIP below mix xwoba, and make it the same thing that basically
  looks at how optimal their batted ball distribution is for maximizing babip / obviously this ignores quality ev and barrel rate but that is what i
  want for that specific bar")**: the league's BABIP for each Mix bucket — non-HR hits per non-HR ball in play on ground balls, popups, and line drives
  and fly balls each pulled / straightaway / the other way — averaged over his balls in play by bucket, each bucket's balls counted at the share
  that stays in the park (`mixBab(mx)` / `MIX_BK` in `app.js`, set on `V(p).m.mixbab` beside `pullfb`, so a window / split re-derives it from `ctx.mix`;
  a no-direction ball takes its types' mean). **Data**: `consts.mix` carries **`bab`** (per bucket, plus `ld_x` / `fb_x` / `x`), **`h`** (the bucket's
  home-run share) and **`lgbab`** — `pitch_flags` in `tools/build_data.py` writes them beside `v`; `data.js` and `hist/mlb-2015…2025.js` were patched
  from `pa_all.parquet` with the build's own bucket logic (scratch `mixbab/calc.py` → `mixbab.json`); the minors have none yet (no bar there until a
  rescore). On the card: `PCT_COLS_H` Batted-Ball Distribution ends Mix wOBA · **Mix xBABIP**; a `SIDE_H` def (the pool ranks it, 300+ PA), in
  `LB_EXTRA_H` so it draws as a Leaderboard column (Filters ▸ Stats), `SHORT` / `OUTCOME_LABEL` / glossary. 2026, 300+ PA: mean .291, sd .015; top
  Troy Johnston .334, Jung .328, Kwan .327; bottom Raleigh .239, Mullins .246; r .49 with BABIP and .60 with the drivers' xBABIP — the mix is the
  distribution's part of BABIP, the rest is contact quality and speed by design. 2026's per-bucket BABIP: GB .249, PU .017, LD pulled .659 /
  centre .582 / oppo .606, FB pulled .142 / centre .104 / oppo .115 (non-HR balls; pulled fly balls leave the park 37% of the time).

* **A phone's build-up tables end at their last column (Sean, 16 Oct 2026, from Judge's xwOBA tab on his phone: "make the table end where it ends and
  make the bold xwoba wording not be like part of the table like it is now")**: the transparent right border of 10 Oct (120px on the card's tabs, 70px
  in the flaw popup) had drawn the yellow value's word — xwOBA, Expected BABIP, Expected K% … — inside the table's frame as a blank extra column. On a
  phone the framed box (`.brscroll`) hugs the table (`width: max-content`, as a desktop's does) with `overflow: visible`, the word hangs outside it at
  12px, and the tab's box (`.brbox` / `.stuffbox`, the popup's `.fxbuild`) scrolls sideways when the table plus the word is wider than the screen (a
  pitcher's BB% build-up); the page itself stays 390px wide. The block beside the 10 Oct rules in `styles.css`.

* **The card's tabs in the Filters button's box, 14px apart (Sean, 16 Oct 2026, Mitchell's card on his phone: "get the bottom tab buttons to have a bit
  more spacing in between them and give them the exact same size text format everything identical to the filters button")**: the type already matched
  (700 Barlow Condensed, 18px / 14px on a phone, the white edge, no shadow); the box now does too — 40px tall with 14px of side padding on a desktop,
  36px / 7px on a phone — and the strip's gap is 14px (was 8). The block at the end of `styles.css`. The 46 / 50px tabs of the 16 Oct entries above are history.

* **wRC+ as a display scale (Sean, 16 Oct 2026: "what would change if we changed the scale of woba and xwoba to be on the wRC+ scale", then "keep
  the stored numbers and then yeah add a display switch on the appearance tab")**: **Appearance ▸ wOBA scale** (wOBA / wRC+, per device,
  `draft2027.wrc`; `WRC_PREF` / `wrcOn()` in `app.js`, beside `K()`) prints every wOBA-scale number as wRC+ / xwRC+ = 100 × (1 + (wOBA −
  league wOBA) / wobaScale / league runs per PA), each dataset against its own league (`wrcLg`: the dataset's `consts.lgwOBA` when it's loaded,
  else `WRC_LGW` — every season file's league wOBA, MLB and minors, baked in; `WRC_RPA` — MLB runs per PA by season from the official lines,
  the latest season's for a year it lacks and for the minors, since it only sets the scale). A difference (xwOBA − wOBA, a build-up's ±
  column, a flaw's Δ) prints in wRC+ points (`wrcPts` / `wsD`). **Nothing stored, pooled or ranked changes** — a straight line through wOBA keeps
  every percentile and sort; only `fmt()` (keys in `WS_VAL` / `WS_DIF`), `colLab`, the bars' labels / tap note, the Leaderboard's headline
  cell / title / Qualified avg (an each-season span row through `WRC_CTX` = its own season), the Summary (the Career row PA-weighted season by
  season), the season table (`sbLgKey` per line, a minors line against its level; the N Yrs / 162 Game Avg rows PA-weighted through
  `wrcTot`), home's tables, the Fixing-the-flaw card / page / popup, the xwOBA tab's three tables (`fw` / `fwv` / `ptsW`), the game log's
  per-game chips and the tab's name (`labOf`) read the switch; `wsLab` turns "xwOBA proj." into "xwRC+ proj." and so on. **Left on the wOBA
  scale on purpose**: Mix wOBA / Mix xwOBA and xwOBAcon (per ball in play, a different league), BABIP luck (wOBA points), the build-ups' notes
  (they explain the arithmetic in wOBA), Similar's file, Fantasy's xPts. FanGraphs' wRC+ in the season table is theirs (park-adjusted, their
  wOBA) and can sit a few points from ours. Judge 2026: wOBA .369 → 136, xwOBA .389 → 153; 2024 .457 → 199 (FanGraphs 218, park-adjusted).

* **A span sorts on xwRC+; a desktop's Leaderboard pages (Sean, 16 Oct 2026, from a 2015-26 each-season list under the wRC+ switch: "it isnt
  actually sorting by wRC+ here", and "make it so the desktop version also has the pages on leaderboards instead of just one big leaderboard")**:
  (1) the list sorted on the stored xwOBA, and across seasons that isn't the wRC+ order (each season's league differs — Judge 2024's .457 is 199,
  Trout 2019's .4xx 193). Under the switch and a span (`DS.multi`), `val()` sorts a wOBA-scale key (the hitters' headline, `WS_VAL`, `WS_DIF`)
  on the converted value: `wrcRow(p, k, v)` — an each-season row against its own season (`p.src`), a **combined** line PA-weighted over its parts
  with each part on its own season's league — and `fmt()` / the headline cell print a combined line the same way (`WRC_ROW`, set beside `WRC_CTX`
  in `emitRow`); `wrcLg(key)` reads a loaded season file's own constants (`histDataset`, memoised) before the baked `WRC_LGW` table, so the
  current season's row in a span is on its own league, not the span's mean. (2) `phonePages()` is `onePage()` on both layouts: a desktop's
  Leaderboard / Recent lists `phSize()` rows a page (50 there, 25 on a phone; `state.lb.phSize`) with the phone's bar — ‹ 1 2 3 … › and Per page
  (25 / 50 / 100 / All) as the table's last row, sticky at the rows' box's foot — and the count reads "1–50 of 267 hitters · 2026 · 300+ PA"; the
  Qualified avg row closes the last page. The Filters panel's Minimum section has no Per page on the Leaderboard on either layout (it had kept a
  phone one that set Rankings' `pageSize` and did nothing there). CSS: the desktop bar block at the end of `styles.css`. The "one big page" entries
  of 3 and 11 Oct are history for the desktop; `PHONE_ALL` still lists everyone on a phone when true.

* **The season table's heat survives a slow file (Sean, 16 Oct 2026, Eduardo Valencia's page: "make it so the heatmapped stats still get heatmapped
  even with the row being highlighted")**: the current-season row (`tr.cur`, the pale-blue tint) showed its xwOBA plain. The highlight wasn't the
  cause — a heat cell's colour is set inline with `!important`, which beats every stylesheet rule — the race was: `sbxPool(y, key)` builds the
  season's qualified-hitter pool from `hist/career-bb.js` and cached whatever it built under `y:key`, so when that file (1+ MB) landed after the
  table's first draw on a slow line, the empty pool it had cached was reused by the re-render and the cell never got its colour (headless, with
  the file delayed 3 s: no heat; the fix: heat). `sbxPool` now keeps a pool only once `DRAFT_CAREER_BB` is in, like `sbPoolP`'s `sbxReady()` key.
  `hrfbLeague` has the same shape but every caller waits for both files first (`hxReady`), so it's left alone.

* **Settings in place of the ⋯ More menu (Sean, 16 Oct 2026: "Make the three dots thing at the end one button dont have it drop the other stuff down
  and call it settings and have the stat glossary, appearance, color key, and how this page works just be on that page and each be a different button
  at the top for it")**: the header is Home · Leaders · Pitching+ · Fixing the flaw · Fantasy ▾ · **Settings** — a plain link made in `app.js` where
  the `#moresel` menu used to be built (index.html doesn't round-trip; its hidden `.modes-aux` Appearance link stays, and `#appearance` still works),
  the `more` entry is out of `NAV_GROUPS`. **The page** (`renderSettings`, mode `settings`, in `#pboard` — the Appearance page's white card) opens
  with four tabs across the top in the Filters button's dress (`.btabs.stabs`, the CSS block at the end of `styles.css`; each tab a link to
  `#settings/<tab>`, `SET_TABS` beside `NAV_GROUPS`, `state.setTab` the open one, `readMode` routes them): **Stat glossary** (hitters' cards' stats
  then pitchers' — `renderGlossary(g, noCredit)` takes a group now, the data / credit lines once at the end), **Appearance** (`renderAppearance(box)`
  draws into the tab's body; its redraws go through `renderSettings`), **Colour key** and **How this page works** (the lines the More menu's windows
  used to open — `renderChrome` builds them as before and leaves them in `chromeBits`; every page's blurb shows whatever page you came from) — and
  "Games through …" at the foot. Gone with the menu: its Table format shortcut (the Leaderboard's Filters ▸ Table format tab has it) and the layout
  switch (Appearance ▸ Layout is the same control). `BACK_LABEL` / the `document.title` map say `settings`; the sync pull and the local updater
  redraw the Settings page where they redrew Appearance.

* **Fantasy points per unit, and expected (Sean, 16 Oct 2026: "to the fantasy leaderboard page lets get rid of a lot of the stats and keep the ones
  that matter which are the points per unit of measurement and expected points per unit of measurement. so lets add the fantasy points per start, per
  game, per IP, per PA, per at bat, per week and then also add expected of those as well to the regular leaderboard as an option to incliude fantasy
  stats")**: **the Fantasy Leaderboard** (`fLeadCols(grp, trending)`) is three groups over the column names — **Points** (Pts · Pts/G · Pts/PA · Pts/AB ·
  Pts/Wk; pitchers Pts · Pts/G · Pts/GS · Pts/IP · Pts/Wk), **Expected points** (the same as xPts — a hitter's line at his directional xBA / xSLG with
  runs and RBI moved by xwOBA ÷ wOBA, `fXLine`; a pitcher's luck-neutral line, earned runs at his nERA and the balls in play at league value for their
  type, `fPLines`' N — the underlying uPts family is still built by `fLeadRows`, unused) and **Playing time** (G · PA · AB · Wks / G · GS · IP · Wks);
  Recent keeps Szn Pts/G and Trend inside Points. `renderFTable` draws the over row by hand (`tr.over`, a red rule where a group ends on the header and
  every cell, `--overh` so the column names pin under it; CSS at the end of `styles.css`). The Filters fold's **Points basis** segment (Actual /
  Expected / Both, Luck-neutral / Underlying / All three) is gone, with its line in the summary; the note explains xPts for both sides. **The regular
  Leaderboard**: `FANT_H` is Pts · Pts/G · Pts/PA · **Pts/AB · Pts/Wk** and **xPts · xPts/G · xPts/PA · xPts/AB · xPts/Wk** (`fpab fpwk xfpts xfpg xfppa
  xfpab xfpwk`), `FANT_P` Pts · Pts/G · Pts/GS · Pts/IP · **Pts/Wk** and **xPts · xPts/G · xPts/GS · xPts/IP · xPts/Wk** (`fpwk xfpts xfpg xfpgs xfpip
  xfpwk`) — `fantFill` builds every one from the official line and the game logs (weeks = Monday-to-Sunday weeks with a game; a pitcher's expected per
  start spreads the luck-neutral line over his games, `fSpread`), full season of the last three MLB seasons only as before; a **Fantasy** column set
  in `LB_SETS` on both sides (the Stats tab's buttons), the Stats panel's "Fantasy points" and "Expected fantasy points" groups, `LB_EXTRA_H / _P`,
  `RESULT_KEYS`, `SHORT` and glossary entries.

* **Rankings in the table dress with a Draft mode; the Fantasy menu down to four (Sean, 16 Oct 2026: "lets keep the rankings page, and integrate
  that and the draft board so basically with rankings to go into draft mode you hit draft mode, and lets also make it formatted like all the other
  tables are. / and lets keep the mock draft page as well and scoring settings / and then get rid of the rest")**: **the Fantasy menu** is Rankings ·
  Fantasy leaderboard · Mock draft · Scoring settings (rebuilt in `app.js` after `pitchBoardEl`, since index.html's list doesn't round-trip);
  **Eligibility, the Weekly Planner, Claude rankings and the Fantasy page's What if** are off the menus and routes (`readMode` sends `#eligibility` /
  `#planner` / `#claude` home and `#fantasy/whatif` to the leaderboard; `NAV_GROUPS`' Fantasy group is `rankings draft fantasy mock`; `BACK_MODES`
  trimmed; home's off-season draft-prep card links Rankings and Draft mode) — `renderEligibility`, `renderPlanner`, `renderClaude` and the What-if
  columns stay in `app.js`, unreachable, and `hist/claude-2027.js` stays built. **Rankings and Draft mode wear the B-Ref dress**: `brOn()` is
  `onePage() || rankings || draft` and `body.brlb` follows it, so the Leaderboard's rules draw them — Rk · Player · Tm · PA · the headline · the stats ·
  Pos, the title over the red rule ("Hitting Rankings by xwOBA", "your order" once the list is his own; "Pitchers Draft mode"), the sorted column
  filled, a long name ellipsised; the Qualified avg foot is the Leaderboard's alone (`onePage()`). What they add gets its room in the block at the end
  of `styles.css` (80 roots, over the B-Ref dimensions block): an Edit rankings row is 34px for its tick box · drag handle · rank box · ▲▼ · tier box,
  and the **Draft** column (`.act`, the Draft board's sticky right column since the first day — header cell `h act` now, so a phone orders it last)
  is opaque with a 2px ink rule, so it reads as a pinned column where it covers Pos until the box is scrolled. **Draft mode** is a button at the right
  of the Rankings bar (`#rankdraft` in `renderRankTools`: sets Draft from to "My rankings" when there is a working list, then `#draft`) and **Exit
  draft mode** at the right of the Draft bar (`#draftexit` in `renderDraftTools` → `#rankings`); the Draft page's own row (the drafted count, Draft
  from, Undo, Show drafted) shows on a desktop again — the eighth minimal pass's `body.filtbar` rule had hidden `#toolrow` there with the Leaderboard's.
  The how-to prose says so; the Draft board's `document.title` is "Draft mode".

---

* **The Rankings tier board (Sean, 16 Oct 2026: "how would yu recommend the tiering system so that it like doesnt look odd on the tables",
  then, after two mock-up pages, "How about this, let's instead make it so no stats get shown all it is is the player name and their position
  eligibility. Can we make it so I can tier it and see it all on one page", "Yeah do A")**: Rankings and Draft mode are a **board**, not a stat
  table — `boardOn()` / `renderBoard` in `app.js` (right after `brOn`, which is the Leaderboard / Recent alone again), `body.boardon`, the CSS
  block "The Rankings tier board" at the end of `styles.css`. One column per tier across the page (`li.tier` in `ol#rows.boardlist`, a flex row;
  each as tall as its tier, at most 360px wide), a blue head with the T1 / T2 badge, the tier's name and its count, and rows of rank · name ·
  eligibility (`posLabel`) only; **Not tiered** is a full-width block under the columns whose rows flow in four columns, the first 48 shown and a
  "Show all N ▾" foot (`state.poolAll`, per visit); with no tiers it is one block named for the tab ("All hitters"). A phone stacks the tiers and
  lists the pool in one column. The count beside Filters reads "5 tiers · 42 tiered · 662 hitters" (`renderPager`), the title stays ("Hitting
  Rankings · your order"), the column names (`#colwrap`) hide, there are no pages. **Edit rankings**: every row gets a drag handle and a tick (the
  rank box, ▲▼ and tier box of the table are gone — Move… / Untier / + Add tier / + Tier below work off the ticks as before), each tier's head
  gets ✎ (rename in place) and × (remove), a dashed **+ Add tier** column ends the row (a click adds an empty tier; dropping a name on it makes a
  new tier holding him — `data-tier="new"` in the drop handler), and the drop targets are the list's: a row's top / bottom half, a tier's column
  (joins at its top), the pool (untiers). `dropTarget` reads `#rows li.brow, #rows li.tier`; `toggleSel` / `selBottom` read `#rows li[data-key]`.
  **Draft mode**: a Draft button a row, the drafted struck through where they stand so the board keeps its shape (`visiblePlayers` never hides
  them on the board; the Show drafted box is hidden), Undo / Draft from / Reset board as before. Gone with the table on these two pages: the stat
  columns and column sets, sorting by a stat (a sort left on from before still orders the rows — the "By xwOBA ×" button clears it), the
  Tiers / List switch (`renderViewSeg` off), the pages and the tool summary's "N stats". The Leaderboard keeps every column. **The round before
  it**: three dresses for tier rows inside the table (a plain row under a red rule, a Tier column, the blue band as a grid row) were built
  behind `draft2027.tierStyle`, shot on both layouts (the "Tier Row Mock-ups" page) and **dropped unshipped** when Sean asked for the board
  instead; only their phone toolbar fix stayed — the phone's Rankings bar wraps now (the Tiers / List switch had clipped to "Tiers | Li" and
  Edit rankings / Draft mode wrapped in a 97px column). The board was mocked first too ("Tier Board Mock-ups": A board columns, B cheat sheet,
  C blocks; scratch `board/gen.js`); he picked A. `fitNameCol` reads a player's cell, not a tier row's.

* **Draft mode drafts on a tap; the phone's two-column board, built and put back the same evening (Sean, 16 Oct 2026, from his phone's
  Rankings on the C tab: "This is what it looks like on mobile which is not what it looks like on desktop"; an hour later, of the two-column
  version: "how it looked before was fine you can put it back to that, I'm just confused why it looks like this")**: the first message was
  read as the phone's single-column pool against the desktop's four, so PR #671 drew the phone's board as the desktop's scaled down (two tiers
  across, the pool in two columns, 25px rows); he meant something else — most likely the **order** (Rankings sorts everyone with a 2026 PA by
  xwOBA with no minimum, so Rowdy Tellez's 11 PA and Nick Solak's 10 lead the 1B tab at .458 / .2xx talent while Freeman sits 34th and Vlad
  40th; the old table's PA column had explained it, the board shows only the name and positions) or his desktop's own order and tiers not
  following him (per-device localStorage without Appearance ▸ Sync across devices) — so PR #672 put the phone's stacked single-column board back
  as it was (the question of what differs on his desktop is still open; the fix on offer for the order is sorting the board by xwOBA proj.,
  the regressed number, by default). **Kept from PR #671**: **Draft mode has no Draft button anywhere** (`ol.draft`): the mock Sean picked
  drafted on a tap, and a button a row had cut names in the tier columns on a 1300px desktop ("Yordan Alvarez" in a 232px column) — a tap on
  a name drafts him, a tap on a drafted name returns him to the board, the count line says so ("… · tap to draft, tap again to undo"); his
  page is a search away while drafting. On a desktop, Edit rankings holds a tier column to 230px and the Add tier box to 110px
  (`#rows.boardlist.edit`), so with five tiers at 1300 wide the handle and tick don't cut the names (the Add tier box wraps under the board
  when there's no room for it); a phone's edit rows draw no handle (a touch can't drag; the ticks and Move… / Untier do it there). The row
  hover tint is `@media (hover: hover)` only — a tapped row on an iPhone had kept it (Mickey Gasper's pale-blue row in his screenshot).

* **Windows Classic, a look you pick (Sean, 17 Oct 2026: Jon Anderson's "make the whole website look like it was built in 1997" post, then an XP Bliss
  screenshot, then Windows Classic on Bliss — "Can you do that"; tidied 18 Oct 2026: "Some of the stuff on the windows version looks off and not
  like clean or doesn't fit properly can you fix that and optimize it")**: Settings ▸ Appearance ▸ **Look**: Today / Windows Classic, per device —
  `window.DRAFT_SKIN` in `themes.js` (localStorage `draft2027.skin`, class **`w2k`** on `<html>` before first paint; Site default / "Follow the site
  default" clear it with the rest). One block, "Windows Classic", at the end of `styles.css` (scratch `w2k/block.css` is the readable source: `@W`
  stands for the prefix `:root.w2k` + 129 roots + `body:not(#q1)…:not(#q5)`, which beats the site's deepest passes; the Python that expands it is in
  the scratch folder too). **Bliss** fixed behind every page (`icons/bliss.jpg`, Sean's screenshot with the taskbar, Recycle Bin and pointer taken
  out; the publisher copies `icons/` whole); the header the grey `#d4d0c8` taskbar (Home with a red ⊞, every page a raised button, the current one
  pressed in); Tahoma; **every page one window** — `main.wrap` is the grey body with an outset bevel, its `::before` the navy → `#a6caf0` title bar
  naming the page (per `body[data-mode]`: Leaderboard, Pitching+, Fixing the flaw, Rankings, Draft mode, Fantasy, Mock draft, Settings) and its
  `::after` the `_ □ ✕` box; home is the desktop (the date line a white desktop-icon label, each section its own window with `.hsech` as the title
  bar and `.hsecb` the grey body); the player page and the popup wear the band as their title bar over a grey body (the `.pbelow2` section and the
  tab boxes are grey too, the headings black, the percentile bars' type black on the grey). **Tables** are white sunken list views (`#bscroll`,
  `.sbscroll`, `.brscroll`, `.fscroll`, `.pbscroll`, `.board-scroll` …) with raised grey column names, the sorted one pressed, every red group rule
  grey (`.ge`, `.f3`, the totals' top rule), the yellow `td.kexp` and gold `td.record` cells kept; `#lbtitle` a plain bold heading inside the
  window; the notes a grey status bar at the window's foot; `#pagertop` / the counts black. **Names are links** (`button.pbname`, `.linkbtn`,
  `.knotebtn`, `.simname`, `#rows .name`: navy, no bevel, underline on hover), not buttons; the dropdowns (`#pop`, `.phwin`, `.ddmenu`, the header
  menus) grey windows with the open tab pressed and menu items navy on hover; inputs white sunken. The scheme's tokens (`--ink`, `--surface`,
  `--muted`, `--band2` …) are re-pinned on body inside the look, so a dark-mode phone draws the same light windows. Heat colours untouched. The
  1997 (starfield, Comic Sans) and XP Luna versions were previews only. Delete the block and `DRAFT_SKIN` to remove it.
  **Found while tidying, fixed in every look (18 Oct 2026)**: (1) 37 selector lists in `styles.css` had been mangled when `[data-mode="mock"]`
  rules were widened to name `claude` / `flaws` — `body[data-mode="mock"],[data-mode="claude"],[data-mode="flaws"] .mkhist { display: none }`
  reads as three selectors, the first a bare `body[data-mode="mock"]`, so on a phone the Mock Draft page's **body was `display: none`** (blank
  since 6 Oct) and every mobile room rule landed on body instead of its element; they're `body:is([data-mode="mock"], …) .mkhist` now. Widen a
  selector with `:is()`, never by inserting a comma. (2) The Fantasy page's floating header copy (`fFloatHead`) is a fixed-layout table whose first
  row has been the four colspan over-header cells since 16 Oct, so its name columns came out equal (57px each on a phone) and sat off the real
  ones; `size()` now gives the copy a `colgroup` of the real names row's widths.
  **All the way old-school (Sean, 18 Oct 2026: "make the entirety of the tables like the font and the table itself be that old school format and
  the percentile bars too, so just completely everything")**: under the look every table (the Leaderboard's grid, his season table, the card
  tabs', the Pitching+ board, Fantasy, home) is `<table border=1>` as Netscape drew it — each cell its own inset bevel on white, the column
  names raised and bold on grey (the sorted one pressed), the group rules a 2px dark line, 11px Tahoma (Verdana on an iPhone) with 20px rows
  (21 on the Leaderboard), the scroller an outset grey frame; a heat cell keeps the ink its fill chose (the colour rule skips cells with an
  inline background), and the totals' labels (`.sblab`, white on the band in the Today look) are black. **The percentile bars are Win95
  progress bars**: `pctSvg`'s `W2K` branch (it reads the `w2k` class on `<html>`) draws a sunken white field, the fill as 6px blocks in the
  percentile's colour and the number on a raised grey tag (`.w2knum`) kept inside the field, no ticks or dashed rules; the Mix tab's HTML
  tracks (`.svtrack`) get the same through CSS (a `mask-image` cuts the fill into blocks, the `.bub` becomes the tag). Savant's drawing is
  untouched when the class is off (25 bubbles, 75 ticks on Judge's page, checked).
  **MS Sans Serif, calmer bars, grey totals (Sean, 18 Oct 2026, from Acuña's season table, the bars and a Chicago95 Appearance dialog: "make
  the bottom two rows of the table like the grey color", "anything you can do to make the percentile bars easier on the eye", "make the default
  font when in windows mode MSSans Serif and make it look like that. Keep it at the Barlow current one when it is in today mode")**: (1) the
  look's type is **`--w2kfont`** = `"MS Sans Serif", "Microsoft Sans Serif", Helvetica, Arial, sans-serif` — the bitmap face where a machine has
  it, else Helvetica / Arial, which is how his screenshot rendered it — at **11px everywhere** (8pt, 1997's one size: menus, buttons, labels,
  notes, cells; bold carries the hierarchy, title bars 11px bold) but the player's name (18px / 16px on a phone), the × glyphs (16px), the draft
  clock (20px) and the window-internal headings (`#lbtitle h2`, `.sbtitle`, `.pcthd`, `.rollname`, `.ahead`, `.sgh`, `.mkh`, 12px bold); a
  phone's inputs and selects stay 16px (under that an iPhone zooms into a focused box). Tahoma is gone from the block; the Today look's fonts
  are untouched (nothing in the block applies without the class). (2) **The bars** are Savant's drawing in a sunken white field: one smooth fill
  in the percentile's colour and the bubble squared — an 18px flat square in the darker shade (`s.bub`) at the fill's end with white digits
  (`.w2knum`, 8.5px for a 100), the name bold and the value plain (the value text carries **`svvl`** now, harmless to the Today look); the Mix
  tab's HTML tracks the same (`.svtrack .bub` an 18px square, the `mask-image` blocks gone). The first cut's block fill and raised tag were the
  busy part. (3) **The totals rows** (N Yrs / 162 Game Avg / All pitches, the Leaderboard's Qualified avg) are the window's grey `#d4d0c8`,
  bold — they had drawn white because the cells' white rule mixed `#rows` and `table td` in one `:is()`, which lends every mixed rule an id's
  weight; the `#rows` side and the `table` side are separate rules now and the totals / gap / current-season rules carry `:is(#rows, table)` so
  they outrank the cells. Also: home's windows sit straight on Bliss again (the warm pass's white page card had sat under them —
  `[data-mode="home"] main.wrap` is transparent), and the bubble-digit rule carries `:is(#xboard, #modal, body)` because the band's
  `#xboard .svpct text { fill: #000 }` rule outranked a class-only white. Source: scratch `w2k/block.css`, expanded by `w2k/expand.py` (`@W` =
  the desktop prefix, `@M` = the same with `[data-view="mobile"]` on the root).
  **More Windows (Sean, 18 Oct 2026: "look into how to make the windows classic model more windows classic and just better and more classic
  and more windows etc")**: `app.js` builds the chrome once, whatever the look, after the phone's menu toggle — `w2kIcon()` draws the 32 × 32
  pixel-style icons (window, list, baseball, wrench, trophy, folder, gear, bin, magnifier, power, the four-colour flag) as inline SVG — and the
  block shows it under `.w2k` (one unprefixed rule hides `.w2kstart / .w2kmenu / .w2ktray / .w2kdlg / .w2kdlgbg / .w2kicons` without the class).
  **The taskbar**: a **Start** button (the flag, bold, pressed while open) first in `header.top`; the page buttons carry a little window icon
  (`.modes > a::before`); the search is the **Address** bar on a desktop (`.gsearch::before`); a sunken **tray with the clock** (`.w2ktray`,
  `toLocaleTimeString` every 20 s) at the right, desktop only; the phone's ☰ Menu is hidden since Start lists the pages. **The Start menu**
  (`.w2kmenu`, absolute under the header): the vertical "Sean's Site" banner, Home · Leaderboard · Pitching+ · Fixing the flaw, a grey
  "Fantasy" group with Rankings · Fantasy leaderboard · Mock draft · Scoring settings, etched separators, Find a player… (focuses the search),
  Settings, **Shut Down…** — the classic dialog (`.w2kdlg` over a transparent `.w2kdlgbg`: "What do you want the computer to do?", Switch to
  the Today look / Stay in Windows Classic, OK / Cancel; OK on the first calls `DRAFT_SKIN.set("today")` and re-renders, the way out without
  finding Settings). Menu items are `button.w2kmi` (excluded from the raised-button rule); a click elsewhere, Escape or a page change closes the
  menu. **Window chrome**: the title bar carries a 16 × 14 window icon and reads "Leaderboard - Sean's Site" (and so on per page), its
  `_ □ ✕` are three real bevelled buttons (one 50 × 14 SVG in `main.wrap::after` — minimize and maximize adjacent, close set apart, as Win95
  drew them), and the window goes **inactive** (grey gradient, `#c0c0c0` title) while a player's popup covers it (`@W.xpopon`); home's section
  windows wear the same icon and buttons; the status bar (`#notes`) has the dotted **resize grip** at its corner. **Dialogs**: `#pop` (the
  Leaderboard's Filters) and `.phwin` (the card's Filters window, the Fixing-the-flaw popup titled so) get a navy title bar ("Filters") with the
  × as a 16 × 14 title button; the player popup's × the same. **Group boxes**: `pctSvg`'s Classic branch draws each percentile section as an
  etched frame (a `#808080` rect with a white one offset by 1px) with the section name sitting on the frame's top edge over a grey patch
  (`textWidth` sizes it), instead of the name over a rule. **Selected row**: the season shown in the season table (`tr.cur`) is navy with white
  type, a list view's selection; heat cells keep their fill. **Classic scrollbars** (WebKit / Blink; an iPhone draws its own): 16px, the
  checkerboard track, bevelled thumb and arrow buttons (`::-webkit-scrollbar*` under the prefix and on `:root.w2k`). **Desktop icons** on home
  (`w2kIcons()` prepended in `renderHome`): Leaderboard · Pitching+ · Fixing the flaw · Rankings · Fantasy · Settings · Recycle Bin (opens
  Settings ▸ Appearance — where the look is thrown away), a column down the left on a desktop (`.hub.home` padded 92px for it — an `@D` prefix in the expander, since a
  `:not([data-view])` tacked onto `@W` lands on body, where the attribute never is), wrapping rows across the top on a phone, white labels
  with a shadow, the label navy on hover. The Filters dropdown's tabs (`#pop .ptab`) have 3px / 9px of room round their words. Headless on both layouts with every piece open (menu, dialog,
  Filters, bars, the season table) and the Today look checked untouched (no Start, tray or icons shown; 25 bubbles / 75 ticks / 5 rules on
  Judge's page). Not done, on purpose: a bottom taskbar (every sticky offset on the site hangs off the header's height) and a menu bar in the
  windows (menus that do nothing are a trap; the real ones would be a page's filters, which the Filters button already is).

* **xwOBA carries his parks; a switch for park-neutral (Sean, 18 Oct 2026, from Goodman's and Rumfield's xwOBA tabs: "maybe for the xwoba we do
  include the park factor in the build and include it in the xwoba, and then what we do is we have an option on the leaderboards that allows us to
  switch between park neutral and raw ... on the build up make it the last piece and next to the piece before the park factor goes in make it say
  park-neutral xwoba, and then make xwOBA be the piece after the park factor goes in", "for Hunter Goodman and other say Rockies players I want to
  see their park factor included in their xwOBA since it does impact their production and will next year too")**:
  - **The number**: the site's xwOBA (`m.xwd` / `m.xwoba` / `m.txw`) is the in-his-parks one — talentCore's `rawPk`, every expected piece (K%, BB%,
    xHR/FB, xBABIP, bases per hit) moved by his parks' residual — wherever the season has park numbers. The skills are still measured
    park-neutral, so the build-up's pieces and Fixing the flaw's elite / flaw picks don't move. `talentOf` keeps both (`t.txwN` park-neutral,
    `t.xwpk` in his parks, `t.parkIn`, `t.txw` the one in use) and `V()` adds **`m.xwn`**, a Leaderboard column "Park-neutral xwOBA" beside "xwOBA,
    his parks" (those two always mean one thing; xwOBA itself follows the switch).
  - **The switch**: Leaderboard ▸ Filters ▸ Stats, a row under the column sets — xwOBA: With his parks · Park-neutral (`xwParkSwitch`; per device,
    `draft2027.xwpark`, `XWN` / `setXwPark` beside `wrcOn`). `viewKey` carries `:xn`, so every value, pool, percentile and sort follows, and so do
    the cards, the season table, the Summary, home, Fixing the flaw (its cache key) and the projection. The Leaderboard's title reads "by
    park-neutral xwOBA" while it's on.
  - **The build-up** (`xwBuildUp`): Extra bases lands on the park-neutral number, marked light blue "Park-neutral xwOBA" (`kneut`); then a **Park
    factor** row (His = his top park and its share of his PA, ± = what his parks add) lands on the gold "xwOBA". Under the park-neutral switch the
    gold sits on Extra bases ("xwOBA") and the park row's number reads "xwOBA with his parks" in light blue. A season without park numbers (the
    minors) ends at Extra bases, gold. On a phone the longer word hangs past the frame and the tab's box scrolls to it, as the other marks do.
  - **Expected vs actual** works in the same place as the xwOBA: with his parks, the expected pieces carry his parks and the actual ones are as they
    happened (raw K%, BB%, HR/FB, BABIP, bases per hit, heat among the qualifiers' raw rates), the wOBA row is his raw wOBA against his xwOBA, and
    there's no park row (the park sits on both sides; each piece's Diff is the same as at a neutral park). Under the switch it's the neutral table
    with the In his parks row, as before.
  - **Season table and projection**: `hist/career-bb.js` carries **`txwpk`** (appended to `SBX_KEYS`; `talent_of(..., park=True)` in
    `tools/build_career.py`; the file regenerated — every older value unchanged). `sbxOf` hands it out as `txw` unless the switch is on (keeping
    `txwn`); `sbxPool(…, "txw")` and the season leaders' cache key follow; `projFill` takes his last two seasons with their parks when this one has
    them.
  - **Tested** (scratch `parkxw/test.py` on the audit table, every 100+ PA hitter 2015-25 against next season's wOBA): the same season r .846 with
    parks against .835 (300+ PA); next season a wash overall (.550 / .546 at 300+ PA, .482 / .483 at 100+), a little better for hitters who stayed
    with their club (.576 / .568) and a little worse for those who moved (.412 / .424). The projection's miss for Rockies who stayed fell from 37 to
    31 wOBA points (the neutral one ran 23 points under them).
  - **2026**: Goodman .335 → .354 (xwOBA proj. .321 → .336), Rumfield .316 → .334; Yordan .435 either way.

* **Windows Classic is gone (Sean, 18 Oct 2026, from his player page: "the grey background and everything being that gray is making everything
  very busy and hard to distinguish", then, while design options for it were being drawn up, "We can eliminate the windows look I don't need
  it")**: the whole look is out of the site, so the entries above about it ("Windows Classic, a look you pick", "All the way old-school", "MS Sans
  Serif, calmer bars, grey totals", "More Windows") are history.
  - **`styles.css`**: the "Windows Classic" block that ran to the end of the file is deleted.
  - **`app.js`**: the Start button, Start menu, tray clock, Shut Down dialog, desktop icons (`w2kIcon`, `W2K_PAGES`, `w2kIcons`, the chrome
    builder), the Appearance ▸ Look row and `pctSvg`'s W2K branch (the group boxes, sunken fields and square bubbles) are deleted; `pctSvg` is
    its Today drawing only.
  - **`themes.js`**: `DRAFT_SKIN` is deleted, and a device that had picked the look drops its saved `draft2027.skin` on its next load, so
    every device draws the Today look.
  - **`icons/bliss.jpg`** is deleted.
  - Kept, since they fixed every look: the 37 selector lists rewritten with `:is()` and the Fantasy page's floating-header `colgroup`.
  - Don't bring the look back unasked.

* **The page bar's arrows hold still (Sean, 18 Oct 2026, from the Leaderboard's bar on his phone: "Make it so the two arrows are stable and
  never change positions. Make it so there is the arrow then page 1 then dots then the current page, then dots then the last page then the
  other arrow")**: `renderPager` draws ‹, then five fixed slots, then › (`.pnav.pslots`). It's used by the Leaderboard / Recent bar under the
  table and by Fantasy.
  - **The slots**:
    - In the middle of the list: ‹ 1 … c … N ›.
    - Near the ends, the neighbours fill the slots: ‹ 1 2 3 … N › on page 1 or 2, and ‹ 1 … N−2 N−1 N › on the last two pages.
    - Five pages or fewer: all of them, centred in the five slots, with empty `.pslot` cells either side.
  - **Equal cells**: the seven cells are one CSS grid row (`grid-auto-columns: 1fr`), each as wide as the widest button. The page numbers have no
    side padding, so a two-digit page can't widen its cell (on a desktop "10" had pushed › 6px right). The block is at the end of `styles.css`.
  - **Fantasy's count**: Fantasy's "101–150 of 465" sits in the same row before the arrows. It now holds the width of its widest label, the last
    page's: the shown label and a hidden copy sit in one grid cell (`.pcfix` / `.pcg`; the digits are tabular). Its inner spans inherit the
    count's 600 weight (a site-wide rule had set them to 500).
  - **No hover underline on a phone** (`@media (hover: none)`), so a tapped › doesn't stay underlined after the page turns.
  - **Checked headless**, every page at 25 and 50 a page:
    - Leaderboard: ‹ / › / Per page at x 27 / 231 / 324 on a 390px phone, 151 / 355 / 1093 on a desktop.
    - Fantasy: 24 / 264 on a phone, top and bottom bars; 584 / 824 on a desktop.

* **Game Logs back on a pitcher's card, every outing with its nERA (Sean, 18 Oct 2026: "For pitcher could we come up with a tab that is game logs /
  This tab should show each outing and include IP, pitches, nERA, k, bb, k-bb%, gb%, pu% and heat map the nERA / And on the yesterdays game thing
  on the home page sort it by nERA instead of pitching+")**: `BTABS_P` = Pitching+ · nERA · **Game Logs** (key `games`; a built Spring tab still
  goes before nERA). `renderGameLogs` keeps its Regular season / Postseason switch, which now hugs its two buttons.
  - **The table** (`renderGamesTab`, in B-Ref's dress; the 29 Sep log — Pitching+ by outing, its chart, the tap-a-game pitch breakdown — is gone):
    Date (frozen; a pitcher who both started and relieved gets a small grey SP / RP) · Opp | **nERA** | IP · K · BB · K-BB% | GB% · PU% (nERA first
    among the numbers — Sean, the same evening: "put nERA first, then pitches then everything as is"; the pitch count, after a rule of its own for a
    few minutes, came off: "Actually get rid of pitches in that"), oldest first, the outings shown summed as an "N games" band row (its nERA is the
    season's when nothing is filtered: Skenes 3.17, Manaea 4.27).
  - **Opp** is MLB's own game log for the season (`oppLog`: `people/<id>/stats?stats=gameLog`, fetched in the browser like the bio, the postseason's
    with `gameType=P`); "@" on the road, "…" while it loads.
  - **An outing's nERA** (`dayNERA`) is V()'s formula on that day's sums (`sumOutings`: the day rows per game day, every hand). A dominant outing
    can read below zero (a fifth of 2026's relief outings, 2% of its starts): the line is straight in wOBA allowed, as a tiny sample's season
    nERA already can be.
  - **Its colour** is its place among the season's outings of its kind (`outingPool`: every pitcher's starts, or relief outings, that season — the
    middle start 4.20, the middle relief outing 3.83; a postseason log ranks among its year's regular season). Not among the season's pitchers:
    one outing swings far wider than a season.
  - **Which outings**: the card's dates (a last-N window takes the same days its numbers use), home / away and SP / RP. A batter-hand split
    doesn't cut an outing in two; a note under the table says so.
  - **Home's Last game day** ranks the starts (3+ IP) by that start's nERA, lowest first, in Pitching+'s place: `sumOutings` + `dayNERA` for the
    day, ER from the `:er` rows, Whiff% from the day's sums, filled the same way. A name opens his page on Game Logs. Short starts can lead (26
    Sep: Brent Suter's 3-inning opener at −0.14).
  - Also: `splitLabel(type)` takes the card's player, so a pitcher's card says "vs LHB" whatever the Leaderboard's position (it read "vs LHP"
    while the list was on hitters).

* **Movers is Fixing the flaw (Sean, 18 Oct 2026: "combine movers and fixing the flaw / Make it called movers and sort it by the delta of xwoba
  on the season if the stat or key flaw that 'moved' or improved held for the whole year / ... basically get rid of movers and call fixing the
  flaw 'movers'")**:
  - **The page**: the header's "Fixing the flaw" button is **Movers** (`#movers`; `#flaws` still lands there). The mode keeps its old key,
    `flaws`, so the CSS and `BACK_MODES` are unchanged; the tab title says Movers and Back says "Back to movers". The page's title is Movers;
    its window pill (14-90 days, last 100 / 150 PA, this season vs last), the credibility column and the bars popup are as they were.
  - **Order**: **Biggest Δ xwOBA** — the xwOBA the move adds if it held all year, If it held − Season — is the default and listed first; Most
    credible (Δ × credibility) is the other. `fxSet.mv1` moves a device that kept the old default (Most credible) to Δ once.
  - **Home**: the 7 Oct Movers card (percentile jumps, hitters by xwOBA and pitchers by nERA) and the full-width Fixing the flaw section are
    gone. The grid's third card is **Movers**: the top 8 of `flawRows()` over the last 30 days by Δ — Player · Flaw ("xHR/FB 8.0 → 16.1", the %
    signs dropped so it fits) · xwOBA · If held (filled) · Δ — with "Full list →" to the page. Pitchers have no movers list now.

* **A Jets colour scheme (Sean, 18 Oct 2026: "add a New York jets color theme where it is basically just the white and green and no tertiary
  color. I like how they don't have outlines and it is just the green and white")**: Settings ▸ Appearance ▸ Colour scheme ▸ **Jets**, per device
  like every scheme (Titans stays the site default).
  - **Colours** (`jets` in `themes.js`): Legacy Green `#115740` (the team's own since 2024; the same shade as 2019's Gotham Green) and white. The
    type, buttons, bands and rules are all that green, with pale green-greys for hairlines and the alternate surface. The stripe the other schemes
    draw under a band is the band's own green here, so it vanishes, and the table group rules are green. Dark mode is the same on a near-black green.
  - **The percentile / heat colours stay Savant's red and blue** — they're data, the same in every scheme.
  - **No outlines** (the `:root[data-scheme="jets"]` block at the end of `styles.css`; `:not(#j1)…:not(#j4)` carry four ids' weight over the deepest
    id-anchored passes): no edge on any button, tab, pill, page number, box, window or table frame; the shadows stay, so a box still stands off the page.
  - **Controls without their edges**:
    - The lists' Filters button and the pills are filled green with white type; open, they are a pale green.
    - White buttons on the green bands (the header's pages, Filters / Raw, the card's tabs, the phone's menu) keep green type, in dark mode too.
    - The header's current page and the card's picked tab are the green itself with white type, not a filled box.
    - The picked Regular Season / Playoffs tab is white on the green strip.
    - The Summary on the player's band reads white.
  - **Selectors**: a selector inside `:is()` lends the whole rule its weight, so the block keeps id- and `:not()`-heavy selectors in rules of their own
    (`#xboard .pgfix …` and `.btabs .btab:not(.on)…` had outweighed the current page's white).
  - **Found while checking it**: the Titans scheme's dark mode has the same white-on-white trouble on the header's pages and Filters / Raw (their
    ink token turns near-white there). Not fixed; the Jets block only fixes its own.
* **Jets · Titans blue and Jets · UNC blue (Sean, 18 Oct 2026: "Could you do another two jets ones but one with the titans blue and another with
  the unc blue")**: two more schemes in Settings ▸ Appearance ▸ Colour scheme, right after Jets, per device (Titans stays the site default).
  - **Colours** (`jets-titans` / `jets-unc` in `themes.js`): Titans' own light blue `#4b92db` (the Titans scheme's blue until it became Carolina on
    6 Oct) and the site's Carolina blue `#7bafd4`, each with white and nothing else. The bands, buttons, tab fills, the stripe (so it vanishes) and
    the table group rules are the blue.
  - **The type is a deeper shade of the same blue** (`#1d4f81` / `#204e6f`, as dark as the Jets green: 8.4 / 8.8 : 1 on white), since neither blue
    reads as text on white (3.2 / 2.3 : 1); links and accent type are a mid shade (`#2966a3` / `#336e99`). White type on the blue bands and
    buttons, as on the Titans scheme. Dark mode: a near-black blue page, the same blue bands and buttons, light type.
  - **How the three share the look**: a scheme carries `flat: true` and `apply()` sets `data-flat` on `<html>`; the Jets block at the end of
    `styles.css` keys on `:root[data-flat]` instead of the Jets scheme's name, and its hard-coded Legacy Green is **`--flat-ink`**, each flat
    scheme's type colour (set in its light tokens, so it holds in dark mode for the white buttons, the picked Regular Season tab and an open
    pill). The refactor alone left Jets pixel for pixel as it was: 36 page pairs, phone and desktop, light and dark, the old files routed in
    against the new ones (scratch `flat/regress.js`). A new flat scheme is one `flat: true` entry with a `flat-ink`.
  - **Found and fixed for all three**: the 1px line between the site header and the player's bar (white in light mode, the page's dark in dark
    mode). The block's rule colouring main's top edge had four ids' weight and lost to the block's own frames rule, whose `:is()` carries
    `#bscroll`; it has a fifth now, and the header runs straight into the bar.
* **No white ring round the tables in the flat schemes (Sean, 18 Oct 2026: "On the jets theme a lot of the tables have a white outline and shadows
  get rid of the white outline and just keep the shadow")**: the flat block had made each table frame's 1px edge transparent, and the frame's own
  white ground showed through it as a ring round the coloured header rows (and the Bio box's head). Under `[data-flat]` those frames have no edge
  at all (`border-width: 0` on `#bscroll`, `.board-scroll`, `.sbscroll`, `.brscroll`, `.fscroll`, `.pbscroll`, `.stuffscroll`, `.rawscroll`,
  `.gframe`, `.pbinfo`, `#pop`, `.phwin`, `.ddmenu`, `.ddlist`, `.hcard`), so a table meets its shadow directly; the shadows stay. All three flat
  schemes share it.
* **The season table's years plain, the selected season unshaded (Sean, 18 Oct 2026, Bregman's page on his phone: "the year does not need the
  underline here and I think we can eliminate the highlighting of the row of the selected year")**: the `.sbt .sbyr` underline and the two
  `tr.cur td` tints (`.sbt`, `table.hrfbt`) are deleted from `styles.css`, so the years are plain type and the season shown is a row like any
  other, in every scheme and in every B-Ref table that tinted it (the season table, HR / FB and BABIP by season, the Fantasy tab's By season).
  The In Split row keeps its tint (it isn't a season), and the rows still carry class `cur`. The earlier entries' "the current season tinted"
  is history.
* **The Leaderboard comes back to the exact spot after a player's popup (Sean, 19 Oct 2026, two phone screenshots: rows 27-44 before opening a
  player, rows 33-50 after closing him — "I want it to leave me in the exact same spot")**: a phone draws only the rows near the screen and reserves
  the rest at a placeholder height (`content-visibility: auto` on `body.brlb #rows > li.row`, 11 Oct 2026), and that height was a fixed 23px — the
  Baseball-Reference tables' row. On the Classic tables (Appearance ▸ Tables) a row is 30px, so when the closed popup redrew the list and put the old
  scroll back, the rows above the screen counted 23px each and it landed rows away (Chromium five rows up, his iPhone six down). `renderRowsIn` now
  measures the first drawn row (that one row is kept drawn) and sets `--rowh` on `#rows`; the rule reads `contain-intrinsic-size: auto var(--rowh,
  23px)` and skips the gap and totals rows (9px / 30px). Every regular row is one height in both looks (269 of 269). Checked headless on a 393px
  phone, both table looks, 25 / 50 / 100 / All a page, from 30%, 62% and the bottom of the rows: 24 of 24 open-and-close round trips back to the same
  pixel and the same sideways scroll.

* **The 20 Oct recommendations, first four (Sean, 20 Oct 2026, from a list of seven: "Ok do 1, 2, 3, 4, 5, and 6")**:
  - **The morning timer builds** (§1): cron-job.org's run comes at 08:15 UTC and the gate had called it early every morning, so the site
    waited for GitHub's late schedule or the 4:50 routine. `.github/workflows/daily.yml`'s gate reads `AUTO`: an `auto=1` run counts from
    3:00 New York, a scheduled one from 4:40 as before.
  - **Rankings and Draft mode open in a projection's order**: sorted by raw xwOBA / nERA with no minimum, the boards led with 10-11 PA hitters
    (Rowdy Tellez and Nick Solak on the 1B tab, Freeman 34th) and 3-inning pitchers. With the sort on the headline (`score`) and a board
    showing (`boardOn()`), `visiblePlayers` orders by `boardProj(p)`: a hitter's **xwOBA proj.** (`m.txwp`, the regressed two-season number
    with the age curve; career-bb.js / aaa-tw.js are asked for while it shows — **since 25 Oct 2026 it is his xwOBA itself**, the projection
    being gone), a pitcher's nERA with **80 IP at the league's** added
    (`NREG`; `neraLeague()` = the 20+ IP pitchers' IP-weighted nERA in the view) — fitted on every pitcher-season 2015-25 against his next
    season's nERA with 40+ IP (3,500 pairs: r .40 raw → .46; 80 IP the best of 40-130). The title, the Sort by option and the phone's summary
    say "by xwOBA" (it said "by xwOBA proj." until 25 Oct 2026) / "by nERA, regressed by innings"; a stat picked in Filters, or his own order,
    still wins. The Leaderboard is unchanged.
  - **His rankings protected**: they live in this browser only unless Sync is on (17 Oct 2026). While this device holds a saved list or a
    working order and Sync is off, Rankings shows a line over the board (`renderSyncNudge`, `#syncnudge` before the title): "Your rankings are
    saved only in this browser …", **Turn on Sync across devices** (goes to Settings ▸ Appearance and scrolls to the sync row, `state.goSync`,
    `#syncbox`), **Export** (`exportSets`) and **Not now** (hides it 30 days on this device, `draft2027.syncNudge`). With Sync on but failing
    (an expired key) it says "Sync isn't working (…), so your rankings aren't backed up" with a link to fix it. Draft mode doesn't show it.
  - **Dark mode on every scheme**: Titans' dark ink is near-white, so every white button that writes in `--ink` (the header's pages, Filters /
    Raw, the card's tabs, the Settings tabs, the phone's Menu / Close) read white on white, and the player band's Summary read near-white on
    its light blue (2.1:1). `themes.js` now sets **`--ink-day`** (the light palette's ink, in both modes) and **`--band2-ink`** (`pickInk`: the
    band's own ink if it reads at 4.5:1 on `--accent-2`, else the light ink, white or near-black, whichever reads); the 14 white-button rules
    in `styles.css` write in `var(--ink-day, var(--ink))`, the one ink-filled button fills with it, and the Summary (`.pbsl / .pbsh / .pbsv`, flat
    schemes excepted — they keep white by design) is `--band2-ink`. Warm's band had been near-black type on near-black in both modes, and its
    Appearance swatch named the scheme in its band's colour; both read now (the swatch's word picks white or near-black only when it matches its
    band, `inkOn`). Checked by a contrast sweep of every page, phone and desktop, light and dark (nothing under 2.2:1 left but the
    over-headers the sweep can't read), and by computed colours on twelve pages: light mode is unchanged on Titans, Jets and UNC but for that
    swatch, and on Warm but for the Summary.

* **No build without a new game (Sean, 20 Oct 2026, from a second list of fourteen, in another chat: "ok do 1,2,3,4,5,6, 7, 8,9" — item 2,
  stop the no-op republishes)**: through the postseason the morning run rebuilt the regular season, the four minor-league levels and every
  file on top of them each day, twice on most days (20 Oct: 09:14 and 10:06 UTC, then 14:03 and 14:43), with no new game in any of them.
  Every publish reloads his phone and re-downloads days.js (~9 MB), and the rebuilds weren't byte-identical (3,256 of 132,869 day rows
  moved between two of them, the Stuff+ / Pitching+ sums). Three causes: the gate called a day done only when `data.js` was through
  yesterday, which it never is after the regular season; the 4:50 routine ("Site daily update kick") started a plain manual run, which
  builds everything; and a plain run's mlb step rebuilds the regular season whatever is new.
  - **`tools/whats_new.py`** (standard library, so the gate runs it before Python is set up) reads the last game day each file holds —
    `data.js` for the regular season, `hist/mlb-<y>-post.js` (Sep–Nov), `hist/mlb-<y>-spring.js` (Feb–Mar), `hist/<aaa|aa|ap|a>-<y>.js` —
    and asks MLB's schedule for a game of that kind final after it, through yesterday. MLB's API not answering counts as everything new.
  - **The gate** (scheduled runs and `auto=1`) stands down when nothing is new, or when any of those files was built after 13:00 UTC today
    (the old backstop, now over every file's `built`), and prints what it found ("nothing new through 2026-10-19").
  - **`cloud_daily.py --steps auto`**, what those runs now call: the regular season only with new MLB games (then fantasy, the index and
    career), the postseason and spring with their own games (+ the index), each minor-league level with its own (+ the index and career),
    at most two publishes (MLB early, the rest after). An October game day builds the postseason file and the index alone; data.js and
    days.js stay as they were. A manual run without `auto` (Actions → Daily update → Run workflow) builds every step as before; `post` and
    `spring` are step names of their own now, and a manual `--steps mlb` in October publishes the postseason file it builds (it used to
    sit unpublished until the minors step's publish).
  - **A plain manual run is auto too**: the routine's prompt can only be changed from the chat it posts into, and it dispatches with no
    inputs, so the workflow's `steps` input defaults to **`auto`** now — a run started with no inputs (the routine's, or the Run workflow
    button left as it is) asks `whats_new.py` first, at any hour, with no 13:00 backstop. **To rebuild whatever is new, name the steps**
    (`steps: mlb,minors`, `mlb`, `post` …) or pass a rescore. A green run that stood down counts as done for the routine (its prompt
    already says an off day's "through" won't move).

* **Four phone tidy-ups from the 20 Oct mockups (Sean, 20 Oct 2026, after mock-ups of each: "ok do 10, do 11 with one drop down, and do 12 and do
  13")**:
  - **The Bio box says only what the bar doesn't** (both layouts): the full name, Born, Draft, School, Debut and Nickname (`bioBox`); the
    Positions, Bats • Throws, height / weight and Team lines are gone (the sticky bar's bio line carries them). A phone's table switch moves up ~92px.
  - **The season table's switch is one dropdown on a phone**: "Standard ▾" in the Leaderboard's Filters-button dress (white, the rail edge, square,
    the lift; `.sbviewsdd` / `.sbviewdd`, `ddList` over `SB_VIEWS`) instead of the five buttons in a three-row block. A desktop keeps the row.
    **Undone 25 Oct 2026**: a phone draws the row too and scrolls it sideways (the entry at the end of this section).
  - **The Pitching+ board on a phone**: one **Filters** button (the count, "1992 pitches · 2026", beside it; "Filters (2)" when two are set) opens a
    panel under it (`.pop.pbfpanel`, `pbOpen`: open across redraws so several can be set, shut by ×, a tap elsewhere or a page change) with the six
    pills — Pitch, Throws, Role, Minimum, Colour, Games — each with its label; and **Pitching+ sits right after Pitcher** with a red rule after it
    (`ORD` reorders the header, every row and the League row; the groups read "", "", Pitch, Shape, "Grades vs type" …). A desktop is unchanged.
  - **Fantasy on a phone**: the top keeps only the control row (Leaderboard ▾ · Season / Recent · Filters ▾); the page numbers and Per page are the
    Leaderboard's grey 44px bar as the table's last row (`.fphbot` inside `.fscroll`, sticky at the frame's left as the table slides sideways; the
    pager under the table is gone); a page turn scrolls back to the table's top. `pageNav(pg, go)` is the page-number row both bars draw (factored
    out of `renderPager`, same five slots). **The Pts total prints whole** on both layouts (542, not 542.0; a preset with halves keeps its tenth);
    xPts and the rates keep their decimals.

* **Home without the day file; pitchers on Movers (Sean, 20 Oct 2026, items 1 and 9 of the fourteen: "home without days.js", "pitchers in Movers:
  velocity and Pitching+ risers over the last 30 days")**:
  - **`hist/home.js`** (`window.DRAFT_HOME`, ~2 KB): home's three day-file lists — the last game day, Trending, Movers — as data, computed by the
    site's own code: `homeLive()` in `app.js` (the code the sections ran inline before, moved out unchanged, memoised per build / park switch /
    Regress / dataset) and the hook `window.__homeData()` (loads the day rows, returns `homeLive()`). **`tools/build_home.cjs`** opens the
    freshly built site headless (`tools/headless.cjs`: a static server on the repo root and playwright — `playwright-core` from npm on the runner
    driving its Chrome, `PW_CHANNEL=chrome`, `NODE_PATH`; the preinstalled playwright in a Claude session), calls the hook and writes the file;
    `cloud_daily.py` runs it after `build_similar.py` (`node()`, non-fatal), and the three workflows install `playwright-core@1.56.1` first.
  - **`homeLists()`** is what home reads: the day rows when they're in (a window or split elsewhere loaded them), else the file when it's from the
    same build as `data.js` (`built`), version `HOME_V` and the defaults (no park-neutral switch, no Regress small samples) — else nothing yet,
    and home asks for the day rows on idle as before. home.js is in `ensureScript`'s value-free list. Checked headless: a fresh home fills in
    ~2 s on a 4×-throttled phone with **no** day-file request (12 s and ~10 MB before), and the file's tables are text-identical to the live
    ones on both layouts.
  - **Pitchers on Movers** (`pitchMovers(winId)`): his primary fastball velocity and Pitching+ over the window against his season before it (the
    day rows' `fbv` / Pitching+ sums through `V()`), ranked by the Pitching+ gain; 120 pitches in a 30-day window (scaled 60-250 with its
    length) and 300 before it; a PA window reads 30 days for pitchers; This season vs last compares his full seasons (300+ pitches each). The
    Movers page has a **Pitchers** table under the hitters' (Rk · Pitcher · Tm · Role | FB velo Before · Window · Δ | Pitching+ Before · Window
    (heat) · Δ | Pitches; a phone: Pitcher · FB velo "95.1 → 96.4" · Pitching+ · Δ); a name opens his Pitching+ tab. Home's Movers card is four
    hitters and four pitchers ("Pitchers · Pitching+ up": FB velo, Before, Now, Δ). 27 Sep 2026, last 30 days: Whitlock 120 → 145, Medina
    108 → 129, Wrobleski 92 → 113 (+1.5 mph); 2026 vs 2025: Sasaki 85 → 111 (+1.8 mph), Andrew Alvarez 78 → 102.

* **The page check (Sean, 20 Oct 2026, item 4 of the fourteen: "an automatic page check, phone and desktop, that blocks anything that errors")**:
  **`tools/check_site.cjs`** opens the site in this folder headless (`tools/headless.cjs`) at 390×844 (touch) and 1300×900 and walks it: home
  (until its lists fill), the Leaderboard (hitters, a second page, pitchers, a last-100-PA window from home's Trending link, 2025), a player popup
  off the list, Rankings, Draft mode, the Pitching+ board, Movers (and a flaw popup), Fantasy, the Mock draft, every Settings tab, Judge's and
  Skenes's pages (every card tab; the season table's five views — the phone through its dropdown), and a minors-only hitter's card — 32 steps,
  ~90 s. A step **fails** on a script error (uncaught, or an unhandled rejection), on a 4xx / 5xx from the site's own address (`/api/status`
  excepted — serve.py's), or when its page doesn't draw what it should (a row count, a table); it gives up at once after a script error.
  Pictures and fonts from elsewhere are left out; MLB's API calls go through (each has its `.catch`). `--quick` is 14 steps (home, the
  Leaderboard, pitchers, the board, Fantasy, both player pages). Exit 0 passed, 1 a page broke, 2 the check couldn't run.
  - **`.github/workflows/check.yml`**: on every pull request (and by hand) — red when a page breaks.
  - **`cloud_daily.py`'s publish** runs `--quick` on the tree it's about to push (after the restamp, once a publish): a failure stops the
    publish and the run (main keeps what it has); a check that couldn't run (no Node or browser) publishes and says so.
  - Checked by breaking the board on purpose: both steps fail in 0.3 s, exit 1.
  - Found alongside: the live page asked `/api/status` (serve.py's updater) on every load and got a 404; `updater()` skips it on `*.github.io`.
    Home asks for `hist/home.js` only when the build map lists it (a site without the file goes straight to the day rows).

* **Injured-list badges (Sean, 20 Oct 2026, item 8 of the fourteen: "injured list badges on rows and cards, from MLB's data")**:
  **`tools/build_injuries.py`** (standard library) reads every club's 40-man roster from the Stats API — the status code (D7 / D10 / D15 /
  D60) and the injury as the roster's note — and the season's transactions for the day he went on the list (the latest "placed … on the
  N-day injured list", or the date it was made retroactive to), and writes **`hist/injuries.js`** (`window.DRAFT_IL = {asOf, season, p: {id:
  [code, injury, since]}}`, ~10 KB; 20 Oct 2026: 171 players, every one D60 — the 10- and 15-day lists empty into it when the season ends).
  `cloud_daily.py` runs it with the MLB build, else with whatever the run builds (non-fatal). In `app.js` (`ilOf`, `ilBadge`, `ilTip`,
  `IL_WORD`, beside `bio()`): the file loads with the page when the build map lists it (value-free in `ensureScript`) and counts only while
  `asOf` is within ten days, so the badges don't outlive the season once the builds stop for the winter. A red **IL60** (IL10, IL15, IL7)
  after the name — the injury and the day in its tooltip — on the Leaderboard / Recent (the name ellipsises before it: `.name.hasil` /
  `.nmtx`), the Rankings / Draft board and Fantasy (this season's lines only); on his page the bio line carries **60-day IL** in the same red
  whatever season the page is on (it's today's status). Brent Rooker: "On the 60-day IL since Jun 9 · Bone bruise in left knee".

* **Auction Draft mode (Sean, 20 Oct 2026, item 7 of the fourteen: "auction support in Draft mode — price and team per pick, every team's money
  left and max bid, inflation-adjusted values")**: Draft mode's bar has a **Snake | Auction** switch (`#draftkind`; `auc.on`, the room in
  `draft2027.auction` — teams, budget, team names, which one is his — in `SYNC_KEYS`). With Auction on:
  - **Every row shows his value** (`.aucv`): the Mock draft's $ for his ADP rank (`mkDollars` on this room's teams and budget, Sean's league's
    price curve) moved by the room's **inflation** — the money left above $1 an open spot against what the best players left are worth
    (`aucValues`, held to ×0.5-2). A sold player's row shows his price and buyer instead ("$50 · Team 3").
  - **A tap opens the sale sheet** at the foot of the screen (`#aucsheet`, `aucSheetSync`): who bought him (the last buyer picked, else his own
    team) and for how much (his value to start), what that team has left, its open spots and max bid, in red when the price is over it; Sold
    (or Enter) records it, × or Escape closes it. The pick rides in the drafted list with `price` / `team`, so Sync carries it and Undo takes it
    back; a tap on a sold name returns him to the board, as in a snake draft.
  - **The Teams table over the board** (`aucTeamsBlock`, `li.auchd`): the room's settings (Teams 4-20, Budget $, You), the spots a team, the money
    left in the room and the inflation, then the teams across and the money down — Max bid (money left less $1 for each other open spot) · Left ·
    Open · Players · Spent — his own column tinted, a team's name renamed by a tap; a phone slides it sideways under the frozen labels (~210px tall
    on a desktop for 14 teams, where the first cut's 14 rows down had pushed the board off the screen).
  - Snake works as before (a tap drafts, nothing priced). Checked headless on both layouts: 14 × $200 reads 25 spots, $2800, ×0.99; Yordan $58,
    Ohtani $97; selling Yordan to Team 3 for $50 leaves it $150 / 24 open / $127 max bid and the row "$50 · Team 3"; Undo puts it all back.

* **The site under 1 GB (Sean, 20 Oct 2026, item 3 of the fourteen: "the site under GitHub Pages' 1 GB limit")**: the published site was
  1.27 GB, ~920 MB of it the day and arsenal files of finished seasons (`hist/days-2015…2025.js`, `hist/ars-…`, the minors', postseasons' and
  springs'), which only the site reads and only a rescore rewrites. They're stored gzipped now — **`hist/<name>.js.gz`**, 58 files, 915 MB →
  228 MB — and the site is 562 MB.
  - **`tools/pack_hist.py`** packs every plain day / arsenal file of a season before data.js's (`finished(name, season)`: `days-` / `ars-`, an
    optional level, the year, an optional `-post` / `-spring`) with gzip level 6 and mtime 0 (the same content always gives the same bytes), and
    removes the plain copy. **`cloud_daily.restamp()` runs it first**, so every publish and every merge (the stamps are recomputed by restamp)
    packs whatever a run or a patch wrote plain, and the build map lists `.js.gz` files. The Mac's `publish.py` packs into its deploy folder the
    same way (it's in `sync_tools`' FILES; without it the files would go up plain and still load).
  - **The current season's files stay plain** (`days.js`, `hist/ars-2026.js`, the minors' 2026, this October's and spring's): they're rebuilt
    every morning in season, and git keeps a day's change to a plain file as a small delta where a gzipped one is a whole new blob. When data.js's
    season moves on, the first publish packs the old one.
  - **In `app.js`**, `ensureScript` asks the build map (`isGz`): a gzipped file is fetched, unzipped by the browser (`DecompressionStream`,
    iOS / Safari 16.4 and up) and run as a script from a blob (`gunzipUrl`), so the onload, the cache rules and the retries are as before; a
    response that comes back already unzipped runs as it is; with no map (the Mac's local server) it tries the `.gz` and then the plain file.
    The frozen `/xyz/` copy's loader falls back to the `.gz` when a plain day file 404s.
  - **To change a packed file** (a patch script): read it with `gzip.open` (Python) or `zlib.gunzipSync` (Node), write the plain `.js`, and the
    next restamp packs it — a plain file beside a `.gz` is taken as the newer one.
  - **Checks**: the page check has a step that opens a 2025 starter's Game Logs (`hist/days-2025.js.gz`); headless, the vs LHB view of his
    Pitching+ tab reads `hist/ars-2025.js.gz`; all 34 steps pass. The repository itself (history included) is ~1.9 GB — GitHub's 1 GB for a
    Pages repo is a recommendation; the published site is what's capped.

* **The IL badge beside his name (Sean, 21 Oct 2026, Nick Kurtz's popup on his phone: "Can you put the IL thing next to their name instead of where
  it is")**: on his page and in the popup the red **60-day IL** sits right after his name in the sticky bar (`pageHead`: the name and the badge share
  a `.pgbnrow`, the badge `.pgbil`, the injury and the day in its tooltip as before), no longer as the bio line's last item (`bioStrip`). The badge
  flows after the name's last word with no break before it, so a phone's two-line name carries it on the second line ("Carson / Whisenhunt 60-day
  IL"); only when the last word and the badge can't fit the column does `bleedBar` let it take a line of its own (`.ilwrap`, re-measured when a
  font finishes loading). The row takes the name's own font, so the bar is the height it was (desktop 84px either way; a phone's Kurtz bar is 7px
  shorter now the bio doesn't wrap). **The badge's red is fixed** (`#c8102e`) on the rows (`.ilb`) and the bar: it had borrowed `--stripe-line`,
  which is transparent on Warm / UNC (an invisible badge on the Leaderboard's white rows) and the band's own colour on the flat schemes.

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

* **A Similar name in the Leaderboard's popup stays in the popup (Sean, 21 Oct 2026, from a phone recording of Devers's popup under "last 100 PA":
  "when I select a similar player card this is what happens ... Make sure this doesn't happen at all", and "when I select a similar player it no
  longer gives me the x at the top right to be able to go back to the leaderboard easily")**: two bugs, one cause. `similarRow`'s handlers didn't
  know about the popup (`xPop`).
  - **Under a date window or split** the Similar row is the same-season match, and a tap set `state.expanded`. `renderModal` then drew the old
    `#modal` card at z-index 50, under the popup's 71, so it was out of sight. Each tap only redrew the popup (the headshot flickered), and the
    card showed up only once the popup was closed. Headless: Devers last 100 PA → Carter Jensen, the card under the popup for as long as it stayed open.
  - **With no window** the row is the cross-season match, and a tap went to `#player/<id>`. The hash change dropped the popup, leaving the full
    page with no × and no Back.
  - **The fix**: both handlers call **`simPop(id, type, ds)`** (beside `closeXPop`) when the popup is up. It sets `state.x`, clears
    `state.expanded` / `state.cardDs`, sets `xPopNew` (the popup starts at its top) and renders. The similar player's page takes the popup's
    place, and the × closes back to the Leaderboard as it was left (`xPopList` is untouched).
  - **What the similar player opens in**:
    - The same-season match keeps the card's window and split (the ones he was matched in) and the card's season and level. The key is
      captured when the row is drawn (`dk`); `DS` at tap time is the page's own, and that was a quiet bug on the full page for a past
      season's card.
    - The cross-season match opens that season's full season, as before.
  - **Guard**: `renderNow` clears `state.expanded` whenever the popup is up, so no old-style card is ever drawn under it again.
  - **Unchanged**: the full page and the `#modal` cards (the Mock Draft room, the Pitching+ board's spring cards) keep their own paths.
  - **Speed**: headless, a tap draws the next player in 60-130 ms on a phone (up to ~260 ms on a desktop when a past season's file loads).
  - **The page check** (`tools/check_site.cjs`, `simTap`) taps the first Similar name in the popup on both layouts: under "last 100 PA" in that
    step, and on the full season in "a player popup". It requires the popup to show him with the × and `#modal` hidden. Against the old
    `app.js` all four steps fail (timed out after 90 s); with the fix, all 34 pass.

* **Ball-by-ball vs skills on the same season (Sean, 23 Oct 2026: "Are the xwoba and xBABIP models that do a ball by ball measure instead of the
  pure skills measure more accurate for same season predictions?")**: a research answer, nothing on the site changed. Scratch `samess/`: the site's
  own `V()` run headless on every hitter-season 2015-26, each season split at its middle game day, every column centred on its season before r.
  - **The same full season** (300+ PA, 3,036 hitter-seasons): the batted-ball model's xwOBA (`m.dxw`) tracks his wOBA at r .890, the site's xwOBA
    at .835 (a typical miss of 12.6 against 15.1 points). The model's xBABIP (`m.xbabipm`) tracks his BABIP at .800, the drivers' at .652 (16.1
    against 20.2 points). The model is ahead in all 11 seasons on both. Giving the skills build his whole K% / BB% only takes it to .847, so the
    edge is the pricing of each ball's exact speed, angle and direction.
  - **First half to second half** (both halves 150+ PA, 2,411): second-half wOBA from the site's xwOBA r .416, the model's .367, first-half wOBA
    .313 (the site's ahead 11 of 11). Second-half BABIP from the drivers' xBABIP .282, the model's .266, first-half BABIP .239 (the drivers ahead 7
    of 11; a 25 model / 75 drivers blend .294, the one blend that helped — blending the xwOBAs only lost). Half to half, the site's xwOBA repeats at
    .59, the model's at .44; the drivers' xBABIP at .46, the model's at .32.
  - **Next season** (300+ PA both, 1,819): wOBA .562 against .522; BABIP .434 against .412.
  - **The xBABIP's level is off in past seasons**: league BABIP − xBABIP (100+ PA hitters, by balls in play) 2015 +18 points, 2016-19 +8 to +12,
    2021 −2, 2023 −4, 2025 −7, 2026 +1, both versions alike. The build rescales xBA / xSLG to the season's league rate on contact, but the model's
    own mean prediction isn't 1, and nothing re-anchors them at display the way `dirInfo` does for xwOBA (`dxba` = `dbsum / ab`, the xBABIP
    `(dbsum − HR) / (BIP − HR)`). So a past season's Luck rows and BABIP luck carry a league-wide offset. r is unaffected. Offered, not built.

* **Jets · Mint (Sean, 23 Oct 2026: "Can you add a jets style color scheme but make it like a mint green")**: a fourth flat scheme in Settings ▸
  Appearance ▸ Colour scheme, after Jets · UNC blue, per device (Titans stays the site default). `jets-mint` in `themes.js` is one `flat: true`
  entry, built like the two blues:
  - **Mint** (`#3eb489`) is the bands, buttons, tab fills, the stripe (so it vanishes) and the table group rules.
  - White type on the mint reads at 2.6:1, a little better than Carolina's 2.3.
  - The type and `--flat-ink` are a deep shade of the same green (`#165a42`, 8.2:1 on white); links are a mid one (`#1f7a5a`, 5.3:1).
  - Dark mode keeps the mint bands on a near-black green page with light type.

  Nothing else changed: the `:root[data-flat]` block in `styles.css` does the rest, and only its comment names the mint. Checked headless on a
  phone and a desktop, light and dark (the Leaderboard, a player popup, home, Settings): no script errors, the scheme and `data-flat` applied.

* **The last game day's Leaderboard (Sean, 23 Oct 2026: "on the last game day allow me the ability to go to a leaderboard for that game day so I
  can see everyone leaderboard wise for that game day")**: home's Last game day section carries **All hitters →** / **All pitchers →** in its
  header (`section()`'s link plus a second `.hmore`, beside it by the `.hmore + .hmore` rule at the home block in `styles.css`), each a `goLB`
  to the Leaderboard with `state.win` a date range of that one day (`goLB` copies the window now, so the shared object isn't mutated).
  **One game day** (`oneDay()`, beside `winKey`: a window, not last-N, whose `lo === hi`) works for any range that covers one game day:
  - **Who's listed**: `listMin` is 1 PA / 0 IP, and the pool's `active` (in `pool()` and `kindPool`) counts a pitcher who faced a batter without
    recording an out (25 Sep: Bennett Sousa and Justin Bruihl). Otherwise a pitcher is active on his innings, as before.
  - **The numbers**: `V()` skips `talentOf` and `driversOf` on one game day, so a hitter's xwOBA / xBABIP are the batted-ball model's (`dirFor`'s scale ×
    `dnum / wden`), the same number `hitGameLog` gives the Game Logs and home's tables (Bregman 27 Sep: 1.226 on both). Talent xwOBA and its
    projection read "–" there; the xwOBA and xBABIP tabs say "One game day: … Widen the dates for the build-up." Pitchers are unchanged
    (nERA is the day rows' arithmetic either way).
  - **Labels**: the title reads "Hitting Leaderboard · Sun, Sep 27 · by xwOBA" ("Sep 27" on a phone, where the title row now wraps the note under
    the heading instead of breaking it), the count "1–50 of 295 hitters · Sun, Sep 27 · everyone who played" (a phone's All-per-page count drops the
    last part), `winLabel` prints a one-day range as "Sep 27" (chips, Dates), "1 game day" in the Dates / Recent notes, and the Dates tab's range note
    explains the one-day rule. Also fixed: the Last N note's stray space ("plate appearances .").

* **xSLG from skills, and an xSLG tab (Sean, 23 Oct 2026: "for xSLG in the directional model can we do the same thing or idea as xbabip and
  xwoba where we make it skills based and take out any noise and then also add in a tab build up for it")**: the site's xSLG (`m.dxslg`, the
  Leaderboard column, the card's Results bar, the pool's percentiles, the In Split rows, Fantasy's xPts total bases) is slugging rebuilt from the
  xwOBA build's own pieces; the batted-ball model's xSLG stays as **`m.dxslgm`** (`talentCore` reads it for the extra-bases piece, Movers' XB/hit
  inputs list it as "Model xSLG").
  - **The build** (`XSLG`, `slgRaw`, `talentCore`'s `xs`, `talentOf`'s `xslgN / xslgPk / xslg`): per PA, his talent K% and BB% (half actual,
    half expected, as xwOBA), his HBP, fly balls + popups × xHR/FB for the home runs, the drivers' xBABIP for the other hits, and **extra bases
    per non-HR hit** = half the model's (the xwOBA build's `tph`, re-centred on the league's real bases per non-HR hit and held to 1.0-1.8: `tm`)
    and half a skills fit (`sk`: the league's bases per non-HR hit moved by GB% −.0030 a point, sprint +.0156 a ft/s, LD EV +.0057 a mph, Pull%
    +.0020 a point; tiers without sprint speed — Triple-A — or LD EV follow). Total bases over at-bats (at-bats = PA less walks, HBP and his own
    sacrifice share `o`), scaled so the season's 300+ PA hitters average their real SLG (`L.sslg`, .99-1.04; `talentLeague` also carries `tphA`,
    `o`, `gb`, `pullp`, `slg`). With his parks unless the park-neutral switch is on, exactly as xwOBA. A span: each season its own, a combined line
    at-bat-weighted. One game day, an untracked level: the model's.
  - **Why** (scratch `xslg/`, the site's own `V()` headless on every hitter-season 2015-26, each season centred): second-half SLG from first-half
    xSLG r .454 (the model's .420, his SLG .366, 2,411 seasons with 150+ PA a half); next season's SLG .528 (.503 / .468, 2,217 back-to-back 300+ PA
    pairs); year to year .624 (.584); the same season .865 against the model's .900. All-model extra bases .449 / .525, all-skills .447 / .518,
    league-average .436 / .508 — half and half was best in both. The model's extra-bases piece alone predicts next season's actual bases per hit at
    r .09 (it's mostly a power residual: the model's total bases beyond the talent home runs), the skills fit .37, his own rate .33. xwOBA keeps the
    model's extra bases (the blend cost it .001-.002 on both tests).
  - **The tab** (`BTABS_H` … xwOBA · **xSLG** · xK% / xBB%; `renderXslgTab`, `xslgBuildUp`): a `buildUp` from League (the qualifiers' pieces) through
    K% · BB% · HBP, sacrifices · Fly balls · xHR/FB · xBABIP · Extra bases · skills · Extra bases · model to the park-neutral xSLG (light blue),
    the Park factor row to xSLG (gold; reversed under the switch), then Luck and the SLG band row — each ± the step between rounded running
    numbers, so the column adds up (Judge 2026: .412 → K% −45, BB% −12, fly balls +16, xHR/FB +137, xBABIP +3, extra bases +4 / +27 → .543
    park-neutral, Yankee Stadium −14 → .529, luck −23 → .506). Walks and HBP read as small minuses: they aren't at-bats, so they only raise the share
    of his at-bats that are strikeouts. Under it **SLG by season** (`slgSeasons`: Season · Team · AB | SLG · xSLG · Diff, heat among that season's
    qualifiers, the career row AB-weighted, an In Split row under a filter; class `slgt`, whose phone frame hugs the table).
  - **Data**: `tools/build_career.py` (`TW_XSLG`, `xslg_of`, `talent_of(..., out=)`, `talent_league`'s `tphA / o / tph / sslg`) writes **`xslg`**
    (park-neutral) and **`xslgpk`** (with his parks) at the end of `SBX_KEYS`; `hist/career-bb.js` regenerated (7,530 of 7,539 hitter-seasons; every
    existing value unchanged). `sbxOf` hands out `xslg` with parks unless the switch is on (keeping `xslgn`), `sbxPool(y, "xslg")` likewise;
    `sbxSlgPool` is the season's qualifiers' official SLG from `hist/career.js`. App and file agree within .001.

* **The Movers page shows one side at a time (Sean, 23 Oct 2026, from his phone on Jets · Mint: "for the movers page this looks bad the table
  is so small and I also have no way of switching between pitchers and hitters fix this")**: the hitters' and pitchers' tables, their titles
  and their two long notes had shared the standing card's height. That left the phone's hitters' table at 41px (its header alone) and the
  pitchers' at 209px; on a desktop they were 64 / 325.
  - **The switch**: `renderFlaws` draws one side, `fxSet.side` ("H" / "P", saved in `draft2027.flaws`). A **Hitters | Pitchers** `.seg.fxside`
    leads the control row (`.pbfilters.fxbar`). On a phone it spans the row, a button a half.
  - **The row**: the window pill, the hitters' Order pill, and the count at the right ("32 hitters · 106 elite with a flaw" / "172 of 336
    pitchers up").
    - The pitchers' window list leaves out the last-N-PA windows (`wcur`): a PA window picked on the hitters' side reads 30 days there.
    - The window is shared between the sides.
  - **The title**: "Hitting Movers" / "Pitching Movers" with a short grey line (the sort). A desktop adds what the list is.
  - **The table** (`flex: 0 1 auto`) hugs its rows and scrolls inside the card when they don't fit (phone 553-621px, desktop 682).
  - **The note**: the explanation folds under the table behind **More about these numbers** (`.fxnote`, `fxNoteOpen` per visit, Fantasy's
    pattern). Open, it keeps its full height (`flex: none`, max 9em) and the table gives up the room.
  - **Day rows**: only the side shown asks for its file (`ensureDays(side)`). Last season is asked for by both sides (the witness, or the base in
    This season vs last).
  - **Phone details**: the hitters' Flaw column drops the % signs, as home's card does. The pitchers' over-row names the window ("Last 30 days
    vs before", "2026 vs 2025") instead of an empty band.
  - **Home**: the Movers card's header has **Hitters →** / **Pitchers →** (`goMv`: sets the side and the card's 30 days, then `#movers`). Its
    grey line is "last 30 days", so both links fit on a desktop's 375px card.
  - **The page check**'s Movers step taps Pitchers and back, requiring rows each time (`tools/check_site.cjs`).

* **A phone's ☰ Menu three across (Sean, 23 Oct 2026, the menu open over the Movers page: "make the menu buttons here be a 2x3 instead of the 3x2
  it currently is")**: the open menu's six buttons are three columns by two rows — Home · Leaders · Pitching+ over Movers · Fantasy ▾ ·
  Settings — `grid-template-columns: repeat(3, minmax(0, 1fr))` in the 12 Oct menu block of `styles.css` (it was `1fr 1fr`, three rows of two).
  Each button is 118px wide on a 393px phone (112 at 375), no word clipped; Fantasy ▾'s dropdown still hangs inside the screen. The menu is
  50px shorter.

* **Pitchers on Movers by nERA, not Pitching+ (Sean, 23 Oct 2026: "make the movers for pitchers focus on nERA and not pitching+")**:
  `pitchMovers(winId)` ranks his nERA over the window against his season before it. The Pitching+ / fastball-velocity ranking of 20 Oct is
  history.
  - **Rows**: `{ nWas, nNow, dN (now − before, negative = better), kbbWas / kbbNow, fbWas / fbNow, ip, bf (ctx.PAw), cred, cgain, prior,
    witness }`, ordered by `dN` (lowest first). Only drops are kept, and `all` counts every qualifier.
  - **Minimums**: 10 IP in a 30-day window (`Math.round(10 · n / 30)`, held to 5-25) and `PM_BASE` = 20 IP before it. This season vs last
    needs 20 IP in each full season.
  - **Credibility**: `bf / (bf + PM_K)`, with `PM_K` = 220 batters faced.
    - Measured on odd / even outings within a season, by `sumOutings` + `dayNERA` (the Game Logs' arithmetic, which matches `p.m.nera` within
      .005): 2024-26 pooled, 1,067 pitcher-seasons with 200+ BF, split-half r .48 at 204 BF a half (true-talent sd 0.57 runs).
    - By season k was 279 / 250 / 156 (2024 / 2025 / 2026). In 2026 nERA and K-BB% settle alike (k 156 / 154).
    - Last season's nERA (100+ BF) is the witness, with the hitters' rule: past the middle of the move raises it halfway to certain, beyond the
      before value × 0.7. Both sides ask for last season's file (the list redraws with the witness once it lands).
  - **The page** (`renderFlaws`' pitchers half):
    - The Order pill is on both sides now (shared `fxSet.sort`): Biggest nERA drop / Most credible.
    - Columns: Rk · Pitcher · Tm · Role | nERA Before · window · Δ | K-BB% Before · window | FB velo Before · window | IP · Credible. A phone has
      Rk · Pitcher · K-BB% (was → now) · Cred · nERA · Δ under a "Last 30 days vs before" band.
    - The window's nERA is coloured among the season's 100+ IP pitchers (home's `refP` rule). Δ prints "−2.41", in the hitters' Δ colour.
    - Count: "133 of 260 pitchers with nERA down".
    - A name opens his page on that window's dates at Game Logs: `openPlayer(p, { win: M.win, tab: "games" })`, full season in This season vs
      last.
  - **Home**: the card's second table is "Pitchers · nERA down" (Player · K-BB% · Before · Now · Δ), and a name opens Game Logs.
    - `homeLive`'s `pmovers` carry `kbbWas / kbbNow / nWas / nNow / dN`, and `HOME_V` is 2, so a file of the old shape is left for the day rows.
    - `hist/home.js` was rebuilt here with `tools/build_home.cjs`: only `pmovers` and `v` changed. `build_home.cjs` runs only after a regular-season
      MLB build, so in October nothing else would have rebuilt it.
  - 27 Sep 2026, last 30 days: Cade Gibson 5.26 → 1.00 (K-BB% 7 → 22), Vesia 3.89 → 0.00, Warren, Sheehan 3.58 → 0.88. Most credible leads
    with Wrobleski (61%), Speier, Taylor Rogers and Framber Valdez (67%), whose 2025 nERAs back their moves; Gibson (no 2025 line) is fifth at 17%.
    2026 vs 2025: Mason Montgomery, Latz, Misiorowski, Bryse Wilson.

* **The tabs filled, the area under them white (Sean, 23 Oct 2026, Luis Medina's page on his phone: "make it so that bottom area is not that
  color like that and is white and the buttons are actually that color with white text and then still the same size and shadow and
  whatnot")**: the "Blue below the bars" section of 16 Oct is white again, and the tabs carry the colour instead. The block is at the end of
  `styles.css`; its five `:not(#tN)` ids outweigh the flat schemes' four.
  - **The section**: `.pbelow2` on his page and in the popup keeps its place, padding and the 3px stripe rule over it, but is transparent. It
    shows the page's surface: white on Titans and the Jets schemes, Warm's off-white, the dark surface in dark mode.
  - **The tabs**: every tab is the band's colour (`--band2`) with white type and the soft lift the Filters / Raw segment carries (`0 2px 8px`
    at 14%, `0 1px 2px` at 10% — the tabs had lost it on 16 Oct while Filters' `.seg` kept it). Same box and type: 40px / 36px, Barlow
    Condensed 700 18px / 14px. A desktop hover darkens the colour 14%.
  - **The picked tab** is the scheme's deep ink (`--ink-day`: navy on Titans, deep green on the Jets schemes) with white type, as the 7 Oct
    blue tabs had a navy picked one. In dark mode (that ink is the page's own) and on Warm (whose band is its ink) it is white with the ink's
    type.
  - **A phone's bounce**: what iOS shows past the page's ends (the html canvas, band-coloured on the player page since 16 Oct so the top
    bounce meets the header) turns the surface colour while you're in the page's lower half — `footSync()` toggles `pgfoot` on `<html>`
    from the scroll listener and after every render. A bounce at the foot is white and one at the top still meets the header.
  - The card in `#modal` (Mock Draft room, spring cards) takes the same tab colours.

* **The Batted Ball Quality tab's HR/FB follows the card's filters (Sean, 23 Oct 2026, Iván Herrera's popup on last 100 PA: "the batted
  ball stuff appears to be but I don't think the xbabip or xhr/fb that are showing in this tab are filtered by the dates I think those are full
  season")**: the BABIP rows were already the view's (`V(p).m.xbabip` / `babip`; Herrera last 100 PA .300 / .241 against the season's .287 /
  .282). The HR/FB rows were the season's line from the career files, "the full season whatever the filters" since 10 Oct.
  - **Under a date window or split** (`winIdx() || splitActive()`) and on a minors card, `renderBbqTab` builds HR/FB from the card's own view,
    as the xHR/FB tab's window branch does:
    - `hrfbView(p)`: his home runs and fly balls + popups from the day rows.
    - xHR/FB = `xHrfb(x, L.lg)` against `hrfbLevel("H")`, the same numbers over the view's qualified hitters, ranked among `L.arr.x`.
    - HR/FB at a neutral park: less the view's `m.pkhr`; none on a minors card. Ranked among `L.arr.hrfb`.
    - The row's note says a window can't tell which homers were liners, so they aren't counted in.
  - **The full season** keeps the career-file line.
  - Herrera: last 100 PA 5 HR on 17 → HR/FB 28.6 (96th) / xHR/FB 25.3 (94th); vs LHP 13.9 / 13.8; the season 14.5 / 14.7.
  - A minors card's tab now has the HR/FB section too (its view's numbers; no xHR/FB below Triple-A, nothing tracked).

* **xISO in place of HR/FB on the Batted Ball Quality tab (Sean, 23 Oct 2026: "to not over complicate this maybe what we do is instead have it be
  xISO? I'm not sure if that would be more or less accurate tho")**: the tab's right column is BABIP (xBABIP · BABIP) and **ISO** (xISO · ISO), both
  on the card's view, so a date window or split follows with nothing special. The HR/FB section of the entry above is history on this tab (the
  xHR/FB tab and its by-season table are unchanged), and the tab no longer loads the career files.
  - **xISO** = xSLG less an xBA built from the same skills pieces. `baRaw(c)` beside `slgRaw` is hits per at-bat on the build's pieces (home runs
    from fly balls × xHR/FB, the other hits from the drivers' xBABIP, the at-bats what walks, HBP and sacrifices leave). `talentCore`'s `xs` carries
    `bra` / `braPk` (park-neutral / in his parks), `talentLeague` scales it so the season's 300+ PA hitters' AB-weighted xBA is their real BA (`L.sba`,
    beside `L.sslg`), and `talentOf` sets `t.xba` and `t.xiso` with xSLG's own park choice (the park-neutral switch follows). A span: each season
    its own, a combined line at-bat-weighted; one game day or an untracked level has none.
  - **On `V(p).m`**: `xiso` (the talent block) and `iso` = SLG − BA (every hitter view). Not Leaderboard columns. The site's xBA is still the
    batted-ball model's (`m.dxba`), so xISO can sit a few points off xSLG − xBA; the glossary says so.
  - **Why** (scratch `xslg/iso.py`, every hitter-season 2015-26 split at its middle game day, 2,411 with 150+ PA a half, each season centred):
    - Second-half ISO from first-half xISO r .587, against his own ISO's .525, the batted-ball model's xSLG − xBA .564, skills xSLG − the model's
      xBA .569, and xHR/FB's .518 (xHR/FB calls second-half HR/FB at .597, HR/FB itself .542).
    - It settles in about half the PA ISO needs: half-to-half k 125 PA (44% real at 100 PA) against ISO's 244 (29%); xHR/FB 117 (46%).
    - Next season's ISO (1,819 back-to-back 300+ PA pairs): .666 from xISO, .627 from ISO, .646 from the model's, .591 from xHR/FB.
    - The same half: xISO vs ISO r .909 (the model's .913).
  - **Checks**: 2026's 300+ PA hitters average xISO .165 and ISO .165 (AB-weighted; xBA .2507 against BA .2509). Herrera: full season xISO .148 /
    ISO .141, last 100 PA .229 / .196, vs LHP .174 / .158. Raleigh .234 / .186, Ohtani .242 / .236, Arraez .098 / .108, Goodman .268 / .284.

* **Movers: position up top, the table as big as the Leaderboard's (Sean, 23 Oct 2026: "For the movers I want the ability up top to filter by pitchers
  or hitters/by position and then make the table big and fit the whole screen like on the leaderboards page")**:
  - **One row of pills** (`.fxbar`): **Position** (in place of the Hitters | Pitchers switch), the window and the order, the count at the right on
    a desktop.
    - The Position pill lists Hitters (All hitters, C, 1B, 2B, 3B, SS, OF, DH) and Pitchers (All pitchers, SP, RP) under headings (`ddOpenOn`'s
      `[null, heading]` rows).
    - `fxSet.pos` holds the pick and sets `fxSet.side`; a position that doesn't belong to the side reads as All.
    - A hitter's position is his fantasy eligibility (`eligiblePositions`, the Leaderboard's filter); a pitcher's SP / RP is `pitcherRoles`
      (starting / relief innings), so a swingman shows under both.
    - The list is ranked on everyone and then narrowed, so Rk renumbers within the position.
  - **A phone's pills say it short** so the three fit one line at 393px: "All hitters ▾ · 30 days ▾ · Δ xwOBA ▾" ("nERA drop", "Credible",
    "2026 vs 2025"; the dropdowns keep the long names). Their padding is 10px there and the count moves to the title's grey line ("32 hitters",
    "10 at SS", "66 RP").
  - **The explanation's link** is at the title row's right ("More about these numbers" / "About" on a phone), its note opening under the title,
    so nothing sits under the table.
  - **The table**: phone, it starts at 144px (was 215; the Leaderboard's 128) and runs to 837 of 852, the pitchers' stretched to the page's width;
    desktop, it is at least 1,020px wide (the Leaderboard's width at 1300), its columns spread (`min-width: min(100%, 1020px)` on `.flawpage`,
    the table `width: 100%`), from 164px to 872 of 900.
  - **Home's** Hitters → / Pitchers → links reset the position to All. The page check picks All pitchers, SS and All hitters through the pill.
  - CSS: the "Movers up top" block at the end of `styles.css`.

* **Movers opens a player in the Leaderboard's popup (Sean, 23 Oct 2026, Sheehan's page off Movers with "‹ Back to movers" under his bio: "Can this
  be the same x in the top right below the filter like on the leaderboard")**: `POP_MODES` is `leaderboard · trending · flaws`. On Movers a
  pitcher's row and a hitter's name in the flaw popup open his page as the popup over the page:
  - The × is in the top-right corner with the filter chips to its left ("Aug 29 – Sep 27 ×" for a 30-day window) and Filters / Raw under it,
    as on the Leaderboard.
  - There is no Back button.
  - ×, the backdrop or Escape closes it to Movers with the table where it was (`xPopList` → `backRestore`).
  - A Similar name stays in the popup.
  - `renderNow`'s flaws branch draws the popup after the page.
  - **The table keeps its place**: `renderFlaws` rebuilds its table box on every render, so a redraw under the popup started it at the top. While
    the popup is up, `render()` now puts every list scroller back from the `listAt` it noted at its own top. On the Leaderboard that is a no-op.
  - The flaw popup closes itself (and its Escape listener) before opening the page.
  - Home's Movers card still opens his full page (home gives no Back).
  - The page check's Movers step opens both a hitter (through the flaw popup) and a pitcher, and closes each popup with Escape.

* **The xISO tab in the xSLG tab's place (Sean, 23 Oct 2026: "And also use xISO for the xSLG tab instead (if xISO is more predictive or stable or
  better than xSLG)")**: it is. Every hitter-season 2015-26, the site's own `V()` headless, each season centred (scratch `xslg/`):
  - **Steadier**: half to half xISO repeats at r .68 against xSLG's .58 (it settles in ~125 PA against ~197), year to year .74 against .65.
  - **A better forecast of its own stat**: next season's ISO from xISO .67, next season's SLG from xSLG .57.
  - What xSLG does better is forecast wOBA (.50 against .41), since it carries batting average; xwOBA already does that (.56).
  - **The tab** (`BTABS_H` … xwOBA · **xISO** · xK% / xBB%; key `xiso`, a saved `pbtab` of `xslg` moves to it): `xisoBuildUp(p, v)`, the xSLG
    build-up's steps (League · K% · BB% · HBP, sacrifices · Fly balls · xHR/FB · xBABIP · Extra bases · skills · Extra bases · model), each running
    number = `slgRaw(c) × L.sslg − baRaw(c) × L.sba` (xSLG less the xBA the same pieces make, both scaled to the season's 300+ PA hitters), to the
    park-neutral xISO (light blue), the Park factor row to xISO (gold; reversed under the park-neutral switch, as xwOBA's), Luck, and the **ISO**
    band row (his SLG − AVG). It ends exactly on the card's xISO (`m.xiso`, `talentOf`'s `t.xiso`), in a window or split too. The League row's note
    gives the qualifiers' own ISO (`L.iso`, AB-weighted, in `talentLeague`). Judge 2026: .164 → K% −18, BB% −4, fly balls +12, xHR/FB +111, xBABIP
    0, extra bases +4 / +27 → .296 park-neutral, Yankee Stadium −9 → .287, luck −19 → ISO .268; last 100 PA xISO .187 against ISO .104. Goodman:
    .246 park-neutral, Coors +22 → .268, ISO .284. Arraez .098 / .108.
  - **ISO by season** (`isoSeasons`, in `slgSeasons`' place: Season · Team · AB | ISO · xISO · Diff, heat among that season's qualifiers — ISO from
    `hist/career.js`'s official AVG / SLG (`isoLine`, `sbxIsoPool`), xISO from `hist/career-bb.js` (`sbxPool(y, "xiso")`) — the career row
    AB-weighted, an In Split row under a filter from the view's `m.iso` / `m.xiso`).
  - **Data**: `tools/build_career.py` appends **`xiso`** (park-neutral) and **`xisopk`** (with his parks) to `SBX_KEYS` (`xiso_of`, sharing
    `_xs_parts` with `xslg_of`; `talent_league` carries `sba`); `hist/career-bb.js` regenerated (only the two columns are new). `sbxOf` hands out
    `xiso` with his parks unless the switch is on (keeping `xison`); `sbxPool`'s park variant covers it.
  - xSLG itself is unchanged: still the Leaderboard column, the card's Results bar and Fantasy's expected total bases. The xSLG tab
    (`xslgBuildUp`, `slgSeasons`, `sbxSlgPool`) is gone from `app.js`; the "xSLG from skills" entry above describes its build.

* **nERA prices every ball in the air alike (Sean, 23 Oct 2026: "adjust on the baseball site the nERA formula to be neutral to fb and line
  drive ratio, so for every pitcher just assume that their non gb and pu batted balls have the same ratio of line drive to fly ball, all that
  changes is volume, and look for any other things that could improve it")**: a pitcher's line drives and fly balls are priced together at the
  league's wOBA over both (`bbw.air`, with `bbw.la` the league's liner share behind it; 2026 .524, where a liner was .645 and a fly ball .417),
  his ground balls and popups at their own league values as before — so his liner / fly split no longer moves his nERA, only how many balls he
  lets in the air, on the ground and straight up.
  - **Why** (scratch `nera/study.py`, every 300+ BF pitcher-season 2015-26: 2,140 seasons, 1,577 back-to-back pairs): the liner share of a
    pitcher's air balls repeats year to year at r .58 raw but .32 once his ground-ball rate is held (a sinkerballer's air balls are liners), and
    it adds .005 to next season's ERA beyond the new nERA — mostly noise, and partly the stringer's convention (the league's liner share of air
    balls ran from 57% in 2015 to 47% in 2026). The new nERA repeats at .540 against .519, forecasts next season's ERA at r .346 against .337
    (starters .354 / .344, relievers .301 / .292), explains this season's ERA the same (.669 / .667) and next season's ESPN points per inning
    the same (−.454). 2026, 300+ BF: the move's sd 0.12, at most 0.38 — liner-heavy Wandy Peralta 4.83 → 4.48, Pallante 4.34 → 4.08, Andrew
    Alvarez 4.13 → 3.91; fly-ball-heavy Lauer 4.86 → 5.24, Taillon 4.41 → 4.75, Jacob Lopez 4.14 → 4.45.
  - **Build**: `league_constants` adds `bbw.air` / `bbw.la`; `neutral_era` prices `nLD + nFB` at `bbw.air` when the file carries it, the four
    types apart on a file built before. **App**: `airValue(c)` (`bbw.air`, else `consts.stuff.vair` — the same number the stuff grades already
    carried, within .0002 on every regular season — else null, which prices the types apart) in `V()`'s window nERA and `dayNERA` (Game Logs,
    home's last game day); the nERA tab's table keeps a Lg wOBA per type but its All balls in play row is priced at the one air value (the title
    and the Lg tooltip say so); the glossary entry; the fantasy pages' luck-neutral line (`fPLines`: its hits / homers / total bases scaled by his balls in play at league value) prices the liners and flies at the air value too, and the nERA tab's title says red = the type went his way (it had it backwards). uERA / Stuff uERA / Pitching uERA, Mix wOBA and xnERA already split the air balls at the
    pool's liner share (`sorted.ldAir`), so they don't move, and nERA now sits on xnERA's footing.
  - **Data**: `data.js`, every `hist/mlb-YYYY.js` and the postseason / spring files re-priced in place from their day rows (scratch
    `nera/patch.py`: the old formula first rebuilt every stored nERA to the cent — 10,000 pitchers, no mismatch — then the new one; `bbw.air /
    la` put on each file's constants; the minors' files were done the same evening — every `hist/<aaa|aa|ap|a>-YYYY.js`, 2021-26, from each file's own pitchers' type counts — since `airValue` reads Triple-A's and the FSL's `consts.stuff.vair`, which had a window there pricing air balls alike while the stored full-season nERA didn't; 300+ BF move sd 0.12-0.14, as in the majors);
    `hist/career-bb.js` (the season table's nERA column, `pp`), `hist/similar.js` and `hist/home.js` regenerated.
  - **Tested and not shipped** (the same study; Sean can have any of them): **contact quality on the air balls** — the league's air value moved
    by his hard-hit rate over the league's (F): same-season ERA r .708, next season .352, year to year .527; by barrels (G) .711 / .352 / .532;
    both (H) .723 / .355 / .528, relievers' next-season ERA .343 against .301 — it explains more of the season and a hair more of the next,
    repeats less, and nERA stops being "his mix at league value". **GB% / PU% shrunk toward the league** by batters faced (E, 150 BF: .561 /
    .660 / .349; 300 BF: .572 / .650 / .348): steadier, but an expectation rather than what he allowed. **Popups folded in with the air balls**
    (C: .594 / .617 / .346) loses a third of the same-season fit — a popup is a real skill. **HBP at the league rate** (D: .542 / .657 / .346):
    nothing.

* **A searched player's page starts at the top on an iPhone (Sean, 23 Oct 2026, a recording: Skenes's page, searched from Connelly Early's
  scrolled page, opened at Early's scroll)**: `render()` scrolled a newly opened page to the top, but picking a name from the header search
  blurs the box, and iOS puts the page's scroll back where it was before the box was tapped once the keyboard has gone — after that
  `scrollTo`. `toTop(k)` (beside `render()`) keeps the top **owed** for a moment: re-made on the next frame, at 60 / 200 / 450 / 800 / 1200 ms
  and when the visual viewport settles (the keyboard leaving), until the reader moves the page himself (wheel, touch, a key, a pointer),
  another page is drawn, or 1.5 s pass. A programmatic scroll in that moment would be undone too — none happens on a fresh page
  (`anchorTabs` runs on a tab tap, which clears it). The page check has a "search from a scrolled page" step on both layouts that mimics the
  restore (a blur handler scrolling back after 120 ms) and fails on the old code.

* **The iPhone's keyboard leaves the page unable to reach its foot — the viewport heal (Sean, 23 Oct 2026, the same recording: "I can't fully
  scroll down on it anymore" — Early's and Skenes's pages both stopped with the season table under the bar, the bars' foot and the tabs out of
  reach by about a keyboard's height)**: WebKit in a home-screen web app can keep the window the wrong size once the keyboard has been up and
  gone (a known standalone bug; the layout engine itself scrolls the page to its foot — checked in playwright's WebKit at 402 × 874 — and so does
  Chromium, so it's the device's viewport, not the CSS). The documented remedy is to make WebKit measure the window again: `healViewport()` (in
  `app.js` beside `footSync`) flips the body `display: none` and back in one task (no paint between) and puts the page and every scroller
  (`HEAL_SCROLLERS`) back where they were; `healSoon()` runs it at 150 / 500 / 1000 ms after a text box blurs with nothing else focused and
  whenever the visual viewport grows back by 40px+ (the keyboard leaving), and once 1.5 s after the start (the state outlives a reload).
  iPhones and iPads only (`IOS`). `window.__healViewport` is the hook the page check's "viewport heal" step runs on a desktop, where it must
  leave a scrolled page and a sideways-scrolled table exactly as they were. Not reproducible here — Sean's phone is the test.

* **A strikeout the batter reached on is a strikeout in nERA (Sean, 23 Oct 2026, Connelly Early's May 15 start reading 3.77 on 6 K / 0 BB / 46.7% GB:
  "leave that as a strikeout and not count it against the pitcher as a batter reaching")**: Statcast prices a strikeout the batter reached on
  (a wild pitch, a passed ball — Baldwin in the 3rd that day) at .7, a walk's value, and nERA had inherited it as a free pass. The build's
  `pa_rows` keeps that value as `w_k`, `pitcher_metrics` sums it (`wK`), `neutral_era` takes it off, and **`wk`** is appended to `PITCHER_DAY` so
  `V()`'s window nERA and `dayNERA` (Game Logs, home's last game day) take it off too (`t.wk || 0`: a file without the field reads 0). The
  pitcher's wOBA allowed is untouched (Savant's number; the hitter's side the same). Every season's `m.nera` was re-priced in place (scratch
  `early/patch_wk.py`: each pitcher-day row's value beyond .7 × (walks + HBP), with Savant's intentional walks per season put back since they're
  out of `wnum` — every regular-season row a clean multiple of .7, none negative; 52 such strikeouts in 2026, 50-120 a season), `data.js`'s
  day rows carry `wk` (its layout names it); past seasons' day files keep their layout, so a window on one still prices the reach as a walk until
  a rescore. `hist/career-bb.js`, `similar.js` and `home.js` regenerated. Early 2026: 4.14 → 4.09, the start 3.77 → 2.79; the biggest 300+ BF
  moves are ~0.1 (Burke 4.02 → 3.93, Clippard 2015 5.16 → 5.02).
* **The phone's table switch scrolls, and a pitcher's Raw / Stuff joins it (Sean, 25 Oct 2026, his card on a phone: "on mobile this is a drop
  down, can we instead make it a scrollable bar exactly like this on mobile instead", then "could we also for pitchers make the raw vs stuff
  button be that exact same thing and in that exact same area so it no longer sits on the header")**: the five tables are the desktop's row of
  boxy buttons on a phone too — one row across the screen that scrolls sideways (`.sbviews` is `display: flex; overflow-x: auto`, no
  scrollbar, the buttons `flex: 0 0 auto`), with the picked one brought into view when the row is wider than the screen. The 20 Oct
  "Standard ▾" dropdown is gone, `.sbviewsdd` / `.sbviewdd` rules and all. The bar itself is **`viewBar(opts, cur, pick)`**, which
  `seasonBlock` draws for both sides: a hitter's five tables, and a **pitcher's Raw / Stuff**, the same bar in the same spot over his season
  table in place of the `Raw ▾` dropdown that sat beside Filters on the band — `pageHead` now passes `filtersTog(p, true)`. The old-style
  popup card (`playerHead`, no season block — only the spring board still opens one) keeps its `Raw ▾`, since it has nowhere else to put it.
  The page check clicks the bar on the hitter page and on the pitcher page, where it puts him back on Raw afterwards.
* **The Leaderboard's filters are that bar too, and the title line is the count (Sean, 25 Oct 2026: "on mobile and desktop can you make the
  filters button on the leaderboard the exactly same style as how that player card bar thing is you just added, and so each page on the filters
  is its own button", then "you can get rid of the hitting leaderboard text and put all the rest of the text on that row/level/area" and "so the
  top row or area is the button area with all the filters buttons and when you hit them they bring their own drop down and then the next row or
  area where hitting leaderboards used to be is the remaining text")**: on the Leaderboard and Recent the one "SP filters" button is now **a
  `.sbview` for each page of it** — Position · Stats · Splits · Dates · Table format — drawn by the card's `viewBar()`, which takes a fourth
  argument to decorate each button (`data-panel`, the aria, and `.set` — a red dot — when that page has something in effect). Each opens its own
  panel under itself; `placePop` already hung the panel on `[data-panel]`, and `popBody` drops the dropdown's own tab row there (`.notabs`), since
  the bar is the tabs. The row above is the buttons alone: `#lbtitle` loses the words "Hitting Leaderboard" and carries the **count** instead
  (`renderPager` moves `.pcount` into it) with what the list is sorted by after it. Rankings / Draft keep their single Filters button. The page
  check opens three of the pages and shuts the last.
  - **The row is not pulled up any more** (Sean, the same evening, the Table format button hovered: "the top of it is cut off and thus it does
    not look like the buttons are centered"): `#pagertop` had `margin-top: -6px` from 11 Oct, to centre the one small Filters button between the
    header's rule and the title. `main.wrap` clips at its padding box, so with a 44px bar there the top 6px — box, hover highlight and lift — were
    sliced off. It sits 6px **down** now.
  - **The line says what is in effect** (Sean: "on mobile currently when i apply any sort of split or filter it does not show that filter or
    split it just says 1-50 of 227 by xwOBA, i want to see the time and date filters and splits and whatnot"): the count was cut to
    "1–50 of 227" on a phone because it shared the row with the Filters button. It has its own line now, so a phone gets the full one, and both
    layouts add the window ("last 30 days", or the dates), the split (vs LHP, home / away), a team filter and a name search after the minimum.

* **The framed table's bottom shadow on a phone (Sean, 25 Oct 2026: "on mobile on the leaderboard page, the leaderboard table itself doesnt have
  a shadow at the bottom of the leaderboard, fix that too and fix that if it it an issue anywhere else")**: `main.wrap` is a fixed-height flex
  column with `overflow: clip`, and on a phone the rows' scroller ends flush with its padding box — the clip edge — so the soft edge under the
  frame was cut off on every list page (the sides were fine). The wrap keeps **14px under it** now; `body.filtbar`'s `padding-bottom: 0` had to be
  outranked for it. Verified against the real page: without it the pixels under the frame go straight to white, with it they ramp back up.
* **The next-season xwOBA projection is gone, and Expected vs actual reads expected first (Sean, 25 Oct 2026: "can we get rid of the next
  season xwoba projection" — asked how far: "get rid of the next season xwoba projection everywhere, i dont want it to exist anymore" — and
  "for the expected vs actual xwoba table can we have it start with expected then actual and can it also show the xwoba build up vs the league
  avg like the expected table shows")**:
  - **Out of `app.js`**: `projFill`, `projOn`, `TWP` / `ageAdj` (the age curve), `AAAP` / `aaaOn` / `aaaReady` (the pooled Triple-A line),
    `t.txwp` in the talent build with `TW.k` / `TW.p0`, the `txwp` metric and its place in the Standard / Advanced column sets, `LB_EXTRA_H`,
    the colour-scale sets, the glossary entry, and the **"Next season" table** on the card's xwOBA tab. `boardProj` now reads a hitter's own
    xwOBA (`HEAD.key`, or wOBA at a level without the model), so Rankings / Draft open "by xwOBA".
  - **Out of the build**: `build_career.py`'s `aaa_talent()` and the transaction-log helper that kept rehab stints out of it (`tx_season`,
    `TX_CALL`), and **`hist/aaa-tw.js` is deleted**. Nothing reads it any more.
  - **Expected vs actual** (the xwOBA tab's second table) now runs **Piece · Expected · Actual · Diff ·   · Actual · League · Diff ·   ·
    ± wOBA · wOBA** (Sean, the same evening, with the column list in his own words): **two comparisons a blank column apart** — his skills
    against what happened, then what happened against the league — and the running build-up last. Expected leads and is **heat-mapped** too
    (`pcE` / `EXP_OF`: his expected piece among the qualifiers' own expected ones, with each man's park residual on it when the table is in his
    parks); the Actual column is printed twice, muted in the first pair and heat-mapped in the second. **League** is the season's qualified
    hitters' own rate on each piece (`lgRatesH().k`, `L.bb`, `L.hr.hrfb`, `L.xbabip`, `L.tph`, `L.ibbr`, `L.woba`). The last column is the
    **running wOBA his actual pieces build from the league's** (`lgC` → `actS`, the same every-order average as the ± column but from the
    league's end; Everything else carries what the table doesn't break out — his HBP rate, how often he puts the ball in the air, the fixed
    weights — so the last step lands on his wOBA exactly), as the build-up above does it with his expected pieces. **Share is gone** with the
    room it took; the note row spans 11 columns. The gutters are `td.tvgap`, 14px wide with **no ground and no rules** (Sean, an hour later:
    "make it so the cells are like not there so its essentially empty white space") — transparent, `border: 0`, so the band, the totals' stripe
    and every row rule stop at the gap and the two comparisons read as two tables; the column after each gap takes a left edge of its own.
* **The Piece column frozen on Expected vs actual (Sean, 25 Oct 2026: "Could you freeze pane the piece column on the expected vs actual
  table")**: the table's first column (its head, every piece, Everything else, the wOBA band row and In his parks) carries `f1`, so it stays
  put while the rest slides under it, with the Pitching+ tab's 2px stripe-red edge (`.twvs .f1`, the rule after the `tvgap` ones in
  `styles.css`). The note a tapped piece opens isn't frozen (it spans the table; its text already sits in the visible part). A desktop's table
  fits without sliding; a phone's slides ~215px.

* **A wOBA build-up in Expected vs actual's place (Sean, 26 Oct 2026, Yordan's xwOBA tab on his phone: "Could you instead just make it a woba
  build up table and make identical to the expected xwoba table but use actual instead of expected")**: the xwOBA tab is two `buildUp` tables, the
  xwOBA build-up and under it **wOBA build-up** (`wobaBuildUp(p, v)`, after `xwBuildUp`): Step · His · Lg · ± wOBA · wOBA, the same dress, steps
  in the same order with what happened in each — K%, BB% (intentional walks in), HBP, HR/FB, Fly balls, BABIP, Extra bases (total bases per non-HR
  hit) — each at a neutral park, swapped one at a time into the season's 300+ PA hitters' own actual pieces (`L.k` / `L.babip` joined
  `talentLeague`'s list; `L.tphA` the league's bases per non-HR hit), His filled by his percentile among the pool's qualifiers on the same
  park-neutral number. Then **IBB** (his intentional walks per PA beside the league's, the walks wOBA leaves out coming back off) and **Everything
  else** (the fixed weights, triples, sacrifice flies, the scale) land on his park-neutral wOBA (light blue), and **Park factor** on his wOBA
  (gold). Every ± is the step between rounded running numbers, so the column adds up. Yordan 2026: .329 → K% +19, BB% +22, HBP +1, HR/FB +28,
  fly balls +20, BABIP +23, extra bases +1, IBB −10, everything else −4 → .429 park-neutral, his parks 0 → .429. The Lg K% (21.1) is the 300+ PA hitters'
  own; the xwOBA build-up's (22.1) is its blend of the 20+ PA league's K% and xK%. The 11-column Expected vs actual table and its CSS (`.twvs`,
  `.tvgap`, the frozen Piece column) are gone; the entries above about it are history.

* **No window note over the Leaderboard; the Splits rows stacked (Sean, 26 Oct 2026, the desktop Leaderboard on last 100 PA: "that text in the top
  left is making the table appear much smaller than it can on desktop, and i think it is unnecessary and repeats what is already shown", then "on the
  splits filter pop up, put the pitcher handedness and the home vs away on different rows")**: the toolbar's `#winnote` ("each player's last 100 PA")
  is blank on the Leaderboard / Recent (`renderDates`, under `onePage()`), so the toolbar row it had kept open on a desktop (and an empty one on a
  phone) hides and the table starts that much higher; the count line over the table already names the window, and it now says "loading
  game-by-game data…" while the day rows load (`renderPager`'s `bits`). Rankings / Draft mode keep the note. The Splits dropdown's two segments,
  All pitchers · vs LHP · vs RHP and Home + away · Home · Away, are rows of their own (`.panel .lbsplit` a column, 10px apart).

* **The review's first fixes (Sean, 28 Oct 2026, after a walk of every page on a phone and a desktop: "I like 22, 20, 15, 12, 11, 10, 9, 8, 7, 6,
  5, 3, and 2" from a list of 24)**: items 2, 3 and 6. (2) **The phone band's slash line ran together** (".316.432.6011.033" on Yordan's popup):
  eight Summary cells share ~316px at 390px and "1.033" at 15px was wider than its 36px cell — the label column is 44px, the pill columns 1.2fr,
  the cells' type `clamp(11px, 3.3vw, 13.5px)` with 1px of padding (the block at the end of `styles.css`); checked at 360-430px, every value
  inside its cell with 4px+ between neighbours. (3) **The build-ups' marked numbers** (xwOBA, Park-neutral xwOBA, Expected BABIP, Expected K% …)
  hung their word off the table's right edge, cut mid-word on a phone: `expMark` also writes each mark into a legend under the table (`.kmarks`:
  the cell's colour as a swatch and the word, in row order; `appendWrap` puts it right after the frame once the frame is in its box —
  `buildUp.done()`, the K% and BB% build-ups), a phone shows the legend and hides the hanging word (`::after` content none), so the table ends
  where it ends and its frame scrolls inside the screen like any other B-Ref table; a desktop keeps the word beside the cell and hides the
  legend. The 10 / 16 Oct phone rules that let the word hang stay in the file, overridden. (6) **Small ones**: the Bio box drops "(Age N)" after
  the birthday (the bar says his age) and a nickname that is only his first name ("Nickname: Yordan"; accents and case ignored); the season
  table's Bold / Bold italic / Gold key is one muted 12px line (flex-wrap — three short lines on a phone, one on a desktop); the phone card-tab
  strip's fade is 64px wide (was 28), so a cut-off last tab reads as more to the right. Found alongside: `bio()`'s `.catch` swallowed a redraw
  that threw inside its `.then` (the page then said "MLB's record isn't available right now"); it logs the error now. The rest of the picks —
  the player page's cold load and loading states (5, 22), lineup slot and PA volume (7), a Bullpens page (8), workload / velocity and arsenal
  alerts (9, 10), a year-over-year tab (11), hitters vs pitch type (12), the park what-if and winter moves (15), a service worker (20) — follow
  in their own PRs.

* **The player page's cold load, and the loading states (Sean, 28 Oct 2026, items 5 and 22 of the review's picks: "I like 22, 20, 15, 12, 11,
  10, 9, 8, 7, 6, 5, 3, and 2")**: a cold player page used to download the three whole career files (`hist/career.js` 4.8 MB, `career-bb.js`
  2.2 MB, `minors.js` 15 MB when the minors were shown — ~2.4 MB gzipped for the first two) for one player's rows, last season's whole file
  (~6 MB gzipped) for the tap note's one line, and the two day files (~7.4 MB gzipped) warming up beside them.
  - **Buckets** (`tools/shard_career.py`, standard library, run at the end of `build_career.py`'s `main()` and `season_bb()` — `shard()`,
    non-fatal — or alone): `hist/c/<id % 128>.js` = `window.DRAFT_CAREER_C["<b>"] = {keys, pkeys, lg, p: {id: record}, bb: {id: {season:
    […]}}, pp: {id: {season: […]}}}` (his career.js record and his career-bb.js rows, with its keys) and `hist/m/<id % 128>.js` =
    `window.DRAFT_MINORS_C["<b>"] = {id: record}` (his minor-league lines), 29-85 KB raw / 20-45 KB gzipped each; every bucket is written even
    when empty, so a page never asks for a file that isn't there, and an unchanged bucket keeps its mtime (a publish lists what moved). In
    `app.js` (`careerBucket` / `careerFile` / `careerRecOf` / `ensureCareer` / `careerWait`, `minorsBucket` / `minorsRecOf` / `ensureMinors`,
    `sbxSrc` / `sbxKeys` — beside `careerReady`): every reader of a player's record (`rawLines`, `careerG`, `careerLine`, `careerRows`,
    `summaryBlock`, `seasonBlock` and its club rows, `hrfbTable`, `babipSeasons`, `isoSeasons`, `renderXhrfbTab`, `sbxOf`, `sbpOf`) asks for
    his bucket and reads the whole file first when it happens to be in; `careerWait(p)` is the "Loading career stats…" / "Couldn't load … Try
    again" note (the retry clears the bucket's `failed` / `tries`). `sbCombine` reads the pp keys off the lines. `vsrc` gives a bucket its
    folder's version (`hist/c/`, `hist/m/` in the build map — one entry a folder, the hash of every bucket's hash; 256 entries would weigh
    index.html down), so a daily career rebuild refetches them all, which it would anyway (this season's line is on every record).
  - **The league files** (`hist/lg/<season>.js`, 2004 on — `LG_FROM`, the first season whose pools reach 20; `tools/build_lg.cjs`, headless
    like `build_home.cjs`, run by `cloud_daily.py` after each `build_career.py`, non-fatal): `window.DRAFT_LG["<y>"] = {sb, sbp, iso, hrfb,
    sbx, sbxpk, lead}` — the season table's heat pools (`sbPool`: wOBA / xwOBA / Sprint; `sbPoolP`: K-BB% / nERA; `sbxPool` for every heat-
    mapped Statcast key, the three park-carrying ones — txw / xslg / xiso — both ways round the park switch in `sbxpk`; `sbxIsoPool`), the
    HR/FB league (`hrfbLeague`) and the league leaders (`sbLeaders`: `Hn` park-neutral, `Hp` with the parks, `P`), **computed by the site's
    own functions** through `window.__lgData` (`lgBuild` in `app.js`, after `sbLeaders`: it sets `window.__wholeCareer`, loads the two whole
    files, nulls `window.DRAFT_LG` and runs each pool at both `XWN` settings), written at full precision (a leader's value is matched to the
    cell's within 1e-9 and a pool is binary-searched for the cell's exact value — a 4-dp rounding lost every rate's league-lead mark), ~80 KB
    raw / 16 KB gzipped a Statcast season, 1-6 KB before 2015, shared by every player's page and cached. Each reader returns the season's
    file first (`lgOf(y)`) and computes from the whole files when they're in instead; `ensureLg(y)` asks for the file (or, under
    `__wholeCareer` or once the file has failed its three tries, the whole files); `lgReady(y)` = either; `hxReady` (the Leaderboard's xHR/FB
    column) is `lgReady(+DS.season)`; each season row of the table, HR / FB by season, BABIP / ISO by season and the xHR/FB tab asks for its
    season's. The pre-2015 seasons' files carry only the official pools (K-BB% heat for a pitcher's 2005-14 rows, among the players still
    active in 2015, as before). A player's cold page is now his two buckets plus a file per season he played (Judge: 12 × 16 KB) instead of
    2.4 MB.
  - **Last season loads on the first tap**: the percentile bars' tap note (`statPop`) carries his line a season earlier; `pctColumns` no
    longer loads `hist/mlb-<Y−1>.js` with every full-season card — a row whose file isn't in carries `prevKey` (`prevNeed`), the first tap
    asks for it (`ensureHist`), says "Loading 2025…" and, once it lands, the note re-opens on its row (`state.statPopKey`, read in `pctSvg`
    where the row's click is wired).
  - **The warm-up waits its turn** (`slowLink`, the block after `loadDays`): the two day files are fetched into the cache only once nothing
    the page asked for is still coming (`loading` empty, no day file in flight — it re-checks every 2 s) and not at all on a slow link (data
    saver, an `effectiveType` under 4g, a `downlink` under 1.5 Mbps; iOS reports none of them, so an iPhone warms as before), and reads each
    body through so the cache is sure to hold the whole file whatever a browser does with a response nobody reads. Similar, awards,
    injuries, trends, adp-, proj- and claude- files are script tags with `fetchPriority = "low"`.
  - **Loading states**: `loadDays` streams each day file (`fetch` + `ReadableStream`, run as a blob script like a gzipped past season; a
    browser without streams takes the plain tag) and `daysProg` / `daysPct` / `daysNote` / `daysProgDraw` draw "Loading game-by-game data…
    37%" with a thin bar under the words — on the Leaderboard's count line, its empty note (over **twelve skeleton rows**, `li.row.skel`), a
    card's and home's notes — updated in place every 256 KB; the share needs the files' sizes, which `restamp()` (and the Mac's `stamp()`)
    write as `window.DRAFT_SIZES` in the build tag, so a local server shows the words alone. CSS: the block at the end of `styles.css`.
  - **Publishing**: `restamp()` versions the two folders and each `hist/lg/<y>.js`; `outputs()` lists the run's buckets and league files
    (mtime since the start); `publish.py` mirrors the three subfolders and versions them the same way; `sync_tools.py`'s `FILES` carries
    `tools/shard_career.py`. `ensureScript`'s value-free list has `c/`, `m/` and `lg/` (nothing to recompute when one lands). Checked:
    old `app.js` against new on nine players' pages (Judge, Yordan, Skenes, Verlander, Ohtani, Trout, Anthony, Horton, a minors-only
    hitter), every tab, every season-table view, Show minors and the Leaderboard with the xHR/FB column for 2026 and 2025, on a phone and a
    desktop — every cell's text, class, inline colour, SVG fill and title identical (scratch `pr2/eq.cjs`); the new code never asks for a
    whole file; the page check's 38 steps. A cold page on a throttled phone (12 Mbps, 4× CPU; scratch `pr2/perf3.cjs`): Judge's season
    table in 19.8 s → 7.0 s (its heat and leaders 19.8 → 7.5), Skenes 18.0 → 7.1, Yordan 19.4 → 7.1; the page's own download 6.2 → ~2.4 MB
    gzipped (data.js, the index and Similar are most of what's left).

* **Lineup slot and playing time (Sean, 28 Oct 2026, item 7 of the review's picks: "lineup slot & PA volume")**: **`tools/build_lineups.py`**
  (standard library; run by `cloud_daily.py` with each MLB build, non-fatal) reads every finished regular-season game of data.js's season from
  MLB's schedule and each game's box score — the starters by slot (`players.<id>.battingOrder` a multiple of 100 and not a substitute), the
  substitutes, the **bench** (the position players who didn't play, so a day on the roster counts) and each batter's plate appearances, plus
  the first pitcher listed on each side as its starter, whose hand comes from `people?personIds=` — and writes **`hist/lineups.js`**
  (`window.DRAFT_LINEUPS = {season, through, g: {team id: games}, p: {id: {ar, gs, pa, sl: [9], vl: [starts, roster games] vs LHP, vr, last:
  [15], tm}}}`, ~110 KB, 23 gzipped; 2026: 757 hitters, 199 with 100+ starts). Each game's box score is cached in `.cache/lineups/<season>/
  <gamePk>.json` and the hands in `hands.json`, so a daily run fetches only the new games (the first run ~55 s with 24 threads). **In
  `app.js`** (the block after the injured-list one — `luData` / `luReady` / `luEnsure` / `luOf` / `lineupLine`; `LINE_H` / `LINE_KEYS` beside
  `FANT_H`; `lineFill` before `fantFill`, the last step of every hitter `V()` beside `fantFill` / `hrfbFill`, refilled once the file lands —
  `v._lu` against `luReady()`): the file is value-free in `ensureScript`'s list and loaded on a hitter's page and when a lineup column shows
  (`colsFor`; the pool / rank keys carry its arrival through `hxKey`). **The columns** (Filters ▸ Stats ▸ *Playing time*, hitters, this
  season's full season only — a window, split, past season or level reads "–"): **Slot** (his mean lineup slot when he starts, lower = better),
  **Starts%** (starts over his games on the active roster), **PA/G** (plate appearances per roster game — bench days included, so it's the
  volume number), **Starts% vs LHP** and **vs RHP** (5+ roster games against that hand). **The card**: a line under the band's Summary on this
  season's MLB page (`.pblu`, CSS at the end of `styles.css`) — "Bats 2nd (93%) · Starts 158 of 162 roster games (98%) · 4.3 PA/G · vs LHP 93% ·
  vs RHP 99% · Last 15 – – 2 2 2 …" (a digit = started there, – = on the roster without starting, × = off the active roster; each item's tooltip
  says more), with a red **Platooned** chip when one side sits out (8+ roster games against each hand, the weak side ≤ 45% and the strong ≥ 75%;
  2026: 92 hitters with 40+ starts read platooned). Judge 2026: 68 roster games, 66 starts, 2nd 56% / 3rd 44%, the last nine off the roster.
  Full season whatever the card's filters (the file is the season's). Glossary entries `slot stpct patg lsp rsp`, `SHORT` labels. Checked headless
  on a phone and a desktop: the line on Yordan's, Judge's and a platooned hitter's pages, none on Skenes's; the columns fill and sort (Wood 4.61
  PA/G, slot 1.0); the Stats panel's group; the page check.

* **Workload, and the arsenal alerts (Sean, 28 Oct 2026, items 9 and 10 of the review's picks: "pitcher workload & velocity trend — FB velo by
  month, pitches & IP per start, went-6+ rate, IP vs last year / career high" and "in-season arsenal alerts — new pitch 5%+ in last 30 days, usage
  swing 10+, velo +1 on Movers' pitchers and the card")**:
  - **`tools/build_alerts.py`** (standard library; run by `cloud_daily.py` with each MLB build after `build_lineups.py`, non-fatal; under a second)
    reads this season's arsenal day file (`hist/ars-<season>.js`) and data.js's game days and writes **`hist/alerts.js`** (`window.DRAFT_ALERTS =
    {season, through, days: 30, from, p: {id: {n0, n1, fb: [type, velo before, velo in the window], al: [[kind, type, …]]}}}`, ~40 KB): for every
    pitcher his last 30 game days against the season before them — **new** (a type at 5%+ of his pitches in the window, 20+ thrown, under 2%
    before, 100+ pitches before), **gone** (5%+ before, under 1% in the window, 100+ pitches each side), **use** (a share moved 10+ points, 20+
    thrown, 100+ each side), **velo** (his primary fastball — four-seam / sinker / cutter, whichever he throws most — 1.0+ mph faster or slower,
    30+ each side). 27 Sep 2026: 565 pitchers with pitches in the window, 192 flagged (189 usage swings, 58 velocity moves, 30 dropped, 13 new).
  - **In `app.js`** (`alData` / `alReady` / `alEnsure` / `alOf` / `alertWords` / `alertChips`, after the lineup block; value-free in `ensureScript`):
    **Movers' pitchers** table has an **Arsenal** column of chips on a desktop (red a new pitch, grey a dropped one, navy a usage swing "slider
    22→35%", light blue a velocity move "FF +1.3"; the words in the tooltip) — `renderFlaws` asks for the file; a phone's table hasn't the room.
    The **Workload tab** (`BTABS_P` after Game Logs, `renderWorkTab`, CSS `.workbox` / `.alchip` at the end of `styles.css`) opens with the alerts
    in words ("Arsenal, last 30 game days: new sweeper (12% of his pitches) · slider 22% → 35%"), then from his day rows (the Game Logs' source;
    a past season's gzipped file loads on the tab): **Fastball velocity by month** (pitches, FB velo, the gap to his season coloured — ±2 mph spans
    the scale — and a Last 15 days row); **Starts** (pitches and innings a start, the share that went 6+ innings and 100+ pitches, then his last
    ten starts: date, days of rest, IP, pitches, FB velo against his season); **Relief** (outings in the last 7 / 14 / 30 days to data.js's
    `through`, pitches an outing, back-to-back days); **Innings** (this season's innings against last season's and his MLB career high from his
    career bucket, with a chip for a 30+ inning jump over the high — minor-league innings aren't counted). The full season of the card's season
    whatever its filters. Checked headless on a phone and a desktop: Skenes's, Mason Miller's, a flagged starter's and Ohtani's tabs, Skenes's 2025
    (the gzipped day file), Movers' pitchers with the chips; the page check.

* **Year over year (Sean, 28 Oct 2026, item 11 of the review's picks: "year-over-year tab — hitters: the build-up pieces this season vs last with
  the wOBA effect; pitchers: arsenal YoY per pitch")**: a **Year over year** tab on every card (`BTABS_H` / `BTABS_P`, `renderYoyTab(p, ref)` before
  `renderGameLogs`): the card's season against the one before it, full seasons, MLB regular seasons only — last season's file (`hist/mlb-<Y−1>.js`)
  loads on the tab. **A hitter**: *The pieces of his xwOBA* — K% and BB% (the build's halves), HBP, xHR/FB, his fly-ball share, the drivers' xBABIP,
  extra bases per hit — both years (his parks put back when the site's xwOBA carries them, as Movers does), the change, and **± wOBA**: the piece's
  new value swapped alone into his old set at this season's scale, in wOBA points (±20 fills the colour scale); *Everything else* carries the
  league's scale and the pieces' interplay so the column adds to the xwOBA change, and the xwOBA band row closes it. Then *The skills behind them*
  — Whiff%, Chase%, Z-Contact%, Zone% seen, Avg EV, EV90, bat speed, Barrel%, Hard-Hit%, FB EV, FB / LD Brl%, Pull FB%, FB / LD / GB / Popup%, GB /
  LD EV, GB Pull%, Oppo%, Sprint — each year's value with its percentile among that year's 300+ PA hitters, and the move in percentile points
  coloured by whether it helped him. **A pitcher**: the Spring tab's per-pitch tables with last season's row over this season's and the change
  (20+ pitches for a new pitch, 200+ in the season for a dropped one), the head's read of what moved (FB velo, Stuff+ / Pitching+, a new or dropped
  pitch, a usage swing). **The Spring tab's table code is `arsenalCompare(box, rows, o)`** now (rows: `{lab, q, c, pool, cls}` — a player object with
  `ctx.arsenal`, the consts its grades are against, the dataset its actual rates are ranked in; `o`: `newer`, `older`, `changeAt`, `minNew`,
  `minTot`, `season`), shared by both; the Spring tab's output is byte-identical to before (checked old `app.js` against new on Skenes's Spring tab).
  Checked headless on a phone and a desktop: Judge's and Skenes's tabs, a rookie's note; the page check.

* **vs Pitch type (Sean, 28 Oct 2026, item 12 of the review's picks: "hitters vs pitch type — wOBA / xwOBA / Whiff% vs fastballs 95+, breaking
  and offspeed, from the pitch data the build already reads. Finds the hitters who can't hit velocity (and the ones who don't care)")**: every
  pitch in one of four groups — **fastballs 95+** (four-seam, sinker / two-seam, cutter at 95 mph or more), **fastballs under 95**, **breaking**
  (slider, sweeper, slurve, curve, knuckle curve, slow curve, knuckleball), **offspeed** (changeup, splitter, forkball, screwball); a fastball with no
  velocity, a pitchout or an unknown type is in none — and a plate appearance counts toward the pitch that ended it, as Savant's splits do.
  **Build** (`tools/build_data.py`): `VS_FAST / VS_BREAK / VS_OFF / VS_GROUPS` (`f9 fu br of`); `pitch_flags` gives every pitch its group (`vg`) and
  per group the pitch-level flags, `pa_rows` the plate appearance's `wnum` / `wden` / `dnum` by the group of its last pitch, `daily()` sums both into
  **24 day fields appended to `HITTER_DAY`** (`VS_DAY`: per group `pit sw whf wnum wden dnum`; `VS_FLOAT` keeps the two decimals in `pack`), and
  `build_hitters` → **`ctx.vpt`** = `[[pitches, swings, whiffs, wOBA numerator, wOBA denominator, dnum]]` in `VS_GROUPS` order (`vs_pitch_ctx`;
  None on a file without the fields). The minors get it at a rescore (Gameday carries pitch types and speeds; `build_milb` runs the same
  `pitch_flags` / `daily`). Cost: on synthetic sums in every group `days-h.js` ran 16.6 → 21.5 MB raw, 4.0 → 5.1 gzipped; real rows carry more
  zeros, so expect less. **App**: `VS_G` (codes, column labels, row names), `VS_KEYS`, `vsPitchM(vpt, DI)` — wOBA on 10+ plate appearances, the
  batted-ball model's xwOBA on the same re-anchored by `dirFor` (the skills build can't be split by pitch, so it's the model's per PA, as Game Logs'
  is), Whiff% on 20+ swings — set on every hitter `V()` as **`f9woba f9xw f9whf fuwoba fuxw fuwhf brwoba brxw brwhf ofwoba ofxw ofwhf`** (the window
  branch's `ctx.vpt` from the day sums, so a date window or split follows; null where the file carries no sums); 12 `SIDE_H` defs (the pool ranks
  them), `LB_EXTRA_H`, `RESULT_KEYS` (wOBA / xwOBA), `SHORT` ("wOBA vs 95+", "Whiff% vs brk" …), glossary entries, Filters ▸ Stats group **Vs pitch
  type**. **The card tab** (`BTABS_H` after Batted Ball Quality, `renderVsPitchTab`): a B-Ref table — Pitch | Seen: # · Share | Swings: Sw · Whiff% |
  Plate appearances: PA · wOBA · xwOBA · **vs all** (that xwOBA minus his on every pitch, in points, coloured by sign, ±60 full) — the three rates
  filled by his percentile among the pool's qualifiers on the same rate, All pitches a band row, then the qualifiers' own rows ("League · …",
  PA-weighted by nature, muted) under a gap with the league's own gaps; a note under it. A file built before the fields says so ("arrives with the
  next build" / "a rescore brings them") and the columns read "–" — a `steps=mlb` run dispatched after the merge carries 2026, past seasons at a
  rescore. CSS: the "vs Pitch type" block at the end of `styles.css`. **Checked**: a synthetic Statcast frame through `pitch_flags` → `daily` →
  `vs_pitch_ctx` (every group's sums match a direct count, a no-velocity fastball is in no group, all-unknown pitch types build with no group, every
  row as long as the layout; scratch `pr6/synth_vs.py`); headless on copies of `data.js` / `days-h.js` with synthetic sums (`pr6/patch.py`): the tab on
  Judge's full season and in a Recent window off the Leaderboard's popup, the five columns and their sort, the Stats group, both layouts; the page check.

* **Bullpens (Sean, 28 Oct 2026, item 8 of the review's picks: "SV 5 / HD 2 are a quarter of a pitcher's points and the game logs already carry
  SV/HD/BS/SVO/GF per outing. Team by team: who got the save chances and high-leverage outings in the last 30 days, each arm's nERA / Pitching+ /
  xBB% beside the incumbent → job safe / at risk / next up. Closer turnover is the classic in-season edge")**: **Fantasy ▸ Bullpens** (`#bullpens`,
  mode `bullpens`, drawn in the Pitching+ board's standing card — every stylesheet rule that names `[data-mode="flaws"]` names `bullpens` too, 112
  of them, widened by script: 83 inside `:is()` lists, 29 `body[data-mode="flaws"]` compounds rewritten as `body:is(…)`; the parsed-rule count was the
  check, 3,852 before and after). `renderBullpens` / `bullpenRows(win)` in `app.js` (after `renderFlaws`; `BP_WINS`, `bpSet` in
  `draft2027.bullpens`): every reliever with a relief outing (`GS` 0) in the window from this season's official game logs (`fantasy.js`, `fGamesOf`;
  the window ends on the file's `through`, last 14 / 30 / 60 days or the full season) summed into SV · HD · BS · SVO · GF · G · IP, his season line's SV /
  HD / BS, and the site's full-season rates (`V(p).m` under `withWindow(NOWIN)` / `withSplit(NONE)`, coloured by his percentile in the RP pool —
  `pool("RP").stats`, `rankIn` for the unlisted), grouped by `p.team`. **Roles from the window**: the closer took the saves (then the save chances and
  games finished, then the season's saves), SU the next two by holds + saves, MID the rest; **the leash** from his share of the team's saves and his blown saves: Few chances (the team under two saves),
  Committee (nobody has half of three or more), At risk (two blown saves, or one with under three quarters of the team's saves), Job safe otherwise —
  on saves, not save chances, since a setup man's blown lead counts as a chance in MLB's bookkeeping and chances over-read a committee;
  **next up** = the other arm with the most holds + saves (the manager's own order), marked "stronger" when his nERA is 0.75+ under the closer's with a
  Pitching+ at least as good. **Two tables**: All teams — Tm · Closer · SV · SVO · BS · HD · IP · nERA · P+ · xBB% · Leash · Next up · HD · SVO · nERA · P+ ·
  xBB% (a phone: Tm · Closer · SV · BS · nERA · Leash · Next up · nERA), ordered At risk first (committee, at risk, few chances, safe, then by team) or By
  team; one team through the Team pill — Pitcher · Role | the window's G · IP · SV · HD · BS · SVO · GF | the season's SV · HD · BS | nERA · K-BB% · Whiff% ·
  xBB% · P+. The IL badge rides on a name; a name opens his page as the popup (`POP_MODES`); the explanation folds under the title as on Movers. The
  Fantasy ▾ menu lists it after Fantasy leaderboard (`NAV_GROUPS`, `readMode`, `renderNow`, `listMode`, `BACK_MODES` / `BACK_LABEL`, the title map).
  The leash chips' CSS at the end of `styles.css` (`.bpchip`). The page check has a `bullpens` step (the overview's teams, the Yankees' pen through the
  pill, a name's popup, back). Off-season the window is the last days of the season, as Movers' is.

* **The park what-if and the winter's moves (Sean, 28 Oct 2026, item 15 of the review's picks: "a park picker on the xwOBA tab ('Goodman at
  Petco: .354 → .33x', from the park cells by batter side), plus a light twice-monthly transactions pull so a signed or traded player's team and
  park update over the winter (today his team freezes at Sep 27 until the builds restart in February)")**: (1) **Park what-if** — a third table on
  the xwOBA tab (`parkWhatIf(p, v)` after `wobaBuildUp`; an MLB regular season with park numbers, the parks table loaded on demand): every park in
  `hist/parks.js`, best first — the park's residuals for his side of the plate (`parkFac`: HR per fly ball and BABIP in points, bases per hit, K%
  and BB% per PA; a switch hitter 0.7 left / 0.3 right) and **There** = his xwOBA with half his plate appearances at that park and the rest at a
  neutral one (`twRaw` on `talentCore`'s pieces with the residuals at half weight — the same arithmetic as `rawPk`, × `L.scale`), filled by its
  place among the 30, and **vs now** against the xwOBA the site shows him at (signed, coloured by sign, ±40 full); his club's park is tagged "his
  park" (or "new club" after a winter move, with "left" on the one he came from). A note under it says a move reads at about half the park's own
  number. (2) **The winter's moves** — `tools/build_offseason.py moves` (and `check` reports it; the twice-monthly "Off-season data check" runs
  what's out): MLB's transaction log from the day after `data.js`'s last game — a player of this season's `data.js` signed as a free agent (SFA,
  "(minors deal)" on a minor-league contract), traded (TR) or claimed (CLW) to a club other than the one `data.js` has him on, his latest kept; one
  who elected free agency or was released (DFA / REL) with no club — written as **`hist/moves.js`** (`window.DRAFT_MOVES = {asOf, since, season,
  p: {id: {tm, kind, date, from, desc}}}`; 28 Oct 2026: 6 players, one signing). In `app.js`: loaded beside the injuries when the build map lists it
  (value-free in `ensureScript`), **`applyMoves()`** (at the top of the render, once per file) puts the new club on `p.team` (the season's club as
  `p.team0`) so the lists' Tm, his page, the Bullpens and the what-if's tags follow, and `bioStrip` adds the move to his page's bio line
  (`.pbmove`: "Signed by Diamondbacks from FA · Oct 12", the log's line in the tooltip); a free agent keeps the club he left with the note.
  `V()`, the pools and the day rows don't read the team, so nothing else moves; `hist/home.js` carries the build's team strings.
  **1 Nov 2026**: the off-season check's `moves` rewrote the file — 163 players since 28 Sep (7 to a new club: two minors signings, three
  waiver claims, two trades; 156 free agents / releases). A trade now reads "Traded to Tigers from BOS" (`moveWords`; "by" for signings and claims).
  **18 Dec 2026**: 332 players (202 to a new club).
  **16 Nov 2026**: 193 players (10 to a new club, 183 free agents / releases).

* **The service worker (Sean, 28 Oct 2026, item 20 of the review's picks: "Instant opens. A service worker caching the app, data.js and the hist
  files — the home-screen app would open offline and instantly, and the build.json reload already handles staleness")**: **`sw.js`** at the
  root (one cache, `seans-site-v1`; `KEEP` 160 entries), registered by `registerSW()` in `app.js` at boot (after `watchBuild`) on a `*.github.io`
  host only — a local server has no need of it, and a worker there would hide an edit until it refetched — or anywhere with `?sw=1` on the
  address (the test's way), `updateViaCache: "none"` so the browser checks the worker's own file past the HTTP cache. Same-origin GETs only:
  a **versioned** file (`?v=…` — every script, stylesheet, data and hist file the build map stamps, a day file's stream and a gzipped past season
  included) is cache first, fetched on a miss and kept; **the page** (`index.html`, with or without the `?b=` a build reload adds) is network first
  with the cached copy as the offline fallback, so the home-screen app opens offline on the last page it saw and a reload after a publish gets the
  new stamps (new stamps are new URLs to the worker, which is what keeps it fresh — `build.json` itself passes straight through, as does MLB's API
  and the fonts); the cache keeps one copy a file (a new build's stamp retires the old one — a day file is 12-17 MB) and the newest `KEEP` entries of the rest,
  and a copy that won't fit (iOS's quota) is just not kept. `tools/headless.cjs` opens every test context with `serviceWorkers: "block"` (a test routes requests;
  a worker would answer from its cache); `sw.js` is in `cloud_daily.py`'s and `publish.py`'s `TOP` (versioned in the build map, unused) and in
  `sync_tools.py`'s `FILES`. **Checked** (scratch `pr8/sw.cjs`, a local server with `?sw=1`, phone and desktop): the worker registers and controls
  the second load, the Leaderboard's files are in the cache (index.html, app.js, styles.css, themes.js, defaults.js, data.js, injuries, moves,
  the index), and offline the Leaderboard reloads with its rows and Judge's page with its season table; without the flag nothing registers on
  localhost; the page check's 40 steps. The live site's registration is checked after the merge the same way, offline reload included.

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

* **A bottom bar on the phone (Sean, 29 Oct 2026, after the redesign canvas: "replace the menu button up top with instead a bottom like bar that has
  all the different pages there instead and just have one search button up top to search for player cards")**: on a phone the pages are a bar fixed
  along the foot of the screen — Home · Leaders · Pitching+ · Movers · Fantasy · Settings, an icon over a word each, on the header's blue with the
  red stripe over it, the current page a white tile — and the header is the search box alone; the ☰ Menu and its grid of buttons are gone from the
  phone (the code stays, the CSS hides it). **Fantasy** opens a sheet over the bar with its five pages (Rankings · Fantasy leaderboard · Bullpens ·
  Mock draft · Scoring settings), shut by a pick, a page change, a tap elsewhere or Escape. Built in `app.js` right after the Menu button (index.html
  doesn't round-trip): `nav.pbar` + `ul#pbarsheet` appended to body, each tab carrying the header's `data-mode` (`home`, `leaderboard`, `pitches`,
  `flaws`, `draftmode`, `settings`) so `renderChrome` lights it the way it lights the header's words (its selector is `.modes [data-mode], .pbar
  [data-mode]` now; the sheet's links get `aria-current` like the header menu's). **`--pbar-h`** (56px + the iPhone's home-bar inset) is what
  everything that used to stop above the inset stops above now: body's padding, the standing list cards (`main.wrap` height, 10px over the bar),
  `.board-scroll`, the popup card's panel, the Filters dropdown's height, the auction sheet, and the player page's and popup's `.pbelow2` — the block
  at the end of `styles.css` (31 roots, over every earlier inset rule). A desktop is untouched (`display: none` off `[data-view="mobile"]`). The
  page check has a "phone bar" step (six tabs, the sheet, Bullpens from it, the tab lit; hidden on a desktop). Headless at 390 × 844: header 49px,
  the list card 59 → 778 over the bar at 788, the player page's tab strip ends 16px above it.

* **The phone bar in the At Bat app's dress (Sean, 29 Oct 2026, from a screenshot of the MLB At Bat app's tab bar: "Can you make the bottom bar
  be like it is on the mlb at bat app")**: `.pbar` is a floating pill — fixed 16px in from each side, `--pbar-off` (8px + 40% of the home-bar
  inset, ~22px on an iPhone, where At Bat's sits) above the bottom, 62px tall (`--pbar-ph`), `border-radius: 999px`, frosted
  (`backdrop-filter: saturate(180%) blur(22px)` over a 90% light grey) with a soft shadow and no rule; each tab an icon (23px, 1.7 stroke) over a
  10.5px word in `--body`, the current page (or the open Fantasy button) a darker capsule (`--pbar-sel`, ink at 10%) with a 2.3 stroke and a 700
  word; the Fantasy sheet is a 270px frosted menu with 18px corners hung over its tab (hairlines between the five pages, the current one bold on
  the capsule tint). **The colours are the bar's own tokens** (`--pbar-bg / ink / sel / sheet / hair / shadow` on `:root[data-view="mobile"]`) —
  At Bat's bar is neutral whatever the team — with dark values under `prefers-color-scheme: dark` (`:not([data-theme="light"])`) and
  `[data-theme="dark"]`, the way `themes.js` resolves the theme (an explicit pick sets `data-theme`, system leaves it). `--pbar-h` (what the list
  cards, body, the popup, the player page's tab section and the Filters dropdown keep clear) = the pill + its offset + 8px. The blue band with the
  white tile of the entry above is history. Checked headless on a phone in light and dark mode (the pill 16-374 × 774-836 at 390 × 844, the
  Leaders capsule, the Fantasy menu over its tab) and on a desktop (unchanged); the page check's 42 steps.

* **Search from the bar; no header on a phone (Sean, 29 Oct 2026: "Also make the search bar a button on that bottom bar that when you hit it
  brings up a search bar. That way we don't have the big search bar at the top the entire time")**: the bar's seventh tab is **Search** (`.psbtn`,
  a magnifier; the pill is 12px in from each side and the words 10px so seven fit — "Pitching+" is 40px in a 49px tab at 390 wide). On a phone
  `header.top` is `display: none` (it held only the search box since the bar came), so `--header-h` is 0 (`setTb` measures it) and every page
  starts at the top of the screen — the list cards 10px down, the player page's sticky bar at 0. `pSearch(on)` (a top-level function in `app.js`
  before the bar block) toggles **`body.psearchon`**: the header shows fixed over the page (z 85) with Cancel beside the box (`button.pscancel`,
  built in the bar block, appended to the header, shown only in that state), `.psbg` (a sheet in the page's surface, z 79 — under the bar's 80,
  so the bar stays) covers the page, and `#glist` is a fixed full-width list from the header's foot to the bar (`top: var(--header-h)`,
  `bottom: var(--pbar-h)`, hairlines between hits, 16px names); opening focuses the box inside the tap (iOS brings the keyboard up only then) and
  shows the recent players as before. A pick (`renderGlobalSearch`'s onPick), Cancel, the tab again, Escape, a tap on the sheet or a hash change
  closes it (`pSearch(false)` clears the box and the list). The Search capsule lights while it's open (`aria-expanded`, the Fantasy button's
  rule). A desktop keeps its header and never shows Cancel or the sheet (`:not([data-view="mobile"])` hides both). The page check's phone-bar
  step counts seven tabs, opens the search from the tab, types Judge and picks him, and its "search from a scrolled page" step opens the box
  from the bar on a phone. Headless at 390 × 844: the header 0-59 while searching, the list 59-766, `--header-h` 0px otherwise, the Leaderboard
  card 10 → 756; dark mode the same; a desktop untouched.

* **The bar in the scheme's colour (Sean, 29 Oct 2026, of the frosted grey pill: "Could you make it so it is the blue color and not the white, and on
  other themes it is the main color")**: the pill is solid `--band2` (the scheme's band: Carolina blue on Titans, the green on Jets, mint on Jets ·
  Mint, Titans blue on Jets · Titans blue, near-black on Warm), the same colour as the header and the tables' column-name bands, with the site's white
  type on it, and the current page (or the open Fantasy / Search tab) a capsule in the scheme's deep ink with white type, as the card's picked tab is.
  **Three tokens picked by contrast in `themes.js`'s `apply()`**, beside `--band2-ink`: `--band2-type` (white on the band, else the light ink where
  white can't read — Warm's near-white dark band), `--band2-sel` / `--band2-sel-ink` (the light ink with white type where that ink reads on the band
  at 2:1 — navy on Carolina blue, a deep green on mint — else a white capsule with the ink's type: Jets and UNC navy, whose ink is their band, Warm's
  near-black band, purple). The bar's own tokens in `styles.css` read them (`--pbar-bg / ink / sel / sel-ink`), so a scheme never needs a rule of its
  own; the dark blocks keep only a deeper shadow, and the frosted blur is gone (nothing shows through a solid pill). The Fantasy menu is the page's
  own dropdown colours (`--surface`, `--ink`, a 12% ink hairline, the current page on `--accent-wash`) — `--pop` was tried first and is not a readable
  ground on UNC navy or Clemson. Checked headless on nine schemes, light and dark (scratch `pbar/shots4.cjs`: the pill's, a tab's and the capsule's
  computed colours, the menu's), and the quick page check. Found alongside, not changed: Warm's dark mode draws the Leaderboard's column names white on
  its near-white band.

* **Pitchers on Movers the hitters' way (Sean, 29 Oct 2026: "for hitters you sort everything by the delta of their season xwoba by what their xwoba
  would be if the stat that moved held all season can you do the same thing for pitchers with their nERA")**: `pitchMovers(winId)` is rebuilt on
  **nERA's own pieces** — K%, BB%, GB% and Popup% (the shares of his balls in play; the air balls are what's left, his HBP as it was) — on his full
  season (`PM.minIP` 40), each re-read over the window (10 IP in 30 days, scaled 5-25), and **If it held** = his season nERA rebuilt with only that
  piece at the window's value: `neraCounts(c, nb, o)` is nERA's own arithmetic on its own sums (a strikeout or a walk in place of a ball in play
  with the mix kept, a ground ball or popup in place of an air ball), `seasonNb(p)` sums them from his day rows (every row, as V() sums a window:
  the wOBA numerator less the balls in play and the reached-on strikeouts is the walks and HBP at their value), so the base is the stored nERA to
  the cent; a stored line (This season vs last's base, last season's file) is rebuilt from its rates by `nbOf` — a few hundredths off for a
  reliever with many intentional walks or truncated plate appearances (bf against the corrected denominator) — and the Δ is taken within that
  rebuild, If it held = the stored nERA less it. The row's **Stat** is the piece that lowers it most, `PM.gain` 0.15+ runs (≈ the hitters' 5
  wOBA points), ranked by the drop; **Credible** = the piece's reliability at the window's batters faced — `PM_K` K% 143, BB% 261, GB% 106,
  Popup% 259 BF, from the between-season covariance over every consecutive pair of 100+ BF pitcher-seasons 2020-26 (scratch `pmov/pmk.js`: K%
  repeats at r .65, GB% .71, BB% and Popup% .50; the method gives KREL's K% within a dozen BF) — with last season's value of the piece as the
  witness (past the midpoint of the move → halfway to certain, the far side → × 0.7), as the hitters' side. **The page**: Rk · Pitcher · Tm · Role
  | The move: Stat · Season · window · IP · Credible | nERA: Season · If it held (coloured among the season's 100+ IP pitchers) · Δ | Arsenal; a
  phone Rk · Pitcher · Move ("K% 26.2 → 40.4") · Cred · nERA · If held · Δ; the Order pill Biggest Δ nERA / Most credible; the count "203 of 247
  pitchers with a stat that moved"; a name still opens his page on the window's Game Logs. **Home's** Movers card: "Pitchers · a stat that moved"
  (Player · Move · nERA · If held · Δ), `homeLive().pmovers` = `{id, mv, nera, held, gain}`, `HOME_V` 3 and `hist/home.js` rebuilt here with
  `tools/build_home.cjs` (October: the daily run rebuilds it only after a regular-season MLB build). The 23 Oct version (his window nERA against
  his season before it, K-BB% and FB velo beside it) is history. Checked: the page's rows against an independent recomputation from the day rows
  (scratch `pmov/indep.js`: the same 203 rows, Ginkel K% 26.2 → 40.4 on 12.1 IP, 3.48 → 1.84, −1.64; Wacha Popup% 9.8 → 22.0, 4.30 → 2.90),
  This season vs last (Cavalli K% 18.3 → 28.3, 2025's 3.91 → 2.87), the popup, home's card on both layouts, the full page check.

* **The phone bar in the App Store's glass (Sean, 29 Oct 2026, from a screenshot of the iOS 26 App Store's tab bar — Today · Games · Apps · Arcade ·
  Search on a translucent pill, the content showing through, Search in a lighter capsule: "Ok let's actually make it exactly like the app stores is
  here")**: the solid band-colour pill of the same day is history; the bar is Liquid Glass, measured off his screenshot (sampled with a headless canvas,
  PIL being broken here — 1184 × 2576, the pill x 60-1124 and y 2332-2512, so 20pt in from each side, 61pt tall, 21pt above the screen's bottom; the
  selected capsule inset ~3.5pt; the glass over white #f2f2f4, over the blue tile a brighter blue; the surroundings dimmed to #bcbcbc at the foot of
  the screen and clear ~30pt above the pill; the unselected glyphs near-black tinted by the content behind, the selected one the app's blue).
  - **The pill** (`.pbar`, the block at the end of `styles.css`): `left / right: 20px`, 60px tall (`--pbar-ph`), `--pbar-off` = 62% of the home-bar
    inset (8px at least; ~21px on an iPhone), `padding: 4px`; `background` a grey-white wash at 46% (`--pbar-glass`) over `backdrop-filter: blur(20px)
    saturate(1.7) brightness(1.05)` (`--pbar-filter`; dark mode a dark grey at 52%, no brightening), inset rims (white .8 along the top, .34 along the
    bottom), a half-pixel white edge and the soft shadow. Over his screenshot's tile colours (a test overlay) the glass reads a lighter, brighter blue
    and orange as his does.
  - **The tabs**: seven in the pill (Search stays the last, inside it, as the App Store's is), filled icons (`I` in `app.js`'s bar block — house, bars,
    a target, a trend arrow, a trophy, a gear, SF Symbols' manner; Search the one stroked glyph) 26px over 11px / 600 words (`--body`, −.01em; every
    word fits a 49px tab at 390 wide, "Pitching+" at 44), both in `--ink` (navy on Titans, green on Jets, near-white in dark mode). The current page
    (or the open Fantasy / Search tab) is a whiter glass capsule (white at 58%, a 1px white ring at 72%, a faint shadow; dark mode white at 14%) with its
    icon and word in `--accent-2-text` (Titans' #2f6fb3 — the App Store's tinted tab); while the search is open only Search is lit. The tab rules carry
    `:not(#p1)` — the 10 Oct "every button is square" rule's `:is()` holds `#gq`, so an id's weight, and the Search button had drawn square.
  - **The scroll-edge dim** (`.pbarfade`, appended before the bar): fixed over the bottom of the screen, `pointer-events: none`, 26% black (40% in
    dark mode) with a 6px backdrop blur, masked to full from the bottom up to 30px above the pill's bottom and out ~34px above the pill, z-index 78 —
    under the search's sheet (79), so the search list isn't dimmed. On the player page and home the content scrolls under the glass and fades beneath
    it; on a standing-card page (the card ends 10px above the pill) it's a grey gradient over the ground, as the App Store's is over a white page.
  - **The Fantasy menu** is a glass sheet too (white at 88% / dark grey at 90% over `blur(24px) saturate(1.6)`, 22px corners, 17px regular rows with
    hairlines, the current page in 600 on a faint tint), 20px from the right edge over its tab.
  - `--band2-type` / `--band2-sel` / `--band2-sel-ink` stay set by `themes.js`, unused. Checked headless at 390 × 844: Titans light and dark, Jets,
    Warm (the Leaderboard, home scrolled, Judge's page scrolled so the table passes under the bar, the menu, the search), no script errors; the quick
    and full page checks.

* **Leaders is one tab with a menu (Sean, 29 Oct 2026: "Collapse the leaders, movers, and pitching+ into one called leaders on the bottom bar and make
  it a drop down that allows you to select one of those three just like how fantasy is")**: the phone bar is **Home · Leaders · Fantasy · Settings ·
  Search** — five tabs (~68px each at 390 wide, the words unchanged at 11px). **Leaders** is a button like Fantasy's (`data-mode="leaderboard"`,
  `aria-controls="pbarsheet-leaders"`, the bars icon) that opens a glass sheet with **Leaderboard · Pitching+ · Movers**; the bar block in `app.js`
  builds both sheets through one `mkSheet(id, items)` (a link may carry `data-mode` — Movers' hash is `#movers` but its mode is `flaws`, so a hash
  match could never light it), `setSheet(k, on)` closes the other sheet when one opens, and `place(k)` centres the open sheet over its tab, kept
  20px inside the screen (so Leaders' sits at the left edge, Fantasy's over the middle; re-placed on resize). The Search tab, a hash change, a tap
  outside or Escape close whichever is open. **Lighting** (`renderChrome`): the Leaders tab carries `data-modes="leaderboard pitches flaws"` and a bar
  tab lights when the page's group is any of its modes; a sheet link with `data-mode` lights when it is the page's mode or group (`#leaderboard` lights
  for `trending` too), the Fantasy links by their hash as before. The page check's phone-bar step opens Leaders' sheet (three links, inside the
  screen, above the pill), picks Movers (the Leaders tab and the Movers link lit), reopens it and opens Fantasy's (Leaders' closes), then Bullpens as
  before. Headless at 390 × 844, Titans light / dark and Jets: Leaders' sheet 20-280px, Fantasy's 65-325 over its tab at 161-229, Pitching+ and the
  Leaderboard light the Leaders tab, home lights only Home; a desktop hides the bar, both sheets and the fade.

* **One Leaders bar (Sean, 29 Oct 2026: "could you make it so on mobile the up top bar with position stats splits dates table format on the
  leaders page is centered. and make it so there is one more button in that bar up top that has the drop down for leaderboard pitching+ and
  movers. And make it so the pitching+ and movers tables are exactly the same format wise as the leaders page so this all works. and make it so
  with that bar if the buttons dont all fit it has an internal scroll")**: the Leaderboard, the Pitching+ board and Movers wear one chrome —
  `LEADERS_PAGES` / `pagePick` / `barPick` / `leadersChrome` in `app.js` (after `viewBar`), the "Leaders pages share one bar" block at the end
  of `styles.css`. **The bar** (`.sbviews.lbviews`) leads with a **page picker** (`.pgpick`: the page's name and a chevron, a hairline divider
  after it; its list — Leaderboard · Pitching+ · Movers — is the dropdowns' `.ddmenu`, a pick sets the hash) and then the page's own buttons:
  the Leaderboard's dropdown pages as before (`renderToolButtons` prepends the picker); the **Pitching+ board's** Pitch · Throws · Role ·
  Minimum · Colour (· Games while a spring file exists) as `barPick`s (`data-pick`), each opening its list under itself and marked `.set` (the
  red dot) when it has something in effect — the pills, and the phone's one-button Filters panel of 20 Oct 2026 (`pbOpen`, `.pbfph` /
  `.pbfpanel`), are gone; **Movers'** Position · Window · Order the same way (the pills and the "Hitting Movers" / "Pitching Movers" heading
  are gone). **The line under it** (`.pgline`, `#lbtitle`'s dress — the count in 600 ink, the sort in muted type, the red rule) says what's
  listed and what's in effect: "1991 pitches · 2026 · 100+ pitches · SP" / "by Pitching+" on the board, "32 hitters · 106 elite with a flaw ·
  last 30 days" / "by Δ xwOBA if it held" on Movers (a phone drops the elite count), with the folded explanation's link at its right
  (`foldNote`, shared; the board's long note folds there too — `pbNoteOpen` — so a phone keeps its rows). Both pages draw inside a
  `.flawpage` (the board's is `.pbpage`), so the Movers layout rules carry `[data-mode="pitches"]` now: on a desktop the page is
  `fit-content`, centred, at least 1020px, the bar at the left and the frame the table's width; on a phone no white card round the page
  (`main.wrap` transparent, `#pitchboard` unpadded), the bar centred in its row 10px under the top, the line and the framed table 12px in —
  the Leaderboard's pixels exactly (row 10-62, line 64-88, table from 96, 18-372 at 390 wide, checked headless). **Centred and scrolling**: a
  phone's `#pagertop` no longer scrolls as a whole; it centres `.tbtns`, which shrinks to the screen (`flex: 0 1 auto; min-width: 0`), and the
  bar inside it (`overflow-x: auto`, no scrollbar; a scroll container's automatic minimum width is 0, which is what lets it shrink) scrolls
  its buttons when they don't fit — the Leaderboard's six (478px) and the board's seven (503px) do at 390 wide, Movers' four (308px) fit. A
  desktop keeps the bar at the left and scrolls it only when the window is narrower than the buttons (`scrollbar-width: thin`). An open
  button is filled like a pressed one (`.sbview.ddon`). The page check's "pitching+ board" step picks Role → SP through the bar and travels
  Pitching+ → Leaderboard → Pitching+ through the picker; the Movers step picks the position through `[data-pick="pos"]`. Bullpens (a
  Fantasy page) keeps its pills until the Fantasy bar (next).

* **The Fantasy pages share the bar; the draft room is a popup (Sean, 29 Oct 2026: "And then with the fantasy page do kind of the same thing.
  Add one bar up top to that which allows you to switch between the different fantasy pages and options (for the mock draft, when that is
  selected make it so it brings up a button that gives you the option to enter the draft room which is then its own pop up window type thing
  which you can exit out of to get back to the fantasy page")**: `pagePick(cur, pages)` / `leadersChrome(mode, buttons, pages)` take a page
  list now, and **`FANTASY_PAGES`** = Rankings (`#rankings`; Draft mode is its mode) · Fantasy leaderboard (`#fantasy/leaders`; Recent is its
  view) · Bullpens · Mock draft · Scoring settings (`#fantasy/settings`, key `fsettings`). **Rankings / Draft mode**: `renderToolButtons`' board
  branch draws the bar in `#pagertop`'s `.tbtns` — the picker, then the one Filters button (`data-panel="grp"`, its dropdown keeps the tabs,
  `.on` while open, `.set` when a split, date or name filter is doing work, the position on its label as before); `#ranktools` / `#drafttools`
  keep their rows. **The Fantasy leaderboard** (`renderFantasy`): the bar is `#fboard`'s first row — the picker, then **Position** (the hitters'
  positions and the pitchers' roles under headings, as Movers'; a pick sets `f.grp` / `f.pos`), **Scoring** (the presets, `fstore.current`),
  **Season** (`FYEARS`), **Window** (Full season / Recent games = `#fantasy/leaders` / `trending`) and **Filters** (`f.fopen`: the fold under the
  bar keeps the name search, the dates or the recent window, hand, home / away and the minimum; `.set` when any is in effect) — the page pill,
  the Season | Recent switch and the Filters ▾ button that rode in the pager's bar are gone (`box._fbar` is null; `renderFTable` appends the
  pager only when it has something in it), and the Scoring / Season / Hitters · Pitchers / position controls left the fold for the bar. The
  Scoring settings view draws the picker alone over `renderFSettings`. **Bullpens** is Movers' chrome: the picker, Team · Window · Order
  (marked when set), the count line ("30 teams · 17 closers at risk or shared · last 30 days", the description in the muted span on a desktop),
  the explanation folded (`foldNote`, `bpNoteOpen`); its pills and "Bullpens" heading are gone. **The Mock draft** (`renderMock`): the page is
  the bar (the picker, and **Enter the draft room** while a draft exists — `.sbview.mkenter`) over the setup form (no draft) or a card
  (`mkDrawPage`, `.mkset.mkcard`: "Mock draft in progress" / "Draft complete", the type, teams, roster spots and where it stands — round and pick,
  or sold — "paused", then Enter the draft room / See the results and End this draft / New mock draft). **The room** (`mkDraw`) draws into
  **`#mkroom`**, a fixed popup in the player popup's frame (desktop `inset: 24px 0`, `min(1180px, 100vw − 48px)`; a phone the whole screen above
  the bar, `--pbar-h`) over a dark backdrop (`.mkroombg`), with a × in its corner (`.mkx`); `mkRoom` says it's up, `mkRoomEl` / `mkRoomSync` /
  `mkEnter` / `mkLeave` beside `mkUI`. Start draft opens it (`mkStart` sets `mkRoom`); ×, the backdrop, Escape (the global keydown) or another
  page (the hashchange handler, `renderNow` for any other mode) leave it, and **leaving pauses the draft** — `mkTick` pauses when the room is
  closed as it did when the page was left, and `renderMock` marks a draft the room isn't open on paused, so the room reopens on its Resume
  button ("comes back paused", as before); `mkDraw` returns unless the room is up. The 12 `#pitchboard .mk…` table rules and `#pitchboard >
  .mkset` carry `:is(#pitchboard, #mkroom)`. **CSS**: the "Fantasy pages share the bar" block at the end of `styles.css` (the `.pgrow` / `.pgline`
  rules widened to `:is(#pitchboard, #fboard)`, the phone's no-card rules to `bullpens` / `mock`, so Bullpens' table sits at the Leaderboard's
  18-372 from 96; the Fantasy leaderboard's bar row at 11-63 on a phone, its table from 64). The page check: the Fantasy step picks Window →
  Recent games and back and travels to Scoring settings and back through the picker; Bullpens picks the team through `[data-pick="team"]`; the
  Mock draft step starts a draft (the room up, its ×), leaves, re-enters, Escapes, ends it (`pg.on("dialog")` accepts the confirm) and clears
  the saved draft. Checked headless on both layouts: Rankings, the Fantasy leaderboard (SP through Position, the fold), Scoring settings,
  Bullpens, the Mock draft's setup → room → page → room → setup, the picker to Rankings.

* **The playing-time block (Sean, 29 Oct 2026: "on the player page i really like the new addition to the header where it shows their avg
  batting spot, how often they start vs lefties and righties and how many starts vs rosterable games they have. but it feels very jumbled and
  just thrown on there, can we make it so that it is organized and easy to digest")**: `lineupLine(p)` builds a **second Summary** under the
  first, in its dress (`.pbsum.pblu`: the `.pbsrow` grid with a label column, small labels over values) — a head row "Playing time" · **Bats** ·
  **Starts** · **PA/G** · **vs LHP** · **vs RHP** · **Last 15** and a value row (the season in the label column) whose cells (`.pbsv.pblcell`) are the
  headline number in the band's condensed 700 (`.pbsvv`) over a small line of detail (`.pbsvs`): "2nd" / "56% · 3rd 44%", "97%" / "66 of 68
  roster games", "4.2" / "per roster game", "100%" / "20 of 20 starts", "96%" / "46 of 48 starts"; a platooned side shows the red **Platooned**
  chip (`.pbplat`) in place of its detail and reads lighter (`.pbweak`); the **Last 15** strip (`.pblast`: the slot he started in, – on the roster
  without starting, × off it) is the last cell on a desktop and **a row of its own on a phone** (`.pblastrow`, under a faint rule), where the
  five cells share the width. The tooltips are the old line's. The run of fragments with dots between them (`.pbit` / `.pbdot`, 28 Oct 2026) is
  history, its CSS replaced by the block at the end of `styles.css` (20 roots over the band's `.pbsrow` rules; the block is `flex: 0 0 auto`,
  since the band is a flex column and a shrinking item had collapsed it to 7px on a phone). Judge: band 153 → 195px on a desktop, 176 → ~205 on a
  phone, for a block that reads at a glance.

* **The bar stays put; the bottom bar's dropdowns gone; the Leaders tables one size (Sean, 29 Oct 2026: "get rid of the drop down on leaders and
  fantasy on the bottom bar and make it so the top bar on each page that has the drop down for each option does not move no matter which portion
  of leaders or fantasy is selected. and make sure on the leaders page whether it is movers leaders or pitching+ the tables have the exact same
  dimensions as the leaders page table does")**: (1) **the phone bar's Leaders and Fantasy tabs are plain links** — each goes to the page last
  open in its group (the Leaderboard, Pitching+ or Movers; Rankings, the Fantasy leaderboard, Bullpens, the Mock draft or Scoring settings),
  remembered per device (`LAST_PAGE` / `noteLastPage()` in `app.js`, `draft2027.lastpage`, the Leaderboard and Rankings until a page is visited;
  `renderChrome` sets the two hrefs each draw) — the sheets (`mkSheet` / `setSheet`, `.pbarsheet`, the `--pbar-sheet*` tokens) are gone; the
  bar at the top of those pages is where one is swapped for another. (2) **One column on every Leaders and Fantasy page**, the bar left-aligned
  at its top (`justify-content: flex-start` on `#pagertop` / `.pgrow`; centred, a shorter bar had started further right), so the bar's left edge
  and top are the same pixels on all eight — a desktop's `--lbcol` 1020px centred (x 140, y 87 at 1300 wide), a phone's 14px in and 14px down —
  and **the page picker is as wide as the longest page name of its group**: the other names sit under the shown one in one grid cell, invisible
  (`.pgname > .pgcur / .pgghost` in `pagePick`; a test reads `.pgcur`), so the chevron and the buttons after it don't move either. **Desktop**:
  `body.brlb #board` is `min(100%, var(--lbcol))` (was fit-content) and `#bscroll` fills it — `body.brlb .grid`'s name track is
  `minmax(var(--namew), 1fr)` with `min-width: 100%`, so the Leaderboard's table stretches to the column and its name column takes the room; the
  `.flawpage` of the Pitching+ board / Movers / Bullpens is the same fixed width; the Leaderboard's `#bscroll` ends 10px over the wrap's foot
  like theirs, so **the three Leaders frames are 140-1160 × 175-872**; the card pages (`body.boardon`, Fantasy) draw `main.wrap` at the column
  plus 12px of padding (1046 wide, 6px under the header, so the bar's top is still 87). **Phone**: no white card round Rankings / Draft mode or
  the Fantasy pages either (the Leaders pages lost theirs on 29 Oct), their frames 12px in like the Leaderboard's. (3) **The Leaderboard's
  note folds** behind "More about these numbers" on the count line (`foldNote({ line: tt }, lbNoteText(), …)` in `renderColheadIn`, `.fxnote.lbfold`
  after `#lbtitle`; the stale one is removed on every draw — it had stayed on, and shown, when Rankings took the same `#board`) instead of sitting
  under the table in `#notes`, which had made its frame shorter than the board's and Movers'. (4) **Rankings' list row rides under the bar**:
  `renderSetBar` puts `#setrow` (with `#ranktools` inside `#setbar`) right after `#pagertop` in `#board` on Rankings and back in the toolbar off
  it; the toolbar over the board is hidden under `body.boardon`; the board's count moves to the title line like the Leaderboard's (`renderPager`
  under `onePage() || boardOn()`) and the line's h2 ("Hitting Rankings") is gone — the picker names the page. The page check's phone-bar step
  clicks the two tabs and watches the remembered page, and a full-check step, "the bar in one spot", visits the nine pages and requires the bar's
  left / top equal, the picker's width equal within a group and the three Leaders frames' four edges equal. CSS: the block at the end of
  `styles.css` (33 roots).

* **Cleveland (Sean, 29 Oct 2026: "can you make a color theme that is the old cleveland indians maroon navy and cream white colors")**: a
  scheme in Settings ▸ Appearance ▸ Colour scheme, after Jets · Mint, per device (Titans stays the site default). `cleveland` in `themes.js`,
  built in the Titans scheme's full token shape (the warm pass's tokens included), not flat — the outlines stay: **light** a cream ground
  `#f4ecdc` with cream cards `#fbf6ea` / `#efe6d2`, warm beige hairlines `#dccfb3` (the `rule` under the header and the band too, so the band
  ends in a cream line over the navy stripe — a jersey's piping), **maroon `#7a1f33`** as `accent`, `accent-2` (the header, the column-name
  bands, the player band, the phone bar), `btn` and `tab-fill` with cream type `#f8f1e1` on them, **navy `#0c2340`** as the type (`ink`,
  `svtext`, `band-ink` candidates) and the `stripe-line`, a mid maroon `#8f2a40` for accent type and links; **dark** the Titans night (`#0b1628`
  page, `#112138` cards, `#233b5c` hairlines) with the same maroon bands and buttons, cream type `#efe6d4` and a cream stripe. `pickInk` lands on
  the cream `band-ink` for the Summary on the band; the phone bar's capsule is white with navy type (navy on maroon is under 2:1). The percentile
  colours are Savant's, as everywhere. Checked headless on both layouts, light and dark: the Leaderboard, home, Judge's page, Appearance and
  Rankings — no script errors; type on the ground 13:1 and up, cream on the maroon bands 10:1.

* **PA per start on the playing-time block (Sean, 29 Oct 2026, Will Smith's page — 276 PA, the block reading 3.0: "can you investigate why will
  smith shows only 3.0 pa/g", then "i want it to be pa/start of his")**: the 3.0 was plate appearances per game on the **active roster** (276 over
  91 roster games: 62 starts, 11 substitute appearances, 18 days on the bench — a catcher's rest days — and the IL from June 8 to Sept 1 off the
  roster), the column's definition since 28 Oct. The number is **PA per start** now: `tools/build_lineups.py` writes **`pas`**, his plate
  appearances in the games he started, on every hitter's `hist/lineups.js` entry (the file rebuilt here from the cached box scores, every other
  field byte-identical), `luOf` reads `patg` = `pas / gs` (`pa / gs` on a file without `pas`, null with no starts), and the card's cell
  (`lineupLine`), the Leaderboard column (`LINE_H`), `SHORT` and the glossary say **PA/start**, the cell's detail "265 PA in 62 starts". A
  pinch-hit or substitute appearance is left out (301 of the hitters with 20+ starts move 0.1+ for it). Smith reads 4.3 (4.5 on his total PA).

* **PA per game played (Sean, 29 Oct 2026, an hour after the PA-per-start change: "make it per game not per start")**: the playing-time block's
  cell and the Leaderboard column are **PA/G** again, now per **game played** — a start or a substitute appearance; bench days and days off the
  active roster don't count. `tools/build_lineups.py` writes **`gp`** (games played) on every hitter's `hist/lineups.js` entry (rebuilt from the
  cached box scores; for every hitter starts ≤ gp ≤ roster games), `luOf` reads `patg` = `pa / gp` (PA per start on a file without `gp`), the
  cell's detail "276 PA in 73 games". `pas` stays built. Will Smith reads 3.8 (73 games, MLB's own games-played count). The PA-per-start entry
  above is history.

* **The Bats cell shows his top three spots (Sean, 29 Oct 2026: "have the header show more than just their most frequent batting spot like
  maybe have it show their top 3 spots by %")**: the playing-time block's Bats cell is up to three lines, each a lineup slot over its share of
  his starts, most first ("3rd 45% / 5th 24% / 7th 10%" for Will Smith), on both layouts (`lineupLine` passes the cell an array; `.pbtop` /
  `.pbtopr` at the end of `styles.css`). The tooltip still lists every slot and the mean.

* **A top bar on the phone (Sean, 30 Oct 2026, from five header designs: "Could you do A with D's color scheming")**: every phone page starts with a
  56px bar on the band's blue (`--band2`) over a 3px red stripe (`--stripe-line`) — a magnifier at the left (opens the search exactly as the bottom
  bar's Search tab did: `pSearch`, the box and Cancel over a sheet), the site's icon (`icons/icon-192.png`, white-edged) and **SEAN'S SITE** in the
  middle (Barlow Condensed 800 italic capitals, 27px — `themes.js` loads the italic 800 now; a link home), and Settings' gear at the right (lit on
  Settings through `renderChrome`'s `.phtop [data-mode]`). Built in `app.js`'s bar block as `.phtop`, prepended to `header.top`; on a phone
  `header.top` is shown again (sticky at the top, the safe-area inset as its top padding) with every other child hidden while the search is shut,
  so `--header-h` is 59px again and the list cards, the player page's sticky bar and the search list sit under it. **The bottom bar is Home ·
  Leaders · Fantasy** (Search and Settings moved up). A desktop never shows `.phtop`. The page check's phone-bar step counts three tabs and
  searches from the top bar. CSS: the block at the end of `styles.css`.
* **The top bar's date pill (Sean, 30 Oct 2026, from header design B's pill: "where the words Sean's site are it shows this instead")**: the
  middle of the phone's top bar is the site icon and a light-grey pill (white edge, soft shadow) with a calendar glyph and **Thru Sep 27** —
  `DATA.meta.through` — in the accent blue (`span.phthru`), still a link home. The SEAN'S SITE wordmark is gone from it.
* **A rule under the phone's top bar on every scheme (Sean, 30 Oct 2026, Yordan's page on Carolina navy: "a line break or bar or separator between
  the site header and yordans header")**: the bar's 3px bottom rule is `--phsep`, set by `themes.js`'s `apply()`: the scheme's red stripe where it
  shows on the band (1.5:1+), else its hairline colour (Carolina blue under Carolina navy's navy, pale green under Jets), else red, else white.
  The schemes whose stripe is transparent or the band's own colour had drawn the bar straight into the player's band.
* **Bengals and Jets · Bengals (Sean, 31 Oct 2026: "Make a Cincinnati bengals theme and a bengals theme in the jets style")**: two schemes in Settings ▸
  Appearance ▸ Colour scheme, after Cleveland, per device (Titans stays the site default). **`bengals`** (`themes.js`, Cleveland's full token shape,
  outlines kept): a white ground, Bengal orange `#fb4f14` bands, buttons and tab fills with white type (3.2:1, as Carolina's read), black `#111111` type
  and the **black stripe** under the band; links a deep orange `#c2380a`; dark mode a black night (`#0d0d0d` page, `#1a1a1a` cards) with the same orange
  bands and an orange stripe. **`jets-bengals`** (`flat: true`, like Jets · Mint): orange and white, no stripes and no outlines, the type and `--flat-ink`
  the Bengals' black; dark mode the same black night. Checked headless on both layouts, light and dark (the Leaderboard and Yordan's page): no script
  errors, the scheme and `data-flat` applied.
* **Bengals outlines black; ESPN's points top 300 in the Mock draft (Sean, 1 Nov 2026: "for the bengals orange theme can you make it so all the
  outlines are black I think they are like a grey right now", "I think espn recently did a top 300 players board can you incorporate that into
  the mock draft order board")**: (1) the `bengals` scheme's light `rule`, `rail`, `btn-line`, `line-soft`, `frame` and `secrule` are `#111111`,
  and a "Bengals outlines" block at the end of `styles.css` (light mode only, 40 roots + four `:not(#bN)` ids to outrank the id-anchored
  pager rules) sets the frames drawn in a 45% ink mix and the beige edges black: the table scrollers, the Leaders bar, buttons, pills, tabs,
  dropdowns, the Bio box, the page card, inputs. A table's inner gridlines and the row separators (`--hair`) stay light, and dark mode is
  unchanged. Checked by a computed-border sweep of seven pages on both layouts. (2) `hist/adp-2027.js` gains the source **`espn300`**:
  Cockcroft's way-too-early 2027 top 300 for ESPN points leagues (30 Oct 2026), at weight 2, listed first. Parsed from the article and matched
  by name and type to `data.js` (all 300; Ohtani on his hitter key; scratch `espn300/`). The setup note says it counts double. The Mock
  draft's top ten: Ohtani, Crow-Armstrong, Skubal, Caminero, Schlittler, Witt, Judge, Soto, Misiorowski, Yordan.
* **The playing-time block for past seasons (Sean, 1 Nov 2026: "I'd like to see the batting lineup stuff on the header for prior years as well")**:
  `tools/build_lineups.py <years…>` builds a finished season into **`hist/lineups-<year>.js`** (`window.DRAFT_LINEUPS_Y["<year>"]`, the same
  shape as `hist/lineups.js`; the through date the season's last game; run once by hand for 2015-2025, its box scores cached in
  `.cache/lineups/<year>/`). In `app.js`, `luFile` / `luData` / `luReady` / `luEnsure` / `luOf` take an optional season (this season's file
  when it's left out), and `lineupLine` draws the block on any regular MLB season the page shows (not a postseason, spring or span), reading
  that year's file. `ensureScript` treats `lineups-<year>.js` as value-free. The Leaderboard's lineup columns stay this season's.

* **Steamer 2027 in the Rankings and the Mock draft (Sean, 1 Nov 2026: "Could you also now incorporate steamer 2027 projections into the rankings
  too")**: FanGraphs published Steamer and ZiPS 2027 by 1 Nov. `tools/build_offseason.py proj` (Steamer alone by default now; `proj steamer zips`
  averages both) rebuilt `hist/proj-2027.js` from Steamer alone — every category Steamer projects with its
  playing time, Marcel for the rest (fielding, ESPN's bonus categories) and for players Steamer skips; 662 hitters, 868 pitchers, `systems:
  ["steamer"]`. The Mock draft's Proj column reads it as before. **Rankings / Draft mode** open in his projected 2027 fantasy points under the
  current scoring preset (`projOn` / `projSys` / `projPts` beside `boardProj` in `app.js`: his line through `fDerive` + `fPts`, cached per preset
  and `fantGen`); the board asks for the file itself; a player Steamer and Marcel don't project sits below the projected ones in the old order
  (xwOBA / regressed nERA); the title and Sort by say "by Steamer 2027 points". A stat picked, or his own order, still wins. Hitters' top: Soto,
  Caminero, Ohtani, Yordan, McGonigle, Wood, Witt. The twice-monthly off-season check's `proj` keeps it Steamer's.
* **Black outlines on every outlined scheme; the draft prep section (Sean, 1 Nov 2026: "I want the black outline to be a thing for all the non jets
  themed themes and also make the draft prep thing have hard edges and the shadows and give it the same like header thingy like 2026 leaders below it
  has")**: the "Bengals outlines" block at the end of `styles.css` keys on `:not([data-flat])` now (was `[data-scheme="bengals"]`), and `themes.js`'s
  `apply()` sets `--frame`, `--rail`, `--btn-line` and `--line-soft` to `#111111` for any non-flat scheme in light mode (the scheme's own values in
  dark mode and on the flat Jets schemes). So every frame, button, tab, pill, dropdown and box edge is black on Titans, Cleveland, Warm and the rest.
  The tables' inner gridlines, the header rules and dark mode are unchanged. **Home's off-season card** is a section in the leaders' dress
  (`.hprepsec`): "2027 draft prep" over the red rule with a grey "off-season", then Rankings and Draft mode as square boxes with the tables' frame and
  shadow (two across on a phone; the Jets look drops the edge and keeps the shadow). It sits above Last game day, full width.
* **The top bar's logo in the scheme's colour (Sean, 1 Nov 2026: "Make it so the logo up top the light blue changes based on the color theme")**:
  the phone top bar's icon is **`icons/logo-fg.png`** (128px), `icon-512.png` with its Carolina-blue ground keyed out in a headless canvas (alpha by
  distance from the blue, the colour un-mixed from it, so the shadows stay dark and soft), drawn on the scheme's band colour (`--band2`) inside its
  white edge: Carolina blue on Titans, orange on Bengals, maroon on Cleveland, mint on Jets · Mint. The home-screen icons are unchanged.
* **The colour customizer (Sean, 1 Nov 2026: "instead of like pre set color schemes we have here can we instead have like a customizer ... a two color
  scheme or like a three color one, and then you can choose your own colors or choose professional sports teams colors ... look and filter by year in
  case teams have changed colors ... simply use a specific teams scheme and use all colors, 3 colors, 2 of their colors")**: Settings ▸ Appearance opens
  on **Your colours** (`customizer()` before `renderAppearance` in `app.js`; the old swatches follow as **Ready-made schemes**). Per device, as every
  scheme is.
  - **The scheme** (`buildCustom(cfg)` in `themes.js`): up to four colours, each with a job — **Main** (bands, buttons, tab fills), **Text** (type and
    lines), **Stripe** (the rule under the bands), **Highlight** (links and accent type). With two colours the stripe is the text colour and the
    highlight a shade of the main. Readability is enforced, not asked for: the text is darkened until it reads 7:1 on white, links 4.5:1, the type on
    the main colour is white or the text colour by contrast. Dark mode is generated (a near-black page tinted by the text colour). **Outlines / Flat**
    picks the outlined look (black edges, as every non-Jets scheme) or the Jets' flat one (`data-flat`). Saved as `draft2027.custom` = `{n, flat,
    colors: {main, text, stripe, accent}, name}`; `themes.js` builds `S.custom` from it before the page paints; `DRAFT_THEMES.setCustom(cfg)` saves it
    and switches the device to it.
  - **The teams** (`hist/teamcolors.js`, `window.DRAFT_TEAMCOLORS`, ~18 KB, value-free, loaded when Appearance opens): every MLB, NFL, NBA and NHL
    club's colours, main colour first, hand-compiled from the clubs' palettes, plus their older looks with the years they were worn (the Astros'
    rainbow and brick, the brown Padres, the Expos, the creamsicle Bucs, the Oilers, the purple Raptors, the Whalers, Nordiques … 180 looks). A
    League switch (All / MLB / NFL / NBA / NHL), a Year menu (today's colours, every look, or the colours worn in a given year 1960-now) and a search.
  - **Using them**: tap a role's box to make it the target, then tap any team swatch to put that colour there (the target moves on to the next role);
    or a role's colour picker / hex box; or **Use 2 / 3 / All** on a team to take its look whole (`czTeam`: whites dropped, the darkest colour the
    text, the club's first remaining colour the main, the next the stripe and the highlight — "All" is up to four). Bengals → orange bands on
    black type.
* **College teams, a colour search, no ready-made schemes (Sean, 1 Nov 2026: "allow college teams too, and also allow like a specific color search
  from a team as well like allow me to searcgh cream white and it comes up with every teams color who has cream white / keep the current team option
  too but also allow a specific color search as well, and get rid of the ready made schemes")**:
  - **College**: `hist/teamcolors.js` carries 83 college programmes (league `NCAA`, today's colours: the power conferences, Notre Dame, Gonzaga,
    BYU and the like; 263 looks in all). The League switch has **College**.
  - **Search by Teams | Colours**: Teams is the browser as it was. Colours searches every team colour (`czFind` in `app.js`), within the league and
    year filters:
    - **By name and family.** Each colour's hex is sorted into families by hue, saturation and lightness (`czFam`: black, white, cream, grey, tan,
      brown, red, maroon, orange, gold, green, teal, blue, navy, light, purple, pink). A cream is a white too, a navy a blue, a maroon a red, and
      an off-white a white.
    - **Synonyms** stand for families (`CZ_SYN`: crimson / scarlet / garnet → red, ivory / bone → cream, maize → gold, pewter / slate → grey,
      aqua → teal, carolina / powder / sky → light …). Every word has to match, the name scoring above the family.
    - **Results**: "cream white" is Indiana, the Bucks' Cream City Cream, Nebraska, Oklahoma, the Giants, the Diamondbacks' sand and the Wild's
      wheat (the 1973-85 Indians under Every look). A hex finds the nearest colours instead.
    - **The tiles** show a swatch, the colour's name, team · league · years and the hex (two across on a desktop's grid, one on a phone, up to
      160). A tap puts the colour in the picked role, as a team swatch does.
  - **The Ready-made schemes row is gone** from Appearance. Titans and the rest stay in `themes.js` as the site default and for any device
    already on one, and Follow the site default goes back to it.
* **The playing-time block is its own box under the Bio box (Sean, 1 Nov 2026: "make the plate appearances thing its own separate box below the bio
  box, make it the same style as the bio box")**: `lineupLine(p)` returns a `section.pbinfo.pbplay` — the Bio box's frame and band head ("Playing
  time · 2026") over a red rule — and `playerView` puts it right after `bioBox` on a hitter's page and in the popup; the band no longer carries it
  (the 29 Oct second Summary is history). Inside: a row of cells (`.plgrid` / `.plcell`: label, the headline number, a line of detail, hairlines
  between) — Bats (his top three slots), Starts, PA/G, vs LHP, vs RHP (the Platooned chip as before) — five across on a desktop, three to a row on a
  phone, and the Last 15 strip on a line of its own (`.pllast`). Ink on white, so it reads the same in every scheme. CSS: the block at the end of
  `styles.css`.
* **Excel's borders on every table (Sean, 1 Nov 2026: "make it so these tables have like regular borders like on excel and then the line breaks on
  the table are the thicker border on excel")**: every B-Ref-dressed table (`table.sbt`: his season table, the card tabs', the Pitching+ board,
  home, Fantasy, Bullpens, Movers) and the Leaderboard / Recent grid draw a thin dark line round every cell, the column names and totals rows
  included. These are `--xl`: `#1c1c1c` in light mode, the ink at 55% in dark mode.
  - **Thick rules (3px, `--xlw`, the same colour)**:
    - every group break (`.ge`)
    - the frozen columns' edges (`.f3`, `.sbl`, the Leaderboard's headline `.score`)
    - the foot of the column names
    - the rule over the totals
  - **What they replace**: the light gridlines and the red / white 2px rules of 9-12 Oct.
  - **The totals' label** spills over its empty Season / Age cells with no line through it.
  - **CSS**: one block at the end of `styles.css` (40 roots + six `:not(#xN)` ids, over every earlier pass); delete it to go back.

* **The player band's lines navy, no white corner, the same foot when it sticks (Sean, 1 Nov 2026, Ben Rice's page: "make it so the like white lines
  in the header are the same navy that the other borders are", "there's like a weird white space in the top left get rid of that", "when I scroll
  down on the page, the bottom of the header is the same thickness as it currently is right here")**: the Summary's top rule and its dividers are
  the band's rule colour (`--phsep`, the stripe where it shows on the band; the flat schemes keep theirs); the outlines pass had given the player
  page's `main.wrap` a 1px black edge with 6px corners, which inset the bar and band by a pixel and left a white notch at the top left — off on the
  player page, so both meet the header and the screen's edges; the stuck bar's rule is 5px, the band's 3px border + 2px shadow. The block at the
  end of `styles.css`.

* **Thick outer borders on every table; no outline on Filters (Sean, 1 Nov 2026: "Let's also have every table have a thick outer border too", "make
  it so there is no outline on the filters button", "same with the top of the header too I don't want that to change size when I scroll down")**:
  every box a table sits in (`.sbscroll`, `.brscroll`, `#bscroll`, `.board-scroll`, `.fscroll`, `.pbscroll`, `.stuffscroll`, `.rawscroll`, `.gframe`)
  wears Excel's thick box border (`--xlw` 3px in `--xl`) in every scheme, the last row's own bottom line dropped; the player page's Filters button
  (`.segbtn.phfilt`) has no edge, its lift kept. The header's top rule was 4px at rest and 3px stuck only because of `main.wrap`'s 1px outline, which
  the entry above took off — checked pixel by pixel, 3px both ways on phone and desktop. The block at the end of `styles.css`.

* **Every table line one size; the tabs outlined; Filters keeps its edge (Sean, 1 Nov 2026: "with the filters button scratch that, I like the
  outlines and flat options you have right now", "make it so the bottom tabs get an outline when outline is selected", the tables' outside border
  "even when flat is selected", then "the thick outside borders look bad, let's get rid of all thick outside borders and even with the thicker
  line breaks I have before let's just make those all be normal sized borders")**: `--xlw` is 1px, so the group breaks, frozen edges, the header's
  foot, the totals' rule and every table's frame are the cells' own 1px line (the frame in every scheme, flat ones included); the Filters button's
  no-outline rule is gone; on an outlined scheme the card's tabs (`.btabs .btab`) take `--frame` as their edge. The 3px entries above are history.

* **The thick frame back, and on the season table's top (Sean, 1 Nov 2026: "keep the thick outside borders and the thicker line breaks, just make
  it so the top of the table is also a thick outside border cause it currently isnt", "make every table have that even when flat is selected")**:
  `--xlw` is 3px again (the 1px entry above is history), every table's frame is that thick line in every scheme, flat ones included, and the
  Regular Season / Playoffs strip that caps the season table has the same 3px edge on its top and sides (it had kept a 1px one). Block at the end
  of `styles.css`.

* **A thick line over the column names (Sean, 1 Nov 2026, home's "Hitters · 300+ PA" table: "make it so the top of the player tm pa wOBA etc row is a
  thick border")**: wherever a table has a row over its column names (the title band or the over-header — home, the Pitching+ board, Bullpens, the
  card tabs' tables, the Leaderboard's Result / Process band), that row's foot is the thick `--xlw` line. Block at the end of `styles.css`.

* **The Leaderboard's column names without their grey foot; a thick line over the page bar (Sean, 1 Nov 2026: "get rid of that weird white space on the
  table header", "make the top border on the page selector row be thick too")**: each `#colhead .h` had kept a 1px light-grey bottom edge that drew a
  pale line over `#colhead`'s thick foot — gone; the page-number bar inside the table (`#pagerbot.phbot`, Fantasy's `.fphbot`) has the thick `--xlw`
  line on top. Block at the end of `styles.css`.

* **The sorted column keeps its row lines (Sean, 1 Nov 2026: "the row that is colored red make it so each cell still has the regular borders even with
  the heat map")**: the Leaderboard's sorted cells (`.hot` / `.sorted`) filled over their row's 1px bottom line, so the red column read as one block;
  each draws the line itself now (an inset `--xl` shadow). Block at the end of `styles.css`.

* **The table frame as a ring outside the box (Sean, 1 Nov 2026, the Leaderboard slid sideways on his iPhone: "get rid of this glitch here where there is
  no border")**: iOS WebKit pins a scroller's sticky children (the column names, Rk / Player, the page bar) at its border edge once they stick, so they
  painted over the 3px frame border and the frame vanished while the table was slid sideways. Every table scroller's frame is now a 3px `box-shadow`
  ring outside the box (`border-width: 0`, the ring then the soft shadow), which nothing inside the scroller can cover; the season table's Regular Season /
  Playoffs strip is a ring too (`z-index: 3`, `margin-bottom: calc(var(--xlw) - 8px)` so its ring is the thick line over the table). Block at the end
  of `styles.css`. Don't put the frame back on `border` for a scroller with sticky children.

* **Every colour the user's own; a Table borders switch (Sean, 1 Nov 2026: "don't even give the option for selecting 2 3 or 4 color things just give the
  user the ability to select the color for every necessary piece", "in appearance add an option to swap between the thick border table you just added vs
  the one with no thick borders at all")**: the customizer's 2 / 3 / 4 count is gone and every role always shows — **Main** (bands, headers, buttons,
  tabs), **Text**, **Stripe**, **Highlight**, and two new ones: **Lines** (the outlines and every table line: `buildCustom` sets `outline` / `xl`, `apply()`
  writes `--outline` — the black-outline rules in `styles.css` read `var(--outline, #111111)` — and `--xl` in light mode) and **Background** (the page's
  ground). An older two- or three-colour save fills the new roles with what they showed. A team's look is one **Use** button (its colours into Main /
  Text / Stripe / Highlight; Lines and Background kept). **Appearance ▸ Table borders**: Thick (the default) / Thin, per device — `window.DRAFT_BORDERS`
  in `themes.js` (`draft2027.borders`, class `thinlines` on `<html>`, which sets `--xlw` to 1px); Follow the site default clears it.

* **The status bar in the header's colour; a Headings colour; header themes; ESPN's bottom bar (Sean, 2 Nov 2026: "make it so the white space above the
  header is also the same color and theme as the header is", "make it so I can make all of like the bold header text a different color than the regular
  text", "make more header themes for the different themes and season themes etc", "make the bottom page selector row like the espn apps is")**:
  - **Status bar**: `index.html`'s `apple-mobile-web-app-status-bar-style` is `black-translucent` (and `themes.js` sets it too), so the home-screen app
    draws under the iPhone's status bar and the sticky header — already padded by the top inset — fills it with its colour or art; the full-screen
    popups (`#xboard.xpop`, `#mkroom`) start under the status bar. iOS reads the setting when the app launches: close and reopen it.
  - **Headings**: a seventh customizer role, **Headings** (the big bold titles), `buildCustom` → `light.heading` (darkened to 3:1 on white), `apply()`
    → `--heading` and `data-heading` on `<html>`; `styles.css` paints `h1–h3`, home's draft-prep links, `.rollname`, `.ahead`, `.secname`, the
    percentiles title and the bars' section names (`.svsecname` fill) with it, never type on a band (the player bar, header, Bio / Playing time
    heads, table title bands). Light mode only. An older save starts it at the Text colour; a team's Use sets it to the team's text colour.
  - **Header themes**: Appearance ▸ **Header**, per device (`draft2027.hdr`, `HDR` in `app.js` before the boot line), a tile per look with the look
    as its preview: **Seasonal** (the default — the art of the season the effects show; fall keeps its leaf rule in `styles.css`; the plain band
    with effects off), scheme styles drawn in the band colour — **Plain**, **Pinstripes**, **Seams** (baseball stitches), **Argyle**,
    **Diamonds** (an infield), **Sunset** (a gradient of the band) — and every season's art all year (Halloween pumpkins and bats, Fall leaves,
    Thanksgiving, Christmas trees and snowflakes, Winter snowflakes, New Year's confetti, Valentine's hearts, St. Patrick's shamrocks, Spring
    blossoms, Easter eggs, Summer suns and baseballs, Fourth of July stars and stripes). The art is an SVG tile over a gradient in `--hdrbg`,
    `data-hdr` on `<html>`; on art the phone's icons are white with a shadow; the `theme-color` meta takes the art's first colour.
  - **Bottom bar**: no floating glass pill — one flat bar along the screen's foot like ESPN's, the page's surface with a hairline over it, running
    down under the home bar, each tab an icon over its word, the current page in the ink and bold, the others grey; `--pbar-h` is the bar plus the
    inset. The 29 Oct "App Store glass" entries are history.

* **The sorted column's name in a colour of your own (Sean, 2 Nov 2026: "in the tables here the column that is sorted allow me to choose in the appearance
  color selector what color that column header gets to be")**: an eighth customizer role, **Sorted header**. `buildCustom` → `light.sorthd` and
  `sorthd-ink` (white where it reads 3:1, else the text colour); `apply()` → `--sorthd` / `--sorthd-ink` and `data-sorthd` on `<html>`; `styles.css` fills
  every lit column name with it — home's and the card tabs' `th.lit`, the Leaderboard's `#colhead .h[aria-sort]`, the Pitching+ board's sorted `th`.
  An older save starts the box at the band lightened 22% (`czMix`), the look it had.

* **Border colours of your own; Settings on the bottom bar; the top bar rearranged (Sean, 2 Nov 2026: "For all tables when that happens", "allow me to
  choose the border colors", "put the settings button on the bottom right of the bottom bar", "make the logo be in the middle and it can be a bit bigger
  and then put the thru date where the search button used to be and put the search button where the settings button used to be")**:
  - **Borders**: the customizer's Lines is three roles — **Outlines** (buttons, boxes, menus: `--outline`), **Table frame** (the thick frame ring and
    the thick group / header / totals lines: `--xlt`, which every `var(--xlw) solid …` rule and the frame ring now read before `--xl`) and **Table
    lines** (the thin cell lines: `--xl`). An older save starts both table roles at its Lines colour.
  - **Sorted header** reaches every table: checked on home, the Leaderboard, the Pitching+ board, Movers, Bullpens, Fantasy and every card tab of a
    hitter's and a pitcher's page.
  - **Top bar** (phone): the "Thru Sep 27" pill at the left (a link home, `.phthrua`), the logo alone in the middle at 40px, search at the right.
    **Bottom bar**: Home · Leaders · Fantasy · **Settings** (the gear left the top bar). The page check counts four tabs.

* **Settings as the whole page (Sean, 2 Nov 2026: "we don't need the settings page to have like the border that cuts off the color key button thing it can
  just be the whole page no need for the border window thing")**: on Settings (and `#appearance`) neither `main.wrap` nor the `#pboard` card draws a frame,
  corner or ground; the four tabs wrap instead of sliding off the edge — two by two on a phone, one row on a desktop. Block at the end of `styles.css`.

* **Rk / Player ruled like every cell; a Filter bars colour (Sean, 2 Nov 2026: "on leadeboarss the name and rank columns should have the same border
  everything else has", "I also want a color setting for the like filters bars too")**: the Leaderboard's frozen Rk / Player cells drew their row line as a
  grey inset shadow (they're opaque, so the row's own line can't show through) — it's the tables' line colour (`--xl`) now. A tenth customizer role,
  **Filter bars**: `light.fbar` / `fbar-ink` (the text colour where it reads 4.5:1, else white) → `--fbar` / `--fbar-ink` and `data-fbar`; every `.sbviews`
  bar (the Leaders / Fantasy bar, the season table's switch) takes it as its ground and its unpicked buttons' type. An older save starts at `#f3f6fa`,
  the bar's colour before. Light mode only.

* **The customizer's Background shows (Sean, 2 Nov 2026, his cream `#fdf9d8` not showing: "the background button isn't working")**: it set `--ground`,
  the page behind the cards, but home's and a player page's page card (`main.wrap`) is the surface and covered it; on your own colours
  (`[data-scheme="custom"]`) the page card takes the Background too. Tables, the Bio / Playing time boxes and the other cards stay white.

* **A Tables colour (Sean, 2 Nov 2026: "allow a table color option as well for color stuff")**: an eleventh customizer role, **Tables**: `light.tbl` /
  `tbl-ink` → `--tbl` / `--tbl-ink` and `data-tbl`; every table's cells (the B-Ref tables and the Leaderboard / Rankings rows with their frozen Rk /
  Player cells) take it as their ground and `--tbl-ink` (the text colour, or white on a dark one) as their type. Heat cells, totals rows and column
  names keep theirs. An older save starts at white. Light mode only.

* **Subtitles and References colours, and bold references (Sean, 2 Nov 2026: "add a subtitles and references color option too ... all the grey text ...
  the references would apply to the like text that is all hitters all pitchers that takes you to the table (and for those ones add a bold option too if
  I want it)")**: two more customizer roles. **Subtitles** sets the scheme's `--muted` (every grey note and label, plus home's draft-prep blurbs),
  darkened to 3:1 on white. **References** (`--ref`, `data-ref`) colours the links that take you somewhere — home's "All hitters →" / "Leaderboard →"
  (`.hmore`), About / More about these numbers (`.fxmore`), Glossary / Show minors and the other `.linkbtn`s — and a **References: Regular / Bold**
  switch beside Look (`cfg.refBold` → `data-refbold`) makes them bold. An older save starts Subtitles at the site's grey and References at the text colour.

* **Default for Subtitles and References; the logo and the date swapped (Sean, 2 Nov 2026: "for the sub title text and reference text allow me to go back
  to the default too which would be what it currently is or what it is pre adding any change ability", "swap the position of the thru sept 27 and the app
  logo on the header")**: each of the two roles has a **Default** button that sets it back to not chosen (`null`: the scheme's own grey, the links' own
  colours; References' also turns bold off), the hex box then empty with "Default" in it; `CZ_DEF` holds what the box shows meanwhile. The phone's top
  bar is the logo at the left, the "Thru" pill in the middle, search at the right.

* **The team / colour list framed (Sean, 2 Nov 2026: "make the window area where you search for a color be bordered ... from the area where you scroll to
  select a team or color")**: the customizer's scrolling list (`.czlist`) wears a 2px frame in the Outlines colour with the tables' shadow and 8px inside.

* **The build-ups' marks show under a Tables colour (Sean, 2 Nov 2026, Ben Rice's xwOBA tab: "Can you fix these tables")**: the customizer's Tables rule
  painted every plain cell its colour and covered the yellow xwOBA / blue park-neutral marks (`td.kexp` / `.kneut`), the sorted cells and the In Split row's
  tint; it skips them now (`:not(.kexp):not(.kneut):not(.hot):not(.lit)`, `tr:not(.insplit)`).

* **The card tabs' tables framed on the left; the bottom bar in the header's art (Sean, 2 Nov 2026, Ben Rice's xwOBA tab: "when I said fix those
  tables I meant fix the fact that they have no outside left border", and "add the fall leaves theme to the bottom page selection bar")**: the box a
  card tab's tables sit in (`.rollbox`, the Pitching+ tab's `.kconv`) scrolls sideways, and it clipped the 3px frame ring at its left edge (and its
  right on a narrow table) — every card tab on both layouts; those boxes keep the ring's width as padding now, and a desktop's Fantasy table sits
  3px in from `#fboard`'s clip (its bar doesn't move). The 2 Nov "marks" entry above was a misread of this request; its fix stays. On a phone,
  while the header wears art — fall's leaves (Seasonal in the fall), any season's art or a header style but Plain — the bottom bar wears it too:
  `HDR.sync` sets `--pbarart` and `data-pbarart` on `<html>`, the bar's icons and words white with a soft shadow, the header's rule along its top.

* **Thin tables keep their thick breaks (Sean, 2 Nov 2026: "is there a way to keep the line breaks of sorts (like we have with the thick ones in the
  thick table borders) when the tables only have thin borders")**: under Appearance ▸ Table borders ▸ Thin the group breaks and the frozen columns'
  edge (`.ge`, `.f3`, `.sbl`, the Leaderboard's headline `.score`) stay 3px — they read `--xlg` (3px under `.thinlines`, else `--xlw`) — while the
  frame, the header's foot, the totals' rule and every cell line are 1px.
* **College teams, a colour search, no ready-made schemes (Sean, 1 Nov 2026: "allow college teams too, and also allow like a specific color search
  from a team as well like allow me to searcgh cream white and it comes up with every teams color who has cream white / keep the current team option
  too but also allow a specific color search as well, and get rid of the ready made schemes")**:
  - **College**: `hist/teamcolors.js` carries 83 college programmes (league `NCAA`, today's colours: the power conferences, Notre Dame, Gonzaga,
    BYU and the like; 263 looks in all). The League switch has **College**.
  - **Search by Teams | Colours**: Teams is the browser as it was. Colours searches every team colour (`czFind` in `app.js`), within the league and
    year filters:
    - **By name and family.** Each colour's hex is sorted into families by hue, saturation and lightness (`czFam`: black, white, cream, grey, tan,
      brown, red, maroon, orange, gold, green, teal, blue, navy, light, purple, pink). A cream is a white too, a navy a blue, a maroon a red, and
      an off-white a white.
    - **Synonyms** stand for families (`CZ_SYN`: crimson / scarlet / garnet → red, ivory / bone → cream, maize → gold, pewter / slate → grey,
      aqua → teal, carolina / powder / sky → light …). Every word has to match, the name scoring above the family.
    - **Results**: "cream white" is Indiana, the Bucks' Cream City Cream, Nebraska, Oklahoma, the Giants, the Diamondbacks' sand and the Wild's
      wheat (the 1973-85 Indians under Every look). A hex finds the nearest colours instead.
    - **The tiles** show a swatch, the colour's name, team · league · years and the hex (two across on a desktop's grid, one on a phone, up to
      160). A tap puts the colour in the picked role, as a team swatch does.
  - **The Ready-made schemes row is gone** from Appearance. Titans and the rest stay in `themes.js` as the site default and for any device
    already on one, and Follow the site default goes back to it.

* **The list card measured against the real screen and bar (Sean, 2 Nov 2026, the Leaderboard on his iPhone app with its page bar hidden under
  the bottom bar: "Also this is glitching too")**: in the home-screen app (now drawing under the status bar) `100dvh` and the CSS guess of the
  bottom bar's height disagreed with what iOS drew, so the standing list card ran under the bar. `setTb()` in `app.js` now sets `--pbar-h` from
  the bar's measured height and `--appvh` from `innerHeight` (on resize, orientation, the visual viewport and three late re-checks, the bar
  observed too); the phone's list-card height and `.board-scroll`'s cap read `var(--appvh, 100dvh)`. A desktop removes both.

* **A Picked button colour (Sean, 2 Nov 2026: "Also I'd like a color option for what standard is highlighted as as well")**: a customizer role,
  **Picked button**, after Filter bars: `buildCustom` → `light.fbsel` / `fbsel-ink` (white where it reads 3:1, else the text colour); `apply()` →
  `--fbsel` / `--fbsel-ink` and `data-fbsel`; the picked or open button in every `.sbviews` bar (Standard in the season table's switch, Raw / Stuff,
  the Leaders and Fantasy bars) takes it. An older save starts it at the Main colour, the look it had.

* **Batted ball quality by season (Sean, 2 Nov 2026: "On the batted ball quality tab I'd like below everything there right now a table comparing his
  batted ball quality by year")**: under the Batted Ball Quality tab's charts, `bbqSeasons(p, g)` — every MLB season from `hist/career-bb.js`:
  Season · Team · BBE | Fly balls: EV · Brl% | Line drives: EV · Brl% | Ground balls: EV · Pull% | Overall: Avg EV · EV90 · Hard-Hit% · Barrel%, each
  cell filled by its percentile among that season's qualified hitters on seasons of 100+ PA (`sbxPool`; FB / LD Brl% from `hrfbLeague`'s pools; GB
  Pull% turned over, lower is better), the career a band row weighted by batted balls, and an In Split row under the card's season when a window or
  split is on (the view's numbers, ranked among the window's qualifiers). Whatever season the card is on.

* **The header's control row (Sean, 2 Nov 2026, from the Player Header Control Row canvas — six phone mockups — "Implement C")**: on his page
  and in the popup the sticky bar has a row of its own under his name and bio, one joined control of equal cells: **Year ▾ · Level · (a
  pitcher's Raw ▾) · Filters ▾** (`.pgctl` / `.pgcell` in `pageHead`, after a `.pgbrk` line break; the year and level are `pageTitle`'s
  `_picks.mk()`, the level a plain cell when he has only the one; Raw / Stuff a `ddList`; Filters `filtersTog`'s button, so the window still hangs
  under `.pgbar .phfilt`). The row is full width on a phone and 560px at most on a desktop, lined up with the name. The **popup's ×** (`.pgx`) sits
  at the bar's right where Filters was, not on a strip of its own (the `xbar` strip is gone), and the **filter chips** ride at the bio line's right
  beside Back. The percentiles title is plain "2026 MLB Percentiles" again, and a pitcher's season table no longer has the Raw / Stuff bar over
  it. CSS: the block at the end of `styles.css`.

* **Filter chips above the header again (Sean, 2 Nov 2026: "now make it so if I add filters those go above the header like they did in the past")**:
  with a date window or split on, the chips ("Sep 27 ×", "last 100 PA ×") sit on a strip across the sticky bar's top, right-aligned, above his
  headshot and name (the bar gets `xbar` again: 46px / 42px of top padding, the strip placed by `bleedBar`), instead of at the bio line's right.
  The popup's × stays beside his name in the control row's design (`.pgx`, not moved to the strip); with no filter there is no strip.

* **Rules in the sticky bar (Sean, 2 Nov 2026, Soto's page with "last 100 PA ×": "add a line in between the filter boxes row and the header, and then
  also put one between the actual filter descriptions up top and the header itself when filters are present")**: a 2px line in the band's rule colour
  (`--phsep`) runs under his name and bio, over the Year · Level · Filters row (`.pgbrk`, the row break, drawn as the line), and, when a filter is on,
  another under the chips strip across the bar's full width (`.pgchipsep`, appended after `.pgchips` in `pageHead`; the `xbar` top padding is 60px /
  56px on a phone to clear it). Block at the end of `styles.css`.

* **The bar's rules match the Summary's (Sean, 2 Nov 2026: "make the line identical to the one below the filter boxes row")**: the line over the
  control row (`.pgbrk`) and the one under the filter chips (`.pgchipsep`) are 1px in `--phsep`, as the Summary's top rule is, and the chips' line is
  inset to the bar's padding (`bleedBar` sets its left / right) like the other two, not across the full width.

* **More colours in the fall leaves (Sean, 2 Nov 2026, after five rounds of fall header mock-ups: "Ok what we currently have is actually fine I just
  want some more colors to the leaves")**: the fall header's leaf tile (the `[data-season="fall"] header.top` rule in `styles.css`, and `HDR`'s
  `fall` art in `app.js`, which the bottom bar and the Appearance tile wear) is twelve maple leaves instead of eight, in yellow, gold, scarlet,
  crimson, burgundy, plum, pink, olive, lime and brown, at 88% (was 55%, oranges and rusts on the orange gradient), each with a fine dark edge and vein
  (`fleaf`) so a red or gold leaf reads on the orange. The falling leaves (`SEASONS.fall`) draw from the same colours too. The gradient behind is
  unchanged. The mock-ups (cartoon canopies, hillsides, a photo of a lake) are the "Fall Foliage Headers" canvas, not built.

* **More leaves in the header, leaf piles on the page (Sean, 2 Nov 2026: "Make it so there are more leaves in the header too and I think it would be
  cool if the page had bunches of leaves or like chunks of leaves in random areas too also with those being colorful as well")**: the fall header tile
  (and `HDR`'s fall art, so the bottom bar and the Appearance tile) is 21 leaves in a jittered 7 × 3 grid, up from twelve, in the same fourteen colours.
  **Leaf piles**: while `<html data-season="fall">`, the page's ground and its white card (`body`, `main.wrap`) wear a 560 × 760 tile of five heaps of
  maple and oval leaves (13-17 a heap, the middle on top, a faint shadow under each) — the block "Leaf piles" at the end of `styles.css`. Tables, boxes
  and bands are opaque, so the heaps show only in the empty space; the text and charts that sit straight on the page (`.hline`, `.hsech`, `.pgline`,
  `#lbtitle`, `.pcthd`, `.sbhead`, `.sbkey`, `.simrow`, `.pctcols`, `.svchart`, `#notes`, `.pcount`, `.toolbar` …) take the surface colour behind them so
  a heap tucks under them instead of showing through. Settings / Appearance have none. Generated by scratch `leafy2.js`; the falling-leaf canvas is unchanged.

* **Leaf piles on every page (Sean, 2 Nov 2026: "I want the chunks of leaves to be on every page of the site")**: the heaps are on Settings (every
  tab, `#pboard`), the player popup (`#xboard.xpop`) and the Mock draft room (`#mkroom`) too — no page is left out. The guard list (surface behind text)
  gained Settings' text (`#pboard` p / headings / list items / the Appearance rows / the colour key and How-this-page-works prose, `.prose > *`) and the
  Mock draft's setup card (`.mkset`). Checked by a headless sweep of fifteen pages on both layouts (scratch `bare.cjs`): no visible text or chart sits
  over a heap without its own ground.

* **Leaf piles only in blank space (Sean, 2 Nov 2026: "Don't put the chunks in areas where there is text, put it in like blank spaces")**: the
  repeating tile and the white-behind-text guards of the two entries above are gone. `placePiles` in `app.js` (after `footSync`) measures the page —
  and an open player popup (`#xboard.xpop`) or draft room (`#mkroom`) on its own — once a draw settles: every text line (`Range.getClientRects`), every
  picture, chart, control, and every framed, shadowed or filled box is marked on an 8px grid (a card the page is laid out on — wider than 60% of the
  page and tall — counts as ground and is gone into, not marked); a heap (`pileArt`, eight seeded heaps of 13-17 maple and oval leaves in fourteen
  colours, 104 × 58 on a desktop, 72 × 40 on a phone) goes only where a box round it with 10px (6px) of margin is clear, at least 260px (150px) from the
  next, in an order seeded by the page's hash so they hold still between draws, one heap per ~220,000 px² at most. The layer (`.leafpiles`, z 2,
  no taps) is redrawn on any change to the page (a MutationObserver, debounced 450ms, ignoring its own layer), on resize and when the season changes;
  only while `<html data-season="fall">`. A phone shows few — its pages are full edge to edge — a desktop's gutters and the player page's white
  space show most. `window.__piles()` draws them now (for a test).

* **Leaf piles over the page, leaning on table corners (Sean, 2 Nov 2026, a phone recording of Gallo's popup with the heaps half hidden behind the
  tables: "the leaves are like behind the pages so they don't show ... I'd like to see leaves in like random chunks of the white space maybe on the
  corner of a table")**: the layer (`.leafpiles`) is z 30 — over the page and its tables, under the sticky bars, popups and the bottom bar — so a heap
  is never hidden. `placePiles` keeps two 4px maps: words, links and controls (a heap never covers them, 3px of margin) and framed / filled boxes
  (tables, the Bio and Playing time boxes, bars); sticky and fixed elements count as words where they sit. It first sets heaps at box corners — just
  outside a corner (up to 22% on the box) or straddling the box's edge at a corner (up to 70%), a sideways-scrolling table only on its left corners —
  up to 60% of the page's heaps, then fills the open white space (nothing under it). Heaps are 84 × 47 on a phone (was 72 × 40), 104 × 58 on a desktop.

* **The header's foot rule hands over smoothly (Sean, 2 Nov 2026, the same recording: "when I scroll down the bottom line of the header doesn't do a
  smooth transition")**: two faults. (1) The band kept its own 3px border and 2px shadow — a later pass's band border outranked the stylesheet rule
  that takes them off while `.pgrule` stands in — so the band carried two rules, and its own one scrolled away under the bar while `.pgrule` pinned.
  `pgRule()` now takes the band's border and shadow off inline (`!important`; put back if the rule is ever rebuilt). (2) `.pgrule`'s sticky `top` (the
  bar's height) was set once, and on an iPhone the bar grew after (a face loading, chips), so the rule pinned hidden under the bar and the line vanished
  as the band left. A `ResizeObserver` on the bar (`ruleWatch`) re-places it, and `stickSync` keeps its `top` right on every scroll. Checked headless in
  the phone popup and the desktop page: the rule rides under the band and pins under the bar at the same pixel, and follows the bar when it grows.

* **More leaf piles, every page; no white under the header (Sean, 2 Nov 2026, Kikuchi's page: "add more leaf piles and put them on all site pages
  not just the player page", "the bottom bar on the header has a white gap above it")**: (1) The layer had been sized to the page it was drawn on and
  kept the next page that tall, so after the first page every heap went below the screen — the layer is collapsed before each measurement now
  (`pilesNow`), which is what put heaps back on every page. (2) More heaps: up to one per 60,000 px² on a phone / 90,000 on a desktop, closer together
  (120 / 190 px), in up to four sizes (100%, 74%, 55%, and 42% on a phone) where a full one won't fit; straddling a corner may lie 85% on the box; a heap
  may peek in from the screen's edge (the layer clips at the page's width, so nothing scrolls sideways). (3) A table or anything that scrolls is never
  taken for the page's own card, however big — on a phone a table is the page's width, and heaps had landed in its empty cells. (4) `pgRule()` pulls the
  rule up by the pixel between the band and the card's foot (`marginTop`), so it meets the band with no white line. A phone's Leaderboard, Pitching+
  board, Movers and Bullpens are wall-to-wall table with no blank space, so they show none there; every other page on a phone and every page on a
  desktop does.

* **Leaf piles as mounds, no shadow (Sean, 2 Nov 2026, with five pictures of raked leaf piles: "The leaf piles don't have to have the shadow below them
  like this is an example")**: `pileArt` in `app.js` draws each of its eight heaps as a raked pile — an orange mound (with a gold patch inside it) shrunk
  a little so the leaves cover its edge, 58-67 small maple and oval leaves packed over it in a broad base rising to a peak (drawn back / top first, the
  front over them), and two or three loose leaves above — in a pile's own warm mix (`PILEC`: yellows, golds, oranges, reds, a little green and crimson)
  instead of the header's fourteen colours. The ground shadow under each heap is gone. Placement is unchanged.

* **The playing-time box is a table (Sean, 2 Nov 2026: "Can the playing time table be more like the style of the rest of the tables")**:
  `lineupLine(p)` returns a `section.pltblock`: the season table's heading ("Playing time", `.sbhead` / `.sbtitle`) over one `brTable` (`table.sbt.brt.plt`)
  — Season (frozen) | **Lineup spot**: 1st · 2nd · 3rd (his three most used spots and their share of his starts, "3rd · 45%") | **Playing time**: GS ·
  Roster G · Start% · G · PA · PA/G | **Platoon**: vs LHP · vs RHP (a red "Plat" chip on the side he sits against) | **Recent**: Last 15 (the slot strip) —
  in the tables' own frame, band, rules and type, tooltips as before. A phone slides it sideways under the frozen Season, 12px in like the season table.
  The Bio-box cells of 1 Nov (`.pbplay`, `.plgrid`) are history. CSS: the block at the end of `styles.css`.

* **The playing-time box is a table (Sean, 2 Nov 2026: "Can the playing time table be more like the style of the rest of the tables")**:
  `lineupLine(p)` returns a `section.pltblock`: the season table's heading ("Playing time", `.sbhead` / `.sbtitle`) over one `brTable` (`table.sbt.brt.plt`)
  — Season (frozen) | **Lineup spot**: 1st · 2nd · 3rd (his three most used spots and their share of his starts, "3rd · 45%") | **Playing time**: GS ·
  Roster G · Start% · G · PA · PA/G | **Platoon**: vs LHP · vs RHP (a red "Plat" chip on the side he sits against) | **Recent**: Last 15 (the slot strip) —
  in the tables' own frame, band, rules and type, tooltips as before. A phone slides it sideways under the frozen Season, 12px in like the season table.
  The Bio-box cells of 1 Nov (`.pbplay`, `.plgrid`) are history. CSS: the block at the end of `styles.css`.

* **The Playing time table's top row frozen; Most / 2nd most / 3rd most; Roster G before Starts (Sean, 2 Nov 2026, Langeliers's popup: "Make it so
  the top row behaves like the second row when I scroll and also don't make it say 1st, 2nd, 3rd. Do something else that indicates most frequent spot
  second most frequent spot and third most / And put roster games before GS and makes GS say starts")**: the group row's blank cell over Season is
  frozen (`f1`, as the Pitching+ tab's), so the top row slides under it like the column names; the spot columns are **Most · 2nd most · 3rd most**
  (each cell still names the slot and its share, "3rd · 45%"); Playing time is Roster G · **Starts** · Start% · G · PA · PA/G.

* **The Playing time box back (Sean, 2 Nov 2026: "Actually go back to the prior table format that was better visually")**: `lineupLine` and its CSS
  are the 1 Nov Bio-box version again (`.pbplay`: the band head, the five cells, the Last 15 strip). The B-Ref table of PRs #803 / #804 is history.

* **The Playing time box compact, option A with the Last 15 row (Sean, 2 Nov 2026, from the Playing Time Options page: "Could you do A but put the
  last 15 games in a merged row at the bottom (so I guess option C) and then also still include the platoon flag it currently has")**: the box's
  five cells sit in one row on a phone too (`.plgrid` five across), each the number over a short line — Bats his most used spot over its share
  ("3rd" / "45%"), Starts "62/91", PA/G "73 G", vs LHP / vs RHP "21/26" — with the long words and his other lineup spots in each cell's tooltip;
  the red **Platooned** flag stays under a side he sits against; the Last 15 strip is a full-width row under the five, centred. Phone ~146px tall
  (was ~240). The block at the end of `styles.css`.

* **The compact box stays (Sean, 3 Nov 2026, from Yordan's page: "Never mind just keep this")**: a version with navy title rows over each part (Starts ·
  PA/G · vs LHP · vs RHP, then Lineup spots, then Last 15) was live for a few minutes (PR #807) and taken back; the Playing time box is the compact one
  of the entry above.

* **Every lineup spot above the Last 15 (Sean, 3 Nov 2026, Ben Rice's page: "add a row above the last 15 that shows all the batting spots and do it in
  the same style that the last 15 row is")**: the Playing time box has a **Spots** row between the five cells and Last 15 (`.pllast.plspotrow` in
  `lineupLine`): every slot he started in, most first, each the slot in the strip's bold digits with its share of his starts muted beside it ("2nd 57%
  · 1st 22% · 4th 11% …"), wrapping on a phone when there are many; the starts per slot in the tooltips. Block at the end of `styles.css`.
  A thin • sits between each spot and its share and the next (Sean, the same hour: "Put like a • in between each spot and it's percentage though just for
  spacing"); the five cells, Bats 2nd included, stay as they were ("keep the one that says bats 2nd ... just make it an addition").
  Five at most (Sean, the same hour: "Make it only show the top 5 so that it doesn't go onto a second row or instead if it has more make the final one be
  Other with the percentage of the other ones combined"): past five, the top four and **Other** with the rest's share combined (its tooltip lists them) —
  Miguel Rojas 2026: 6th 28% • 8th 28% • 9th 21% • 7th 11% • Other 12%, one line on a phone.

* **A darker strip under the status bar (Sean, 12 Nov 2026, a screenshot of the fall header with a pink smear under the clock, beside the football site's clean navy: "Still blurred")**: the iOS 27.2 blur lays a light wash over whatever a home-screen app draws under its status bar, and a mid-tone like the fall rust comes out pink while a dark navy comes through clean. The strip's colour is the header's (`--hdrc`) mixed 38% with black (`color-mix`), still fading into the art 8px below. Whether the app is drawing under the bar at all depends on what iOS cached at launch; swipe it closed and reopen.
* **The phone's search box clears the status bar (Sean, 9 Nov 2026, the search open with its box under the iPhone's clock: "The search bar is not
  usable here it is too high")**: the search header (`body.psearchon header.top`, fixed at the screen's top) had 8px over the box and no room for the
  status bar, so wherever the home-screen app still draws under one (until it is relaunched after the entry above, or on an older iOS) the box sat
  beneath the clock and the blur. It takes `env(safe-area-inset-top)` + 8px as its top padding and the header's colour (`--hdrc`) behind it; the
  results list follows through `--header-h`, which `setTb` measures off the header. The block at the end of `styles.css`.

* **The League tab (Sean, 11 Nov 2026: "Can you add in an ability to connect to fantasy leagues on like whatever site and do it similar to this site
  https://kaizenschanz.github.io/papa-board/ I want to be able to have it as a separate tab", then "Add it to the baseball site for now")**: a tab of
  its own — **League** in the desktop header before Settings, and a fifth tab on the phone's bottom bar (Home · Leaders · Fantasy · League · Settings,
  a two-people icon) — `#league` / `#league/<view>`, mode `league`, drawn in home's section (`#hub`, classes `home league`, so home's section and
  B-Ref table dress apply), `renderLeague` and the `lg*` block before `NAV_GROUPS` in `app.js`; CSS "The League tab" at the end of `styles.css`.
  The reference board is a Sleeper basketball board (connect, poll the league, a live draft board); this is the same idea for his baseball leagues.
  - **Where the data comes from**: the browser reads the league straight from ESPN — `lm-api-reads.fantasy.espn.com/apis/v3/games/flb/seasons/<y>/
    segments/0/leagues/<id>` with `view=mSettings, mTeam, mRoster, mMatchupScore, mStandings, mDraftDetail, mStatus` (one request, ~350 KB gzipped for
    a 12-team league), which answers a page on any site (CORS echoes the origin) for a league **viewable to the public**. A private league answers
    401: the page asks once more with `credentials: "include"` (a computer signed in to ESPN whose browser sends the cookie gets in; an iPhone never
    does) and otherwise says how the League Manager opens it up (LM Tools ▸ Basic Settings ▸ Make League Viewable to Public). It tries next season
    first (ESPN renews a league in late winter), then this one. Nothing is built for it; the league is re-read when the page opens and is over two
    minutes old, or on Refresh. **Other platforms** (checked 11 Nov 2026): Yahoo needs OAuth and sends no CORS headers — a static site can't; Fantrax's
    `fxea` API and Sleeper's API are open to browsers (CORS `*`) and Sleeper has MLB, but no public baseball league of either could be found to test
    against, so neither is wired — the page is written per platform behind `espnNorm` (a normalized `L`: teams with rosters, games, the draft,
    scoring items, slots), so one is an adapter away once Sean has a league ID to test with.
  - **Matching players**: ESPN's player ids → MLB ids through **`hist/ids.js`** (`window.DRAFT_IDS = {asOf, espn: {espnId: mlbId}, ftx: {…}}`, ~112 KB /
    48 KB gzipped; 3,849 ESPN ids) from **`tools/build_ids.py`** (Smart Fantasy Baseball's public Player ID map, a Google-sheet CSV; an id two rows give
    to different players is left out), run by `cloud_daily.py` with the MLB build (non-fatal, refetched when a week old) and by hand (`--force`);
    value-free in `ensureScript`. A player the map lacks is found by name (accents and Jr./II folded) with his club, then his side of the ball, to
    settle a tie (`lgMatch`). One with no line this season opens on his latest season from the search index. Ohtani is one ESPN player: his hitter and
    pitcher records both, in both roster tables, and one item with both projections summed in the lineup filler (as the Mock draft does).
  - **The views** (the bar: the league as its first button — a list of his leagues and "Add a league…" — then My team · League · Free agents · Draft,
    then the view's own picks; under it the count line with Refresh). Names open his page as the popup (`POP_MODES` has `league`).
    - **My team**: his roster by lineup slot in two B-Ref tables — hitters (Slot · Hitter · Tm · Pos (ESPN's eligibility) · PA · xwOBA · wOBA · HR ·
      SB · 2027) and pitchers (· IP · nERA · K-BB% · P+ · 2027) — the rates filled by their place among the season's 300+ PA / 100+ IP qualifiers as home
      does, ESPN's injury status as the red badge (IL10, IL60, DTD …), bench and IL muted; **Best pickups**: free agents who'd outscore one of his
      starters in 2027, each against his weakest starter at a slot he can fill (the league's slots through `lgRoster` and the Mock draft's
      `mkAssign` / `mkFits`); **This league**: his team (a select, or none — just following), **Use this league's scoring** (a points league: its
      items mapped to the site's categories, `ESPN_STAT`, saved as preset `lg-espn-<id>` and picked, so every points column on the site reads his
      league's rules; anything the site has no line for is named), Remove.
    - **League**: Standings (seed order; a points league adds PF · PA · **All-play** — his record had he played every team every regular-season week —
      and **Luck**, wins above that, coloured by sign), **Category standings** in a categories league (each team's season total in every category from
      `valuesByStat`, coloured by its rank, reverse categories turned over, roto points), the current (or final) matchup period's games, and
      **<next year> on paper** (each roster's best lineup by the 2027 projection under the league's scoring).
    - **Free agents**: the site's players no team in the league has, by the 2027 projection under the league's points (ESPN standard points for a
      categories league) or by this season's xwOBA (100+ PA) / nERA (20+ IP); Position and Order picks, 50 rows and Show more.
    - **Draft**: every pick (Pick · Player · Rd · Team · Pos · $ in an auction · the site's 2026 xwOBA / nERA), and in this season's points league what
      each scored (Pts · Rank · **Value** = pick (or price rank) − points rank, + = he beat where he went). Before the draft (renewed league) and during
      it, **Send to Draft mode** copies the room into Draft mode — an auction's teams, budget, team names and his seat (`auc`), and every pick so far
      into the drafted list (`lg: 1`, with team and price; his own marks stay) — and links it (`draft2027.leagueui` `feed`): while the draft runs the
      page polls `mDraftDetail` every 5 s (only on the League page or a linked Draft mode, and only while the tab is in view — `lgPollSync`), and Draft
      mode fills in each pick by itself, newest pick flashed on the League page, "Live · updated N s ago". Draft mode shows "Live from <league> ·
      Unlink" by its count (`lgDraftChip`).
  - **Storage**: the connections are **`draft2027.league`** (`{list: [{pf, id, team, name}], cur}`), in `SYNC_KEYS` so they follow him; what he's
    looking at — the view, the free agents' position and order, the draft's team, the Draft-mode link — is `draft2027.leagueui`, per device (a view
    change in the synced key would reload his other devices).
  - **Testing**: `tools/league_fixture.cjs` makes a made-up ESPN league from `data.js` (eight teams named Team 1-8, rosters dealt by playing time, a
    schedule, a snake or auction draft, live or done, points or categories; every seventh player without his ESPN id so the name match runs) — no
    one's real league. The page check's **league** step answers ESPN's API with it (`pg.route`): the connect form, a connection, his team, the four
    views, a name's popup; the quick check only opens the connect form. The phone bar step counts five tabs.
  **Then nearly black** (the same hour, a second screenshot: 38% came out taupe): 14% of the header's colour, the rest black.
* **The home-screen app got iOS's own status bar; the strip is a fade (Sean, 12 Nov 2026)**: the baseball icon had kept the old `black-translucent` setting from when it was added (Safari showed a clean top, the icon a blurred one, and no CSS change moved it), so he removed and re-added it; iOS now draws its own solid bar filled with `theme-color` (the header's `--hdrc`, else the band) and the page starts under it — the same as the football site. A site can't put art in that bar. His ask ("maybe let's try the fade ... save this if it looks bad, and make sure all the other seasonal themes are like this too"): `header.top::before` is the header's colour at the top easing out into the art over 22px — every season's art and every header style, since `--hdrc` is each one's first colour. The 14%-black strip it replaced is PR #818 in git; restore that gradient to go back.
  **The fade was taken back the same hour** (Sean: "Ok don't do the fade"): `header.top::before` is PR #818's strip again. Don't bring the fade back unasked.

* **The xwOBA build-up review's five fixes (Sean, 12 Nov 2026, after a review of the build-up: "ok do them all")**:
  1. **No piece shrink; a date window's final number regressed.** The 12 Nov piece-level shrink (a window's actual K% / BB% halves, HBP and
     xBABIP drivers pulled toward the league below 300 PA) is gone. It pulled a window's xBABIP toward the league and not toward his season,
     which put six hitters on Movers for nothing.
     - **What replaces it:** in a date window, the final numbers are regressed toward the league by PA / (PA + k) (`TW_WIN` in `app.js`):
       xwOBA 200, xSLG 200, xISO 125, xBABIP 250. It doesn't apply to a split without dates, a span of seasons, or a window holding his
       whole season.
     - **Both footings are regressed whole**, his parks' part with the rest. A window's park mix doesn't carry forward: keeping it unregressed
       read r .273 against the next 60 days, below the unregressed number's .287; regressing it too read .294.
     - **Calibration** (scratch `xw/w4.js`, 30-game-day windows → the next 60 game days, and first half → second half, 2022-26): slopes 0.88-1.09,
       against 0.29-0.65 unregressed. For xwOBA, r .287 → .294 (30 days) and .392 → .399 (halves).
     - **What stays the window's own:** the pieces (Movers and the build-ups read them). `V()` keeps the window's own totals on `t` (`txw0`,
       `txwN0`, `xwpk0`, `xslg0`, `xiso0`, the weights `t.ww`) and on `m` (`xwdW`, `dxslgW`), which the fantasy pages' expected points read.
     - **Regress small samples:** `shrinkM` skips the already-regressed keys (`WREG`).
     - **The build-ups:** in a window, the xwOBA, xISO and xBABIP build-ups each get a **Sample size** row.
     - **Home's Trending:** the top hitter reads .372 where he read .464; the card's subtitle says "regressed".
  2. **Extra power.** The xwOBA build's extra-bases piece is renamed everywhere: the build-up row, Movers' piece and its popup, Year over year,
     and xISO's "Extra power · model".
     - **What it is:** the batted-ball model's bases per non-HR hit once xHR/FB's home runs are out of its xSLG — mostly the model seeing more
       or less home-run power than xHR/FB does. It tracks his actual bases per non-HR hit at only r .18.
     - **Movers' credibility constants** are now measured on the pieces themselves (`FX_K`: xK% 55, xBB% 90, xHR/FB 125, fly balls 125,
       xBABIP 370, Extra power 830). Every hitter with 150+ PA in both halves of a season 2022-26, first half against second, k = n(1 − r)/r
       (scratch `xw/fxk.js`). Extra power repeats half to half at r .24.
  3. **Re-centred.** The piece is the season's real bases per non-HR hit, plus his gap to the model's own PA-weighted mean (`L.tphU`, a first
     pass in `talentLeague`).
     - The model's level had drifted: 1.08 against a real 1.27 in 2015. A quarter of 2015's regulars sat on the floor, and the scale (1.077)
       inflated every piece to make up for it; it's 1.037 now.
     - With all five changes, 2015 xwOBAs move up to ±20 points: Chris Carter .351 → .331, Dee Strange-Gordon .310 → .326.
  4. **One League row, order-free shares.** `twLeague(L)` opens both the xwOBA and the wOBA build-ups: the 300+ PA hitters' own K%, BB%, IBB
     rate, HBP, fly balls, HR/FB, bases per hit and BABIP. The two tables had opened about 3 points apart.
     - **Every ± is a Shapley value** (`shapley()`: the change a piece makes, averaged over every order of swapping the pieces in). This holds
       in both build-ups, in the xISO build-up (extra bases as two players, its skills half and its model half) and in Year over year (whose
       Everything else is now only the league's scale moving between the seasons).
     - Chandler Simpson 2026: xHR/FB −73 and Fly balls 0 in the old fixed order, −49 and −15 now.
  5. **Intentional walks out; a ground-ball term.**
     - **Intentional walks:** `twRaw` reads the pieces on the plate appearances that weren't an intentional walk, with his walks less his IBB
       (`c.ibb`, per 100 PA), as wOBA does. Both build-ups have an **IBB** row. Yordan 2026: .435 → .418 (IBB −15, ground balls −5) against
       his .429 wOBA.
     - **Ground balls:** `TW_GB` is 0.45 wOBA points per point of GB% against the league, added after the scale (`gbAdj`). The most
       ground-ball-heavy fifth of hitters had beaten the pieces by 4 points and the most fly-ball-heavy fifth fell 5 short, in every season.
       Held out by season, the fifths' misses go from −5.0 / −1.4 / −0.8 / +1.2 / +4.1 to −0.9 / +0.3 / −0.8 / −0.4 / −0.4 (scratch
       `xw/gbfit.js`). Next season's wOBA leans the same way (0.40 beyond xwOBA), so it's skill.
     - **Sprint speed** was tested beside it and left out. Its lean was +1.3 to +2.1 per ft/s through 2019 and −1.0 to +0.1 since 2023; the
       xBABIP's speed-on-grounders driver already carries it.
  - **Accuracy** (every 300+ PA hitter-season 2015-26, scratch `xw/cmp.js`): same-season r with wOBA .830 → .836, mean miss 15.7 → 15.4
    points. Next season's wOBA (1,819 pairs) r .562 → .563, slope .65 → .70.
  - **Movers, the park what-if and Year over year** use the same arithmetic (`twVal`, `twLeague`). The park what-if's "There" is regressed in
    a window like "now".
  - **Data:** `tools/build_career.py` mirrors it all (`tw_raw`, `TW_GB`, the two-pass `tphU`) and agrees with the page to 1e-6 on every season
    2015-26. Regenerated: `hist/career-bb.js` (only `txw txwpk xslg xslgpk xiso xisopk` move), the `hist/c/` buckets, `hist/lg/2015-2026`
    (`build_lg.cjs`) and `hist/home.js`.
  - **Glossary:** `xwoba`, `xwdiff`, `xbabip`, `xiso` and `dxslg` updated. The dxslg entry's stale "The xSLG tab shows the build-up" is gone.

* **The pitching-model review's eight fixes (Sean, 13 Nov 2026: "lets do all 8 pieces")**, from a review of Stuff+ / Pitching+ and their expected rates
  (scratch `pm/`: every pitcher-season 2020-26, the 2015-19 seasons the models never trained on, and the 5 / 7 Oct copies of the files from before and
  after the 2026 retrain):
  1. **The reference bar follows the season.** `build_data.py` writes `meta.refMinPA` = 300 × games played / 2,430 (50 at the least, 300 once a full
     slate is in), the way `build_history` already does for past seasons; the app's `REF_PA` is 300 and `effMin` scales the Min box by `refPA / 300` for
     the current season early on. Before this the 300-PA / 300-BF "league" (percentiles, xwOBA's league row) was empty until June. A 60-PA season-to-date
     line in April is still not regressed the way a 60-PA window in September is (small, left).
  2. **Command+ replaces Location+; Pitching+ = Stuff+ + Command+ − 100.** `V()` (after the xBB% line): Command+ = 100 + 100·kBB·(league xBB% − his xBB%)
     / lgERA, xBB% from `XBBF` (Strike%, 1st-pitch, 3-ball), pulled to 100 by BF / (BF + 150) (`CMD_K`); `m.sloc` is Command+, `m.pitch` the sum, `m.pwhf`
     the Whiff+ stuff half, `m.pbb` Batted-ball+ + Command+ − 100. The old values stay as `m.pitch0` / `m.sloc0` and `rateFit` reads those, since the
     K% / BB% fits were trained on them. A file without the count-state rates (`cmdp` false) keeps the location grades. Per pitch (`xAdj(r, off)`,
     `cmdOff(p)`): Pitching+ = the pitch's Stuff+ + his Command+ − 100, so the All pitches row equals the headline; the column is Cmd+. Why: Location+
     (a location model that only saw swings and contact) had no relation to walks (r −.01) or Strike%, predicted nothing next season (next nERA +.08, BB%
     +.03) and made Pitching+ forecast worse than Stuff+ (next nERA −.62 vs −.65, K-BB% .55 vs .59, 2025 → 2026). New: Command+ → next BB% −.51 (repeats
     .53), Pitching+ → next nERA −.63 vs Stuff+ −.62 and K-BB% .63 vs .59 (2020-26 pairs). The build still stores the location-model grades (`pitching_grade`),
     which `hist/similar.js` and `lgRatesP` read; the card / lists / board read the new numbers.
  3. **Small samples**: the Spring and Year-over-year arsenal tables show Stuff+ alone (the Pitching+ column is gone — a camp's pitches can't grade
     command), Command+ is pulled to 100 by BF, Movers' pitchers are nERA-based already. (Stuff+ on 20-60 BF predicts next K% at .51 vs K%'s .30.)
  4. **Even / odd folds.** `tools/models/train_stuff.py` trains two sets, one on the even seasons and one on the odd, and writes `{"folds": {even, odd},
     "trained"}`; `load_stuff_models(season)` scores a season with the set that never saw its parity (a 2027 season uses the even set), so no season's
     expected rates are in-sample and a November retrain no longer moves them (retraining with 2026 in had moved each pitcher's expected whiff rate
     20-30% of the way to his actual one: S0 → S2, r with Whiff% .73 → .85 stuff-only). `add_stuff(..., season=)`: `build_history` / `build_milb` /
     `build_data` pass it; the old single-set file still loads. Checked on synthetic frames (scratch `synth_fold.py`); the real retrain is Actions →
     Train Stuff+ models (dispatched 13 Nov 2026 after this merge, it rescores everything). On 2015-19, seasons never trained on, Stuff+ → next nERA is −.51
     (nERA itself .55) against −.60 on trained seasons — expect live seasons to look like that.
  5. **`season` and `relsd` are no longer model inputs** (`STUFF_UNUSED`; still computed by `stuff_features`).
  6. **The level shift is per pitch type** (`xLevel().pt`, 2,000+ swings / balls in play per type): a new season drifts by type (2026 before its retrain:
     curveballs −2.3 whiff points, sliders −1.8, kick-changes −3.1, four-seamers +1.1). `xAdj` and the season-arsenal branches of `stuffRatesRaw` /
     `pitchRatesRaw` use it (`lv: true`); windows keep the league shift. The models' tree cap is 600 rounds (was 400; the whiff, swing and swing-foul
     models had stopped at the cap still improving).
  7. **Whiff vs expected reads "about half comes back"** (`wgap` glossary): on seasons the models never saw, the gap repeats at r .5; 2-4 over fell 1.6
     (74% fell), 4+ over 2.8 (92%).
  8. **xnERA is built on the stuff-only expected rates** (`XN_STUFF`): next nERA R .600 vs .590 for the location-based, repeats .71 vs .68 (2020-26 pairs);
     `nERA + Stuff+` still reaches .66.

* **Barrels out of the xHR/FB fit; exit velocity alone (Sean, 14 Nov 2026: "remove barrel rate from the xwoba build up and also remove it from the
  xBABIP and xHR to fb ratio as well", after tests of what forecasts)**: xHR/FB is the season's league HR/FB moved by **FB EV 1.364, EV90 0.822 and
  Pull FB% 0.097** — `XHRFB.e` in `app.js`, the first tier `hrfbFit` tries (the 16 Oct barrel tiers stay as fallbacks for a file without FB EV /
  EV90 / the pull share) — everywhere it's built: talent xwOBA (`TW_USE_EV` is true again; `tools/build_career.py`'s `TW_USE_EV` too), xSLG / xISO
  (they take the same home-run piece), the xHR/FB tab and its build-up (steps FB EV · EV90 · Pull FB%), the by-season table (its **FB Brl%** column
  is **EV90**, the In Split row and the career row too), Movers' xHR/FB inputs, Year over year's skills, the Leaderboard's xHR/FB column and the
  glossary. **xBABIP had no barrel input** (its nine drivers are LD%, Popup%, GB EV, GB pull, LD EV, LD pull, Oppo%, FB%, sprint), so there was nothing
  to remove; Barrel% by type stays on the Batted Ball Quality tab, the Leaderboard and the card as a description of contact, not an input.
  - **Why** (scratch `xw2/ev.js`, `ev3.js`, `br.js`; every hitter-season 2015-26, park-neutral, each season centred): first half → second half wOBA
    (2,411 hitters with 150+ PA a half) r .416 → **.434**, better in 10 of 11 seasons; next season (1,819 pairs, 300+ PA both) .558 → **.564**, 6 of 9;
    the same season .827 → .792 (barrels describe a season, speed forecasts it). A 75 / 25 blend of the two xHR/FBs gets most of the gain (.432 /
    .565 / .805) and wasn't taken.
  - **What a barrel adds beyond speed** (`br.js`, 300+ PA): 79-86% of FB Brl% is FB EV + EV90 already; Barrel% itself repeats year to year at r
    .71 (FB EV .77), but the part speed doesn't explain — the launch angle landing in the window — repeats at **.12** and its correlation with next
    season's wOBA is **−.008**. A real trait, a noisy extra.
  - **Also run and not shipped**: shrinking each piece toward the league by its own reliability (the Movers constants `FX_K`) costs .010 in both
    forecasts at any strength and .05-.08 of the same season; the ball-by-ball model (`dxwOBA`) is .885 for the same season and .367 / .522 for the
    second half / next season, against the build's .416 / .558, and blends only add when the exit-velocity fit is in; an all-expected build (no
    actual K% / BB% halves, league HBP) with exit-velocity xHR/FB reads .424 / .552 / .752. Those three are in the 14 Nov chat, not the site.
  - **Data**: `hist/career-bb.js` (only `txw txwpk xslg xslgpk xiso xisopk` move: mean −.0003 / −.0010 / −.0007, a few hundredths at the tails on
    small samples), the `hist/c/` buckets, `hist/lg/*` and `hist/home.js` regenerated; app and file agree within .0005 over 2,189 hitter-seasons
    (scratch `xw2/agree.cjs`). The xwOBA build-up's xHR/FB and the tab's can sit a few tenths apart (the build centres on the 300+ PA hitters
    PA-weighted with a +0.096 constant; the tab on the FB-weighted league).

* **The build's forecast test on every season, and two terms added (Sean, 14 Nov 2026: "test on all possible historical data to try and find the most accurate and most predictive model that truly measures a players skill")**:
  - **Removing the actual halves was tested first and rejected** (Sean: "go with your suggestion ... minimize reliance on noise"; scratch `xw2/allexp.js`, every 2015-26 hitter-season, pieces from `V()`): all-expected K% / BB% (no actual halves) read first half → second half .434 → .424, next season .564 → .555, same season .792 → .759; HBP at the league rate another −.002, Extra power at the league rate −.02 more. Actual K% and BB% are mostly skill (repeat at r .83 / .71), so they stay: half and half is within .001 of the best split for forecasts (35-65%). The earlier "−.006" was an under-estimate.
  - **A held-out search over the 150-odd hitter stats `V()` carries** (scratch `xw2/an1-an4.py`; the shipped xwOBA as base, each stat season-centred, leave-one-season-out ridge, then the same with the selection nested inside each fold). Only two stats held up on both tests, in 2015-19 and 2021-26 alike: **EV90** (+) and **LD%** (−). Everything else was fold-specific (the nested selection picked a different set every season), aging (age adds +.008 next season but is not skill) or park (`pkk`). A boosted-tree on every stat was no better than the ridge on those two.
  - **Shipped**: `TW_GB` (app.js `gbAdj` / `gbParts`, `tools/build_career.py` `TW_GB`) is now `{gb: 0.45, ev90: 1.4, ld: −1.1}` wOBA points per unit against the league's 300+ PA hitters, added after the scale as before (`t.gba`). The xwOBA build-up shows it as three rows (Ground balls, EV90, Line drives); Expected-vs-actual calls the piece "Contact adjustments". Why they work: the xBABIP's LD driver credits a line-drive rate that repeats at only r .33 at full weight, so LD% gets some of it back; hard contact pays on balls xHR/FB and xBABIP price only part of. Fixed constants (no refit per fold): next season's wOBA r .568 → .575, first half → second half .431 → .459 (better in 11 of 11 seasons with maxEV + LD%; EV90 10 of 11), early and late seasons alike. **Same-season r with wOBA falls .827 → .812** — the trade the method accepts (LD% luck explains a season, not the next one). Xslg / xiso / xBABIP pieces are unchanged.
  - **Regenerated**: `hist/career-bb.js`, `hist/c/*`, `hist/lg/*`, `hist/home.js`; app and file agree within .0005 over 2,189 hitter-seasons.
  - **Tested, not shipped**: Max EV in place of EV90 (same, but a max depends on the sample's size), pulled fly-ball share (+.002), Mix wOBA (+.001), barrels by type (+.001-.004), IBB, fouls per contact, sprint, plate discipline, age (not skill).

* **No top bar on a phone; the logo is Home; Search is the fourth tab; League is a Fantasy page (Sean, 14 Nov 2026, from a screenshot of the fall header: "do away with that top header ... move the search bar to be where the league button is at the bottom, and put the league button as a tab in the fantasy tab / make the up top thing that's currently brown be the color of the regular site theme ... light blue with a red border / replace the home button with the logo that is at the top left")**:
  - **Top**: the `.phtop` bar (logo, date pill, search) is gone — `app.js` no longer builds it, `.phtop` is `display: none` — and `header.top` is only the strip under the status bar: the scheme's band colour (`--band2`) over its 3px red rule (`--phsep`), whatever season art or header theme is on. `--hdrc` is the band on a phone (`styles.css` override, and `HDR.sync` drops the art colour there), so the iPhone's status area, the page's top bounce and the open search's header are the band too. Fall's leaf header and every header theme still draw on a desktop. The date line is home's first line ("2026 MLB · games through …").
  - **Bottom bar**: Home (the site's logo — `icons/logo-fg.png` on the band in a white-edged rounded tile, the word Home under it) · Leaders · Fantasy · **Search** (a button where League was; it opens the player search as the top bar's did, `pSearch`, and lights while open) · Settings. The leaf art on the bottom bar stays.
  - **League** is a Fantasy page: the Fantasy tab lights on it (`data-modes="draftmode league"`) and remembers it (`LAST_PAGE`), `FANTASY_PAGES` lists it after Mock draft, and the League page's bar — and its connect form — start with the same page picker as the other Fantasy pages, so a phone can leave it. A desktop keeps its header League link.
  - The page check's phone-bar step now wants four links and a button, the logo, no `.phtop` and a header under 60px; its two searches click `.pbar .psbtn`.

* **The Titans blue measured off the uniform (Sean, 14 Nov 2026, with a photo of the white Titans jersey: "idk if the titans theme needs to be adjusted at all to perfectly fit this beauty of a uniform but do what needs to be done")**: the photo's light blue (sleeve stripes, numerals, pants; median of the blue-ish pixels, scratch `xw2/samp2.cjs`) is **#59a9d8**, a clearer sky blue than the Carolina #7bafd4 the scheme had used since 6 Oct (which read dusty beside it); its red trim reads #cc2c39 in sunlight (the scheme's #c8102e stays) and its navy details #022d51 (the scheme's #0c2340 type stays). `themes.js`'s `titans` scheme (light and dark) takes **#5aa9db** for `accent`, `accent-2` (every band), `btn`, `tab-fill` and the wash; white type on it reads 2.6:1 against Carolina's 2.3. The `:root` fallbacks in `styles.css` follow so the first paint matches. Nothing else changed: white ground and cards, navy type, the red stripe under each band. Other schemes (Carolina, the Jets looks, UNC) keep #7bafd4.

* **A solid white top strip; fall is only the leaves (Sean, 14 Nov 2026, from the phone with the status bar washed out: "the top is currently a see through color and I'd like it to be a solid white that doesn't get blurred with a bottom border that is both the titans blue and red / make the bottom bar on the page no longer the fall theme. Simply make the fall theme the falling leaves and the leaves on the page")**:
  - **The strip** (a phone's `header.top`, closed and with the search open): the page's own surface colour, solid — iOS 27.2 blurs and lightens whatever sits under its status bar, so a band-blue strip came out pale and translucent; white comes out white — over a 3px line in the scheme's band colour and the 3px red rule (`--phsep`), drawn as a gradient on the header plus its border. `--hdrc` (the page's top bounce, the `theme-color`) is the surface on a phone. The open search's header is the same white strip, its Cancel in the ink colour.
  - **Fall** is the falling leaves and the leaf piles only: the season no longer paints a leaf header (desktop: the plain band) or a leaf bottom bar, and `HDR.sync` no longer gives the bar or `--hdrc` fall art. Appearance ▸ Header ▸ Fall still draws the leaf header (and bottom bar) when picked.

* **The home-screen icon in the Titans colours (Sean, 14 Nov 2026: "make the baseball app have a titans themed logo too")**: `icons/icon-{512,192,180,32}.png` are the same Bauers-and-baseball drawing recoloured (scratch `xw2/icon.cjs`, headless canvas, from the 24 Oct files): the Carolina-blue ground is the Titans light blue `#5aa9db`, the black silhouette is Titans navy `#0c2340` (its cream outline kept), the stitches stay red. `icons/logo-fg.png` (the bottom bar's Home tile) is re-cut from it. iOS keeps the icon it saved when the app was added — and **removing the app deletes its saved rankings, tiers, drafted players, presets and Appearance** (see §11): Export the lists or turn Sync on before removing and re-adding it. The browser tab / PWA manifest pick the new files up on their own.

* **The logo framed red and white (Sean, 14 Nov 2026: "the logo instead has a red outline and a white outline inside the red outline those are both on the outside of the logo")**: the home-screen icons (`icons/icon-{512,192,180,32}.png`, scratch `xw2/frame.cjs` from the Titans drawing) are a red ring (the outermost 18px of 512), a white ring inside it (another 18px), then the whole drawing at 440px inside both — the rings follow iOS's corner radius, so its mask leaves them even. The bottom bar's Home tile (`img.plogo`) wears the same: a 2px white border inside a 2px red ring. `logo-fg.png` is unchanged. Same remove-and-re-add warning as the Titans icon entry above.
  **Red as thick as the white (Sean, 14 Nov 2026: "make the red be identical to the white just outside of it")**: both rings are 20px of the 512 icon and follow iOS's superellipse (exponent 5) rather than a round-cornered square, so the mask leaves the red the same width as the white all the way round, corners included (the first cut's circular corners let iOS's deeper curve thin the red there). The red fills the square behind them so no corner is transparent (iOS would paint it black); the drawing is 432px inside both.
  **Thinner, so it reads as an outline (Sean, 14 Nov 2026: "that outer red doesn't look like an outline tho it just looks like a background color")**: 20px of red read as a background, so the rings are 9px each (still equal) and the drawing is 476px inside them; the red still fills the square behind them (a transparent corner would be painted black), which iOS's mask trims to the ring.

* **The Titans look through the rest of the site (Sean, 14 Nov 2026, from the Leaderboard on his phone: "make that be the logo that shows on the bottom bar too for home and also make the entire site have the titans theme like every aspect ... make the table outline be red and make the bottom area page selector be the blue and make the bottom bar be titans themed completely as well")**:
  - **Tables**: the `titans` scheme sets `xlt` (`#c8102e`), so every table's frame ring and thick lines (group breaks, header foot, frozen-column edge) are red; its `outline` is Titans navy (`#0c2340`) instead of black for buttons, boxes, menus and the filter bar. Cell lines stay the thin dark `--xl`.
  - **The page-number bar** under a table (`#pagerbot.phbot`, Fantasy's `.fphbot`) is the band's blue with white buttons, the current page navy and "Per page" in white.
  - **The bottom bar** (every scheme, from the band colour): the band's blue over the 3px red rule, white icons and words, the current page a white capsule with navy type. The Home tab is the app icon itself (`icons/icon-192.png`, with its red and white rings), 32px with rounded corners and no border of its own. The leaf art of an explicit Header ▸ Fall no longer reaches the bar.
  **Thicker rings (Sean, 14 Nov 2026, from his home screen and the bar: "I want the red and white outlines to be a bit thicker")**: the icon's rings are 17px each of 512 (was 9; the drawing 444px inside). The bottom bar's Home tile is now `icons/logo-tile.png` (the drawing alone, 96px) with the rings drawn by CSS — 2.5px white inside 2.5px red round a 24px tile — since the icon's own rings shrink to about a pixel at that size. On the Home page the tab's white capsule hides the white ring, so the tile reads red-ringed there.

* **The status area and the Titans polish (Sean, 14 Nov 2026, from the home screen and the app: "update and adjust anything that make it look exactly perfect and like the titans theme")**:
  - **Why the top read red**: the home-screen app's status bar is iOS's own (`apple-mobile-web-app-status-bar-style` `default`, page starts under it, `env(safe-area-inset-top)` 0), and iOS tints it from the top edge of the page — which was the 3px blue and 3px red lines alone, a muddy red. A phone's `header.top` is **16px of white over the two lines** now (plus the inset where an app draws under the bar), so the top edge iOS samples is white; `theme-color` (`index.html`, `themes.js`, `HDR.sync`) is the page's surface colour on a phone. The earlier 9 Nov / 12 Nov entries about the translucent bar stay history.
  - **Boards**: the Rankings / Draft mode board's red frame is square (the warm pass had rounded it) with no navy box inside it; the Bio and Playing time boxes on a player's page are framed in the tables' red (`--xlt`); the Per page box in a blue page bar keeps its ink type (it had turned white on white).
  - Checked by phone screenshots of home, the Leaderboard, Pitching+, Rankings, the Fantasy leaderboard, Settings and a player page (scratch `xw2/pages.cjs`); a true inset is emulated by swapping `env(safe-area-inset-top)` for 47px (`xw2/inset.cjs`).
* **The Home tab is the house again (Sean, 14 Nov 2026: "don't make the icon be the home button on the bottom it makes it look awkward when selected")**: the bottom bar's Home tab draws the house glyph like the other tabs; the logo tile (`icons/logo-tile.png`, `img.plogo` rules) stays in the repo unused. The home-screen app icon keeps its rings.

* **The season table as Baseball-Reference draws it (Sean, 14 Nov 2026, beside Ichiro's B-Ref table: "something about the baseball reference table feels off on the site, it doesn't look identical to the baseball reference formatting which i'd like it to")**: the block at the end of `styles.css` restyles the player page's season table (`.sblock`, its Regular Season / Playoffs tabs, title and links) to B-Ref's dress, in the scheme's colours. The column names are bold accent-coloured type on B-Ref's light grey (no filled band, a 2px grey line under them); the rows are white with thin grey lines (dotted across, solid down); the frozen columns' edge and the group breaks are one 2px grey line; the totals rows are light grey and bold with the same dotted lines, their label running across Season / Age / Team; the table and its tabs sit in one thin grey frame — the red ring and shadow of the other tables are off here — with the picked tab a solid accent tab and the other plain accent type; the title ("Standard batting") and Show minors / Glossary are accent-coloured. B-Ref's maroon is the scheme's red (`--phsep`; on the flat schemes it follows their own rule colour). The site's heat fills (xwOBA, K-BB%, nERA, the leaders' bold / bold italic) stay. Only this table: the Leaderboard, Fantasy, Pitching+ and the card tabs keep the blue-band dress. Year / team links and stars aren't drawn (B-Ref's go to box scores).
* **Red cell lines (Sean, 14 Nov 2026: "also make the smaller lighter black outlines on the table be red too")**: the `titans` scheme sets `xl` (`#c8102e`) beside `xlt`, so every table's thin cell lines are red as its frame and thick lines are (themes.js writes `--xl` / `--xlt` in light mode). The Baseball-Reference-style season table takes the same red for its thin lines (a 55% / 70% tint for the solid / dotted lines, the full red for its frame and 2px edges) instead of grey; schemes that set no `xlt` keep its grey.
* **Every table in the Baseball-Reference dress; the tab strip closed up (Sean, 14 Nov 2026, of the season table: "I love this table format but (a) make all other tables like this and (b) correct that weird gap between the table and the regular season playoff selector")**: the 14 Nov B-Ref block in `styles.css` is no longer scoped to `.sblock` — every `table.sbt` (the card tabs' tables, home, Pitching+, Bullpens, Movers, Fantasy, Claude rankings …) and its frame (`.sbscroll`, `.brscroll`, `.fscroll`, `.pbscroll`, `.stuffscroll`, `.rawscroll`, `.gframe`) wears it, with its variables on `:root`; cells with an inline fill (the heat) keep it. The sorted column's name is ink with a 3px accent rule under it (it was a lit fill). The Leaderboard / Rankings grid (`body.brlb`) gets the same: a light-grey header row with accent type, a thin frame, dotted row lines, the sorted name ruled. The page-number bar under a table stays blue. **The gap**: the Regular Season / Playoffs strip had an 8px gap above the table (the old design overlapped them by −8px); its bottom margin is −8px again, so it sits flush on the table's frame. Not covered, because they aren't `table.sbt` or the Leaderboard grid: the Mock draft room's tables, Settings tables, and the older card tables (`.ubt`, `.rawt`) — a screenshot of one would say.
* **The phone's top strip: a thick red foot with a shadow (Sean, 14 Nov 2026: "make the top of the site have a thick red bottom with a shadow below instead of no shadow and a blue and red bottom border ... so the header colors are still blue with white text")**: a phone's `header.top` is the white strip (16px over the status area, so iOS tints it white) with a single 6px red rule at its foot and a soft shadow (`0 4px 10px` navy at 28%) falling on the page — the blue line is gone. The blue bands with white type below it (the player page's bar and band, the table headers' accents) are unchanged. This is a shadow asked for; the earlier "no shadows" notes stand for everything else.
* **The classic tables back; today's table changes reverted (Sean, 14 Nov 2026: "let's just stick with the classic table theme and revert every change you made to any of the sites existing tables")**: out of `styles.css` — the Baseball-Reference dress of the season table and of every other table (PRs #843 / #845), the red thin cell lines (#844), the blue page-number bar under a table and its button / Per page rules (#839), the Rankings board's square frame, Per page ink and the red-framed Bio / Playing time boxes (#841). Out of `themes.js` — the `titans` scheme's `xlt` / `xl` (the table frame and lines are the site's own again, dark on a thin line). `TABLE_SANS` is **true**: the site default is Appearance ▸ Tables ▸ **Classic** (the Source Sans tables with the blue header band, ~28-30px rows); a device that picked a table look keeps its pick. **Kept** (not table changes): the Titans blue, the navy outlines on buttons and boxes, the white top strip with the thick red foot and shadow, the bottom bar and its Search tab, the app icon, and the xwOBA build (EV90 / LD%).
  **The page-number bar stays blue (Sean, 14 Nov 2026: "the only change to keep is make the page selector color blue and not grey")**: the bar under the Leaderboard / Rankings and Fantasy tables (`#pagerbot.phbot`, `.fphbot`) is the band's blue with white buttons, the current page navy and "Per page" white, its box ink — the one table change from the reverted set that stays (the five rules at the end of `styles.css`).
* **The selector bar in the scheme's blue (Sean, 14 Nov 2026: "make the top selector where it has like leaderboard position stats splits etc be in titans theme too")**: every `.sbviews` bar (the Leaders and Fantasy pages' picker + Position / Stats / Splits / Dates / Table format, Movers' and Bullpens' buttons, the player page's table switch) is the band's blue with white labels; the picked or open button is a white tab with ink type; the page picker's divider and chevron are white. The scheme's own colour, so Jets / Cleveland / … follow theirs; a colour set under Appearance (`data-fbar`, the Filter bars role) keeps its own. The block at the end of `styles.css`.
  **Red outline (Sean, 14 Nov 2026: "can you give it a red outline")**: the bar has a 2px red (`--phsep`) outline.
* **The top strip red over a blue foot (Sean, 14 Nov 2026: "make the top area red with a blue bottom bar instead of white with a red bottom")**: a phone's `header.top` is the scheme's red (`--phsep`) — 16px over the status area, which iOS tints from the top edge of the page, so the status bar reads red — with a 6px band-blue rule at its foot and the soft shadow below; the open search's header is the same with a white Cancel. `theme-color` (`index.html`, `themes.js`, `HDR.sync`) and `--hdrc` are the red on a phone. This reverses the 14 Nov white strip (its notes above stay as the reason it was white).
* **The phone's top bar back; no highlight on the bottom bar (Sean, 16 Nov 2026: "right now the bottom bar shows a white highlight over what page is selected, get rid of that and then also bring back the upper bar thing that has the app logo when it was last updated thru and the search bar up top")**: `.phtop` is built again (app.js's bar block): the logo at the left (home), the "Thru" / "Final thru" pill in the middle, search at the right, on the band's blue inside the red strip; Search left the bottom bar (Home · Leaders · Fantasy · Settings). The bottom bar's current tab is white bold with no capsule, the others at 70%. The 14 Nov "no top bar" note is history for the top bar.
* **The top bar red like the status area (Sean, 16 Nov 2026: "make the upper bar the same color as the one that houses the iphone battery and time ... make it all one color")**: a phone's `.phtop` is the scheme's red (`--phsep`), so the status area, the strip and the bar are one red over the blue foot.

* **The minimal pass (Sean, 17 Nov 2026: "do 1, 2, 5, 6, 8")**: hitter tabs are xwOBA · Batted balls · vs Pitch type · Year over year (+ Fantasy) —
  xHR/FB, xBABIP, xK% / xBB% and xISO are folded sections under the xwOBA tab (`fold()` in `renderBelow`, drawn the first time opened), Mix sits
  above Batted Ball Quality as Batted balls; pitcher tabs are Pitching+ (nERA folded under it) · Game Logs (Workload folded under it) · Year over
  year; a saved `pbtab` of a folded tab maps to its new home. The xwOBA build-up is seven rows (Strikeouts, Walks with IBB, Hit by pitch, Home runs
  = fly balls + xHR/FB, Hits on balls in play with the GB% lean, Extra bases, then Park); each row's ± is the sum of its pieces' Shapley shares.
  The hitters' Standard column set is xwOBA (headline) · park-neutral xwOBA · wOBA · AVG · SLG · K% · BB% (`state.lb.min17` moves a saved old
  Standard / slim list once). Small tables (card tabs, home) wear a 1px line and no shadow; the thick ring stays on the Leaderboard, the season
  table and the boards. Same day: the 14 Nov EV90 and LD% corrections came out of `TW_GB` (GB% stays), and UNC is the default scheme (`unc1`).

* **The 17 Nov 2026 look (Sean, after the minimal pass, in many small asks)** — the blocks at the end of `styles.css` (each says what it does):
  - **Type:** Manrope everywhere (`themes.js`' `DRAFT_LOOK`, class `oldlook` on `<html>` brings back the earlier look per device; Settings ▸ Appearance ▸ Look ▸ New / Classic). The branch `design-before-manrope` holds the site as it was before. The "heat as coloured numbers" part of the new look was taken back (`pctStyle`'s new-look branch is behind `if (false)`); heat cells are filled again.
  - **Lines:** every table line is 1px (`--xlw` / `--xlg` forced to 1px); no soft shadow on any table or box — only the site header, player header and bottom bar keep theirs.
  - **Table headers:** a title row light blue and centred, column names navy with white type (`table.sbt thead`), a sorted column's name light blue. The Leaderboard matches home's tables: 34px rows, 12px type, navy header and navy page bar, league leaders bold italic.
  - **Season table** (player page, `seasonBlock`) and **every card-tab table** (`renderBelow`'s observer): `gapWatch(table)` adds an empty `td/th.gapc` column after each group (`.ge`, not the frozen `.f3`); the gaps are transparent with no lines in them; the frame is sides-and-top only (`box-shadow`), the bottom line drawn inside the last row's cells (`inset` shadow, which the iPhone doesn't clip) so it stops at the gaps. Don't put a full ring back on these scrollers: it draws a line across the gaps.
  - **Season table only:** fits the screen (`max-height` from `--appvh` / `--pbar-h` / `--header-h`, no minimum, so a short career is only as tall as its rows) and scrolls inside itself with no bounce (`overscroll-behavior: none`); column names sticky at the top; the two totals rows sticky at the bottom (`--toth` = the last row's height, set by `gapWatch`) with a 1px line over them; the Regular Season / Playoffs strip 30px with 12px bold type, the picked tab an inset navy block, framed all round, flush on the table (`margin-bottom: -8px`).
  - **Player header:** one line at its foot — under the band at rest, under the sticky bar (`.pgbar.stuck`) once the band has scrolled away; `.pgrule` is hidden.
  - **xwOBA build-up rows open their components** (`buildUp.kids`): Strikeouts ▸ Weighted K% ▸ K% / xK%, Walks ▸ Weighted BB% ▸ BB% / xBB% + IBB, Home runs ▸ Fly balls / xHR/FB, Hits on balls in play ▸ xBABIP / GB%.
  - **No seasonal effects or holiday headers** (`seasonFx`'s `get()` returns off; `HDR`'s list is the plain styles only; the Appearance row is gone).
* **Watch moved into Filters (Sean, 17 Nov 2026)**: the player page's ☆ Watch / ★ Watching button is the first row of his Filters window ("Watch
  list"), not a cell of the Year · Level · Filters row. Home's tables already wear the season table's sizes (34px rows, 12px Manrope, navy header,
  1px lines); Sean asked them to stay without the white gap columns. Unreachable stylesheet rules (a selector needing a class or id that `app.js`,
  `themes.js`, `index.html` and `defaults.js` never write) were removed, checked by every element's computed style on 18 pages × phone light /
  phone dark / desktop.

* **Batted-Ball Distribution is GB% · Popup% · Pull% · Mix wOBA (Sean, 17 Nov 2026: "get rid of mix xbabip, show just gb% and pop up % and pull % instead of pull fb%")**: `PCT_COLS_H`'s last section; FB%, LD%, Pull FB% stay Leaderboard columns, Mix xBABIP left `LB_EXTRA_H` (still computed). Year to year, 300+ PA both seasons 2015-26 (1,819 pairs): GB% r .76, FB% .76, Air% (LD+FB) .72, Pull FB% .71, PU% .68, Pull% .68, LD share of air .65, LD% .41.
* **xK% off the hitter card (Sean, 17 Nov 2026: "get rid of xk% showing too")**: Contact is Z-Contact% · O-Contact% · Whiff% · K%; xK% stays a Leaderboard column and an input to xwOBA.
* **Batted-Ball Distribution reordered (Sean, 17 Nov 2026)**: GB% · Popup% · FB% · LD% · Pull% · Mix wOBA.
* **Air% and Pull Air% back (Sean, 17 Nov 2026)**: Batted-Ball Distribution is GB% · Popup% · Air% (LD + FB) · Pull Air% · Mix wOBA.
* **Pull Air% is ours (Sean, 17 Nov 2026)**: `pullair` = pulled line drives + pulled fly balls over every ball in his Mix buckets (bunts out), set in `V()` from `ctx.mix` (a window follows), ranked through a `SIDE_H` def; Savant's Pull Air% (`pull`) stays a Leaderboard column.
* **Batted-Ball Quality is Bat Speed · Barrel% · EV on FB · EV on LD · EV on GB (Sean, 17 Nov 2026)**; Avg EV, Hard-Hit%, EV90 and Max EV stay Leaderboard columns.
* **Mix xBABIP back (Sean, 17 Nov 2026)**: under Mix wOBA in Batted-Ball Distribution, and a Leaderboard column again.
* **Batted-Ball Value (Sean, 17 Nov 2026)**: a hitter-card section under Batted-Ball Distribution — Mix wOBA · Mix xBABIP · xISO (an `xiso` `SIDE_H` def so the pool ranks it); Distribution is GB% · Popup% · Air% · Pull Air%.
* **FB% and LD% in Air%'s place (Sean, 17 Nov 2026)**: Batted-Ball Distribution is GB% · Popup% · FB% · LD% · Pull Air%; Air% stays a Leaderboard column.
* **Expected ISO and Expected BABIP sections (Sean, 17 Nov 2026)**: in place of Batted-Ball Distribution and Batted-Ball Value — Expected ISO = FB% · Pull FB% · GB% · Popup% · EV on FB · xISO; Expected BABIP = LD% · Popup% · EV on LD · EV on GB · xBABIP.
* **Expected ISO is GB% · Air% · Pull FB% · EV on FB · xISO (Sean, 17 Nov 2026)**.
* **Batted-Ball Distribution back over Expected ISO (Sean, 17 Nov 2026)**: Distribution = GB% · Popup% · LD% · FB% · Pull FB% · Mix wOBA; Expected ISO = EV on LD · EV on FB · xISO.
* **Mix wOBA heads Expected ISO (Sean, 17 Nov 2026)**: Expected ISO = Mix wOBA · EV on LD · EV on FB · xISO (Mix wOBA stays in Batted-Ball Distribution too).
* **A Similar tab (Sean, 17 Nov 2026: "a similar players tab that basically ranks the similar players in order of what player-year is the most similar and then it shows the different areas and how similar they are in those areas")**: the last tab on both cards (`BTABS_H` / `BTABS_P`, `renderSimilarTab`): `similarAcross(p, 15)`'s fifteen closest player-seasons (each player once, at his closest season) from `hist/similar.js`, as a B-Ref table — Rk · Player 'YY · Tm | Overall: Match · Style · Skill | every style stat | every skill stat — each cell 100 − the percentile gap (both ranked within their own seasons), heat-filled, a stat's tooltip giving both percentiles; a name opens that season (in the popup when it's up). Full MLB regular seasons only, like the cross-season Similar row; a window, split or minors card gets a note.
* **Similar is every season, weighted by area for hitters (Sean, 17 Nov 2026: "dont hide any other seasons", then "50% profile, 30% quality, and 10% discipline and swing and miss", "with quality build xwoba into that too")**: `similarAcross` keeps every matching season (a player as often as he matches). For hitters the match is a weighted mean of the stat-by-stat percentile gaps (`SIM_HG`): batted-ball profile 50% (Air%, GB%, PU%, Pull Air%), quality 30% (xwOBA 15, Avg EV / Brl% / HH% / EV90 / bat speed 3 each), swing and miss 10% (Whiff%, K%, Z-Contact%), discipline 10% (Chase%, Z-Swing%, BB%), +4 gap for the other batting side. The Similar tab shows Match and the four area scores, then each stat grouped by area. Pitchers keep the style / skill match. Wood 2026: Yelich '20, De La Cruz '26, Anthony '25, Soto '20, Yelich '16.
* **Archivo in Manrope's place (Sean, 17 Nov 2026, from screenshots of Yelich's 2018 page in thirteen fonts: "lets do archivo")**: the new look's face is Archivo (`themes.js` loads 400-800, the `:not(.oldlook)` rules in `styles.css`); Appearance ▸ Look ▸ Classic still brings back the old look.
* **Manrope back (Sean, 17 Nov 2026: "ok lets go back to the prior font")**: the Archivo entry above is history; the new look's face is Manrope again.
* **xK% under K%, xBB% under BB% on the hitter card (Sean, 17 Nov 2026)**: Contact ends K% · xK%, Swing Decisions ends BB% · **xBB%** (`xbbh` = the talent build's `xbbFit`, set in `V()` beside `xiso`, a `SIDE_H` def so the pool ranks it).
* **Best seasons on home (Sean, 18 Nov 2026: "a table that shows top seasons by xwoba all time")**: a home section under the leaders — the top 15 (10 on a phone) MLB hitter-seasons 2015 on by the site's xwOBA, 300+ PA (110 in 2020), with his parks or park-neutral as the switch says; a name opens that season's page. Data: `hist/topxw.js` (`window.DRAFT_TOPXW = {pk, n}`, top 25 each, ~4 KB) from `tools/build_topxw.cjs` (hist/career-bb.js + the search index), run by `cloud_daily.py` after each career build; value-free in `ensureScript`.
* **Home Movers Δ readable (Sean, 18 Nov 2026)**: the home tables' Δ cells (`td.up`) were coloured `--stripe-line`, which is transparent on UNC and other schemes; they are a fixed red now.
* **Best seasons last on home, all red, a Leaderboard link (Sean, 18 Nov 2026)**: the section sits after Movers; every xwOBA cell is the top of the heat scale (they're all elite); "Leaderboard →" opens the Leaderboard on 2015 to this season, each season its own row, hitters, sorted by xwOBA, Min 300 PA.

* **Two quick fixes from the full review (Sean, 18 Nov 2026: "start with the quick fixes first")**: (1) `tools/build_proj27.py` projects everyone
  with a line in any of 2024-26 (it had looped over 2026's players only, so a player who missed 2026 had no Marcel 2027 line and fell out of the
  Mock draft and Rankings projections); a pitcher's role is his latest season's; `hist/proj-2027.js` rebuilt with `build_offseason.py proj`
  (Steamer + Marcel: 852 hitters, 1194 pitchers, was 662 / 868). (2) `cloud_daily.py`'s page check stops the publish on any non-zero exit (a
  crashed check had published unchecked); only a missing Node still publishes unchecked. The review itself: `ARCHITECTURE_REVIEW.md`, `AUDIT.md`,
  `docs/review/*.md` at the repo root.

* **The full review's harness and new models (Sean, 18 Nov 2026: "start with the quick fixes first then do everything else")**: `FINAL_REPORT.md`
  at the repo root; code in `tools/eval/` (Statcast pull, season prep, player tables, `harness.py` — next-season validity weighted by sample,
  split-half reliability, 2025→2026 locked holdout — the new hitting talent model, pitch-level Stuff+ / xWhiff / Location+ / Pitching+, and
  `test_leakage.py`); every run logged in `docs/review/results.jsonl`. Holdout: new hitting talent xwOBA r .479 against the site's .443, Marcel
  .425, Savant xwOBA .428; new Pitching+ beats SIERA / K-BB% / FIP / nERA on next-season RA9 and K-BB%. Not wired into the site yet.

* **The review's models on the site (Sean, 19 Nov 2026: "yeah do that next")**: `tools/eval/score_site.py` fits the review's hitting talent
  model and full Pitching+ on every development pair and writes **`hist/talent.js`** (`window.DRAFT_TALENT = {h: {id: {year: wOBA}}, p: {id:
  {year: [Pitching+, RA9]}}}`, ~390 KB; run by hand after rebuilding `/home/user/statcast`'s tables — not in the daily build yet). `talFill` in
  `app.js` (beside `hrfbFill`, the last step of every `V()`) sets **`ttw`** (True talent: projected next-season wOBA), **`ppn`** (Pitching+ (new):
  100 = league RA9, a point 1% of runs) and **`tra9`** (projected RA9) on full regular MLB seasons only (a window, split, span or level reads "–").
  Leaderboard columns (`LB_EXTRA_H / _P`, `SIDE_H / _P`, glossary), a bar under xwOBA in the hitter card's Results and first in a pitcher's
  Skills. The site's own xwOBA / Pitching+ / nERA are unchanged beside them. Judge 2026 .409; Skenes 2026 154 (RA9 1.98).

* **True talent off the site; the season tabs' old size; the popup from every page (Sean, 19 Nov 2026: "erase true talent from everything", "make the regular season playoff selector go back to the size it used to be", "if I select a player ... from anywhere except a pure search it brings me to their player card/page with the ability to x out and go right back to the spot I was")**: the hitters' True talent (`ttw`) is gone — column, card bar, glossary, `talFill`'s hitter branch, `hist/talent.js`'s `h` (empty) and `score_site.py`'s hitter part; Pitching+ (new) / Proj. RA9 stay. The season table's Regular Season / Playoffs strip lost the 17 Nov sizing (30px, 12px bold) and is its earlier size again. `POP_MODES` is every list page — Home, the Leaderboard / Recent, Pitching+, Movers, Rankings / Draft, Fantasy, Bullpens, League, Claude rankings, the planner, Eligibility, Settings — so a name opens his page as the popup with the × back to the spot; only the header search goes to his full page. The pure-expected K% / BB% and no-ground-ball xwOBA change (forward test: 2nd half .425 → .414, next season .568 → .544) is NOT live, waiting on Sean's pick. Any model change gets that forward test before it ships, and the result goes to Sean (Sean, 19 Nov 2026: "always periodically look for improvements").

* **The xwOBA build-up back to one row per stat (Sean, 19 Nov 2026: "keep it and just do the table change")**: the xwOBA tab's build-up is K% · BB% · IBB · HBP · Fly balls · xHR/FB · Extra power · xBABIP · GB% · Park factor, each his stat against the league's with its share; the 17 Nov word rows and their fold-outs are gone. The math is unchanged (half actual / half expected K% and BB%, the 0.45 ground-ball term). Tried and NOT shipped (Sean chose to keep the live math): pure expected K% / BB% from new fits (XKN / XBN, `xwb/xkb.py`: second-half K% r .781, BB% .647) and no ground-ball term — inside xwOBA they forecast a little worse (2nd half .425 → .414, next season .568 → .544); half-and-half with the new fits and no GB term .422 / .559. Draft commit 'xwOBA: pure expected K%/BB%…' was force-pushed over and is in the reflog only.

* **Home's Trending names open the card on the window (Sean, 19 Nov 2026)**: a hitter in home's Trending table opens his page with Last 100 PA on, a pitcher with Last 50 IP (`nm(p, tab, win)`, the table's click passes `win` to `openPlayer`). The leaders, Movers and Last game day tables open as before.

* **No top line across a card tab table's gaps (Sean, 19 Nov 2026)**: the frame ring over a card tab's tables (`.btabbody .brscroll / .sbscroll / .stuffscroll`) is sides only; the first header row's cells draw their own top and bottom lines (not the `.gapc` gaps), as the last row draws its bottom one.

* **The filter chips are a row of their own (Sean, 19 Nov 2026: "put its row below the actual like player headshot area and above the mlb year and filters box")**: on his page and in the popup the chips ("last 100 PA ×") are an in-flow `.pgchiprow` (order 7, full width, one line sliding sideways) between the headshot / name / bio and the 1px line over the Year · Level · Filters row; the top strip (`xbar` padding, absolutely placed `.pgchips`, `.pgchipsep`) is no longer drawn for them. Checked headless, phone and desktop, in the popup off home's Trending.

* **The chips sit at the right, with a line over them (Sean, 19 Nov 2026: "make it still appear on the right most side and then as we add more they go progressively towards the middle and left, and also add in another line above the filter row")**: `.pgchiprow` is `justify-content: flex-end` with a 1px `--phsep` line over it (the same as the one under it).

* **The chips under the control row (Sean, 23 Nov 2026: "put that filter thing at the bottom below the mlb level row")**: `.pgchiprow` is `order: 30`, after the Year · Level · Filters row, still right-aligned with its line over it.

* **Winter moves refresh every morning (Sean, 23 Nov 2026: "updates should include recent FA signings")**: `.github/workflows/moves.yml` runs `tools/build_offseason.py moves` at 11:20 UTC daily (the daily build stands down 15 Nov - 14 Feb), restamps and commits `hist/moves.js` when it changed. Refreshed by hand 23 Nov: 266 players moved, 51 to a new club.
* **Winter moves refresh every morning (Sean, 23 Nov 2026: "updates should include recent FA signings")**: `.github/workflows/moves.yml` runs `tools/build_offseason.py moves` at 11:20 UTC daily (the daily build stands down 15 Nov - 14 Feb), restamps and commits `hist/moves.js` when it changed. Refreshed by hand 23 Nov: 266 players moved, 51 to a new club.

* **The phone's draft room calmer (Sean, 24 Nov 2026: "all fits on the screen and isnt awkward ... very busy")**: block at the end of `styles.css` (`#mkroom`, mobile): the top bar's buttons one compact line (Pause / End no longer clipped), the five tabs one 30px row, the auction panel's bid row on one line with Skip, search + sort on one line (Hide drafted hidden), and the player table drops its Tm / Pos columns (the pill by the name says the position) so Proj, $ and Draft / ☆ sit on screen; 38px rows.

* **Pitching+ (new) on the Pitching+ tab (Sean, 25 Nov 2026: "is the new pitching plus stuff fully updated ... make it so it is fully updated in the pitching plus tab")**: `renderStuffTab`'s Pitching+ mode opens with a second header line under the old Pitching+ one — `Pitching+ (new) 154 · 96th`, "projects 1.98 RA9 next season · nERA 3.06 (91st)" — from `m.ppn` / `m.tra9` (hist/talent.js, 2015-2026, ~870 pitchers a season); the tooltip says what it is. Full MLB regular seasons only (a window or split says so). Held-out 2025 → 2026 (FINAL_REPORT.md): next RA9 r .294 vs nERA .261, SIERA .270; next K-BB% .538 vs .411 / .499. It includes his own K%, BB%, SIERA and age as inputs, so it's a forecast, not pure stuff. hist/talent.js is built by hand (`tools/eval/score_site.py`), not by the daily run.

* **xnERA credits past overperformance (Sean, 25 Nov 2026: "for xnERA ... factor in past overperformance of expectations. And include minor leagues too")**: `xnAdj(p, xn)` adds 0.8 × his (nERA − xnERA) over this season and his last two MLB seasons, weighted by batters faced and pulled toward zero by 200 BF (`XNG`), to xnERA in the pool's PK block and `statsFor` (MLB regular seasons; a window uses the view's gap for this season). Prior seasons' gaps are **`hist/xngap.js`** (`window.DRAFT_XNGAP = {id: {year: [nERA − xnERA, BF]}}`, MLB 2015-26, ~170 KB, loaded at boot like the injuries; built by hand from the site's own pools, scratch `px/cx.cjs` → `xn.json` — rebuild after a rescore or a new season). Tested on every MLB pitcher-season 2016-25 with 50+ IP both years (1,873, `px/gap.py`): next season's nERA r .513 → .573 (nERA .539), next ERA .321 → .385 (nERA .370); prior seasons alone .538 / .352. **Minors left out**: Triple-A 2022-26 and the FSL's tracked seasons carry xnERA, but adding them made it no better (.573 → .572); Double-A / High-A have no tracking. 2026: Skenes 3.46 (55th of 326 with 50+ IP), Seymour 3.57 (69th).

* **The Pitching+ tab is the xnERA tab; xK% / xBB% their own tab; Pitching+ (new) off the card (Sean, 25 Nov 2026: "get rid of the pitching+ score ... make the pitching+ tab instead be xnERA and ... below the table ... the build up of xnERA ... put the xk and xbb rates on their own tab ... adjust to raw vs stuff")**: `BTABS_P` = xnERA (key `pitching`) · xK% / xBB% (key `pxkbb`) · …. The xnERA tab's head is xnERA and nERA (no Pitching+ / Pitching+ (new) lines); under the per-pitch Act / Exp table, `renderXnBuild` — League nERA (+ the season's calibration shift) → xK% (the stuff models' whiffs and fouls through the K% fit) → xBB% → Batted balls (Mix xwOBA from the stuff models' GB / PU chances) → Beats his stuff (`xnAdj`) → xnERA (marked) → Luck and the rest → nERA; every step is `expectedNERA` with one more of his inputs swapped in, so it lands on the column's xnERA exactly. The xK% / xBB% tab holds `renderKArchetype` (Raw / Stuff through `stuffSide()`) and `renderBBBuild` (his actual strike rates on both sides — xBB% has no stuff model). Pitching+ (new) / Proj. RA9 left the Skills bars and the Leaderboard extras (`ppn` / `tra9` still built from hist/talent.js); the card's Pitching+ grade columns and the Pitching+ board stay.

* **The pitcher card's tabs, 25 Nov 2026 (Sean, in a run of asks: "get rid of those too" — the Pitching+ grades and board — "get rid of the grades by pitch on the xnERA tab", "add xnERA to the game logs tab", "at the top of the xnERA tab ... two percentile bars with their xnERA and nERA", "add in the nERA build up tab next to xnERA tab", "make the stuff tables look exactly like the raw", "combine the year over year tab with spring")**: `BTABS_P` = xnERA · nERA (key `nerab`) · xK% / xBB% · Game Logs · Year over year · Similar. **xnERA tab**: two percentile bars (xnERA, nERA, the pool's `pct.xnera` / `pct.nera`) under the head, the per-pitch table without the Pitching+ / Whiff+ / BB+ / Cmd+ grade columns, then `renderXnBuild`. **nERA tab**: `renderNeraBuild` (League → K% → BB% → Batted balls from his own GB / PU → Everything else → nERA marked → Luck → ERA, `expectedNERA` with his actual rates), then `renderLuckBox`'s by-type table. **Game Logs**: an xnERA column after nERA — each outing's own pieces through `xnCore` under a one-day window, on the season pool's shift (`xnShift`) and the season's beats-his-stuff credit, coloured like nERA among the season's starts / relief outings; the total row's xnERA is the season's when nothing's filtered. **xK% / xBB%**: the Stuff side's K% build-up has the Raw side's rows — Everything else, repeatable (the models' leftover) → Expected K% (= xK%) → Everything else, luck → his actual K% — and the same column names; the BB% build-up was already the same on both sides (no stuff model for walks). **Spring is a switch on Year over year** (Regular season / Spring via `viewBar`, `state.yoyKind`, only while `springFor()`); a saved `pbtab` of spring opens Year over year on Spring. **The Pitching+ board is off the site**: no header link, not in the Leaders picker (`LEADERS_PAGES`), `#pitches` lands on the Leaderboard; `renderPitchBoard` stays in `app.js`, unreachable; the page check's board step is gone.

* **Spring training back on Game Logs (Sean, 25 Nov 2026: "also add spring into game logs too")**: `gameKinds` no longer drops spring, so the Game Logs switch is Regular season · Spring training · Postseason for whatever he has built that year; MLB's game log for the Opp column asks `gameType=S` on a spring dataset. Spring's Statcast rows leave `woba_denom` blank, so `dayNERA` divides by batters faced when `wden` is 0 (an outing's nERA, the total row's). Spring outings have no xnERA ("–"): `expectedNERA` needs `ctx.PAw`, which the spring files don't carry. Spring 2026 holds only the Statcast-tracked parks' games (Skenes: 2 outings).

* **The pitchers' Game Logs in a set box (Sean, 25 Nov 2026: "make the game logs table for pitchers same as the like career stats table is as far as being like a set box and allow me to scroll to see later dates")**: the season table's box rules on `.gamelogbox .brscroll` — the same height (`--appvh` − the bars − 300px), the rows scrolling inside it with no bounce, the column names pinned at the top and the "N games" total pinned at the foot (the block at the end of `styles.css`).

* **xnERA in a date window on the season's footing (Sean, 25 Nov 2026, Sheehan from Sept 1 reading 3.08 against starts of 4.41 / 3.65 / 3.27: "yes make that change")**: in a window or split xnERA takes the season pool's calibration shift and his season's beats-his-stuff credit (`xnSeason`, `xnFinal`), and `xnCore` reads the season pool's line-drive share; the window's own nERA no longer feeds its credit. Also in a window, `xnCore` pulls xK% and xBB% toward his season's by batters faced (50): a start's 3-ball strike rate can rest on three pitches (Sheehan's 7 Sep: three, all balls, xBB% 22.4). Game Logs' outings and the window's number now come from the same arithmetic. They still don't average exactly, because xK% is a fit over ratios (whiffs per swing, two-strike rates) that don't add up start by start. Sheehan from Sept 1: 3.20; starts 3.59 / 3.46 / 3.24.

* **Game Logs: K-BB% with GB% and PU%, all three heat-mapped (Sean, 25 Nov 2026)**: the pitchers' log reads Date · Opp | nERA · xnERA | IP · K · BB | K-BB% · GB% · PU%. Each of the last three is coloured by its place among the season's starts, or relief outings for a relief appearance (`outingPool().X`, `outPctX`; higher is better for all three). The totals row stays plain.

* **The xnERA build-up's xK% and xBB% rows open their own build-ups (Sean, 25 Nov 2026: "for both xk and xbb can you make the drop down show their build ups")**: `buildUp.kids` under each step. **xK%** opens to xWhiff% (the K% its expected whiff rate implies against the league's K%), xFouls / contact, xCalled Strike%, x2-strike finishing and xBB% at `KCONV`'s weights (the K% build-up's Stuff side), plus Everything else. **xBB%** opens to Strike%, 1st-pitch and 3-ball Strike% at `XBBF`'s weights, plus Everything else. Each piece's K% / BB% points become ERA at that step's own rate: `expectedNERA` is a straight line in each, so the pieces add to the step's ± (within rounding). The tooltips give the K% / BB% points.

* **Game Logs' season-type switch is Year over year's bar (Sean, 25 Nov 2026: "make the regular season postseason spring filter box the same as on the year over year tab ... make it copy the year over year tabs")**: `renderGameLogs` draws its Regular season · Spring · Postseason choice with `viewBar` (the `.sbviews` bar), in place of the old `.seg.glkind` buttons, with "Spring" as the label as on Year over year.

* **The phone header's spacer off (Sean, 25 Nov 2026, from his iPhone: "shrink the header a bit ... a bit of space between the final thru bar and the iPhone black camera bar")**: the phone's `header.top` top padding is the safe-area inset alone. The 16px spacer of 14 Nov is gone (the rule at the end of `styles.css`), so the logo / Thru pill / search bar sits right under the status bar and the header is 16px shorter. Nothing else in it changed.

* **The bar's "in effect" marker is a dot again (Sean, 25 Nov 2026, the Leaderboard's Position button: "Fix the white thing next to position")**: on the scheme-coloured selector bar the `.set` marker drew as a white block; it's a white " •" after the label now.

* **Z-Con − O-Swing for pitchers (Sean, 25 Nov 2026)**: Z-Contact% minus O-Swing% (`zco`, set on every pitcher `V()` beside `xbbf`; lower is better for a pitcher). A column in the pitchers' season table right after SIERA ("Z-Con−O-Sw", from `hist/career-bb.js`, whose `pkeys` now end `zcon osw`, BF-weighted in the totals), and a Leaderboard column (`SIDE_P`, `LB_EXTRA_P`, the Advanced set after SIERA, glossary).

* **Process in place of Skills; Z-O heat-mapped (Sean, 25 Nov 2026)**: the pitcher card's first section is **Process** — nERA · xnERA · SIERA · Z-Con − O-Swing (both sides). The season table's column is labelled **Z-O** and is heat-mapped among that season's qualified pitchers, lower = better (`sbPoolP`'s `Z-O` pool, `SB_HEAT_P` / `SB_LO_P`; `hist/lg/*` rebuilt). The nERA re-weighting is not done yet.
* **Z-O in the Leaderboard's stat picker (Sean, 25 Nov 2026)**: Filters ▸ Stats lists Z-Con% − O-Swing% for pitchers (after SIERA), and its column reads **Z-O**.

* **xK% without 2-strike Whiff%; it folds out under Whiff% (Sean, 25 Nov 2026)**: `XKM`'s four tiers that used `s2whf` are refit without it
  (same recipe, scratch `px/xkre.py`): xK% vs this season's K% r .991 → .974, next season's K% .724 → .728, xnERA → next nERA .598 → .601. 2-strike
  Whiff% repeats at r .655 (Whiff% .750, which predicts it as well, .659); its gap over Whiff% repeats at .365. On the pitcher card it is a fold-out
  under Whiff% in Swing & Miss (x2-strike Whiff% under xWhiff% on the Stuff side).

* **2-strike Whiff% back in xK% and on the card; Pitching+ xK% predicts it from xWhiff% (Sean, 25 Nov 2026)**: `XKM` is the pre-#937 fit again (2-strike Whiff% in its tiers); on the card it is a plain row after Whiff% in Swing & Miss (x2-strike Whiff% after xWhiff% on the Stuff side). Inside Pitching+ xK% (→ xnERA) the expected 2-strike Whiff% is `s2x`: the league's 2-strike Whiff% + 0.959 × (xWhiff% − the league's Whiff%) (every 100+ BF pitcher-season 2020-26, BF-weighted, season-centred), in place of his own 2-strike rate scaled by xWhiff / Whiff. Forward test (1,141 pairs, 50+ IP both years): xnERA → next nERA r .598 → .602; Pitching+ xK% → next K% .673 → .672.

* **The Leaderboard's stat picker lists only live stats (Sean, 26 Nov 2026)**: Filters ▸ Stats skips `RETIRED_P` and `PICK_GONE` (txw, txwp, ttw, pxw, the command keys, ppn, tra9, and the Pitching+ grades pitch / pwhf / pbb / sloc, whose group is gone).

* **Stuff SIERA (Sean, 26 Nov 2026: "find any new stats ... as good or better than SIERA, nERA, Z-O", then "add it")**: `ssie` = SIERA − 0.056 × (Stuff+ − 100), the two weighted equally by their spreads (`stuffSiera` in `app.js`). Scan of every stored pitcher stat and every pair (2,105 back-to-back pitcher-seasons 2015-26, 50+ IP both, season-centred, held out by season): next ERA r .449 / next nERA .646, against SIERA .413 / .593, nERA .409 / .581, K-BB% .385 / .557, Z-O .328 / .459; adding nERA, Z-O, velo or CSW% on top adds nothing. On the pitcher card's Process section (after SIERA, both sides), a Leaderboard column (`SIDE_P`, `LB_EXTRA_P`, Advanced set, Stats ▸ Process, glossary) and the season table after SIERA (heat-mapped, lower = better; `hist/career-bb.js`'s `pkeys` end `stuff`, `hist/lg/*` rebuilt).

* **Stuff SIERA on home (Sean, 27 Nov 2026: "add stuff siera to home page now too, and add all time leaders for it as well below the all time xwoba table")**: the season leaders card has a third table, Stuff SIERA · 100+ IP (IP · SIERA · Stuff SIERA, coloured among those pitchers); Best seasons has an all-time Stuff SIERA table under the xwOBA one — 2015 on, an inning per team game (60 in 2020), lowest first — from `hist/topxw.js`'s new `ss` list (`tools/build_topxw.cjs`, from `hist/career-bb.js`'s `pp` siera / stuff and the search index's innings). Misiorowski 2026 0.16 leads, then deGrom 2020, Kershaw 2015, Cole 2019, Skubal 2025.

* **The Mock draft room, 27 Nov 2026 (Sean, from his iPhone)**:
  - A player's name in the room opens his card over the room (`#modal` at z 75 under `body.mkroomon`) and pauses the clock; closing the card resumes a draft it paused (`mkOpenCard` / `mkCardSync`).
  - The Proj column is per unit: per game for hitters, per start for starters, per appearance for relievers (`mkPer`, the pool's `gp`).
  - The top box: the clock and what's happening on one row (`.mkrow1`); one **Settings** button in place of sound / Timer / Pause / End. It opens a window with the clocks, computer teams' speed, scoring, sound, Pause / Resume and End draft. Opening it pauses a running draft and closing it resumes (`mkUI.setHold`).
  - Bids are +$1 or a custom amount (no +$5).
  - My team is Slot · Player · Tm · Pos · Proj (· $), and every room table wears the site's B-Ref table dress (`#mkroom` added to the `:is(#xboard, #modal, #pitchboard, #hub, #fboard)` lists in `styles.css`).
  - Computer nominations follow the board's order with a little volatility: index |gauss| × 2.5 into the available list (`mkAiNominate`); the deep $1 fliers are gone.

* **Stuff SIERA off the site; nERA named nERA (Sean, 27 Nov 2026)**: `ssie` is in `RETIRED_P` / `PICK_GONE` (dropped from saved lists), and gone from the card's Process section, the season table (`SB_P`), the Advanced set, `LB_EXTRA_P`, the Stats picker and home (the leaders table and the all-time table; `hist/topxw.js` still carries its `ss` list, unread). `stuffSiera` and the season table's pool stay in `app.js`, unused. The card label "Luck-neutral ERA" is **nERA** (`tools/build_data.py`, `data.js`'s meta). **Tested and not shipped**: nERA with his K% and BB% swapped for the expected rates fitted on his process (xK% from whiffs, called strikes, fouls and the count rates; xBB% from the strike rates, zone, chase, contact), held out by season (scratch `u4.py`, 2,105 back-to-back 50+ IP pairs 2015-26): next ERA r .380 (half swapped .383) against nERA .384 and SIERA .392; next nERA .546 / .549 against .547 / .563. Actual-rate fits sit almost on his real K% and BB%, so they add nothing; the forward gain comes from the stuff models (xnERA).


* **nERA and xnERA with the sample-size pull; nERA's contact priced by profile (Sean, 27 Nov 2026: "Can we look at ways to improve nERA? I'm really not sure why it lacks compared to SIERA", then "ok lets do both fixes", then "make xnERA be the same way now too, just obviously based on stuff expected instead of raw results")**:
  - **Why nERA trailed SIERA** (scratch `/tmp/claude-0/nera2/`, `xn2/`): it took every piece at full weight, and three are noisy — the popup rate repeats year to year at r .56, the walk rate .54, the hit-batter rate .34 — and it priced every air ball at the league's value although a strikeout pitcher's air balls are hit softer (r −.16 with his K%) and a ground-ball pitcher's harder (+.16). SIERA's regression weights discount both.
  - **nERA** (`nShares` / `neraOf` in `app.js`, `nera_shares` / `nera_value` / `nera_league` in `tools/build_data.py`): his plate appearances as shares of the wOBA denominator; walks, popups and hit batters pulled toward the season's league shares (`consts.nsh`, every pitcher with 20+ BF) by 417, 470 and 1,098 plate appearances (each share's own reliability, the between-season covariance); air balls and grounders priced by his strikeout share, ground-ball share of his balls in play and walk share (slopes fitted on every 100+ BF pitcher-season, BIP-weighted, held out by season in the test). Held out by season on 2,105 back-to-back pitcher-seasons with 50+ IP in both 2015-26: next season's ERA r .384 → .406 (SIERA .392), next wOBA .423 → .449, year to year .55 → .63; better than SIERA in 96% of bootstrap resamples on next ERA, 99% on next nERA. Moves: 300+ BF sd ~0.17 in MLB, 0.22-0.33 in the minors (their walks and popups are noisier).
  - **xnERA** (`expectedNERA`): the same shares from the expected rates — xK%, xBB%, his hit batters, the stuff models' ground-ball / popup chances on the balls in play left — with walks, hit batters and popups pulled toward `consts.nsh` by the *expected* shares' own reliability (`XSH`: xBB% 460, HBP 1,098, expected popups 50 — an expected popup rate settles fast), priced at the league values (air at `bbw.air`; the pool's line-drive split is gone), then the centring and the beats-his-stuff credit as before (on the new nERA; `hist/xngap.js` rebuilt). Next season's ERA .400 → .428, next nERA (the new one) .587 → .663, next wOBA .442 → .471, year to year .70 → .81; better than the old structure in every bootstrap resample. **Contact by profile was tested for xnERA and left out**: on the expected rates it made xnERA worse on every target (−.004 next ERA, −.005 next nERA, worse in 100% / 100% / 92% of resamples), whether with nERA's slopes or slopes refitted on the expected rates. Shrinking xK% and the ground-ball share too was +.003 and not taken (keeps the same three pieces as nERA).
  - **What doesn't change**: a single outing on Game Logs keeps the raw shares (nERA by `dayNERA`, xnERA through `xnCore(p, sh, { pull: false })`); the totals row is the new nERA on the summed outings. Rankings' regressed nERA keeps `NREG` 80 IP (re-checked: 40-120 IP all within .004 on the new nERA).
  - **The build-ups**: the nERA tab reads League → K% → BB% → Batted balls → **Sample-size pull** → **Contact by profile** → Everything else → nERA → Luck → ERA; the xnERA tab adds **Sample-size pull** before Beats his stuff.
  - **Data**: every stored `m.nera` re-priced from its day rows (scratch `np/patch.cjs`: data.js, `hist/mlb-2015…2025.js`, the postseason / spring files with their own consts, every minors file), `consts.nsh` on each; postseason / spring datasets read the regular season's consts in the app, as before. `hist/career-bb.js` + `hist/c/`, `hist/lg/`, `hist/similar.js`, `hist/home.js`, `hist/xngap.js` regenerated. A window and the stored season agree to the cent (checked headless on every MLB season).

* **The draft room as one window (Sean, 27 Nov 2026, a phone recording of the auction room's My team tab: "make this table like not scroll past the my team thing above keep that and the header stable as one table ... I don't see the roster above the header as I scroll down", "once I enter the draft room the bottom bars go away and instead place the players my team board picks bar there ... one window that when I X out of it gives me the option to [end] the draft or pause, and when I pause, when I go back to the mock draft area it gives me the option to return to that paused draft", "I see shohei ohtanis name twice I only think we need to see it once")**:
  - **A still head**: My team, Teams and Board (`MK_FIX`) draw in a `.mkside.mkfix` that doesn't scroll itself. The pane is a column: My team's head (`.mkpanehd`: the team picker and "Starters' proj. N · $N left", the note that sat under the table) holds still, and the rows scroll in a box of their own (`.mkscroll`, the board's `.mkboardw`) with no top padding, so the sticky column names sit flush at its top. The side box's 8px of padding had made the sticky names stop 8px down, and the rows slid past in that strip. Desktop's side pane does the same under its tabs. `mkDraw` keeps the inner box's scroll across redraws for the same tab (`box._tab`).
  - **One window on a phone**: while the room is up (`body.mkroomon`) the site's bottom bar is hidden (`visibility`, so `--pbar-h` keeps its measure). The room's tabs are its own bar along the foot (`mkNav`, `.mknav`): Players · My team · Teams · Board · Picks, an icon over a word (`MK_ICON`), in the site bar's dress (the band's colour over the red rule, the open tab white and bold). The room's own top tab row is gone on a phone; the room runs to the screen's foot.
  - **The ×** (and Escape, and the desktop's backdrop) opens **Leave the draft room?** (`mkAskLeave` / `mkLeaveWin`). Pause draft leaves with the draft paused, End draft ends it (no second confirm), and Keep drafting (its ×, the backdrop, Escape) closes the window. The clock holds while the window is up (`mkUI.leaveHold`, `mkResumeHold`). A finished draft's × just closes. Escape closes the Settings window first (`mkEscape`, `mkCloseSettings`).
  - **Return to draft**: the Mock draft page's card reads "Your mock draft is paused" with **Return to draft** (the bar's button too; "See the results" once done). The room comes back paused with a **Resume** button beside Settings (`.mkresume`, shown whenever the draft is paused and no window is holding it).
  - **The name once**: the top row reads "Bidding · N of M sold"; the player's name is only in the auction panel under it (the tappable one, with his team, position, value and projection).
  - **The player list, found alongside**: a long name had vanished. The name button is an inline-block, and when it didn't fit, the cell's ellipsis hid the whole button (Pete Crow-Armstrong read as a blank row on a phone). The button now shrinks with its own "…". Proj's unit is small beside the number ("15.7/GS" had run into the $ column); the phone's Proj column is 50px and the action column 88px.
  - The page check's Mock draft step walks it all: the bar hidden and the room's five tabs, My team's names flush under the picker, Keep drafting, Pause draft, Return to draft, Resume, then Escape and End draft.

* **The draft room, round 2 (Sean, 27 Nov 2026: "make the star for queue column smaller", "on my team make the table a complete table with outer borders", "i dont need to see 'bidding 1 of 350 sold' in the top box ... just have the clock and then the $200 left, max $176 and settings button", "when i click a player page or card on the draft room screen it gives me the old player card/page format header. I want the current one", "also on the teams tab give that table outer borders too", "add an ability like espn has to rewind the draft from a certain pick slot or bidding slot", "on the my team page i want the projected column to be the same as it is on the draft board", "on the player card called z-swing - o-swing just 'Z-O'")**:
  - **The star column**: the player list's last column is as wide as what's in it — 30px with only the ☆ on a phone, 74px with Draft beside it, 96px with Nominate (the table carries `myturn` / `auc`); a desktop's column shrinks to its content.
  - **Outer borders**: My team, Teams and the results' table (`.sbt.mkteam / .mkteams / .mkdone`) draw a 1px line on all four sides in the tables' frame colour (the rows had their lines and no frame).
  - **An auction's top box** is the clock, "$N left · max $N" and the buttons, centred (`.mktop.mkc`); the "Bidding · N of M sold" line is gone (the auction panel under it says who's up or nominating). A snake draft keeps its "Round · Pick · whose pick" line, the one place that says whose turn it is.
  - **A name in the room opens his whole current page** — the Leaderboard's popup (`openPlayer`, `POP_MODES` has `mock`, `renderNow`'s mock branch draws it) over the room at z 74 (its backdrop 73, the room 71), with the × back to the room. It holds the clock while it's up and lets it run again when it closes (`mkCardSync` waits for `xPop` too). A player with no line this season opens on his latest season from the search index. The old card in `#modal` (the earlier 27 Nov entry) is history.
  - **Rewind** (`mkRewind`, `mkAskRewind`, `mkRewindWin`, beside `mkFinish`): every pick on the Picks tab, and every pick on the results page's "Every pick" fold, has a **Rewind** link. It asks first ("Rewind to pick 2 (round 1, pick 2)? Pete Crow-Armstrong (Team 2) and the 2 picks after it come off the board …"), the clock held while it asks (`mkUI.rwHold`). Rewind takes that pick and every one after it off the teams' rosters, gives an auction's money back, and makes it that pick again: in a snake draft that team on the clock (`mkSnakeTeam`), in an auction the team whose nomination it was, the order replayed from the start the way `mkSold` hands it on (`mkNomAfter`). The draft waits paused with Resume; a finished draft rewound is live again. Escape or Cancel closes the window.
  - **My team's Proj** is per game / start / appearance like the player list (`mkPer`, the unit small); its head reads "Starters' season proj. N".
  - **"Z-O"** is the pitcher card's label for Z-Con% − O-Swing% (`OUTCOME_LABEL_P.zco`), as the season table's column already read.
  - The page check's Mock draft step opens a name as the popup over the room (Paused, then Escape and the clock running), makes a pick and rewinds it (the log empty, Resume shown).

* **The room's player page as a window; the budget in bold (Sean, 27 Nov 2026: "make the left and max bid #s bigger and bold them", "make it so when i go to a player page/card it gives a pop up window like the prior one did, but still make it be the current style just make it a pop up window instead")**:
  - **The auction top box**: "$200 left · max $176" has the two numbers bold in the ink, 19px on a desktop and 16px on a phone (`.mkbudget b`); the words between stay small and grey. One row on a 390px phone; a 375px one puts the clock on a row of its own over the money and Settings.
  - **A name in the room opens his page as a window**: the popup (`#xboard.xpop`, the current page) is inset from the room under `body.mkroomon` — on a phone 8px in from each side, from 64px under the top (the room's clock and budget stay in view) to just above the room's tab bar, framed and shadowed with the room dimmed behind it; on a desktop 980px wide and 64px from the top and bottom, inside the 1,180px room. It scrolls inside itself, its bar pinned at its top with the ×. Every other page's popup is unchanged (full screen on a phone). The page check requires the window's edges inside the room.

* **Fantasy tab ranks by position, PA per game; the room's popup shows the fantasy boxes; team bias (Sean, 27 Nov 2026)**: the Fantasy tab's season points and points per game tiles add his rank at each of his positions ("7th at DH"; pitchers by SP / RP), and a hitter gets a **PA per game** tile. In the draft room's player popup the band carries those tiles in the Summary's place, one row sliding sideways (`.pbfant`); everywhere else the Summary stays. **Team bias** (Mock draft setup and the room's Settings: a grid of the 30 clubs, several can be picked, and an Intensity slider 0-100%, `mkSet.bias = {teams, amt}`): `mkBiasMul(x)` = 1 + intensity × w, w 1 for a picked club's top three by ADP, falling to .3 past its tenth; it multiplies every computer team's auction price for him and moves him up the board in a snake draft (`mkAiChoice`'s ADP ÷ the multiplier).

* **Offline draft, Notes, fantasy boxes under the Summary (Sean, 27 Nov 2026)**: the Mock draft setup has **Mode: Mock / Offline** (`mkSet.offline`). Offline starts live with no clock or computer picks (`mkTick` returns); every unpicked row has Draft, which opens a window (`mkOffWin`, `mkUI.off`) to pick the team (and, in an auction, the price), recorded with `mkRecord`. Rewind, My team, Teams, Board and Picks work as in a mock. **Notes** (`#notes`, a Fantasy page after League, drawn in the Bullpens frame by `renderNotes`): sticky notes, add / edit in place / recolour / delete, kept in `draft2027.notes` (in `SYNC_KEYS`). In the draft room's popup the band shows the Summary, then the fantasy tiles under it; a tile's position ranks are a line of their own under the overall rank (`.fpos`). Moves refreshed (74 players to new clubs; Skubal NYM, Rogers CHC). Not done yet: Rankings in the draft room's look, and international signings with no MLB line (Sato) — they need a stub player path.
* **Notes off; a Bullpens box on home (Sean, 27 Nov 2026: "get rid of the notes tab", "a button that links to the bullpens page on the homepage")**: Notes is out of the Fantasy picker and `#notes` lands home (`renderNotes` stays, unreachable); home's draft-prep section has a third box, Bullpens (three across on a phone).

* **Rankings is a room (Sean, 27 Nov 2026: "its own window that I have to enter like the mock draft ... select the rankings preset either saved or a new one ... the up top box will say the rankings preset I am using ... x to leave and save ... I also do want a draft mode")**: `#rankings` and `#draft` show a landing (`renderRankLanding`, in the Bullpens frame) until a preset is entered: saved presets (`state.rankSets`), the unsaved working list, or **+ New rankings** (named, then entered), with **Enter rankings** and **Draft mode** buttons. The room (`rankRoom`, `body.rankroom`) is the same tier board as before inside a fixed window like the draft room (the site's bottom bar hidden): a top box with the preset's name (and "unsaved"), × (saves into the preset and leaves; an unsaved working list is asked a name), a **Rankings | Draft mode** switch and Save, then the Mock draft's **search box and position pills** (All, C … DH, All P, SP, RP = the board's tabs). The page picker, Filters, the sync nag and the second Draft mode button are hidden inside it. Escape leaves like ×. Leaving the page resets to the landing. The page check's rankings step creates a preset, enters, switches to Draft mode and leaves.
* **Rankings room, as a page (Sean, 27 Nov 2026, minutes later: "not a window ... an entirely new page like the mock draft room", "draft mode just be a button inside the settings button", "keep the window of how the rankings currently is")**: the room fills the screen (no inset, no dim backdrop; `body.rankroom main.wrap` is fixed at 0), the tier board inside it unchanged. Its top box is the preset's name, **Settings** and ×; Settings (`rankSettings`) holds **Draft mode** / Back to Rankings, Save, Save a copy as… and Leave and save (the Rankings | Draft mode switch is gone). The landing carries the Fantasy pages' picker bar over the preset list, like the Mock draft page.
* **Rankings room layout (Sean, 27 Nov 2026)**: the editing buttons (Done editing, Move…, Untier, + Add tier, Reset tab; Draft mode's own row in a draft) live in the room's top box under the name; the Rankings list picker row ("Rankings list: …") is hidden in the room (the name is in the box); the Mock draft's search and position pills are the first row inside the board's frame, and the board is a hard-cornered, outlined, shadowed box running to the foot of the page. Condensing the editing buttons is still to do (Sean asked to hold off).
* **Rankings room: four boxes (Sean, 27 Nov 2026)**: the room is four stacked boxes — name · Settings · × (`#rankroomtop`), the editing buttons (`#rrtools`; Draft mode's own row in a draft), the Mock draft's search and position pills (`#rrfind`), then the rankings board itself, whose frame is only the tier board (soft corners, the original look) with the count line above it outside. `renderSetBar` seats `#ranktools` in `#rrtools`; the first three boxes are hard-cornered with a light shadow.
* **Sticky tier headers (Sean, 27 Nov 2026)**: on Rankings / Draft mode each tier's name bar (`li.tier > .th`) is `position: sticky; top: 0` inside the rankings' scroll box (the tier `li` no longer clips), so it stays put until its tier has scrolled past and the next tier's bar takes over.
* **All players tab (Sean, 27 Nov 2026: "tier all hitters, and all players ... All be truly all players, and then a position for hitters where that is all hitters")**: the room's pills are **All** (`state.pos === "EVERY"`: hitters and pitchers merged by projected points, then the tab's own saved order — `visiblePlayers` wraps `visibleCore`) · **Hitters** (the old ALL tab, its ranks and tiers untouched) · C … DH · **Pitchers** (ALLP) · SP · RP. Ranks, tiers and tier names for All live under the `EVERY` key. It only exists on the board: anywhere else, or on leaving the room, the position falls back to Hitters.

* **Player bias (Sean, 28 Nov 2026: "a player bias where I can select specific players")**: the Mock draft's bias (setup and room Settings, now "Team and player bias") also takes specific players (`mkSet.bias.players`, found by name search, chips to remove). `mkBiasMul` gives a picked player the full intensity (1 + amt) whatever his club or rank; clubs keep the top-three-weighted push.

* **Auction volatility (Sean, 28 Nov 2026)**: in `mkNominate`, ~8% of the earlier lots (ADP 7 to 6 rounds' worth) slip to 70-85% of their price, and ~12% of the later ones (to 16 rounds) draw a bidding war: two or three computer teams value him 1.3-1.8x. Both are on top of the room mood.

* **The draft room popup's fantasy boxes scroll (Sean, 28 Nov 2026: "shows all 5 of the fantasy boxes, right now it just shows 3 ... scroll")**: `.pbfant` is held to the band's width (`width / max-width: 100%`) so its `.fanttiles` row scrolls sideways (`touch-action: pan-x pan-y`) instead of the band clipping the extra tiles; each tile is 118px. Block at the end of `styles.css`.

* **The auction's prices calibrated to the real recap; the Rankings popup is the Mock draft's (Sean, 29 Nov 2026: "make sure the mock draft behavior follows the draft history", then "make the player card that pops up on the rankings page be identical to the mock draft one")**: Sean's 2026 recap (all ~350 prices, `MK_MKT`) is the room's price curve already; what wasn't checked was how the computer teams *bid* against it. Three headless auctions (14 × $200, scratch `sim/sim.cjs`, the page's clock sped 25×, nobody bidding for the user) showed the second tier of stars selling 15-25% over his prices (#7 $67 against his $46, #10 $58 against $43) and the $10-15 middle thin (66-73 players at $10+ against his ~88; 240 at $1-2 against 191). `mkNominate` multiplies the market by `calib`: ×1 for ADP 1-5, ×0.85 for 6-40, ×0.95 for 41-60, ×1.2 for 61-120. Re-run: top-20 prices average the same as his (≈49), $10+ players 82-85, teams' $10+ spend 128-179 against his 117-180. $1-2 players still ~236 (his 191: the room's $1 / $2 split is looser). **The Rankings / Draft mode popup** is the Mock draft's: the fantasy tiles in the band (`pbfant`, scrolling sideways) and the framed window inset from the room (`body:is(.mkroomon, .rankroom)` in the xpop rules).

* **The auction's calibration, second pass (Sean, 29 Nov 2026: "make it so it basically has the same behavior all the way around")**: `calib` in `mkNominate` is now by ADP rank — ×0.88 for 1-5, ×0.69 for 6-40, ×0.76 for 41-60, ×0.85 for 61-90, ×1.45 for 91-150, ×2.1 for 151-210, ×1.4 for 211-260, ×1 after — tuned over three rounds of three simulated 14 × $200 auctions each (scratch `sim/sim.cjs`, `an.cjs`: buckets and $ by rank band against `MK_MKT`; note the simulated room has 13 paying teams, since the user's seat is passive, so its total is ~7% under the recap's). Result: players at $10+ ≈ 85 (his 88), $3-9 ≈ 35-70 (his 71), $1-2 ≈ 228 (his 191), top-20 average $44-49 (his 49.7). What doesn't move: the room still runs out of money around rank ~100-150, so the last ~200 players sell at the $1 floor more often than his league's did. Closing that needs the computer teams to spend less early (a budget-pacing model), not another multiplier.

* **Budget pacing, third pass (Sean, 29 Nov 2026: "a very very very close proxy to what my draft had")**: `mkPace(t)` / `mkCum(n)` (before `mkNominate`) — his league's running share of the prices at lot n (`MK_PRICE`'s cumulative over its sum) against what the room's teams have spent on average: a brake only (×0.6-1 for the room, ×0.75-1.1 for a team ahead of the others, ^0.3), applied to every lot after ADP 40 so the stars still sell at his prices. A boost for a room behind pace was tried first and made the stars dearer (top-20 $53-57 against his $49.7) and was dropped. `calib` is now ×0.88 (1-5), ×0.69 (6-40), ×0.76 (41-60), ×0.85 (61-90), ×1.1 (91-120), ×1.6 (121-150), ×2.7 (151-210), ×1.4 (211-260). Three simulated auctions: $10+ players 83-87 (his 88), $3-9 ~30-45 (his 71), $1-2 ~219 (his 191), the $90-120 band $243-264 (his $209 for 14 teams ≈ 195 for 13), top-20 average $44-48. **Still not matched**: every simulated team is at $0 by about lot 120-150, so the last ~200 players sell at $1 (his league's lots 150-200 averaged $2): the max bid is the budget less $1 per open spot, and the money is gone before the tail. Multipliers on the tail don't move it; the stars' and upper-middle prices would have to come down more, which pulls the top-20 under his. Not done.

* **The auction tested with all 14 seats paying, and the last calibration (Sean, 29 Nov 2026: "Yeh so that")**: the earlier simulations left the user's seat bidding nothing, so the room had $2,600 against his league's $2,800 — most of the "tail runs dry" gap was that missing $200. `mk.set.sim` (a test flag, set in `draft2027.mock`; no UI) lets the user's seat bid like a computer team (`mkNominate`'s `vals`, `mkBidders`). With it: top-20 average $48.7-51.9 (his $49.7), $1-2 players 198-206 (his 191), $3-9 ~40-70 (his 71), the $150+ tail's bands no longer starved. `calib` is ×0.97 (1-5), ×0.77 (6-40), ×0.8 (41-60), ×0.72 (61-90), ×0.95 (91-120), ×1.6 (121-150), ×2.7 (151-210), ×1.4 (211-260). Still a little heavy: ~105 players at $10+ against his 88 (the $10-19 band ~60 against 50). Scratch `sim/sim.cjs` + `an.cjs` (page clock sped 25×) re-run it in ~4 minutes.

* **A queue in the mock draft's phone tabs and in Rankings' Draft mode (Sean, 30 Nov 2026: "a queue tab for players I star on the mock draft board. And add it in rankings draft mode too")**: the draft room's Queue (☆ beside a player, ↑ / × to order) was only on a desktop's side tabs; a phone's bottom tabs are Players · My team · Teams · Board · **Queue** · Picks now (`MK_ICON.queue`). Draft mode has a ☆ at the right of every board row (`dqstar`) and a **★ Queue** pill after the position pills in the room; it swaps the board for the queue (`dqBoard`: his stars in his order, ↑ / ×, a tap drafts or un-drafts as on the board, drafted ones struck through). Stored per device in `draft2027.dqueue` (not synced); `state.dqView` is the pill.

* **Queue beside Players; last mock results (Sean, 29 Nov 2026)**: the draft room's Queue is the second phone tab (Players · Queue · My team · Teams · Board · Picks) and the first desktop side tab (the default). Every finished draft is kept whole in `draft2027.mocklast` (`mkFinish`); the Mock draft setup page shows **Last mock results** while one exists, which loads it as the current finished draft (the results view, Rewind and New mock draft as usual).

* **Simulate the rest, and pinned drafts (Sean, 29 Nov 2026)**: leaving an unfinished draft (the × window, or the Mock draft page's card) offers **Simulate the rest and save** (`mkSimRest`: every seat, yours too, played by the computer; it finishes and is kept as the last mock). A finished draft has **Pin this draft** (asks an optional name); pins live in `draft2027.mockpins` (per device) and list on the setup page with the name, date, Rename and Unpin; opening one loads a copy as the current finished draft.

* **Mock draft history, Queue nominations, Fuentes an SP, wider position pills, chips back on top (Sean, 30 Nov 2026)**: every finished draft is kept whole in `draft2027.mockhist` (`mkHist`, `mkHistAdd` from `mkFinish`; the old last-mock and pins stores migrate in once). A **History** button on the Mock draft bar opens a page (`mkDrawHist`): drafts named for their start time ("Mock draft · Mon, Nov 30, 4:12 PM"), pinned first then newest, with Pin / Rename / Delete; a draft opens read-only with every team's starters' projected points (tap a team), that team's roster by slot with cost and Proj (sort by slot, cost, name, proj), and all players by cost with team and slot (sortable). The Queue tab has a Nominate button on your nomination turn in an auction. `MK_SP` forces Didier Fuentes (800311) to SP in the Mock draft pool (27 starts for per-start Proj). The room's position pills are All · All hitters · All pitchers · C · 1B · 2B · 3B · SS · 2B/SS · 1B/3B · OF · DH · SP · RP. The player page's filter chips (`.pgchiprow`) are back on a row at the top of the sticky bar, above the headshot.

* **xK% lines up with the xnERA build-up (Sean, 30 Nov 2026: "the xk% on the percentile bars doesnt seem to match the xk% in the xnera build up")**: the pool's and `statsFor`'s Pitching+ xK% (`xks`, the Stuff side's xK% bar and column) fed xKStuff the location-model whiff rate while xnERA and its build-up (`XN_STUFF`) feed it the stuff-only one, so the two read ~1-2 points apart. `xks` uses the same inputs as xnERA now (`XN_STUFF ? stuffRates : pitchRates`); Skenes 2026 reads 22.8 on the bar, the column and the build-up. xBB% was already one number (`m.xbbf`) everywhere.

* **xnERA without "beats his stuff" (Sean, 30 Nov 2026)**: `xnAdj` returns 0, so xnERA is the expected pieces, the sample-size pull and the centring alone; the build-up row, the Game Logs credit and the window credit all vanish with it (`hist/xngap.js` is still loaded, unused).

* **xnERA without the sample-size pull (Sean, 30 Nov 2026)**: `expectedNERA` no longer shrinks the expected walk / hit-batter / popup shares toward the league (`XSH` unused); the build-up's Sample-size pull row disappears (its two steps are equal). xnERA is the expected pieces priced at league values, plus the centring.

* **The xK% / xBB% build-ups end at the expected rate (Sean, 30 Nov 2026)**: the Everything else, luck row, the gap and the K% / BB% band row are gone from both tables (Raw and Stuff); the last row is the marked Expected K% / Expected BB%.

* **The xnERA build-up ends at xnERA (Sean, 30 Nov 2026)**: the "Luck and the rest" row carrying it to nERA is gone; the highlighted row is his xnERA (Misiorowski 2025: 3.01).

* **Pitchers' fantasy boxes: points per IP, ranks by role (Sean, 30 Nov 2026)**: the Fantasy tab / draft-room tiles add **points per IP** after points per game, each with its rank among all pitchers and, on the line under it, among the SPs or RPs he was that season (`p.primary`; the season points and points per game tiles rank the same way).

* **The xK% build-up is the fit itself (Sean, 30 Nov 2026: "My worry is just not being able to explain a guys xk% with that there", "Can you name them")**: on the xK% / xBB% tab the K% table is `renderXkFit` — the league's K% plus each input of the xK% fit (`XKM`, the tier xK% reads; the Stuff side swaps in the Pitching+ models' expected strike rates) at weight × (his − the league's), added up in six named groups (Whiffs and swinging strikes · Fouls · Called strikes and the zone · Swing decisions and contact · Batted-ball mix · Velocity and stuff grades), each opening to its inputs; the last row is exactly xK% (Skenes 2026 Raw: 22.2 → 27.2). No "everything else" and no repeatable / luck split. The old dial table (`renderKArchetype`) is the fallback when a file lacks an input of the fit. The old Raw side's "Expected K%" row was his actual K% regressed by batters faced, not the xK% fit.

* **Labelled xK%, not Pitching+ xK% (Sean, 30 Nov 2026)**: every on-screen label for the stuff-side strikeout rate (bars, columns, the build-up title and its marked row, glossary) reads xK%; the key is still `xks`.

* **Auction: your bid stands when nobody can top it (Sean, 30 Nov 2026)**: after your bid or nomination `mkAutoSell` checks every other team's max bid (money less $1 for each other open spot) and whether the player fits its roster; if none can go above your bid the lot sells to you at once instead of running the clock (not in an offline draft).

* **xK% without 2-strike Whiff% (Sean, 30 Nov 2026: "get rid of the 2 strike whiff part on the percentile bars and in the formula")**: the first four tiers of `XKM` are refit with `s2whf` out (every 100+ BF pitcher-season 2020-26, 3,389; each input against its season's league as the app centres it, ridge λ 3, BF-weighted; the same recipe reproduced the old weights, e.g. csw 1.36 vs 1.44, foul 1.56). Same-season rmse 0.81 → 1.31 on the top tier; the forward test (next season's K%, held out by season) was identical with and without it, so the loss is in how well it describes the season only. The Swing & Miss bars are K% · Whiff% · Called Strike% · Foul% of contact (xK% · xWhiff% · xCalled · xFoul% on the Stuff side) and the xK% tab drops its 2-strike rows; `s2whf` / `ns2whf` stay Leaderboard columns. Schlittler 2026 Stuff side 23.3, Raw 30.8+. The weights in the file are approximate to the old fit's recipe, not its exact scratch run.

* **xK% reads Foul% of contact (Sean, 30 Nov 2026, Kade Anderson: the build-up said fouls were 19% and above the league while the bar had Foul% of contact at the 14th percentile)**: the xK% fit's foul input is `fpc` (Foul% of contact, the bar's own number) in place of fouls per pitch — refit on the same data it fits slightly better (same-season rmse 1.28 vs 1.31); the Stuff side feeds the foul model's chance on contact (`nfpc`). `xKLeague()` carries the league `fpc`; the build-up's Fouls group shows Foul% of contact, with the bar's percentile in its fill.
* **Auction: nominating from the queue and your bid standing** are in; **the draft-room history page** is in (see above). 

* **xnERA and xK% use the card's own expected rates (Sean, 30 Nov 2026, Schlittler: xK% 23.0 beside an xWhiff% bar of 27.0)**: `XN_STUFF` is false, so xnERA, its build-up (`renderXnBuild`, `xnCore`), the xK% bar / column (`xks`) and the xK% build-up all take the location-aware expected whiff, ground-ball and popup rates the xWhiff% / xGB% / xPU% bars show (the stuff-only ones stay as the second whiff input of the fit). Schlittler 2026: xK% 26.0 on the bar, the xK% build-up and the xnERA build-up. The old stuff-only xnERA forecast next season's nERA a little better (r .600 vs .590) — the price of lining up with the bars. Tested for Cavalli / Schlittler's "walks should help": adding his BB% to the xK% fit improves the same-season fit (rmse 1.28 → 1.14, −0.73 K% a BB point) but not next season's K% (3.525 → 3.524), and xBB% / called-strike% add nothing since the fit already carries their pieces (Strike%, 1st-pitch, 3-ball strike%, CSW%) — not shipped.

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
