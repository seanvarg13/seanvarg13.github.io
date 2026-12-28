"""Point-in-time MLB xWhiff backtest. The retrospective grades on the site are a separate product.

    python3 tools/eval/whiffmodel.py --seasons /home/user/statcast/season
    python3 tools/eval/whiffmodel.py --seasons /path/to/files --through 2026-06-24 --out june.parquet

Use the season parquet files from prep.py or season-YYYY.parquet from the pitch archive.
No through date means one completed-season estimate per year. xwhiff and actual are fractions.
The first available year is for training only. Never substitute an in-season fit for a missing prior.
"""
import argparse
import datetime as dt
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_data as bd
from whiff_velocity import four_seam_delta, speed_ceiling


def prior_years(y, available):
    return [z for z in range(y - 2, y) if z in available]


def snapshot(d, year, through=None):
    # Cut the raw pitches BEFORE computing arsenal mix, park corrections, approach angle and fastball reference.
    date = pd.to_datetime(d.game_date)
    use = date.dt.year.eq(year) & date.le(pd.Timestamp(through or f"{year}-12-31"))
    if "game_type" in d:
        use &= d.game_type.eq("R")
    return d.loc[use].reset_index(drop=True)


def features(d):
    f = bd.stuff_features(d).drop(columns=bd.STUFF_UNUSED)
    f = pd.concat([f, bd.location_features(d), bd.seq_features(d)], axis=1)
    mask = f.velo.notna() & d.description.isin(bd.SWING - bd.STUFF_BUNT)
    x = f.loc[mask].copy()
    x["pitcher"] = d.loc[mask, "pitcher"]
    x["type_key"] = d.loc[mask, "pitch_type"]
    x["miss"] = d.loc[mask, "description"].isin(bd.WHIFF)
    return x.reset_index(drop=True)


def calibrate(x, minimum=2000):
    # Every estimate uses the other pitchers' misses in the available window only.
    # The threshold applies after removing the pitcher. No peers means no adjustment.
    residual = x.miss.astype(float) - x.raw
    by_arm = residual.groupby(x.pitcher)
    by_type = residual.groupby(x.type_key)
    by_both = residual.groupby([x.type_key, x.pitcher])
    left = len(x) - by_arm.transform("size")
    common = (residual.sum() - by_arm.transform("sum")) / left.replace(0, np.nan)
    count = by_type.transform("size") - by_both.transform("size")
    gap = (by_type.transform("sum") - by_both.transform("sum")) / count.replace(0, np.nan)
    p = x.raw + gap.where(count >= minimum, common.fillna(0))
    if "ceiling" in x and "velo" in x:
        ff = x.type_key.eq("FF")
        q = x[ff]
        p.loc[ff] += four_seam_delta(q.pitcher, q.velo, q.miss, q.raw, minimum=minimum,
                                      ceiling=q.ceiling.to_numpy())
    return p


def predict(train, test, grouped=True):
    # As before, the strict evaluation holds out whole pitchers. Returning arms can optionally
    # contribute earlier seasons to training, as they would in a live prior-year model.
    cols = [c for c in train if c not in {"pitcher", "type_key", "miss"} and train[c].notna().any()]
    if not cols or cols[0] != "pt":
        raise ValueError("Missing pitch types in the training data")
    pred = pd.Series(np.nan, index=test.index)
    ceilings = pred.copy()
    for g in (range(3) if grouped else [None]):
        t = train[train.pitcher % 3 != g] if grouped else train
        idx = test.index[test.pitcher % 3 == g] if grouped else test.index
        if not len(idx):
            continue
        if len(t) < 5000 or t.miss.nunique() < 2:
            raise ValueError("Insufficient prior swings. No target-year fallback.")
        model = HistGradientBoostingClassifier(max_iter=600, learning_rate=.06, max_leaf_nodes=63,
            min_samples_leaf=200, l2_regularization=1., categorical_features=[0],
            early_stopping=True, validation_fraction=.1, random_state=0)
        model.fit(t[cols].to_numpy(), t.miss.to_numpy())
        ceilings.loc[idx] = speed_ceiling(model, cols)
        pred.loc[idx] = model.predict_proba(test.loc[idx, cols].to_numpy())[:, 1]
    if pred.isna().any():
        raise ValueError("Incomplete prior-only predictions")
    return pred, ceilings


def run(paths, y, through=None, grouped=True):
    prior = prior_years(y, paths)
    if not prior:
        raise ValueError(f"No prior season available for {y}")
    def load(z, cutoff=None):
        d = snapshot(pd.read_parquet(paths[z]), z, cutoff)
        if d.empty:
            raise ValueError(f"No regular-season pitches available for {z} at cutoff")
        return d

    train = pd.concat([features(load(z)) for z in prior], ignore_index=True)
    current = load(y, through)
    asof = pd.to_datetime(current.game_date).max().date().isoformat()
    x = features(current)
    if x.empty:
        raise ValueError("No tracked swings in this window")
    x["raw"], x["ceiling"] = predict(train, x, grouped)
    x["pw"] = calibrate(x)
    out = x.groupby("pitcher").agg(nsw=("pw", "size"), xwhiff=("pw", "mean"),
        actual=("miss", "mean"), unadjusted=("raw", "mean")).reset_index().rename(columns={"pitcher": "id"})
    return out.assign(season=y, through=asof, trained_through=max(prior), grouped=grouped)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seasons", type=Path, default=Path("/home/user/statcast/season"))
    parser.add_argument("--through", type=dt.date.fromisoformat, help="Inclusive cutoff in YYYY-MM-DD format")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--allow-returning-pitchers", action="store_true", help="Allow prior seasons from the same arm")
    args = parser.parse_args()
    paths = {}
    for p in args.seasons.glob("*.parquet"):
        year = p.stem.removeprefix("season-")
        if len(year) == 4 and year.isdigit():
            paths[int(year)] = p
    years = [args.through.year] if args.through else [y for y in sorted(paths) if prior_years(y, paths)]
    if not years or any(y not in paths for y in years):
        parser.error("Need a season file and at least one of its two prior years")
    rows = []
    for y in years:
        rows.append(run(paths, y, args.through, not args.allow_returning_pitchers))
        print(y, int(rows[-1].nsw.sum()), "tracked swings", flush=True)
    name = f"xwhiff-{args.through}.parquet" if args.through else "xwhiff.parquet"
    pd.concat(rows, ignore_index=True).to_parquet(args.out or args.seasons.parent / name, index=False)


if __name__ == "__main__":
    main()
