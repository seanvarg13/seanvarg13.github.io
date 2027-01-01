from score import *
import sys
pr=pickle.load(open(sys.argv[1] if len(sys.argv)>1 else "orig/preds.pkl","rb"))
y=2025;raw=[(i,s) for i,n,_,pos,lg,s in json.load(open(P+f"raw/{y}-1-hitting.json")) if pos!="P"]
M=np.array([[float(s.get(k) or 0) for k in("baseOnBalls","hitByPitch","hits","doubles","triples","homeRuns","plateAppearances")] for i,s in raw]);M[:,2]-=M[:,3:6].sum(1);pa=M[:,6]
R=M[:,:6]/np.maximum(pa,1)[:,None]
K=[pr.get((i,y)) for i,s in raw];keep=np.array([k is not None for k in K])
def comp(k):
    b=1-k["SO"]-k["BB"]-k["HBP"];h=k["HR"]*b;n=b-h;return [k["BB"],k["HBP"],n*k["S"],n*k["D"],n*k["T"],h]
Q=np.array([comp(k) if k else [0]*6 for k in K])
def rm(ca,cp):
    a=R@ca;p=Q@cp;w=pa*keep;e=(a-np.average(a,weights=w))-(p-np.average(p,weights=w));return 1e5*np.sqrt(np.average(e*e,weights=w))
def mom(c): a=R@c;return np.sqrt(np.cov(a,aweights=pa,bias=True)),a.std()
H=np.array([C[z] for z in range(2015,2027)]);rng=np.random.default_rng(0);c0=np.array(C[2025])
print("site's 2025 set",rm(c0,np.array(C[2024])),rm(c0,c0),mom(c0))
T=(.0438855,.0756095)
for z in(2022,2026): c=np.array(C[z]);print("with",z,"set",rm(c,np.array(C[2024])),rm(c,c),mom(c))
print("2025 set scaled up",T[0]/mom(c0)[0],rm(c0*T[0]/mom(c0)[0],np.array(C[2024])),rm(c0*T[0]/mom(c0)[0],c0*T[0]/mom(c0)[0]))

OLD={2014:(.689,.722,.892,1.283,1.635,2.135),2013:(.690,.722,.888,1.271,1.616,2.101),2012:(.691,.722,.884,1.257,1.593,2.058),2011:(.694,.726,.890,1.270,1.611,2.086),2010:(.701,.732,.895,1.270,1.608,2.072)}
for z,c in OLD.items(): c=np.array(c);print(z,np.round(mom(c),6),round(rm(c,c),1))
from scipy.optimize import minimize
mu=H.mean(0);V=np.cov(H.T)+np.eye(6)*1e-6;Vi=np.linalg.inv(V)
con={"type":"eq","fun":lambda c:[(u-v)*1e4 for u,v in zip(mom(c),T)]}
m=minimize(lambda c:(c-mu)@Vi@(c-mu),c0,constraints=con,method="SLSQP").x;print("likeliest set",m.round(4),"dist2",(m-mu)@Vi@(m-mu),rm(m,np.array(C[2024])),rm(m,m))
L=np.linalg.cholesky(V);o=[]
for _ in range(400):
    c1=mu+L@rng.standard_normal(6);r=minimize(lambda c:(c-c1)@Vi@(c-c1),c1,constraints=con,method="SLSQP")
    if r.success: o.append((rm(r.x,np.array(C[2024])),rm(r.x,r.x)))
print(len(o),np.percentile(o,[0,5,50,95,100],axis=0).round(1))
print("rivals 2025",{n:round(rv(n,2025,"wOBA")["wla_rmse"]*1e5,1) for n in("OOPSY","Steamer","ZiPS","Aggregate","The BAT X","ATC")})
