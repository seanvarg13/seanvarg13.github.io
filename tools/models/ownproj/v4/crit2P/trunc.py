# rebuild everything for season Y from files cut at its start; its own stat lines are shuffled among its pitchers
import sys,os,json,pickle,shutil,time
os.environ["OMP_NUM_THREADS"]="1";os.environ["OPENBLAS_NUM_THREADS"]="1"
Y=int(sys.argv[1]);S="/tmp/claude-0/s/323041956358/scratchpad/work/pj/crit2P/";P=f"{S}t{Y}/";R=P+"run/";F=S+"full/"
import numpy as np,pandas as pd
t0=time.time()
if not os.path.exists(R):
    os.makedirs(R)
    for f in os.listdir(F):
        if f.endswith(".py"): shutil.copy(F+f,R)
    for f in("people.json","wh.json"): shutil.copy(F+f,R)
    rng=np.random.default_rng(1)
    h=pd.read_pickle(F+"all-hitting.pkl");h[h.y<Y].reset_index(drop=True).to_pickle(R+"all-hitting.pkl")
    d=pd.read_pickle(F+"all-pitching.pkl");a=d[d.y<Y];b=d[(d.y==Y)&(d.sp==1)&(d.pos=="P")&(d.PA>0)].copy()
    st=[c for c in d.columns if c not in("y","sp","id","name","pos","by")];b[st]=b[st].values[rng.permutation(len(b))]
    for c in st: b[c]=b[c].astype(d[c].dtype)
    pd.concat([a,b]).reset_index(drop=True).to_pickle(R+"all-pitching.pkl")
    sc=pickle.load(open(F+"sc.pkl","rb"));pickle.dump({t:{k:v for k,v in z.items() if k[1]<Y} for t,z in sc.items()},open(R+"sc.pkl","wb"))
    x=pd.read_pickle(F+"ars.pkl");x[x.y<Y].to_pickle(R+"ars.pkl")
    m=json.load(open(F+"more.json"));json.dump({k:[r for r in v if r[0]<Y] for k,v in m.items()},open(R+"more.json","w"))
    c=json.load(open(F+"ctx.json"));json.dump({"ro":[r for r in c["ro"] if r[0]<=Y],"sp":[r for r in c["sp"] if r[0]<Y]},open(R+"ctx.json","w"))
    o=json.load(open(F+"opening.json"));json.dump({k:[r for r in v if r[0]<=Y] for k,v in o.items()},open(R+"opening.json","w"))
    json.dump([r for r in json.load(open(S+"../il.json")) if r[0]<Y],open(P+"il.json","w"))
os.chdir(R);sys.path.insert(0,R)
if not os.path.exists("s1.pkl"):
    import s1
    s1.DATA["pitching"]=s1.arrays("pitching");src=open("s1.py").read()
    ns=s1.__dict__;f=src[src.index("def fit(a):"):src.index("DATA={}\n")].replace("range(2016,2028)",f"range(2016,{Y+1})");exec(f,ns)
    res=[s1.fit(("pitching",c)) for c in s1.COMP];pickle.dump((s1.DATA,res),open("s1.pkl","wb"));print("s1",time.time()-t0,flush=True)
if not os.path.exists("f3.pkl"):
    import s2
    DATA,res=pickle.load(open("s1.pkl","rb"));ro,A,cols,N,X,Yy=DATA["pitching"];f2=s2.feats("pitching",ro,A,cols)
    import s3
    E,en=s3.extra("pitching",ro);pickle.dump({"pitching":(np.c_[f2[0],E],f2[1]+en)},open("f3.pkl","wb"));print("f3",time.time()-t0,flush=True)
src=open("final.py").read().replace("list(range(2016,2027))",f"[{Y}]");src=src.replace("P_(","(lambda *a:0)(")
open("final1.py","w").write(src);sys.argv=["final1.py","all"]
import runpy;runpy.run_path("final1.py",run_name="__main__");print("done",time.time()-t0)
