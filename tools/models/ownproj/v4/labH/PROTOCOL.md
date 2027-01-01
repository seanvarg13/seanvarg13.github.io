# The bar, fixed 1 Jan 2027 before any further work
Scoring: Whiffs' weighted league-adjusted RMSE (wrmse in base.py; PA and BF plain RMSE), our numbers made walk-forward: season y from data before y only.
Rivals: Steamer and ZiPS over 2018-26 less 2020; ATC, THE BAT, THE BAT X, OOPSY, Depth Charts over 2025-26 (all they have). Scores: rivals.json (pool, stat, system, seasons, mean, 2025-26 mean); by season in ../../wh.json.
Whiffs' "Aggregate" is an average of systems, not a system: reported, not required. Pitchers' wOBA of the public systems is broken in 2025-26 (singles zero): use 2018-24 for it, and K, BB, HR, ER for 2025-26.
YES needs all of: (1) hitters' wOBA lower than every rival's on its seasons; (2) pitchers' wOBA lower than Steamer and ZiPS on 2018-24, and ER/BF lower than every rival on its seasons; (3) the headline rates K, BB, HR lower than every rival for both pools, or within 0.5%; (4) PA and BF lower than every rival;
(5) still true with settings chosen only on seasons before the one scored (nested), and with columns from later-trained models removed; (6) a critic who did not build it reproduces it from the code.
"Lower" is the point estimate; say beside it whether it is statistically proven (season-paired).
Settings may be chosen on 2018-22 only. 2023-26 are scored once per final candidate, and every look at them is written down.
Razzball (6 seasons in rivals.json) is a rival too, on the seasons it has.
Allowed inputs: anything public before the season's first game (that is when the rivals' final files are made), including opening.json: {"od": [[year, id, team, status]] Opening Day 40-man rosters with status (A active, RM optioned/minors, D10/D15/D60 injured), "sp": [[year, group, id, team, pos, statline]] spring training lines}.
