import json,time
import getcat;from getcat import g
from kcand import *
d=json.load(open("web/cat/out.json"));L=[]
ti={nz(k):v[0] for k,v in d.items()}
for k,(n,l,a,b,ha) in F.items():
    for i in N.get(k,[]):
        if any(a+1<=y<=b+3 for y in Y[i]): L.append([n,l or ti.get(k),[i]])
L+= [[a[0],a[1],a[2]] for a in json.load(open("web/en-todo.json"))]
json.dump(L,open("web/en-list.json","w"));print(len(L),[x for x in L if not x[1]],flush=True)
for n,x,i in L:
    if x: g("https://en.wikipedia.org/wiki/"+x,"web/en/"+x.replace("/","_")+".html");time.sleep(1.3)
print("done")
