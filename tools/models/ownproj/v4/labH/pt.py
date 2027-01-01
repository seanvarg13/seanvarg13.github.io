# playing time with everyone who could play (zeros in), last season's closing injured list as an input
import os
os.environ["OMP_NUM_THREADS"]="1";os.environ["OPENBLAS_NUM_THREADS"]="1"
from s5 import *
IL=json.load(open("../il.json"));EN={};JU={}
for y,k,i,t,c in IL: (EN if k=="end" else JU)[(y,i)]=2. if c=="D60" else 1. if c and c[0]=="D" else 0.
def cand(gr):
    d=load(gr);d=d[(d.pos=="P")==(gr=="pitching")];m=d[d.sp==1];tot=m.groupby(["id","y"])[["PA","G","GS","OUTS"] if gr=="pitching" else ["PA","G"]].sum()
    pos={};
    for y,i,t,p in CX["ro"]: pos[(y,i)]=p
    S=set()
    for y in range(2013,2027):
        for (yy,i),p in pos.items():
            if yy==y and ((p in("P","SP","RP","CP","TWP"))==(gr=="pitching")): S.add((i,y))
        for i in m[(m.y==y-1)].id: S.add((i,y))
        for i in m[m.y==y].id: S.add((i,y))
    by=d.groupby("id").by.first();L=sorted(S);r=pd.DataFrame(L,columns=["id","y"]);r["PA"]=[tot.PA.get((i,y),0.) for i,y in L];r["G"]=[tot.G.get((i,y),0.) for i,y in L]
    if gr=="pitching": r["GS"]=[tot.GS.get((i,y),0.) for i,y in L]
    r["age"]=(r.y-r.id.map(by)).fillna(26);r["BB"]=r["HBP"]=r["S"]=0.;return r
def pfe(gr,r):
    H=hist(gr,r);D=sc()["H" if gr=="hitting" else "P"];fz=HF if gr=="hitting" else PF;ks=["woba","k","bb","brl","spd","ev90","xsl"] if gr=="hitting" else ["siera","k","bb","fbv","gb","era","whf"];js=[fz.index(k) for k in ks if k in fz];M=np.zeros((len(r),2*len(js)))
    for n,(i,y) in enumerate(zip(r.id,r.y)):
        W=0;z=np.zeros(len(js))
        for t in range(3):
            v=D.get((i,y-1-t,"mlb"))
            if v: w=v[0]*.6**t;z+=w*np.nan_to_num(v[1][js]);W+=w
        v=D.get((i,y-1,"aaa"));M[n]=np.r_[z/(W+150),np.nan_to_num(v[1][js])*v[0]/(v[0]+150) if v else np.zeros(len(js))]
    d=load(gr);ex=[]
    g=d.groupby(["id","y","sp"])[["G","GS","PA"] if gr=="pitching" else ["G","PA"]].sum();gi={k:v for k,v in zip(g.index,g.values)}
    for i,y in zip(r.id,r.y):
        e=[EN.get((y-1,i),-1.),JU.get((y-1,i),-1.),EN.get((y-2,i),-1.)]
        if gr=="pitching":
            for t in(1,2):
                a=gi.get((i,y-t,1));b=[gi.get((i,y-t,s)) for s in(11,12)];b=[q for q in b if q is not None];e+=[a[1]/a[0] if a is not None and a[0] else -.1,sum(q[1] for q in b)/max(1,sum(q[0] for q in b)) if b else -.1,a[2]/a[0] if a is not None and a[0] else 0]
        ex.append(e)
    return np.c_[H,M,np.array(ex),r.age.values]
def jb(a):
    gr,nm,il,z=a;r,Q=pickle.load(open(f"pt-{gr}.pkl","rb"));yr=r.y.values;y0=r.PA.values;yy=np.where(yr==2020,y0*2.7,y0);P=np.full(len(r),np.nan);q=np.ones(Q.shape[1],bool)
    H=Q.shape[1]
    if not il: n=(3 if gr=="hitting" else 9);q[H-1-n:H-1-n+3]=False
    for y in range(2018,2027):
        tr=(yr<y)&(yr>=y-9)&(True if z else y0>0);te=yr==y
        P[te]=np.mean([HGB(max_iter=200,learning_rate=.04,max_leaf_nodes=8,min_samples_leaf=40,l2_regularization=20,max_features=.3,random_state=s).fit(Q[tr][:,q],yy[tr]).predict(Q[te][:,q]) for s in range(3)],0)
    return gr,nm,P
if __name__=="__main__":
    for g in("hitting","pitching"):
        if not os.path.exists(f"pt-{g}.pkl"): r=cand(g);pickle.dump((r,pfe(g,r)),open(f"pt-{g}.pkl","wb"))
    with ProcessPoolExecutor(2) as ex: R=list(ex.map(jb,[(g,n,a,b) for g in("hitting","pitching") for n,a,b in(("all+IL",1,1),("all",0,1),("played+IL",1,0))]))
    pickle.dump(R,open("pt-out.pkl","wb"));ys=[y for y in range(2018,2027) if y!=2020]
    for gr,nm,P in R:
        r,_=pickle.load(open(f"pt-{gr}.pkl","rb"));y0=r.PA.values;yr=r.y.values;f=lambda q:round(np.mean([np.sqrt(np.mean((P-y0)[(yr==y)&q]**2)) for y in ys]),1)
        print(gr,nm,"appeared",f(y0>0),"all candidates",f(y0>=0),"projected 300+",f(P>300),"mean bias",round(np.mean((P-y0)[yr>=2021]),1),"total 2025",round(P[yr==2025].sum()),round(y0[yr==2025].sum()))
