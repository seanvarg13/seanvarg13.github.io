# the new inputs: opening-day status, spring line and role, arsenal shape / speed (late and change), ground-ball history
from s5 import *
OPN=json.load(open("opening.json"))
ro,Q0=prep("pitching");yr=ro.y.values;ids=ro.id.values;R=len(ro)
D=load("pitching")
def status():
    S={}
    for y,i,t,s in OPN["od"]: S[(y,i)]=s
    X=np.zeros((R,5))
    for r,(i,y) in enumerate(zip(ids,yr)):
        if y<2013: X[r]=np.nan;continue
        s=S.get((y,i));X[r]=[s=="A",s=="RM",s is not None and s[0]=="D" and s!="D60",s=="D60",s is None]
    return X,["o_A","o_RM","o_IL","o_60","o_no"]
def spring():
    P={};L={}
    for y,g,i,t,pos,s in OPN["sp"]:
        if g!="pitching": continue
        bf=s.get("battersFaced",0) or 0;v=np.array([bf,s.get("gamesPlayed",0),s.get("gamesStarted",0),s["strikeOuts"],s["baseOnBalls"],s["homeRuns"],s.get("outs",0),s.get("groundOuts",0),s.get("airOuts",0),s.get("strikes",0),s.get("numberOfPitches",0),s.get("hits",0)],float)
        P[(y,i)]=P.get((y,i),0)+v;L[y]=L.get(y,0)+v
    X=np.zeros((R,13))
    for r,(i,y) in enumerate(zip(ids,yr)):
        if y<2013: X[r]=np.nan;continue
        v=P.get((y,i))
        if v is None or v[0]==0: continue
        l=L[y];sh=lambda a,b,k:(v[a]-v[b]*l[a]/l[b])/(v[b]+k)
        bip=v[0]-v[3]-v[4];lb=l[0]-l[3]-l[4]
        X[r]=[np.log1p(v[0]/20),v[2]/(v[1]+1)-.15,v[2],v[0]/v[1]-6,sh(3,0,60)*10,sh(4,0,60)*10,(v[5]-bip*l[5]/lb)/(bip+80)*10,(v[7]-(v[7]+v[8])*l[7]/(l[7]+l[8]))/(v[7]+v[8]+20),sh(9,10,100)*10,(v[11]-v[5]-(bip-v[5])*(l[11]-l[5])/(lb-l[5]))/(bip+100)*10,v[1],v[0]/v[1]*(v[2]/v[1]),1]
    return X,["g_bf","g_gss","g_gs","g_bfg","g_k","g_bb","g_hr","g_gb","g_st","g_ba","g_g","g_bx","g_in"]
def roles():
    g=D.groupby(["id","y","sp"])[["G","GS","PA","SV","HLD","OUTS","ER"]].sum();gi={k:v for k,v in zip(g.index,g.values)};X=[]
    for i,y in zip(ids,yr):
        e=[];
        for t in(1,2):
            a=gi.get((i,y-t,1));b=[gi[(i,y-t,s)] for s in(11,12,13,14) if (i,y-t,s) in gi];b=sum(b) if b else None
            for q in(a,b): e+=[q[1]/q[0],q[2]/q[0]/10] if q is not None and q[0] else [np.nan,np.nan]
            e+=[(a[3]/a[0],a[4]/a[0])[z] if a is not None and a[0] else 0 for z in(0,1)]
        X.append(e)
    return np.array(X,float),[f"r{t}_{n}" for t in(1,2) for n in("gs","bfg","mgs","mbfg","sv","hl")]
def gbh():
    "ground outs per out in play against the level's league, every level, five years"
    d=D[D.pos=="P"];L=d.groupby(["y","sp"])[["GO","AO"]].sum();l={k:v[0]/(v[0]+v[1]) if sum(v) else .5 for k,v in zip(L.index,L.values)};g=D.groupby(["id","y","sp"])[["GO","AO"]].sum();gi={k:v for k,v in zip(g.index,g.values)};X=np.zeros((R,2))
    for r,(i,y) in enumerate(zip(ids,yr)):
        n=x=0
        for t in range(5):
            for s in LV:
                v=gi.get((i,y-1-t,s))
                if v is None or (y-1-t,s) not in l: continue
                w=.75**t*(1 if s==1 else .7);m=v.sum();x+=w*(v[0]-m*l[(y-1-t,s)]);n+=w*m
        X[r]=[x/(n+60)*10,np.log1p(n/100)]
    return X,["h_gb","h_n"]
def arsenal():
    a=pd.read_pickle("ars.pkl");a=a[~((a.lv=="a"))].copy();FB=["FF","SI","FT"];num=["n","velo","ivb","hb","spin","spn","rn","ex","rz","rx","an","aa","sw","wh","bip","gb","pu","cst","fo","nf","stk","cn"]
    T=a.groupby(["y","lv","id","pt"])[num].sum();K={}
    for (y,lv,i,pt),v in zip(T.index,T.values): K.setdefault((i,y,lv),{})[pt]=v
    f=a[a.pt.isin(FB)];lt=f.groupby(["y","lv","id","late"])[["velo","n"]].sum();LT={k:v for k,v in zip(lt.index,lt.values)}
    rl=f.groupby(["y","lv","id","sp"])[["velo","n"]].sum();RL={k:v for k,v in zip(rl.index,rl.values)}
    lg=f.groupby(["y","lv"])[["velo","n"]].sum();lg={k:v[0]/v[1] for k,v in zip(lg.index,lg.values)}
    hx=a.groupby(["y","lv","id","hand"])[["n"]].sum()
    ix={n:k for k,n in enumerate(num)}
    def one(i,y,lv):
        q=K.get((i,y,lv))
        if q is None: return None
        N=sum(v[0] for v in q.values())
        if N<60: return None
        fb=[q[p] for p in FB if p in q]
        if not fb or sum(v[0] for v in fb)<20: return None
        pf=max(fb,key=lambda v:v[0]);n=pf[0];F=sum(fb);o=[F[1]/F[0]-lg[(y,lv)],pf[2]/n,pf[3]/n,pf[4]/max(pf[5],1)/100-22 if pf[5]>n*.3 else np.nan]
        o+=[F[0]/N,sum(v[0]>.05*N for v in q.values())]
        R_=sum(q.values());o+=[R_[7]/R_[6]-6.2,R_[8]/R_[6]-5.8,R_[9]/R_[6]] if R_[6]>20 else [np.nan]*3
        g=lambda *p:sum((q[x][0] for x in p if x in q),0)/N
        o+=[g("SL","ST","SV"),g("CU","KC","CS"),g("CH","FS","FO"),g("FC"),g("SI","FT")]
        os_=[q[x] for x in q if x not in FB+["FC"] and q[x][0]>=.05*N]
        o+=[F[1]/F[0]-sum(v[1] for v in os_)/sum(v[0] for v in os_)] if os_ else [np.nan]
        return o
    nm=["v","ivb","hb","spin","fbu","npt","ext","rz","rx","sl","cu","ch","fc","si","gap"];X=np.full((R,len(nm)*2+8),np.nan)
    for r,(i,y) in enumerate(zip(ids,yr)):
        h=None
        for t in(1,2,3):
            for lv in("mlb","aaa"):
                h=one(i,y-t,lv)
                if h: break
            if h: break
        if h is None: continue
        X[r,:len(nm)]=h;lv0,t0=lv,t;p=one(i,y-t-1,"mlb") or one(i,y-t-1,"aaa")
        if p: X[r,len(nm):2*len(nm)]=np.array(h)-np.array(p)
        b=2*len(nm);l=lg[(y-t0,lv0)];u=LT.get((y-t0,lv0,i,1));e=LT.get((y-t0,lv0,i,0));s=RL.get((y-t0,lv0,i,1));rr=RL.get((y-t0,lv0,i,0))
        X[r,b:]=[u[0]/u[1]-l if u is not None and u[1]>25 else np.nan,(u[0]/u[1]-e[0]/e[1]) if u is not None and e is not None and min(u[1],e[1])>25 else np.nan,s[0]/s[1]-l if s is not None and s[1]>25 else np.nan,rr[0]/rr[1]-l if rr is not None and rr[1]>25 else np.nan,t0,lv0=="aaa",u[1]/300 if u is not None else 0,max((LT.get((y-k,"mlb",i,1),[0,0])[0]/max(LT.get((y-k,"mlb",i,1),[0,1])[1],1)-lg.get((y-k,"mlb"),0) for k in(1,2,3) if (y-k,"mlb",i,1) in LT),default=np.nan)]
    return X,["v_"+n for n in nm]+["c_"+n for n in nm]+["l_v","l_dv","l_sv","l_rv","l_t","l_aaa","l_n","l_mx"]
def build():
    if os.path.exists("newf.pkl"): return pickle.load(open("newf.pkl","rb"))
    X=[];N=[]
    for f in(status,spring,roles,gbh,arsenal): x,n=f();print(f.__name__,x.shape,np.isnan(x[yr>=2016]).mean(0).round(2)[:12],flush=True);X.append(x);N+=n
    X=np.hstack(X);pickle.dump((X,N),open("newf.pkl","wb"));return X,N
if __name__=="__main__":
    X,N=build();print(X.shape)
