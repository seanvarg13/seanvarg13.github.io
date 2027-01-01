import time
from getcat import g
import klist
o,_=klist.go()
for z in range(3):
    for n,i,yy,my,ja,ko in o:
        import os
        f=f"web/ja/p{i}.html" if ja else f"web/ko/p{i}.html"
        if ja or ko: os.path.exists(f) or (g(ja or ko,f),time.sleep(1.5))
print("done",flush=True)
