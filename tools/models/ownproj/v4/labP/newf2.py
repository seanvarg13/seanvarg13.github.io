# second set: pitch / batted-ball counts at every level (Stats API seasonAdvanced), team defense from its fielders, pitchers batting (NL without the DH), leverage, closing IL
from newf import *
MO=json.load(open("more.json"));IL=json.load(open("../il.json"))
CN=["BF","SW","WH","ST","PP","FO","FH","GO","GH","LO","LH","PO","PH","BIP","IR","IRS","SB","CS","WP","DP","DPO","GF","QS"]
def adv():
    a=pd.DataFrame(MO["adv"],columns=["y","sp","id","t"]+CN);a=a.drop_duplicates(["y","sp","id","t"])
    a["P"]=a.PP*a.BF;a["STK"]=a.ST*a.P;a["FB"]=a.FO+a.FH;a["GB"]=a.GO+a.GH;a["LD"]=a.LO+a.LH;a["PU"]=a.PO+a.PH;a["BT"]=a.FB+a.GB+a.LD+a.PU
    d=D.groupby(["y","sp","id"])[["SO","BB","HR","BIP","PA","HBP","H","ER"]].sum().rename(columns={"BIP":"BP2"}).reset_index()
    c=["SW","WH","P","STK","FB","GB","LD","PU","BT","SB","CS","WP","DP","DPO","IR","IRS"]
    g=a.groupby(["y","sp","id"])[c].sum().reset_index().merge(d,on=["y","sp","id"],how="left").fillna(0)
    g["OF"]=g.FB;g["HB"]=g.H-g.HR;g["BN"]=g.BP2-g.HR;return g
RT={"whf":("WH","SW",150),"sww":("WH","P",300),"swg":("SW","P",300),"stk":("STK","P",400),"fb":("FB","BT",60),"gb":("GB","BT",60),"ld":("LD","BT",300),"pu":("PU","BT",100),"hrf":("HR","FB",150),"k":("SO","PA",60),"bb":("BB","PA",100),"hr":("HR","BP2",300),"hbp":("HBP","PA",250),"bab":("HB","BN",600),"wp":("WP","P",1500),"sb":("SB","PA",300),"dp":("DP","DPO",60),"er":("ER","PA",200),"irs":("IRS","IR",40)}
def rates():
    g=adv();col=list(g.columns);L=g.groupby(["y","sp"]).sum(numeric_only=True);V={(y,s,i):v for y,s,i,v in zip(g.y,g.sp,g.id,g[col[3:]].values)};ix={c:k for k,c in enumerate(col[3:])}
    lg={}
    for (y,s),r in L.iterrows(): lg[(y,s)]={k:(r[a]/r[b] if r[b] else 0) for k,(a,b,_) in RT.items()}
    ks=list(RT);A=np.array([ix[RT[k][0]] for k in ks]);B=np.array([ix[RT[k][1]] for k in ks]);K0=np.array([RT[k][2] for k in ks],float)
    G=[((1,),),((11,12),),((13,14,16),)];out=[]
    lgv={k:np.array([v[q] for q in ks]) for k,v in lg.items()}
    for i,y in zip(ids,yr):
        e=[]
        for (ls,) in G:
            x=np.zeros(len(ks));n=np.zeros(len(ks));l1=np.zeros(len(ks))
            for t in range(4):
                for s in ls:
                    v=V.get((y-1-t,s,i))
                    if v is None: continue
                    w=.65**t;x+=w*(v[A]-v[B]*lgv[(y-1-t,s)]);n+=w*v[B]
                    if t==0 and s in(1,11): l1=(v[A]-v[B]*lgv[(y-1,s)])/(v[B]+K0)
            e+=list(x/(n+K0)*10)+(list(l1*10) if ls[0]!=13 else [])
        out.append(e)
    return np.array(out),[f"{p}_{k}" for p in("b1","q1","b2","q2","b3") for k in ks]
def defense():
    val={};
    for y,i,t,o,a in MO["oaa"]:
        if o is not None: val.setdefault((i,y),{})["o"]=val.get((i,y),{}).get("o",0)+o*.85
    for y,g,i,t,p,s in MO["sab"]:
        if g=="fielding" and s.get("uzr") is not None and y<2016: val.setdefault((i,y),{});val[(i,y)]["u"]=val[(i,y)].get("u",0)+s["uzr"]
    v={k:(a["o"] if "o" in a else a["u"]) for k,a in val.items()}
    T={};H={}
    for (y,i),t in TEAM.items():
        z=[v.get((i,y-k),0)*w for k,w in((1,.45),(2,.22),(3,.11))];T[(y,t)]=T.get((y,t),0)+sum(z)
    m={};
    for (y,t),x in T.items(): m.setdefault(y,[]).append(x)
    m={y:np.mean(x) for y,x in m.items()}
    dd=load("hitting");dd=dd[dd.sp==1]
    for i,y,t in zip(dd.id,dd.y,dd.team): 
        if (i,y) in v: H[(y,t)]=H.get((y,t),0)+v[(i,y)]
    last=D[D.sp==1].sort_values("PA").groupby(["id","y"]).team.last();lt=dict(zip(last.index,last.values));X=np.zeros((R,2))
    for r,(i,y) in enumerate(zip(ids,yr)):
        t=TEAM.get((y,i)) or lt.get((i,y-1));X[r,0]=(T[(y,t)]-m[y])/10 if t and (y,t) in T else 0
        t2=lt.get((i,y-1));X[r,1]=H.get((y-1,t2),0)/10 if t2 else 0
    return X,["t_def","t_odf"]
def nodh():
    AL=set(D[(D.sp==1)&(D.lg==103)&(D.y>=2013)].team.unique());m=D[D.sp==1].groupby(["id","y","lg"]).PA.sum();H={}
    for (i,y,l),n in m.items(): H.setdefault((i,y),[]).append((l,n))
    last=D[D.sp==1].sort_values("PA").groupby(["id","y"]).team.last();lt=dict(zip(last.index,last.values));X=np.zeros((R,3))
    for r,(i,y) in enumerate(zip(ids,yr)):
        t=TEAM.get((y,i)) or lt.get((i,y-1));cur=.5 if t is None else float(t not in AL)
        if y==2020 or y>=2022: cur=0.
        n=x=0
        for k in range(1,5):
            for l,pa in H.get((i,y-k),[]):
                w=pa*.65**k;n+=w;x+=w*float(l==104 and not(y-k==2020 or y-k>=2022))
        h=x/n if n else np.nan;X[r]=[cur,h if n else -.1,(cur-h) if n else 0]
    return X,["d_nl","d_old","d_dif"]
def lev():
    S={}
    for y,g,i,t,p,s in MO["sab"]:
        if g=="pitching": S[(i,y)]=[s.get("gmli"),s.get("pli"),s.get("xfip"),s.get("fip"),s.get("ra9War"),s.get("war")]
    E={};J={}
    for y,k,i,t,c in IL: (E if k=="end" else J)[(y,i)]=2. if c=="D60" else 1. if c and c[0]=="D" else 0.
    X=np.full((R,10),np.nan)
    for r,(i,y) in enumerate(zip(ids,yr)):
        v=S.get((i,y-1));
        if v: X[r,:6]=[np.nan if q is None else q for q in v]
        X[r,6:]=[E.get((y-1,i),-1),J.get((y-1,i),-1),E.get((y-2,i),-1),float(TEAM.get((y,i)) is not None and TEAM.get((y-1,i)) is not None and TEAM[(y,i)]!=TEAM[(y-1,i)])]
    return X,["e_gmli","e_pli","e_xfip","e_fip","e_ra9","e_war","e_il","e_jul","e_il2","e_mv"]
def build2():
    if os.path.exists("newf2.pkl"): return pickle.load(open("newf2.pkl","rb"))
    X=[];N=[]
    for f in(rates,defense,nodh,lev): x,n=f();print(f.__name__,x.shape,np.isnan(x).mean(0).round(2)[:12],x.std(0)[:10].round(2),flush=True);X.append(x);N+=n
    X=np.hstack(X);pickle.dump((X,N),open("newf2.pkl","wb"));return X,N
if __name__=="__main__": build2()
