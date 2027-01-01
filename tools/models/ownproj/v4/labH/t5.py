from t4 import *
rep("D0",go(O1,D0))
for x in("yrs","pos","lin","Oa"): rep("+"+x,go(O1,D0+[(x,1)]))
rep("+pos lin",go(O1,D0+[("pos",1),("lin",1)]));rep("+pos lin yrs Oa x3",go(O1,D0+[("pos",1),("lin",1),("yrs",3),("Oa",3)]))
