import json,pickle,numpy as np,sys
P="/tmp/claude-0/s/323041956358/scratchpad/work/pj/"
W=json.load(open(P+"../wh.json"))
WC={2026:(.698,.729,.890,1.261,1.596,2.049)}
import re
src=open(P+"lab/base.py").read();exec(re.search(r"^C=\{.*\}$",src,re.M).group(0))
NM={"wOBA":"wOBA","SO":"SO/PA","BB":"BB/PA","HBP":"HBP/PA","HR":"HR/BIP","BABIP":"BABIP","SB":"SB/TOF","R":"R/PA","RBI":"RBI/PA"}
def actuals(y):
    o=[]
    for i,n,t,pos,lg,s in json.load(open(P+f"raw/{y}-1-hitting.json")):
        if pos=="P": continue
        g=lambda k:float(s.get(k) or 0)
        PA,H,D,T,HR,BB,SO,HB=map(g,("plateAppearances","hits","doubles","triples","homeRuns","baseOnBalls","strikeOuts","hitByPitch"))
        S=H-D-T-HR;B=PA-SO-BB-HB;c=C[y];d=lambda a,b:a/b if b else 0.
        o.append((i,n,pos,PA,{"wOBA":d(c[0]*BB+c[1]*HB+c[2]*S+c[3]*D+c[4]*T+c[5]*HR,PA),"SO":d(SO,PA),"BB":d(BB,PA),"HBP":d(HB,PA),"HR":d(HR,B),"BABIP":d(H-HR,B-HR),"SB":d(g("stolenBases"),BB+HB+S),"R":d(g("runs"),PA),"RBI":d(g("rbi"),PA)}))
    return o
A={y:actuals(y) for y in range(2016,2027)}
def sc(pr,y,s,missing="mean"):
    r=[x for x in A[y] if x[3]>0];w=np.array([x[3] for x in r]);a=np.array([x[4][s] for x in r]);m=np.average(a,weights=w)
    p=np.array([pr[(x[0],y)][s] if (x[0],y) in pr else m for x in r]);e=(a-m)-(p-np.average(p,weights=w));return 1e5*np.sqrt(np.average(e*e,weights=w))
def rv(n,y,s):
    v=[r for r in W[str(y)] if r["system"]==n and r["player_type"]=="batting" and r["stat"]==NM[s]];return v[0] if v else None
Y8=[2018,2019,2021,2022,2023,2024,2025,2026]
if __name__=="__main__":
    pr=pickle.load(open(sys.argv[1],"rb"))
    for y in range(2016,2027):
        n=len(A[y]);q=rv("Steamer",y,"wOBA");miss=[x[:4] for x in A[y] if x[3]>0 and (x[0],y) not in pr]
        dup=len(A[y])-len({x[0] for x in A[y]})
        sds=[]
        for s in("wOBA","SO","HR","SB","RBI"):
            r=[x for x in A[y] if x[3]>0];w=[x[3] for x in r];a=np.array([x[4][s] for x in r]);sd=np.sqrt(np.average((a-np.average(a,weights=w))**2,weights=w))
            z=rv("Steamer",y,s);t=z["wla_rmse"]/np.sqrt(1-z["wla_r_squared"]) if z["wla_r_squared"]>0 else float("nan");sds.append("%s %.5f/%.5f"%(s,sd,t))
        print(y,"rows",n,"PA>0",sum(x[3]>0 for x in A[y]),"dup",dup,"whiffs",q["n_players"],"no pred",miss[:5],"| actual sd ours/theirs",*sds)
    for s in NM:
        e=[sc(pr,y,s) for y in Y8];print(s.ljust(6),"%.1f"%np.mean(e),"25-26 %.1f"%np.mean(e[-2:]),[round(v) for v in e])
        for n in("Steamer","ZiPS","Razzball","ATC","The BAT","The BAT X","OOPSY","Depth Charts","Aggregate"):
            v=[rv(n,y,s) for y in Y8];ok=[(a,b["wla_rmse"]*1e5) for a,b in zip(e,v) if b];d=np.array([b-a for a,b in ok]);r=np.mean([b for a,b in ok])
            d4=d[-4:];print("   ",n.ljust(13),len(ok),"%.1f vs %.1f"%(np.mean([a for a,b in ok]),r),"gain %.2f%%"%(100*d.mean()/r),"wins",(d>0).sum(),"t %.1f"%(d.mean()/(d.std(ddof=1)/len(d)**.5)),"23-26 %.1f%%"%(100*d4.mean()/r),"25-26",np.round(d[-2:],1))
