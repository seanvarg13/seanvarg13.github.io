import json,glob,urllib.request,os
from concurrent.futures import ThreadPoolExecutor
ids=sorted({r[0] for f in glob.glob("raw/*.json") for r in json.load(open(f))})
ch=[ids[i:i+150] for i in range(0,len(ids),150)];print(len(ids),len(ch))
def g(c):
    u="https://statsapi.mlb.com/api/v1/people?personIds="+",".join(map(str,c))+"&fields=people,id,fullName,birthDate,height,weight,batSide,pitchHand,code,primaryPosition,abbreviation,mlbDebutDate,draftYear"
    for t in range(4):
        try: return json.load(urllib.request.urlopen(u,timeout=60))["people"]
        except Exception as e: err=e
    print("FAIL",err);return []
with ThreadPoolExecutor(8) as ex: P=[p for r in ex.map(g,ch) for p in r]
json.dump({p["id"]:[p.get("birthDate"),p.get("height"),p.get("weight"),p.get("batSide",{}).get("code"),p.get("pitchHand",{}).get("code"),p.get("primaryPosition",{}).get("abbreviation"),p.get("mlbDebutDate"),p.get("draftYear")] for p in P},open("people.json","w"));print(len(P))
