from cl import *
def wr(a,p,w): e=(p-np.average(p,weights=w))-(a-np.average(a,weights=w));return np.sqrt(np.average(e**2,weights=w))
ys=(2018,2019,2021,2022);r,X=clf("od");y=r.y.values;c=[k for k in r if k[:2]=="x_"];K=(r.PA>0).values
for H,lam,sd in((0,3,1),(0,15,1),(0,50,1),(4,15,3),(4,5,3)):
    ll=[];E=[];E2=[];T=[]
    for Y in ys:
        s=shares("od",H=H,lam=lam,Y=Y,X=X,r=r,seeds=sd);te=(y==Y)
        u=te&K;a=(r.tSV/r.G.clip(1)).values
        # crude: share times a club's 40 saves over his expected games
        G0=np.clip(np.nan_to_num(stage1("pitching","od")[Y]["U"])/4.3,20,62);p=np.nan_to_num(s)*40/G0
        E.append(wr(a[u],p[u],r.PA.values[u])*1e4)
        k=u&(s==s);tt=r[k].groupby("team").tSV.transform("sum").values;ll.append(-(r.tSV.values[k]*np.log(s[k]+1e-9)).sum()/r.tSV.values[k].sum())
    print(H,lam,"logloss",round(np.mean(ll),4),"crude",round(np.mean(E),1),[round(e,1) for e in E],flush=True)
