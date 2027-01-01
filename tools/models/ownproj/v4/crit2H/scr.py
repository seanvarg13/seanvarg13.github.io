import sys,os,json,pickle,numpy as np,pandas as pd
P="/tmp/claude-0/s/323041956358/scratchpad/work/pj/crit2H/";Y0=2024;rng=np.random.default_rng(1)
for g in("hitting","pitching"):
    d=pd.read_pickle(P+f"r/all-{g}.pkl");q=(d.y>=Y0).values;cols=[c for c in d.columns if c not in("y","sp","id","name","team","pos","lg","by")]
    v=d[cols].values.copy();i=np.where(q)[0];v[i]=v[rng.permutation(i)];d[cols]=v
    if g=="hitting": d=d[~(q&(d.PA==0).values&(d.sp==1).values&(d.pos!="P").values)|True];d.loc[(d.y>=Y0)&(d.sp==1)&(d.PA==0),"PA"]=1.
    d.to_pickle(P+f"r2/all-{g}.pkl")
s=pickle.load(open(P+"r/sc.pkl","rb"));pickle.dump({t:{k:v for k,v in s[t].items() if k[1]<Y0} for t in s},open(P+"r2/sc.pkl","wb"))
K,D=pickle.load(open(P+"r/days.pkl","rb"));pickle.dump((K,{k:v for k,v in D.items() if k[1]<Y0}),open(P+"r2/days.pkl","wb"))
c=json.load(open(P+"r/ctx.json"));c["ro"]=[x for x in c["ro"] if x[0]<=Y0];c["sp"]=[x for x in c["sp"] if x[0]<Y0];json.dump(c,open(P+"r2/ctx.json","w"))
o=json.load(open(P+"r/opening.json"));o={k:[x for x in v if x[0]<=Y0] for k,v in o.items()};json.dump(o,open(P+"r2/opening.json","w"))
o=json.load(open(P+"r/open2.json"));o={k:[x for x in v if x[0]<Y0] for k,v in o.items()};json.dump(o,open(P+"r2/open2.json","w"))
sys.path.insert(0,P+"r2");os.chdir(P+"r2")
import final as F
from base import load
ro,A,N,X,Y,O,O1,B=F.inputs();K_,*_=F.rates(ro,O1,Y,B,[2024]);Q=F.compile_(ro,K_,Y);pr=pickle.load(open(P+"orig/preds.pkl","rb"))
t=[j for j,y in enumerate(ro.y) if y==2024 and (int(ro.id[j]),2024) in pr];print(len(t),{s:float(max(abs(Q[s][j]-pr[(int(ro.id[j]),2024)][s]) for j in t)) for s in("wOBA","SO","BB","HR","BABIP")})
