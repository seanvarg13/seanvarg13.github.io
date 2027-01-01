import os
os.environ["OMP_NUM_THREADS"]="1";os.environ["OPENBLAS_NUM_THREADS"]="1"
from s3 import *
from s2 import sc
from concurrent.futures import ProcessPoolExecutor
from sklearn.ensemble import HistGradientBoostingRegressor as HGB, ExtraTreesRegressor as ET
def comb(gr,ro,disc=.5,dec=.65,k0=200):
    f=f"comb-{gr}-{disc}-{dec}-{k0}.npy"
    if os.path.exists(f): return np.load(f)
    T="H" if gr=="hitting" else "P";Fz=HF if T=="H" else PF;D=sc()[T];m=len(Fz);Z=np.zeros((len(ro),m));W=np.zeros((len(ro),m))
    for r,(i,y) in enumerate(zip(ro.id,ro.y)):
        for t in range(4):
            for l,dd in(("mlb",1),("aaa",disc),("aa",disc*.8),("ap",disc*.6),("a",disc*.5)):
                v=D.get((i,y-1-t,l))
                if v is None: continue
                w=v[0]*dec**t*dd;q=~np.isnan(v[1]);Z[r,q]+=w*v[1][q];W[r,q]+=w
    Z=Z/(W+k0);np.save(f,Z);return Z
def run(a):
    gr,tag,kw=a;ro,A,cols,N,X,Y=DATA[gr];O={c:o for g,c,o,_,_ in res if g==gr};F,nm=F3[gr];nm=list(nm)
    en=[n for n in nm if n[:2] in("pn","po") or n in("def","rs","rl","ms","ml","r1","rx")]
    bq=np.array(["_" not in n and n not in en for n in nm]);Pq=np.array([n in en for n in nm])
    blk=comb(gr,ro,kw.get("disc",.5),kw.get("dec",.65),kw.get("k0",200)) if kw.get("comb") else F[:,[n[:2]=="M_" for n in nm]]
    Q=np.c_[F[:,bq],blk]
    if kw.get("park"): Q=np.c_[Q,F[:,Pq]]
    if kw.get("st"): Q=np.c_[Q]+0;Q=np.c_[Q,np.array([O[c]/np.std(O[c]) for c in COMP]).T]
    fl=np.full(Q.shape[1],.1);yr=ro.y.values;R={};PR=np.zeros(len(ro))
    for y in range(2018,2027):
        tr=(yr<y)&(yr>=kw.get("from",2016));te=yr==y;k={};ktr={}
        for c in COMP:
            yy,w,lg=Y[c];f=ridge(Q[tr],(yy-O[c])[tr],w[tr],kw.get("lam",1000),fl);k[c]=O[c][te]+f(Q[te])+lg[te];ktr[c]=O[c]+f(Q)+lg
        p=compose(k,y)
        if kw.get("gb"):
            tt=np.zeros(len(ro))
            for z in range(2016,y): u=yr==z;tt[u]=(ro.w[u]-compose({c:v[u] for c,v in ktr.items()},z));tt[u]-=np.average(tt[u],weights=ro.PA[u])
            QQ=np.c_[Q,np.array([O[c]/np.std(O[c]) for c in COMP]).T]
            g=np.mean([HGB(max_iter=kw["gb"],learning_rate=.03,max_leaf_nodes=6,min_samples_leaf=60,l2_regularization=50,max_features=.3,random_state=s).fit(QQ[tr],tt[tr],sample_weight=ro.PA[tr]).predict(QQ[te]) for s in range(4)],0);p=p+g
        PR[te]=p;R[y]=wrmse(ro.w[te].values,p,ro.PA[te].values)
    return gr,tag,R,PR
DATA,res=pickle.load(open("s1.pkl","rb"))
if os.path.exists("f3.pkl"): F3=pickle.load(open("f3.pkl","rb"))
def show(J,sv=None):
    with ProcessPoolExecutor(4) as ex:
        for gr,tag,R,PR in ex.map(run,J):
            print(gr[:3],tag.ljust(26),round(np.mean([e for y,e in R.items() if y!=2020])*1e5,1),"18-24",round(np.mean([e for y,e in R.items() if y!=2020 and y<2025])*1e5,1),[round(e*1e5) for e in R.values()],flush=True)
            if sv is not None: sv[(gr,tag)]=PR
if __name__=="__main__":
    for g in DATA: 
        for d in(.5,1): comb(g,DATA[g][0],d)
    V={"M":{},"comb.5":dict(comb=1),"comb1":dict(comb=1,disc=1.),"comb.5 lam300":dict(comb=1,lam=300),"comb.5 lam3000":dict(comb=1,lam=3000),"comb.5+park3000":dict(comb=1,park=1,lam=3000),"comb.5 gb60":dict(comb=1,gb=60),"comb.5 park gb60 3000":dict(comb=1,park=1,lam=3000,gb=60),"comb+st 3000":dict(comb=1,st=1,lam=3000,park=1)}
    show([(g,t,k) for g in DATA for t,k in V.items()])
