# 2027 Draft Board

Fantasy baseball draft rankings built on 2026 Statcast skill percentiles.

**Home** — `index.html#home` (the default route and the wordmark's link): every page on the site as a card,
in three groups — Draft day, Look things up, Set up. The header carries **Home**, a **Fantasy**
menu (Rankings, Draft board, Eligibility, Fantasy leaderboard, Fantasy trending, Scoring settings), a **Leaderboards** menu
(Leaderboard, Trending Players), **Compare** and a **More** menu (Appearance, Colour key, Stat glossary, How this page
works, the layout switch — made in `app.js`, filled by `renderChrome`); `NAV_GROUPS` in `app.js` holds the three
menus and `HOME_SECS` the home page's cards. Since the minimal pass (29 Sep 2026) the header's pages are plain words with the
current one underlined, and the home page opens on one line (games through / updated) — no title, search or page buttons of
its own, the header has them.

**Postseason and spring training on a card** (30 Sep 2026): the title's "MLB ▾" also offers **MLB PS** (postseason) and **MLB ST**
(spring training) for the years he has them. Those percentiles compare his October / spring numbers with that year's
regular-season qualifiers, so a 99 means "as good as a top-1% regular season"; the sample line shows how few PA it is.
This October's postseason rebuilds every morning.

**Weights and heat colours** (30 Sep 2026): the fonts are unchanged (the Font Studio comparison kept them). Nothing is bold except the digits in the
percentile bubbles. Every heat-mapped
cell uses the percentile bars' colour scale, and the sorted column is filled with its full colour.

**The minimal pass, seventh round** (30 Sep 2026): thinner 1px frames and grey section rules; the header search shows your 5 most
recent players when tapped empty; press and hold a column name for its definition and league middle; filters in effect show as
chips with × on the card; swipe a card down to close it on a phone; home is the leaders and your starred players, with
"Leaderboard →" and each leader list's name opening its full list. The tables keep
their old format (two-line list rows, numbered pages, every game in Game Logs).

**The minimal pass, eighth round** (30 Sep 2026): Rankings and the Draft board look like the Leaderboard (Filters in the blue
bar, no white card); Fantasy's Leaderboard and Trending keep just the page picker and Filters in the blue bar, with scoring,
season, hitters / pitchers and position inside Filters; the Stuff+ board has the pale table header; a card shows "2026 ▾" with
team, positions, bats and age on the same line, and the level only when there's another one to pick; no Share; the Filters
dropdown ends in a single Clear link; the home page's date line is small and grey.

**Desktop lists** (30 Sep 2026): on a computer the Leaderboard and Trending have no white card; the Filters button sits in the
blue bar with the page numbers and the table fills the space. The Stuff+ board, League Trends, Call-up Watch and the Weekly Planner
drop their boxes the same way, with their filters over the table. The Leaderboard and Trending sit centred, with the
same space under the header as above the bottom of the screen, on a phone too; on a phone Filters is in the blue bar too and the white card is gone.

**Card scrolling on a computer** (30 Sep 2026): the percentile charts show at full height and the tabs (Season Stats, Game
Logs…) sit under them; scroll the card to reach them, as on a phone.

**Base Running** (30 Sep 2026): a hitter card's last section is Sprint Speed (Baseball Savant), SB, SB attempts and SB%
(official), each with its percentile among 300+ PA hitters; full season only. They are Leaderboard / Compare columns too.

**The minimal pass, sixth round** (30 Sep 2026): on a card, Filters looks like the Hitting / Pitching switch and sits beside it
at the end of the PA · G line (the band is a row shorter), the info line has no season, tapping a bar explains the stat with the league middle and last season.

**The minimal pass, third round** (29 Sep 2026): rows say positions · PA under the name; rate cells have no % (the column
header does); the Leaderboard opens on eight stats (Filters ▸ Stats adds more); the card's line is PA · G (IP · G / GS); home has
no "Every page" tiles; Rankings is one toolbar row; Fantasy's positions are a pill and its search is under Filters; panel
section names are small grey labels.

**The minimal pass, second round** (29 Sep 2026): nothing is set in capitals by the stylesheet (team codes are still
capitals, they're data); buttons and headings are semibold; the background swirl is gone since 30 Sep 2026 — pages sit on a plain pale
tint of the scheme (`--ground`), set in Barlow Condensed headings and Source Sans 3 text, and the card's percentile bars
are the slimmer bar-and-bubble from the Percentile Bar Studio page; minimal pass 4 the same day: no initials tile, no "full
season" note, the card's tabs right under its charts on a desktop, tab headings in the title's type, no summary line on the
Leaderboard, the season on a row only in a span, Per page in Filters, Fantasy's note behind its link, the data's date in the
More menu, and the sorted column as a light tint; the list toolbar is two buttons — position and **Filters**, which
opens one dropdown with Filters / Stats / Splits / Dates / Table format as tabs across its top (`GRP_TABS`, `grpTabs()`;
Splits only on the Leaderboard). The dropdown is one fixed size whatever the tab (560px, less if the window is short): the
tab row and the Done / Cancel row stay put and the middle scrolls. Filters holds the name / team, the season row (One season
/ Multiple seasons first, so it never moves) and Sort by with the minimum PA / IP beside it; Table format opens on the column
order — one stat a line, drag by the grip or ↑ ↓, "Gap after" for a dividing line, × to drop it (Sean, 30 Sep 2026); rows are
~38px on a desktop and a phone's second line is just the team; nothing sits under the table
(its links are in More). On a card, the bottom tabs (still outlined buttons, picked one light blue — flat underlined words and a
pager without its pale-blue strip were tried and taken back the same night) are Compare · Season Stats · Stuff
(pitchers) · Game Logs · Fantasy · Mix (hitters) / **More** (pitchers: nERA, uERA, as a small row under the strip; `state.pbsub`)
— Spreadsheet Stats, Rolling and the hitters' BABIP tab came off the strip on 30 Sep 2026; Game Logs has a Regular season /
Postseason switch over the log (the only place postseason shows; spring training shows nowhere — Sean, 30 Sep 2026) for the years he has those games (`renderGameLogs`; the card stays on its
season, the chips rank against that year's regular season); the Poor / Average / Great
scale heads the first chart only; the no-photo initials are plain, the season picker is a word with a small ▾, the × a plain
mark.

The two menus work like Baseball Savant's: the opener is a `<button>` that only opens the menu — it is never
a page and never changes its label — and the pages are plain `<a>` links in a `.modemenu` list, with the open
one marked `aria-current` inside the menu while the opener's tab stays highlighted in the bar. `navMenus()`
opens on hover where there is a mouse (`(hover: hover) and (pointer: fine)`) and on a tap where there isn't,
closes on outside click / Escape / navigation / resize, and places the list with `position: fixed` (measured
from the opener) so the mobile nav's own sideways scroll can't clip it.

Views on one data set:

- **Rankings ordered by Steamer** (1 Nov 2026): Rankings and Draft mode open in each player's Steamer 2027 projected fantasy points
  under the scoring preset in use (`hist/proj-2027.js`, `tools/build_offseason.py proj`); anyone Steamer doesn't project sits under them.
- **Rankings** — `index.html#rankings`: a tier board, not a stat table (16 Oct 2026): one column per
  tier across the page, each row just the rank, the name and his position eligibility, Not tiered under
  the columns (the first 48, then Show all). Edit rankings: drag a name into a tier or between tiers, tick
  names for Move… / Untier, rename a tier with ✎, remove it with ×, + Add tier (drop a name on it for a
  new tier). One list per tab, saved in the browser; save named sets, load them back, export/import as
  text. The Leaderboard keeps every stat column. A phone stacks the tiers and lists the pool in one column.
- **Draft** — `draft.html` (or `index.html#draft`): the same board; tap a name to mark him drafted (tap
  again to undo) and he's struck through where he stands; drafted players are remembered in the browser (localStorage)
  with Undo / Show drafted / Reset. Order: big board, your working rankings, or any saved set (tiers shown).
- **Explore** — `index.html#explore`: any player, any season (see below); date windows for the current season.
- **Compare** — `index.html#compare`: up to four players side by side, each with its own season.
- **Eligibility** — `index.html#eligibility`: positions you've added from player cards, with removal.

Eligibility: hitters 20+ games at a position; pitchers SP with 25+ IP as a starter, RP with 25+ IP
in relief (both possible), full-season stats either way. `ESPN` constants in `app.js`.

Open `index.html` directly in a browser — no server or build step needed.

Pitcher tabs: **Rank vs** measures everyone on the tab against the starter pool, reliever
pool, or all pitchers.

**Percentile bars** are the site's own, styled after Baseball Savant's: a 24px bar filled from the left to the
percentile over a pale remainder (`--pctrack`), a white-ringed circle carrying the number at the end of the
fill, a faint halfway tick and a dashed rule (`--pctrule`) between rows, with the stat labels right-aligned
into the bars. The ramp is Savant's: `--lo` #325aa1 through a solid `--mid` #b3b3b3 to `--hi` #d22d49.
`--bub` on `.track` is the circle's diameter (30px, 26px on the phone and for fold-out rows) and the fill
and the circle share `bubLeft()` in `app.js`, so the circle always sits exactly at the fill's end and a 0 or
a 100 still lands on the bar instead of hanging off it.

**Hitter cards** show grouped percentile meters — Outcomes (wOBA and xwOBA side by side, with xBA / xSLG
folded out under xwOBA — all three the directional model's), Batted-ball quality
(Avg EV and Barrel%, with Hard-Hit%, Sweet-Spot%, 90th% / max EV and bat speed folded out under
Barrel%), Swing decisions, Contact, Batted-ball distribution (Air% and Pull Air%, with FB% / LD% /
Popup% / GB% under Air%) — all recomputed for the active date window (`evs` per-day lists feed
90th% / max EV). The groups and the fold-outs are `HITTER_CARD` / `HITTER_SUB` in `build_data.py`
(`PITCHER_CARD` / `PITCHER_SUB` for pitchers); everything in either list stays available as a
table column.

**Pitcher cards** are grouped the same way — Whiffs and strikes, Swing & miss (K%, Whiff%, CSW%), Zone & chase
(BB%, Strike% with Zone% / O-Swing% under it), Results (K-BB%, ERA), **Batted ball** (GB%, Popup%), **Process score**
(WSGP) and Stuff (fastball velo, extension), with **Expected & contact** folded away below the card: u(K-BB%), uERA, luck-neutral
ERA, SIERA, FIP, Avg EV, Hard-Hit% and Barrel%. Groups named in `meta.pitcherCardFold` ride below as a fold-out instead of in a column.

**uK% and uBB%** are what his process rates say the strikeout and walk rates should be, and they are what uERA is
built on. uK% (since 28 Sep 2026) is the strikeout rate pitchers with his process have historically had: the league's K% moved
by his Whiff% (+0.90 a point), Strike% (+0.89), Swing% (−0.52), Z-Contact% (−0.16), Chase% (−0.10) and Zone% (+0.05)
each against the league's, fitted over every 100+ BF pitcher-season 2015-2026 — within ~2.0 K% points of an established
pitcher's real K% (the old Whiff% + Strike% formula: 2.2), steady weights season to season, no overfitting. uBB% (since 28 Sep 2026) is the walk rate
pitchers with his process have historically had: the league's BB% moved by how far his Strike%, Zone%, Chase%, Swing%,
Z-Contact% and Whiff% each sit from the league's, weights fitted over every 100+ BF pitcher-season 2015-2026. It lands
within ~1.5 points of a pitcher's real BB% (the old Strike%-percentile match: 1.7) and predicts next season's BB% better
than his own BB% does. Double-A and most of Single-A lack Chase% / Z-Contact% and use a four-rate version. Both are ordinary card metrics (`uk`, `ubb`) alongside u(K-BB%)
and uERA, so they can sit on any table.

**xSkills** (4 Oct 2026): the pitcher card's second section — the Pitching+ model's expected whiff rate, his Strike% and the Mix wOBA his
expected mix implies, the xRating's three inputs, right under Skills.

**As a starter** (4 Oct 2026): a reliever's Pitching+ tab says what his expected whiff rate, Pitching+ and velocity would read in the
rotation, from every reliever who became a starter 2015-26 (the role gives a reliever about a whiff point, 4-7 Pitching+ and half a mile an
hour, more the better his numbers), plus his xRating placed among starters. xRating is the first column after the Rating on every pitcher list.

**All as SP** (4 Oct 2026): a pitcher who both started and relieved has a fourth Role option in his card's Filters. It keeps every inning but
reads the days he relieved as a starter — their expected whiff, ground-ball and popup rates moved by the same reliever-to-starter effect — so
xWhiff / xGB / xPU (the Pitching+ table and xSkills), Mix xwOBA, xRating and the whiff check are what the whole season says about him in the
rotation. His actual rates, Pitching+ and the start days are untouched.

**Zone & Chase = the walk formula** (4 Oct 2026): the pitcher card's Zone & Chase section is BB%, Strike%, 1st-pitch Strike% and 3-ball
Strike% — the three rates that together explain 82% of the spread in BB% (Strike% alone 58%; Zone% and Chase% add nothing once Strike% is
known, and stay as fold-outs and columns). At the same Strike% a high-whiff pitcher walks more: his strikes bunch in two-strike counts and his
plate appearances run to three balls, where the 3-ball strike rate decides ball four. **xBB%** sits right under BB%: the walk rate those
three rates say he should have, from the same fit, usually within about a point of the real one.
The pitcher card's columns (4 Oct 2026): Skills · xSkills · Results · Swing & Miss on the left, Zone & Chase · Batted Ball · Stuff
(fastball velo and extension only; the Pitching+ grades are on their own tab) on the right.
Skills reads xK%, xBB% and Mix wOBA (Whiff% and Strike% show in the sections below), and the **Rating** is those three percentiles weighted 55 / 35 / 10. The **xRating** is the same with the whiff side and the mix taken from
his stuff instead of his results: **Pitching+ xK%** (xK% run on the Pitching+ model's expected whiff rate and the stuff model's expected foul
rate, as the Pitching+ tab shows them), xBB% and Mix xwOBA, 55 / 35 / 10. A Rating well above the xRating has run on whiffs or balls in play the stuff
didn't earn; the gap between K% and Pitching+ xK% is the one that predicts next year's strikeouts moving. Swing & Miss shows K%, xK%, Whiff%, then Called Strike%, SwStr% and Foul% per pitch — the three
strikes that keep a plate appearance alive, which is how xK% reads them. **xK%** (4 Oct 2026) is the
strikeout rate his rates say he should have: a fit over every 100+ BF pitcher-season since 2020 on his whiff, called-strike and swinging-strike
rates, Strike%, swing and contact rates, the count-state strike rates, batted-ball mix, velocity, extension, the
Pitching+ grades and the expected whiff rates, each against the league's — within about a point of the real K%. Two-strike Whiff% is an input (taken out for a morning on 5 Oct 2026 and put back the same day): xK% is the same-season read, and Whiff% − xK% on the card is the forward one. A pitcher above it
turns his whiffs and strikes into strikeouts better than most; one below it, worse. **Foul%** (4 Oct 2026) is the input that closed the gap:
the share of his pitches fouled off. Contact that goes foul keeps the strikeout alive, a ball in play ends the plate appearance, and with it in
the fit K% is explained to within half a point — Skenes' extra strikeouts (21% fouls) and Phillips' missing ones (14-15%) are both accounted
for. Foul% is a Leaderboard column under Plate discipline. The Pitching+ tab's whiff check stays the luck read.

**xRating** (4 Oct 2026): the Rating's weights with the Pitching+ model's expected whiff rate and the Mix wOBA its expected mix implies in
place of his actual ones — what his pitches and spots say the Rating should be. On the Pitching+ tab beside the Rating and a Leaderboard /
Compare column with Mix xwOBA. Steadier year to year than the Rating; about half of a gap between the two closes the next season.

**nERA in uERA's place** (4 Oct 2026): the card's band, its tab strip (Pitching+ · nERA), Season Stats' last column, the home page's
pitcher lists and the Leaderboard's Standard set all read the luck-neutral ERA instead of uERA.

**The pitcher side's round trip** (15 Oct 2026): after a model audit Sean asked for a skill-only pitcher side (pERA the headline, a p(K-BB)%
Rating, the card and lists on pK% / pBB% / the expected rates — PR #633), then for the old stats back with the skill set as the card's second side
(PR #634), then for everything exactly as it was ("get rid of the p stuff and just bring back the stuff vs raw and bring back everything I had you
eliminate"). The site is as it was before #633: nERA the headline, the Whiff% / xBB% Rating, the Raw ▾ / Stuff ▾ dropdown, every list and tab. The
audit's numbers are in CLAUDE.md §8 for the record.

**Simpler cards** (4 Oct 2026, later): the pERA tab, the Pitching uERA box and both Game Logs tabs came off the cards; the Pitching+
tab is the per-pitch table (expected whiffs, ground balls and popups against actual) and the whiff check, and the Leaderboard's Projected
columns are pWhiff%, pGB%, pPU% and Whiff vs proj. Home's pitcher lists are by uERA.

**One Pitching+** (4 Oct 2026). Stuff+ and Pitching+ are no longer shown apart: the card, the board (Leaders header "Pitching+"), the
Game Logs and the Leaderboard carry one grade — the pitch graded on what it does and where it was thrown, against its own type — with
Whiff+ and Batted-ball+ as its halves and Location+ as what the spots add. The Pitching+ tab's sub-head still says what the stuff alone
grades. Under its table sits the **whiff check**: his Whiff% against the model's expected whiff rate on his swings (the All pitches row), with a
verdict — 2+ points over, "Likely to regress" (2020-26: 77% of such pitchers lost whiffs the next year, 2.2 points on average; 4+ over,
every one, 3.9); 2+ under, "Likely to improve" (73% gained, +1.5); else "In line". It's also a Leaderboard / Compare column, *Whiff vs
exp.* (a minus is upside), beside xWhiff%, xGB% and xPU%, the model's expected rates. The pitcher card's first section is **Skills** — Whiff%, Strike% and **Mix wOBA**, the Rating's three inputs (the league's wOBA per ball in
play for the mix he allows; Mix ERA is a column only now).

**Rating** (the pitchers' headline score, 4 Oct 2026) is Whiff% 55, Strike% 30 and Mix wOBA 15 over percentiles — whiffs, strikes and
the batted-ball mix as one number, Sean's weights (a backtest had put the four rates at 50 / 20 / 20 / 10 against the next season's
fantasy points (it was a plain average of Whiff%
and Strike%; Chase% and SwStr% were tested and added nothing).

**WSGP** is the average of a pitcher's Whiff%, Strike%, GB% and Popup% **percentiles** — the four rates that belong
to him before a fielder touches the ball or a run scores. Like u(K-BB%) and uERA it is pool-derived, not a rate on
`V(p).m`: `pool()` averages the four percentile arrays into `stats.wsgp`, percentiles *that* for the bar, and keeps
`sorted.wsgp` so `placeIn()` can put a pitcher under the minimum on the same scale; `metricValue()` reads it off the
stats object. So every split, date range and past season ranks him inside that window's own pool. 50 is an average
pitcher in all four; the bar can sit well above the number itself, because being good at all four at once is rarer
than any one of them (Skubal: 92 / 96 / 70 / 41 → 74.8, which is the 98th percentile).

**The two fold-out tables under a pitcher card** — *Underlying K% and BB%* (which carries uERA) and *Batted-ball
luck* — are drawn as proper tables: a `.tblcard` wrapper with a tinted `.tblhead` strip carrying the one number the
table is about (uERA with its percentile, or luck-neutral ERA) beside the real ERA and a verdict chip, then the
Leaderboard's own table below it: the wrapper carries the `board` class, so it inherits the board's shell and its
theming, the head is the same `--band` / `--band-ink` bar over a `--accent-2` rule, rows stripe on `--stripe` with
`--hair` dividers, and a `<colgroup>` fixes every column's width the way the board's grid rows are fixed. The table
is only as wide as those columns (`table { width: auto }` under a `width: max-content` wrapper — with `width: 100%`
the wrapper's max-content resolves to the whole card), rows are tight, and the per-row captions live in the note
under the table rather than inside a cell. Every cell is outlined (`--hair` in the body, `--accent-2` in the head),
every value and heading is centred, and the label column has its own heading (Stat / Type) — `.tblcard td.l` has to
restate the centring because the older `.luck td.l` left-align outranks the element selector. A head strip is
`width: 0; min-width: 100%` so it stretches to its table without ever widening the card past it.

Under the uERA table, after a gap, sits a second small table (`renderBBMix`): the batted-ball mix uERA actually
prices — his GB / LD / FB / Popup shares with percentiles, beside a **uERA uses** column showing the same mix after
the league line-drive/fly-ball re-split. It isn't a table: each row is a
label, a small percentile bar (`minibar()` — the card's `pctStyle` / `bubLeft` maths in a 20px track) and the rate
uERA uses, and `.uerarow` floats the whole column to the right of the uERA table. GB% and Popup% take their
percentiles off the card's own stats object; the line-drive and fly-ball bars rank the rates uERA *uses*, i.e. his
air-ball rate cut at the league's split, computed across the same pool once and cached on `pool().sorted.eld` /
`.efb` — so those two bars are deliberately the same number. The
expected column is `--accent-2-text` and every diff is a squared `.chip2` pill (blue = results beat the process,
red = they trail it, grey = level). All of it comes from
the theme tokens, so it recolours with the scheme like the rest of the tables. uERA's own recipe is spelled out in
the note under the table: his ground-ball and popup shares as they are, the air balls that are left split into line
drives and fly balls at the league's rate, every ball in play worth the league's average for its type.

**One expected model.** Statcast's xwOBA left the site on 24 Sep 2026 ("get rid of statcast xwoba completely"):
`xwd` (labelled **xwOBA**), `dxba` (**xBA**) and `dxslg` (**xSLG**) are the directional model's, and the `xwoba` key the
hitter Score, the sort menu and the row bubbles use is the same number. The build still writes Savant's `xws` row and
its xBA / xSLG fold-out into `data.js`; `app.js` drops them at load and relabels the three. Statcast's xBA / xSLG are
used only to stand in, under those names, for an MLB season not yet rescored for the directional ones.

**Comparing a card.** **Compare** on a card's filter row turns the card into a comparison and nothing else: two
columns of percentile bars for the same player. While it is open the **Splits & dates** button becomes **Set up
comparison**, whose popup holds everything — one box per side with **season** (any season he played, MLB or minors),
**split** (All, vs LHP / vs RHP, Home, Away, or a handedness and a venue together) and a **date range** (from / to,
blank meaning the season's first or last game), plus a tick list of which stats belong on the grid (shared with the
Compare page's `state.cmpCols`). Each column on the card is headed by what that side is and the plate appearances or
innings it covers, and those heading boxes freeze under the card's own pinned plate while the bars scroll
(`--cardtop-h`, measured after every render and re-measured by a ResizeObserver on the card top). The rows are
condensed, the bars stop at 236px on a desktop, and each value sits right beside its own bar in full-strength ink. So vs LHP against vs RHP, August against September, or 2026
against 2025 are all the same three clicks, on either side. `cmpSideData()` reads the player inside
`withDataset` / `withWindow` / `withSplit`, so each column is ranked against its own season's qualifiers on their
numbers in the same split and range; `renderCmpGrid()` draws Savant's side-by-side layout with the stat labels down
the left, using the same `.cgrid` as the Compare page. Changing a column's season clears its date range, since a
range belongs to the season it was set in. Every group is in the grid, including the ones that normally fold away
below the card. **Close comparison** goes back to the card.

**Hitters** rank by xwOBA, and xwOBA is the directional model: the spray-angle model in
`../model-workspace/v3_dir.joblib` (exit velocity, launch angle, spray and pull angle, the batter's sprint speed), so
where he hit the ball counts. There is no Statcast option any more — the Expected stats switch and `state.xmodel`
are gone.

The model scales its predictions by the league's mean wOBA on contact, and its own average prediction isn't
exactly 1, so a raw season of dxwOBA lands a few points off the real scale (+.009 in 2026, −.007 in 2015).
`dirInfo()` re-anchors each dataset with one factor — league wOBA over league dxwOBA, PA-weighted across every
hitter in the file (2026: ×0.981) — applied to the season number and to every window and split alike. It is a
single positive multiplier, so orderings and percentiles are identical either way; only the level moves.
The same function also notices a file whose `xwoba_dir` is simply its `wOBA` for everybody — an untracked minor-league
level (Double-A, High-A), where the model has nothing to score — and reports no directional numbers at all rather than
passing wOBA off as dxwOBA. Triple-A runs the model (since 30 Sep 2026), with sprint speed left blank.

**Models in use: the pre-monotonic fit.** A cloud retrain on 30 Sep 2026 with "harder is never worse" (the prediction may
only rise with exit velocity) tracked actual wOBA worse — 300+ PA hitters 2015-2025, same season r .818 / r² .670 against the
previous models' .854 / .730, next season's wOBA a tie at r .446 (his own wOBA: .484) — so the previous models were put back
the same evening (Actions → Retrain models with `restore: models-prev-20260930-1634`) and every season rescored.

On the 2026 board, dxwOBA tracks wOBA far more closely than Statcast's does (r .862 against .798 among
qualifiers, and .860 against .777 for the top third by Pull Air%), while Statcast's is a shade better at
predicting *next* season's wOBA (pooled r .522 against .503 over 2023→24, 24→25 and 25→26).

It comes from the day rows (`dnum` / `wden`), so windows, splits, the trending spans, the percentile pools, the
board order and card comparisons all use it. It is blank in the minors — `build_milb.py` stubs the xwOBA model out
there (it needs MLB sprint speeds) — so `wobaHead()` hands the hitters' headline and rank to wOBA, the Leaderboard
drops its own wOBA column so it isn't shown twice, and the player page has no xwOBA row. The directional xBA / xSLG
models do run in the minors (sprint speed missing), so Triple-A and the tracked A parks show them; BA and SLG stand
in where nothing is tracked (AA). The hitter lists don't offer xwOBA as a column or a sort of its own (`HEAD_DUP`):
the headline column already is it. Season files also carry the plain `xwoba_dir` per player.

**dxBA and dxSLG** (`model-workspace/model_bs.py` -> `v3_ba.joblib`, `v3_slg.joblib`) are the same recipe with
the other two targets a batted ball can have: whether it goes for a hit, and how many bases. Same six features,
same 3-year recency half-life, same era-neutral target (divide by the season's league rate on contact, multiply
back when scoring), so a pulled fly ball is priced by the shift rules in force now. Both land within a quarter of
a percent of the real 2026 league rate in sample (level .998 and 1.002). `directional_bs()` in `build_data.py`
scores every tracked ball in play that counts as an at-bat, keeps the real result on an untracked one, and sums
per day into `dbsum` / `dssum` — two more fields on the end of `HITTER_DAY`, so older files still read — which
divide by AB to give `dxba` and `dxslg`. They fold out under xwOBA on the card, as xBA and xSLG, and lead the
player page's Results. An MLB season built before these models shows Statcast's xBA / xSLG under those names until
it is rescored. The wOBA skills blend is still available as a sort and on each card.
**Position for 2027** on a pitcher's card moves him between SP and RP.

**Splits**: on an open player card — vs LHP / RHP (vs LHB / RHB for pitchers) and home / away.
The card is ranked against everyone's numbers in the same split (pool minimum pro-rated); the
list stays unsplit. Combines with the global Dates window.

**Dates**: from / to boxes on the list and on every card; a blank side means the season's start
or end. Past seasons use `hist/days-YYYY.js` (per-game rows, ~10 MB each, loaded on demand). This season's
per-game rows (split by handedness) are `days-h.js` (hitters) and `days-p.js` (pitchers), each loaded the first time
a window or split on its side is chosen, and the page re-aggregates them —
every metric, AB / IP, pool and percentile. Full season uses Savant's exact Air% / Pull Air%
and official AB / IP; windows rebuild them from Statcast (Pull Air% within ~0.5 pts of Savant).

A day row is one player x handedness x venue x day, so anything that is a **sum of per-event
probabilities** has to keep its decimals in `daily()`'s packer — `xbsum` / `xssum` (the xBA and
xSLG numerators) are typically 0.2-1.0 in a bucket that size, and rounding them to whole numbers
cost about half of each (windowed xBA read .115 where the season said .265). They ride in the same
`round(v, 2)` list as `wnum` / `xnum` / `evsum`. Season files (`hist/mlb-YYYY.js`) were never
affected: their rows are one per handedness x venue, where the lost fraction is under 1%.

## Refresh the data

Easiest: `python3 serve.py` — opens the site at http://localhost:8787 with an **Update data**
button in the header (defaults to yesterday). It runs the whole pipeline — MLB (`build_data.py`),
then the four 2026 minor-league levels (`build_milb.py aaa` and `build_milb.py aa ap a`), then the
player index — shows progress, and reloads. MLB alone is ~1–2 minutes; the minors add ~5–15 minutes
(only new days download; everything is cached under `.cache/milb`).

`python3 serve.py --phone` binds to the whole local network and prints an address like
`http://192.168.1.23:8787/` that a phone on the same Wi-Fi can open. For a permanent link that
works anywhere, drag the `../draft-site-deploy` folder onto https://app.netlify.com/drop (see
"Hosting" below).

Or by hand:
```
python3 build_data.py                 # everything through yesterday
python3 build_data.py --end 2026-09-27
```

Takes ~1–2 minutes. It reads pitch-level Statcast through pybaseball (cached in
`~/.pybaseball`, only new days download), Savant's batted-ball leaderboard (Air%, Pull
Air%), and the MLB Stats API (teams, positions, games by position), then writes `data.js`.

Knobs at the top of `build_data.py`: the SP-vs-RP rule, the metric list and direction
(higher/lower is better), the score weights, and the page's default minimums (`DEFAULT_MIN`).
Hitter percentiles are always measured against hitters with **300+ PA** (`REF_MIN_PA`, pro-rated
inside windows/splits); the **Min PA** box only controls who is listed — hitters under 300 PA are
placed against that population. Pitcher percentiles use the **Min IP** pool.

## Explore (any player, any season)

`index.html#player/<id>` — search any player and open his card for any MLB season from 2015 on, with the
card's vs-LHP/RHP and home/away splits. Percentiles are against that season's own league.

A player's page **is** the popup card: the same pinned block (headshot plate, the filter row, and the
filter panel when it is open) over the same card, on the phone and on the desktop — the only difference
is that the popup carries an × and the page does not. Both are built by `renderPlate` + `renderSeasonChips`
inside `cardTop`. A two-way player gets a Hitting / Pitching switch on the plate either way. The site
header stays above an open popup, so the player search at the top right works from inside a card as
well; picking someone there closes the card and opens his page.

```
python3 build_history.py            # builds hist/mlb-YYYY.js for 2015-2025 (skips ones already built)
python3 build_history.py 2025       # one season
```
Each season is ~1.9 MB and loads on demand; `hist/index.js` is the search index (rebuilt each run).

```
python3 build_milb.py               # Triple-A seasons from Savant's minor-league Statcast search -> hist/aaa-YYYY.js
python3 build_milb.py 2026          # one season (~40 min of downloads the first time; days are cached in .cache/milb)
```

Triple-A seasons show up as extra `2026 AAA` chips on player cards, Explore and Compare; percentiles are against that
level's own qualifiers. No bat speed (no bat tracking in the minors). Triple-A has the directional xwOBA / xBA / xSLG
(sprint speed left blank); untracked levels keep their real results.

Below Triple-A, Gameday gives no zone number, but it plots every pitch (`pitchData.coordinates` x / y). `plot_zone()` in
`build_milb.py` turns the plot into feet at the plate (a straight-line fit on 7,261 Triple-A pitches that carry both) and
into Statcast's zones 1-9 / 11-14 against the batter's own zone top and bottom — right on 96% of pitches for in / out, as
good as the tracked pX / pZ against the same rule. So Double-A, High-A and Single-A get Zone%, Z-Swing%, O-Swing%
(Chase%), Z- / O-Contact% and everything built on them (uK%, uBB%), as TJStats shows them (Sean, 30 Sep 2026; Josue De
Paula's 2026 Double-A: Z-Swing 69.1 / O-Swing 25.7 / Z-Contact 91.0 vs TJStats' 68.1 / 24.3 / 89.6). Cached game files
from before have no zones and are fetched again once.
`python3 build_career.py` refreshes the season-by-season / career stats table shown on every card —
`hist/career.js` (MLB lines + career totals) and `hist/minors.js` (the minor-league lines). It reads the
search index, so run it after `build_history.py index`; it takes about 3 minutes and **is part of the daily
job** (it wasn't until 2026-09-23, so those tables sat two days stale while every other number refreshed).

## The toolbar, in one button

Every filter lives in one popup: the **Filters** button opens it and the tabs are **Filters** (position, name
search, team, the Leaderboard's season and level, sort, and a pitcher's ranking pool), **Included stats**,
**Splits & dates** and **Table**. Nothing hides or unhides any more — the page shows the button and one line of
what is in effect (`renderToolSummary`). The controls themselves are single nodes that live in `#park` and are
moved into the popup while it is open (`PARKED` / `parkControls()`), so their listeners are wired once.

## Stat glossary

The explanation under every list is two buttons at the foot of the card (right of the colour key) that open a window each: **Stat glossary**, one box per stat for whichever side
of the ball the tab is on (`GLOSS` in `app.js` keyed by metric, drawn from the card groups so a new stat only needs
a line in `GLOSS`), and **How this page works** for the eligibility / pools / splits / dates prose.

## Files

| file            | what                                   |
|-----------------|----------------------------------------|
| `index.html`    | page shell                             |
| `draft.html`    | redirect to `index.html#draft`         |
| `app.js`        | rendering, sorting, draft state        |
| `styles.css`    | light + dark themes                    |
| `data.js`       | generated — season values (`window.DRAFT_DATA`) |
| `days-h.js`, `days-p.js` | generated — per-game split rows, hitters' and pitchers', each loaded on demand |
| `build_data.py` | data pipeline (current season)         |
| `build_history.py` | past seasons for Explore -> `hist/` |
| `build_milb.py` | Triple-A seasons (Savant minors Statcast) -> `hist/aaa-YYYY.js` |
| `build_fantasy.py` | official season stats + pitching game logs + Savant expected stats -> `fantasy.js` (past years `hist/fantasy-YYYY.js`) |
| `publish.py` | pushes the site to Netlify (only changed files); remembers the site in `netlify_site.json` |
| `themes.js` | colour schemes + fonts (Appearance page); sets the scheme tokens on `<html>` before first paint |
| `manifest.json`, `icons/` | home-screen app on a phone (name, icon, standalone window) |
| `build_career.py` | season-by-season + career stats table -> `hist/career.js` |
| `serve.py`      | local server with the Update button |

## Spring training and postseason

`python3 build_history.py spring 2026 2025` and `python3 build_history.py post 2025 2024` build those game types as
their own datasets (`hist/mlb-YYYY-spring.js`, `hist/mlb-YYYY-post.js`, each with a days file). They show up as a
**Regular season / Spring training / Postseason** switch next to the Year and Level pickers on player cards, Compare and
the Leaderboard. Percentile pools are that set's own players (refPA scales with the number of games), and the Min PA / IP
box is scaled down the same way. Spring training has little Statcast tracking (many parks aren't instrumented), so
EV-based stats are thin there.

## Spans of seasons on the Leaderboard

Pick a season, then a later year in the **to** pill and the list covers the whole span at that level and game type
(`mlb-2023_2025` in the code). **Combined** gives one line per player with every season in the span summed (the same
row-summing a date window uses; ERA from the seasons' earned runs; Min PA / IP multiplies by the seasons in the span;
percentiles are measured against players with 300 PA × seasons). **Each season** lists every player-season as its own
line. **Year** and **Age** columns live under "Player" in Included stats and always sit right after the name (Year is
on by itself in Each-season mode). Clicking a line opens that season's card, or the combined card for the span.

## Team filter and the toolbar

The draft pages (Rankings / Draft board / Eligibility) sit in the header's **Fantasy** dropdown rather than a second nav
row (the old Draft Mode overview page was removed 28 Sep 2026 — the home page covers it). Rankings and Draft mode
list every player, with no minimum PA / IP, on the tier board (Draft mode strikes the drafted through where they
stand: tap a name to draft him, tap again to undo). Opening a player's card and
closing it leaves the page exactly where it was (`lockPage` reads the scroll position *before* `body.modal-open`
makes the page `position: fixed`, which would otherwise collapse it to zero).

**A popup stays put on a desktop.** The overlay itself no longer scrolls: `.modal` is a centring flexbox with
`overflow: hidden`, the panel is a column flexbox and `#modal-body` is the only scroller (`min-height: 0`,
`overscroll-behavior: contain`). The panel's height is capped three ways, because any one of them can be the honest
one: `--modal-max`, which `sizeModal()` measures off `visualViewport.height` on every render and on every resize
(`vh` goes out of step under page zoom, a forced viewport width, or a browser's own chrome); `100%` of the fixed
overlay; and `calc(100dvh - 40px)` if the variable never lands. The panel's own `margin-top: 28px` is zeroed there
too — flex centring splits a margin, so it was leaving twice as much room above the card as below. So a player card or a settings popup sits still while you
scroll inside it, the close button (absolute to the panel) never scrolls away, and the card's pinned plate and the
comparison's frozen heads stick to the panel instead of the page — `#modal-body .cardtop { top: 0 }` and the existing
`--cardtop-h` offset do the rest. Mobile keeps the old full-page scroll, where a long card wants the whole screen.

**Five toolbar buttons, five dropdowns.** Position / Filters / Stats / Splits & dates / Table each open their own
panel under their own button (`POP_BTNS`, `renderToolButtons`), in the `#pop` host that sits at body level with
`z-index: 120` — `placePop()` hangs it 6px under the button, clamps it to the window and caps its height to the room
below; on a phone it spans the width with an 8px margin. The panels are the same renderers as before, only they call
`panelOpen()` instead of opening the modal, so nothing locks the page. Clicking away (or the ×) closes and **applies**;
Cancel still reverts, because `openPanel` keeps taking its snapshot. `POPPED` is the set of panels that live in the
dropdown; everything else (Team, Rankings lists, the card's comparison) still uses the modal.

**Position is a multi-select.** `state.pos` stays the primary — it picks the pool the percentiles come from — and
`state.posAlso` holds the extras; `posSel()` is the list and `inPosSel()` the filter the board uses. `togglePos()`
keeps it honest: crossing between hitters and pitchers replaces the selection, ticking a real position drops the
"all" tab, unticking the last one falls back to "all", and SP + RP together collapses to ALLP.

**The header's own dropdowns** (Fantasy, Leaderboards) stay where they are in the DOM — their styling is
keyed to that nesting — and `body.navopen header.top { z-index: 300 }` lifts the whole header over the page while one
is open, which is what keeps them from painting behind it on a phone.

**The player page** is the popup card itself: `renderExplore()` opens it in the site's `#modal` through
`showPageCard()`, with no × (`.pagecard`) and a navy background with interlocking light-blue square double spirals in the theme's colours behind it (`.pagebg`) where a card
off a list has the list dimmed. Both are built by `playerView()`; top to bottom:

- **The pinned plate** (`playerHead()`, `.phead`). The headshot sits in a square framed tile (the card's navy outline, a
  light wash behind the cut-out, a hard offset shadow) with the **Star** button under it (`.phmug`), on a desktop and a phone
  alike; every header button, the site's nav included, has the same square navy outline and shadow.
  The plate never scrolls: `playerView()` puts everything under it in `.cardscroll`, the card's only scroller (`cardSc()`
  in `app.js`), so a flick or a phone's rubber-band moves the stats and never the plate. Its pieces ride at the top of it
  (the tile, his lines, the filters box), which keeps it short. the blue plate from edge to edge of the window. On a desktop it is
  three columns with equal outer ones, so the middle sits over the middle of the page: the cut-out headshot, name,
  team / position / age, the sample (PA · AB · BBE · G, or IP · BF · G/GS · pitches), "full season" and Star on the
  left, and the season's title (below) centred in the room to their right: one short row. The filters — **From**, **To**,
  **Last PA** (or IP), **Pitchers** (All / vs LHP / vs RHP; Batters for a pitcher) and **Home / away** — sit behind a
  **Filters** button beside "full season", as on a phone: on a desktop it drops a panel under the button (`.phpop`) that a
  click outside or Escape shuts. The toggles are solid buttons on the
  band, so no colour scheme can wash them out. On a phone the plate is laid out tighter: the Star is a ☆ beside the name (by the popup's ×),
  the filters fold behind one **Filters** button beside "full season", and the season's title (below) sits at the foot
  of the plate, pinned with it.
- **The title** (`pageTitle()`), in the plate and pinned with it: "**2026 MLB Percentiles**", bold, in the name's ink.
  The year and the level are the season pickers for the whole page (`titleSelect()`): each is a word over a dotted
  rule.
- **Mix wOBA** (`mixw`, the last bar under Batted-Ball Distribution; Sean, 26 Sep 2026) — what a hitter's batted-ball
  distribution alone is worth, **per ball in play**. Every typed ball in play (bunts out) takes the dataset's average
  wOBA for its bucket — ground ball, popup, and line drives and fly balls each pulled / straightaway / the other way
  (`PULL_LINE`); an air ball with no direction takes its type's average — and Mix wOBA is the average over his. Ground
  balls stay one bucket: split by direction they barely moved it and mostly measured handedness and speed. Walks and strikeouts
  don't enter it (Sean). `consts.mix = {lg: the league's average ball, v: the buckets}` from `pitch_flags()`; day rows
  carry `mixsum` / `mixn`, so windows and splits re-derive it. About .365 is average; this season a pulled fly ball is
  worth ~.85, one to center ~.28, one the other way ~.22.
- **Percentile bars, two looks** (Appearance ▸ Percentile bars, `state.bars`, per device): **Savant charts** (the
  default, below) or **Classic meters**, the older look — `meterRow()` rows with a pale rounded track, a big white-ringed
  bubble, the value bold with its unit, dashed rules between rows and the pool under the sections (`.pctclassic`).
- **The percentile sections** (`renderPctPanel`): two columns of headed sections, drawn by the site's own SVG
  code (`pctSvg`) in the style of Savant's charts. Hitters (`PCT_COLS_H`): Results (wOBA, xwOBA, xBA, xSLG — the expected three the directional model's),
  Batted-Ball Quality on the left; Swing Decisions (Z-Swing%, O-Swing%, BB%), Contact and Batted-Ball Distribution on the right.
  Pitchers (`PCT_COLS_P`): Whiffs and Strikes, Swing & Miss, Zone & Chase (BB%, Strike%, Zone%, Chase%), then Results
  (K-BB%, ERA), Batted Ball (GB%, Popup%, Mix ERA) and Stuff. His uERA table and batted-ball mix live in the uERA tab
  on a desktop and a phone alike (for a day they sat in a right-hand third beside a desktop's bars; Sean wanted them
  back in the tabs). On a desktop the box is a fixed 860px (`--pbox-w`), centred, so it hugs its two chart columns instead of
  leaving a blank sixth of the window each side; the tabs under it take the same width, and a popup is only a little
  wider (940px, its title on its own row under the headshot and filters). Both columns are drawn at
  one scale, the largest at which the taller one still fits the box (`pctChart`'s `fit`), so type, bars and circles
  grow together; a phone draws them at their real size. A chart starts at the size its column had last time
  (`pctLast`): drawn at a guess and resized a moment later, everything under it shifted and, near the foot of the
  page, the browser pulled the window up — which is what threw a phone's page upward on every tap of a tab.
- **The tabs** (`renderBelow`, `state.pbtab`): **Compare**, **Season Stats**, **Rolling**, **Fantasy**, then **Mix**
  for hitters and **nERA** and **uERA** for pitchers. Clicking the open tab closes it and leaves just the strip (`pbtab: "none"`), with the page's notes
  under it. After any tab is picked, `anchorTabs()` puts the strip back exactly where it was on the screen, padding
  the page under it when what's below got shorter, so nothing jumps.
  - **Compare** turns on the two-side comparison and opens it here, under the stats (`cmpCard`). Its grid is the
    page's own sections for both sides (`cmpPageGrid`), and **Set up comparison** picks each side's season, split and
    dates and which stats sit on the grid — the page's, by section, plus anything from **More stats**, which lands as a
    plain row under "Added" (`state.cmp2.pick`). Nothing folds out.
  - **Season Stats** (`renderSeasonTable`), the look Sean picked: one table, so every column lines up — an **MLB**
    section (Season, Team, one row per season and a career row) over a **Minor leagues** section (Season, **Level** —
    no clubs, Sean isn't after them — one row a year, newest first), each under a heading row and its own header row.
    Every row is one line tall. A traded MLB season reads **TOT** and a minor-league year at several levels just "–" (so
    the column stays a club's width); the ▸ beside that label (not the year) opens it (`SEASON_OPEN`) to each club's line (`HT`/`PT` in
    career.js, kept by `build_career.py`) or each level's. Hitters: **PA HR AVG OBP SLG OPS**. Pitchers: **IP ERA K%
    BB% GB% Popup% uERA** (K% / BB% per batter faced; Popup% is headed PU% to
    leave room between the columns). **uERA** is worked out on the page — opening the table fetches
    each year's MLB season file — and shows on a chip coloured by its percentile in the percentile bars' own colours
    (`paintBar`: Savant's scale, or the heat scale under Classic meters), inset like a leaderboard's sorted-column pill;
    none before 2015 (no Statcast). The career uERA is innings-weighted.
    In the minors it is an **MLB-equivalent uERA** (`milbU`): the level's Whiff%, Strike%, GB% and Popup% are carried up
    to the majors by `MILB_X` (fitted by `tools/models/milb_translate.py`: the same pitchers at two levels in a season,
    2021 on, the shift at each step with the promoted pitcher's lower-level rate first pulled toward his league by its
    reliability, chained A → A+ → AA → AAA → MLB), then uERA is worked out on those rates against that season's MLB
    starters or relievers (by his GS share, with the league's HBP rate), so it reads and colours on the MLB scale. A
    year at several levels is the innings-weighted mix of the levels that have one, when they cover 80% of its innings
    (a stint under a level file's 20-batter floor has no rates; GB% / PU% follow the same rule by batters faced); Rookie ball and short-season A have no
    translation. GB% / Popup% come from career.js / minors.js (appended to each line by `build_career.py`), else from
    the season's own file when it's loaded.
  - **Mix** (hitters, `renderMixTab`): his Mix wOBA taken apart (the bottom line is `m.mixw` and its pool percentile, the
    very numbers on the Batted-Ball Distribution bar). One row per bucket, dearest first — line drives and
    fly balls each pulled / center / oppo, ground balls, popups (and air balls with no direction when he has any) — each with a percentile bar for his share of it among the season's qualifiers
    (a bucket worth more than the league's average ball counts higher-is-better, the rest lower-is-better), the share,
    and the league's wOBA on it on a heat chip from the cheapest (blue) to the dearest (red). Below a rule,
    **Mix wOBA**: those values weighted by his shares, his average ball in play by where and how he hits it, with its
    percentile bar and a chip coloured by that percentile. Counts come from `ctx.mix` (a season) or the
    `mx*` day fields (a window or split), in `build_data.MIX_COLS` order.
  - **Fantasy** (`renderFantasyTab`): his points under a saved scoring preset — the picker lists the fantasy page's
    presets and shares its choice (`fstore.current`), with a link to edit them. Tiles for the season total and points
    per game (ranked among every hitter / pitcher, and per game among those past the fantasy page's minimum), games,
    and for a pitcher who has both started and relieved, points per start and per relief outing. Then the categories
    the preset scores with his count, the weight, the points and the per-game share, and for a pitcher his game log
    (`fantasy.js`'s per-game rows, newest first, the last ten or all). Hitters have season lines only in fantasy.js, so
    no game log. The card's season when fantasy.js covers it (the last three MLB seasons), otherwise the current one.
  - **Rolling** is `renderRolling()`: xwOBA over a hitter's last N PA (K−BB% for a pitcher), 25 to 300. On a phone
    the plot runs from the left edge (no bar column to line up with).
  - **nERA** is the batted-ball luck table (`renderLuckBox`). **uERA** is the uERA table (`renderUeraBox`) and, beside
    it, the batted-ball mix (`renderMixBox`): his GB / LD / FB / Popup shares, each one's rank among the season's
    pitchers in the direction that helps him (more grounders and popups, fewer liners and fly balls), the mix uERA
    actually prices (**uERA uses**: his ground-ball and popup shares, the rest of his air balls split at the league's
    line-drive ratio) and the league's wOBA for each type, with Mix ERA in the heading.

`sizePPage()` puts `body.playerwide` on while a player page is open, which lifts the site's 1240px cap off `.wrap`
and `.top` and leaves `min(6vw, 96px)` on each side — Savant's own proportion — then sizes the percentile box to run
from under the pinned plate to the bottom of the window, less the tab strip so that strip stays on screen. It measures
where the box starts in the **document** (`rect.top + scrollY`), not the viewport: reading the viewport while the page
is scrolled gives a smaller number every time and the box grows with each render. On a phone the height cap is lifted.

**Every dropdown on the site is Savant's** (`ddOpenOn()`): a list hung straight under what was clicked — a white box
inside a heavy dark rule (`--ddline`), the choices in large type — instead of the browser's list or the phone's wheel.
The list is placed on the page itself (fixed, above everything), so no popup, pinned header or sideways-scrolling strip
can clip it or cover it; it follows its opener if the page scrolls, and a pick, a click anywhere else or Escape closes
it. The player page's pickers are built with `ddList()`; the filter pills (`pillSelect()`) open it directly; and any
native `<select>` (Sort by, Rank vs, Draft from, the rankings list, Per page, Add position, the Star list, Scoring) is
kept in the page, hidden, as the source of truth behind a box (`ddSelect()`), so its value and "change" listeners work
as before. The header's **Fantasy** and **Leaderboards** menus use the same look and are moved out of the header
onto the page, because on a phone Safari clipped them to the nav row's sideways scroll.

**The site is regular season only.** Spring-training and postseason datasets can still be built (`build_history.py
spring …` / `post …`), but `indexReady()` takes them out of the search index the moment it loads, so no season picker
anywhere offers one, and a season remembered from before falls back to the regular season.

**A popup card is the player's page** — `renderModal` calls the same `playerView()`, ranked in the list's own pool,
in a panel with an ×. On a desktop the panel is up to 1500px wide and as tall as the window allows, and `sizePPage()`
fits its percentile box to the panel the same way; on a phone it floats over the list, 8px in from the edges and under
the site header, and scrolls inside itself (`.modal.pcard`, `body.cardpop`) while the list stays where it was.

The first toolbar row is the positions, the name search and **Team** (one league, one division or one team; × or Clear
removes it — the tab counts follow). Everything else sits on the second row, which scrolls sideways when it runs out
of room. **▴ Hide filters** tucks the rows into a slim pinned bar that shows what's in effect; **▾ Filters** brings them
back from anywhere in a long table. Both are the same control in the same corner: the button lives at the right-hand end
of the toolbar's first row either way, which on the Rankings page is the rankings-list bar rather than the tabs
(`renderSetBar` moves it), so it never jumps when you fold or unfold. Popup% is a card stat for both hitters (under Air%) and pitchers (Contact allowed), so
it can be a leaderboard column.

## Stars and notes

**Saving rankings.** The Rankings page has a **Save** button on its list bar: it writes back to the open list, or
asks for a name when there isn't one, and it greys out when there's nothing new to save. Saved lists live in this
browser under `draft2027.rankSets`, and the storage around them is deliberately defensive — a value that won't parse
is left untouched (its text is kept under `<key>.corrupt`) instead of being replaced by an empty one, every change
keeps the previous copy under `draft2027.rankSets.bak`, and the lists panel offers to restore anything the backup
still holds that the live copy has lost. A write that would blank the lists is refused unless it is a deliberate
delete. Export still writes every list as text for another browser.

**Tiers and pages.** The board's order is **tier first, rank second**: a player's tier decides where he sits, his rank
only orders him inside it, and the rank numbers read 1, 2, 3… straight down the page — put a player in a tier and his
number travels with him (`byTier` / `tierSort`, run from `saveTiers` and after a hand-typed rank; older lists and every
saved list are converted once by `migrateTierOrder`, storage flag `tiersFmt` 4). A rank typed or nudged across a tier
boundary lands at the edge of the player's own tier rather than leaving it. With tiers on, `pageWindow` takes the tier
spans: a tier that would fit on a page of its own is never cut in two — it starts a fresh page instead — while a tier
longer than a page has to break wherever it falls, so it carries on filling the page it started. That second half
matters: without it one short tier ends the page early and leaves the rest of it blank.

**Hide filters** leaves the rankings-list bar in place, so Save is always one click away; on that page the one button
flips between ▴ Hide filters and ▾ Filters instead of the slim bar appearing.

**Lists stay on the device that made them.** Saved rankings live in this browser only; **Export / Import** in the
lists panel move them between devices as text. (A publish-and-pick-up sync was tried on 2026-09-22 and removed at
Sean's request — he preferred the lists staying put.)

On any player card, **☆ Star** stars him on a rankings list (the open one, or any saved list) with a note. Stars travel
with the list (Save / open / export). On Rankings and the Draft board, starred players show ★ (hover for the note) and
**Starred** filters the list down to them.

## Fantasy points

`#fantasy` — ESPN-style points scoring, the header's **Fantasy** menu (renamed from "Draft & Fantasy", 26 Sep 2026; it
still holds Rankings, Draft board and Eligibility). **Scoring settings** holds presets (ESPN standard built
in; make your own from any of ESPN's categories, plus league size). Every view covers 2026 and the two seasons before,
by position / role, with the scoring picked at the top.

- **Leaderboard** (`#fantasy/leaders`): total points, per game (per appearance for pitchers), per AB and per PA
  (hitters), per start, per relief appearance and per IP (pitchers), and **per week** — points over the Monday-to-Sunday
  weeks he played in, so a pitcher who works more often gets credit that per start misses. Filters: **From / To**
  dates, **vs LHP / RHP** (vs LHB / RHB), **Home / Away**, and **Actual / Expected / Both** (hitters) or **Actual /
  Luck-neutral / Underlying / All three** (pitchers). The Min PA / IP box is a full-season number, like the site's own
  leaderboard: a range or split changes the numbers, not who is listed.
- **Trending** (`#fantasy/trending`): the same columns over each hitter's last N PA or last N days (pitchers: last N IP
  or last N days), plus his season points per game and **Trend** (the window's per game minus the season's). Min here
  is playing time inside the window.
- **What if**: unchanged — xPts / uPts, points at a starter's PA per game at the position, and the rank that would give.

How the numbers are made (`fLeadRows` in `app.js`):
- Everything is summed from the **official game logs** in `fantasy.js` (hitters' and pitchers', with home / away on
  every game), so a date range is the real box-score line. Grand slams have no game log and are pro-rated by homers.
- **Handedness** isn't in a box score (a game has both), so each game's line is shared out by that day's Statcast plate
  appearances against each side: hits by hits, total bases by total bases, homers by homers, runs and RBI by wOBA
  production, steals by times on base, everything else by PA (pitchers: batters faced; K / BB / HBP / HR / hits / outs
  by their own). vs L plus vs R adds back to the whole. Per game in a hand split counts the games he faced that side.
- **Expected hitter points (xPts)**: hits and total bases at his directional xBA / xSLG over the same at bats (extra-base
  mix scaled to hit both); runs and RBI moved by his xwOBA ÷ wOBA (production drives both, and the model can't place
  runners; clamped to 0.5–2×); walks, strikeouts and steals as they happened. Over a range or split the rates are his
  Statcast rates over the same games.
- **Pitchers, two ways.** Luck-neutral (**nPts**): K and BB as they happened, earned runs at his luck-neutral ERA, hits /
  homers / total bases moved by what his balls in play were worth at league value for their type against what they
  produced. Underlying (**uPts**): on top of that, K and BB at his uK% / uBB% over the same batters faced, earned runs at
  his uERA, hits scaled to the balls in play those rates leave. Wins, saves, holds and quality starts stay as they
  happened; per start spreads each category over his starts by the same ratios. In a range or split his uK% / uBB% /
  uERA come from his rates there, placed in the full season's pool.

Data: `build_fantasy.py` (part of the daily job) -> `fantasy.js`; `python3 build_fantasy.py 2025 2024` for past years
-> `hist/fantasy-YYYY.js`. `python3 build_fantasy.py lines` -> `hist/fantasy-lines.js`: every season 2015 on as official season
lines only (~1 MB), for the player card's **Fantasy ▸ By season** table — points and points per game (per appearance for
pitchers) each year under the chosen scoring, plus a total. Cycles and game-winning RBI count zero before this season. Game-log rows drop trailing zeros. `build_data.py`'s day rows carry `hr` (hitters) and `h`
(pitchers) at the end for the hand split; older files fall back to extra-base hits / balls in play.

## Stuff+ (pitchers)

A pitch graded on what the ball does, not where it goes: velocity, spin, movement, release, extension, arm angle and its
gap to his fastball. Two models, retrained at every build on this season and the two before — how often a swing misses
it, and whether contact is a grounder, a popup or an air ball — combined the way uERA weighs them, so whiffs count the most.
100 is average; each point is 1% of runs. On the card: **Stuff+** in the Stuff section (fold-outs **Whiff+** and
**Batted-ball+**), and a **Stuff** tab with his arsenal pitch by pitch — use, velocity, IVB, HB, spin, the grades, and the
model's whiff / ground-ball / popup rates with what actually happened under each; each pitch graded **vs its pitch type**
(100 = an average four-seamer for a four-seamer) or **vs all pitches**. Past seasons get it when rebuilt.

Since 2 Oct 2026 the model also knows the pitcher's **throwing hand** (the same pitch plays up from a lefty: about 2 more
whiffs per 100 swings and 3 more grounders per 100 balls in play) and each pitch's **approach angles** with its height and side
at the plate taken out, and two more models grade contact: how often it goes **foul** instead of into play, and the **damage** a
ball in play does (its wOBA). Batted-ball+ values contact at half that damage and half the grounder / popup / air mix, plus the
runs saved by fouls. Tested against each pitcher's next season, this lifted Stuff+'s correlation with runs saved from .40 to .49
(K-BB% .45 to .56). Ball / called-strike chances, seam-shifted-wake measures and release-point tunnelling were tested and left out.

Since 3 Oct 2026 the models are **fixed**: trained once on every season from 2020 through the last finished one (six seasons grade
as well as the last two, and move pitchers less year to year), kept on the repo's `models` release with the directional ones, and
retrained each off-season by the **Train Stuff+ models** workflow. And there are **two families**, both predicting Whiff%, GB% and
Popup%: **Stuff+** (Whiff+ and Batted-ball+) from models that never see location, and **Pitching+** (Whiff+ (loc) and
Batted-ball+ (loc)) from a second pair that also sees **where the pitch crossed the plate** — the same pitch graded in the spot it
was thrown. **Location+** is the difference, Pitching+ − Stuff+ + 100: what his spots add (100 = an average pitcher's). Pitching+'s
expected Whiff% tracks the real thing far more closely (r .85 vs .74) and carries over to next season a little less. Stuff+ and
Pitching+ sit together in the card's Stuff section with Location+; the card has a **Stuff** tab and a **Pitching+** tab, each with its family's grades
and x-rates per pitch (the Stuff+ board shows both); all are Leaderboard columns. **Pitching uERA** is Stuff uERA's twin from the
Pitching+ rates (on the Pitching+ tab, a Leaderboard column). A run-value-trained Stuff+ (FanGraphs' recipe) was tested against the component build
and predicted the next period worse, so the component build stays.

**Command** (3 Oct 2026, built and removed the same evening). Two more models — the chance a pitch is **swung at**, and the chance a taken pitch is **called a strike**, each
from the pitch's traits, where it crossed the plate, how far outside the zone that was and the count — give every pitch a strike chance
and every pitch out of the zone a chase chance, and with the location whiff model a swing-and-miss chance. So a pitcher has the Strike%,
Chase%, Swing%, Z-Contact% and Whiff% his pitches *deserved* where he threw them. **xBB%** is uBB%'s fit run on those instead of his
actual rates: what his command, not his results, says he should walk. **Pitching uBB%** (0.6 uBB% + 0.4 xBB%) is the walk rate inside
Pitching uERA — backtested 2024-26 it lands within 1.23 / 1.29 BB% points of next season's walk rate against 1.27 / 1.42 for uBB%
alone (and 1.40 / 1.43 for his own BB%), keeping most of uBB%'s same-season fit; xBB% alone tracks the season less closely (r .71 vs
.80). **Command+** is xBB% as a share of runs against the league's walk rate (a walk priced against a ball in play, as uERA does; 100 =
average, each point 1% of runs like Stuff+). All of it was taken off the site the same evening at Sean's say — the expected Strike% and
Chase% read a couple of points under the actual rates, and he preferred the walk estimate as it was — so uERA and Pitching uERA both walk
at the original uBB% and no command column remains. The expected rates did nothing for K%, so uK%
still runs on his actual rates. Seasons built before the models read "–".

**Expected whiff on the real scale** (3 Oct 2026). Inside Stuff uERA and Pitching uERA the models' expected Whiff% is first put on the real
Whiff% scale — centred on the league's real rate and stretched to the real spread across pitchers — before it feeds the strikeout estimate.
The models' rates are compressed toward the middle, and on a season they haven't seen they can sit off level (2026 ran 2.6 points hot), which
had Pitching uERA undershooting the best strikeout pitchers by about 3 points of K% and overshooting the worst. The calibration roughly halves
the bias and takes the across-the-board 2026 error away; the xWhiff numbers shown on the tabs are still the models' own.

**Starter and reliever fits** (3 Oct 2026). uK% and uBB% now use separate weights for starters and relievers (the pooled fit stays as the
fallback). At the same whiff, strike, zone and chase rates a reliever walks about 0.7 points more than a starter, so the one fit had read every
regular starter about a third of a point high on walks (the best control starters a full point high) and relievers half a point low. Out of
sample the starters' walk bias goes to about zero with the error down a little, and the strikeout estimates gain the same way.
Each fit also uses everything in the data that helped when held out season by season: the six rates plus CSW%, swinging-strike rate,
ground-ball and popup rates, fastball velocity, extension, Stuff+, Whiff+, Location+, the arsenal's expected whiff rate, fastball share,
number of pitch types and age, fitted over 2020-2026. Held out, the starters' strikeout error drops from 1.55 to 1.37 points and the walk
error from 0.95 to 0.91; relievers from 2.33 to 2.13 and 1.42 to 1.37. The six-rate fit remains the fallback for a level without Stuff+ grades.
Later the same night the fits gained five **count-state rates** — first-pitch strike rate, strike rate at three balls, and with two strikes
the whiff rate per swing, the swing rate and the zone rate (pitch-level process, like Strike%, never the plate appearance's result). Held
out, the starters' strikeout error drops to 1.12 points and the walk error to 0.54 (relievers 1.75 and 0.93). Seasons built before the
fields use the previous fit until they're rebuilt.

**pERA — next season from this season's pitches** (3 Oct 2026). A pitcher card's **pERA** tab, and six Leaderboard / Compare columns
(pERA, pK%, pBB%, pWhiff%, pGB%, pPU% — the Stats panel's *Next season* group), project what his pitches should do next year. Each pitch's
whiff, ground-ball and popup rate is the stuff-only and location-aware models' chances blended by how much each carried over to the same pitch
type's rate the following season (the spots carry more of the whiffs, stuff more of the batted balls; a pitch's own rate added nothing on top),
shown over this season's actual rate pitch by pitch and for the whole arsenal. pK% and pBB% are fits trained on the *following* season's K% and
BB% from everything his pitches did — whiffs, strikes, swings, Stuff+, Location+, the expected whiff rate, his mix and age — never his actual
K% or BB%; two-strike rates were tested and left out as noise for next year. pERA puts those on the projected mix the way uERA does. Held out
by season, pK% / pBB% beat his own rates at next year's (starters 2.5 vs 2.8 K% points, 1.3 vs 1.4 BB%), and pERA predicts next year's ERA
better than ERA, FIP, SIERA or nERA (r .44 vs .27-.39). A pitcher under his pERA, or whose pK% sits over his K%, is one to expect more from;
the reverse, less — though the unlucky side is less reliable than the lucky one (lucky pitchers regress, unlucky ones only sometimes come
back). uERA, Stuff uERA and Pitching uERA are this-season reads.

## League Trends

Leaderboards ▸ League Trends shows league-wide averages for every MLB season since 2015, to see how the game has moved.
**Hitting** has four tables — plate discipline (K%, BB%, swing / zone-swing / chase, contact, Whiff%, Zone%, Strike%), batted
balls (GB / LD / FB / PU, pull, oppo, Pull Air%), quality of contact (Avg EV, EV90, Hard-Hit, Barrel, Sweet-Spot, bat speed) and
results (AVG, SLG, wOBA, BABIP, HR%, league ERA). **Pitching** picks one stat — usage, velocity, induced vertical break,
horizontal break, spin, Whiff%, xWhiff% or GB% — and shows it for every pitch type. Rates are league totals (every pitch, swing
and ball in play pooled), not averages of players. Each column is coloured by where the season ranks among them (red the
highest, blue the lowest); tap a column's name to draw it as a line. The current season is marked * (so far), 2020 † (60 games).
Built by `build_trends.py` into `hist/trends.js` every morning after the MLB build.

## Weekly Planner

Fantasy ▸ Weekly Planner shows a Monday-to-Sunday week (step with ‹ Prev / Next ›) straight from MLB's schedule: every
two-start pitcher, your starred pitchers' probable starts (or a reliever's expected outings), and your starred hitters' games with
how many opposing starters are left- or right-handed, each with projected points under your scoring. Switch to Everyone to see
the whole league. Clubs name starters a few days ahead, so a week fills in as it nears.

## Spring training Stuff+

Leaderboards ▸ Stuff+ has a **Games** picker: switch it to Spring training to see every pitch thrown in spring graded the same
way as the season's (against MLB pitches of its type, parks taken out). Through February and March the spring numbers are rebuilt
every morning; tap a name for his spring card.

## Game Logs (hitters)

A hitter's card opens its tabs with **Game Logs**: every game this season, oldest first — xwOBA that game (coloured by where it
would sit among the season's regular hitters), the line (PA, H, HR, BB, K, wOBA and luck: how many runs the results were worth
above or below the contact), exit velocity (average, max, barrels, hard-hit %) and Whiff% / Chase%, with the season row pinned at
the bottom. Tap a game for its numbers over his season, every tracked ball's exit velocity, and its BABIP against expected.

## Game Logs (a pitcher's appearances)

A pitcher's card has a **Game Logs** tab: every appearance this season, oldest first, grouped as Stuff · Start results · Underlying — Stuff+ that day and how far it was from
his season grade, a dot chart of it across the year (starts filled, relief outings hollow), IP, ER, K%, BB% and that day's **uERA** (coloured by where it would rank among the season's pitchers), then Whiff%, Strike%, GB% and popup%, the runs his balls in play cost (+) or saved (−) him
against the league's average result for each batted-ball type. Tap a game for its box score (each rate over his season's), every pitch
that day with all its numbers — grades, usage, velocity, movement, spin, expected and actual whiff / ground-ball / popup rates —
his season's under each one, and the luck broken out by ground balls, line drives, fly balls and popups. Stuff+ isn't
park-adjusted: Coors Field costs a pitcher about 3 points, a few parks (Tampa, Houston, Miami, San Diego) add about 2.

## Hosting (a real link, on your phone)

It is a static site, so any host works. The built-in way is **GitHub Pages** (free, no publishing quota — Netlify's
free plan meters deploys and ran out):

1. Make a free account at https://github.com/signup.
2. https://github.com/settings/tokens -> **Generate new token (classic)** -> note "Sean's Site publisher",
   expiration **No expiration**, tick the **repo** scope -> Generate, copy it.
3. Save it on this Mac (outside the site folder, so it is never uploaded):
   `echo 'ghp_xxx' > ~/.github_token`
4. `python3 publish_github.py` — the first run creates the repo `<you>.github.io`, turns Pages on and pushes
   everything (~450 MB, compressed to ~100 MB on the wire; a few minutes). It prints the link:
   `https://<you>.github.io/`. After that just run it again, or press **Publish** in the header of the local
   site — git sends only what changed, and the page goes live a minute or two later.

The site files are mirrored into `../draft-site-deploy`, which is the git repo. Its history is squashed to one
commit on the first publish of each month (and whenever it passes 1 GB), so it never grows without bound
(`--squash` does it on demand). Netlify still works through `publish.py` / `~/.netlify_token` and is used
only when there is no GitHub token.

The daily loop is then: `python3 serve.py` -> **Update data** -> **Publish** -> reload on the phone.
Rankings lists live in each browser's storage, so use Export / Import on the Rankings page to move
them between the Mac and the phone.

**On an iPhone as an app**: open the link in Safari -> Share -> **Add to Home Screen**. It gets its own
icon and opens full-screen without the Safari bars (the page ships a web-app manifest and apple-touch-icon).
The home-screen copy has its own storage, so its rankings lists, drafted players and Appearance choices are
separate from Safari's — connect each one to **Sync** (below) and they share them.

**Sync across devices** (Appearance ▸ Sync across devices; `syncNow()` near the top of `app.js`): the fantasy scoring
presets, stars, drafted players, rankings, tiers and saved ranking sets (`SYNC_KEYS`) are kept in a secret gist on
Sean's GitHub, `sean-site-sync.json` in the gist described "Sean's Site: saved settings (synced by the site)". Each
device is connected once with a GitHub key that has **gist** access only (it can't touch the site), stored in that
browser (`draft2027.sync`). The site pulls when it opens and whenever it comes back to the front, and pushes a few
seconds after anything is saved. Per key, against what was last synced: changed on one side takes that side; changed on
both (or on a device's first connect), the fantasy presets are merged by id and keyed lists by key, this device
winning a clash. A pull that changes anything reloads the page once. Appearance stays per device.

**Appearance** (Settings ▸ Appearance): colour scheme — Warm, Carolina blue, Carolina navy, Titans (default), Jets (Legacy Green and
white, no stripes or outlines), the same flat Jets look in Titans blue, UNC blue and mint (**Jets · Mint**, 23 Oct 2026), Titans · Carolina
(Titans navy and the red stripe, with Carolina blue on the banner instead of Titans blue), **Cleveland** (the old Indians: a cream white
ground, maroon bands and buttons with cream type, navy type and a navy stripe under the band; 29 Oct 2026), Purple,
Crimson Tide, Clemson — plus font and light / dark. Schemes are defined in `themes.js` as the token roles
described at the top of `styles.css`; add one by adding an entry there. Saved per browser. Also the background pattern
(on / off, per device). The **Windows Classic** look (17-18 Oct 2026: Bliss behind every page, classic windows, a Start menu) was removed on 18 Oct 2026 at Sean's say; the site has the one look.

**Hands-off**: `bash install_schedule.sh` installs a launchd job that runs `daily_update.py` (MLB + minors
through yesterday, then `publish_github.py`) every day at 5:30 am and logs to `logs/daily.log`. It publishes
**twice**: once the moment the MLB build finishes (~25 minutes in), then again after the minor-league scrape,
fantasy and history index — the minors take another hour or more, and the site shouldn't sit a day stale
all morning waiting for them. The Mac has to be
awake at 5:30 (plugged in + `sudo pmset repeat wakeorpoweron MTWRFSU 05:25:00` wakes it; if it's asleep the job
runs when it next wakes). macOS blocks background jobs from the Desktop folder until Python has Full Disk
Access — the installer probes for that and prints the one-time fix. `bash install_schedule.sh remove` turns it off.

Same Wi-Fi only, no account needed: `python3 serve.py --phone` prints an address like
`http://192.168.1.23:8787/` the phone can open while the Mac is running it.

## Card layout, 30 Sep 2026 (evening)

- Hitters: Swing Decisions moved under Batted-Ball Quality so the desktop columns balance; the percentiles start right under
  the band on a desktop as on a phone.
- The season line ends with height and weight from MLB's people record (`htWt` / `bio()`), filled in when the request returns.
- Fantasy tab: the points-by-category table is gone — tiles, then By season (points, Pts/G, Pts/PA).
- Pitchers' strip: uERA where More was; nERA is off the strip.
- Phone: the tab row reads Stats, tabs are tighter, and a row that fits is centred without the edge fade (`.btabs.fits`).

## 1 Oct 2026

- Base Running is off the hitter card; its four stats are still Leaderboard / Compare columns.
- On a phone the percentile chart sits 8px from each side and the labels give up most of their indent, so every bar is about a
  third longer. Bars and bubbles are otherwise unchanged.
- The card's header: the season line is year, team and positions; under it a row of labelled facts — HT, WT, B/T, AGE, then
  PA and G (IP and G / GS for a pitcher) — with Filters at its end. On a phone the four bio facts sit on their own line.
- Percentile bars: Savant's style again (ticks at 10 / 50 / 90, dashed rules, Poor / Average / Great over the first chart) at their
  earlier length, each chart's rows centred in their column (40px clear on both sides).

## Recommendations pass, 1 Oct 2026

- **Trending is part of the Leaderboard**: Season / Recent beside Filters (and beside Fantasy's page pill). The menus no longer list
  Trending.
- **Minor-league cards: vs AA / vs MLB.** "vs MLB" adds each stat's level-to-MLB shift (fitted from players who played both levels the
  same season, `MILB_EQ`) and ranks the result among that season's MLB qualifiers. The values shown stay his own.
- **Off-season** (Nov 1 – Mar 15): home leads with next year's draft prep; the Weekly Planner leaves the menu; the scheduled daily build
  pauses Nov 15 – Feb 14.
- Call-up Watch shows Z-Contact% for hitters; the card's Fantasy tab lost "Edit scoring"; filter chips hide while the Filters panel is open.
- `hist/aaa-2022.js` had impossible wOBA values: Savant's 2022 minors data leaves the wOBA denominator blank on about half the plate
  appearances. The build now fills it in (and the value from the event when that's blank too).

## Second recommendations pass, 1 Oct 2026

- **Similar players** under each card's percentiles: the five closest profiles in the same pool.
- **Call-up Watch**: MLB wOBA and MLB K% for hitters (translated by `MILB_EQ`); "–" for contact stats at untracked levels.
- **Team search**: type a team code or name in the header search to see this season's roster.
- On a phone the pager shows no "1–25 of N" count.
- **Similar players** now match on style (batted-ball shape and approach, or pitch mix, velo and zone habits, plus handedness) and on
  skill (contact quality and xwOBA, or Stuff+, whiffs, strikes, K-BB and uERA), averaged; hover a name for both match scores.
- **Similar players across seasons**: on a full-season MLB card the matches come from every season since 2015 ("Kershaw '16"),
  from `hist/similar.js` (`build_similar.py`, rebuilt with the daily update). Tap a name for that season's card. Starters match
  starters and relievers relievers.
- **Season line on the card**: under the bio and playing-time facts, his official line for the card's season — AVG / OBP / SLG / OPS
  for hitters, uERA / ERA / K% / BB% / SV for pitchers (PA or IP before it, no games) (`seasonLine`, from `hist/career.js`; MLB regular seasons).
  Swing Decisions is back at the top of the right column, and the section names at the top of the charts are no longer clipped.
- **Phone card header**: bio facts and Filters beside the headshot; playing time and the season's line in one row across the band
  underneath, over a thin rule.
- **Desktop card header**: the bio (HT / WT / B/T / AGE) and Filters on the first row, PA or IP and the season's line on the second.
- **vs MLB on minors cards removed**: a minors card ranks against its own level only (Call-up Watch keeps its MLB wOBA / K%).
- **Points columns on every list**: Filters ▸ Stats offers Pts, Pts/G and Pts/PA (hitters) and Pts, Pts/G, Pts/IP and Pts/GS (pitchers) under your current scoring preset — Rankings, the Draft board and the Leaderboard alike. Full season only.
- **Card filters reach the header and Fantasy tab**: with a date range, hand, home / away or SP / RP filter on, the slash line in the card's header and the Fantasy tab's points, points per game and points per PA are for just those games, and so is that season's row in By season (last three seasons). By season also shows PA per game.
- **Mock Draft** (Fantasy ▸ Mock Draft): practice snake or auction drafts against computer teams, ESPN-style — your settings for teams,
  draft slot, roster spots, pick clock, salary cap and bid clock; pause any time; a queue; the board, your team and the pick log. Everyone
  drafts from the site's 2027 projection, ranked for the room's scoring, teams and roster. Auction values are priced for your room. A draft in progress is saved on the device and comes back paused.
- **Mock Draft settings**: pick your draft slot from a row of buttons, choose the scoring from your saved Fantasy presets, and change the clocks (pick, nomination, bid), computer-team speed or scoring mid-draft with the Timer button.
- **Mock Draft room**: a one-minute countdown before the first pick (Start now skips it); sound alerts — a chime at the start, an alert when you're on the clock or nominating, a tick in the last three seconds of every bid and of your own clock, a gavel on each sale (🔊 / 🔇 to switch off); auction values follow the ADP on a price curve shaped like a real 14-team $200 league's 2026 auction — Ohtani alone near $102, one or two more in the $70s, the rest of the top tier $50–70 — scaled to whatever cap and team count you set. Computer teams bid off the same prices, each with a style (stars and scrubs, bargain hunting, pitching-heavy …), stars nominated early, jump bids, and a long $1 tail. Every lot also gets a random swing for the whole room, so the same player can go well over or under his $ from one draft to the next. Default roster: C, 1B, 2B, 3B, SS, 2B/SS, 1B/3B, 4 OF, 2 UTIL, 8 P, 4 bench. Rankings come from the site's own 2027 projection (Marcel-style: three seasons weighted, regressed and aged, with Statcast's expected hits / total bases / earned runs and sensible playing time), scored with your scoring and ranked by value over replacement for the room's teams and roster. Ohtani counts as one player — his hitting and pitching points together, in one hitter slot — so he's the clear #1 (about $98 in a 14-team $200 room). Sounds are much louder, and on an iPhone they play even with the mute switch on. Tap a name for his card as a popup over the draft (a Similar player on it opens his card the same way; × goes back to the draft). A Teams tab shows every team's money left, max bid and open spots. The bid buttons stay put as bids come in, and what you type in the bid box isn't wiped by a new bid. Not interested in the player up for bid? ⏩ Skip lets the other teams bid him out instantly.

## 3 Oct 2026 — the header and the Leaderboard's column tabs

Sean looked at a full redesign prototype (three doors + search, a player page as a real page, FanGraphs-style column groups) and
kept the site as it is — "keep the current site design and format as is" — but took two pieces of it:

- **The header is Home · Leaders · Stuff+ · Fantasy.** Leaders is the old Leaderboards menu (Leaderboard, League Trends, Call-up
  Watch, Compare); **Stuff+** is the pitch board as a page of its own in the header rather than a menu entry; Fantasy follows. The
  old More menu (Appearance, Colour key, Stat glossary, How this page works, the layout switch, the data's date) is a quiet **⋯**
  at the end — it was never a page. Made in `app.js` (`pitchBoardEl` moves the links; `NAV_GROUPS`), since `index.html` doesn't
  round-trip.
- **Column-set tabs on the Leaderboard and Recent** (`LB_SETS` / `renderLbTabs`, the row `#lbtabs` between the blue bar and the
  rows' box, so it stays put while the rows scroll): a **Hitters / Pitchers** switch, then **Standard · Advanced · Batted ball ·
  Plate discipline** (pitchers add **Stuff**). A tab sets the same column list Filters ▸ Stats edits, so a hand-picked set reads
  as **Custom** (tap it to open Filters ▸ Stats) until a tab is picked again; a never-customised list opens on Standard. Sorting
  by a column the new tab doesn't carry falls back to the headline. Hitters — Standard: wOBA, BA, SLG, xBA, xSLG, K%, BB%;
  Advanced: wOBA, xwOBA − wOBA, xwOBAcon, xK%, BABIP, xBABIP, BABIP luck, BIP reliance; Batted ball: EV, EV90, max EV, Brl%, HH%,
  bat speed, Air%, Pull Air%, GB%, Popup%; Plate discipline: K%, xK%, BB%, Whiff%, O-Swing%, Z-Swing%, Z-Contact%, O-Contact%.
  Pitchers — Standard: ERA, K%, BB%, Whiff%, Strike%, GB%, uERA, Stuff uERA; Advanced: ERA, FIP, SIERA, nERA, uERA, Stuff uERA,
  Pitching uERA, u(K-BB%), WSGP; Batted ball: GB%, Popup%, EV, HH%, Brl%; Plate discipline: Whiff%, Strike%, Zone%, Chase%,
  Swing%, Z-Contact%, CSW%, SwStr%; Stuff: Stuff+, Whiff+, Batted-ball+, Pitching+, Whiff+·loc, BB+·loc, Loc+, Command+, Arsenal Opt.,
  FB velo, extension.

Player cards stay popups and the list's rows still scroll inside the standing card — both as before.

**Later that day** — the Leaderboard and Recent wear the Stuff+ board's look (Sean: "i like this look for this page ... make the
leaderboards page like this too, so now everybody is on the one page and it scrolls"): everyone over the minimum on one page (no page
numbers), the filter row — Filters, Season / Recent, and a count like "267 hitters · 2026 · 300+ PA" at the right — on the ground
above the table with no blue bar, the column tabs and the rows' box one framed table that scrolls, and a note under it (hidden on a
phone). Rankings and the Draft board keep their pages.

**And again, the same hour** (Sean: the filters as their own buttons, everything in the upper area, the column sets as one button, and
dates by most recent PA or days): the Leaderboard's filter row is **Position · Filters · Stats · Splits · Dates · Table format** as separate
buttons (each opens the dropdown on that tab; Dates reads the window in effect, e.g. "Last 30 days"), then Season / Recent, Hitters /
Pitchers, and the column sets as one **Standard ▾** pill (Standard · Advanced · Batted ball · Plate discipline · Stuff; "Custom" when you
hand-picked stats — tap it for Filters ▸ Stats), the count at the right. The **Dates** tab's Last N days / Last N PA are just the number box
(preset buttons were tried and dropped the same hour), and inside a window the listing minimum scales: Last N lists anyone with three quarters of N,
a date range or last N days scales the Min PA / IP box by the window's share of the season's game days (the count line says it:
"292 hitters · 2026 · 49+ PA in the window"). Recent keeps its own "at least" box.

**Then** (Sean, from a screenshot of the Position dropdown): the dropdown no longer repeats the tab row inside it on the Leaderboard
(the buttons are the tabs), and the Season / Recent and Hitters / Pitchers switches are gone from the bar — Dates covers a recent
window, Position covers hitters vs pitchers. The row is the six buttons, the Standard ▾ pill and the count.
The **Min PA** box (Min IP for pitchers) sits in that row too, so the minimum is one tap away instead of inside the Filters dropdown,
and the Stats panel groups Pitching+, Whiff+ (loc), Batted-ball+ (loc), Location+ and Pitching uERA under their own "Pitching+" heading
.

**Home, 3 Oct 2026**: two cards — the season's leaders (xwOBA for hitters with 300+ PA, Pitching uERA for pitchers with 100+ IP) and
Trending (xwOBA over each hitter's last 100 PA, Pitching uERA over each pitcher's last 50 IP; it reads the game-by-game file, so it
says "loading" for a moment on a cold open). No starred-players card. Each list's name opens the Leaderboard set up the same way.
The "Sean's Site" wordmark is gone from the header (Home is the first tab). The Leaderboard's column names are in the Stuff+ table's
header format and the table has a navy outline.

**The format pass, 3 Oct 2026** (Sean, from a list of recommendations — "I do like a minimalistic look"): every table on the site in one
skin (small grey column names on the pale ground over a grey hairline, 13px numbers, the same 46px rows) and every table, card and
popup in the same 1px outline, visible in dark mode too; fewer blues — outlines are grey and only the active button, tab or pill is
light blue; a ▾ on the sorted column; the Stuff+ board's rates without a % in every cell (the header carries it) and only the sorted
column coloured (a Colour pill brings every + column back); the pitchers' headline column is called Rating; Table format moved from the
Leaderboard's row into the ⋯ menu; on a phone the Leaderboard's filter row slides sideways on one line; Similar players are plain names;
and home has a third card, Last game day — the best xwOBA games and the best starts by Stuff+ on the latest day. A stat strip under
the card's header was mocked up and declined.

**Model tests, 3 Oct 2026**: seam-shifted wake, sibling pitches, monotonic velocity, batter quality, count-relative location and
location consistency (Stuff+ / Pitching+), bat-tracking inputs and a weak-contact split (directional xwOBA) and catcher framing
(uBB%) were all backtested and none beat the current models, so nothing changed there; the one that did ship is the command pair above.
One display setting was added: **Table format ▸
Regress small samples** — in a date window or split, every rate is pulled toward the league average by how little a player has played
(120 PA or batters faced is the halfway point), so a hot week reads as a lean rather than a new player. Off by default.

**Same evening**: every table's header row is navy with white column names (the sorted one light blue).
No arrow on the sorted column name (the header keeps its height), and the card's tables are compact again.

### Pitcher card layout and expected fouls (4 Oct 2026)

The pitcher card's sections are Skills (x(K-BB)%, Mix wOBA), xSkills (the stuff-side x(K-BB)% and Mix xwOBA), Swing & Miss (K%, xK%), Walk Avoidance (BB%, xBB%), Batted Ball (GB%, Popup%,
Mix wOBA) and and Rating (Rating, xRating — both bubbles are the number itself). The Pitching+ tab carries an xK% breakdown: the strike rates the K% fit reads, actual beside expected, with xBB%. Since 5 Oct 2026 Skills is Whiff% and Control (his Strike% and 3-ball Strike% percentiles averaged; the Stuff side the Pitching+ xWhiff%), Swing & Miss is K% and Whiff% with a fold-out under Whiff% for 2-strike Whiff% and Foul% (tap the name), Walk Avoidance is BB%, Strike% and 3-ball Strike%, xBB% and the formula's three strike rates, and the xK% tab pairs his actual strike rates with the Pitching+ expected ones. Raw / Stuff is a button in the Filters button's dress, right beside it, that opens a Raw / Stuff pick list; a two-way player's Hitting / Pitching switch is at the top of the Filters window. Walk Avoidance shows on minors cards too once the level's file carries the count-state strike rates (Triple-A already; Double-A and below after their rebuild on 5 Oct 2026). Earlier, on 4 Oct 2026, the pitcher card was regrouped: Skills (xK%, xBB%), Swing & Miss (K%, xK%), Walk Avoidance (BB%, xBB%), Batted Ball (GB%, Popup%, Mix wOBA), Rating (Rating, x(K-BB)%, Mix wOBA), with a Raw / Stuff switch (beside Filters on a desktop, in the Filters window on a phone) that shows the same sections off the Pitching+ models; and Filters opens as a window over the card (× and Clear, a tap outside closes it) instead of pushing the card down. Two more tabs draw percentile bars like the card's own (4 Oct 2026): **xK%** — K% / xK% / Pitching+ xK%, his strike rates (Whiff%, Called Strike%, SwStr%, CSW%, 2-strike Whiff%, Foul%), the same rates as the Pitching+ models expect them (xWhiff%, xCalled Strike% — the command models' called-strike chance from the pitch, its spot and the count, centred on the league, and since 4 Oct 2026 the called-strike side of Pitching+ xK% — xSwStr%, xCSW%, x2-strike Whiff%, xFoul% — pool stats and Leaderboard columns too), then the fit's other inputs (Strike%, Swing%, Zone%, Chase%, Z-Contact%, the count-state strike rates, velo, extension, Pitching+, Location+); **xBB%** — BB% / xBB% / uBB%, the walk formula's three strike rates, zone and chase, whiffs. The band's season line ends in K-BB% instead of saves. x(K-BB)% is also a Leaderboard column (Standard and Advanced sets).
Pitching+ xK% (formerly Stuff xK%) reads the stuff model's expected foul rate **with location** once the models are retrained: where a pitch
crosses lifts the pitcher-level fit with foul-on-contact from r ~.72 to ~.76 and the next-season one from .67 to .69; the count and the pitch
before added nothing and were left out. Files built before the retrain fall back to the stuff-only foul chance.

### Rating = x(K-BB)% 80 / Mix wOBA 20 (4 Oct 2026)

The pitcher Rating is the percentile blend of x(K-BB)% (80) and Mix wOBA (20). Against ESPN points per start and per inning 2020-26 it beat the
xK% 55 / xBB% 35 / Mix wOBA 10 version in every cut, same season and next, and 80 / 20 was the best split of the two. The xRating has the same shape on
the stuff side: Pitching+ x(K-BB)% (80) and Mix xwOBA (20). Pitching+ x(K-BB)% is also a Leaderboard column.

### Expected fouls with the batter's swing (4 Oct 2026)

The foul model that feeds Pitching+ xK% also sees the batter's swing on each contacted pitch (bat speed, swing length, attack angle and
direction, swing-path tilt, intercept point; bat tracking, 2024 on). Scored season by season on models trained on the other seasons, the fit
with a pitcher's foul-on-contact rate goes from r ~.75 (location) to ~.77, and the pitchers the old models missed most (Skenes high, Sasaki
and Phillips low) come most of the way in. Pitches without a tracked swing, and every season before 2024, use the location model.

### xwOBA carries his parks (18 Oct 2026)

The site's xwOBA puts his parks back on every piece of the build: K%, BB%, xHR/FB, xBABIP and bases per hit each move by what the parks he
hit in did to them. The skills underneath are still measured at a neutral park. On the xwOBA tab the build-up ends with a **Park factor** row:
the step before it is his park-neutral xwOBA (light blue), and the park row lands on his xwOBA (gold). Hunter Goodman 2026 reads .335 at a
neutral park and .354 with Coors.

Leaderboard ▸ Filters ▸ Stats has the switch, under the column sets: **With his parks** (the default) or **Park-neutral**. It is per device
and site-wide, so the cards, the season table, the projection and home follow it. Park-neutral xwOBA and xwOBA, his parks are also columns of
their own. Including the parks explains a season a little better (r .846 against .835) and forecasts next season about as well overall. It
forecasts better for hitters who stay with their club and worse for those who move.

### Similar players inside the Leaderboard's popup (21 Oct 2026)

On the Leaderboard (and Recent) a player's page opens as a popup over the list. A Similar name in that popup now opens the similar player
in the same popup, with the × still going back to the Leaderboard where you left it. Under a date window or split (last 100 PA, vs LHP …)
he opens in the same window and split he was matched in. On a full-season card the cross-season matches ("Seiya Suzuki '25") open that
season. Before, a tap under a window seemed to do nothing (his card was being drawn underneath the popup), and with no window it went to
his full page, which has no ×.

### The last game day's Leaderboard (23 Oct 2026)

Home's **Last game day** card has two links over its tables, **All hitters →** and **All pitchers →**. Each opens the Leaderboard on that
one game day (Filters ▸ Dates, a date range from that day to that day): everyone who played that day is listed, hitters by that game's
xwOBA and pitchers by that game's nERA, with percentiles against the qualified players who played. The title and the count say the day
("Hitting Leaderboard · Sun, Sep 27 · by xwOBA"; "295 hitters · Sun, Sep 27 · everyone who played").

Any date range that covers one game day works the same way. On one game day a hitter's xwOBA and xBABIP are the batted-ball model's for
that game, the same numbers the Game Logs and home's tables show: one game is too small to build the skills from. The xwOBA and xBABIP
tabs say so and ask for wider dates for their build-ups. A pitcher who faced batters without getting an out is listed too.

### xSLG from skills, and the xSLG tab (23 Oct 2026)

xSLG is built from a hitter's skills the way xwOBA is, instead of the batted-ball model pricing each ball. It is total bases per at-bat from:

- his K% and BB% (half his actual rate, half the expected one) and his HBP;
- his fly balls × xHR/FB for the home runs;
- the drivers' xBABIP for the other hits;
- extra bases per hit that isn't a home run. Half of this comes from a skills fit (GB%, sprint speed, line-drive exit velocity, Pull%) and half from the batted-ball model.

It carries his parks unless Leaderboard ▸ Filters ▸ Stats says park-neutral, like xwOBA. The batted-ball model's xSLG explains a season a little better
(r .90 against .87), but the skills one forecasts better: second-half SLG r .45 against .42 (his first-half SLG .37), next season's SLG .53
against .50 (his SLG .47).

The hitter card has an **xSLG** tab after xwOBA. It builds from the league's pieces to his xSLG one step at a time, then the park, the luck and his
SLG, and under it his SLG and xSLG by season. The Leaderboard's xSLG column, the card's xSLG bar and Fantasy's expected total bases all read
the new number.

### The Movers page, one side at a time (23 Oct 2026)

The Movers page shows one list at a time under a **Hitters | Pitchers** switch at the top of the page (on a phone it spans the width). The
two tables used to share the page's height, so on a phone the hitters' table was its header alone. Now the list shown takes the whole page
and scrolls inside it.

- **Hitters**: elite hitters whose one weak piece has moved, by the xwOBA the move adds if it held all year (or Most credible). The window pill
  has every window, the last-N-PA ones included.
- **Pitchers**: his nERA over the window against his season before it, by how far it fell (see below). A pitcher has no PA window, so his
  list offers the day windows and This season vs last; a PA window picked on the hitters' side reads 30 days here.

The window is shared between the two sides, and the page remembers the side you were on. The count sits beside the pills ("32 hitters ·
106 elite with a flaw", "133 of 260 pitchers with nERA down"). The explanation is folded under the table behind **More about these numbers**. Home's
Movers card has **Hitters →** and **Pitchers →** links that open the page on that side and on its 30 days.

On a phone the pages are a bar along the foot of the screen since 29 Oct 2026 (the section at the end); before that the ☰ Menu laid its six pages out three across and two down (Home · Leaders · Pitching+ over Movers · Fantasy ▾ · Settings),
so it takes less of the screen.

### Pitchers on Movers by nERA (23 Oct 2026)

The pitchers' side of Movers ranks pitchers by how much their **nERA** fell over the window against their season before it. Pitching+ is
no longer on the page or on home's Movers card. **Since 29 Oct 2026 the pitchers' side works the hitters' way**: nERA is built from four
pieces — K%, BB%, GB% and Popup% (the shares of his balls in play; the air balls are what's left) — and each is re-read over the window
(the last 30 days by default, 10+ innings there; the full season needs 40). **If it held** is his season nERA rebuilt with only that piece at
the window's value — a strikeout or a walk in place of a ball in play, a ground ball or a popup in place of an air ball — and the **Stat**
column is whichever piece lowers it most (by at least 0.15 runs); the list is ordered by that Δ, or by Δ × Credible. **Credible** is how much
of the move is likely real: the stat's reliability at the window's batters faced (K% settles in about 140 batters faced, GB% 110, BB% and
Popup% about 260), raised when last season's value already sat past the middle of the move and lowered when it sat on the far side. "This
season vs last" does the same with last season's full line as the base. Home's Movers card shows the top four the same way (Move, nERA,
If held, Δ). A name opens his page on that window's Game Logs.

- **Columns**: nERA before, over the window (coloured among the season's 100+ IP pitchers) and the change, then K-BB% and fastball velocity
  before and over the window, so you can see whether the drop came from strikeouts and walks or from contact. Then his innings in the window
  and **Credible**.
- **Credible** is how much of the move is likely real. nERA settles at about 220 batters faced (odd and even outings split within each
  season, 2024-26), so a reliever's 30 days (~45 batters) is about a sixth real and a starter's (~130) about a third. Last season's nERA counts
  as a witness the way it does for hitters: it raises the number if it was already near the new level, and lowers it if it was on the far side.
- **Order** is shared with the hitters' side: **Biggest nERA drop**, or **Most credible** (the drop × its credibility).
- **Minimums**: 10 innings in a 30-day window (scaled with the window, 5-25) and 20 before it. This season vs last needs 20 innings in each.
- **A name** opens his page on that window's dates, at his Game Logs, so the outings that moved it are right there (the band's In Split row
  shows the window's line against the season's).

Home's card shows the top four: K-BB% before → now, nERA before and now, and the change.

### The player page's tabs (23 Oct 2026)

Below the percentile bars and Similar, the area with the tabs is white again, as the rest of the page is. The tab buttons carry the
colour instead: each is the band's colour with white text and the same soft shadow as Filters and Raw, the same size as before. The tab
that's open is the scheme's dark ink (navy on Titans, dark green on the Jets schemes), or white in dark mode. On a phone, the colour
iOS shows when you bounce past the bottom of the page is white too.

### The Batted Ball Quality tab follows the filters (23 Oct 2026)

With a date range, last-N-PA window or split on the card, the Batted Ball Quality tab's HR/FB rows (xHR/FB and HR/FB) are now for that view,
like the rest of the tab. They're built the way the xHR/FB tab builds them under a filter: his home runs over his fly balls and popups in
the view, against the qualified hitters in the same view. The full season still reads his season line. A minors card's tab shows the HR/FB
rows for its level too.

### xISO on the Batted Ball Quality tab (23 Oct 2026)

The Batted Ball Quality tab's power rows are **xISO** and **ISO** now, in place of xHR/FB and HR/FB. ISO is slugging minus batting average,
the extra bases per at-bat. xISO is the same thing from his skills: xSLG minus a batting average built from the same pieces (strikeouts and
walks, fly balls and how hard they're hit, the hits on the ground and on line drives, the extra bases). Like the rest of the tab, both follow
the card's dates and splits.

It's the better power read: first-half xISO calls second-half ISO at r .59 (his own ISO .53, xHR/FB .52), next season's at .67 (.63), and it
settles in about half the plate appearances ISO needs. The xHR/FB tab is unchanged.

### Movers: position up top (23 Oct 2026)

The Movers page has one row up top: **Position ▾** (all hitters or one position, all pitchers, starters or relievers), the window and the
order. A hitter's position is his fantasy eligibility, as on the Leaderboard. On a phone the three pills fit one line and the count moves next
to the title, so the table starts about where the Leaderboard's does and runs to the bottom of the screen; on a desktop the table is as wide as
the Leaderboard's. The explanation is behind **About** (or **More about these numbers**) at the right of the title.

### Movers opens players as a popup (23 Oct 2026)

On Movers, a pitcher's name, or a hitter's name in his bars window, opens the player as a popup over the page, the same way the Leaderboard
does. There's a **×** in the top-right corner, with any date window as a chip beside it and Filters / Raw under it, in place of "‹ Back to
movers". Closing it (the ×, a tap outside it on a desktop, or Escape) puts Movers back exactly where you were.

### The xISO tab (23 Oct 2026)

The hitter card's **xSLG** tab is an **xISO** tab now. xISO is the steadier number and the better forecast of its own stat: half a season's
xISO calls the other half's at r .68 (xSLG .58), and next season's ISO at .67 (xSLG calls next season's SLG at .57). The tab builds from the
league's pieces to his xISO one step at a time (strikeouts and walks, fly balls and xHR/FB, the hits on the ground and on line drives, the extra
bases), then the park, the luck and his ISO; under it, his ISO and xISO by season. It follows the card's dates and splits. xSLG is still on the
Leaderboard and the card's Results bars.

### A strikeout the batter reached on is a strikeout in nERA (23 Oct 2026)

Statcast prices a strikeout the batter reached on (a wild pitch, a passed ball) at .7, a walk's value, and nERA had charged it as a free pass. It
comes off now, in the season number, in a date window and in each outing's nERA on Game Logs; the pitcher's wOBA allowed is unchanged.

### nERA prices every ball in the air alike (23 Oct 2026)

nERA used to price a pitcher's line drives at the league's wOBA on a line drive and his fly balls at a fly ball's. Whether an air ball is
called a liner or a fly is mostly noise (it repeats at r .32 year to year once his ground-ball rate is held, and the stringer's convention
has drifted — 57% of air balls were liners in 2015, 47% in 2026), so now every ball in the air takes one value, the league's wOBA over its
liners and fly balls together; ground balls and popups keep their own. Only the volume of air balls counts.

- It repeats better (r .54 year to year, was .52) and forecasts next season's ERA a little better (.35, was .34), with this season's ERA
  explained the same.
- Liner-heavy pitchers come down (Wandy Peralta 4.83 → 4.48, Andre Pallante 4.34 → 4.08), fly-ball-heavy ones go up (Eric Lauer 4.86 →
  5.24, Jameson Taillon 4.41 → 4.75); most moves are under a quarter of a run.
- Everywhere nERA shows — the Leaderboard, the band, the season table, Game Logs' outings, home — and every past season, re-priced.
- The nERA tab still lists his wOBA on each type against the league's; the All balls in play row is priced at the one air value.
- The minor-league seasons (Triple-A down to Single-A, 2021-26) are re-priced too, and the fantasy pages' luck-neutral line prices his
  liners and fly balls at the same air value.

### The season table's switch on a phone, and a pitcher's Raw / Stuff (25 Oct 2026)

On a phone the switch over the season table — Standard · Batted Ball Quality · Batted Ball Distribution · Plate Discipline · Baserunning — is
the desktop's row of buttons again, scrolled sideways with a finger instead of folded into the "Standard ▾" dropdown it was from 20 Oct; the
table you are on is brought into view. A pitcher has no tables to switch between, so that spot carries **Raw / Stuff** instead — the same bar,
in the same place over his season table — and the band over his card keeps only Filters, no "Raw ▾" beside it.

### The Leaderboard's filters as a row of buttons (25 Oct 2026)

The one "SP filters" button is now one button for each page of it — Position · Stats · Splits · Dates · Table format — in the same bar the player
card uses for its tables, on both layouts, scrolling sideways on a phone if it has to. Each opens its own dropdown under itself, and a page with
something in effect carries a red dot. The row under it, where "Hitting Leaderboard" used to be, is the count — "1–50 of 499 hitters · 2026 · 75+
PA in the window" — and what the list is sorted by, plus anything else in effect: the date window, the split (vs LHP, home / away), a team filter
or a name search. A phone reads the same line; it used to be cut to "1–50 of 227" because it shared the row with the Filters button.

On a phone the framed table also keeps its soft shadow at the bottom now; the page's clip had been cutting it off — as it had been cutting the top
off the filter bar on a desktop.

### The next-season projection is gone; Expected vs actual starts with expected (25 Oct 2026)

The **xwOBA proj.** number — next season's wOBA from his last seasons, a regression and an age curve — is gone from the site: the card's "Next
season" table, the Leaderboard column, the glossary entry and the Triple-A file behind it. Rankings and Draft mode still open in a sensible
order, now by his own xwOBA (pitchers unchanged: nERA with 80 IP at the league's added).

The xwOBA tab's second table, **Expected vs actual**, now holds two comparisons a blank column apart: **Expected · Actual · Diff**, then
**Actual · League · Diff**, then **± wOBA** and a running **wOBA** column. Expected and the second Actual are heat-mapped against the season's
qualified hitters; League is their own rate on each piece. The last column starts at the league's wOBA and puts his actual pieces in one row at a
time, landing on his wOBA — the build-up above it does the same with his expected pieces. (The Share column is gone.)

The table's **Piece** column is frozen: on a phone, where the table slides sideways, the piece names stay at the left with a red edge and the numbers slide under them.

### A wOBA build-up in place of Expected vs actual (26 Oct 2026)

The xwOBA tab's second table is now a **wOBA build-up**, laid out exactly like the xwOBA build-up above it — Step · His · Lg · ± wOBA · wOBA —
but with what actually happened in each step: his K%, BB%, HBP rate, HR/FB, fly-ball share, BABIP and bases per non-HR hit, each at a neutral
park, put in one at a time from the season's 300+ PA hitters' own. Then **IBB** takes off the intentional walks (wOBA leaves them out, the BB%
row counted them), **Everything else** carries what the pieces don't (fixed weights, triples, sacrifice flies), landing on his park-neutral wOBA
(light blue), and **Park factor** lands on his wOBA (gold). Read the two tables side by side: a row where his actual piece beat his expected one
is where his wOBA got ahead of his xwOBA. The old Expected vs actual table is gone.

### The Leaderboard without the window note; the Splits rows stacked (26 Oct 2026)

With a date window on (say last 100 PA), the Leaderboard no longer puts "each player's last 100 PA" on a line of its own above the filter
buttons — the count line over the table already says it — so the table starts higher. While the game-by-game data is loading, the count line
says so. In the Splits dropdown, the batter / pitcher hand choice and Home + away · Home · Away are on separate rows.

### The review's first fixes (28 Oct 2026)

On a phone the player band's slash line (BA · OBP · SLG · OPS) no longer runs together — each number sits in its own cell at any phone width.
The build-up tables (xwOBA, xISO, xBABIP, xHR/FB, a pitcher's K% and BB%) no longer hang their marked words ("xwOBA", "Park-neutral xwOBA",
"Expected BABIP" …) off the right edge on a phone; a legend under each table carries the colours and words, and the table scrolls inside the
screen like every other. A desktop still shows the word beside the yellow or light-blue cell. The Bio box no longer repeats his age or shows a
nickname that is just his first name, the key under the season table is one line, and the phone's row of card tabs fades more clearly at its
right edge when there are more tabs than fit.

### The player page opens faster, and says what it is loading (28 Oct 2026)

A player's page used to download every player's career record (two files, about 2.4 MB compressed) to show one man's rows, plus last
season's whole file for the one line the bars' tap note carries, while the game-by-game files warmed up beside them. Now it downloads his own
record — the career files are cut into 128 buckets by player id (`hist/c/`, `hist/m/`) — and one small file per season he played
(`hist/lg/<season>.js`: that season's heat pools, league leaders and HR/FB league, built by the site's own code so the numbers are the same to
the digit). Last season's file loads the first time you tap a bar, and the note re-opens with his line once it is in. The background warm-up of
the game-by-game files waits until the page's own files are in and skips a slow connection. Wherever a page waits on the game-by-game data —
the Leaderboard's count line and its empty table (now a grey skeleton of rows), a card, home — the note shows how far the download is.

### Where he bats and how much he plays (28 Oct 2026)

A hitter's page carries a line under the band's Summary, from every box score of the season: where he bats when he starts ("Bats 2nd (93%)"),
his starts over his games on the active roster (a start, a substitute appearance or a day on the bench all count), his plate appearances per
roster game, how often he starts against left- and right-handed starting pitchers — with a red **Platooned** chip when one side sits out — and
his slot in each of his club's last 15 games (a digit is a start there, – on the roster without starting, × off the active roster). The same
numbers are Leaderboard columns under Filters ▸ Stats ▸ Playing time: Slot, Starts%, PA/G, Starts% vs LHP and vs RHP — this season's full
season only. The file (`hist/lineups.js`) is rebuilt with each morning's build.

### Workload, and the arsenal alerts (28 Oct 2026)

A pitcher's page has a **Workload** tab: his fastballs' velocity by month (and over the last 15 days) against his season, every start's pitches
and innings — how often he went six innings or threw 100 pitches, and his last ten starts with their days of rest — a reliever's outings over the
last 7 / 14 / 30 days and his back-to-back days, and his innings against last season's and his MLB career high (a chip marks a 30-inning jump).
It opens with the **arsenal alerts**: his last 30 game days against the season before them — a new pitch, one dropped, a pitch's usage moved 10+
points, his primary fastball a mile an hour faster or slower. The same alerts are chips in the Movers page's pitchers table on a desktop.
Rebuilt with each morning's build (`hist/alerts.js`).

### Year over year (28 Oct 2026)

Every card has a **Year over year** tab: the card's season against the one before it, full seasons. A hitter's shows the pieces of his xwOBA
build (K%, BB%, HBP, xHR/FB, his fly-ball share, xBABIP, extra bases per hit) both years, the change, and what each change is worth in wOBA
points — with Everything else carrying the league's scale and the pieces' interplay, so the column adds to the change in his xwOBA — and then
the skills behind them (whiffs, chase, contact, exit velocity, barrels, the batted-ball mix, sprint speed), each year's value with its
percentile among that year's qualified hitters and the move in percentile points. A pitcher's shows the Spring tab's per-pitch tables with
last season over this one and the change, headed by what moved: velocity, the grades, a new or dropped pitch, a usage swing.

### vs Pitch type (28 Oct 2026)

A hitter's **Splits** tab ends with **vs Pitch type** (a tab of its own until 24 Dec 2026): a row for fastballs 95+ (four-seamers, sinkers and cutters at 95 mph or
more), fastballs under 95, breaking balls and offspeed — the pitches he saw and their share, his swings and Whiff%, the plate appearances that
ended on one with his wOBA and the batted-ball model's xwOBA, and that xwOBA against his on every pitch in points (what the group costs him or
gives him). Whiff%, wOBA and xwOBA are coloured by his percentile among the qualified hitters on the same rate; All pitches is his total and the
League rows under it are the qualified hitters' own. It follows the card's dates and splits. A plate appearance counts toward the pitch that ended
it, as Savant's splits do; xwOBA here is the batted-ball model's (each ball in play priced by its speed, angle and direction), not the skills build
the card leads with, so All pitches can sit a few points from his xwOBA. The same twelve numbers are Leaderboard columns (Filters ▸ Stats ▸ Vs
pitch type: wOBA / xwOBA / Whiff% against each group) — sort by xwOBA vs FB 95+ to find the hitters who can't hit velocity, and the ones who don't
care. A season's file built before 28 Oct 2026 carries no pitch-type sums until it is rebuilt, and neither do the minors; there the table is left out and the columns read "–".

### Bullpens (28 Oct 2026)

Fantasy ▸ **Bullpens**: every team's pen from the official game logs. The overview is one row a team — the closer (whoever took the saves in the
window), his saves, save chances, blown saves, holds and innings, his nERA / Pitching+ / xBB% for the season, his **leash** (Job safe, At risk,
Committee or Few chances, read from his share of the team's saves and his blown saves) and the **next man up** — the other arm with the
most holds and saves, marked "stronger" when his rates beat the closer's — ordered with the shaky jobs first. Pick a team for its whole pen: each
arm's role (CL / SU / MID), the window's counts, the season's saves, holds and blown saves, and nERA, K-BB%, Whiff%, xBB% and Pitching+ coloured by
his percentile among the season's relievers. The window is the last 14 / 30 / 60 days or the full season; a name opens his page.

### Park what-if, and the winter's moves (28 Oct 2026)

The xwOBA tab ends with a **Park what-if**: every park, best first, with what it does to a hitter from his side of the plate (home runs per
fly ball, BABIP, bases per hit, strikeouts and walks, given the contact) and his xwOBA with half his plate appearances there and the rest at a
neutral park — so "Goodman at Petco" is a row, against his xwOBA now. His club's park is tagged, and the club a winter move took him to.
Over the winter the twice-monthly check also reads MLB's transaction log: a player signed, traded or claimed to another club shows that club
everywhere (the lists, his page, the Bullpens) with the move on his page's bio line, instead of freezing at the season's end.

### Instant opens (28 Oct 2026)

The hosted site installs a service worker: every versioned file — the app, the data, the past seasons' files — is served from its cache once
seen, and the page itself is fetched fresh first with the cached copy as the fallback, so the home-screen app opens at once and opens offline
on the last page it saw. A publish still reaches the open page the way it did: `build.json` moves, the page reloads, and the new build's files
are new URLs to the worker. Nothing is installed on a local copy of the site unless `?sw=1` is on the address.

### A bottom bar on the phone (29 Oct 2026)

On a phone the pages live in a bar along the foot of the screen, drawn like the iOS 26 App Store's tab bar (its MLB At Bat and solid-colour
versions lasted the day): a glass pill set in from the screen's sides and floating a little above the home bar — translucent, so the page shows
through it blurred and lightened, with a white rim along its top edge and a soft shadow — carrying Home, Leaders, Fantasy, Settings and Search as a
filled icon over a word each, in the colour scheme's ink (navy on Titans, green on Jets). The page you are on sits in a whiter glass capsule with its
icon and word in the scheme's accent blue, the way the App Store tints its selected tab. The foot of the screen behind the pill dims and blurs as the
App Store's does, so content scrolling under the bar fades out beneath it. Leaders and Fantasy each open a glass menu centred over their tab:
Leaders' has the Leaderboard, Pitching+ and Movers (one tab for the three since 29 Oct 2026), Fantasy's its five pages (Rankings, Fantasy
leaderboard, Bullpens, Mock draft, Scoring settings); a pick, a tap elsewhere, a page change or opening the other menu closes it, and the Leaders tab
stays lit on any of its three pages. Dark mode is the same bar in dark glass with white icons. Everything that used to stop above the iPhone's home bar (the list cards, the popup, the player page's
tab strip, the Filters dropdown) stops above the pill instead. The desktop header is unchanged.

Search is the bar's last tab (29 Oct 2026). A phone has no header at all until you tap it: the search box then opens over the top of the page
with Cancel beside it and the matches as a list under it, the keyboard up, and only the Search tab is lit while it is open; a pick, Cancel, the tab
again or a tap on the sheet closes it. So every page starts at the top of the screen on a phone. The desktop keeps its header and its search box.

### One Leaders bar (29 Oct 2026)

The Leaderboard, the Pitching+ board and Movers now share one bar up top. Its first button names the page you are on — **Leaderboard ▾**,
**Pitching+ ▾** or **Movers ▾** — and opens the other two; after it come the page's own buttons: the Leaderboard's Position · Stats · Splits ·
Dates · Table format, the board's Pitch · Throws · Role · Minimum · Colour (and Games in spring), Movers' Position · Window · Order. Each opens
its choices right under itself, and a button with something in effect carries a red dot. The line under the bar says what is listed and what
the table is sorted by ("1991 pitches · 2026 · 100+ pitches · SP — by Pitching+"; "32 hitters · last 30 days — by Δ xwOBA if it held"), with
"More about these numbers" at its right where a page has an explanation. On a phone the bar is centred and, when its buttons don't all fit,
slides sideways inside itself; the three pages' tables sit in the same framed box in the same place, so switching between them moves nothing.
The board's pills and its phone Filters panel, and Movers' pills and heading, are gone.

### The Fantasy pages share the bar; the draft room is a popup (29 Oct 2026)

The Fantasy pages have the same bar up top: its first button names the page — **Rankings ▾**, **Fantasy leaderboard ▾**, **Bullpens ▾**,
**Mock draft ▾**, **Scoring settings ▾** — and opens the other four. After it come the page's options: Rankings' Filters; the Fantasy
leaderboard's Position (hitters' positions and pitchers' roles), Scoring, Season, Window (the full season or recent games) and Filters (the
dates, hand, home / away, the name search and the minimum fold out under the bar); Bullpens' Team, Window and Order, with the count line under
the bar as on Movers. On the Mock draft page the bar carries **Enter the draft room** once a draft exists: the room itself is a window over the
page — the whole screen on a phone — with a × in its corner, and the page under it says where the draft stands (round and pick, or players sold)
with Enter the draft room and End this draft. Starting a draft opens the room; leaving it (the ×, a tap outside it, Escape, or another page)
pauses the draft, and the room reopens on its Resume button. The old page pill, the Season | Recent switch, the pills and the page headings
are gone.

### The playing-time block on the player page (29 Oct 2026)

The line under a hitter's Summary that said where he bats and how much he plays is a block in the Summary's own dress now: labels over
numbers — **Bats** (his usual slot, with the share of his starts there and his next slots under it), **Starts** (the share of his roster games
he started, the count under it), **PA/G** (plate appearances per roster game), **vs LHP** and **vs RHP** (how often he starts against each
hand, the counts under them; a platooned hitter's weak side carries the red Platooned chip) and **Last 15** (his last fifteen team games: the
slot he started in, – on the roster without starting, × off the active roster). On a phone the Last 15 strip has a row of its own.

### The bar in one spot; the bottom bar's dropdowns gone; the Leaders tables one size (29 Oct 2026)

On a phone the bottom bar's **Leaders** and **Fantasy** tabs no longer open a menu: each takes you straight to the page you last had open in its
group — the Leaderboard, Pitching+ or Movers; Rankings, the Fantasy leaderboard, Bullpens, the Mock draft or Scoring settings — and the bar at
the top of that page is where you switch to another of them. The top bar itself now sits in the same spot on every page of a group: its left
edge and its top are the same pixels on the Leaderboard, Pitching+ and Movers, and on all five Fantasy pages, and the page button at its left is
the same width whichever page it names, so the buttons after it don't shift either. On a desktop the three Leaders pages draw their tables in
one frame of the same size — the Leaderboard's table fills the column, its name column taking the extra room — and its explanation folds behind
"More about these numbers" on the count line as the board's and Movers' do. On Rankings the list and editing tools sit right under the bar
instead of above it, and on a phone the Rankings, Draft mode and Fantasy pages have no white card round them any more, like the other pages.

### Cleveland, a colour scheme (29 Oct 2026)

Settings ▸ Appearance has a **Cleveland** scheme: the old Cleveland Indians' colours — a cream white ground and cream cards, maroon bands,
buttons and tabs with cream type on them, navy type, and a navy stripe under the header and the player band, the way the cream jersey carried
maroon lettering with navy piping. Dark mode is a navy night with the same maroon bands and cream type. The percentile colours stay Savant's red
and blue, as in every scheme. It is picked per device; Titans stays the site's default.

### PA per start on the playing-time block (29 Oct 2026)

The **PA/start** cell on the player page's playing-time block, and the PA/start column under Filters ▸ Stats ▸ Playing time, is his plate
appearances in the games he started, over those starts — a pinch-hit or late-inning substitute appearance isn't counted, and neither is a day on
the bench. It had been plate appearances per game on the active roster, bench days included, which read 3.0 for Will Smith (276 PA over 91 roster
games: 62 starts, 11 substitute appearances, 18 days on the bench, and the rest of the season on the injured list); he reads 4.3 now (265 PA in
62 starts). The two earlier descriptions of PA/G above are history.

## PA per game played (29 Oct 2026)

The playing-time block's PA/G and the Leaderboard's PA/G column are plate appearances per game he played — starts plus substitute
appearances — so bench days and IL time no longer drag it down (the first version counted every game on the active roster; for an hour it
was PA per start). `hist/lineups.js` carries `gp`, games played, from the box scores. Will Smith 2026: 276 PA in 73 games, 3.8.

## Top three lineup spots (29 Oct 2026)

The playing-time block's Bats cell lists his three most frequent lineup spots, each with its share of his starts, one per line.

## The playing-time block for past seasons (1 Nov 2026)

A hitter's player page shows the playing-time block (Bats, Starts, PA/G, vs LHP, vs RHP and Last 15) for every regular MLB season from 2015
on, not just this one. Pick a past year in the percentiles title and the block shows that season's lineup. Last 15 is that year's last 15
games. Each finished season has its own small file, `hist/lineups-<year>.js`, built once from that season's box scores
(`tools/build_lineups.py 2015 … 2025`). The Leaderboard's Playing time columns are still this season only.

## A top bar on the phone (30 Oct 2026)

Every page on a phone opens under a blue bar with a red stripe under it: a magnifier at the left opens the player search, the site's icon and
**SEAN'S SITE** in the middle take you home, and the gear at the right opens Settings. The bottom bar is now just Home · Leaders · Fantasy. A
desktop is unchanged.

The middle of that bar now shows the date the data runs through ("Thru Sep 27") in a small pill beside the site icon, instead of the site's name.

## Bengals colour schemes (31 Oct 2026)

Settings ▸ Appearance ▸ Colour scheme has two Cincinnati Bengals schemes. **Bengals** has orange bands and buttons, black type and a black stripe under
the bands. **Jets · Bengals** is the Jets' flat look in Bengal orange and white with black type, with no stripes and no outlines.

Since 1 Nov 2026 the **Bengals** scheme's outlines are black in light mode: every table frame, button, tab, pill, dropdown and box edge. A
table's inner gridlines stay light grey, and dark mode keeps its outlines.

## ESPN's points-league top 300 in the Mock draft (1 Nov 2026)

The Mock draft's ADP (`hist/adp-2027.js`) now includes Tristan H. Cockcroft's way-too-early 2027 top 300 for ESPN points leagues (30 Oct
2026). It counts double: it's the newest list and the only one built for points leagues. All 300 players were matched. The order is still
the weighted median of every list; the setup screen's "Where the 2027 ADP comes from" names it first.

## Seasonal effects

**Seasonal effects (Sean, 31 Oct 2026: "add like seasonal theme affects, like a Halloween option Xmas winter spring summer thanksgiving fall Easter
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

**Fall foliage and a leaf header (Sean, 31 Oct 2026: "Can the fall theme have fall foliage falling and also have the page header be like fall
  leaves")**: the Fall season (`SEASONS.fall`) drops 2.2× the particles (`dense`, 24 on a phone, 37 on a desktop) and, beside the 🍂 / 🍁 emoji,
  maple leaves drawn on the canvas in six autumn colours (`leaf:<colour>` entries; `sprite()` draws the leaf path with a darker vein). While
  `<html data-season="fall">` the site header — a desktop's band and a phone's top bar — is an orange-to-rust gradient strewn with maple leaves (an
  inline SVG tile, 220 × 64), the buttons, search box and date pill unchanged, the phone bar's icons with a soft shadow; the block at the end of
  `styles.css` (44 roots). Auto shows it from 22 Sep to the end of November outside Halloween and Thanksgiving weeks; picking Fall shows it any time.

**Winter snowfall (Sean, 31 Oct 2026: "And then winter have snow falling")**: the Winter season (`SEASONS.winter`) is snow — 3.5× the particles
  (39 on a phone, 60 on a desktop), almost all soft flakes (`snow` entries: a 6-12px pale icy-blue disc with a white glint, drawn in `sprite()` so it
  shows on a white page), a ❄️ now and then, falling slower and swaying less than the leaves (`sz`, `slow`). Christmas keeps its own mix.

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
