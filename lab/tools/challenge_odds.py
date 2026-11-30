"""Odds of passing a prop-firm challenge inside a fixed number of trading days, on made-up trades.

A calculator, not a strategy and not a gate. It uses no market data: a losing trade loses one unit of risk (R), a winner
makes b times R, and the win rate is set so the profit factor before costs is what you ask for (1.0 = no edge).
The trader never takes a trade whose loss would break the daily limit or the maximum-loss line, so "not passed" means
out of time or boxed in under the limits.

Rules modelled, as the lab recorded them in November 2026 (CHECK THEM AGAINST THE FIRM'S OWN PAGE BEFORE RELYING ON THIS):
  2step: FTMO 2-Step. +10%, then +5% from a fresh balance. Daily loss 5% of the start. Max loss 10% under the start.
         At least 4 trading days in each phase.
  1step: FTMO 1-Step. +10%. Daily loss 3% of the midnight balance. Max loss 10% under the highest midnight balance.
         The best day may be at most half of the profit.
Not modelled: swings of open trades inside the day (limits are checked on closed trades), news and weekend rules,
the firm's right to refuse an account for gambling-style trading, and fees.

Usage (from the repo root): python lab/tools/challenge_odds.py [days]
"""
import sys
import itertools
import numpy as np

DAYS = int(sys.argv[1]) if len(sys.argv) > 1 else 21

def sim(model, risk, k, b, pf, cost=0.05, days=21, n=60000, seed=3):
    """model: '2step' or '1step'. risk: fraction of start lost per losing trade. k: max trades a day. b: win multiple of R.
    pf: profit factor BEFORE costs (1.0 = no edge). cost in R per trade. Returns pass prob within `days`, breach prob."""
    rng=np.random.default_rng(seed)
    p = pf/(pf+b)                       # win prob so that p*b/(1-p) = pf
    bal=np.zeros(n); phase=np.zeros(n,int)   # 0 phase1, 1 phase2 (2step only), 2 passed, 3 failed
    hi=np.zeros(n); dcount=np.zeros(n,int); best=np.zeros(n); 
    for d in range(days):
        start=bal.copy(); 
        if model=='2step': dlim=0.05; floor=np.full(n,-0.10)
        else: dlim=0.03*(1+start); hi=np.maximum(hi,start); floor=hi-0.10*(1+hi)
        traded=np.zeros(n,bool)
        for _ in range(k):
            tgt=np.where(phase==0,0.10,0.05)
            act=(phase<2)&(bal<tgt-1e-12)
            # never take a trade whose loss would breach the daily limit or the max-loss line
            lossto=bal-risk*(1+cost)
            act&=(start-lossto<dlim-1e-12)&(lossto>floor+1e-12)
            if not act.any(): break
            win=rng.random(n)<p
            bal=np.where(act,bal+np.where(win,b*risk,-risk)-cost*risk,bal); traded|=act
        dcount[traded]+=1
        best=np.maximum(best,np.where(phase<2,bal-start,0))
        if model=='2step':
            h0=(phase==0)&(bal>=0.10-1e-12)&(dcount>=4); h1=(phase==1)&(bal>=0.05-1e-12)&(dcount>=4)
            phase[h1]=2; phase[h0]=1; bal[h0]=0; dcount[h0]=0
            idle=(phase<2)&~traded; dcount[idle&(bal>=np.where(phase==0,0.10,0.05)-1e-12)]+=1
        else:
            ok=(phase==0)&(bal>=0.10-1e-12)&(best<=0.5*bal+1e-12)
            phase[ok]=2
    stuck=(phase<2)
    return (phase==2).mean(), stuck.mean()
for model in ('2step','1step'):
    for pf,label in ((1.0,'no edge'),(0.9,'losing rule (PF 0.9)'),(1.15,'small edge (PF 1.15)'),(1.3,'good edge (PF 1.3)')):
        res=[]
        for risk,k,b in itertools.product((0.005,0.01,0.015,0.02,0.025,0.03,0.04),(1,2,3,5,8),(1.0,2.0,3.0)):
            ps,st=sim(model,risk,k,b,pf,days=DAYS,n=20000)
            res.append((ps,st,risk,k,b))
        res.sort(reverse=True)
        top=res[0]; ps,st=sim(model,top[2],top[3],top[4],pf,days=DAYS,n=200000,seed=9)
        low=[r for r in res if r[2]==0.005 and r[3]==2 and r[4]==2.0][0]
        print(f"{model} {label:22s} best: pass {ps:.1%} in {DAYS} days (not finished {st:.1%}) with risk {top[2]:.1%}, {top[3]} trades/day, {top[4]:.0f}R wins | cautious 0.5% x2/day 2R: pass {low[0]:.1%}, unfinished {low[1]:.1%}")
