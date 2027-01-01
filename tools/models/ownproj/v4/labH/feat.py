from ev import *
import sys
from base import load,PE
from s2 import HF,sc
CX=json.load(open("ctx.json"));DR={int(k):v for k,v in json.load(open("draft.json")).items()}
OP=json.load(open("opening.json"));O2=json.load(open("open2.json"));OP["sp"]=O2["sp0"]+OP["sp"];OP["od"]=O2["od0"]+OP["od"];DK,DY=pickle.load(open("days.pkl","rb"));dk={k:i for i,k in enumerate(DK)}
LVN=["mlb","aaa","aa","ap","a"]
def blocks(ro,A,O):
    R=len(ro);B={};yr=ro.y.values;ids=ro.id.values;age=ro.age.values;P=A[:,:,:,7]
    a=(age-27)/5;lp=np.log1p(P[:,0,0]/200);l3=np.log1p(P[:,:3,0].sum(1)/400);mi=np.log1p(P[:,:3,1:].sum((1,2))/400);m0=(P[:,:,0].sum(1)==0)*1.
    ht=[]
    for i in ids:
        try: f,n=PE[str(i)][1].replace('"',"").split("'");ht.append(int(f)*12+int(n or 0))
        except Exception: ht.append(73)
    ht=(np.array(ht)-73)/2.3;bh=[DR.get(i,{}).get("b") for i in ids];L=np.array([b=="L" for b in bh])*1.;Sw=np.array([b=="S" for b in bh])*1.
    car=np.log1p(P[:,:,0].sum(1)/1500)
    B["base"]=np.c_[lp,l3,mi,m0,np.log1p(P[:,0,1]/200),a,a*a,a*l3,a*mi,a*m0,ht,ht*m0,np.log1p(P[:,0,2]/200),np.log1p(P[:,0,3:].sum(1)/200),car,a*car,lp-l3]
    B["bats"]=np.c_[L,Sw,L*l3,Sw*l3]
    B["O"]=np.c_[tuple(O[c]/np.std(O[c]) for c in COMPS)]
    B["Om0"]=B["O"]*m0[:,None]
    use=[j for j,f in enumerate(HF) if f[:2]!="pk"];D=sc()["H"]
    for nm,lv in(("sc",(("mlb",1),("aaa",.5),("aa",.4),("ap",.3),("a",.25))),("scM",(("mlb",1),)),("scm",(("aaa",1),("aa",.8),("ap",.6),("a",.5)))):
        Z=np.zeros((R,len(use)));Wt=np.zeros_like(Z)
        for r,(i,y) in enumerate(zip(ids,yr)):
            for t in range(4):
                for l,dd in lv:
                    v=D.get((i,y-1-t,l))
                    if v is None: continue
                    x=v[1][use];q=~np.isnan(x);w=v[0]*.65**t*dd;Z[r,q]+=w*x[q];Wt[r,q]+=w
        B[nm]=Z/(Wt+200)
    Z=np.zeros((R,len(use)))
    for r,(i,y) in enumerate(zip(ids,yr)):
        v=D.get((i,y-1,"mlb"))
        if v is not None: x=v[1][use];q=~np.isnan(x);Z[r,q]=x[q]*v[0]/(v[0]+200)-B["scM"][r,q]
    B["scd"]=Z
    # day rows
    RT=[("f9whf","f9sw",60),("brwhf","brsw",50),("ofwhf","ofsw",50),("fuwhf","fusw",40),("f9wnum","f9wden",80),("brwnum","brwden",80),("ofwnum","ofwden",80),("gbp","gbh",50),("hr","bbe",60),("brfb","evfbn",30),("ibb","pa",200),("bngb","gbh",50)]
    RC=[("k","pa",100),("bb","pa",150),("hr","bip",100),("whf","sw",150),("evfbs","evfbn",20),("evsum","evn",50),("osw","pit",300),("wnum","pa",200),("zcon","zsw",100),("bssum","bsn",60),("hh","bbe",50)]
    lg={};
    for (i,y,l),v in DY.items():
        g=lg.setdefault((y,l),[np.zeros(len(DK)),np.zeros(len(DK)),np.zeros(4),np.zeros(4),np.zeros(7)])
        for q in range(4): g[q]+=v[q]
        g[4][:6]+=v[4][:6]
    rt=lambda v,a,b:v[dk[a]]/max(v[dk[b]],1e-9)
    F=np.zeros((R,len(RT)+3));FW=np.zeros_like(F);RR=np.zeros((R,len(RC)));PL=np.zeros((R,3))
    for r,(i,y) in enumerate(zip(ids,yr)):
        sp=np.zeros(8)
        for t in range(3):
            for l,dd in zip(LVN,(1,.5,.4,.3,.25)):
                v=DY.get((i,y-1-t,l))
                if v is None: continue
                g=lg[(y-1-t,l)];w=.65**t*dd
                for j,(x,n,k) in enumerate(RT):
                    G=g[0]
                    if G[dk[n]]>100: F[r,j]+=w*(v[0][dk[x]]-v[0][dk[n]]*rt(G,x,n));FW[r,j]+=w*v[0][dk[n]]
                e=v[4];ge=g[4]
                if e[0]>=5 and ge[0]>20000:
                    j=len(RT);F[r,j]+=w*(e[1]-e[2]*ge[1]/ge[2]);FW[r,j]+=w*e[2]
                    sd=np.sqrt(max(e[4]/e[0]-(e[5]/e[0])**2,0));F[r,j+1]+=w*e[0]*(sd-14);FW[r,j+1]+=w*e[0]
                    F[r,j+2]+=w*min(e[0],100)*(e[6]-108);FW[r,j+2]+=w*min(e[0],100)
                sp[:4]+=w*v[2]+0;sp[4:]+=w*v[3]
                if t==0 and l in("mlb","aaa"):
                    for j,(x,n,k) in enumerate(RC):
                        nn=v[1][dk[n]]
                        if nn>0 and v[0][dk[n]]>0 and g[0][dk[n]]>100: RR[r,j]+=dd*((rt(v[1],x,n)-rt(g[1],x,n))-(rt(v[0],x,n)-rt(g[0],x,n)))*nn/(nn+k)
        s=sp[0]+sp[4]
        if s>0: PL[r]=(sp[0]/s-.28)*s/(s+200),0,0
    ks=np.array([k for *_,k in RT]+[30,60,60]);B["pt"]=F/(FW+ks);B["rec"]=RR;B["plat"]=PL[:,:1]
    # spring training
    S={};K=["plateAppearances","strikeOuts","baseOnBalls","homeRuns","hits","doubles","triples","stolenBases","runs","rbi","hitByPitch"]
    for y,g,i,t,pos,s in OP["sp"]:
        if g=="hitting": S[(y,i)]=S.get((y,i),0)+np.array([float(s.get(k) or 0) for k in K])
    Lg={};
    for (y,i),v in S.items(): Lg[y]=Lg.get(y,0)+v
    def sr(v):
        pa,so,bb,hr,h,d2,t3,sb,rr,rbi,hb=v;bip=max(pa-so-bb-hb,1e-9);return np.array([so/pa,bb/pa,hr/bip,(h-hr)/max(bip-hr,1e-9),(d2+t3)/bip,sb/pa])
    kk=np.array([60,100,100,300,200,100.]);few=1/(1+P[:,:3].sum((1,2))/800);fm=1/(1+P[:,:3,0].sum(1)/500)
    def tab(S,Lg,ys,dec):
        Z=np.zeros((R,7))
        for r,(i,y) in enumerate(zip(ids,yr)):
            n=0;x=np.zeros(6)
            for t in ys:
                v=S.get((y-t,i))
                if v is not None and v[0]>0: w=dec**(t-ys[0])*v[0];n+=w;x+=w*(sr(v)-sr(Lg[y-t]))
            if n: Z[r,:6]=x/(n+kk);Z[r,6]=n/50
        return Z
    z=tab(S,Lg,(0,),1);miss=np.array([(y,i) not in S for i,y in zip(ids,yr)])*1.
    B["spr"]=np.c_[z,miss];B["sprx"]=np.c_[z[:,:6]*few[:,None]*2,z[:,:6]*fm[:,None]*2,miss*fm];B["spr2"]=tab(S,Lg,(1,2,3),.7)
    for nm,key in(("win","win"),("post","post"),("ind","ind")):
        S2={};L2={}
        for y,g,i,t,l,s in O2[key]:
            v=np.array([float(s.get(k) or 0) for k in K])
            S2.setdefault((y,i),[]).append((l,v));L2[(y,l)]=L2.get((y,l),0)+v
        Z=np.zeros((R,7))
        for r,(i,y) in enumerate(zip(ids,yr)):
            n=0;x=np.zeros(6)
            for t in(1,2):
                for l,v in S2.get((y-t,i),()):
                    if v[0]>0: w=.6**(t-1)*v[0];n+=w;x+=w*(sr(v)-sr(L2[(y-t,l)]))
            if n: Z[r,:6]=x/(n+kk);Z[r,6]=n/50
        B[nm]=Z
    st={(y,i):(t,s) for y,i,t,s in OP["od"]};Z=np.zeros((R,8))
    for r,(i,y) in enumerate(zip(ids,yr)):
        
        s=st.get((y,i));c=s[1] if s else None;act=c=="A";il=bool(c) and c[0]=="D" and c[1:].isdigit();Z[r]=[act,c=="RM",il,s is None,act*m0[r],(c=="RM")*m0[r],(s is None)*m0[r],act*np.exp(-P[r,0,0]/150)]
    B["od"]=Z
    Z=np.zeros((R,7))
    for r,i in enumerate(ids):
        d=DR.get(i) or {};dr=[x for x in d.get("dr",[]) if not x[5]];us=d.get("c") in("USA","Canada","Puerto Rico")
        q=dr[-1] if dr else None;pk=np.log(q[1] if q and q[1] else 800);bo=np.log(float(q[2])) if q and q[2] and float(q[2])>0 else None
        g=1/(1+P[r,:,0].sum()/600)
        Z[r]=[us,(pk-5)/1.5 if q else 0,q is None,((pk-5)/1.5 if q else 0)*g,(q is None)*g,(bo-13) if bo else 0,((bo-13) if bo else 0)*g]
    B["dr"]=Z
    # his club this year
    T={(y,i):t for y,i,t,_ in CX["ro"]}
    return B
if __name__=="__main__":
    ro,A,N,X,Y,O=pickle.load(open(sys.argv[1],"rb"));B=blocks(ro,A,O);pickle.dump(B,open(sys.argv[2],"wb"));print({k:(v.shape,np.round(np.abs(v).max(),1),np.isnan(v).sum()) for k,v in B.items()})
