# pitchers' rates, walk-forward: season y from data before its Opening Day.  python final.py dev | all   -> preds-dev.pkl / preds.pkl
# needs in this folder: raw/, people.json, ctx.json, opening.json, more.json (fetch2.py), ars.pkl (arsc.py), s1.pkl, f3.pkl, prep-pitching.pkl; ../il.json
import sys
from narrow import *
MODE=sys.argv[1] if len(sys.argv)>1 else "all"
YS=DEV if MODE=="dev" else list(range(2016,2027))
K={"SO":150,"BB":300,"HBP":600,"HR":1000,"S":1500,"D":1500,"T":1500};B=6 if MODE=="all" else 3
s1_=[j for j,n in enumerate(NN) if n in("o_A","o_RM","g_gss","g_bf","g_in","h_gb","r1_gs","r1_bfg","r1_sv","r1_hl","v_v","v_fbu","c_v")];s2_=[j for j,n in enumerate(N2) if n in("b1_k","b1_bb","b1_gb","b1_hr","b1_sb","b1_er","b1_dp","b1_irs","b1_wp","b1_bab","e_gmli","t_def","d_nl","d_dif")]
Xs=np.c_[XN[:,s1_],X2[:,s2_],F[:,[nm.index(k) for k in("a","lp","l3","mlb0","rs","rl","ms")]]]
def duo(t,v,ks=5000):
    "two feature sets x (small trees, ridge), averaged"
    a=(gb(Xa,t,v,ys=YS,ns=B)+gb(Xb,t,v,ys=YS,ns=B))/2;r=(rd(Xa,t,v,ys=YS,lam=4000,y0=2013)+rd(Xb,t,v,ys=YS,lam=4000,y0=2013))/2;return a,r
if __name__=="__main__":
    P={};V={}
    for c in COMP:
        lg=LGP[c];w=Y[c][1];v=w/(1+w/K[c]);pk=lg*(np.exp(F[:,nm.index("pn"+c)]/20)-1);off=pk if c not in("SO","BB","HBP") else OP[c]
        a,r=duo(Y[c][0]-off,v);n=rd(Xh if c=="HR" else Xn,Y[c][0]-off,v,ys=YS,lam=800,y0=2013);P[c]=off+(a+r+n)/3+lg;V[c]=(off+a+lg,off+r+lg,off+n+lg)
        if c in("SO","BB","HR"): P_("final",c,P[c],DEV)
    er=dm(ACT["ER"],wt);wo=dm(w0,wt);v=wt/(1+wt/600);comp=np.zeros(R);cu=np.isin(yr,YS)
    for y in YS: u=yr==y;comp[u]=compose({c:P[c][u] for c in COMP},max(y-1,2015))
    comp=np.where(cu,dm(comp,wt),0);a,r=duo(wo,v);n=rd(Xn,wo,v,ys=YS,lam=800,y0=2013);P["wOBA"]=comp/2+(a+r+n)/6;V["w"]=(comp,a,r,n)
    P_("composed","wOBA",comp,DEV);P_("direct","wOBA",(a+r+n)/3,DEV);P_("final","wOBA",P["wOBA"],DEV)
    a,r=duo(er,v);t=er-.7*wo;v=wt/(1+wt/1500)   # earned runs his wOBA doesn't explain: role, leverage, double plays, steals
    a2=gb(Xs,t,v,ys=YS,ns=B,y0=2010,ny=12,it=80,mf=.4);r2=rd(Xs,t,v,ys=YS,lam=300,y0=2010);V["e"]=(a,r,a2,r2);e1=.7*P["wOBA"]+(a2+r2)/2
    P["ER"]=e1
    P_("via wOBA","ER",e1,DEV);P_("direct","ER",(a+r)/2,DEV);P_("final","ER",P["ER"],DEV)
    lw=np.zeros(R);le=np.zeros(R)   # levels: last season's league (ranking scores don't see them)
    for y in YS: u=yr==y;q=yr==y-1;lw[u]=np.average(w0[q],weights=wt[q]);le[u]=np.average(ACT["ER"][q],weights=wt[q])
    k=np.where(cu)[0];T=pd.DataFrame({"id":ids[k],"y":yr[k],"SO/BF":P["SO"][k],"BB/BF":P["BB"][k],"HBP/BF":P["HBP"][k],"HR/BIP":P["HR"][k],"BABIP":(P["S"]+P["D"]+P["T"])[k],"wOBA":(P["wOBA"]+lw)[k],"ER/BF":(P["ER"]+le)[k]})
    out={(int(a),int(b)):dict(zip(T.columns[2:],map(float,z))) for a,b,z in zip(T.id,T.y,T.values[:,2:])}
    f="preds.pkl" if MODE=="all" else "preds-dev.pkl";pickle.dump(out,open(f,"wb"));pickle.dump((P,V),open(f.replace("preds","parts"),"wb"))
