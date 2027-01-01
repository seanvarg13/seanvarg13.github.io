from base import *
import pickle,sys,gzip,time
from s1 import COMP,LV
from concurrent.futures import ProcessPoolExecutor
ROOT="/home/user/seanvarg13.github.io/"
def J(p):
    s=open(ROOT+p).read();i=s.index('"] = ')+5 if '"] = ' in s[:200] else s.index("=")+1
    return json.loads(s[i:].strip().rstrip(";"))
HF=["ev","ev90","maxev","hh","brl","ss","evfb","evld","evgb","whf","zcon","ocon","osw","zsw","strk","swing","gb","ld","pu","fb","pullp","oppo","pull","spd","bs","sba","k","bb","babip","mixw","woba","pkhr","pkbab","pkk","pkbb","fcon","zsn"]
PF=["whf","strk","gb","pu","k","bb","swstr","csw","foul","cstr","zone","osw","swing","zcon","fbv","ext","ev","hh","brl","fstrk","b3strk","s2whf","evfb","evld","evgb","xstrk","xwhfa","xosw","swhf","sbb","pwhf","pbb","sloc","pitch","siera","era"]
def sc():
    if os.path.exists("sc.pkl"): return pickle.load(open("sc.pkl","rb"))
    out={"H":{},"P":{}}
    fs=[(y,"mlb",f"hist/mlb-{y}.js" if y<2026 else "data.js") for y in range(2015,2027)]+[(y,l,f"hist/{l}-{y}.js") for l in("aaa","aa","ap","a") for y in range(2021,2027) if os.path.exists(ROOT+f"hist/{l}-{y}.js")]
    for y,l,f in fs:
        d=J(f)
        for t,F in(("H",HF),("P",PF)):
            ps=[p for p in d["players"] if p["type"]==t];n=np.array([p.get("pa") or p.get("bf") or 0 for p in ps],float)
            X=np.array([[np.nan if p["m"].get(k) is None else p["m"][k] for k in F] for p in ps],float)
            if l!="mlb":
                for j,k in enumerate(F):
                    if k in("hh","brl","ss","ev","xstrk","xwhfa","xosw") and l in("aa","ap"): X[:,j]=np.nan
                    if l=="a" and k in("hh","brl","ss"): X[np.isnan([p["m"].get("ev") is None and np.nan or 0 for p in ps]),j]=np.nan
            for j in range(len(F)):
                q=~np.isnan(X[:,j])
                if q.sum()<30: X[:,j]=np.nan;continue
                X[:,j]-=np.average(X[q,j],weights=n[q]+1e-9)
            sd=np.array([np.sqrt(np.nanmean(X[n>=(150 if n.max()>300 else 50),j]**2)) if (~np.isnan(X[:,j])).any() else 1 for j in range(len(F))]);X/=np.where(sd>0,sd,1)
            for p,a,b in zip(ps,n,X): out[t][(p["id"] if isinstance(p["id"],int) else int(p["id"]),y,l)]=(a,b)
    pickle.dump(out,open("sc.pkl","wb"));return out
def feats(gr,ro,A,cols):
    T="H" if gr=="hitting" else "P";F=HF if T=="H" else PF;D=sc()[T];R=len(ro);m=len(F)
    blocks=[]
    for lv,k0 in ((("mlb",),200),(("aaa","aa","ap","a"),200)):
        Z=np.zeros((R,m));W=np.zeros((R,m))
        for r,(i,y) in enumerate(zip(ro.id,ro.y)):
            for t in range(3):
                for li,l in enumerate(lv):
                    v=D.get((i,y-1-t,l))
                    if v is None: continue
                    w=v[0]*(.65**t)*(1 if lv==("mlb",) else (1,.8,.6,.5)[li]);q=~np.isnan(v[1]);Z[r,q]+=w*v[1][q];W[r,q]+=w
        blocks.append(Z/(W+k0))
    L1=np.zeros((R,m))      # last season less the blend: recent change
    for r,(i,y) in enumerate(zip(ro.id,ro.y)):
        v=D.get((i,y-1,"mlb"))
        if v: q=~np.isnan(v[1]);L1[r,q]=(v[1][q]*v[0]/(v[0]+200))-blocks[0][r,q]
    pa=cols.index("PA");P=A[:,:,:,pa]
    age=ro.age.values;a=(age-27)/5
    ht=[];wt=[]
    for i in ro.id:
        p=PE.get(str(i)) or [None]*8
        try: f,n=p[1].replace('"',"").split("'");ht.append(int(f)*12+int(n or 0))
        except Exception: ht.append(73)
        wt.append(p[2] or 205)
    ht=(np.array(ht)-73)/2.3;wt=(np.array(wt)-205)/20
    lp=np.log1p(P[:,0,0]/200);l3=np.log1p(P[:,:3,0].sum(1)/400);mi=np.log1p(P[:,:3,1:].sum((1,2))/400);mlb0=(P[:,:,0].sum(1)==0)*1.
    top=np.log1p(P[:,0,1]/200)
    base=np.c_[lp,l3,mi,mlb0,top,a,a*a,a*l3,a*mi,a*mlb0,ht,wt,ht*mlb0,wt*mlb0,np.log1p(P[:,0,2]/200),np.log1p(P[:,0,3:].sum(1)/200)]
    nm=["lp","l3","mi","mlb0","top","a","a2","al3","ami","amlb0","ht","wt","hm","wm","aa0","low0"]
    if gr=="pitching":
        g,gs=[np.array([0.]*R)]*2
    return np.c_[base,blocks[0],blocks[1],L1],nm+["M_"+f for f in F]+["m_"+f for f in F]+["d_"+f for f in F]
def ridge(X,y,w,lam):
    sw=w/w.mean();mu=np.average(X,axis=0,weights=sw);ym=np.average(y,weights=sw);Xc=X-mu;sd=np.sqrt(np.average(Xc**2,axis=0,weights=sw));sd=np.where(sd>1e-6,sd,1);Z=Xc/sd
    G=(Z*sw[:,None]).T@Z;b=np.linalg.solve(G+lam*np.eye(G.shape[0]),(Z*sw[:,None]).T@(y-ym));return lambda Q:((Q-mu)/sd)@b+ym
def compose(k,y):
    bip=1-k["SO"]-k["BB"]-k["HBP"];hr=k["HR"]*bip;bn=bip-hr;z=C[y]
    return z[0]*k["BB"]+z[1]*k["HBP"]+z[5]*hr+bn*(z[2]*k["S"]+z[3]*k["D"]+z[4]*k["T"])
if __name__=="__main__":
    t0=time.time();DATA,res=pickle.load(open("s1.pkl","rb"));W=json.load(open("../wh.json"));sv={}
    for gr,pt in(("hitting","batting"),("pitching","pitching")):
        ro,A,cols,N,X,Y=DATA[gr];O={c:o for g,c,o,_,_ in res if g==gr};F,nm=feats(gr,ro,A,cols);sv[gr]=(F,nm)
        print(gr,F.shape,round(time.time()-t0,1));yr=ro.y.values
        mlbm=np.array([n[:2] in("M_","m_") or "_" not in n for n in nm]);sets={"base":np.array(["_" not in n for n in nm]),"+M":np.array(["_" not in n or n[:2]=="M_" for n in nm]),"+M+m":mlbm,"all":np.ones(len(nm),bool)}
        ref={s:{y:[r["wla_rmse"] for r in W[str(y)] if r["player_type"]==pt and r["stat"]=="wOBA" and r["system"]==s] for y in range(2016,2027)} for s in("Steamer","ZiPS","Aggregate")}
        ys=list(range(2018,2027));mean=lambda v:round(np.mean([x for y,x in v.items() if y!=2020])*1e5,1)
        S1={y:wrmse(ro.w[yr==y].values,compose({c:O[c][yr==y]+Y[c][2][yr==y] for c in COMP},y),ro.PA[yr==y].values) for y in ys}
        for s in ref: print("  ",s,mean({y:ref[s][y][0] for y in ys}))
        print("   stage1",mean(S1))
        for sn,q in sets.items():
            for lam in(100,300,1000,3000):
                E={};
                for y in ys:
                    tr=(yr<y)&(yr>=(2013 if sn=="base" else 2016));te=yr==y;k={}
                    for c in COMP:
                        yy,w,lg=Y[c];f=ridge(F[tr][:,q],(yy-O[c])[tr],w[tr],lam);k[c]=O[c][te]+f(F[te][:,q])+lg[te]
                    E[y]=wrmse(ro.w[te].values,compose(k,y),ro.PA[te].values)
                print("  ",sn,lam,mean(E),{y:round(e*1e5) for y,e in E.items()},flush=True)
    pickle.dump(sv,open("f2.pkl","wb"))
