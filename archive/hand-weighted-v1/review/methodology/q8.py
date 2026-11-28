from base import *
r=run(); T15=top(r)
S2=S.copy(); nb=pd.to_numeric(S2.n_basis,errors='coerce')
mask=S2.signal_id.isin(['P3_vendor_traffic_growth','T1_young_headcount_growth','T2_young_eng_growth','L2_same_space_leader_share'])&(nb<10)
S2.loc[mask,'value']=np.nan; print('nulled rows', mask.sum())
t=top(run(signals=S2)); print('young-vendor min_n 10: overlap',len(set(t)&set(T15)),'in',[names[x] for x in t if x not in T15],'out',[names[x] for x in T15 if x not in t])
w=dict(config.WEIGHTS); w['leadership']=0
t2=top(run(w,signals=S2)); print('min_n10 + drop leadership: overlap',len(set(t2)&set(T15)),'in',[names[x] for x in t2 if x not in T15],'out',[names[x] for x in T15 if x not in t2])
