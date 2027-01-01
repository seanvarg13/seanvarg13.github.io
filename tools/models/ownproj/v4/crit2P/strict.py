# rosters and statuses as of the day before (main-1: the main opening day; first-1: the season's very first game, spring lines cut there too); no Outs Above Average (made public later)
import sys,os,json,pickle,shutil
os.environ["OMP_NUM_THREADS"]="1";os.environ["OPENBLAS_NUM_THREADS"]="1"
K=sys.argv[1];S="/tmp/claude-0/s/323041956358/scratchpad/work/pj/crit2P/";F=S+"full/";R=f"{S}s-{K}/run/";os.makedirs(R,exist_ok=True)
import numpy as np
for f in os.listdir(F):
    if f.endswith(".py") or f in("people.json","wh.json","all-hitting.pkl","all-pitching.pkl","sc.pkl","ars.pkl","more.json","s1.pkl","f2.pkl"): shutil.copy(F+f,R)
shutil.copy(S+"il.json",f"{S}s-{K}/il.json")
od=[r for r in json.load(open(S+"od1.json")) if r[1]==K];o=json.load(open(F+"opening.json"));c=json.load(open(F+"ctx.json"))
o["od"]=[[y,i,t,s] for y,k,i,t,s in od];c["ro"]=[[y,i,t,None] for y,k,i,t,s in od]
if K=="first-1": o["sp"]=[r for r in o["sp"] if r[1]!="pitching"]+json.load(open(S+"sp1.json"))
json.dump(o,open(R+"opening.json","w"));json.dump(c,open(R+"ctx.json","w"))
os.chdir(R);sys.path.insert(0,R)
s=open("newf2.py").read();s=s.replace('return X,["t_def","t_odf"]','return X*0,["t_def","t_odf"]');open("newf2.py","w").write(s)
import s3
D,res=pickle.load(open("s1.pkl","rb"));F2=pickle.load(open("f2.pkl","rb"))["pitching"];E,en=s3.extra("pitching",D["pitching"][0]);pickle.dump({"pitching":(np.c_[F2[0],E],F2[1]+en)},open("f3.pkl","wb"))
sys.argv=["final.py","all"]
import runpy;runpy.run_path("final.py",run_name="__main__")
