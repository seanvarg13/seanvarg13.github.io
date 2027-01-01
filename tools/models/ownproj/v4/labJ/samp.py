import json,random,urllib.parse,re,time,pandas as pd
from getcat import g
L=pd.read_csv("lines.csv");q=L[(L.lg=="NPB")];n=q.groupby("id").name.first()
random.seed(7);ids=sorted(n.index);random.shuffle(ids);k=0
for i in ids[:34]:
    s=g("https://en.wikipedia.org/wiki/"+urllib.parse.quote(n[i].replace(" ","_")),f"web/en/s{i}.html")
    ja=re.search(r'href="(https://ja\.wikipedia\.org/wiki/[^"]+)"',s)
    if ja: g(ja[1],f"web/ja/p{i}.html")
print("done")
