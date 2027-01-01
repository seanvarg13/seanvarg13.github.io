from st3 import *
from s2 import HF,PF
def ped(r,gr):
    """draft pick and last year's measured speed and contact (radar and ball tracking; nothing from a trained model)"""
    fn="ped-draft.pkl";D={}
    for yy in range(1998,2027):
        for i,pk,b,_ in RD(f"draft-{yy}"):
            if pk: D.setdefault(i,[]).append((yy,pk))
    sc=pickle.load(open("sc.pkl","rb"))["P" if gr=="pitching" else "H"];ks=["fbv","whf","gb","k","bb"] if gr=="pitching" else ["ev90","brl","spd","whf","k"];js=[(PF if gr=="pitching" else HF).index(k) for k in ks];o=[]
    for i,y in zip(r.id,r.y):
        v=[z for z in D.get(i,[]) if z[0]<y];e=[np.log(min(p for _,p in v)) if v else 8.]
        for t in(1,2):
            q=sc.get((i,y-t,"mlb")) or sc.get((i,y-t,"aaa"));e+=list(q[1][js]) if q is not None else [np.nan]*len(js)
        o.append(e)
    return np.array(o,float)
def mat(gr,ver,Y,parts="xtcsp"):
    R=build(gr,ver);c=[k for k in R if k[:2]=="x_"];K=(R.PA>0).values|(Y==2027)&(R.y==2027).values;r=R[K].reset_index(drop=True);X=[r[c].values.astype(float)]
    if "t" in parts: X.append(teamf(gr,ver,Y)[K].values)
    if "c" in parts: X.append(extra(r,ver))
    if "s" in parts and gr=="pitching": X.append(shf(ver,Y)[K].values)
    if "p" in parts: X.append(ped(r,gr))
    return r,np.hstack(X)
