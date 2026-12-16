"""FanGraphs' next-season projections for the player page's Projections table (Sean, 16 Dec 2026: "a new table below the season
stats table that is the various projections that fangraphs also includes ... the identical columns we have in our season stats table").

Every system FanGraphs serves for YEAR (Steamer, ZiPS, ZiPS DC, THE BAT, THE BAT X, ATC, Depth Charts, OOPSY — whichever are out), each
player's line in the season table's own columns, keyed by MLB id -> hist/fgproj-YEAR.js. A column FanGraphs doesn't project is null
(xwOBA, HR/FB, bWAR; nERA, SIERA, Z-O, PU%, Whiff%, xBB%). Repo only, run by hand: python3 tools/build_fgproj.py
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from build_offseason import fg_rows

YEAR = 2027
SYS = [("steamer", "Steamer"), ("zips", "ZiPS"), ("zipsdc", "ZiPS DC"), ("thebat", "THE BAT"), ("thebatx", "THE BAT X"),
       ("atc", "ATC"), ("fangraphsdc", "Depth Charts"), ("oopsy", "OOPSY")]
# the season table's columns (app.js SB_H / SB_P), FanGraphs' field for each, × 100 for a share
H = [("wOBA", "wOBA", 1), ("xwOBA", None, 1), ("G", "G", 1), ("PA", "PA", 1), ("HR", "HR", 1), ("R", "R", 1), ("RBI", "RBI", 1), ("BB%", "BB%", 100),
     ("K%", "K%", 100), ("HR/FB", None, 1), ("BABIP", "BABIP", 1), ("AVG", "AVG", 1), ("OBP", "OBP", 1), ("SLG", "SLG", 1), ("OPS", "OPS", 1),
     ("ISO", "ISO", 1), ("wRC+", "wRC+", 1), ("fWAR", "WAR", 1), ("bWAR", None, 1)]
P = [("ERA", "ERA", 1), ("nERA", None, 1), ("SIERA", None, 1), ("Z-O", None, 1), ("G", "G", 1), ("GS", "GS", 1), ("IP", "IP", 1), ("K%", "K%", 100),
     ("BB%", "BB%", 100), ("K-BB%", "K-BB%", 100), ("PU%", None, 1), ("GB%", "GB%", 100), ("Whiff%", None, 1), ("xBB%", None, 1), ("fWAR", "WAR", 1), ("bWAR", None, 1)]


def line(r, spec):
    out = []
    for _, f, m in spec:
        v = r.get(f) if f else None
        out.append(None if v is None else round(float(v) * m, 4))
    return out


def main():
    out = {"year": YEAR, "sys": [], "hk": [c for c, _, _ in H], "pk": [c for c, _, _ in P], "H": {}, "P": {}}
    for key, lab in SYS:
        try: bat, pit = fg_rows(key, "bat"), fg_rows(key, "pit")
        except Exception as e: print(f"{lab}: {e}"); continue
        if not bat and not pit: print(f"{lab}: not out yet"); continue
        out["sys"].append([key, lab]); i = len(out["sys"]) - 1
        for pid, r in bat.items():
            if (r.get("PA") or 0) >= 1: out["H"].setdefault(pid, {})[i] = line(r, H)
        for pid, r in pit.items():
            if (r.get("IP") or 0) > 0: out["P"].setdefault(pid, {})[i] = line(r, P)
        print(f"{lab}: {len(bat)} hitters, {len(pit)} pitchers")
    if not out["sys"]: print("nothing out — file left as it is"); return
    path = os.path.join(os.path.dirname(__file__), "..", "hist", f"fgproj-{YEAR}.js")
    with open(path, "w") as f: f.write("window.DRAFT_FGPROJ=" + json.dumps(out, separators=(",", ":")) + ";\n")
    print("wrote", path, os.path.getsize(path) // 1024, "KB")


if __name__ == "__main__":
    main()
