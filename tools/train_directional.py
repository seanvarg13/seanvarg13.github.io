"""Rebuild frozen contact models from pitch/fullYYYY.parquet and season-inputs.csv in cwd.
Each file exports a baseline and trees of [feature, threshold, left, right, missing_left] or [leaf].
"""
from pathlib import Path
import json
import pandas as pd
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from hitter_skills import tracked_contact

def train(year, years, data, inputs, directional):
    for y in years:
        if y in data:
            continue
        b = tracked_contact(pd.read_parquet(f"pitch/full{y}.parquet"), inputs[inputs.year == y])
        b["target"] = b.events.map(dict(single=.88, double=1.25, triple=1.58, home_run=2.03)).fillna(0)
        data[y] = b
    t = pd.concat([data[y] for y in years])
    cols = ["launch_speed", "launch_angle", "right", "speed"] + (["pull"] if directional else [])
    model = HistGradientBoostingRegressor(max_iter=85, max_leaf_nodes=24, min_samples_leaf=85,
        learning_rate=.1, early_stopping=False, random_state=123).fit(t[cols], t.target)
    def node(n):
        if n["is_leaf"]:
            return [float(n["value"])]
        return [int(n["feature_idx"]), float(n["num_threshold"]), int(n["left"]), int(n["right"]), int(n["missing_go_to_left"])]
    trees = [[node(n) for n in stage[0].nodes] for stage in model._predictors]
    out = dict(years=years, features=cols, base=float(model._baseline_prediction.item()), trees=trees)
    folder = Path(__file__).parent / "directional"
    folder.mkdir(exist_ok=True)
    (folder / f"{year}{'' if directional else '-plain'}.json").write_text(json.dumps(out, separators=(",", ":"))+"\n")
    print(year, flush=True)

if __name__ == "__main__":
    s = pd.read_csv("season-inputs.csv")
    data = {}
    for year in range(2015, int(s.year.max())+2):
        pool = [k for k in range(2015, max(2019, year)) if k != year]
        for directional in (False, True):
            train(year, pool[-3:], data, s, directional)
