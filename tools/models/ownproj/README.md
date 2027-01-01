# The site's own projections

One line a player for 2027, in the player page's 2027 projections table as "Ours". Run by hand: `run.sh` here, then `python3 tools/build_fgproj.py --ours`.

* `fetch.py`, `people.py`, `ctx.py`, `il.py`: MLB's season lines 2003-26 (majors and five minor levels), birth dates and sizes, Opening Day 40-man rosters and clubs' home / road splits, rosters with injured-list status.
* `s1.py`: strikeouts, walks, hit batters, homers, singles, doubles, triples, each from five years of every level at once; the weights of a level, a year, age and how far to pull toward average are fitted on earlier seasons only.
* `s2.py` - `s5.py`, `pt.py`, `final.py`: the parks put in (`s3.parks`), then the average of a ridge and small trees on the site's Statcast numbers; counting stats; playing time with everyone who could play in it, zeros too.
* `out.py` writes the table's columns, `look.py` sets them beside Steamer's.
* `backtest.py`: every season 2018-26 predicted from earlier ones only, in the scoring of the Whiffs project. It needs the arrays of `s1.py` without `aug.py`'s 2027 rows, and Whiffs' published scores as `wh.json` one folder up.
* Next winter: 2027 is typed into `aug.py`, `base.py` (`C`), `il.py`, `ctx.py` (`OD`) and the file names.
* `v4/`: the 1 January 2027 attempt to beat every public system (it doesn't; CLAUDE.md has the verdict). `lab` the shared start and the rules, `labP` pitchers' rates, `labH` hitters' rates, `labT` playing time and saves, `labJ` Japan and Korea, `crit2P` / `crit2H` the critics. Each `final.py` reads arrays made by the others and `fetch.py`'s raw files.
