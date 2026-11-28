from base import *
r = run(); q = r.scored[r.scored.status=='qualified'].set_index('market_id'); qids=list(q.index)
V = r.values.reindex(qids)
cols=[s.signal_id for s in scored_signals() if s.signal_id!='L1_prior_exit_share']+['W_hhi','G3_solo_share','G4_software_vendor_share','G3_b2b_vendor_share']
C = V[cols].corr(method='spearman')
pairs=[(a,b,C.loc[a,b]) for i,a in enumerate(cols) for b in cols[i+1:]]
for a,b,c in sorted(pairs,key=lambda x:-abs(x[2]))[:14]: print(f"{a:28s} {b:28s} {c:+.2f} n={V[[a,b]].dropna().shape[0]}")
for a,b in [('P1_review_growth_rel','P2_buyer_breadth_growth_rel'),('W_top3_share','W_hhi'),('E1_young_vendor_share','E2_new_product_share'),('T1_young_headcount_growth','T2_young_eng_growth'),('E1_young_vendor_share','E3_early_rounds_per_product'),('E2_new_product_share','E3_early_rounds_per_product'),('P1_review_growth_rel','E2_new_product_share')]:
    print('PAIR',a,b,round(C.loc[a,b],3))
P = q[['whitespace','pull','emerging','exit','talent','buyer','leadership','fragmentation','complacency']].astype(float)
print(P.corr(method='spearman').round(2))
