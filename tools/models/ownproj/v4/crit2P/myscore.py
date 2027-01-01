# own scorer, from raw MLB season lines only + Whiffs' rules
import json,pickle,sys,numpy as np
sys.path=[p for p in sys.path if p]
W="/tmp/claude-0/s/323041956358/scratchpad/work/pj/"
WOBA=dict(eval(open(W+"lab/base.py").read().split("\nC=")[1].split("\nM=")[0]))
def actual(y):
    out={};dup=0
    for i,n,t,pos,lg,s in json.load(open(W+f"raw/{y}-1-pitching.json")):
        if pos!="P": continue
        g=lambda k:float(s.get(k) or 0)
        bf,so,bb,hb,hr,h,d,tr,er=map(g,("battersFaced","strikeOuts","baseOnBalls","hitBatsmen","homeRuns","hits","doubles","triples","earnedRuns"))
        v=np.array([bf,so,bb,hb,hr,h,d,tr,er]);dup+=i in out;out[i]=out.get(i,0)+v
    R={}
    c=WOBA[y]
    for i,(bf,so,bb,hb,hr,h,d,tr,er) in out.items():
        bip=bf-so-bb-hb;q=lambda a,b:a/b if b else 0.
        R[i]={"w":bf,"wOBA":q(c[0]*bb+c[1]*hb+c[2]*(h-d-tr-hr)+c[3]*d+c[4]*tr+c[5]*hr,bf),"SO/BF":q(so,bf),"BB/BF":q(bb,bf),"HR/BIP":q(hr,bip),"ER/BF":q(er,bf)}
    return R,dup
def sc(a,p,w):
    a,p,w=map(np.array,(a,p,w));e=(p-(p*w).sum()/w.sum())-(a-(a*w).sum()/w.sum());return (((e*e)*w).sum()/w.sum())**.5*1e5
ST=["wOBA","ER/BF","SO/BF","BB/BF","HR/BIP"];YS=[2018,2019,2021,2022,2023,2024,2025,2026]
A={y:actual(y) for y in YS}
def score(T,ys=YS,miss=None):
    o={}
    for st in ST:
        for y in ys:
            R=A[y][0];I=[i for i in R]
            o[st,y]=sc([R[i][st] for i in I],[T[(i,y)][st] for i in I],[R[i]["w"] for i in I])
    return o
if __name__=="__main__":
    f=sys.argv[1];T=pickle.load(open(f,"rb"));WH=json.load(open("/tmp/claude-0/s/323041956358/scratchpad/work/pj/labP/wh.json"))
    o=score(T)
    for y in YS:
        n={r["n_players"] for r in WH[str(y)] if r["player_type"]=="pitching" and r["stat"] in ST}
        k=A[y][0];print(y,"mine",len(k),"BF0",sum(v["w"]==0 for v in k.values()),"dups",A[y][1],"Whiffs n",n,"missing preds",sum((i,y) not in T for i in k),"extra",sum(1 for (i,yy) in T if yy==y and i not in k),"nan",sum(not np.isfinite(T[i,y][s]) for i in k for s in ST))
    for st in ST:
        v=[o[st,y] for y in YS];print("\n",st,"mean",round(np.mean(v),1),"18-24",round(np.mean(v[:6]),1),"18-22",round(np.mean(v[:4]),1),"23-26",round(np.mean(v[4:]),1),"25-26",round(np.mean(v[6:]),1),[round(x) for x in v])
        for s in("Steamer","ZiPS","ATC","The BAT","The BAT X","OOPSY","Depth Charts","Razzball","Aggregate"):
            r={y:x["wla_rmse"]*1e5 for y in YS if not(st=="wOBA" and y>2024) for x in WH[str(y)] if x["system"]==s and x["player_type"]=="pitching" and x["stat"]==st}
            if not r: continue
            d=np.array([r[y]-o[st,y] for y in r]);print("  ",s.ljust(12),list(r)[0],"-",list(r)[-1],"theirs",round(np.mean(list(r.values())),1),"ours",round(np.mean([o[st,y] for y in r]),1),"gain",round(d.mean(),1),f"{(d>0).sum()}/{len(d)}","t",round(d.mean()/(d.std(ddof=1)/len(d)**.5),2) if len(d)>1 else "-",[round(x) for x in d])
