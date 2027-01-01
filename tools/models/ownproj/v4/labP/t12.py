from t8 import *
c="HR";lg=LGP[c];t0=Y[c][0];w=Y[c][1];v=w/(1+w/1000);pr=F[:,nm.index("pnHR")]/20
pv,V=pickle.load(open("parts-look1.pkl","rb"))
def rr(pm,y0=2013,lam=4000,vv=v): 
    pk=lg*(np.exp(pm*pr)-1);return pk+rd(Xb,t0-pk,vv,lam=lam,y0=y0)
for pm in(.6,.8,1,1.2,1.5): P_(f"rd park x{pm}",c,rr(pm))
for hl in(3,6,12):
    # recency of training seasons
    o=np.zeros(R);pk=lg*(np.exp(pr)-1)
    X=np.where(np.isnan(Xb),0,Xb);f=np.maximum(X[yr>=2016].std(0)*.5,1e-6)
    for y in DEV:
        te=yr==y;tr=(yr<y)&(yr>=2010);o[te]=ridge(X[tr],(t0-pk)[tr],(v*.5**((y-yr)/hl))[tr],4000,f)(X[te])
    P_(f"rd recency {hl}",c,pk+o)
# narrow ridge: the handful that should matter
sm=[j for j,n in enumerate(qn) if n in("C_gb","C_pu","C_k","C_whf","C_hh","C_brl","C_ev","C_evfb","C_fbv","C_siera","M_gb","M_brl","M_evfb","a","a2","mlb0","lp","l3","mi","O_HR","O_SO","O_BB","rs","rl")]
Xn=np.c_[Q0[:,sm],XN[:,[NN.index(k) for k in("h_gb","g_hr","g_gb","g_k","g_gss","o_A","v_v","v_ivb","v_fbu","v_si","v_rz")]],X2[:,[j for j,n in enumerate(N2) if n in("b1_fb","b1_gb","b1_pu","b1_hrf","b1_hr","b1_ld","b2_fb","b2_gb","b2_hr","b2_hrf","b3_fb","b3_gb","b3_hr","q1_fb","q1_hr")]]]
pk=lg*(np.exp(pr)-1)
for lam in(100,500,1500): P_(f"narrow rd {lam}",c,pk+rd(Xn,t0-pk,v,lam=lam,y0=2013))
n1=pk+rd(Xn,t0-pk,v,lam=500,y0=2013);n2=pk+gb(Xn,t0-pk,v,ns=4,mf=.4);P_("narrow gb",c,n2);P_("narrow avg",c,(n1+n2)/2)
best=pv["HR"]-lg;P_("look1",c,best);P_("look1+narrow",c,best/2+(n1+n2)/4);P_("look1+narrowgb",c,best/2+n2/2)
