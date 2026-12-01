#!/usr/bin/env python3
"""Sean's 2027 auction recap (14 teams, $200, 350 lots, nomination order + price) -> hist/auction-2027.js, keyed type+id.
Usage: build_auction27.py recap.txt   (lines "no Name price", "T team" headers). Names matched to data.js (accents / Jr. folded)."""
import json, re, sys, unicodedata
def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(jr|sr|ii|iii)\b\.?", "", s); return re.sub(r"[^a-z]", "", s)
txt = open("data.js").read(); d = json.loads(txt[txt.index("{"):txt.rindex("}") + 1]) if txt.lstrip().startswith("window") is False else None
if d is None:
    i = txt.index("="); d = json.loads(txt[i + 1:].strip().rstrip(";"))
by = {}
for p in d["players"]: by.setdefault(norm(p["name"]), []).append(p)
out, miss = {}, []
for l in open(sys.argv[1]):
    m = re.match(r"(\d+) (.+) (\d+)$", l.strip())
    if not m: continue
    no, name, pr = int(m[1]), m[2], int(m[3]); c = by.get(norm(name), [])
    if not c: miss.append((no, name)); continue
    # Ohtani is one player on his hitter key; otherwise the one with most playing time
    p = next((x for x in c if x["type"] == "H"), c[0]) if norm(name) == "shoheiohtani" else max(c, key=lambda x: x.get("pa") or x.get("bf") or 0)
    out[p["type"] + str(p["id"])] = [no, pr, name]
print(len(out), "matched; missing:", miss)
open("hist/auction-2027.js", "w").write("window.DRAFT_AUC27 = " + json.dumps({"teams": 14, "budget": 200, "spots": 25, "p": out}, separators=(",", ":")) + ";\n")
