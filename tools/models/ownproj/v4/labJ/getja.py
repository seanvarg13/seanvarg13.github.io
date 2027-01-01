import os,time,json,urllib.parse
from getcat import g
import klist,pandas as pd
for n,x in klist.FX.items(): g("https://en.wikipedia.org/wiki/"+urllib.parse.quote(x),"web/en/"+x+".html")
for w in range(60):
    if "done" in open("geten2.log").read().split(): break
    time.sleep(15)
o,bad=klist.go();print(len(o),bad,flush=True)
for n,i,yy,my,ja,ko in o:
    if ko: g(ko,f"web/ko/p{i}.html")
    if ja: g(ja,f"web/ja/p{i}.html")
print("done",flush=True)
