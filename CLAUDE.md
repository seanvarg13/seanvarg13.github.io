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
and then, in the same job, rescores every past season and postseason and rebuilds this one (`cloud_daily.py --rescore …`, then `--steps mlb`) — its own concurrency group, since a scheduled backup arriving in the daily group cancelled a queued retrain (30 Sep 2026). Its last job, and that of
the pitch models' retrain (`train_stuff.yml`), starts a Daily update run for the minor-league seasons the models grade, Triple-A and Single-A, and waits for it (`tools/start_rescore.py`, 25 Dec 2026). The Mac's publisher (`upload_models`) no longer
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

`index.html` does **not** round-trip with the Mac (the published one is stamped: `?v=` hashes, `DRAFT_BUILD`), but since the cloud publishes, the copy here is
the one that counts: edit its markup here. The stamps in it and in `build.json` are rewritten by every publish; when merging here, recompute them from the files
(`cloud_daily.restamp()`; sha1 of the contents, first 10 hex) so the live page picks the change up at once.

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
| `index.html` | page shell with the header, the phone's bars and the page's sections; loads `defaults.js`, `themes.js`, `data.js`, `app.js` in that order |
| `app.js` | the whole front end, one IIFE, ~12,200 lines |
| `styles.css` | light + dark, every scheme; new rules go in the `@layer now` block at its end (§8, "The review, part 2") |
| `themes.js` | colour schemes and fonts; sets scheme tokens on `<html>` before first paint |
| `defaults.js` | the site-wide Appearance default, written by `serve.py` |
| `data.js` | **generated** — `window.DRAFT_DATA`, the current season |
| `days-h.js`, `days-p.js` | **generated** — `window.DRAFT_DAYS`, per-game rows for splits and date windows, hitters' and pitchers' (with the `:er` rows) in a file each (16.6 / 12.0 MB since 20 Oct 2026; one `days.js` before), each loaded only when a view needs that side |
| `fantasy.js` | **generated** — official counting stats + game logs for the fantasy pages |
| `hist/` | **generated** — one file per past season/level, plus `index.js` (search index), `career.js`, `minors.js`; a finished season's day and arsenal files are gzipped, `hist/days-2025.js.gz` (§8, "The site under 1 GB") |
| `build.json` | `{build, at}` — the running page polls it and reloads itself when the id moves |
| `sw.js` | the service worker (28 Oct 2026): the versioned files from its cache, the page network first with the cached copy as the offline fallback; registered by `app.js` on the live site only (`registerSW`; `?sw=1` tries it anywhere); round-trips like `app.js` (`sync_tools.py`) |
| `manifest.json`, `icons/` | home-screen web app |
| `fonts/` | the typefaces, Google Fonts' own files with their license (23 Dec 2026); named at the top of `styles.css`, stamped by both publishers, kept by `sw.js` |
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
  `ne` (25 Dec 2026) = nERA's league: `l` the rate of each of its twelve inputs, `s` / `r` how far the starters and relievers sit from it (part last season's in a season's first
  six weeks, `prior_roles`), `x` / `xs` the
  level's stretch for nERA and xnERA, `ib` the pitches in the data for each intentional walk (4; 1 below Triple-A).
* A pitcher's `ctx.ne` = the counts nERA reads: `[K, BB less intentional, intentional BB, strikes, contact in the zone, swings in the zone, EV sum and count on
  flies, on liners, on grounders, outs in starts, outs]`; `ctx.st` = the pitch models' chances summed over every pitch, `[n, whiff, GB, PU, foul, wOBA on contact,
  swings and whiff with location, balls in play, GB and PU with location]`.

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

**(The site's xwOBA is the five-skill sum: last entries of §8. What follows is history and the ball-by-ball model that feeds it.)** **Since 11 Oct 2026 the site's xwOBA is talent xwOBA** (§8, "Talent xwOBA is the xwOBA"), and since 18 Oct 2026 it carries his parks unless a switch says park-neutral (§8, "xwOBA carries his parks"); since 23 Oct 2026 xSLG is built from the same skills (§8, "xSLG from skills"); what follows describes the batted-ball model, which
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

**Mix xISO** (`mixiso`; hitters' and a pitcher's Stuff-side `nmiso`, a pitcher's Raw side **Mix ISO**; since 26 Dec 2026 in place of Mix xwOBA / Mix wOBA, Sean's ask): the ISO an average
hitter would have with his batted balls. Every ball in play (bunts out) takes the dataset's extra bases for its type (GB, PU, LD / FB each pulled, center or oppo; `consts.mix.xb`, ground balls
one bucket), and the average is put per at-bat with strikeouts at the league's rate (`consts.mix.isoK`), so the league's hitters average its ISO (`consts.mix.iso`). Hitters read `ctx.mix`
(so windows and splits work); pitchers their GB / popup shares and `xb.air`; the Pitching+ side its expected mix. Worked out in the browser (`mixIso`, `mixIsoP`, `mixIsoOf`), and by
`build_career.py`'s `mix_iso` for the season table. The build still writes `mixw` / `mixsum` / `mixn` (his October copy at `/xyz/` reads them).

**(What Stuff+ is and how it is scored was replaced on 28 Dec 2026, last entries of §8; the models below still feed it.)** **Stuff+** (`add_stuff` / `stuff_grade` in `build_data.py`, `stuffFrom` in `app.js`; Sean, 26 Sep 2026): each pitch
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
so every window / split Mix xwOBA read far too low (full-season values were right) — fixed 27 Sep 2026; past seasons need a
rebuild to pick it up.

**Mix ERA** (`mixERA`): the ERA his batted-ball distribution *alone* is worth — same league-value-per-type
machinery, but K% and BB% held at the pool's, so it is the mix and nothing else. ~4.15 is average, lower is
better.

**(Superseded 28 Dec 2026, last entry of §8.)** **Luck-neutral ERA / nERA** (`neutral_era` in `build_data.py`, `NE` / `neraOf` in `app.js`; since 25 Dec 2026): the league's ERA moved by how far he sits from
the season's league on twelve things. Per batter faced, intentional walks out: K% (−.0918 runs a point), BB% (+.05), HBP% (+.05). Per typed ball in play: GB%
(−.0068, and −.0239 more over the league's rate), FB% (+.0157), LD% (+.0054), PU% (−.03). Average exit velocity on flies (+.0738 a mph), liners (+.0535) and
grounders (+.0227). Strike% (−.0291; `ne.ib` pitches out for each intentional walk) and zone contact (+.0242). Each gap is pulled toward the average of the league's starters
or relievers (by his share of outs in starts) by `NE.k` / `NERA_K` units of average: K 120 batters, BB and HBP 150, GB 45 balls in play, FB 60, LD 100, PU 60, exit
velocities 70 / 50 / 40 balls, Strike% 60 pitches, zone contact 40 swings. With d the sum, nERA = lgERA + x·d over the league and lgERA·e^(x·d / lgERA) under it, so
nobody goes below zero; x (`consts.ne.x`) is 1.5 in the majors, 2.25 in the minors, which leave zone contact out. No runs, hits, homers or outs on balls in play. A
part of a season (dates, last N, one hand, a park, his starts) is pulled toward his own whole season instead, by the same units (`neSea`), so the parts average out to it. A
single outing in Game Logs keeps its raw rates (no pull), so a few outings' total, which is pulled, can sit outside every one of them: a line under the table says so. A
span of seasons added up is his seasons' own nERA and xnERA averaged by batters faced (`ofSeasons`), like his Career row. **The formula is written twice, in Python and in
`app.js`: change both** (`window.__neraCheck()` compares them, and `tools/check_site.cjs` fails on a difference).

**(xnERA and the Stuff-side xK% are gone since 28 Dec 2026.)** **xnERA, xK%, xBB%** (`XN` / `xnParts` in `app.js` only; since 25 Dec 2026): nERA's shape with none of his results in it. xK% (the Stuff side's) = the league's K% + .63
xWhiff% (with location) + .85 xFoul% of contact + .34 xGB% + .56 xPU% (those three off the pitch alone). xBB% (both sides') = the league's BB% − .53 Strike% − .165
1st-pitch Strike% − .09 3-ball Strike%. xnERA's d = −.086 runs a point of xK%, +.086 a point of xBB%, −.0515 xGB% and −.13 xPU% (with location), +.0102 for each .001 of
expected wOBA on contact (off the pitch alone), − .075 (which puts its average on nERA's), stretched by `ne.xs` (1.3; 1.95 Triple-A, 1.4 Single-A) and bent the same
way. xnERA takes both before the bars clamp them at zero, and its strike rates leave out the balls of intentional walks (`ownStrk`, his and the league's; the xBB% bar and
column keep them in, so the two can sit a little apart). Everything is against the season's own league, so a season the pitch models read hot or cold cancels out; the models'
rates are on the season's level (`xLevel`: what the league's pitchers with 20+ batters did less what the models expected, by pitch type where a type has 2,000+ swings or balls
in play and the league's shift where it hasn't; fouls and contact quality have one shift each).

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

**Percentile pools.** Hitters are always ranked against hitters with **300+ PA** (`REF_MIN_PA`; in step with the games played while a season is
young, `meta.refMinPA`), pro-rated inside a date window or split; the Min PA box only controls who is *listed*. Pitchers use the Min IP pool. Percentiles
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
| `tools/season.py` | every season's dates, which season a build day belongs to, and MLB's finished games, a suspended one once (`games()`); the build scripts import it, so it is mirrored too |
| `tools/whats_new.py` | the morning run's "anything new?" — MLB's schedule against each file's last game day; repo only, run by the workflow |
| `tools/start_rescore.py` | starts a Daily update run that rebuilds the seasons named, waits for it and ends as it ended; repo only, run by the two retrain workflows |
| `tools/check_numbers.py` | the numbers check before each publish (22 Dec 2026), everyone's count against MLB's own line and what a rebuilt season has lost among it (`--lines all` for every stored season, `--built aa-2026` for one just built); repo only, run by `cloud_daily.py` |
| `tools/build_pitchsim.py` | the pitchers' "Most similar pitches" → `hist/pitchsim.js` (about a minute); repo only, run by `cloud_daily.py` |
| `tools/models/pitch_heat.py` | which pitch characteristics go with strikeouts, by pitch type → `hist/pitchheat.js`; repo only, run by hand |
| `tools/build_pitches.py` | each pitcher's pitches by season, month, half, park and side → `hist/ps/`, `hist/pn/`; repo only, run by `cloud_daily.py` |
| `tools/build_home.cjs`, `tools/headless.cjs` | home's day-file lists → `hist/home.js`, by the site's own code in headless Chrome; repo only, run by `cloud_daily.py` |
| `tools/build_hand.cjs` | this season's xwOBA against each side → `hist/hand.js`, every finished season's → `hist/handy.js`, by the site's own code; repo only, run by `cloud_daily.py` |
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

**Everything dated before 22 December 2026 is in `docs/HISTORY.md`** (moved word for word; this file had passed 960 KB). `grep` it for a
feature before changing one: it holds what Sean asked for, what was tried and what he had taken off. "§8" in a comment or an entry can mean either
file; a later entry wins. New entries go at the end of this section; move a finished month over when this one gets long.

**Standing rules** (each one's story is in the history):
* Don't bring back a look, a stat or a page he had removed unless he asks. Mock up a visual redesign before building it.
* Any later xwOBA change reports two lines beside the forecast r: Isaac Paredes by season, and the soft pull hitters' next-season bias.
* xnERA (28 Dec 2026), Stuff+, nERA and FIP (all 31 Dec 2026) are gone; SIERA is the pitchers' headline. **Stuff xK%** is the one number for what a pitcher's pitches deserve: no results of his in it.
* **Double-check every piece of work before calling it done** (Sean, 24 Dec 2026: "something i want to add to every process you do is double checking ... to ensure accuracy and
  everything that is possible is done to achieve the intended goal"): work a number out a second way, compare what's stored with what the page shows, open the page at phone and
  desktop size, and say what couldn't be checked. For a change to a model he also wants several agents as harsh critics, before it's built and again on the finished site, each
  one re-checking its own findings.
* A tap on a player opens his page as the popup from every page but the header search.
* Mock draft: nominations mostly follow the board, never a deep player early; prices come from his 2026 room (22 Dec 2026).
* Never put `filter` or `transform` on a scroller with sticky children (iOS stops painting its cells); keep a table's frame a `box-shadow` ring.
  Widen a selector with `:is()`, never by inserting a comma. A mid-line `//` swallows the code after it; use `/* */`.
* Removing and re-adding the home-screen app deletes what it saved: have him Export or turn on Sync first.
* Never pull a stat's season file or a day file onto a page that doesn't need it; phones pay for every one.

* **xwOBA: line drives at 60%, pull credit by exit velocity (Sean, 22 Dec 2026: "a xwoba model that is better than the current one ... but doesnt sacrifice isaac paredes")**: two changes, in `app.js` and `tools/build_career.py` alike. (1) `XBAB.ld` 3.73 → **2.24**: LD% repeats at only r .33 and was credited at its same-season weight. (2) **`PULL_EV` −0.015** (`pullFit`): xHR/FB's Pull FB% weight (0.097) falls 0.015 a mph of EV90 over the league, never under 0 — a pulled fly ball is worth more to a soft hitter. Extra power is measured against the plain fit's home runs (`xhf0`), or it takes the credit straight back.
  - **Tests** (scratch `hx/`, the site's own `V()` on every hitter-season 2015-26, season-centred; live → new): first half → second half wOBA r .425 → .439 (better in 10 of 11 seasons), next season 300+ PA .569 → .576 (8 of 9), 100+ PA .479 → .484; the same season .833 → .828. Settings picked on 2015-20 alone also beat the live build on 2021-26 on all three forecasts. xBABIP → next season's BABIP .434 → .462.
  - **Paredes** 2022-26: .336 / .358 / .325 / .361 / .358 → .346 / .364 / .331 / .366 / .360; his next season against his xwOBA ran 6 points under-rated, now even (mean miss 23.9 → 22.7). His kind (bottom-third EV90, top-third Pull FB%, 189 pairs): 2.9 points under → 0.9.
  - **Any later xwOBA change must report these two lines** (Paredes by season, and the soft-pull group's next-season bias) beside the forecast r. Tested and refused for failing them: an EV90 term (+.004-.010 r, soft pullers 5-7 points under). Little or worse: other K% / BB% halves, HBP pulled to the league, Extra power scaled, blending in the ball-by-ball model. Hard pull hitters still run ~7 points over next season; no fix found.
  - Regenerated: `hist/career-bb.js`, `hist/c/*`, `hist/lg/*`, `hist/home.js`, `hist/topxw.js`.

* **Pull credit steeper with exit velocity (Sean, 22 Dec 2026: "fix the sluggers who pull a lot being too high")**: `PULL_EV = { at: 0.06, mph: -0.03 }` — the Pull FB% weight in xHR/FB is 0.06 at the league's EV90 and loses 0.03 a mph over it, zero from 2 mph over (was 0.097 − 0.015 a mph). `TW_HF.w.pfb` 0.097 stays only for the plain home runs Extra power is measured against. Tests (scratch `hx/`): next season's wOBA r .576 → .579 (8 of 9 seasons), second half .439 → .442 (10 of 11), 100+ PA .484 → .487 (10 of 11), same season .828 → .828; both 2015-20 and 2021-26 improve.
  - **Hard pull hitters** (top-third EV90 and Pull FB%, 269 pairs) ran 6.7 points over next season, now 5.2. About 5 of that is ordinary regression any high xwOBA has (next season = 0.73 × this one); beyond it they were 1.8 ± 1.9 over, now 0.8. Pushing the raw number to zero would underrate them for the season they had — don't.
  - **Paredes** 2022-26: .346 / .364 / .331 / .366 / .360 → .345 / .367 / .334 / .366 / .361; next-season lean −0.2 → −1.5 points, mean miss 22.7 → 23.0 (23.9 before 22 Dec). Soft pull hitters 0.9 → 0.8 under.

* **xnERA purely stuff and expectations (Sean, 22 Dec 2026: "i want xnERA to be purely stuff related and expectations, is there a way to keep that?")** (its formulas were replaced on 25 December, below): the review found xnERA forecasting worse than nERA (next ERA r .350 against .409). Offered and refused by that ask: blending his actual K% / BB% in (.430). Built instead, with no strikeouts, walks, whiffs, hit batters or ERA of his in it:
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

* **Bullpens opens faster; dark mode readable again (Sean, 22 Dec 2026: "Ok so 3, what about any formatting and template / theme changes too")**:
  - **Bullpens** (~3.5 s → ~2.4 s): outings read straight off the file's rows; expected points per start rebuild only his starts (`fantFill`); `V()` sums a window's rows with plain loops instead of a closure per field, which every date range and Last-N view gains from; `offSeason()` asks the clock once a minute. Checked against the live site: Leaderboard, Recent, Fantasy columns, Bullpens and three players' every tab, row for row the same.
  - **Dark mode**: the row band was a fixed near-white (10 Dec), so every other row's white names couldn't be read. It is `--rowband` now, with a dark value; use it for any banded row. The Committee chip and the page-size menu were white on white / navy on black.
  - **Phone**: the season table sits 26px under Bio / Playing time (the 16 Dec row wrapper had left 156px), and the Lineups / Rotations tables line up with their bar (12px each side).
  - Never color text with `--stripe-line`: it is clear on Carolina blue, and a column drawn in it had been invisible.
  - **Theme options mocked up, A was built, see the next entry**: A navy bars, B today's light blue with navy type on it, C white bars. White type on Carolina blue is 2.4 to 1 contrast (4.5 is the readable minimum); navy on it is about 6.

* **Navy bars: Carolina navy was the default theme for that day (navy and white that evening, UNC Main since the 23rd, below; Sean, 22 Dec 2026: "Do option A")**: navy carries every bar, header, table head and the player banner on a phone and a desktop alike; Carolina blue (navy type on it) marks only what's picked — the current page, the sorted column, the page number, Regular Season | Playoffs, the Settings tab, Job safe — and the thin rules on navy.
  - **Where**: the `unc-navy` scheme in `themes.js` (its `phsep` token keeps the phone's header and the bars' outline navy), with its picked states in the `data-scheme="unc-navy"` block at the end of `styles.css`. A new picked state on a band needs a line there, or it draws navy on navy.
  - **Every device moves to it once** (`draft2027.navy1`, as the UNC move did); a colour he set in the customizer stays saved there. The light-blue look is still the `unc` scheme: to go back, make it the default in `themes.js` and `defaults.js` with a new one-time flag.
  - **One name size**: Bullpens and Depth charts names are 13px like the Leaderboard's and home's (they were 15).
  - **Dark mode, the draft room and the Fantasy boxes**: both are drawn on white, so they take the light palette inside (`#mkroom`, `.fanttiles`); their type had been near-white on white.
  - Checked with a contrast scan (every piece of text against its ground) over ~50 page states a size, light and dark: nothing on a bar under 2.6 to 1. What's left under it is white type on the pale middle of the heat map, as before.

* **The design round (Sean, 22 Dec 2026: "Do 2, 3, 4, 5, 6, 7" of seven suggestions; the first, Bio under the season table on a phone, he left out)**:
  - **Heat map**: `pctStyle` keeps deepening past the 95th (to `rgb(140,13,27)`) and under the 5th (to navy), where Savant's scale stops; the percentile bars and the header's pills stay Savant's. The Leaderboard's other columns take a light wash (`softHeat`, `--soft`, class `softheat`, none in the middle fifth); Table format ▸ **Light heat map** turns it off (`state.tbl.soft`), **Full heat map** is the old switch.
  - **Mock draft home** (`mkHomeBoxes`): under the buttons, his last five drafts (top player, share spent on hitters, finish) and the top of the board (15, 10 on a phone; $ when his room is an auction). An opened past draft's view buttons were cut in half; fixed.
  - **Table headers keep a stat's own capitals** (xwOBA, nERA, wRC+, Player): one rule at the end of `styles.css` takes `text-transform` off every `th`, the Mock draft room's too. Type headers in `app.js` the way they should read.
  - **Lineups / Rotations tinted** by projected wOBA (bats) and ERA (starters), FanGraphs' 2027 systems averaged, against the clubs' projected regulars; no system projects xwOBA or nERA. The one-club tables have the column.
  - **Pitchers' Workload box** beside Bio (`workBox`, the Playing time box's twin): starts, innings, IP / start, pitches an inning and a batter with percentiles, pitches and batters a start, and the last ten pitch counts when `fantasy.js` is already in (it never fetches it). The season and projections tables run the full width of the boxes above on a desktop.
  - **Settings ▸ Appearance**: the long paragraphs are a line each.

* **One soft shadow on every table (Sean, 22 Dec 2026: "add it to all of them")**: off again on 23 December, with every other shadow on the site (below).

* **Regular Season | Playoffs is a bar of its own (Sean, 22 Dec 2026: "make the regular season and playoff ... selector separate from the rest of the ... standard stats table")**: `viewBar` with class `sbkind` in `seasonBlock`, just under a hitter's Standard / Batted Ball … bar, in that bar's dress. Both bars sit under the title ("Standard batting") and over the table (his ask an hour later; `box.prepend(hd)`) (picked side white). The strip on the table's top edge (`.sbtabs`) and the code that sized it to the table are gone; its old CSS rules match nothing.

* **An opened draft in History is one scrolling page (Sean, 22 Dec 2026: "make the draft history for each draft be full tables and the page requires scrolling")**: under `body.mkhone` (set in `mkDrawHist`, cleared by `renderMock`) the page (`main.wrap`) scrolls and every table is whole, in all four views; the one-screen flex page before it had squashed All rosters' tables to slivers. A team or view change keeps the scroll, another draft opens at its top (`mkHlast`). The × row stays at the top on the page's own ground (it had been a grey strip on History, Trends and setup too). The list of drafts and Trends still scroll inside their one table.

* **The review's mistakes fixed; the draft room and player pages lighter (Sean, 22 Dec 2026: "them all except show me what 13 looks like before doing it and also same with 14", of 26 recommendations)**:
  - **Speed**: 61 `#mkroom:has(.mkmain.split)` rules, `tr:has(+ tr.tot)` and a few `body:has(…)` / `html:has(…)` made every text change restyle the whole page: 85 ms a clock tick in the draft room, 97% of a phone-speed processor. They are classes now (`mksplit` on the room, `btot` / `bgap` on a table's row, `data-pg` and `mkhistpg` on `<html>`, `mkroomon` for the room's dropdowns): 0.4 ms a tick, 12%. Player pages do about 30% less work. **Never write a `:has()` that starts at `:root`, `html`, `body`, `#mkroom` or a table row**; set a class where the page is drawn.
  - **Mock draft**: a hitter who threw a mop-up inning, or a pitcher who batted once, is one player in `mkPool` (both only with 100+ PA and 80+ batters faced). 35 hitters had carried 50-70 points of a made-up relief season: Javier Sanoja was 68th and sold for $17, now $1.
  - **Year over year**: a pitcher's expected rates are on each season's own level (`xAdj` in that season's dataset), so they match the xnERA tab; a hitter's pieces are the xwOBA tab's park-neutral numbers with Parks a row of its own.
  - **Walk rate** (`renderBBBuild`) is the xBB% formula itself, ending on the site's xBB% (`BBCONV` is gone). A hand split has no IP / start.
  - **Below Triple-A** there is no xwOBA anywhere (it had repeated the wOBA); a player with no MLB seasons shows his minors lines without asking.
  - **Glossary** (`GL_LIST`) and **How this page works** rewritten to what the site shows, in American spelling; every printed "colour" is "color".

* **The review, part 2: a lighter site, and snake drafts that vary (Sean, 22 Dec 2026: "them all", items 4 (snake), 23, 24 and 26)**:
  - **`index.html` is the template now.** The header's links, the phone's top bar and bottom bar and a "Loading…" line are written in it, so the page has its header from the first moment (a computer used to show the old Fantasy ▾ / Leaderboards ▾ / Compare menu until the numbers were in, a phone no bars at all). `app.js` only lights the open page and fills the date pill. A new page: a link in both `<nav>`s.
  - **Code out of `app.js`** (1.45 → 1.28 MB): the card tabs nothing opens (Compare, Rolling, BABIP, Stuff, pERA, uERA, spreadsheet, the old season table …), a card's own comparison, Recent (`#trending` opens the Leaderboard), the header's menus, the draft room's sounds, the holiday effects, leaf piles, seasonal header art and background swirls. **Kept**: `/xyz/` (his October copy) and `docs/mock-room-classic-revert.patch`; the patch no longer applies, the room before 4 Dec is commit 7f9b3ad.
  - **`styles.css` rebuilt** (988 → 608 KB, 154 → 98 KB on the wire) by `tools/tidy_css.cjs`: rules for things that can't appear, declarations always beaten, and the specificity padding squeezed to ranks, so every rule still beats exactly the ones it did. **Write new styles in the `@layer now { … }` block at its end, each declaration `!important`**: an important rule in a layer beats every one outside it, so nothing needs padding (`:not(#_#_)`) again. **After any style change run `tools/css_same.cjs <old copy>`**: it lists every element whose look moved, on ~20 page states a run. The rebuild came out identical in 25 runs (phone, computer, dark, the draft room mid-draft, the Appearance looks), about 1.2 million elements.
  - **The game-by-game files wait until they're needed** (`getDays`, `warmDays`): they came down in the background on every visit, 8 MB each morning in season. Now opening Filters (or its Dates / Splits tab) starts that side's file, and Game Logs, splits and date ranges ask for it as before.
  - **Snake drafts** (`mkAiChoice`, `mkSnakeKeys`): every player has one draw for the whole draft and each team its own taste on top, so who slides and who goes a bit early changes every time; it was fresh noise on each pick, which averaged out to the board. A player can slide up to 1.45x his rank, but **`MK_EARLY` is a floor on how soon he can go** (Sean: "make it so that it isn't broken where really bad players go decently early ish"): rank 100 not before pick 82, 150 not before 127, 200 not before 174, 300 not before 266. 485 drafts: spread by rank 1.6 / 4.3 / 6.7 / 10 / 14 / 17 picks (ranks to 12 / 30 / 60 / 100 / 150 / 220), about three quarters of NFBC's real drafts (2.0 / 5.3 / 8.2 / 12 / 19 / 24; it was a third), and nobody ranked past 200 went before pick 174. Loosen `MK_WANDER` for more variety, never `MK_EARLY`.
  - **Two catchers, six relievers at most** for a computer team (`mkGlut`), in both kinds of draft; 3 teams in 10 had been ending up with three or more catchers. `tools/mock_check.cjs` (16 auctions) is unchanged by it.
  - CLAUDE.md's 1-21 December entries moved to `docs/HISTORY.md`.

* **The review, part 3: the draft room (Sean, 22 Dec 2026: "them all", items 5-9, 16 and 20)**:
  - **Who has the high bid**: the lot box shows the bidder under the price ("$8 / Team 2", "you" when it's his); the Budget view's "high bid" tag follows the bidding.
  - **Worth to you** (a small "you $24" under each price, green for a bargain, red for an overpay): built here, off again on 23 December ("i dont get the point of this at all and it just makes it all busier"). Don't bring it back.
  - **His 2027 as boxes** (`outlook27`): ADP, what the room pays, projected points with ranks, points a game and the projected line open the player page's **Fantasy tab** ("2027 projection"), above this season's, until the season catches up with `FGP_YEAR`. They led the draft room's player window too until the 26th; it has his last season's fantasy points again (below).
  - **ADP counted once each**: FanRanked's list is NFBC and Fantrax averaged, so NFBC had two votes. `hist/adp-2027.js` reads `nfbc`, `fantrax` (its own reading, off FanRanked's board) and `rtsports`, one vote each, and **`espnadp` with as much weight as the other three together once ESPN's 2027 game opens** (`BOARD` in `tools/build_offseason.py`, which writes `only` and the weights itself). NFBC's drafts are the last 45 days once there are 30 (84 now). **Proj** averages the systems that make their own numbers (`fgOwn`: Depth Charts, ZiPS DC and ATC are blends, THE BAT and THE BAT X count once), on the Lineups / Rotations tints too.
  - **Drafted players with no 2026 line are on the board** (`stubs` in `hist/proj-2027.js`, written by `build_offseason.py proj`): anyone FanGraphs projects whom NFBC takes in its top 450 (Pepiot, Puk, Pablo López, Steele, Westburg, Musgrove, Henriquez, Randy Rodríguez, Schwellenbach, Santander) plus Sato (`ASKED`).
  - **History is backed up by Sync** (`SYNC_HIST`, `syncMerge`): drafts from both devices are kept, a delete travels, a new draft arrives without a reload, and nothing syncs while the room is open. A saved draft is 5-7 KB, was ~25 (`mkPack` / `mkUnpack`: the picks once, the rosters rebuilt). The draft setup syncs too.
  - **Fixed**: a saved draft holding a player who had since left the board wouldn't open (`mkGone` keeps his name, club and position).
  - **The room in the navy theme**: navy names and table heads, Carolina blue for Offer, the open tab and the pick that's up; it had bright blue names and red lines. The snake strip shows a last name, not "Jr.", and its third line whole.
  - **Links are `#2b6ea6`** (`accent-2-text`; `#4b9cd3` was 2.9 to 1 on white, too pale to read) and the small gray type (`--muted`) is a step darker in the light.
  - **Settings ▸ Appearance**: each group of colors once with its roles together (`CZ_GROUPS`; the headings came up eleven times), one swatch a box, and the team list behind **Use a team's colors** (`cz.open`; its file downloads only then). The picked button and sorted header follow the main color, and the titles the text, until one is set on its own.

* **The review, part 4: home, projections, Bullpens, search (Sean, 22 Dec 2026: "them all", items 10-12, 15, 17 and 18)**:
  - **Home from November to mid-March** (`offSeason()`): 2027 draft prep (Mock draft, Depth charts, Bullpens) where Last game day stands in season (the winter's moves under it went on the 24th, below). Last game day comes back by itself in the spring. A phone's home had kept a 1px outline round the page.
  - **2027 projections** have their own columns (`PJ_COLS`; a starter's, a reliever's and a hitter's): in the season table's, half were dashes, and ERA, saves, holds, quality starts and steals weren't there. `tools/build_fgproj.py` keeps players with 20+ PA or 5+ IP: FanGraphs gives every minor leaguer a line of one plate appearance, which was 1.2 MB of the 1.5 each player page downloaded (397 → 112 KB on the wire). `T` = a reliever's club, `N` = the name of one with no line this season.
  - **Bullpens opens on next season in the winter** (`penProj`; the Season button has the 2026 windows): FanGraphs' projected saves and holds by club with the winter's moves, Job = Set / Leaning / Open by the closer's share of them (70%, 50%), and the closers still unsigned. The 2026 windows count a man's saves for the club he threw them for (`team0`).
  - **At risk means it**: under 60% of the club's saves in the window, or an ERA of 6+ with a blown save. On 906 club-months of 2024-26, a closer still pitching had lost the job a month later 37% of the time when at risk, 12% when safe and 58% as a committee's leader; the old rule (two blown saves) gave 25% against 15% and called 20 of 30 at risk or shared. Blown saves alone hardly matter; his share of the saves does.
  - **Whole tables on the player's page**: the season table with the minors in and the pitchers' Game Logs no longer scroll inside a 470px window (`@layer now`; a long career's season table has a window that fits the screen since the 24th, below); a log of 40+ outings repeats its column names each month (`tr.gmhd`).
  - **Search**: names with a word that starts with what's typed, then by playing time (`srchOf`: big-league PA / batters faced, each season worth 60% of the one after it, minors a tenth); it ran A to Z. His club today and his position beside the name.
  - **Rating, WSGP and u(K-BB%) are off the site**: the columns, picker, sorts, glossary and saved lists. Advanced is xnERA, ERA, FIP, SIERA, xK%, xBB%, x(K-BB)%. The pool's score (`meta.pitcherWeights`) is still computed; nothing prints it. The column picker's Reset goes back to the Standard set.
  - `tools/check_site.cjs` in four lanes (each size, `ONLY` in halves) takes 40 seconds against four minutes.

* **2027 is set up, and the numbers are checked before every publish (Sean, 22 Dec 2026: "them all", items 1 and 25)**:
  - **`tools/season.py`** has every season's dates, from MLB's Stats API, and says which season a build day belongs to. No year is typed into a build script any more (the career files' list of clubs, `range(2000, 2027)`, was the last to go; `build_data.py` had `SEASON = 2026`: 2027's first games would have gone into 2026's numbers; spring and the minors had no 2027 at all).
  - **The move**: data.js goes to the new season once 15 of its games are final (every club has played; March 24 is Opening Day, so about the morning of the 27th). `cloud_daily.finish(y)` first gives the old one its own files (`hist/mlb-<y>.js`, `days-`, `fantasy-`, `lineups-`); if they can't be built the site stays where it is. From October on they're made as soon as a season's last day has passed. That morning the official lines and the search index are built before the first publish (`official()`); the career files follow with the minors, since they read 44,000 old box scores when GitHub has dropped the download cache. It drops one nobody has read for a week, so `daily.yml` reads it on Mondays and Thursdays when there's nothing to build. The builders skip a finished file whose season data.js still holds.
  - **Traps the daily build had never met** (the site was first built in September, so no build had run at a season's start): the Triple-A fetch wrote future days down as "no games" for good; the minors asked pybaseball for the whole MLB season, whose empty answers it keeps for a year, so data.js would have lost those days too; each night's games, first asked for the next morning, came back as that early copy once three days old; the league's rates came only from hitters with 20+ PA and pitchers with 20+ batters, so there was no xwOBA for a week; a splitter had no baseline until 500 had been thrown (last season's stands in, `prior_types`; in a full season too, so Kodai Senga's 2026 Stuff+ went from 116 to 106: the league threw under 500 forkballs and his had been graded against every pitch); a failed minors build stopped the fantasy, index and career files; one stalled connection to MLB held a build two minutes (`season.get` gives up after 30 seconds and asks again). Now nothing past yesterday is ever asked for, the last three days are read fresh every time, and pybaseball only gets a day once it is older than that.
  - **`meta.games`** = how many of MLB's finished games are in the data (`short` = the days missing any). A morning when Savant is a few short publishes, and `tools/whats_new.py` has the later runs build it again.
  - **`tools/check_numbers.py`** runs inside `publish()` before the page check: the games, the players and plate appearances, the league constants, the columns every qualifier must have, no column's average jumping overnight (limits twice the most any moved on the 150 mornings of April and May 2025 and 2026), the day rows adding up. Anything off and nothing is published; the failed run is what GitHub mails about. A change made on purpose: tick "accept" on the run (`ACCEPT_NUMBERS=1`; the two retrain workflows set `moves`, since 25 Dec: a jump goes by, a lost game or column doesn't).
  - **April on the page**: every minimum follows the games played (`meta.refMinPA` = 300 at 2,430 games with no floor of 50; `soFar`, `lgMin`, `teamGames`, `qualPA` in `app.js`), so the Leaderboard has every regular from the first weekend. For the first 45 game days (`youngSeason`) home's Trending is the last 7 days until there are 100 PA to look back on. The off-season home stays until the new numbers are in. xnERA reads the stuff-only rate where no pitch has 5 swings or 5 balls in play yet (`pitchRatesRaw`), so a first start has one. A hitter without five timed runs yet has last year's sprint speed (`sprint_speeds`).
  - **The Mock draft and Depth charts keep the winter's board** (`mkY`, `mkBase`): 2026 stats, eligibility and platoon flags for 2027's drafts, also after 2027's first games are in, each player with his club of the day. **Next winter** move `FGP_YEAR` and the `-2027` file names on together (`proj`, `adp`, `fgproj`, `auction`).
  - **A file that loads without what was asked for isn't asked for again** (`ensureScript`): a page wanting 2026's `fantasy.js` while the file held 2025 had fetched it 29 times in seven seconds.
  - **`tools/build_xngap.cjs`** makes the season table's xnERA for the season being built, every morning; it had been made by hand.
  - **To rehearse a morning**: a scratch clone whose origin is another scratch clone, `REHEARSE_DAY=2026-03-28 python tools/cloud_daily.py --end 2026-03-28 --steps auto` (Python 3.14 with `versions.json`'s packages, the models in `../model-workspace`). MLB's season lines come back as of today, so the league ERA is wild unless `mlb_people` reads `byDateRange`.
  - **A player's club in data.js** is his current MLB club in season (his last one when MLB lists a minor-league club or none for him), and after the season's last day the club whose 40-man roster he was on that day, else the one he last played for; `hist/moves.js` puts the winter's moves on top. Rebuilt in November, 319 players had read FA, and their saves were missing from Bullpens; 104 more were already on their new clubs.
  - Two small ones on the player's page: a pitcher's header has his career nERA (a dash until now; by batters faced, the season table's own), and Bio and the box beside it stay side by side on a 1280-wide window (they had wrapped for want of 18px).
  - And two in the draft room: before a snake draft starts a phone shows the whole countdown ("You pick 5th of 10 · starts in" over the clock; the longer line had pushed it out of its box), with one Start now on a computer. The board says FA for an unsigned free agent.

* **What's open stays open while a page is still loading (22 Dec 2026, found checking item 1 of the review)**: each late file redraws the page, and the redraw took down whatever was open: the year list on a player's page closed itself a tenth of a second after a tap, a bar's note vanished.
  - `drawSoon` waits while a list is open (`midPick`; the extras also wait while he types in Filters) and draws once when it closes. The lookups on a player's page (bio, awards, postseason, opponents) go through it too, so each page redraws a few times less. **A download that finishes calls `drawSoon()`, never `render()`.**
  - A bar's note (`statPop`) comes back after a redraw by itself, and a second tap on the same bar closes it.
  - `tools/check_site.cjs` opens the year list through a redraw and stops a publish if it closes.

* **The tabs are at the top of the player page, and the old card popup is gone (Sean, 22 Dec 2026: "both 13, 14, and heat map A", after the mockups)**:
  - `playerTabs` returns the row and the open tab: the first three (Bio, Projections, Stats since the 24th, below), then the headline number, what's behind it, Splits, Year over year, Similar, Fantasy, for hitters and pitchers alike. A page opens on Stats from anywhere (a list, the search, a Similar name). Switching tabs keeps the scroll. A phone's row fades only on a side that has more tabs (`--fl`, `--fr`).
  - An open tab, the boxes and the popup all keep the page's margins (6% of the window on a computer, 96px at most; 12px on a phone, where tabs had sat 28 to 40 in and the popup's Overview 24), so nothing shifts between tabs and every phone table has ~34px more. The pitchers' Year over year tables show whole on a computer. Every heading in the tabs is one size (three had stayed at 12px), and a note that drops under its heading starts at the left.
  - Names only ever open his page or the page as a popup (`openPlayer`). The card window of before 21 October went with its code: `state.expanded`, `playerHead`, `renderPlate`, `.modal.pcard` (24 KB of `app.js`, 18 KB of `styles.css`).

* **Each bar once (Sean, 22 Dec 2026, item 14)**: Expected ISO and Expected BABIP, which drew seven bars again, are one section, Expected, in `PCT_COLS_H`: xISO and xBABIP, each opening the bars behind it, with xBB% and xK% since the 24th (below).

* **Navy and white, saved as Cowboys since 23 December (below; Sean, 22 Dec 2026, a photo of the Cowboys' navy jersey: "I LOVE that aesthetic ... as close to that uniform as possible")**: scheme `cowboys` in `themes.js` (`navywhite` that day), drawn by the uniforms' part of `@layer now` at the end of `styles.css`. The jersey's navy `#1f2a44` on every table head, and on the bars of a dark page (white in the light since that evening, below), pure white everywhere else (no cream page or gray; the rows banded in light blue since that evening, below), silver hairlines, two stripes under each title, a computer's header ending navy, white, navy.
  - **What's picked**: on navy it's white with navy type, on white it's navy with white type. `--nwi` and `--nwp` are its ink and paper; they swap on the dark page. A new picked state needs one or the other, or it can't be told apart (half the panels couldn't at first).
  - **He picked heat map A**: red and blue stay. So do the draft room's position colors, the yellow bid row, your green row and the green Draft button. A build-up's last number is navy and its park-neutral one silver.
  - The navies, creams and light blues typed into the stylesheet read `var(--nv | --pp | --hl, the old color)`, so the other schemes look as they did (checked with `css_same.cjs`: no difference on any page but the player's).
  - Every device moved to it once (`draft2027.navywhite1`); Carolina navy is still a scheme.

* **The Leaderboard's heat map is on the sorted column alone (Sean, 22 Dec 2026: "make it so the heat maps on the leaders page tables only show up on the sorted column")**: the light tint of that morning is off with its switch, and a saved full heat map was turned off once on every device (`state.lb.heatSorted`). Table format has one switch, Heat map on every column. `softHeat` stays for Lineups and Rotations. `tools/check_site.cjs` counts the colored columns.
  - The columns are measured again when the web font lands, and a name that fits one line for a few pixels more gets them ("xwOBA neutral" had wrapped on a phone).

* **The end of every page clears the bottom bar (Sean, 22 Dec 2026, a photo of Caminero's Overview: "some of the percentile bars are covered by the bottom tab thing")**: the room for the bar had been the tabs' section's bottom padding, and that section stopped being last when the tabs moved up, so in the popup xBABIP and the Similar line sat under the bar. The room is the page's own now (`#xboard::after`: 28px over the bar on a phone, 40 on a computer), whichever tab is open.
  - **`tools/check_site.cjs` scrolls everything to its end** (`END`, after every step and on every popup, tab and Mock draft page): the last line has to clear the bar, or the 34px home strip where there's no bar; a table's window has to show more than a couple of rows; a full-screen page's × has to be there still. It failed on the version he photographed. Its phone is his now: the home-screen app has 393 x 793 (iOS draws its own status bar, so nothing is ever behind the clock) with the home strip set through Chrome's safe-area override.
  - **What it found besides**: the Mock draft's setup page let its × scroll away, and Trends' table was two rows tall on his phone (the page scrolls now, `body.mkflow`, and the table keeps eleven).
  - The build-up's xHR/FB note still listed barrels, out of the formula since 14 November; it and xBABIP's no longer name tabs that are sections now.
  - `tools/css_same.cjs` had been stuck on the Mock draft's History page and never compared Trends, setup or the draft room, without saying so. It leaves each by its × now and prints MISSED for a button it can't find; the draft room was compared again across the day's theme build, no difference.

* **Banded rows are back, in light blue (Sean, 22 Dec 2026: "still make the tables have banded rows with the prior banding technique of like the light blue ish color")**: the navy and white theme had made every row pure white. `--rowband` is `#e8eff9` there (`#2c3853` on a dark page); the old `#eceff4` read as light blue on the cream page and as gray on pure white. Every table has them, the draft room too, and an opened draft and Trends for the first time.
  - **Table format ▸ Banded rows** works again and for every table (`body[data-band="off"]` takes `--rowband` to the surface): since the bands got a color of their own on 10 December it had done nothing. Bands were turned on once on every device (`state.lb.bandBack`), since a switch left off then meant nothing.

* **White headers with the helmet's stripes (Sean, 22 Dec 2026: "The cowboys uniform had a white helmet, can we incorporate that ... with like maybe white headers", then, of three mockups, "B and then also do C so make the top and bottom white and also make the headers white")**: in the light the headers are white with navy type: the top bar, a phone's bottom bar, the player's banner, menu bars, box heads, tabs, page numbers. A navy, white, navy stripe runs under the top bar, over the bottom one and under the banner. **Table heads stay navy**, the draft room's too, with the sorted column's in white (tried white for an hour; Sean: "the one change I would like is table headers, can those still be the navy"). What's picked is navy with white type; the year / Filters row and a table's totals rows stay navy. The star and other club marks stay off.
  - **Where**: "THE WHITE HELMET" at the end of `styles.css`, for every uniform in the light (and the UNC pair in the dark, on its own colors). `themes.js` sets `data-dk` whenever the page is drawn dark; Cowboys keeps navy headers there. A new box's title or bar: white, navy type, a `4px double` navy foot. A new table's head is navy by itself.
  - **His page**: the banner's edges carry that same 6px stripe: the top bar's foot, the banner's own, and in the draft room the line between the Summary and his fantasy boxes (Sean: "The thin grey lines can those be replaced with the double navy one"). The two lines over and under the year / MLB / Filters row are thin and silver: the stripe there was "too busy" (his word, the same evening). So are the dividers between numbers, in the Summary and the Playing time box. The last stripe is `.pgrule`, which pins under the banner. `pgRule` puts it after the banner's *last* band: the draft room has a second one (his 2027 boxes), and measuring the first had pulled the tabs and Bio up under them. Those boxes keep the page's margins on a computer (they had been centered in an old 1144px column).
  - `--phsep` is the phone's header and the status bar: white in the light, navy in the dark. `--header-h` follows the bar's border too (the observer watches its `border-box`).
  - **Appearance ▸ Header** (Pinstripes, Seams, Argyle …): navy lines on the white bar (`HDR`'s `art`), and they show on a phone again, top and bottom, in every scheme; the phone's own header color had covered them.
  - `tools/check_site.cjs` opens a player in the draft room too, and checks on every player's page that his tabs start under the banner and that the popup meets the top bar.

* **UNC Main is the default theme, UNC Alternate and Cowboys a tap away (Sean, 23 Dec 2026, photos of Carolina's and the Jets' uniforms: "do two versions "UNC Main" and "UNC Alternate" with unc main being this exact uniform and unc alternate being that exact uniform but with the like no real outline thing ... And save the current color scheme as "Cowboys"", then "make the unc main one live")**: Settings ▸ Appearance ▸ Color scheme shows the three as small pieces of the site. The colors are measured from his photo; no logos or marks.
  - **UNC Main**: white headers (the helmet), the jersey's blue `#6ab6dc` on table heads and totals, and since the 24th on every button (below; it had been whatever's picked), white type on it outlined in black like the numbers (`-webkit-text-stroke` with `paint-order: stroke fill`; new white type on the blue needs it, it's 2.2 to 1 without), one thin navy line round boxes, buttons and tables alike, rows banded `#e9f5fb`. **The type is UNC's navy `#13294b`** ("make the black text navy too"); the stripe and the white letters' edges stay black. The bottom bars' other tabs were navy too until the 23rd's light blue letters (below). The date pill in a phone's top bar is the blue with a navy border ("make the final thru sep 27 fill color be the light blue with navy text and borders"), its letters white edged in navy since the 24th (below).
  - **The helmet's argyle is wherever Cowboys has a double line** ("make every occurrence of the double lines the the like checkered line thing instead"): under the top bar, over a phone's bottom bar, under the banner and in the draft room's player window (`--hstripe`), a smaller one across the Bio, Playing time and Workload boxes (`--tstripe`); titles have a thin gray line (below). Each is one repeat of the pattern as an SVG, tiled as a background; the height beside it (`--hstripeh`, `--tstripeh`) has to be the tile's.
  - **UNC Alternate** is UNC Main with its two blues traded since the 24th (below). Before that it was blue and white with no outlines, its type Carolina blue.
  - **How it's built**: a scheme with `uni` in `themes.js` sets `data-uni` on `<html>`. The rules written for navy and white hang on that and read variables each uniform fills in, listed over them in `styles.css` (`--uj` the jersey, `--uid` type, `--uo` outlines, `--ust` the stripe's lines …); what only the UNC pair has is the file's last block. Type typed in black elsewhere reads `--tk`, the heat map's dark numbers `--hk`. Another uniform is a scheme entry, a row of those variables and whatever it has of its own. Cowboys came out exactly as the day before (`css_same.cjs`: nothing but the picker).
  - **Dark page**: the UNC pair's headers and bars are dark with white type (`--hpap`, `--hink`); Cowboys keeps its navy ones.
  - Every device moved to it once (`draft2027.uncmain1`; a saved `navywhite` reads as `cowboys`). To change the default again: `DEFAULTS` in `themes.js`, `defaults.js` and a new flag.

* **Every table's top line is like its sides (Sean, 23 Dec 2026: "Some of the tables have either a grey upper border or no upper border, give them a navy border like the side and bottom borders")**:
  - **None**: the season table (every view, minors and playoffs) and the 2027 projections; the Regular Season | Playoffs strip had sat on their top edge until the 22nd. Their first row of head cells draws one now, in every scheme.
  - **Gray**: the line under a group's name (`tr.over`: "The piece", "Closer · 2027"), silver for Cowboys' navy heads. On UNC Main it is the table's own line, and in no scheme does it cross the white gaps between a table's blocks.
  - **`--xl`, a table's line, is navy in UNC Main**: it had been the outline's black, which he read as navy. That is every table on the site, the frame round the sorted column's name and the saved drafts' frames. Boxes, buttons, bars and the draft room's panels followed that evening (`--uo`, `--nvl`, below).
  - Checked on the painted pixels, all four sides of every table at both sizes. `tools/css_same.cjs` takes `SCHEME=cowboys`: a scheme set without themes.js's one-time flags is cleared on load, and the comparison had quietly run on UNC Main.

* **Thin gray lines under titles and in the player's header, the checkered stripe inside the boxes (Sean, 23 Dec 2026: "make these lines the grey color they used to be", "same with the lines below like winter moves and below the percentile bar page headers", "what they were before the double line change", "but the ones inside of boxes keep those as the checkered lines")**: UNC Main. A title that stands open (Year over year's own line, Fantasy's two headings, the Mock draft's page) has 1px of the header's gray under it (`--hh`); so does a new one. A box's head has the stripe, where the sides close it (`--tstripe`): Bio, Playing time and Workload, and since that afternoon home's tables.
  - A title's stripe was open at both ends, which he disliked. That morning he saw it square, pointed and edge to edge, off altogether ("baseball reference style"), light blue, a single and a double navy line, and settled here. **Don't restyle these lines again unasked.** Cowboys keeps its double lines.
  - **The player's header** (the jersey's own black lines since the 24th, last entry): gray over and under the year / MLB / Filters row and between groups of numbers (tried off, then light blue, then back), navy dividers inside the blue year / MLB / Raw / Filters bar. The groups of percentile bars, the Stats panel's and Appearance's keep the thin gray line they always had.

* **Home: every table is a box of its own (Sean, 23 Dec 2026: "Can you come up with some better ideas ... to present these tables and headers on the home page", of three mockups A, "for the navy text in the white box the big headers, can those be light blue with dark blue border", then "yeah do the split too")**: like Bio and Playing time: its name, a note and "All →" on the box's white head, the checkered stripe closed by the sides, one row of column names, the players. Hitters and pitchers shared a box for an afternoon. Hitting / Pitching leaders, Trending hitters / pitchers, Best hitting / pitching seasons; in season Top games / Top starts come first.
  - **"All →" opens the box's own list**: this season, every club and split, the box's window and minimum (`goLB`; the season, club or minimum of the last visit had stuck, and three of the pitchers' lists had no link). A game day's still lists everyone who played. In a list of player-seasons and on 2020's own page a minimum counts 2020 by its 60 games (`shortYear`, `effMin`): 300 PA is 111 there. The 2020 hitters' page had been empty.
  - **Markup** (`renderHome` in `app.js`): `pair()` → `section()` → `table()`: `.hpair` (`wide` for two broad tables) > `section.hc` > `.hcb` (h2, span, `.hcl`) + `.hcx` > `.hct` > `table.htab`. A hitter table and its pitcher table share their widths, so the columns line up. The styles are the "HOME" block near the end of `styles.css`, all through the `--h…` variables on `#hub.home`; in a theme with colored bands the head is the band, in the customizer's it is the paper with his own picks.
  - **Widths**: a narrow pair sits side by side from 800px, a wide one from 1130, where both keep their names whole: hitters left, pitchers right (three across from 1200px until the 24th, when there were three pairs of them). On a phone a pair is 14px apart and two sections 24, with the player page's 12px at the sides.

* **Light blue letters with a navy edge, tabs too; plain navy since the 24th, below (Sean, 23 Dec 2026: "make on both mobile and desktop the tab selector area have light blue inside with navy border", "and make all of the header or bolder navy text now be light blue with a navy outline/border")**: UNC Main. Every title, box name, tab and white button wears the lettering home's section names have: the jersey's blue, `-webkit-text-stroke: .1em #13294b` with `paint-order: stroke fill`. The open tab was a light blue box in a navy border with white letters until the 24th, when the buttons flipped (below). In the bottom bars (a phone's, the draft room's) it is plain navy instead, icon and name, no box ("go back to the highlighted one just being colored in navy and not like the box thing", the same day; white on a dark page). The bottom bars' names left the lettering that night (below).
  - **Tabs**: the computer's page links, the phone's bottom bar and the draft room's (icons and names alike, in the title face), the player page's and Settings'. The bars are the size they were. They stay white, his helmet; the whole bar filled light blue was the other reading of his ask, shown to him in a picture.
  - **Still navy**: numbers, player names in a list, running text and small bold type (the count over the Leaderboard, Bio's keys, a menu bar's names).
  - **In Barlow Semi Condensed, bigger, since that evening** (below).
  - **Where**: "THE LETTERING" at the end of `styles.css`, titles only since the 24th. A new title is an `h2`, an `h3` or `.rollname` and gets it by itself.

* **The type (Sean, 23 Dec 2026: "are there any font change recommendations that would improve the experience of the app/site", then "ok i actually like those changes yeah do them")**: the pair stays, Barlow Condensed for titles, tabs and buttons and Source Sans 3 for everything read (UNC Main's lettering has a third since that evening, below); four changes in how it's used.
  - **Column names are 12px on every table**, home's size. They had kept the 10.5px of their all-capitals days (the capitals went on the 22nd), smaller than the 12 or 13px numbers under them.
  - **Every title is in the title face**: Bio, Playing time and Workload (20px), the groups of percentile bars (19), Settings' (28), and every `.btn`. An edge fills Source Sans in.
  - **Nothing is under 11px** but the percentile bubbles' digits, which are Savant's: position, PLAT and NEW tags, Queue, the header's stat names, the pick strip. The glossary's paragraphs are 14px, the other help text 13.5.
  - **The files are the site's own** (`fonts/`, 205 KB, about 100 of it on a page): the two UNC Main's first screen needs (Source Sans 3, Barlow Semi Condensed 700) are preloaded in `index.html`, `sw.js` never trims them, and Google's address stands behind each in `styles.css`. They had come from Google on every visit, and an app opened with no signal drew its tab names over each other. A new face, weight or alphabet is a file there and an `@font-face` line; player names have needed only the basic Latin letters. `tools/check_site.cjs` fails on a font asked of Google and on a tab's name wider than its tab.
  - The rules are "THE TYPE" at the end of `styles.css`. **Tried and left out**: Saira Condensed, Oswald, Big Shoulders, Barlow Semi Condensed for every title (he picked it for the lettering later that day), and Graduate's college block letters on the titles (the edge closes the zeros: 2027 reads 2827). He has been through Verdana, Archivo and Manrope and come back each time, so don't offer a new typeface unasked.

* **The player page: open tables, and the percentile bars on their own tab (Sean, 23 Dec 2026: "lets get rid of the boxes outlining the table stuff. Lets now just separate the standard overview stats on a different tab than the underlying metrics percentile bar stuff")**: the tables had stood in boxes like home's for that afternoon ("is there any way we can do something similar with the tables on the player pages?"); **don't box them again unasked**. Bio, Playing time and Workload stay boxes, and home's tables.
  - **Tabs**: the bars had a tab of their own for a day; they're back under the season table since the 24th (below).
  - **A table** stands under its own name with the thin gray line, in its own navy lines, as wide as its column: a `.tbx` (head first: `.sbhead` or `.rollhd` with `.sbtitle` or `.rollname`; then `.sbviews`, `.brscroll` or `.sbscroll`, `.note`). `.tbset` is a column of them; `.tbpair` puts them two abreast from 1180px, where the narrow ones had stood down the left of a half-empty page; `.tbwide` takes the whole row. Its frame is a pixel outside its scroller, so a tab's tables are 2px narrower than the tab, or the outer lines are cut off. `tools/check_site.cjs` fails on a table outside a `.tbx` and on anything sticking out of one.
  - **One bar** over a hitter's season table, on a phone and a computer ("make that only take up one row instead of two on mobile", then "Yes one bar on the computer too"): Standard, Playoffs, Batted Ball Quality …, sliding on a phone. The playoffs have only the standard table, so they're one more choice in it. Not a drop-down: he had that one taken out on 25 October.
  - **While a file loads** his header, tabs and the Filters window stay up, with "Loading …" where the tab's content goes: the game-by-game file after the first filter of a visit (`wait` in `playerView`), a season's after picking another year or opening someone from a past season (`waiting` in `renderExplore`, the header drawn from what the search index knows). Both had dropped to the header of October; its code is gone.
  - **Bio**: his whole name is 20px in the lettering. A folded section (xHR/FB, xBABIP, Workload …) stays open when a late file redraws the page (`FOLDS`). A build-up's marked numbers are named under the table on a computer as on a phone. The little × beside the Filters window's Last box was white on white.

* **The Leaderboard lined up again, no iPhone bounce, and five smaller asks (Sean, 23 Dec 2026)**:
  - **Column names out of line with their numbers** ("This table is misaligned", the Leaderboard on his phone): from storing the fonts with the site that morning. The first draw measured the names' widths before any name was in, in the stand-in typeface, and the rows in the real one. A font landing afterwards used to put it right; with the fonts already in, nothing did. `renderColheadIn` calls `setStatCols` last now.
  - **No bounce** ("on all tables and everything on the site get rid of the ios bouncy aspect when you scroll"): "NO BOUNCE" at the end of `styles.css`. Only `overscroll-behavior: none` stops the spring (`contain` keeps it). Sideways it's on everything; up and down it's on what scrolls that way itself. A table that only goes sideways stays `none auto`, or a swipe that starts on it can't scroll the page. A new scroller that goes up and down goes in that list. No test here can feel an iPhone: only he can say whether one still springs.
  - **The page numbers under the Leaderboard** sit on a light blue strip, like the table's head (UNC Main and Alternate, phone and computer): white boxes, the open page in the blue. (Light blue boxes and a white one on the 24th and 25th.)
  - **A filter's tag in the player's header** ("Jun 1 – Sep 27 ×") was light blue with outlined white letters; white since the 26th (last entry).
  - **Percentile bars**: a drop-down's bars (xISO's, xBABIP's, a pitcher's Z-O's) stand 20px in from the bar they belong to (26 on a computer), name and number in italics (`IN` in `pctSvg`). Mix xBABIP is back under Mix xwOBA in Batted-Ball Distribution.
  - **Mock draft**: "worth to you" is gone from the list, the lot box, the player's window and the Fantasy tab.
  - **Typing in Filters and the panels** (found on the way): a date typed on a computer was taken at the year's first digit ("0002") and the rest dropped; a number half typed when the day file landed was cut short (150 became "last 1 PA", easy on a phone, since picking Last N PA is what asks for the file); Escape on one ended in a script error and kept it. What's typed counts when the box is left or on Enter, a date picked on a calendar at once (on a phone when the box is left). `dateBox` and `numBox` are the way in for a new box; `leaveBox` runs before a draw moves or removes one, `drawLeft` draws after the click that left it.
  - **The leaders' bold italic under a date range** matched the season's bests: `brLeaders` had been worked out before the day rows were in and kept (Elly's .422 marked, being Yordan's season number, with Devers's .446 above it). A list filed by view is a `viewMap()` now, emptied with the values.
  - `tools/check_site.cjs` fails on a column name out of line with its numbers (every font loaded first, or the fault hides) and on anything that would bounce or hold a swipe, and on a leader's mark that isn't the column's best. Each failed on the version before.

* **No shadows, and one thin line round everything (Sean, 23 Dec 2026: "the white in between the different sections of the table is a different shade than the background ... if that is because of the shadow then I say let's do away with the shadows everywhere", "all the tables everywhere with bold outlines make those thin ... just one outline width everywhere")**:
  - **It was the shadow**: the page beside a season table measured 248 of 255, the gaps inside it 255. Nothing on the site has one now: table, box, button, menu or window. A table's frame is still a `0 0 0 1px` ring. The one dark halo left is behind the white numbers of the percentile pills (`.uchip`), which can't be read without it.
  - **1px, and navy on UNC Main** for boxes, buttons, bars and the draft room as for the tables (`--uo`, `--nvl`, `--outline`; they had stayed near-black). Two lines side by side read as a thick one, so they share: the sorted column's name is framed by the table's own lines, a table that fills a panel by the panel's, a drop-down list hangs on its button's line (`ddPlace`). Not outlines: a percentile bubble's white ring, the checkered stripe, Cowboys' double lines.
  - **What floats over the page needs that line** in the looks without outlines (the Jets ones), where the shadow had been its only edge: a new menu or window goes in the list at the end of `styles.css`.
  - **The draft room's pop-ups** are in the middle of the screen: they had sat 10px right of it, the gray behind them 10px short of both sides, from the panels' own margins.
  - `tools/check_site.cjs` fails on a shadow and on an outline over 1px, on every page and in every window it opens. Two boxes' lines touching it can't see; a zoomed picture can.

* **The lettering in a wider font, and no letter cut off (Sean, 23 Dec 2026: "is there a way to make the lightl blue with navy outline text over white more legible? Like maybe another font, some further size increases", then "do b" of four; with a photo of "James Wood", his J shaved off at the left: "also fix this")**:
  - **Barlow Semi Condensed 700** (`--lett`), bigger, .05em between the letters, the .1em navy edge as it was; UNC Main, and Alternate since the 24th. Titles, box names, tabs, white buttons, the page links, and the white letters on a blue fill. The rest of the title face (the draft room's names, the header's numbers) stays Barlow Condensed. Every size is in "THE LETTERING" in `styles.css`, a phone's then a computer's: tabs 16 / 18, box names 24 / 25, a player's name 21.5 / 29.5.
  - **Why it was hard to read**: 99 edges in 100 ran into the next letter's, and the holes in an a, an e or an o filled in. He saw A (the same font, bigger, spaced), B (this), C (A with tabs, links and buttons flipped to navy letters with a light blue edge) and D (everything flipped). By a score of how different letters look after an eye's blur, small type gained about 25% in B, 35% in A and doubled in C and D.
  - **No letter is cut off by its box**: the edge is painted outside the letter. "ROOM FOR A LETTER'S EDGE" gives those boxes a few pixels, taken back by a margin, in every theme: a player's name (the left of a J, and the feet of a g, q or j, cut off as well), the titles in his tabs, a saved draft's title, the draft room's pick strip.
  - **On one line at the bigger size**: a computer's tabs sit closer together (a pitcher's eleven fit from 1230px since the 24th), and the xwOBA, wOBA, xISO and xK% build-ups' subtitles are shorter. One season / Multiple seasons and Done / Cancel / Reset stand apart; side by side they had drawn a double line.
  - `tools/check_site.cjs` fails on a letter cut off by its box (each place is tried with a J and a g), on a second row of tabs on a computer and on anything under a panel's ×, and it opens the Leaderboard's panels.

* **The bottom tabs: small plain names again (Sean, 23 Dec 2026: "I just want it to be a bit less wide and not straddle the edge of the screen", "go back for the tab font size to the smaller one", "make it just be light blue text and the selected one be navy", then "the left side look" of six)**: in the bigger lettering the five names had run from 8px off one edge to 7px off the other. They are 11.5px Source Sans 3 on one line, where they were on the 22nd (25 to 374 of 393px), light blue with no edge; the open one's icon and name are navy, white on a dark page; the icons keep the navy edge. The draft room's bar is the same, on a computer too. UNC Main only.
  - The names are UNC's own Carolina blue `#4b9cd3` (3.0 to 1 on white), a step deeper than the jersey's `#6ab6dc` (2.2), which nearly disappears at that size; the jersey's on a dark page.
  - He thought "Mock draft" and "Depth charts" had been on two lines before. They hadn't, in any version of the 22nd or 23rd; two lines were built and shown him, and he picked the small ones.
  - **No capitals**: he asked that night whether the whole site in capitals would read better, then said "let's not do that". At the same size capitals are easier to tell apart (7% in the lettering, 23% in small plain type) but a word gets a sixth wider: 22 of the phone's 267 Leaderboard names would be cut off instead of 3. Don't offer it again.

* **The player page: Bio, Projections, Stats; a long career's table fits one screen (Sean, 24 Dec 2026)**:
  - **Tabs** ("go back to having the percentile stuff on the same tab as the standard hitting and pitching stats ... make the bio and playing time be on their own tab, and then also the projections", "so we have overview, projections, and stats tabs now", then "move the playing time table out of the overview tab and put it first thing up top in the stats tab, and make the overview tab just be a bio tab"): **Bio** (`"bio"`), **Projections** (`"proj"`), **Stats** (`"none"`: Playing time or a pitcher's Workload across the page, the season table, the bars, the Similar line), then the rest. A page opens on Stats. While the season's lineups load, Playing time's box holds its place (`.plwait`), or the table under it would drop.
  - **The season table** ("either big enough to fit their career or it is a fixed size so that it fits on the screen in one window and you scroll internally"): whole when its title, rows and totals fit between the pinned header and the bottom bar (ten rows or so on his phone, sixteen seasons on a computer; the box over it isn't counted), else a window that does (`sbFit` in `app.js`, `.sbwin`), always ending on half a row so it's plain there's more. Column names and totals stay put. It opens on his latest seasons, or with the season picked in the middle, and a redraw leaves it where he has it.
  - **Swiping it** (`sbEdge`, `.sbend`): no spring while it moves, and only at rest at an end does it pass a swipe on to the page. `overscroll-behavior: none` alone would have held the page still under a finger on the table.
  - **Expected bars**: xBB% and xK% with xISO and xBABIP ("in the expected column can we add xBB% and xK% as well"), no longer under BB% and K%, since each bar is drawn once. Contact is back in the left column and Swing Decisions tops the right one, 13 rows and 14.
  - **Redraws** (found on the way): the small files nothing waits on wait for the rest of their bunch, 2.5 seconds at most (`drawSoon`). On a slow phone each had redrawn the page as it landed, and the second that took made the next one land alone too: up to 17 redraws on a long career, now 4, or 6 on a slow connection.
  - `tools/check_site.cjs`: what the first three tabs hold, and "a long career's table" (fits the screen, opens on the latest season, keeps his place, hands a swipe on at its ends).

* **Movers is gone, home is leaders and trends, By pitch joins the Splits bar (Sean, 24 Dec 2026)**:
  - **Movers** ("get rid of the movers table and everything code wise with it too ... just delete every existence piece of it"): the page, its window, home's two boxes, the links, the stored rows, the styles, the check's step. #movers, #flaws, #pitches and #trending land on the Leaderboard. What other pages use stayed: a pitcher's arsenal alerts (`hist/alerts.js`, his Workload section), `foldNote`. Four classes were renamed with it: `listpage`, `listt`, `foldnote`, `foldmore` (Bullpens, Lineups, Rotations). `hist/home.js` is 1 KB; it had been 39.
  - **Home**: New clubs and Still free agents too ("in all honesty, we can get rid of the new clubs and still free agents tables too"). `hist/moves.js` stays: the Mock draft, Depth charts, Bullpens and his page read a player's new club from it.
  - **The Leaders bar** ("it can be a normal bar now"): Position · Stats · Splits · Dates · Table format, no page's name first. A phone's is as wide as the table, and it starts on the table's outer line on every list page. Depth charts' three pages keep their list first.
  - **Splits** ("make by pitch be a selector next to standard fantasy raw"): Standard · Fantasy · Raw · By pitch, the last a hitter's vs Pitch type table (`byPitch`). Pitchers and the minors have no pitch-type sums, so no such choice.
  - **ISO** ("in the group with babip and hr to fb and put it after hr to fb"): HR/FB · ISO · BABIP in the season table; the projections, the playoffs and the Splits tab, which have no HR/FB, read ISO · BABIP, then AVG on.
  - **Mix xwOBA** ("make mix wOBA be mix xwoba"; Mix xISO since the 26th, below): a hitter's, everywhere it shows. A pitcher's Raw side keeps **Mix wOBA** (his actual mix), because Mix xwOBA is already the name of his Stuff side's (the mix his stuff should get).
  - A pitcher's Workload title said "last 60 PA" for his last 60 innings.

* **UNC Main's titles are plain navy (Sean, 24 Dec 2026: "Ok actually just do navy with no blue outline and put that on the site")**: every title, box name and player's name, and the names over the percentile bars (tabs, buttons and page links for an hour, then light blue boxes, below). The face and the sizes are the 23rd's.
  - `--lf` is their color (light blue on a dark page). No extra space between the letters, buttons and tabs too ("Do no extra spacing", `--ls`).
  - **Not changed**: the white letters with a dark edge on a blue fill (column names; the year / MLB / Filters bar too, until it went white), the bottom bars' small light blue names. (His header joined them that evening, last entry.)
  - He got here in one day, by picture and by changing his mind: white with a navy edge, a thicker navy edge on the light blue, navy with a light blue outline, then this. Don't offer the others again.
  - Letters with an edge need `paint-order: stroke fill` on the same rule, or the edge covers the letter.

* **Every button and filter bar is light blue (Sean, 24 Dec 2026; where there's something to pick, the picked one alone is light blue and the others white since the 26th, below: "make all the buttons and filter selector bars by default be light blue white text navy outline by default and then the selected one be white with just navy text", "keep the bottom tab selector and bottom tab in general untouched on mobile")**: UNC Main, phone and computer. A button, tab, drop-down, × or bar is the jersey's blue in a thin navy line, its letters white with a navy edge. For two days what was picked or open was the white one.
  - **Everything you press** started out light blue, the draft room's Draft and Nominate too (they were green: my pick, never his). Which of them are white now is in the 26th's entry.
  - **Not**: the bottom bars, links in the text, check boxes, boxes you type in, an open list's choices, Appearance's cards and swatches. Table heads keep their look.
  - **Home's three draft-prep buttons and the date pill** too, later that day ("Make these buttons light blue too with white text with navy outline", "make the final thru sept 27 text be white with navy outline"): in the buttons' lettering (names only, 44px tall, since 26 Dec: "no need for the explanations in those buttons"); the pill's calendar is navy like the drawn arrows. No navy type is left on the blue anywhere.
  - **Where**: "BUTTONS, TABS AND BARS" near the end of `styles.css`: one list of everything you press, one of the choices (white), one of what's picked. **A new kind of button goes in the first; one that is a choice goes in all three.** `--bt` the letters, `--be` their edge and the drawn arrows, `--bh` the shade under a pointer. A × is 27px in its box, or the edge fills it in.
  - What's picked colors the letters inside a button too: the picked nERA tab had shown its "n" white in a little blue box for a day. `tools/check_site.cjs` fails on a button in two colors.

* **UNC Alternate is UNC Main with its two blues traded (Sean, 24 Dec 2026, a photo of Carolina's navy jersey: "make it identical to the main unc color scheme but essentially just swap the role of the navy and light blue. And also keep the checker board line stuff identical", "make anything with navy fill have light blue text with white outline like in the attached uniform")**: navy `#13294b` on table heads, totals, buttons and bars, their letters light blue edged in white; light blue lines, titles and type on white; a choice that isn't picked is white with blue letters; the checkered stripes are Main's own. Settings ▸ Appearance.
  - **Every rule UNC Main had is the pair's now** (`:root[data-uni="unc"]`), and a theme's colors are its row of variables: `--jt` / `--je` the letters on a fill and their edge, `--bt` / `--be` / `--ba` a button's and its arrow, `--lf` titles, `--pn` / `--pi` / `--pe` / `--po` the bottom bars'. So a change to Main reaches Alternate by itself, unless it types a color into a rule: read a variable. What a swap can't say is under "ALTERNATE's own few" (thin lines on a dark page, Bullpens' Open, and navy type on Lineups' tinted cells, where blue can't be read).
  - **Three light blues**: `#6ab6dc` the lines, UNC's own `#4b9cd3` the letters on navy and the titles (next to a white edge the paler one nearly disappears), `#2580b4` the type on white.
  - Fixed on the way, in both: on a dark page the draft room's and the Fantasy boxes' titles were light blue on white.
  - `SCHEME=unc-alt node tools/check_site.cjs` (or `cowboys`) runs the page check in that scheme; all 40 steps pass in Alternate.

* **A player's header is the light blue jersey (Sean, 24 Dec 2026, on his photo of it: "can we make the player page header be identical to the light blue unc jersey with the light blue fill and the other colors matching the jersey for the other aspects?", "like this area specifically", then of the first drawings "make all of the text like that not just a select portion of it")**: UNC Main, his page, the popup and the draft room's window alike. Between its checkered stripes everything stands on the jersey's blue, and every letter and number is white in the jersey's black edge: name, position line, small labels, Summary, pills, IL badge, filter tags, ×, "Loading game-by-game data…", the draft room's fantasy boxes (the tags, the × and those boxes are white since the 26th, below). Lines and boxes' edges are black. Only a pill keeps a color of its own (its percentile's), and his photo stands on a white circle. The checkered stripes, the white top bar and the tabs are as they were.
  - **The year / MLB / Raw / Filters bar is white** (Sean, a picture of it blue, that evening: "can these be white fill with navy outline and then the proper text fill/outline too"): navy lines and plain navy letters, as on anything white here (Alternate: its light blue line and blue type). The open one is the other way round, the jersey's blue with outlined letters.
  - **UNC Alternate** is the same swap as everywhere: navy, light blue letters edged in white, white lines (pills and the IL badge stay white in black, or they close up). Cowboys keeps its white header.
  - **Where**: "THE PLAYER'S HEADER IS THE JERSEY", the last block of `styles.css`. It sets the header's own variables (`--be`, `--uo`, `--hh` … to `--je`) and one list of what's lettered: **a new piece of text up there goes in that list**. The letters are a step bigger than the plain type was (outlined small type closes up), in rows of the same height; PA and innings have a wider column on a phone, for 13041.
  - **Fixed on the way**, in every scheme on a phone: MLB sat a pixel over its neighbors, and "2026 AAA" broke over two lines into "Career" (`lsl` in `summaryBlock`).
  - A row of white pixels showed across the header where its two parts meet between two screen pixels (a computer at 150%): the Summary's blue starts a pixel higher, under the banner.
  - `tools/check_site.cjs` fails on text in that header without its outline (or with one on the white bar), a label on two lines, two numbers run together or pills that touch. `tools/css_same.cjs` takes `SKIP='#xboard > .pgbar, #xboard > .cardtop'`: it lists eight changes a page, so a restyled box hides whatever else moved.

* **nERA and xnERA rebuilt (Sean, 24 Dec 2026: "maximize the improvement to our nERA and xnERA models ... nERA essentialy SIERA but incoporating how the pitcher did vs league average on fly balls, gbs, popups, and line drives ... for xnERA ... the same thing but instead for what is expected based on their stuff and location", "literaly do whatever it takes", "utilize multiple agents as extremely harsh critics")**: the formulas are in section 4. Both are the league's ERA moved by his gaps from the league, one piece at a time; the old ones priced shares of his plate appearances.
  - **His idea, tested** (r against next season / two seasons on / the other half of the season, weights fitted on the other seasons): SIERA .369 / .310 / .321, the old nERA .374 / .317 / .314. SIERA's inputs with how he did on each kind of ball by results (wOBA over the league's) **.388 / .334 / .344**, though the results themselves add almost nothing, being mostly luck. By **how hard each kind was hit** .396 / .344 / .354, and with strikes per pitch and contact in the zone .399 / .347 / .365, which is what was built. xnERA the same way: expected strikeouts and walks alone .314 / .282 / .303, with ground balls and popups .355 / .312 / .334, with contact quality .378 / .320 / .342. SIERA's squares and products added little, a second slope for ground balls over the league's rate did. Whiffs, called strikes, chases, fouls, first pitches, barrels, homers per fly, his park, his opponents and ERA itself added nothing on top of nERA.
  - **Scores** (every pitcher-season 2015-26 with 100+ batters, r against ERA, runs and wOBA allowed, averaged; before → after): next season nERA .374 → **.398**, xnERA .355 → **.381** (ERA itself .218, FanGraphs' SIERA .367); two seasons on .317 → **.344** and .314 → .324; the other half of the same season .314 → **.361** and .320 → **.348**. The average miss of the same season's ERA (2020-26, 300+ batters): nERA .65 → **.63** runs, xnERA .73 → **.72**, SIERA .67. Checked again from the stored files alone by a script that shares nothing with the fit (next season's ERA and wOBA allowed, 3,631 pairs): nERA .383 → .404, better in 10 of 11 seasons, xnERA .373 → .402 in 11 of 11.
  - **Limits**: for a full season of batters the next-season gain isn't proven (300+ batters: +.008, 95% range −.004 to +.021); most of it is in relievers, part seasons and date ranges, where the old nERA was noise. xnERA's is proven for the other half of a season, not for two seasons on. By innings the average nERA is .1 under the league's ERA: men sent down after a few bad outings had ERAs of 6 and more that were mostly luck. From 250 to 620 batters the two averages agree, so no constant is owed.
  - **A season's first weeks**: every pitcher is pulled toward his role's average, and that average came from the few games played. On six replayed Aprils it had starters and relievers
    as groups .3 to .5 runs off on the first two mornings (starters opened .5 to 1.1 under relievers in five of the six) and .1 to .15 on the fifth. `prior_roles` puts last season's in, less of it each day up
    to 45,000 batters faced: .03 and .05 from the first morning (.03 to .1 in the minors, from .26 to .62). Full seasons don't change.
  - **An exit velocity counts only where a twentieth of the level's balls are tracked** (`NERA_SEEN`): Double-A 2024 has 47, all from the game at Rickwood Field on 18 June. Read as the league's, they had moved
    807 of its 841 pitchers by more than .2 (caught comparing the rebuilt file with the old one, before it went out).
  - **The pitch models remembered** (cured 29 Dec 2026, end of §8): they are trained on the other parity's seasons (even / odd), which hold the same pitcher the year before and after, so a pitcher whose nERA was a run better last season gets about a tenth of a run off this year's xnERA (stored against never-saw-him: sd .15 runs in 2026). xnERA's next-season score is flattered by it. The cure is folds by pitcher in `train_stuff.py` and a rescore of every season, which changes everyone's Stuff+: Sean's call, offered 25 Dec 2026.
  - **xBB%** (his questions): for runs, overall Strike% does all the work (the other two move xnERA's score by .002 at most). For forecasting walks all three count: r two seasons on / the other half .418 / .439 on Strike% alone, .436 / .456 with the first pitch, .437 / .451 with three-ball counts, .452 / .467 with both. So xBB% keeps the three, at weights that are what carries over. Walking fewer than the strike rates say is partly a skill (r .46 year to year): .44 of the gap is there the next season at 600+ batters, .34 at 100+.
  - **Intentional walks**: their four balls sat in his Strike%, so xnERA charged a pitcher for being told to put a man on. nERA and xnERA leave them out; the xBB% bar keeps them (it forecasts BB% better with them in). Double-A, High-A and Single-A have one stand-in row a walk. Triple-A's stored counts are MLB's official ones, its older day files not having what the build counts them from. Both build-ups print the page's own K%, BB% and Strike%, with what his intentional walks give back on a row of its own (**IBB**).
  - **A part of a season** (dates, last N, one hand, home or away, his starts) is pulled toward his own whole season, not the league (`neSea`). Pulled to the league, 38 of 2026's 59 pitchers with a nERA under 3.25 had every month read worse than the season. It also says more about what he did next (12,494 windows of 30 days, 2015-26): r .318, against .294 pulled to the league, .266 as they were, .124 for his ERA in the window.
  - **Stored numbers**: a finished season is never rebuilt, so after a weight changes run `tools/restate_nera.py` (it reads the counts in each file), then `build_career.py`'s `season_bb`, `build_similar.py`, `build_xngap.cjs`, `build_lg.cjs`, `build_home.cjs` and `build_topxw.cjs`. Spring's and October's nERA are read against their regular season's league. 2015-25's day files still count a plate appearance cut short by a runner's out as a batter faced (up to .03 of nERA in a full-season date range); 2026's were corrected.
  - **What the critics caught before it went live**: a span of seasons added up ran past any of the seasons in it; a minor-league season's header showed his big-league line; the Stuff side's xnERA in the header moved with a filter when nothing else there does; the Leaderboard's first tap on xnERA listed the worst first (`state.lb.xnBest` turns a saved sort over once); IP / start under one hand was all his starts' (blank now); 2015-2026 added up took 8.5 s on a slow phone (4.8 now, as before the change); the season table's stored xnERAs were from before the last formula change; the line under a filtered Game Logs gave the outings' own nERA beside a total that needn't lie between it and the season's (it says how the total is made now, under 60 innings).
  - **The checks before a publish**: `check_numbers.py` takes the league's ERA off nERA first, since it moves by tenths a night in early April and would have stopped every one of those mornings; it stops a league rate behind nERA that jumps or goes missing, a league ERA that jumps, and nERAs that all read alike; every overnight limit grows with the nights missed. On 258 replayed mornings (the first 16 of 2021-23, the first ten weeks of 2024-26) it stops none and catches any lost input. `check_site.cjs` works out every pitcher's nERA and xnERA and compares them with the stored ones. A rescore remakes `hist/xngap.js`.
  - **Found on the way**: on a past season a date range kept the whole year's games and starts (Eovaldi 2025 from Jul 1: 22 starts, 37 pitches a start and 5.9 IP / start under 57.2 innings; it's 9, 90 and 6.4), and so did home and away. Dates and roles count their own now; home and away take the official logs' (2024 on), blank before that. One hand's innings on the Splits tab could read 34.2.4000000000000057; the xnERA tab's All pitches row added up rounded pitch rows, a tenth or more off his bars for one pitcher in six (his whiffs, ground balls and popups are the page's own there now); the page check measured the Splits bar before a redraw had finished, once in a dozen runs, which would have held up a morning's publish. `/xyz/`, his October copy, stopped with a script error on today's data (`meta.pitcherWeights` names xBB%, a column that copy doesn't have); it opens again. The season table's In Split row was all dashes on 2015-23, in the minors and for one hand of 2024-25, which the official logs it reads don't cover; it takes the page's own numbers there. A hitter's runs and RBI in that row, and a pitcher's earned runs in the Fantasy tab's game log, ran to 14 decimals against one hand. (A test has to set the filter after the player's page is open: opening him clears it, and three scans had checked unfiltered pages.)

* **A suspended game counts once (25 Dec 2026, found by the nERA critics)**: MLB's schedule lists a suspended game on both of its days, and everything that read the schedule took it for two games.
  - **What was wrong** (2021-26): Double-A, High-A and Single-A counted every pitch of one twice, 9 to 34 games a level a season, and took a plate appearance that a runner's out cut short for a batter faced. A third
    of the hitters and a sixth of the pitchers had four or more too many, the worst 61. The lineups files had its starts and plate appearances twice (138 hitters off in 2021), the fantasy files its game-winning
    RBI. The majors' and Triple-A's own numbers come from Savant by the day and were right.
  - **Now**: `season.games()` is what reads the schedule: each game once, under its first day (where MLB's logs and Savant file every pitch of it), with the day it was finished, which `whats_new.py` goes by.
    `PA_EVENTS` in `build_milb.py` lists the plays that end a plate appearance. A game finished three or more days after it began (14 since 2021) has its first day read from Savant again (`season.late`): the
    copy kept from that night only has the first part.
  - **Checked**: four of the level-seasons rebuilt from the game feeds match MLB's own lines (4,268 pitchers and 3,298 hitters, nobody off by four; strikeouts, walks, hits and homers too), and so does every hitter's
    plate appearances in the lineups files, 2015 on. The 18 stored level-seasons were rebuilt the same day (`rescore`), and `--lines all` is the check on them.
  - **A standing check**: `check_numbers.py` sets everybody's plate appearances and batters faced against MLB's own line, the minors too: one in twenty with four or more too many is a fault, as one day of games
    counted twice makes it. Only too many counts, and only on the days those lines are sure to cover, so lines a week behind can't stop a morning. A finished season has to be within .2% of MLB's total.
  - **Minor leaguers' own lines come new every run** (`build_career.py`, everyone in this season's files; three minutes more). Until then only the majors' players were asked for again and the rest kept their
    first morning's line all season, on their cards and in that check: a critic's replay of 2026 had Double-A, High-A and Single-A stop updating in the second week of April, 382 of 404 mornings turned down. Now
    none of 555 is, at all four levels, nor with one line in twenty missing or MLB down for a morning. When MLB doesn't answer, the line at hand stands (an empty one used to be kept for good), or the site's own
    where GitHub has dropped the kept ones, and after fifty players in a row without an answer it stops asking: all 5,700 would have held a morning up for two hours.
  - **A bad season costs its own file, nothing else** (found rebuilding those 18: seven weren't built, and the run said "success"). `build_milb.py` and `build_history.py` end in an error when a season fails, and
    `vet()` in `cloud_daily.py` checks each season file as soon as it's built, before the index and the career files read it: with fewer games than the site's copy, a column lost (a grading step that fails
    costs the grades, never the build) or players counted twice, it goes back to the site's copy. The others go out, the run ends failed and GitHub writes to him. In a publish only the files going out can
    stop it. A critic replayed the first version of this check: one level that couldn't be built for a week in June would have held up the majors' numbers too, every morning, until someone stepped in.
  - The seven had wanted a table of Statcast's xwOBA made from the kept Triple-A files, which GitHub had dropped. Nothing shows that number, so the table is gone.
  - **Game-winning RBI**: MLB's scoring plays aren't always in order (a balk listed after the homer that followed it, some 25 games a season). They're sorted by the score now; 2024-26 redone.

* **Four quiet faults found rebuilding the minors (25 Dec 2026)**: none of them had said a word.
  - **Columbus isn't Colorado**: Triple-A's Columbus is COL too, so the hitters with games there in 2026 had Coors Field's effect on their numbers. The 40 with 100+ PA read 19 points too high in xwOBA (Cooper
    Ingle .422, now .382) and 15 too low in BABIP. The minors have no parks now (`pitch_flags(…, parks=False)`). The pitch grades fit each league's parks by themselves and were right.
  - **The yearly retrain of the pitch models threw its work away**: on 16 November it trained them, skipped the upload and the rescore and said "success". A scheduled run has no inputs, and GitHub takes a blank
    for `false`, so `inputs.publish != false` is false. The run of 13 November had the same seasons in it, so nothing was lost; next year's would have been. On a schedule, ask `github.event_name` too.
  - **The minors kept the old pitch models**: both retrain workflows rescored the majors alone, so Triple-A and Single-A had October's grades beside the majors' November ones (a Triple-A pitcher's xnERA was .16
    off on average). They're rebuilt with the current models, and a retrain's last job sees to it from now on. It waits for that rebuild and fails with it: a run GitHub's
    bot starts writes to nobody when it fails. A rebuild pushed out of the queue is started again, one stopped by hand isn't (`tools/start_rescore.py`).
  - **A day that never came**: Savant not answering for a day, or a game that won't download, would leave a hole in a finished season for good. A minors file counts MLB's finished games against its own now
    (`finals`, as data.js does): a finished season with one missing isn't built, and in season a short day is asked for again on the next three mornings, once each, new games or not, and after a level's last
    day too: only then is the season finished (`over`, five days on, by MLB's calendar and not a file's age). A past majors season with fewer games than the site's copy is turned down by `vet()`. All 35 stored
    seasons have every game. **Left alone**: a June build that is without an older day of its level goes out all the same. The next morning asks for that day again, and turning the file down could stop the
    level for good if Savant never had it.
  - **A kept copy isn't trusted for being old**: a day file from Savant without one of MLB's finished games is asked for again at every build (`NEED` in `build_milb.py`). A blank answer had been kept as "no games",
    after which a season could never be built again. A blank answer on a day with games is an error now, and a thinner one never replaces a fuller copy. A game counts as there with 95% of its plate appearances:
    Savant's rows go by pitch speed, so an answer cut short still has some of every game. A copy that can't be read (a run stopped while writing it) is asked for again; it would have stopped its level every
    morning. Single-A counts Florida's games, all of which Savant has (Daytona's come without tracking), and Triple-A's days have to hold them too, since the two share the files.
  - **A run that waited in line built from the commit it was started on**, so the second of two queued mornings made the first one's files again, and Winter moves' push was turned down. Both workflows check out
    main as it is when their turn comes (`ref`).

* **A traded player's club is his last one (25 Dec 2026, found comparing two builds of a season)**: MLB lists the clubs of a man's season by their number, not in the order he played for them, and the builds
  took the last. Half of those traded during a season carried the club they had left: 73 to 105 a season in the majors since 2015 (31 in 2020), 84 to 130 in Triple-A. The live file had them right until the
  rebuild of 22 December, which took the season's club for everyone (Nootbaar STL, Seranthony Domínguez CWS): 72 players on the Mock draft, the Leaderboard and Bullpens for three days.
  - **Now**: `last_clubs()` in `build_data.py` reads the game logs of whoever had several clubs, at every level. In the winter data.js takes the clubs' 40-man rosters of the season's last day first
    (`end_clubs`: 19 were claimed or traded after their last game), and `hist/moves.js` goes on top.
  - **Checked** against the pitches of four majors seasons and Triple-A's 2026 (all right; 130 of its 1,875 lines had been wrong) and FanGraphs' 2027 clubs (228 of 228 relievers; 13 had been off). The stored
    files were corrected the same day, 1,004 lines in the majors, 777 in the minors.
  - `hist/index.js`, `similar.js`, `topxw.js` and `moves.js` copy the club: rebuild them when a stored one changes, and after a run that began before the change was merged (the minors' rebuild that night put
    the old clubs back into the first two).

* **2027 draft positions refreshed (25 Dec 2026, the twice-monthly check)**: NFBC (83 drafts), Fantrax, RT Sports and FanGraphs' projections as of that day. Nobody in the top 60 moved more than two spots. **Teruaki Sato is
  171st**, on real drafts at last (NFBC 171, Fantrax 197, RT Sports 133); he'd been 269th on his projection alone. Matt Wallner and Heston Kjerstad left the board: Steamer has them under 30 PA now. Twelve mock auctions
  on the new board still match his 2026 room's prices. Not out yet: ZiPS, THE BAT, ATC, ESPN's 2027 game.

* **Two cut-off names on a phone (25 Dec 2026)**: the name over all of Lineups' columns (and Rotations') starts at the left there (`th.ovl`); in the middle of a table three screens wide it had read "Lineup by p". A
  season table's title and its two links stand 10px apart, so "Batted ball distribution" keeps to one line.

* **White boxes on the light blue (Sean, 26 Dec 2026: "make some of the boxes on the light blue that are also light blue fill right now be a white fill and then properly format their inside color themes as
  well")**: UNC Main. A box that stands on the jersey's blue is white in a thin navy line with plain navy letters, like the year / MLB / Raw / Filters bar. The page numbers under the Leaderboard (the open page
  the other way round, the blue with outlined letters); in a player's header the ×, a filter's tag and the draft room's fantasy boxes; Pause in a phone's draft clock when he's up. Alternate the same on its navy.
  Cowboys had no such boxes.
  - **Where**: "WHITE BOXES ON THE BLUE", the last block of `styles.css`; a new box on the blue goes in its first two lists. `tools/check_site.cjs` fails on a box in the color of what it stands on (on the
    version before it found every one of these).

* **A paused draft can be entered again (Sean, 26 Dec 2026: "I paused and left a draft before starting it and now I can't re enter the mock draft room")**: with a draft paused, the Mock draft page's card (its title,
  Return to draft and the other buttons) was squeezed to nothing by the two tables put under it on the 22nd, all of it on his phone, where five past drafts make them longer. It keeps its height now (`.mkhomec`)
  and the page scrolls. On a computer the room itself stayed on the screen after Pause or End, over the page: its two-column layout beat `[hidden]`.
  - `tools/check_site.cjs` had pressed these buttons from inside the page (`el.click()`), which works on a button nobody can see. `press()` is a real click where the button stands: use it for one that leads
    somewhere. The check also fails on anything with `hidden` that still shows.

* **What's picked is light blue, the other choices white; the draft room tidied (Sean, 26 Dec 2026)**: UNC Main, and Alternate with its two blues traded.
  - **Buttons** ("when there are other button options let's make the selected one be the [light blue] fill and the others be just white fill"; the same morning he had asked for the picked one in navy, then in
    green): the choices are white in a thin navy line with plain navy letters, and the picked, open or switched-on one is light blue with outlined letters. That is the tabs, a computer's page links, the page
    numbers, the bars over a table and their windows, drop-downs, the setup page's choices and 30 clubs, Off / On. **A button that stands alone stays light blue**: New mock draft and the page's others,
    Start now, Pause, Draft / Nominate, Done / Cancel / Reset, every ×, home's draft-prep buttons and the date pill (he asked for those two on the 24th). A table's sorted column keeps its white head.
  - **The draft room**: Queue is white and Queued light blue; Offer +1 and Skip are white, and Offer +1 turns green with the bar when he has the high bid. Draft board | Queue, Roster | Picks and a computer's
    pairs like them have no box round them any more ("like it was before the re brand"). With the search open the box's top line had been drawn through those two; the bar is 5px taller there.
  - **His page over the room** has his last season in fantasy points over the tabs again ("still make them the prior seasons fantasy stats"), in the draft's scoring: `fantSeason()`, the Fantasy tab's own
    boxes. On a phone it has the whole screen, no top bar ("make it so on mobile ... the top header bar doesn't show up"; `body.xpoproom`), the checkered stripe on its own top edge.
  - **The Mock draft page's buttons** are 36px tall in 16px type, the size of the site's others.
  - `tools/check_site.cjs` fails on a picked button that isn't light blue or another choice that is, on 2027 boxes or a top bar over a phone's page in the room, and on page buttons over 40px.

* **A folded section belongs to the page it's on (Sean, 26 Dec 2026, on James Wood's 2024 xISO: "fix that issue of comp'ing 2024 to 2026 averages")**: the sections drawn when they're tapped (xHR/FB, xBABIP,
  xK% / xBB% and xISO on a hitter's xwOBA tab, a pitcher's Workload in Game Logs) were drawn after the page had gone back to this season. A 2024 page's build-ups were measured on 2026's league, Skenes's 2024
  Workload listed his 2026 starts, a dates or split filter was ignored, and opening one stored the 2024 numbers as the player's 2026 ones until the next reload (Wood's 2026 row: 336 PA).
  - **`inThisView(fn)`** keeps the season, dates and split in effect when it's called. **Anything drawn later than its page, on a tap, a hold or a timer, goes through it**: `V()`, `pool()` and `K()` read the
    season in effect, not the player's own. A handler that only changes `state` and calls `render()` needs nothing.
  - `tools/check_site.cjs` ("a past season's sections") opens them all on 2024 pages, compares the leagues, and checks that the player's current season reads the same afterwards.

* **Mix xISO in place of Mix xwOBA (Sean, 26 Dec 2026: "lets do a mix xISO instead and replace all cases of mix xwoba with mix xISO")**: he asked why Wood's 2024 xISO (.155) sat so far under Elly's 2026 (.219)
  with the same exit velocities and the same Mix xwOBA (.349): Elly hit half again as many flies (26.4% FB against 18.2%), and Mix xwOBA can't say so, since it prices a fly to center like a grounder.
  Mix xISO reads .107 and .127. Every Mix xwOBA and Mix wOBA on the site is Mix xISO (the pitchers' Raw side Mix ISO), saved column lists and sorts follow, and it's a hitters' Leaderboard column
  too (Mix xwOBA never had one). The Batted balls tab's table has a "Lg ISO" column, and its bottom line is that column weighted by his shares. Over 267 regulars r with xISO .61 (Mix xwOBA .45).
* **At-bats no longer count sacrifice bunts and catcher's interference (26 Dec 2026, found building the above)**: full-season AVG, SLG and ISO (and the ball-by-ball xBA / xSLG) took
  PA − BB − HBP − SF, so about a third of hitters read a point or more low (Nicky Lopez .257 for .270 in 2026); date ranges were right. `pa_outcomes` counts `NON_AB`'s own at-bats
  (MLB's when within 3), and every stored season was corrected. `check_numbers.py` now sets everyone's AVG and SLG against MLB's on the same at-bats (the old files were 233 of 518 off).
* **The playoffs' game logs start on Oct 1 (2024) and Sep 30 (2025) (26 Dec 2026)**: `build_history.py post` had begun after the season's last day plus a day or two of grace, which cut the
  first day's four games off. It begins the day after MLB's own end date now.
* **Results are the expected rates, and hitters are matched on four numbers (Sean, 26 Dec 2026)**:
  - **Bars** (`PCT_COLS_H`): Results = wOBA, xwOBA, xISO, xBABIP, xK%, xBB%. The Expected group is gone, and xBA / xSLG with it. xK% also sits under K% in Contact and xBB% under BB% in
    Swing Decisions ("I want to see that always"), so "each bar once" (22 Dec) no longer holds for those two. Batted-Ball Distribution leads with Mix xISO and Mix xBABIP. **Barrel% is
    off Batted-Ball Quality**, the bars and the season table's view alike; it stays on the Leaderboard and the Batted balls tab. Below Triple-A there is still no xBB% or xISO (nothing to build them from).
  - **The components stay drop-downs** (▸ before the name). A pop-up window behind a + was built the same day and taken out before it went live ("I wasn't a big fan of how they looked"):
    don't bring it back.
  - **Similar, hitters** ("grade it based on the four measures of xISO xBABIP xK and xBB"): the average percentile gap on those four, equal parts, each ranked within its own season, for the
    line under the bars, the Similar tab and the same-season match under a filter or in the minors. The other-batting-side penalty went with the old profile / quality / swing / discipline weights.
    `tools/build_similar.py` works the four out with `build_career.py`'s copy of the card's arithmetic (`talent_league`, `xiso_of`, `xbab_drivers`, the xK% / xBB% fits), so **change those and
    `app.js` together**. Pitchers are matched as before.

* **An open drop-down bar stands on a light blue tray (Sean, 26 Dec 2026: "Do A but make it so there's no indented margin and the boxes are the same height and width too")**:
  of three mockups. Components start where the other bars do, at the same size, their names upright and lighter (the indent and italics of 23 December are gone), on a
  `--rowband` tray with a blue rule down its left; a chevron before the name (down when open). The name or chevron opens it, the bar still opens the note. `pctSvg`; the
  `.svtray` / `.svchev` rules are in `@layer now`.

* **The batted-ball types are a table against the league (Sean, 26 Dec 2026: "Do the compact table but keep the percentile bars identical to what they are
  now")**: under the Mix xISO / Mix xBABIP bars, a hitter's GB%, LD%, FB%, Popup% and Pull FB% are banded rows with an MLB column (the plain average of the
  pool his percentiles are ranked in). The bars are the same size and look as every other bar. `"@MLB"` in `PCT_COLS_H` starts
  the table; `r.tbl` / `r.avg` in `pctSvg`. **Columns: name, his number, MLB, percentile bar** (under his last name, "MLB" and "Percentile"), as in the
  mockup he picked; it went live first with the numbers after the bar, which was not what he meant.

* **The open drop-down: bold names, room round its box (Sean, 26 Dec 2026)**: the component rows are as bold as the other bars (they were 400), and the tray
  has 8px between it and the bar over and under it (`pctSvg`).

* **Results is two groups (Sean, 26 Dec 2026)**: "wOBA" (wOBA, xwOBA), then "Expected Stats" (xISO, xBABIP, xK%, xBB%) under it, in place of "Results".

* **The batted-ball table is a real table (Sean, 26 Dec 2026: "like an actual table like the other tables on the page")**: `pctTables` builds it with `brTable` in a
  `.tbx` under the section's Mix bars (Type, his name, MLB, Percentile), the bars in its cells the chart's own drawing at the same length. The rows in the SVG
  and their banding are gone; this replaces the column layout described above.

* **The open drop-down is a square box with a shadow (Sean, 26 Dec 2026: "like a box with an outline and a shadow", then "hard edges not rounded ... a bit more
  white space")**: in place of the light blue tray. Filled with the rows' light blue (tried white first; he took the blue), in the tables' 1px line, 8px of white over and under its rows and about 10 between it and the bars around
  it (`pctSvg`). The shadow is an SVG `feDropShadow` (WebKit ignores a CSS filter on a shape in a drawing) and is the one shadow on the site, at his ask: the
  no-shadows rule of 23 December stands everywhere else.

* **The batted-ball table is gone; Mix xISO and Mix xBABIP open (Sean, 26 Dec 2026: "can we do that too instead of the table we have ... make them go in the
  direction that benefits each")**: under Mix xISO GB%, FB%, Pull FB%, Popup%; under Mix xBABIP GB%, LD%, Popup% (FB% was there for an
  hour: the four add to 100, so it said nothing new, and he had it out) (`PCT_COLS_H`). A component's `flip` reads
  its percentile from the other end: under Mix xBABIP more grounders are good. Among the 267 hitters with 300+ PA in 2026, GB% goes with BABIP at
  r +.31 and FB% at −.26. The MLB column went with the table. `pctTables` is gone.

* **His header takes turns (Sean, 26 Dec 2026)**: UNC Main: light blue one day, navy the next (white letters edged in light blue), by the date on his device;
  26 Dec is a blue day. `data-navyday` on `<html>`, set in `render()`; the last block of `styles.css`.

* **UNC Alternate is gone, and UNC Main is called UNC (Sean, 26 Dec 2026)**: Settings ▸ Appearance offers UNC and Cowboys. The scheme's key stays `unc-main` (`unc` is the
  older Carolina blue), and a device that had picked Alternate falls back to the default. Earlier entries' "UNC Main" means UNC; don't bring Alternate back.

* **Similar hitters are matched in layers (Sean, 26 Dec 2026: the four, "then after that it goes further" into the batted-ball makeup, then swing habits, exit velos by
  type, "even if need be ... bat speed")**: Expected (xISO, xBABIP, xK%, xBB%) 55, Batted balls (GB, LD, FB, PU, Pull FB%) 20, Swing (O-/Z-Swing, Z-/O-Contact) 12, Exit
  velo (FB, LD, GB) 8, Speed (bat speed, EV90, sprint) 5; each layer's average percentile gap, a missing layer's weight shared. `TIERS` in `tools/build_similar.py` and
  `SIM.H.tiers` / `simTiers` in `app.js`: change both. Weighted, not a strict tie-break, so a near-match on the four can lose to a slightly looser one that is alike underneath.
  Pitchers as before.

* **Mix xwOBA is back as a third Batted-Ball Distribution bar (Sean, 26 Dec 2026)**: under Mix xISO and Mix xBABIP, opening GB%, LD%, FB%, Popup% and Pull FB%. Hitters only, on the card
  (no Leaderboard column); it reads the build's `mixw` / `mixsum`, which had never been removed. The 26 Dec "replace all cases of Mix xwOBA" stands everywhere else.

* **xK% and xBB% open too (Sean, 26 Dec 2026)**: in Expected Stats only (their copies under Contact and Swing Decisions stay plain), each on the inputs of its own fit: xK% = Whiff%,
  Z-Swing%, O-Swing%, Strike% seen (`XKH`); xBB% = O-/Z-Swing, Z-/O-Contact, Zone% seen, EV90, IBB%, Foul/Contact (`TW_XBB`). A bar reads from the good end for that stat (`flip`).

* **A computer has no Bio tab (Sean, 26 Dec 2026)**: Bio stands left of Playing time (a pitcher's Workload) on Stats, one row, centered, neither stretched; the tabs lead with
  Stats, Fantasy, Projections. A phone keeps its order (Bio, Projections, Stats … Fantasy).

* **Sync carries everything, the paused draft too (Sean, 26 Dec 2026: "do everything (obviously with the caveat that i want to keep the intentional phone and desktop
  differences too)")**: added to `SYNC_KEYS`: the preferences (columns, sorts, filters, Table format), the mock draft in progress, colors, fonts, header art,
  table style, park and wRC+ switches, recent players, Bullpens and Depth charts. **Never synced**: the phone / computer layout (`draft2027.view`) and `DEV_PREFS`
  (rows per page, the player and tab open, folded rows). A new key a device hasn't synced takes the shared copy; preferences merge setting by setting; a draft moved on
  both takes the later (`mk.at`); a key missing from the note (an older cached copy wrote it) is never a deletion. A draft paused inside the room is sent from there
  (`syncDraftUp`). Settings ▸ Appearance ▸ Sync has **Copy key**. A new saved setting goes in `SYNC_KEYS` unless it belongs to one screen.

* **Home's table boxes: a title row like any row (Sean, 26 Dec 2026, after mockups)**: each title row is 30px over the stripe, its name 13px and centered both ways, "All →" at the
  right; **no note of the year or minimum** ("just keep the title and all"). UNC: the title row white with navy letters, the column names the jersey's blue with white letters
  edged in navy (the sorted one stays white). It went live the other way round first (a light blue title row over navy column names) and he had it swapped back. A computer's boxes are a phone's: 365px wide, 30px rows, the phone's columns and four game rows, two
  abreast in the middle; the draft prep box is as wide as the two. The block is at the end of `styles.css` (`.hc.htb`).

* **The Leaderboard scrolls sideways on a computer again (Sean, 26 Dec 2026: "i can go up and down but left to right on the desktop version is an issue")**: since 23 December's
  no-bounce rule, `overscroll-behavior-x: none` sat on every element, and a clipped one (each cell) is a scroll box of its own that swallows a sideways wheel or trackpad
  swipe. "Everything" is for a finger now (`pointer: coarse`); with a mouse it's only the real scrollers. `check_site.cjs` swipes the table on desktop.

* **nERA+ and xnERA+ (Sean, 26 Dec 2026: "Change both to plus", so Cole's 2019 reads over Richards' 2015)**: 100 is that season's league ERA, a point is 1% better, higher is
  better (200 − 100·ERA/lgERA). Display only: the files, the builds and the arithmetic stay on the ERA scale (keys still `nera` / `xnera`); `V()` turns them into plus
  numbers (`m.neraE` keeps the ERA), `xnParts()` has `xnp`, `sbpOf` converts the stored season lines with `meta.lgEras` (written by `build_data.py`). A span of seasons
  averages his seasons' plus numbers by batters faced. The two build-ups still count in runs and say where they end. `hist/topxw.js`, `home.js` and `lg/` rebuilt.
  Earlier entries' "nERA" / "xnERA" are these.

* **ERA+, FIP+ and SIERA+ too (Sean, 26 Dec 2026: "lets make all pitching stats be era adjusted too")**: the same formula and the same arrangement as nERA+ (`V()` keeps
  `eraE` / `fipE` / `sieraE`); ERA+ sits ahead of SIERA+ in the pitcher's bars and season table. Older seasons' league ERA is `OLD_ERA` in `app.js` (MLB's totals,
  1980-2014). No park adjustment, so it isn't Baseball-Reference's ERA+. Left in runs: projections (no league yet), outing logs, the build-ups; rates (K%, BB% …) are as
  they were. Minor-league season rows show no ERA+.

* **Hitters read in wRC+ and xwRC+ (Sean, 26 Dec 2026: "make all the hitter xwoba and woba be wrc+ and xwrc+")**: the 16 October display switch is now wRC+ unless
  Settings ▸ Appearance ▸ Hitting scale says wOBA (every device moved once, `draft2027.wrc1`). Display only: files, pools, percentiles and build-up arithmetic stay
  wOBA. With it on, the season table and projections drop FanGraphs' own wRC+ column so there's one; the site's isn't park adjusted the way theirs is. Left in wOBA:
  the value of a batted-ball type and the park table's His / Lg rates. A new place that prints a hitter's wOBA goes through `fw` / `wsLab`.

* **The pitcher's season table reordered (Sean, 26 Dec 2026)**: Whiff% and Strike% alone, then SIERA+ FIP+ nERA+ xnERA+ Z-O, then ERA+ K% BB% K-BB% PU% GB%, then G GS IP
  IP/GS P/IP P/PA, then the WARs; xBB% left this table and FIP+ joined it. Whiff% and Strike% are heat mapped (higher is better for a pitcher: the hitters' `SBX`
  direction no longer colors a pitcher's column).

* **Whf+Str, and home's lists renamed, five long, with xnERA+ (Sean, 26 Dec 2026)**: the pitcher's season table has a third column, Whf+Str: the average of his Whiff% and
  Strike% percentiles among that season's qualified pitchers, heat-mapped (totals rows: his seasons' by innings). Home's boxes are "xwRC+ Leaders", "nERA+ Leaders",
  "xnERA+ Leaders", "xwRC+ Last 100 PA", "nERA+ Last 50 IP" and "Best Single Seasons, by …" for all three; every list shows five. xnERA+ on home is `xnParts(p).xnp`
  (V() doesn't carry it); the best seasons' is `xne` in `hist/topxw.js`, from `hist/xngap.js`. The third pitcher box sits under the second on a computer.

* **Every stat on a player's page is a Leaderboard column (Sean, 26 Dec 2026: "make sure all of the stats on a player card are available to put in the leaders table", Whf+Str first)**:
  Stats has two new groups. **Season table** (`SEA_H` / `SEA_P`, filled by `seasonFill`): hitters G, PA, HR, R, RBI, HR/FB, ISO, OBP, OPS, FG wRC+, fWAR, bWAR, BBE, Contact%, CS, BsR;
  pitchers Whf+Str, G, GS, IP, Pitches / start, fWAR, bWAR. Read off the career line by the season table's own `sbVal`, so they agree with the page (checked on seven players).
  **More from the card**: the bars that had no column (LD / GB EV, xISO, xBB%, Strike% seen, Zone% seen, IBB%, Foul/Contact, Mix xwOBA, Swing%, Pull / Cent / Oppo%; pitchers' xCalled Strike%).
  `hist/career.js` + `career-bb.js` (about 2 MB on the wire) load only while one of the Season table columns is showing. Under dates or a split the official counting stats and WAR read "–"
  (PA, ISO, Contact%, a pitcher's G / GS / IP and Whf+Str, against that season's qualified pitchers, still fill). A new card stat needs a column here too.

* **Plain stats again, past seasons on this season's scale (Sean, 27 Dec 2026: "lets go back to just xwoba and xera and xnera, lets just make everything on the same scale (scale
  everything up to 2026s level) and once 2027 hits well scale everything up to 2027")**: the 26 December ERA+ / FIP+ / SIERA+ / nERA+ / xnERA+ and the wRC+ / xwRC+ display switch
  are gone. The site reads wOBA, xwOBA, ERA, FIP, SIERA, nERA, xnERA ("xera" read as the ERA-scale ones; there is no xERA stat). A past MLB season's value is its own
  × (this season's league / that season's): `eraEq` for the ERA ones (`meta.lgEras`, `OLD_ERA` before 2015), `eqF` / `fw` for wOBA (`LGW`), so 2027 takes over when data.js
  does. **Display only**: files, builds, pools and percentiles are unscaled; `m.neraE` … keep a season's own. The minors aren't scaled; AVG / SLG / rates aren't; the
  FanGraphs wRC+ column stays (theirs). The nERA / xnERA build-ups count in that season's runs and say what it is on this scale. Home's best seasons are ranked against
  their own league (`hist/topxw.js` stores raw values). `hist/lg/*` holds scaled values, rebuilt with the career files.

* **The pitcher's season table and header cut down (Sean, 27 Dec 2026)**: table: Whiff%, Strike%, Whf+Str | nERA, xnERA, Z-O | K%, BB%, K-BB%, PU%, GB% |
  G, GS, IP | fWAR, bWAR. SIERA, FIP, ERA, IP/GS, P/IP and P/PA are off it (still Leaderboard columns). The header shows nERA and xnERA on both sides of the Raw / Stuff
  switch, and no ERA. A postseason table keeps ERA (MLB's lines are all there is). Tried the same day and left out: a Stuff+ rebuilt on expected strikeouts and
  batted balls to replace xnERA (next-season ERA r .348 against xnERA's .376 and nERA's .389); he kept xnERA.

* **Pitcher page, more out (Sean, 27 Dec 2026)**: the Pitch Efficiency bars, the SIERA bar, and Whiff%, Strike% and Whf+Str from the season table (the two bars stay). SIERA is off
  the site everywhere it was shown (Leaderboard columns and picker too). Open: one Z-O-like number for whiffs and balls. Whiff% − Ball% (= Whiff% + Strike% − 100) goes with
  K-BB% at r .85 and repeats at .68 (K-BB% .60), 2015-26. His league's scoring lives only in his browser, so a points stat waits on him sending it.

* **ERA back, W-B, no SIERA (Sean, 27 Dec 2026)**: the season table runs ERA (no heat map) | nERA, xnERA | W-B, Z-O | K% … . **W-B** = Whiff% − Ball% (100 − Strike%)
  (`wbOf` in `app.js`, the same sum in `build_career.season_bb` as pp's `wb`), also a Leaderboard column. Against next season's K-BB% r about .57 (K-BB% .60). Versions
  with fouls tested a little better and he chose the plain one. SIERA is off the bars again (it was back for an hour, as was W+F-B). W-B is also a percentile bar under Z-O (Process), opening Whiff% and Strike% (Ball% = 100 − Strike%).

* **nERA and xnERA refit to his league (Sean, 27 Dec 2026: "maximize its usage for the league scoring")**: weights now predict points per inning (IP 7.5, ER −4, H −2.5, K 2, BB −3,
  HB −3; batting 2B 2, 3B 4, HR 9.5, BB 3, RBI .5, SB 2, AB −1, H 5.5, HBP 3, CS −3; CG 15, NH 50, PG 50, W 4, SV 5, HD 4), not ERA, at ridge 1 toward the old weights, so
  section 4's numbers are the old ones. nERA gets a constant −.026 (`NE.c` / `NERA_C`) that keeps its average. 100+ BF, r with next season's points: nERA .516 → .533, xnERA
  .484 → .493; with next season's ERA both a little worse (.392 → .380). He accepted that, and that soft-contact relievers like Tyler Rogers drop. Matching his K-to-walk
  balance alone, SIERA and an "xSIERA" all did worse. Two critics checked the plan; the stronger refit (ridge .3) moved ground-ballers too far.

* **W-B on the leaders table, and the dead stats off it (Sean, 27 Dec 2026)**: W-B is in the pitchers' Standard set after ERA (saved lists take it once). Stats the site shows
  nowhere else are off the picker, sets, sorts and saved lists (`LB_GONE_H` / `LB_GONE_P`; the load-time cleanup lists them again): hitters' xBA, xSLG, xwOBA parks,
  xwOBA − wOBA, xwOBAcon, Max EV, FB Power, Brl% on FB, Swing%, BABIP luck, BIP reliance, Contact% …; pitchers' FIP, SwStr%, CSW%, Foul%, Mix ERA, uK%, uBB%, Avg EV,
  Hard-Hit%, Barrel%, Whf+Str, x(K-BB)% and the rest of the expected extras. The numbers are still computed. The pitchers' picker is grouped by what the stats are;
  the "Pitching+" set is "Stuff". Don't offer a removed one again unasked.

* **His header is light blue every day (Sean, 27 Dec 2026: "get rid of the navy blue page header")**: the navy day of 26 December (`data-navyday`) is gone. Don't bring it back.

* **The league-scoring refit of nERA and xnERA is reversed (Sean, 27 Dec 2026: "Let's reverse what we did to nERA ... And xnERA")**: both are back to the 25 December formulas in section 4 (weights,
  no `NE.c` constant, `XN` as before), every stored number with them. The refit's entry above is history; don't redo it unasked.

* **nERA and xnERA are league wOBA by batted-ball type (Sean, 28 Dec 2026: "remove the sample size adjustment and also remove all 3 of those ... gbs popups and ... set flyballs and liners
  to like the league average rate between the two ... do that for xnERA too", then "assume on each batted ball type the league average wOBA for that batted ball type")**: xw =
  uBB%·wbb + lgHBP%·whbp + BIP·(GB%·bbw.gb + PU%·bbw.pu + the rest·bbw.air), BIP = 1 − K% − uBB% − lgHBP% (intentional walks out of PA). d = (xw − the league's, built the same way)
  / wobaScale · pa9; ERA = lg + x·d over the league, lg·e^(x·d / lg) under; x = 1.15 MLB, 1.4 Triple-A, 1.2 below. **No fitted weights**, exit velocity, strike rates, zone contact,
  role averages or sample pull. xnERA is the same on xK%, xBB%, xGB%, xPU% (the expected rates' gaps laid on the league's), no expected damage or constant. `neRuns` / `neraOf` in
  `app.js` and `neutral_era` in `tools/build_data.py`: change both. **Section 4's nERA / xnERA paragraphs and the 25 December entry's formulas are history.**
  - **What it costs** (told him): against next season's ERA, nERA .389 → .359 (100+ BF; 300+ .458 → .433), level with or just under SIERA (.360 / .441); xnERA .376 → .361. Against the same
    season's ERA nERA is a little better (.620 → .635). A handful of batters can read very high or low.
  - Every stored season restated (`restate_nera.py`), then career, similar, xngap, lg, home and topxw.

* **xK% has no batted balls in it (Sean, 28 Dec 2026: "let's get rid of the batted ball aspect on the expected k stuff")**: the Stuff side's xK% (and so xnERA's) = the league's K% + .41 xCalled Strike% + .69 xWhiff% (with
  location) + .57 xFoul% of contact (off the pitch alone), each against the league's (`XN.k`). The ground-ball and popup terms (.34, .56) had been fitted, not reasoned (Henderson lost 4 points for few grounders).
  Weights fitted to next season's K%, 100+ BF. What it costs (told him): next season's K% .652 → .643, xnERA against next season's ERA .361 → .348. `xcOf` centres his called strikes on the league's actual rate.
  - **A location foul model was already built** (`xfoull`, 4 Oct 2026; `xfoulw` adds the batter's swing). Tested 28 Dec in xK%: against actual foul per contact .771 vs .728, next K% .643 vs .642 (300+ .637 vs .631).
    **Switched on the same day** ("Yeah let's do that"): every "xFoul" on the site is the location one (`XSUM.xf`, weighted by each pitch's contact; the pitch-alone rate where a file has no location sums); xK% weights refit
    to .50 / .70 / .54. Stuff+ is unchanged (its foul model stays pitch-alone). The batter's-swing version stays unused: it is closer to a result.
    `ctx.st` gained two entries (contacted pitches, their location foul chance; filled from the day rows in every stored season): a season rebuilt from arsenal rows missed rarely-contacted pitch types and didn't match its own
    full date range (xK% up to .9 apart in Single-A).

* **As a starter, a button on the xnERA tab (Sean, 28 Dec 2026: "just make it a simple adjustment button")**: for a pitcher with more relief innings than starting ones: As a reliever | As a starter, showing his expected rates
  and xnERA after the move (`asStarterRates`). From 113 relievers who became starters against those who stayed, 2015-26: whiffs `2.9 − .19x` (was 3.47 in All as SP too), ground balls and popups `AS_SP`'s, called strikes +0.4,
  foul per contact −0.6, walks unchanged; about +0.2 of xnERA for a typical one, more for a big whiffer (Mason Miller 2.80 → 3.14, an extrapolation: few closers have ever made the move). Fitted and tested on the same pairs.
  Pitch count, velocity and age didn't improve it. A translation, not a projection. The move is scaled by his share of innings in relief (a swingman's starts aren't charged twice); hidden under a Role filter and for hitters who pitched. **Filters ▸ Role ▸ All as SP** is separate and still moves only the days he relieved, not called strikes or fouls.

* **Year column by default, and frozen columns you pick (Sean, 28 Dec 2026)**: the Leaderboard shows Year between the name and Tm unless it's unticked (Stats ▸ Player;
  `state.pre.year` — `"auto"`, what every device had saved, now means on), and the year leaves the name line while it does. **Table format ▸ Frozen columns** ticks which
  columns stay put on a sideways scroll (`state.tbl.freeze`, Rk and Player until picked); `applyFreeze()` pins the cells inline after every draw, and stops adding once
  only 90px would be left to scroll.

* **Table format is three tabs (design B, Sean, 28 Dec 2026)**: Columns | Frozen | Look. Columns is the mock draft queue's list and drag (`liftDrag`, the same lift as `mkQDrag`): every
  column past Rk and Player can be moved or removed, Year, Tm, IP / PA, the headline and Pos too, with dividers as rows of their own, "+ Add stat" (the Stats tab) and a button back
  for whatever was removed. Saved as `state.tbl.order` (a phone's and a computer's apart) and `tbl.hide`; `applyColumns()` sets each cell's order and the grid's tracks after a draw,
  and does nothing until something is moved, removed or divided. Frozen is Off / On per column; Look has the old switches.

* **Shadows are back (Sean, 28 Dec 2026, after mockups: "add shadows to like everything inclusive of the like bars with filter selectors and like the bio and playing time boxes too and buttons
  too")**: one soft shadow, `--sh`, on tables, boxes, filter bars, buttons, fields, pop-ups and the header's pills, over the 23 December no-shadows rule. The lines stay as they were (he tried
  a mockup without inside borders and kept what he had). A table cut into blocks by blank columns gets a shadow a block (a gradient in the `.gapc` cells). The bottom bars' tabs stay flat.
  The rules are the `@layer top` block at the end of `styles.css` (named first, so it wins over `now`): a new box, bar or button goes in its list, and a thing framed by a ring keeps the ring
  in the same declaration. `check_site.cjs` allows this shadow and no other.

* **Pitcher season table trimmed, 2020 left out of spans, frozen Year's lines (Sean, 28 Dec 2026)**: a pitcher's season table (and Playoffs) lost G, GS, both WARs and Awards, has a
  break after K-BB%, and heat-maps PU% and GB% (pools in `sbPoolP`, `hist/lg/*` rebuilt). Hitters' table and the projections are unchanged. **Dates ▸ Leave out 2020**, ticked
  by default (`state.no2020`; a span's key carries `~x20`), drops 2020 from multi-season Leaderboard lists; 2020 picked alone still shows, and home's best seasons still count it.
  A frozen column past Player painted over the rows' lines (`applyFreeze` draws them). A Dates tab redesign was mocked up and awaits his yes: don't build it unasked.

* **Dates tab rebuilt; IP beside ERA (Sean, 28 Dec 2026)**: Dates, from the FanGraphs bar he sent: Level, a Single season | Multiple seasons selector that brings up its own drop-downs, Split seasons and
  Leave out 2020 on a row of their own at both sizes, one start → end date box with an "or last" drop-down, Min PA. (The player page's Filters are as they were.) A pitcher's season table: a gap, then IP and ERA,
  a gap, then nERA; no Pos column.

* **Desktop tables and boxes fit their contents (Sean, 28 Dec 2026: "dont stretch to fit or fill the screen on the deskrtop version")**: on a computer every player-page table and box (season table, build-ups,
  Bio, Playing time / Workload, Fantasy boxes) and the Leaderboard are as wide as what's in them, starting at the page's left margin; two side by side wrap when they don't fit. This replaces 22 Dec's
  "tables run the full width of the boxes above". The last block of `styles.css`; `applyColumns` no longer lets the Leaderboard's name column grow. Phones unchanged.
  `check_site.cjs` asks only the left edges of the list tables to line up on a computer.

* **Fantasy and Projections tabs, the game log, no Year over year (Sean, 28 Dec 2026)**: next season's fantasy boxes (`outlook27`) moved from the Fantasy tab to the top of
  Projections, with the same Scoring picker. The pitcher's game log reads Date, Type (Start / Relief), Pts, Dec (W / L / ND; no saves or holds) | IP, K, BB | ER, H.
  The Year over year tab is gone, its Spring view with it (don't bring either back unasked). The xnERA tab's two bars are a Stats column's width on a computer (406px),
  and the header's nERA / xnERA pills shrink with their columns (they overlapped on a narrower window).

* **The whiff models see past 100 mph (Sean, 28 Dec 2026: "jacob misiorowskis 103mph fastball is treated similar to a 98 mph one", then "Retrain and rescore")**: scikit-learn cuts an input in 255 places at
  equal shares of all pitches, so velocity's last cut was at 100.2-100.4 mph and everything faster scored alike. `stuff_features` now rounds velocity to `STUFF_STEP` (0.15 mph, 234 speeds), so the models can cut
  between any two, and in both whiff models a faster pitch never has the lower chance (`STUFF_UP`). Every pitch model reads the rounded speed.
  - **Out of sample, 2020-26, four-seamers with location** (actual / before / after): 100 mph 31.3 / 30.1 / 29.9, 101 33.6 / 30.8 / 31.4, 102 34.8 / 31.3 / 33.6, 103+ 41.7 / 31.5 / 35.1. Ground balls on 100+ fastballs
    50.5 / 48.7 / 49.7. Up to 99 mph nothing was wrong.
  - **It is less biased over 101 mph, not more accurate overall**: log loss and next season's r are level (.7128 → .7109), and the gain on 100+ swings isn't proven by a bootstrap over pitchers (961 swings at 102+, 31 men).
    Most of Misiorowski's gap isn't velocity: his 98s and 99s beat the models too.
  - Tried: a second velocity input for 98+ only (blank under it). A little closer at the top, but a pitch at 98.0 scored up to 2 points under one at 97.9. Don't use a blank as a threshold with a one-way rule: the rule
    doesn't cover blank against a number.

* **Nobody is graded by a model that has seen him (Sean, 29 Dec 2026: "make sure no season is built on something that has seen him already")**: the pitch models had been split by season (even / odd), so a pitcher's
  other seasons were in the set that graded him. Now they are split by pitcher: `stuff_set()` puts every pitcher in one of `STUFF_SETS` (4) groups by his MLB number, each model is a list of four (`fit` in
  `train_stuff_models`), and the i-th learned from all the seasons without group i, which it grades (`ask` in `_grade_stuff`). The same in the majors, the minors and October. Two groups were tested and did worse everywhere.
  - **What it costs, as it should**: part of the old forecasts was the models remembering him. xK% against the next season's K% (100+ BF, 2020-26) r .679 → .62; whiffs with location against the same season's .846 →
    .834, the next season's .731 → .700. **Compare any later idea with these, never with a number from before this day.**
  - **100+ mph gave some back**: four-seamers at 103+ whiff 41.7%, expected 36.4 before and 34.0 now (242 swings, ten men the old sets had met). Which group a man lands in moves his expected whiffs by about half a
    point, 2015-19 more; it costs no accuracy.
  - **Order**: merge first, then retrain: a file of lists under older code grades nobody. The new code reads the older files.

* **Stuff+ is whiffs only, and xnERA and the Raw | Stuff button are gone (Sean, 28 Dec 2026: "eliminate the xnERA altogether and simply create a stuff+ model ... it compares each pitch to that pitches
  league averages ... weights that grade based on the pitch mix", "make the xnERA tab purely a stuff+ page")**: Stuff+ takes xnERA's place in the header, season table, Leaderboard, bars, game log and home.
  - **The number**: a pitch's expected whiffs per swing off what it is (the whiff model, no location, count or results) less the league's for its type, × `STUFF_SLOPE`; 100 + that as a % of the league's whiff rate;
    his is his pitches' averaged by use. `STUFF_SLOPE`, `graded_as`, `stuff_score` in `build_data.py` = `consts.stuff.slope`, `gradedAs`, `pitchWhf`, `stuffScore` in `app.js`: change both, then
    `tools/restate_stuff.py` and the files made from it. Day rows carry the sums `stgap` / `stxw` (they were `stbw` / `stbg`).
  - **`STUFF_SLOPE`** (FF .92, SI .95, FC .97, SL .71, CH .81, CU / KC .52, FS .46, ST .41): how much of an expected gap showed up in real whiffs, 2020-26. Without it a 130 sweeper had earned 111. **Refit it after
    any retrain** (`tools/models/stuff_slope.py`). A "sinker" with 14"+ of ride (Hader, Chapman) is held to four-seamers, and the tab says so; CS and EP go with CU, FO with FS, FA with FF.
  - **Tests** (100+ batters, r with next season's Whiff% / K% / ERA, 2020-26, 1,983 pairs; slopes fitted without the season scored): plain .560 / .555 / .269 → **.576 / .572 / .277**. FanGraphs' Stuff+ .471 / .549 /
    .401, PitchingBot .601 / .604 / .344; tjStuff+ (2021-25) .533 / .577 / .311 against .571 / .566 / .271; Pitcher List's PLV (which has location in it) .170 / .273 / .240 against .576 / .563 / .299. Those may have
    seen the pitchers they grade. So: best but one on whiffs, level on strikeouts, behind on ERA, which it doesn't try to be. Against all pitches instead of by type it reads whiffs better (.644) and ERA worse (.234).
  - **Known misses**: one-of-a-kind pitches (Duran's 100 mph four-seamer, Fernando Cruz's splitter) read low, since nobody is graded by a model that has seen him; 102+ mph still runs a few whiffs short.
  - **Left for the next retrain**: smaller trees (31 leaves, rate .05, 400 a leaf), a little better; and dropping `use` / `depth`, which are habits and not pitch traits (next whiffs a touch worse, ERA a touch better).
    Tried and worse: ratio or z scores, targets adjusted for batter / count / spot, season-average traits, arsenal and deception inputs.
  - **Gone with it**: "All as SP" in Filters, As a starter, `hist/xngap.js` and its builder, and the Stuff-side xK%, xCalled Strike%, xFoul%, xGB%, xPU% and Mix columns. xWhiff% stays, slopes included. The other models
    (batted ball, foul, damage, location, command) are still graded and stored; nothing shows them.

* **Most similar pitches (Sean, 28 Dec 2026: "comparing pitchers to other pitchers (pitcher and year) based on like their style of pitch characteristics arm angle velo IVB HVB extension", Harrison and Heaney)**:
  the first table of a pitcher's Similar tab, over the results-and-style one. `tools/build_pitchsim.py`: how far the average pitch has to move (2 mph, 3" of ride or 3.5" of sweep a unit) to turn one arsenal into
  the other, by use, whatever the pitches are called, plus half the gap in arm angle, release height and extension (Savant's arm-angle leaderboard, 2020 on); same hand; no results. Match = 100 less 10 a unit, checked
  against an exact solver (within 2). A pitcher's own neighboring season comes out first 76% of the time, in the first ten 98%. Heaney's 2023 is 5th for Harrison's 2026 and 2nd for his 2024.
* **A season file carries its own year-by-hand-and-venue rows** (`rows` in `hist/mlb-YYYY.js`), which spans of seasons and past seasons' splits add up: restating the day files alone had spans' Stuff+ at 220 (caught
  before it went out). `restate_stuff.py` does both.

* **Stuff xK%, the context for Stuff+ (Sean, 29 Dec 2026, on Max Meyer, Imanaga and Cristopher Sánchez: the good pitches are "off speed which he throws out of the zone a lot" with a "low foul rate", so "his stuff + can be sort of
  misleading"; "that was what I loved about xk% and xwhiff xcalled strikes x foul")**: the 28 December xK% back under a name of its own (xK% stays the one off his actual rates): league K% + .70 xWhiff% + .50 xCalled Strike% +
  .54 xFoul% of contact, all where he threw them, each against the league's and moved to the season's level by pitch type (`stuffK`, `STK`, `STK_W`, `stkLevel` in `app.js` only; nothing new in the build).
  - **Where**: a second table on the Stuff+ tab (each pitch's strike rate, the three rates actual and expected, the K% of a pitcher who threw only that pitch, and what each rate is worth in K% points), a bar under Stuff+ that opens
    into the three, and four Leaderboard columns (`sxk sxw sxc sxf`; the old keys `xks`, `nfpc`, `ncstr` are stripped from saved lists on load, so don't reuse them).
  - **Tested on the retrained models** (100+ batters, 2020-26): next season's K% r .62 against .55 for Stuff+; refitting the weights gained nothing. Among 207 pitchers with 300+ batters Meyer is 3rd in Stuff+ and 21st here, Sánchez 11th
    and 108th (fouls −3.3 points), Imanaga 76th and 58th (called strikes −1.0). Meyer's own strike and foul rates are average: what holds him back is his fastballs and changeup. It is pulled toward the middle, so the best run past it
    (Miller 47% against 34%).

* **Stuff+ is gone, Stuff xK% has its places; Run Prevention and Process bars (Sean, 31 Dec 2026: "keep Stuff xK% and get rid of stuff+", "In the process section let's add SIERA FIP and K-BB% and rename it to Run Prevention",
  "move W-b and Z-o to a process section and also put Stuff xK% there too")**: header pill, season table, Leaderboard, home's two lists, game log, Similar, the tab. Saved lists, orders and sorts move `stuff` → `sxk` and `nwhf` → `sxw` on load.
  The 28 December entry on Stuff+ (slopes, type grades, `restate_stuff.py`, `stuff_slope.py`) is history.
  - **The number** (`stuffK` and `STK` … in `app.js`; `stuff_k` in `build_career.py` for the season table, home's best seasons and Similar): the 29 December formula, unchanged. **Written twice: change both**; `window.__stuffCheck()` compares
    them and `check_site.cjs` fails on a difference. Nothing stored in data.js or a season file: it's worked out from `ctx.arsenal`, so a weight change needs only `build_career.py bb`, `build_similar.py`, topxw, lg and home.
  - **The tab** is one table: use, strikes, the pitch's own xK% (colored against its own type, since an average sinker is far under the league's K%), whiffs, called strikes and fouls beside what's expected, its shape.
  - **Bars**: Run Prevention = nERA, SIERA, FIP, K-BB%; Process = Stuff xK%, W-B, Z-O, each opening as before. SIERA and FIP are bars only, not Leaderboard columns.
  - A date range covering a whole season can read a few tenths off the season's number: the season leaves out a pitch type with under 5 swings.
  - Season files and day rows built before still carry `m.stuff`, `stgap` and `stxw`; nothing reads them, and `check_numbers.py` lets them go.
  - On a computer the season table started 58px in from the page's margin; it starts on it now.

* **xK% and xBB% are three rates each, fitted to the same season (Sean, 31 Dec 2026: "just have xK% and K% and under K% we show the whiff called strikes and fouls ... a formula that predicts it as accurately as possible ... the same
  thing for BB% and xBB%")**: `XKR` = Whiff% .767, Called Strike% .891, Foul% of contact .580; `XB` = Strike% −.636, Foul% of contact +.173, 3-ball Strike% −.215; each against the league's, over every 100+ BF pitcher-season 2015-26.
  - On seasons left out of the fit, 300+ BF: xK% misses by 1.03 points (r .96; it had BB% in it as a fourth), xBB% by .51 (r .95; it was .88 on weights for next season's walks). **Foul% took 1st-pitch Strike%'s place**: with that
    one xBB% misses by .68, and of all 120 sets of three out of ten rates this is the best. Squares and trees added nothing worth having. This describes the season; for next year's walks the old weights were the ones fitted.
  - **Pitcher bars**: Run Prevention, then Process; the right column is Swing & Miss (xK%, K%), Command (xBB%, BB%), Batted Ball. K% and BB% open into their three. 1st-pitch Strike% is a Leaderboard column only.

* **W-B is called Whiffs & Strikes (Sean, 31 Dec 2026: "let's call W-B "Whiffs & Strikes"")**: the bar, the season table, the Leaderboard and the glossary. The number is the same (Whiff% − Ball%), and so are its keys: `wb`, and `"W-B"` in the
  season table's code and `hist/lg/*`. The section of that name (Whiff% and Strike% alone at the top of the bars) was up for an evening and he took it off; both are still bars inside this one.

* **nERA is gone, SIERA has its places (Sean, 31 Dec 2026: "let's get rid of nERA and just use SIERA and replace any instance of nERA with SIERA")**: the headline, header pill, season table, Leaderboard, home's lists, game log,
  Similar, Bullpens, the build-up tab and the expected fantasy points (earned runs at his SIERA, never under zero). Run Prevention is SIERA, FIP, K-BB%. Section 4's and every later entry's nERA is history.
  - **The number**: Swartz's 2011 formula on strikeouts, walks and grounders less flies (popups are flies, liners aren't counted) plus `sieraShift`. `siera_raw` in `build_data.py` = `sieraRate` in `app.js`: change both; `window.__sieraCheck()`
    compares them and `check_site.cjs` fails on a difference. Every stored season already had it (31,000 pitcher-seasons, all within rounding), so none was rebuilt. Nothing is pulled toward average, and a dominant outing can read below zero.
  - **Why** (told him): even with nERA on next season's ERA (r .360 to .359; 300+ batters .441 to .433). Year to year, grounders repeat at r .76, flies with popups .75, liners .19, homers per fly .08; nERA charged for liners, SIERA doesn't.
    What SIERA gives up is credit for popups (.58).
  - For a high-strikeout pitcher SIERA hardly cares about grounders (its strikeout × grounder term), so the GB% row of his build-up can read 0.00.
  - `ctx.ne` stays in the files: its first three numbers are his strikeouts and walks, which SIERA reads. `m.nera` is still in the stored season files and nothing reads it. `restate_nera.py` is deleted.

* **FIP is gone everywhere (Sean, 31 Dec 2026: "Let's get rid of every instance of FIP")**: its bar (Run Prevention is SIERA and K-BB%), the comparison list, the glossary, the build (`m.fip`, `consts.fipC`) and the checks. The career lines keep a blank where it
  was, since they're read by position. The stored season files still carry it and nothing reads it. This ends the FIP parts of section 4 and of earlier entries; his October copy at `/xyz/` shows a dash there.

* **Short names in the pitcher's season table (Sean, 31 Dec 2026: "just so that the columns aren't extra wide")**: Stuff xK% heads its column as **Stuff** and Whiffs & Strikes as **W-B** (`sbHead`), there and in the Splits tab's Standard table only, which takes the season table's own columns, blocks and heat for a pitcher (`SB_P`: change that list and both follow); the full names are in the headers' tips and everywhere else.

* **A pitcher's Raw splits (Sean, 31 Dec 2026)**: PA, IP | ERA, SIERA | K-BB%, K%, BB% | Whiff%, Strike%, 3-ball Strike% | Popup%, GB%; heat on SIERA, K-BB% and the last five. Raw and Standard share `pCells` in
  `renderSplitsTab`: the season table's pools, 3-ball Strike% against the season's qualifiers. ERA is a dash by batter side (nobody records earned runs that way).

* **A pitcher's fantasy By season table (Sean, 31 Dec 2026)**: Year, G, GS | IP, PA | Pts, Pts/G | Pts/IP, Pts/PA, the last two heat mapped against the fantasy season's qualified pitchers (as the hitters' Pts/PA is), the Total row filled across. Hitters', since the 30th: Season, G, PA | PA/G, Pts/G, Pts/PA, all three
  heat mapped the same way against qualified hitters; the points total is in the box over it.
  - **His Fantasy splits** (the same day: "at the front of the fantasy splits I want to see points per PA and points per IP with heat maps ... in their own line breaked spot"): Pts/PA, Pts/IP | G, GS | IP, PA | Pts, Pts/G,
    the same two heat mapped the same way. Pts/GS, K and ER left it.

* **A day of xwOBA changes, all taken back (Sean, 30 Dec 2026: "let's revert every change we made today then to xwoba", after Wilyer Abreu's 2026 went .355 → .372 against a real .334)**: xwOBA, xISO, xBABIP, their build-ups and every stored
  number are the files of that morning (commit fc44da51), so the entries before this one hold: nine pieces, K% and BB% half actual, the GB% term, `XBAB` / `TW_XBAB` with nine drivers. **Don't bring any of these back unasked.** r with next season's wOBA (300+ PA) unless said:
  - **xwOBA from xK%, xBB%, xISO, xBABIP and HBP**: .538 → .535 with K% / BB% half actual, .528 on the expected ones alone; same season .822 → .808 / .781.
  - **xBABIP fitted to the next season** (seven drivers): next season's BABIP .427 → .458, same season .631 → .575, xwOBA no better.
  - **xISO on xK% / xBB% alone**: next season's ISO .654 → .653, and xwOBA a proven .004 worse.
  - **Park Adjustment**, a bar of its own: gone the same morning. His parks' effect carries over only in part when he changes parks: xK% .40 ± .14 of it, xBABIP .24 ± .10, xBB% .26 ± .26, xISO −.24 ± .14.
  - **Paredes** 2022-26 (park-neutral): back to .344 / .368 / .337 / .353 / .352 (.355 / .367 / .336 / .352 / .354 at the end of the day). Next season's lean: soft pull hitters .6 points under (2.2 over), hard pull 6.2 over (7.3).
  - **Tested, nothing gained**: retuned pieces, opponents faced, smoothed batted-ball values, bat tracking, fouls in xK%, more EV90 in xISO. Ridge on 113 stats .551, two prior seasons added .554. Savant's xwOBA forecasts worse than any of them (.491).
  - **Kept**: `window.__xwCheck()`, the season table's xwOBA against the page's (the formula is written twice, `app.js` and `tools/build_career.py`); `check_site.cjs` fails on a difference.

* **A revert showed old and new numbers on one page (Sean, 30 Dec 2026: "updated in some areas and not others on the player card")**: the live files were right; his app had kept a file of the version between. An app left open through a publish asks for a file
  under its old stamp, gets the new contents, and `sw.js` keeps them; when a revert brings the old stamp back, that copy is used (reproduced: header .355, season table .372). `vsrc` adds `-2` to every stamp, so nothing kept before is used again;
  a file asked for more than 30 seconds after the last look checks `build.json` first and reloads if a publish came in (`buildLook`; not on the Mock draft page or while typing). **After reverting `hist/` files, raise that suffix by one.**

* **xwOBA on his own K% and BB%; hitters' xK% and xBB% are gone (Sean, 30 Dec 2026: "use raw k and bb in xwoba and get rid of xk and xbb altogether")**: the nine pieces stay, K% and BB% are his actual rates less his parks' effect (`talentCore` in `app.js` =
  `talent_of` in `build_career.py`: change both); xISO and xSLG read the same two. Off the site: the xK% / xBB% bars and their drop-downs (Expected Stats is xISO and xBABIP), the xwOBA tab's "Strikeouts and walks" section, the Leaderboard columns, the glossary lines, the two
  fits (`XKH`, `TW_XBB`). Similar hitters' first layer is xISO, xBABIP, K%, BB%. **Pitchers keep xK%, xBB% and Stuff xK%.** This ends the parts of earlier entries that put xK% / xBB% on a hitter's page.
  - **Scores** (park-neutral, 2015-26, half expected → raw): next season's wOBA r .528 → .518 (95% range −.017 to −.004), 100+ PA .472 → .460, first half → second half .439 → .430, all proven losses, told to him; same season .812 → .815. xISO .659 → .658 next season.
  - **Paredes** 2022-26: .344 / .368 / .336 / .353 / .352 → .340 / .363 / .336 / .348 / .352. Next-season lean: soft pull hitters .3 → .8 points under, hard pull 6.5 → 6.4 over. No critics were run: it was his call on a known trade.

* **The hitters' "Expected Stats" bars are "Skills": xISO, xBABIP, K%, BB% (Sean, 30 Dec 2026)**: K% and BB% moved there from Contact and Swing Decisions (each bar once), and Contact tops a computer's right column. The Similar tab's column group is Skills too.
  - **Tested the same day and left alone at his word** (Nick Kurtz, 2025 wOBA .421 against xwOBA .375): K% in xBABIP (next season's xwOBA r .518 → .522, Paredes −2 to −4 points) and past seasons' BABIP gaps (.523, Paredes 0 to −6). Don't re-offer.

* **Each skill's worth in his xwOBA, in pills beside the Skills bars (Sean, 30 Dec 2026, of four mockups: "lets do D but make the impact be like this instead of the box shape", a picture of the header's pills)**: xISO, xBABIP, K% and BB% each
  carry a pill, "xwOBA impact", in points against the league's hitters, always in the order xISO, xBABIP, K%, BB% (his ask the same day; biggest first at first); red helps, blue costs, deepest at 50. Under them, small: Average .327, skills, hit by pitch, parks = his xwOBA.
  - `skillPts` adds up the xwOBA tab's own rounded rows (`xwPieces`, now shared with `xwBuildUp`): xISO = fly balls + xHR/FB + extra power; xBABIP = xBABIP + GB%; BB% = BB% + IBB. So they always make the number shown (`check_site.cjs` fails if not).
    A bar's note lists the parts. No pills where there's no build-up (below Triple-A, several seasons added up): those keep the plain bars in the usual order.
  - The Skills bars are shorter to make room for the pills; every other section's are the length they were.

* **Hitter types, a tab on the player's page (Sean, 30 Dec 2026: "group players into archetypes", then "just the section on the player page only (assuming its a tab)", "closest match first, you can add borderline too")**: **Type**, before Similar, hitters only. His type's
  name, the ten closest hitters of it that season (Match = 100 less the average percentile gap on xISO, K%, xBABIP, BB%), and what the type's xwOBA was the next season. Eight types: Complete Sluggers, Power + Contact, Homers + Walks, On-Base, Slash Hitters, Raw Athletes,
  Free Swingers, Contact Only (my names). A page of all eight and a Leaderboard filter were offered and not taken.
  - **How**: k-means on the four skills' percentiles over 3,036 seasons of 300+ PA, 2015-26 less 2020. `HTYPES` in `app.js` holds the eight middles and next-season shares, `hitterType` takes the nearest: nothing in the build. Refit them if xISO or xBABIP is rebuilt.
  - **On the border**: the two nearest middles within 15% of each other (23% of seasons; they kept their type the next year 40% of the time, the rest 53%). The page says so and lists the five closest of the second type.
  - It follows dates and splits; the next-season bar shows on whole MLB seasons only (and counts only men with 300+ PA again). No type below Triple-A or for several seasons added up. A phone leaves out the club column.

* **A hitter's type is matched across every year; minor leaguers with big leaguers (Sean, 30 Dec 2026: "make it so it can match players from different years too", "for minor leaguers can we match them to only big leaguers based on percentiles too")**: the Type tab's 15
  closest (5 of the second type) come from every full MLB season since 2015 (`hist/similar.js`, the Similar tab's file; a hitter's row ends with his xwOBA that season now, with parks and neutral, from `tools/build_similar.py`), each on its own season's percentiles. A
  player as often as he matches, never himself. Under dates or a split, this season's hitters are on the same filter and other years are whole. A Triple-A hitter's percentiles are among his own level's hitters and his matches are all MLB seasons. A phone shortens a long
  first name to its initial.

* **The Type tab is his row, a space, and the similar hitters (Sean, 30 Dec 2026: "I also dont need the commentary on description of them or the like archetype, just the table and next season average thing below")**: gone are the type's name, its
  description and rank, the notes, and the second type's table. The 15 closest are the closest of anyone now, not only of his own type (with no type named, leaving a nearer man out made no sense). The type still decides the next-season bar.
  The space (10px, shaded like the blank columns: "clean like with the other tables") is a `tr.spc`; the table's outer lines are its cells' own (`.typew`) so it is open at both sides.

* **xwOBA Splits, a group of bars on the hitter's page (Sean, 30 Dec 2026: "xwoba vs LHP and vs RHP, so it is easy to see if they are indeed a platoon")**: right under wOBA, each side with its PA. They are the Filters' own numbers for that split, ranked among
  hitters against the same side, on the page's dates and season (`handLive`, `handOf`); hidden under a hand filter and where nothing is tracked. A whole current season reads `hist/hand.js` (`tools/build_hand.cjs`, after `build_home.cjs` every morning, 14 KB), or
  the page would have to fetch the day rows. **A change to the xwOBA formula needs it rebuilt.** Nothing is pulled toward average: 19 PA can read 100th.
* **K% tops Contact and BB% tops Swing Decisions again (Sean, 30 Dec 2026)**, and both stay in Skills.
* **Park what-if: xwOBA (There, vs now) stands before "The park, his side" (Sean, 30 Dec 2026)**.
* **Type tab: All time | his season (Sean, 30 Dec 2026)**: a bar over Similar hitters (`state.htOne`, all time by default, remembered). His season alone keeps the page's dates and split; a minor leaguer gets that year's big leaguers.

* **A new xK% and xBB% for hitters, in Skills and in his xwOBA (Sean, 30 Dec 2026: "review xK% with a bunch of ... critics", then "add that to the skills and make that used in xwoba and same for xbb% and lets put them both next to bb% and k%")**:
  this ends the parts of that morning's entry that took them off. `XH` / `lgRatesH` / `xHOf` in `app.js` = `TW_XH` / `xh_of` in `build_career.py`: **change both**.
  - **xK%** = the league's K% + .84 Whiff% + .65 Called Strike% (strikes seen less swings) + .51 fouls over contact − .14. **xBB%** = the league's BB% − .665 Strike% seen − .126 Swing% + .161 fouls over contact − .02, plus his intentional walks
    as they are (without them, men walked on purpose a lot read 1.2 points low and Alvarez's xwOBA .410 for .423). League = hitters with 20+ PA.
  - **Tests** (seasons held out, 300+ PA, 2015-26; September's fits → these): K% miss 1.71 → 1.24, next season's K% r .802 → .822 (his own .828); BB% miss .98 → .90, next season's BB% .738 → .739 (his own .719).
  - **The three critics (xK%)**: best of all 286 trios; a fourth rate gains .03. About a point of the miss is luck. Two-strike rates get to .63 only by being K% itself (r .99). About half a K% gap repeats; below expected, ~30% of it comes back the
    next season. It reads about a point high on the hitters who walk most.
  - **xwOBA takes the expected ones whole** (his call: "no dont do the blend, do the full xk and xbb"; half and half was live for a few minutes). r with next season's wOBA, his own rates / half / whole: 300+ PA .562 / .562 / .555, 100+ PA .488 / .494 /
    .493; the same season .819 / .811 / .789. Paredes 2022-26 (park-neutral) .340 / .363 / .336 / .348 / .352 → .340 / .356 / .317 / .343 / .339; soft pull hitters' next season 1.1 → .4 points under their xwOBA, hard pull 11.6 → 11.5 (thirds of the pairs).
  - **Page**: Skills = xISO, xBABIP, xK%, xBB%, each with its pill ("show only xk and xbb in the skills"); xwOBA no longer reads his real K% and BB% (nor does xISO); xK% and xBB% open into what they are made of. K% and xK% are the last two bars of Contact, BB% and xBB% of Swing
    Decisions, and Leaderboard columns. Similar and Type still match on his real K% and BB%.

* **xwOBA is a sum of five skills (Sean, 30 Dec 2026: "find ... a way to simplify our model", "essentially ... a siera for hitters", then "ok lets keep it, but lets simplify how everything shows")**: the league's wOBA + 4.9 points for every
  10 of xISO, 5.5 for every 10 of xBABIP, −2.5 a point of xK%, +3.5 a point of xBB% (his intentional walks left out), +3.7 a point of hit by pitch, each against the season's 300+ PA hitters; his parks last. `TW_SUM` in `app.js` and in
  `tools/build_career.py`: **change both** (`window.__xwCheck()`). The nine pieces put together through plate appearances, the GB% term (`TW_GB`) and the window regression are gone; every earlier entry on those is history.
  - **Trimmed**: xHR/FB is EV90 and Pull FB% (no average fly-ball EV); xBABIP is six drivers (no LD Pull%, Oppo%, FB%). **Line drives and Extra power stay**, the two inputs that repeat worst (r .35, .38), because taking them out forecast worse (.549, .546) and he chose to keep them.
  - **Scores** (2015-26 less 2020, park-neutral, before → after): next season's wOBA r .555 → .555 (300+ PA), .493 → .495 (100+); xISO to next season's ISO .672 → .680; the same season's wOBA .789 → .762. The average regular moved 5 points, at most about 23.
  - **Paredes** 2022-26: .340 / .356 / .317 / .343 / .339 → .339 / .345 / .317 / .348 / .341. Next season's lean: soft pull hitters .2 under → 1.0 over, hard pull 11.0 → 11.9 over. No critics were run.
  - The weights are what each skill's real rate is worth in a real wOBA. Fitted to the expected rates instead (k −1.9, bb 4.0, bab 694, iso 456, hbp 5.9; seasons held out) next season's r is .560 at 300+ PA and .494 at 100+: not a clear gain, left alone.
  - **Page**: the xwOBA and wOBA build-ups are the same rows (ISO, BABIP, K%, BB%, Hit by pitch, Parks), the pills beside Skills are those rows, and the xISO build-up is Fly balls, xHR/FB, Extra bases, Everything else, Parks. xISO's drop-down has EV90 in place of EV on FB.

* **xwOBA on his real K% and BB%; hitters' xK% and xBB% are gone again (Sean, 30 Dec 2026: "lets simply just forget the xk and xbb and just use the actuals")**: the five-skill sum above stands, with his own K% and BB% (less his parks' effect) in
  place of the expected ones, in xISO too. Off the site for hitters: the bars and their drop-downs, the Leaderboard columns, the glossary lines, `XH` / `TW_XH`. Skills = xISO, xBABIP, K%, BB% with the pills; K% also closes Contact and BB% Swing
  Decisions. **Pitchers keep xK%, xBB% and Stuff xK%.** He has gone back and forth on this three times in a day: don't re-offer either way.
  - **Scores** (expected → real): next season's wOBA r .555 → .563 (300+ PA), .495 → .492 (100+); the same season .762 → .796.
  - **Paredes** 2022-26 (park-neutral): .339 / .345 / .317 / .348 / .341 → .339 / .353 / .338 / .354 / .355. Next season's lean: soft pull hitters 1.0 → 2.0 points over, hard pull 11.9 → 12.2 over. No critics were run.

* **Skills are the xwOBA tab's build-up, and xwOBA Splits is on the Splits tab (Sean, 31 Dec 2026)**: both groups of bars left the Stats tab (now wOBA, Batted-Ball Quality, Swing Decisions | Contact, Batted-Ball Distribution). The Skills bars
  and their pills replace the xwOBA build-up table, and the wOBA one is gone too (an hour later, his ask). Under the bars, between two lines: the four skills' sum, hit by pitch, his parks, the league's xwOBA, then his (`g.sum` in `pctSvg`, from `skillPts`), every one in the same pill (`pill`): the league's in the middle gray, his in his percentile's color. K% opens into Z-Contact%, O-Contact%, Whiff%, and BB% into Z-Swing% (read from the other end: more swings at strikes, fewer walks) and O-Swing%; all
  four start closed (`PCT_SKILLS`). The group is titled **xwOBA** there (his ask the same evening); "Skills" stays the name on the Similar tab. `pctAlone` draws one group of bars on a tab of its own, flush with the tables. On a computer it is 406px wide, which makes the bars the Stats tab's length (his ask: not stretched). No numbers changed.

* **Stuff xK% rebuilt: neural nets, no count, no hitter, a credit for speed and extension (Sean, 31 Dec 2026: "take a look at the stuff xK% potential improvements, I don't care if it requires some big rebuild", then "try and fix the extra velo and add that
  optional extra")**: league K% + .70 xWhiff% + .40 xCalled Strike% + .35 xFoul% of contact + .20 a mph of fastball + 1.1 a foot of extension, each against the league's. `STK_W` / `STK_X` / `stkExtra` in `app.js` = `stuff_k` in `build_career.py`: **change both**.
  - **The nets** (`train_nets`, `net_inputs`, `net_chance` in `build_data.py`; `M["nets"]` in the models file, plain arrays) took over whiffs and fouls. The count is an input, then averaged over the league's counts; who was swinging too, then set to average.
    Two sets, with the arm angle and spin axis and without for pitches that lack them (2015-19). Inputs held to their .1-99.9% range, fastballs over 97 and 100 have a slope of their own and count more in training. Still 4 groups of pitchers, nobody graded by a net that saw him.
    A models file without `nets` grades with the trees as before. Called strikes stay the tree model's: a count-neutral one was no better for K% and its column sat 8+ points off actual.
  - **Scores** (r with the next season's K%, 2020-26, before → after): 100+ batters .638 → .677, 300+ .638 → .70, first half → second .610 → .652; the same season .752 → .785. 2015-19 .603 → .617. His own K% .686 / .736. **Quote the gain as .02 to .05**: trained on past seasons only it is
    nearer +.02, and it is a starters' gain (relievers' isn't proven). The speed and extension part (+.01) helps the forecast, not the same season.
  - **100+ mph four-seamers** (actual / before / after whiffs): 101-102 33.8 / 31.6 / 33.3, 103+ 42.0 / 33.2 / 35.7 on 250 swings, so the very top still reads low; Duran's 33.6 / 24.8 / 24.9 isn't fixed.
  - Two critics. Also tried: 63 / 31 / 15-leaf trees, stopping on unseen pitchers, no release point, the previous pitch left out, a strikeout-value model, arsenal traits: no better, or picked on the data that scored them.

* **A Mac-shaped icon for the installed app (Sean, 31 Dec 2026)**: Chrome on a Mac shows the manifest's icon as it is, and it was a solid square, red to the corners. The manifest has `icons/app-192.png` / `app-512.png` now: the same drawing cut to a rounded shape with an even
  red ring, on Apple's grid (824 of 1024, clear outside). No `maskable` icon, on purpose. The iPhone reads `icon-180.png` (`apple-touch-icon`), still a full square, since iOS rounds it itself. An installed Mac app needs removing and installing again.

* **The logo is just the ball (Sean, 31 Dec 2026: "actually lets just do option e instead, just the ball")**: a white baseball with navy stitches on the jersey's blue, drawn by `tools/build_icons.cjs` (run by hand; it writes every file in `icons/`). It replaces the batter and ball,
  and section 11's icon notes for this site are history. Passed over: the batter with the checkered bars, the ball with them, his initials, percentile bars.

* **A back arrow beside the ×, and the page buttons close a player's popup (Sean, 31 Dec 2026)**: a Similar, Type or similar-pitches name (`simTo`, the one way from a player to another) puts the page he leaves on `trail`; the arrow (`.pgback`, the ×'s size, on its left)
  goes back one player at a time to the same season, tab, filters and place on the page. On a page opened from the search, which has no ×, it stands alone. The × still closes everything. Home with a player open over home did nothing, since the address didn't change; now a
  header or bottom-bar link to the page under the popup closes it and starts that page at its top.

* **The league average is the first row of the xwOBA build-up (Sean, 31 Dec 2026)**: league average, a line, the four skills, a line, the four skills' sum, hit by pitch, his parks, a line, his xwOBA (`g.sum` in `pctSvg`).

* **His new club without the note, and the club's logo where MLB has no photo (Sean, 31 Dec 2026)**: the bio line's "Signed by … · Dec 1" is gone; the club itself was already the new one (`applyMoves`), and a man without a club reads Free Agent. In the lockout MLB serves one
  home-plate card for everybody on a 40-man roster; `mugBlank` spots it (the file Judge and Ohtani share, or the one a player who doesn't exist gets, by ETag) and `headshot` puts the club's cap logo in the circle (a free agent's last club, a minor leaguer's own club). Real photos
  come back by themselves. The moves come from the twice-monthly check, so a signing can be up to two weeks old.

* **The season table's file is rebuilt with this season's numbers, not after them (31 Dec 2026)**: the page check compares the season table's Stuff xK% and xwOBA with the page's own, but the morning run built `data.js`, published, and only then made
  `hist/career-bb.js`. The retrain's last step was turned down for it (722 of 842 pitchers apart), and every in-season morning would have been. `build_career.py bb` (4 seconds) and `build_topxw.cjs` now run straight after `build_data.py`.

* **The finished Stuff xK% rebuild, checked by two critics (31 Dec 2026)**: from the stored files, r with the next season's K% 2020-25: .634 → .675 (100+ batters), .634 → .696 (300+); own K% .684 / .736. Half the gain is the formula (old models, new weights: .657 / .667). Starters .637 → .697,
  relievers .583 → .605. Known weak spots: 2015-17 whiffs a little worse pitch by pitch and no proven gain before 2020; Single-A lefties 2 to 5 points low (so before the rebuild too); Duran 25.6 against a real 35.6. Called strikes still go by the count, and the notes say so. The Stuff tab's last row is
  "Total vs league" (it holds the row over it).

* **A pitcher's pitches season by season (Sean, 31 Dec 2026: "a year over year and year by year comparison of all the stuff characteristics for his pitches ... like Gerrit Cole, I'd like to see what happened in 2023")**: a **Pitches**
  tab (`renderPitchesTab`): a table a pitch with white space between them, two seasons and their change (any two can be picked) or every season in a list. The parts of a season are in Splits ▸ **Pitches**
  (`pitchSplits`, his word): platoon, home / away, month, 1st / 2nd half, starter / reliever. Each table: the pitch's own xK%, xWhiff%, xCStr%, xFoul% | use | velo, IVB, HB, spin | extension, release height and side, arm angle (2020 on) | actual Whiff%.
  - **Data**: `tools/build_pitches.py` sums the arsenal files into `hist/ps/<id % 256>.js` (finished seasons; `--past` after a rescore) and `hist/pn/` (this season, every morning). The release fields (`rn ex rz rx an aa`) are at the end of `ARS_DAY`;
    a season built before them shows no Release block. Expected rates are on each season's level, like the Stuff tab (`stk_league` in `build_career.py`).
  - **Heat map** ("based on ability to generate more whiffs ... if say lower or higher doesnt really change the impact on whiffs/ks then dont heat map that"): `hist/pitchheat.js`, from `tools/models/pitch_heat.py` (by hand, after a retrain): a number's percentile
    among pitches of its type since 2015, turned so red is the end that goes with strikeouts. A characteristic runs white to gold instead (more of it deeper, no better or worse; his ask of 1 Jan 2027, they were plain for an evening) on a type where a usual step in it isn't worth half a strikeout point, clearly and in both halves of the years, the others held still. The arm angle has its own fit, 2020 on, without release height and side (they say much the same). Four-seamers: speed, ride, spin and a low, flat release; changeups: a high arm.
    The change row has no color. The tab follows the page's hand / park / role filter, not its dates.

* **A third row in his header under a filter: In split (Sean, 1 Jan 2027)**: under the season and Career, the same columns for the dates, last N, side, park or role picked (`splitLine` in `summaryBlock`), off the same numbers as the season table's In Split row, which it has to
  match (`check_site.cjs` compares the two). Its pills rank him among the players on the same filter. "…" while the game-by-game file loads; a dash where there's no number (wins against one side, hits and walks before 2024). The season and Career rows stay whole.

* **The draft room's list stands still; Projections leads with the systems' table (Sean, 1 Jan 2027, a recording: "this weird bump movement thingy")**: a tap on Queue had redrawn the whole room with only the list's first 40 rows, so a list scrolled past them jumped up and came back.
  - A Queue tap on the draft board changes only its button and the Queue count. Every redraw (`mkDraw`, `mkDrawLive`) draws as many rows as he has scrolled to and puts the rows he was looking at back at their height (`mkHoldList`); when one leaves or returns (up for bid, sold) most of the list stands still.
  - **Each view keeps its place** (`box._at`): back from the Queue, another tab or a player's page, the draft board is where he left it ("keeps me where I was"). Another position or search starts at the top, and so does a new draft. `check_site.cjs` watches the list frame by frame.
  - **Projections tab**: the 2027 projections table first, his fantasy projection under it.

* **A hitter's Raw splits (Sean, 1 Jan 2027)**: G, PA | wOBA, xwOBA | K%, Whiff% | BB%, O-Swing% | Barrel%, Bat speed, LD / GB / FB EV (in place of Avg EV) | Popup%, GB%, LD%, FB%, Pull FB%; heat on xwOBA, K%, BB%, bat speed, the EVs and the batted-ball types, the ones he named (fewer popups and grounders are good, as on the bars).

* **Bat speed tested in xISO and xBABIP, left out (1 Jan 2027, his question)**: 2023-26, added to each. 300+ PA: next season's ISO r .676 → .676, BABIP .437 → .427. It helps only part-timers' xISO (100-299 PA, 291 pairs: next ISO .512 → .573, about 7 points a mph).

* **Pinned drafts lead the Mock draft page (Sean, 1 Jan 2027: "add pinned drafts to be the top table and then put these other two below it")**: every draft pinned in History, newest first, in the same table as Your last drafts, which shows the last five that aren't pinned. No pins, no table (`mkHomeBoxes`).

* **The icon's seams run to the ball's edge (Sean, 1 Jan 2027: "more fuller ... I hate how at the ends it is a thin line", B of three)**: eleven pairs of stitches, a bit thicker, the first and last ending at the edge (`tools/build_icons.cjs`).

* **Stats is a phone's first tab and Bio its last (Sean, 1 Jan 2027: "put bio at the end and stats first and always start with stats")**: Stats, Projections, xwOBA … Fantasy, Bio; pitchers the same. A computer's row is unchanged (Stats first, no Bio tab).

* **Settings: Sync is a tab of its own, the color key is at the end of How this page works (Sean, 1 Jan 2027)**: Stat glossary, Appearance, Sync, How this page works. An old `#settings/key` link opens How this page works.

* **Our own projections, "Ours": built and live for an hour, then off the site until they beat every public system in testing (Sean: "can we only publish the projections if we are able to beat every system"; `SHOW_OURS` in `tools/build_fgproj.py`) (Sean, 1 Jan 2027: "come up with our own projections and add them to the projections table ... a projections system that beats all the popular projections models")**: 703 hitters
  and 873 pitchers, in `hist/fgproj-2027.js` from `tools/models/ownproj/` (README there; `python3 tools/build_fgproj.py --ours` puts its stored lines back in, and a normal FanGraphs refresh does too). In the table only: the Mock draft's Proj, Depth charts' tints
  and Bullpens leave it out (`FG_BLEND`). No QS or fWAR. Nobody without a US line in three years (Sato). Winter moves after the run aren't in it: rerun `run.sh` for new clubs.
  - **How**: each rate (K, BB, HBP, HR, singles, doubles, triples) from five years of majors and minors, aged and pulled to average, his parks swapped for his new club's, then the average of a ridge and small trees on the site's Statcast numbers. Playing time counts everyone
    who could have played, zeros too, and who ended last season hurt, so a healthy star's PA / IP run under Steamer's and the league adds up.
  - **Tested** on 2018-26 less 2020, each season from earlier ones only, in Whiffs' scoring (RMSE, wOBA x 100,000): hitters **3597**, Steamer 3644, ZiPS 3652, the average of the public ones 3619. Two critics: only the lead over Marcel is beyond doubt (Steamer p .09, ZiPS .02), 2018 alone
    is most of it, and in 2026 Steamer and ZiPS were better. Pitchers 2018-24: about 4041, Steamer **4031**, ZiPS 4130. Whiffs' 2025-26 pitcher wOBA for the public systems is broken (singles read as zero): never quote it.
  - By stat (ours, Steamer): hitters' K% 387 / 398, BB% 215 / 221, HR 194 / 196, BABIP 378 / 383, PA 146 / 147, R better, RBI level, SB a little better than Steamer and behind ZiPS; pitchers' K% 415 / 421, BB% 244 / 248, HR **192 / 190 (worse)**, earned runs 322 / 321 (worse), batters faced 152 / 157, saves worse, holds and wins better.
  - **So don't claim it beats them all.** Known soft spots: Coors pitchers read about 10 points of wOBA too good, closers' jobs, rookies, foreign leagues. MLB's splits endpoint returns 50 rows unless asked for more (`limit=500`): Colorado's park had read as neutral.

* **Draft positions refreshed (1 Jan 2027, the twice-monthly check)**: NFBC (91 drafts), Fantrax, RT Sports, Steamer, Depth Charts and OOPSY as of that day; nobody in the top 100 moved more than five spots, no new club for anyone. Twelve mock auctions
  still match his room's 2026 prices. Not out yet: ZiPS, THE BAT, ATC, ESPN's 2027 game, and SABR's Lahman file for 2026 (its next release has a new layout, so check `tools/build_awards.py`'s column names).

* **Can our projections beat every public system? No (Sean, 1 Jan 2027: "keep looking with as many agents and critics etc as possible until a final determination that yes we can or no we can't is made")**: `SHOW_OURS` stays False. The bar was written down first (`tools/models/ownproj/v4/lab/PROTOCOL.md`);
  four teams and two critics worked to it, settings chosen on 2016-22. Scores are average misses, x100,000 for rates (ours / best rival), 2018-26 less 2020 unless said.
  - **With spring training lines and Opening Day rosters** (so publishable in late March only): **hitters' wOBA 2025-26 3564.0 against OOPSY's 3563.5**, a tie and so a miss; over eight seasons 3569 / Steamer 3644, but in 2025-26 alone Steamer (3539) and ZiPS (3534) are ahead. **Saves 577 / Steamer 574**.
    Everything else in the bar passes: hitters' K, BB, HR, PA 130.6 / 147.2; pitchers' wOBA 3966 / 4031 (2018-24), ER 3186 / 3208, K 4064 / 4205, BB 2415 / 2480, BF 131.5 / 156.8; homers allowed 1889 / 1897 is a tie since 2024.
  - **Without them (now)**: playing time trails too (2025-26 PA 141.7 / Steamer 139.2, BF 143.1 / ATC 142.1).
  - Checked by critics who didn't build them: both rate models reproduced exactly, no leak. Playing time was only re-scored, not attacked. ATC, THE BAT, OOPSY and Depth Charts have two published seasons: nothing against them is proven either way.
  - **Whiffs' 2025 hitters' wOBA is on weights about .8% larger than ours**: multiply our 2025 score by 1.0083 or it flatters us. Japan / Korea lines (`labJ`) help hitters (mostly Murakami, Okamoto), not pitchers. Averaging the old and new hitters' models did worse.
  - **Don't tune to OOPSY's two seasons.** 2027's results are the next clean test. All the scripts are in `tools/models/ownproj/v4/`; their fetched data isn't (`RUN.txt`).

* **xwOBA is the ball-by-ball model again (Sean, 1 Jan 2027: "ok lets do the pure savant-style batted ball model with directional stuff too / and then after that we'll figure out the projection stuff")**: every ball in play priced by
  exit velocity, launch angle, spray and pull angle and sprint speed (`xwoba_dir`), his strikeouts, walks and hit by pitch as they happened, everywhere. **xISO (`dxslg` − `dxba`) and xBABIP come off it too**, so the page tells one story. Each of xwOBA, xBA, xSLG and
  xBABIP is moved so a season's league averages its real one. `V()` / `dirInfo` in `app.js` = `dir_scales` / `dir_of` in `tools/build_career.py`: **change both** (`window.__xwCheck()`; `check_site.cjs` fails on a difference). This ends the five-skill entries of 30 Dec.
  - **Scores**, 2015-26 less 2020, five skills → this: same season's wOBA r .796 → **.890**; next season's .563 → **.522** (300+ PA), .492 → .445 (100+). It describes the season better and forecasts worse; he was told, and wants forecasting done by a projection of its own.
  - **Paredes** 2022-26 (each season's own scale): .339 / .353 / .338 / .354 / .355 → .331 / .352 / .349 / .357 / .355. Next season's lean: soft pull hitters 2.8 over → **1.7 points under**, hard pull 12.2 → 15.4 over. Kurtz 2025 / 26: .351 / .350 → .371 / .357. Most moved in 2026: Conine +38, Alonso +37,
    Crow-Armstrong +31; Marte −35, Ramírez −31, W. Contreras −30.
  - **The five-skill xwOBA stays underneath** (`talentOf`, `talent_of`; `window.__skills()`), for the projections; nothing prints it. The Park what-if adds the park's effect on those skills to his xwOBA.
  - **Build-up** (`DIR_W`, `skillPts`): league average, the four skills, hit by pitch, **Everything else** (what the five don't explain: half under 3 points, nine in ten under 8), his xwOBA.
  - **Gone**: With his parks / Park-neutral (the contact part has no park in it), the "xwOBA neutral" column, the xISO and BABIP build-up tables (their by-season tables stay), and xBABIP below Triple-A, where nothing is tracked. xHR/FB is still the skills number.
  - Hitter types refitted on the new xISO and xBABIP (`HTYPES`; same eight names). Similar hitters, home, topxw, hand and lg files rebuilt.
  - Found on the way: the page check didn't notice a folded section that had failed ("Nothing to show here"). It does now.

* **Back to the five-skill xwOBA (Sean, 1 Jan 2027: "go back to the better xwoba model we had prior to the ball by ball model")**: the entry above was live for a few hours and is history. Everything is as on 31 December: `TW_SUM` on his own K% and BB%, xISO
  and xBABIP from their drivers, the With his parks / Park-neutral switch, the xwOBA neutral column, the xISO and BABIP build-up tables, `HTYPES`. Paredes 2022-26 (park-neutral) .339 / .353 / .338 / .354 / .355, soft pull hitters 2.8 points over. Kept from it: the page check fails on an
  empty folded section, and `git show 375da63c` has the ball-by-ball version. `vsrc`'s suffix is `-3`.
  - **Measured while talking it through** (2026, one standard deviation of each input, in xwOBA points): K% 20, EV90 12, BB% 9, extra bases 7, popups 6, speed 6, flies 6, LD% 4, grounder EV 3, LD EV 3, pulled grounders 3, Pull FB% 1. Average fly-ball EV counts only through extra bases, about 1 point a mph.
  - **EV90 against fly-ball EV**: first half → second half (2,410 pairs, 150+ PA each) repeats .89 / .71, HR/FB .61 / .56. Fly-ball EV added to the sum: next season r .562 → .567, 95% range of the gain −.001 to +.011, better in 6 of 9 seasons. Not proven; a candidate for the projections.

* **Average fly-ball EV is back in xHR/FB, on top of EV90 (Sean, 1 Jan 2027: "ok lets add it then and put it live")**: `TW_HF` and `XHRFB.e` in `app.js`, `TW_HF` in `tools/build_career.py`: +0.4 points of HR/FB a mph over the league's, beside EV90's 2.0 and Pull FB%. So it is in xISO and xwOBA too, and
  under xISO's bar. Without a fly-ball EV both fall back to the barrel fits.
  - **Scores** (2015-26 less 2020, park-neutral; before → after, 95% range of the gain): next season's ISO r .6824 → .6841 (−.0003 to +.0036), wOBA .5629 → .5662 (+.0006 to +.0058); first half → second half ISO .6149 → .6179 (+.0007 to +.0054), wOBA .4284 → .4353 (+.0043 to +.0098, 11 of 11 seasons).
    In place of EV90 it is worse everywhere. The weight was picked on the same seasons; picking it on the others gives the same gain.
  - **Paredes** 2022-26 (park-neutral): .339 / .353 / .338 / .354 / .355 → .338 / .352 / .334 / .350 / .353. Next season's lean: soft pull hitters .7 → 2.2 points under, hard pull 5.6 → 7.2 over (thirds of the pairs). No critics were run.
  - **Pull FB% stays as it is**: without it overall r is level (.5629 / .5613), but the 86 seasons it helps (the Paredes kind) go from 2 to 7 points under and their ISO from 1 to 12. The 65 it costs (Torres, Xavier Edwards) read 11 points of ISO low with it. Dropping only the mark-down for hitters who rarely pull changed nothing overall.

* **Line-drive rate counts half as much in xBABIP (Sean, 1 Jan 2027: "ok lets do half weight")**: `XBAB.ld` / `TW_XBAB` 2.24 → **1.12**. It repeats at r .35 from season to season, far under the other five drivers (.66 to .95).
  - **Scores** (2015-26 less 2020, park-neutral; before → after, 95% range of the gain): next season's BABIP r .467 → .479 (+.004 to +.019), second half's .339 → .363 (+.015 to +.032); wOBA next season .566 → .565 (−.005 to +.001), second half
    .435 → .440 (+.002 to +.008, 8 of 11 seasons); the same season's wOBA .801 → .791.
  - **Paredes** 2022-26: .338 / .352 / .334 / .350 / .353 → .343 / .351 / .333 / .349 / .350. Next season's lean: soft pull hitters 2.2 → 1.9 points under, hard pull 7.2 → 8.0 over. The average regular moved 1.6 points, at most 6. No critics were run.
  - **Also tested**: gone altogether (next season's wOBA .561, same season .781); a quarter; Sweet-Spot% or Oppo% in its place (no better for wOBA); his last three years of LD% (the best by a hair, .566 to .568, but a season's number would lean on other seasons: one for the projections).
    Grounder EV at a lower weight helps xBABIP and not xwOBA.

* **The xwOBA of the morning of 30 December is back (Sean, 1 Jan 2027: "go back to the xwoba model that doesnt involve the "four skills"", then "lets do a with half real half expected")**: his plate appearances played out from K%, BB%, intentional walks, HBP,
  fly balls, xHR/FB, Extra power, xBABIP and the GB% lean, scaled to the season's wOBA; K% and BB% are half his own and half the rate his swings say (`TW_ACT`, `TW_XK`, `TW_XBB`). xISO, xSLG and xBABIP (nine drivers, `ld` 2.24) are that day's too, so that day's fly-ball and line-drive
  changes and `TW_SUM` are history, and so are the 30 Dec - 1 Jan entries on them. `talentCore` / `twRaw` in `app.js` = `talent_of` / `tw_raw` in `build_career.py`: change both. Every stored hitter season equals that day's file (commit fcd8821d).
  - **Scores** (2015-26 less 2020, park-neutral; five skills → this, 95% range of the gain): same season's wOBA r .791 → .816 (proven), next season .564 → .574 (−.001 to +.020), second half .440 → .436 (−.015 to +.006). With his real K% and BB% alone: .819 / .562 / .426.
  - **Paredes** 2022-26: .343 / .351 / .333 / .349 / .350 → .344 / .368 / .336 / .353 / .352. Next season's lean: soft pull hitters 1.9 → 1.6 points under, hard pull 8.0 → 4.5 over.
  - **xwOBA tab**: the step-by-step table, the plain Skills bars under it (no pills), the park what-if, and a Strikeouts and walks section among the folds. The wOBA table stays off, and the Leaderboard has no xK% / xBB% for hitters.

* **Skills are back on Stats with xK% and xBB%, xwOBA splits for every season, and five things off (Sean, 2 Jan 2027)**:
  - **Skills** (xISO, xBABIP, xK%, xBB%) is the last group of bars, after Batted-Ball Distribution; xK% and xBB% open into what is under them. His real K% and BB% still close Contact and Swing Decisions.
  - **Off the site**: a hitter's Batted balls tab and the xwOBA build-up table ("unnecessary too"); a pitcher's SIERA and xK% / xBB% tabs. The xwOBA tab is the park what-if and its four folds. An old tab saved on a device opens Stats.
  - **xwOBA splits by season**, under the two bars on Splits: each season's PA and xwOBA vs LHP and RHP, heat by that season's percentile among hitters against the same side, wOBA on this season's scale, whole seasons whatever the filters.
    Finished seasons are `hist/handy.js` (456 KB, loaded on that tab only; `tools/build_hand.cjs` makes it again when a season joins `hist/`, `--past` after a rescore). **A change to the xwOBA formula needs `--past` too.**
  - **The xwOBA model stays as it is** (his word). Tested that week against some 70 variants and 11 models with no groups at all (ridge and trees on every stat): next season r .574 for this one, .525 to .573 for those; none reliably better, and they rate soft pull hitters 3 to 6 points low.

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
