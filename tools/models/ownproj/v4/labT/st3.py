from cl import *
def wr(a,p,w): e=(p-np.average(p,weights=w))-(a-np.average(a,weights=w));return np.sqrt(np.average(e**2,weights=w))
def shf(ver,Y):
    fn=f"sh-{ver}-{Y}.pkl"
    if os.path.exists(fn): return pickle.load(open(fn,"rb"))
    r,X=clf(ver);o={}
    a=shares(ver,"tSV",4,15.,Y,X,r,4);b=shares(ver,"tSV",0,15.,Y,X,r);h=shares(ver,"tHLD",0,15.,Y,X,r);s=(a+b)/2
    y=r.y.values;k=known(r)&(y<=Y);ix=groups(r,y,k);mx=np.full(len(r),np.nan);rr=mx.copy()
    for J in ix.values():
        J=np.array(J);v=np.nan_to_num(s[J]);z=np.sort(v)[::-1];mx[J]=np.where(v==z[0],z[1] if len(z)>1 else 0,z[0]);rr[J]=rk(v)
    G0=np.clip(np.nan_to_num(stage1("pitching",ver)[Y]["U"])/4.3,20,62)
    o=pd.DataFrame({"h_s":s,"h_h":h,"h_mx":mx,"h_r":rr,"h_c":np.nan_to_num(s)*40/G0,"h_hc":np.nan_to_num(h)*80/G0});pickle.dump(o,open(fn,"wb"));return o
if __name__=="__main__":
    for v in("od","jan"):
        for Y in range(2018,2028 if v=="jan" else 2027): shf(v,Y)
        print("sh",v,flush=True)
