import sys;sys.path.insert(0,".")
from getcat import g
import urllib.parse,os
os.makedirs("web/ko",exist_ok=True)
for t in sys.argv[1:]: s=g("https://ko.wikipedia.org/wiki/"+urllib.parse.quote(t),"web/ko/"+t+".html");print(t,len(s))
