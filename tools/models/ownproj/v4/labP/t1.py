from h import *
Xc=Q0[:,CLEAN];grp={"st":[n[:2]=="o_" for n in NN],"spr":[n[:2]=="g_" for n in NN],"role":[n[:2] in("r1","r2") for n in NN],"gbh":[n[:2]=="h_" for n in NN],"ars":[n[:2] in("v_","c_","l_") for n in NN]}
import sys
for c in("SO","BB","HR"):
    t=Y[c][0]-OP[c];w=Y[c][1]
    P_("s1 no park",c,O0[c]);P_("s1 park",c,OP[c]);a=OP[c]+gb(Q0,t,w);r=OP[c]+rd(Q0,t,w);P_("gb Q",c,a);P_("rd Q",c,r);P_("avg Q",c,(a+r)/2)
    a=OP[c]+gb(Xc,t,w);r=OP[c]+rd(Xc,t,w);P_("avg Q clean",c,(a+r)/2)
    for g,m in {**grp,"all":[True]*len(NN)}.items():
        X=np.c_[Xc,XN[:,np.array(m)]];a=OP[c]+gb(X,t,w);r2=OP[c]+rd(X,t,w);P_("gb +"+g,c,a);P_("avg +"+g,c,(a+r2)/2)
