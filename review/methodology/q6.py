from base import *
import pipeline.scoring as sc
r=run(); T15=top(r); s=r.scored.set_index('market_id'); q=s[s.status=='qualified']
P=q[['whitespace','pull','emerging','exit','talent','buyer','leadership']].astype(float)
W=config.WEIGHTS
def tops(Pm, w=W):
    tot = sum(Pm[k].fillna(50)*v for k,v in w.items())/sum(w.values())
    return list(tot.sort_index().sort_values(ascending=False,kind='mergesort').index[:15])
t=tops(P); print('null pillar=50: overlap',len(set(t)&set(T15)),'in',[names[x] for x in t if x not in T15],'out',[names[x] for x in T15 if x not in t])
# gap structure
tot=q.total.astype(float).sort_values(ascending=False)
print('score #1,#5,#7,#15,#16,#20,#30:', [round(tot.iloc[i],2) for i in [0,4,6,14,15,19,29]])
print('markets within 1 point of #15:', ((tot>tot.iloc[14]-1)&(tot<tot.iloc[14]+1)).sum())
# stable core across all reasonable variants
