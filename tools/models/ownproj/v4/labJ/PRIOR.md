# Written before any scoring or any fit (1 Jan 2027). From general pre-2018 translation lore (NPB/KBO -> MLB: power falls most, strikeouts rise, walks fall), not from 2023-26 players.
List rule: MLB season y in 2009-26 (any PA / BF) and an NPB or KBO season of 100+ PA (hitters) / 30+ IP (pitchers) in y-3..y-1.
Each rate r: gap there x = r/league there - 1, seasons y-1, y-2, y-3 weighted 1, .7, .49 (all his seasons there in the window), sum pulled to 0 by K units.
Expected MLB gap (r/MLB league - 1) = a + d*(share of his weight in KBO) + b*x.  a, d, b: Bayesian linear regression on MLB seasons before y of listed players, prior means / sds:
hitters   SO a +.10 b .8 d +.05 | BB a -.15 b .7 d -.05 | HBP a 0 b .5 d 0 | HR/BIP a -.40 b .5 d -.05 | S/BIN a -.02 b .5 d 0 | D a -.10 b .4 d 0 | T a 0 b .4 d 0
pitchers  SO a -.12 b .8 d -.05 | BB a +.12 b .6 d +.05 | HBP a 0 b .5 d 0 | HR/BIP a +.15 b .3 d +.05 | non-HR hits/BIN a +.02 b .3 d +.01
sd of a .10 (S and hits .03), of b .20, of d .05 (S and hits .02).
K: hitters SO 60 BB 120 HBP 240 HR 170 S 600 D 600 T 600 ; pitchers SO 70 BB 170 HBP 500 HR 800 hits 2000
Player-season noise in the fit: binomial + a between-player sd (relative) of hitters SO .18 BB .25 HBP .5 HR .30 S .06 D .15 T .5; pitchers SO .15 BB .25 HBP .4 HR .2 hits .05.
Blend: share of the translation s = L*Na/(L*Na + Nm + K0); Na = his weighted PA there, Nm = weighted PA (1,.7,.49,.34,.24) in the majors + half of those in the minors behind the model's own forecast. Start L=.7, K0=100.
Only L in {.5,.7,1} and K0 in {50,100,300} may be chosen, on 2018-22, one pair for hitters, one for pitchers, by wOBA. wOBA moves by the change in its composition; ER moves by .7 of it (labP's own rule).
