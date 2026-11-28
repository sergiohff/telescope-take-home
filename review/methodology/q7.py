from base import *
import pipeline.scoring as sc, pipeline.registry as reg
base_r = run(); T15 = top(base_r); W = dict(config.WEIGHTS)
rows=[]
def rec(name, r, extra=''):
    t = top(r); q=(r.scored.status=='qualified').sum()
    rows.append((name, q, len(set(t)&set(T15)), ', '.join(names[x].strip() for x in t if x not in T15), ', '.join(names[x].strip() for x in T15 if x not in t), extra))
for v in [100,150,250]:
    config.GATE_MIN_REVIEWS_LAST24=v; rec(f'G2 reviews>={v}', run())
config.GATE_MIN_REVIEWS_LAST24=150
for v in [0.8,0.9,1.0]:
    config.GATE_MIN_PULL=v; rec(f'G5 P1>={v}', run())
config.GATE_MIN_PULL=0.9
rec('equal weights', run({k:1.0 for k in W}))
for p in W:
    for d in (+0.05,-0.05):
        w=dict(W); w[p]=max(w[p]+d,0); s=sum(w.values()); w={k:x/s for k,x in w.items()}
        rec(f'{p} {d:+.2f}', run(w))
w=dict(W); w['leadership']=0; rec('drop leadership', run(w))
# G3/G4 off
for g,attrs in [('G3 off',{'GATE_MAX_SOLO_SHARE':1.0,'GATE_MIN_B2B_VENDOR_SHARE':0.0}),('G4 off',{'GATE_MIN_SOFTWARE_VENDOR_SHARE':0.0}),('G3+G4 off',{'GATE_MAX_SOLO_SHARE':1.0,'GATE_MIN_B2B_VENDOR_SHARE':0.0,'GATE_MIN_SOFTWARE_VENDOR_SHARE':0.0})]:
    old={a:getattr(config,a) for a in attrs}
    for a,x in attrs.items(): setattr(config,a,x)
    rec(g, run())
    for a,x in old.items(): setattr(config,a,x)
# signal-structure variants: drop a signal by nulling it
def drop(sig_ids):
    S2=S.copy(); S2.loc[S2.signal_id.isin(sig_ids),'value']=np.nan; return S2
rec('E3 dropped (E1~E3 rho .70)', run(signals=drop(['E3_early_rounds_per_product'])))
rec('E1 dropped', run(signals=drop(['E1_young_vendor_share'])))
rec('P2 dropped (pull=P1,P3)', run(signals=drop(['P2_buyer_breadth_growth_rel'])))
rec('P1 dropped (pull=P2,P3)', run(signals=drop(['P1_review_growth_rel'])))  # note G5 uses P1 -> skip; handled below
rec('T2 dropped', run(signals=drop(['T2_young_eng_growth'])))
rec('W_top3 -> W_hhi', run(signals=S.assign(signal_id=S.signal_id.replace({'W_top3_share':'W_tmp','W_hhi':'W_top3_share'})).assign(signal_id=lambda d:d.signal_id.replace({'W_tmp':'W_hhi'}))))

from collections import Counter
# rebuild sets from rows: count how often each base top15 market stays (exclude broken P1-dropped and equal weights)
valid=[r for r in rows if not r[0].startswith('P1 dropped')]
stay=Counter()
for r in valid:
    out=set(x.strip() for x in r[4].split(', ') if x)
    for m in T15:
        if names[m].strip() not in out: stay[names[m].strip()]+=1
print(len(valid),'variants'); print(stay.most_common())
ent=Counter(x.strip() for r in valid for x in r[3].split(', ') if x); print('entrants',ent.most_common(6))
