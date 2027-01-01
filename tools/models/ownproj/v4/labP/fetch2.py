import json,urllib.request,time,os,sys
from concurrent.futures import ThreadPoolExecutor
B="https://statsapi.mlb.com/api/v1/stats?playerPool=ALL&"
def J(u):
    for t in range(5):
        try: return json.load(urllib.request.urlopen(u,timeout=60))
        except Exception as e: err=e;time.sleep(1+t)
    print("FAIL",u[-90:],err,flush=True);return {}
def allp(q):
    o=[];off=0
    while True:
        s=(J(B+q+f"&limit=1000&offset={off}").get("stats") or [{}])[0];r=s.get("splits",[]);o+=r;off+=len(r)
        if not r or off>=s.get("totalSplits",0): return o
def adv(a):
    y,sp=a;r=[]
    for s in allp(f"stats=seasonAdvanced&season={y}&group=pitching&sportId={sp}"):
        t=s["stat"];f=lambda k:float(t.get(k) or 0) if t.get(k) not in("-.--",".---","-.-") else 0.
        r.append([y,sp,s["player"]["id"],(s.get("team") or {}).get("id")]+[f(k) for k in("battersFaced","totalSwings","swingAndMisses","strikePercentage","pitchesPerPlateAppearance","flyOuts","flyHits","groundOuts","groundHits","lineOuts","lineHits","popOuts","popHits","ballsInPlay","inheritedRunners","inheritedRunnersScored","stolenBases","caughtStealing","wildPitches","gidp","gidpOpp","gamesFinished","qualityStarts")])
    return r
def sab(a):
    y,g=a;return [[y,g,s["player"]["id"],(s.get("team") or {}).get("id"),(s["stat"].get("position") or s.get("position") or {}).get("abbreviation"),{k:v for k,v in s["stat"].items() if k!="position"}] for s in allp(f"stats=sabermetrics&season={y}&group={g}&sportId=1")]
def oaa(y): return [[y,s["player"]["id"],(s.get("team") or {}).get("id"),s["stat"].get("totalOutsAboveAverageUnrounded"),s["stat"].get("attempts")] for s in allp(f"stats=outsAboveAverage&season={y}&group=fielding&sportId=1")]
with ThreadPoolExecutor(6) as ex:
    A=[x for r in ex.map(adv,[(y,s) for y in range(2005,2027) for s in(1,11,12,13,14,16)]) for x in r];print(len(A),flush=True)
    S=[x for r in ex.map(sab,[(y,g) for y in range(2008,2027) for g in("pitching","fielding")]) for x in r];print(len(S),flush=True)
    O=[x for r in ex.map(oaa,range(2015,2027)) for x in r];print(len(O))
json.dump({"adv":A,"sab":S,"oaa":O},open("more.json","w"))
import collections;print(collections.Counter((x[0]) for x in O),collections.Counter((x[0],x[1][0]) for x in S),sorted(collections.Counter(x[0] for x in A).items()))
