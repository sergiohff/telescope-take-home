from base import *
r=run(); s=r.scored.set_index('market_id'); V=r.values
ne = s[s.status!='excluded']; sz = ne[(ne.gate_G1=='pass')&(ne.gate_G2=='pass')]
print('pass G1&G2', len(sz), 'G3 fail', (sz.gate_G3=='fail').sum(), 'G3 skip', (sz.gate_G3=='skip').sum(), 'G4 fail', (sz.gate_G4=='fail').sum(), 'G4 skip',(sz.gate_G4=='skip').sum())
solo=V.reindex(sz.index)['G3_solo_share']; b2b=V.reindex(sz.index)['G3_b2b_vendor_share']; sw=V.reindex(sz.index)['G4_software_vendor_share']; cov=sz.coverage.astype(float)
print('solo>0.2', (solo>0.2).sum(), ' b2b<0.6 & cov>=.5', ((b2b<0.6)&(cov>=0.5)).sum(), ' sw<0.6&cov>=.5', ((sw<0.6)&(cov>=.5)).sum())
print('solo med', solo.median(), 'b2b med', b2b.median(), 'sw med', sw.median())
only = lambda g: sz[(sz.failed_gates==g)]
print('fail ONLY G3', len(only('G3')), 'fail ONLY G4', len(only('G4')), 'only G3;G4', len(only('G3;G4')))
for nm in ['AI Search Visibility Optimization Tools','Generative AI Infrastructure','Emerging AI Software','AI Storyboard Generators']:
    m=s[s.market_name.str.strip()==nm].index[0]
    print(nm, s.loc[m,'failed_gates'], 'solo',round(V.at[m,'G3_solo_share'],2),'b2b',round(V.at[m,'G3_b2b_vendor_share'],2),'sw',round(V.at[m,'G4_software_vendor_share'],2),'cov',s.loc[m,'coverage'], 'reviews', s.loc[m,'n_reviews_last24'])
# product overlap AEO vs AI Search Visibility? not available offline; show parent
for nm in ['Answer Engine Optimization (AEO)','AI Search Visibility Optimization Tools']:
    m=s[s.market_name.str.strip()==nm].index[0]; print(nm, s.loc[m,'parent_name'], s.loc[m,'n_products_last24'])
T15=top(r); q=s[s.status=='qualified']
print(q.loc[T15,['market_name','total','leadership','talent']].round(2).to_string())
print('rank16-20', q.sort_values('rank').iloc[15:20][['market_name','total','leadership','talent']].round(2).to_string())
