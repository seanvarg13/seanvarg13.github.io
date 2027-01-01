import sys,pickle,json,numpy as np
sys.argv=["x"];from final import *
F=pickle.load(open((sys.argv[1:] or ["cache/final.pkl"])[0],"rb"))
for s in WT:
    k=1 if s in("PA","BF") else 1e4;nm=s if k==1 else s+"/G";pt="batting" if s=="PA" else "pitching"
    for v in("od","jan","od zeros","jan zeros"):
        if (v,s) not in F: continue
        o=[]
        for sy in("Steamer","ZiPS","Razzball","ATC","The BAT","The BAT X","Depth Charts","OOPSY","Aggregate"):
            d=[]
            for Y in(2018,2019,2021,2022,2023,2024,2025,2026):
                q=[q["wla_rmse"]*k for q in RV[str(Y)] if q["system"]==sy and q["player_type"]==pt and q["stat"]==nm]
                if q: d.append(sco(F[(v,s)],Y)*k-q[0])
            d=np.array(d)
            if len(d)>1: o.append(f"{sy} {d.mean():+.1f} t{d.mean()/(d.std(ddof=1)/len(d)**.5):+.1f} {sum(d<0)}/{len(d)}")
        print(s,v,"|"," ; ".join(o))
