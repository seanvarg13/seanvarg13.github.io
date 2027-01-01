# scores preds.pkl against the rivals, by season (2023-26 = a look: write it down in looks.txt)
import sys;from h import *
T=pickle.load(open(sys.argv[1] if len(sys.argv)>1 else "preds.pkl","rb"));ys=[2018,2019,2021,2022,2023,2024,2025,2026] if len(sys.argv)<3 else DEV
bab=((ro.S+ro.D+ro["T"])/(ro.BIP-ro.HR).replace(0,np.nan)).fillna(0).values
A={"wOBA":ACT["wOBA"],"ER/BF":ACT["ER"],"SO/BF":ACT["SO"],"BB/BF":ACT["BB"],"HR/BIP":ACT["HR"],"BABIP":bab}
for st,a in A.items():
    E={};
    for y in ys: u=np.where(yr==y)[0];E[y]=wrmse(a[u],np.array([T[(ids[k],y)][st] for k in u]),wt[u])*1e5
    sm=lambda f:[round(np.mean([f[y] for y in q if y in f]),1) if any(y in f for y in q) else None for q in(ys,[y for y in ys if y<2023],[y for y in ys if y>2022],[y for y in ys if y<2025],[2025,2026])]
    print("\n"+st,"all | 18-22 | 23-26 | 18-24 | 25-26");print("  OURS".ljust(14),sm(E),[round(e) for e in E.values()])
    for s in("Steamer","ZiPS","ATC","The BAT","The BAT X","OOPSY","Depth Charts","Razzball","Aggregate"):
        f={y:r["wla_rmse"]*1e5 for y in ys for r in W[str(y)] if r["system"]==s and r["player_type"]=="pitching" and r["stat"]==st}
        if f: d=[f[y]-E[y] for y in f];print("  "+s.ljust(12),sm(f),[round(v) for v in f.values()],"ours lower in",sum(x>0 for x in d),"of",len(d),"t",round(np.mean(d)/(np.std(d,ddof=1)/np.sqrt(len(d))+1e-9),2) if len(d)>1 else "")
