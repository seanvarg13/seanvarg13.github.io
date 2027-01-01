"""FanGraphs' next-season projections for the player page's Projections table (Sean, 16 Dec 2026: "a new table below the season
stats table that is the various projections that fangraphs also includes ... the identical columns we have in our season stats table").

Every system FanGraphs serves for YEAR (Steamer, ZiPS, ZiPS DC, THE BAT, THE BAT X, ATC, Depth Charts, OOPSY — whichever are out), each
player's line keyed by MLB id -> hist/fgproj-YEAR.js. The table took the season table's columns until 22 Dec 2026, half of them things FanGraphs
doesn't project; it has its own now (ERA, WHIP, W, QS, SV, HLD, SO and SB came in). Repo only, run by hand: python3 tools/build_fgproj.py
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from build_offseason import TEAM_FIX, fg_rows, jsobj

YEAR = 2027
SYS = [("steamer", "Steamer"), ("zips", "ZiPS"), ("zipsdc", "ZiPS DC"), ("thebat", "THE BAT"), ("thebatx", "THE BAT X"),
       ("atc", "ATC"), ("fangraphsdc", "Depth Charts"), ("oopsy", "OOPSY")]
# the projections table's columns (app.js PJ_COLS), FanGraphs' field for each, x 100 for a share, and the decimals kept
H = [("wOBA", "wOBA", 1, 4), ("wRC+", "wRC+", 1, 0), ("G", "G", 1, 1), ("PA", "PA", 1, 1), ("HR", "HR", 1, 1), ("R", "R", 1, 1), ("RBI", "RBI", 1, 1), ("SB", "SB", 1, 1),
     ("BB%", "BB%", 100, 2), ("K%", "K%", 100, 2), ("AVG", "AVG", 1, 4), ("OBP", "OBP", 1, 4), ("SLG", "SLG", 1, 4), ("OPS", "OPS", 1, 4), ("ISO", "ISO", 1, 4),
     ("BABIP", "BABIP", 1, 4), ("fWAR", "WAR", 1, 2)]
P = [("ERA", "ERA", 1, 3), ("WHIP", "WHIP", 1, 3), ("G", "G", 1, 1), ("GS", "GS", 1, 1), ("IP", "IP", 1, 2), ("W", "W", 1, 1), ("QS", "QS", 1, 1), ("SV", "SV", 1, 1),
     ("HLD", "HLD", 1, 1), ("SO", "SO", 1, 1), ("K%", "K%", 100, 2), ("BB%", "BB%", 100, 2), ("K-BB%", "K-BB%", 100, 2), ("GB%", "GB%", 100, 2), ("HR/9", "HR/9", 1, 3),
     ("fWAR", "WAR", 1, 2)]
# FanGraphs gives every minor leaguer a line of one plate appearance or none: five players in six, 1.2 MB of the 1.5 every player page downloaded
# (22 Dec 2026). A player is in once a system gives him this much of a season
MIN_PA, MIN_IP = 20, 5


def line(r, spec):
    out = []
    for _, f, m, d in spec:
        v = r.get(f)
        v = None if v is None else round(float(v) * m, d)
        out.append(int(v) if v is not None and v == int(v) else v)
    return out


# Sean, 1 Jan 2027: our row is only published if it beats every public system in testing. It doesn't yet
SHOW_OURS = False
# our own system (1 Jan 2027, tools/models/ownproj): last in the list, so the FanGraphs systems keep their places; the page draws it first
OURS = os.path.join(os.path.dirname(__file__), "models", "ownproj", f"ours-{YEAR}.json")


def add_ours(out):
    at = next((i for i, s in enumerate(out["sys"]) if s[0] == "ours"), None)
    if not SHOW_OURS or not os.path.exists(OURS):    # off: take out whatever is in the file
        if at is not None:
            del out["sys"][at]
            for k in ("H", "P"):
                for pid in list(out[k]):
                    out[k][pid].pop(at, None); out[k][pid].pop(str(at), None)
                    if not out[k][pid]: del out[k][pid]
        return
    o = json.load(open(OURS))
    if at is None: out["sys"].append(["ours", "Ours"]); at = len(out["sys"]) - 1
    for k in ("H", "P"):
        for rows in out[k].values(): rows.pop(at, None); rows.pop(str(at), None)
        for pid, row in o[k].items():
            if len(row) == len(out["hk" if k == "H" else "pk"]): out[k].setdefault(pid, {})[str(at)] = row


def main():
    path = os.path.join(os.path.dirname(__file__), "..", "hist", f"fgproj-{YEAR}.js")
    if "--ours" in sys.argv:    # only our rows, into the file as it is
        out = json.loads(open(path).read().split("=", 1)[1].strip().rstrip(";")); add_ours(out)
        with open(path, "w") as f: f.write("window.DRAFT_FGPROJ=" + json.dumps(out, separators=(",", ":")) + ";\n")
        print("wrote", path, os.path.getsize(path) // 1024, "KB"); return
    out = {"year": YEAR, "sys": [], "hk": [c[0] for c in H], "pk": [c[0] for c in P], "H": {}, "P": {}, "T": {}, "N": {}}
    have = {str(p["id"]) for p in jsobj("data.js")["players"] if p["type"] == "P"}
    for key, lab in SYS:
        try: bat, pit = fg_rows(key, "bat"), fg_rows(key, "pit")
        except Exception as e: print(f"{lab}: {e}"); continue
        if not bat and not pit: print(f"{lab}: not out yet"); continue
        out["sys"].append([key, lab]); i = len(out["sys"]) - 1
        for pid, r in bat.items():
            if (r.get("PA") or 0) >= MIN_PA: out["H"].setdefault(pid, {})[i] = line(r, H)
        for pid, r in pit.items():
            if (r.get("IP") or 0) < MIN_IP: continue
            out["P"].setdefault(pid, {})[i] = line(r, P)
            # the Bullpens page's projected closers: a reliever's club, and the name of one with no line this season (hurt all year, or a rookie)
            if (r.get("SV") or 0) + (r.get("HLD") or 0) >= 3 and r.get("Team"):
                out["T"][pid] = TEAM_FIX.get(r["Team"], r["Team"])
                if pid not in have: out["N"][pid] = r.get("PlayerName") or ""
        print(f"{lab}: {len(bat)} hitters, {len(pit)} pitchers")
    if not out["sys"]: print("nothing out — file left as it is"); return
    add_ours(out)
    with open(path, "w") as f: f.write("window.DRAFT_FGPROJ=" + json.dumps(out, separators=(",", ":")) + ";\n")
    print("wrote", path, os.path.getsize(path) // 1024, "KB")


if __name__ == "__main__":
    main()
