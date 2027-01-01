import gzip,json,re,glob,os,pandas as pd,time
R="/home/user/seanvarg13.github.io/hist/";F=["day","hand","home","gs","pt","n","w","g","p","velo","ivb","hb","spin","spn","sw","wh","bip","gb","pu","f","d","nl","wl","ws","nb","gl","pl","gs_","ps","cn","cs","ck","co","cso","stk","osz","nf","fl","fs","fw","fo","cst","rn","ex","rz","rx","an","aa"]
o=[]
for f in sorted(glob.glob(R+"ars-*")):
    m=re.match(r"ars-(a-|aaa-)?(\d{4})\.js(\.gz)?$",os.path.basename(f))
    if not m: continue
    t=(gzip.open if f.endswith("gz") else open)(f,"rt").read();lv=(m[1] or "mlb-")[:-1];y=int(m[2])
    i=t.index('"] = ')+5;d=json.loads(t[i:].strip().rstrip(";"))
    L=[[int(k[1:])]+r for k,v in d.items() for r in v];x=pd.DataFrame(L,columns=["id"]+F)
    D=x.day.max();x["late"]=(x.day>D-45).astype(int);x["sp"]=x.gs
    g=x.drop(columns=["day","home","gs"]).groupby(["id","pt","hand","late","sp"]).sum(numeric_only=True).reset_index();g["y"]=y;g["lv"]=lv;o.append(g);print(f[-20:],len(x),len(g),D,flush=True)
pd.concat(o).to_pickle("ars.pkl")
