from score import *
import itertools
for y in(2019,2022,2023,2024,2025,2026):
    t=[];u=[]
    for r in W[str(y)]:
        if r["player_type"]=="batting" and r["stat"]=="wOBA":
            if r["wla_r_squared"]>0: t.append(r["wla_rmse"]/np.sqrt(1-r["wla_r_squared"]))
            if r["r_squared"]>0: u.append(r["rmse"]/np.sqrt(1-r["r_squared"]))
    print(y,"theirs weighted sd",np.round([min(t),max(t)],6),"unweighted sd",np.round([min(u),max(u)],6) if u else None)
    raw=[s for i,n,_,pos,lg,s in json.load(open(P+f"raw/{y}-1-hitting.json")) if pos!="P"]
    M=np.array([[float(s.get(k) or 0) for k in("baseOnBalls","hitByPitch","hits","doubles","triples","homeRuns","plateAppearances")] for s in raw]);M[:,2]-=M[:,3:6].sum(1);pa=M[:,6]
    for cy in range(2018,2027):
        a=np.where(pa>0,M[:,:6]@np.array(C[cy])/np.maximum(pa,1),0);print("   ",cy,"%.6f"%np.sqrt(np.cov(a,aweights=pa,bias=True)),"%.6f"%a.std())
