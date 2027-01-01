"""our 2027 lines: rates (stage 1 + the average of a ridge and small trees), playing time, counting stats"""
import os,sys
os.environ["OMP_NUM_THREADS"]="1";os.environ["OPENBLAS_NUM_THREADS"]="1"
import json,pickle
TY=2027
cx=json.load(open("ctx.json"))
from base import *
if not any(r[3]=="FA" for r in cx["ro"]):    # a free agent who was a regular will have a club by April: his old one stands in
    have={r[1] for r in cx["ro"] if r[0]==TY}
    for gr,n in(("hitting",200),("pitching",120)):
        d=load(gr);m=d[(d.y==2026)&(d.sp==1)&(d.PA>=n)]
        for i,t in zip(m.id,m.team):
            if i not in have: cx["ro"].append([TY,int(i),int(t) if t else None,"FA"]);have.add(i)
    json.dump(cx,open("ctx.json","w"))
from s2 import feats
if not os.path.exists("f3.pkl"):
    D0,r0=pickle.load(open("s1.pkl","rb"));from s3 import extra
    sv={}
    for g in D0:
        F,nm=feats(g,D0[g][0],D0[g][1],D0[g][2]);E,en=extra(g,D0[g][0]);sv[g]=(np.c_[F,E],nm+en)
    pickle.dump(sv,open("f3.pkl","wb"))
from s5 import *
import pt
N=8
def rate(a):
    gr,c=a;ro,Q=prep(gr);Y=DATA[gr][5];O=[o for g,cc,o,_,_ in res if g==gr and cc==c][0];yy,w,lg=Y[c];yr=ro.y.values;F,nm=F3[gr];nm=list(nm)
    O=O+(lg+O)*(np.exp((F[:,nm.index("pn"+c)]-F[:,nm.index("po"+c)])/20)-1);fl=np.maximum(Q[yr>=2016].std(0)*.5,1e-6);te=yr==TY;tr=(yr<TY)&(yr>=2016);t2=tr&(yr>=TY-9)&(w>0)
    r=ridge(Q[tr],(yy-O)[tr],w[tr],3000,fl)(Q[te]);g=np.mean([HGB(max_iter=100,learning_rate=.04,max_leaf_nodes=6,min_samples_leaf=60,l2_regularization=30,max_features=.25,random_state=s).fit(Q[t2],(yy-O)[t2],sample_weight=w[t2]).predict(Q[te]) for s in range(N)],0)
    return gr,c,O[te]+(r+g)/2,lg[te][0]
CNT={"hitting":[("R","PA"),("RBI","PA"),("SB","TOF"),("PA","G")],"pitching":[("ER","PA"),("W","G"),("SV","G"),("HLD","G"),("OUTS","PA")]}
def cnt(a):
    gr,num,den=a;ro,Q=prep(gr);yr=ro.y.values;ro=ro.copy();ro["TOF"]=ro.BB+ro.HBP+ro.S;w=ro[den].values.astype(float);y0=(ro[num]/ro[den].replace(0,np.nan)).fillna(0).values.astype(float);yy=y0.copy();L={}
    for z in np.unique(yr):
        u=yr==z
        if z<TY: L[z]=np.average(y0[u],weights=w[u]+1e-9);yy[u]-=L[z]
    tr=(yr<TY)&(yr>=TY-8)&(w>0);te=yr==TY
    return gr,num,np.mean([HGB(max_iter=120,learning_rate=.04,max_leaf_nodes=8,min_samples_leaf=40,l2_regularization=20,max_features=.3,random_state=s).fit(Q[tr],yy[tr],sample_weight=w[tr]).predict(Q[te]) for s in range(N)],0),L[2026]
def play(a):
    gr,col=a;r,X=pickle.load(open(f"pt-{gr}.pkl","rb"));yr=r.y.values;y0=r[col].values;yy=np.where(yr==2020,y0*2.7,y0);tr=(yr<TY)&(yr>=TY-9);te=yr==TY
    return gr,col,r.id.values[te],np.maximum(np.mean([HGB(max_iter=200,learning_rate=.04,max_leaf_nodes=8,min_samples_leaf=40,l2_regularization=20,max_features=.3,random_state=s).fit(X[tr],yy[tr]).predict(X[te]) for s in range(N)],0),0)
if __name__=="__main__":
    for g in DATA:
        prep(g)
        if not os.path.exists(f"pt-{g}.pkl"):
            r=pt.cand(g);ids=DATA[g][0];ids=ids[ids.y==TY];r=r[r.y<TY];n=pd.DataFrame({"id":ids.id.values,"y":TY,"age":ids.age.values})
            for c in r.columns:
                if c not in n:n[c]=0.
            r=pd.concat([r,n[r.columns]],ignore_index=True);pickle.dump((r,pt.pfe(g,r)),open(f"pt-{g}.pkl","wb"))
    with ProcessPoolExecutor(4) as ex:
        A=list(ex.map(rate,[(g,c) for c in COMP for g in DATA]));B=list(ex.map(cnt,[(g,)+k for g in DATA for k in CNT[g]]));P=list(ex.map(play,[("hitting","PA"),("pitching","PA"),("pitching","G"),("pitching","GS")]))
    pickle.dump((A,B,P),open("final.pkl","wb"));print("done",[(g,c,round(p.sum())) for g,c,i,p in P])
