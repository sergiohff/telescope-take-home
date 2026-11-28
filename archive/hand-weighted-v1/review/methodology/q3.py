from base import *
pd.set_option('display.width',200)
r = run(); q = r.scored[r.scored.status=='qualified'].set_index('market_id'); qids=list(q.index)
P = q[['whitespace','pull','emerging','exit','talent','buyer','leadership']].astype(float)
print(P.corr(method='spearman').round(2))
print('pillar null counts', P.isna().sum().to_dict())
Pc = r.percentiles
for c in Pc.columns:
    vc = Pc[c].dropna().round(4).value_counts()
    big = vc[vc>=10]
    if len(big): print(c, 'tied groups>=10:', {k:int(v) for k,v in big.items()})
print('exit pillar distinct values', P.exit.nunique(), 'largest tie', P.exit.round(4).value_counts().iloc[0])
print('whitespace_raw ties at 100-ish?', r.scored.whitespace.round(3).value_counts().head(3).to_dict())
T15=top(r)
print(q.loc[T15,['market_name','leadership','exit','total']].assign(L2=r.values.reindex(T15)['L2_same_space_leader_share']))
# tie effect: break ties randomly (jitter) in L2 and X signals? Alternative: treat L2==0 tie -> compare with leadership using 'min' / 'max' rank
import pipeline.scoring as sc
orig = sc.percentile
def mk(method):
    def p(values, direction):
        o = values if direction=='+' else -values
        n=int(o.notna().sum())
        if n==0: return pd.Series(np.nan,index=values.index)
        return (o.rank(method=method)-0.5)/n*100 if method!='random' else None
    return p
for m in ['min','max','dense']:
    sc.percentile = mk(m)
    t = top(score_markets(M,S))
    print('ties', m, 'overlap', len(set(t)&set(T15)), 'rank-shift sum', sum(abs(t.index(x)-T15.index(x)) for x in T15 if x in t), 'in',[names[x] for x in t if x not in T15],'out',[names[x] for x in T15 if x not in t])
sc.percentile=orig
# random jitter tie-breaking, 200 draws
rng=np.random.default_rng(0); ov=[]; shifts=[]
def pj(values,direction):
    o = values if direction=='+' else -values
    n=int(o.notna().sum())
    if n==0: return pd.Series(np.nan,index=values.index)
    o = o + rng.uniform(0,1e-9,len(o))*(o.abs().max() or 1)
    return (o.rank(method='first')-0.5)/n*100
sc.percentile=pj
from collections import Counter; cnt=Counter()
for i in range(100):
    t=top(score_markets(M,S)); ov.append(len(set(t)&set(T15))); cnt.update(t)
    shifts.append(np.mean([abs(t.index(x)-T15.index(x)) for x in T15 if x in t]))
sc.percentile=orig
print('random tie-break: overlap min/median', min(ov), np.median(ov), 'mean abs shift', np.mean(shifts))
print('freq<100 in top15:', {names[k]:v for k,v in cnt.items() if v<100})
