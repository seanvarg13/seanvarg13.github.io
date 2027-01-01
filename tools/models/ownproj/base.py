import json,os,numpy as np,pandas as pd
PE=json.load(open("people.json"))
C={2027:(.698,.729,.890,1.261,1.596,2.049),2026:(.698,.729,.890,1.261,1.596,2.049),2025:(.691,.722,.882,1.252,1.584,2.037),2024:(.689,.720,.882,1.254,1.590,2.050),2023:(.696,.726,.883,1.244,1.569,2.004),2022:(.689,.720,.884,1.261,1.601,2.072),2021:(.692,.722,.879,1.242,1.568,2.007),2020:(.699,.728,.883,1.238,1.558,1.979),2019:(.690,.719,.870,1.217,1.529,1.940),2018:(.690,.720,.880,1.247,1.578,2.031),2017:(.693,.723,.877,1.232,1.552,1.980),2016:(.691,.721,.878,1.242,1.569,2.015),2015:(.687,.718,.881,1.256,1.594,2.065)}
M={"hitting":{"PA":"plateAppearances","AB":"atBats","H":"hits","D":"doubles","T":"triples","HR":"homeRuns","BB":"baseOnBalls","IBB":"intentionalWalks","SO":"strikeOuts","HBP":"hitByPitch","SF":"sacFlies","SB":"stolenBases","CS":"caughtStealing","R":"runs","RBI":"rbi","G":"gamesPlayed","GO":"groundOuts","AO":"airOuts"},
"pitching":{"PA":"battersFaced","AB":"atBats","H":"hits","D":"doubles","T":"triples","HR":"homeRuns","BB":"baseOnBalls","IBB":"intentionalWalks","SO":"strikeOuts","HBP":"hitBatsmen","OUTS":"outs","ER":"earnedRuns","R":"runs","G":"gamesPlayed","GS":"gamesStarted","GO":"groundOuts","AO":"airOuts","W":"wins","SV":"saves","HLD":"holds","TBF":"battersFaced"}}
def load(gr):
    p=f"all-{gr}.pkl"
    if os.path.exists(p): return pd.read_pickle(p)
    rows=[]
    for y in range(2003,2027):
        for sp in (1,11,12,13,14,16):
            f=f"raw/{y}-{sp}-{gr}.json"
            if not os.path.exists(f): continue
            for i,n,t,pos,lg,s in json.load(open(f)):
                rows.append([y,sp,i,n,t,pos,lg]+[float(s.get(v) or 0) for v in M[gr].values()])
    d=pd.DataFrame(rows,columns=["y","sp","id","name","team","pos","lg"]+list(M[gr]))
    d["S"]=d.H-d.D-d["T"]-d.HR; d["BIP"]=d.PA-d.SO-d.BB-d.HBP
    d["by"]=[int((PE.get(str(i),[None])[0] or "0")[:4]) if PE.get(str(i)) and PE[str(i)][0] else np.nan for i in d.id]
    d.to_pickle(p);return d
def woba(d,y):
    c=C[y];return ((c[0]*d.BB+c[1]*d.HBP+c[2]*d.S+c[3]*d.D+c[4]*d["T"]+c[5]*d.HR)/d.PA.replace(0,np.nan)).fillna(0)
def wrmse(a,p,w):
    e=(p-np.average(p,weights=w))-(a-np.average(a,weights=w));return np.sqrt(np.average(e**2,weights=w))
def wmae(a,p,w):
    e=(p-np.average(p,weights=w))-(a-np.average(a,weights=w));return np.average(abs(e),weights=w)
