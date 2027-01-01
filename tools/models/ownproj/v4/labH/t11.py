import final as F,sys
from ev import *
from base import load
ro,A,N,X,Y,O,O1,B=pickle.load(open("inputs.pkl","rb"));act=actual(ro);yr=ro.y.values;YS=[2016,2017]+SEL;F.SPDV["sc"]=B["sc"];B.update(F.blocks3(ro))
def rep(t,K,ys=YS):
    P=F.compile_(ro,K,Y);e=score(ro,act,P["wOBA"],"wOBA",ys);print(t.ljust(26),"wOBA SEL %.1f 6y %.1f"%(np.mean(e[-4:]),np.mean(e))," ".join(f"{s} {np.mean(score(ro,act,P[s],s,ys)[-4:]):.1f}/{np.mean(score(ro,act,P[s],s,ys)):.1f}" for s in("SO","BB","HR","BABIP")),[round(v) for v in e],flush=True)
go=lambda bl,lam=1500,frm=2009,o=O1,hl=None:F.stage2(ro,o,Y,B,bl,lam,frm,YS,hl)
if __name__=="__main__":
    # ground / air outs, pitches seen in spring
    d=load("hitting");g=d.groupby(["id","y","sp","lg"])[["GO","AO","PA","IBB","SF","G"]].sum();L=d.groupby(["y","sp","lg"])[["GO","AO","PA","IBB","SF","G"]].sum();Li={k:v for k,v in zip(L.index,L.values)};rows={}
    for (i,y,s,l),v in zip(g.index,g.values): rows.setdefault((i,y),[]).append((s,l,v))
    Z=np.zeros((len(ro),4))
    for r,(i,y) in enumerate(zip(ro.id,ro.y)):
        x=np.zeros(4);n=np.zeros(4)
        for t in range(4):
            for s,l,v in rows.get((i,y-1-t),()):
                q=Li[(y-1-t,s,l)];c=0 if s==1 else 1;w=.7**t;n[c]+=w*(v[0]+v[1]);x[c]+=w*(v[0]-(v[0]+v[1])*q[0]/max(q[0]+q[1],1))
                n[2+c]+=w*v[2];x[2+c]+=w*(v[3]-v[2]*q[3]/max(q[2],1))
        Z[r]=x/(n+np.array([50,50,300,300]))
    B["go"]=Z
    rep("base",go(F.ALL))
    for x in("go","yrs","lin","club","run","cnt","post","spr2","ind"): rep("+"+x,go(F.ALL+[x]))
    for m in(.6,1.4):
        o={c:O[c]+(O1[c]-O[c])*m for c in COMPS};rep(f"park x{m}",go(F.ALL,o=o))
