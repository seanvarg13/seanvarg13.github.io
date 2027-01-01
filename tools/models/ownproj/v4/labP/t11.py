from t8 import *
P,V=pickle.load(open("parts-dev.pkl","rb"));er=dm(ACT["ER"],wt);wo=dm(w0,wt);a,r=V["e"][:2];W_=P["wOBA"]
sm=[j for j,n in enumerate(NN) if n in("o_A","o_RM","g_gss","g_bf","g_in","h_gb","r1_gs","r1_bfg","r1_sv","r1_hl","v_v","v_fbu","c_v")];s2=[j for j,n in enumerate(N2) if n in("b1_k","b1_bb","b1_gb","b1_hr","b1_sb","b1_er","b1_dp","b1_irs","b1_wp","b1_bab","e_gmli","t_def","d_nl","d_dif")]
Xs=np.c_[XN[:,sm],X2[:,s2],F[:,[nm.index(k) for k in("a","lp","l3","mlb0","rs","rl","ms")]],RPX] if 0 else np.c_[XN[:,sm],X2[:,s2],F[:,[nm.index(k) for k in("a","lp","l3","mlb0","rs","rl","ms")]]]
for s in(0.55,.65,.75):
    t=er-s*wo
    P_(f"{s} no resid","ER",s*W_)
    for k in(600,1500,6000):
        v=wt/(1+wt/k);x=gb(Xs,t,v,ns=3,y0=2010,ny=12,it=80,mf=.4);z=rd(Xs,t,v,lam=300,y0=2010);P_(f"{s} k{k} small gb","ER",s*W_+x);P_(f"{s} k{k} small rd","ER",s*W_+z);P_(f"{s} k{k} avg","ER",s*W_+(x+z)/2)
e1=.65*W_+(V["e"][2]+V["e"][3])/2
for q in(0,.2,.4): P_(f"e1+small, direct {q}","ER",(1-q)*(e1+.65*W_+(x+z)/2)/2+q*(a+r)/2) if s==.65 else None
