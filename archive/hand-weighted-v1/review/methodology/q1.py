from base import *
r = run(); q = r.scored[r.scored.status=='qualified']; qids=list(q.market_id)
print('qualified', len(qids)); T15=top(r); T30=top(r,30)
stored = pd.read_csv('out/scored_markets.csv',dtype={'market_id':str})
print('matches stored top15:', T15==list(stored.dropna(subset=['rank']).sort_values('rank').market_id[:15]))
S2 = S.copy(); S2['value']=pd.to_numeric(S2.value,errors='coerce'); S2['n_basis']=pd.to_numeric(S2.n_basis,errors='coerce')
for sig in scored_signals():
    d = S2[(S2.signal_id==sig.signal_id)&S2.market_id.isin(qids)].set_index('market_id')
    d = d.reindex(qids)
    nn = d.value.notna()
    t30 = d.reindex(T30); t30v = t30[t30.value.notna()]
    print(f"{sig.signal_id:30s} null={1-nn.mean():.2f} nb med={d.n_basis[nn].median() if nn.any() else np.nan} p10={d.n_basis[nn].quantile(.1) if nn.any() else np.nan} | top30 nonnull={len(t30v)} nb<10={(t30v.n_basis<10).sum()} nb<20={(t30v.n_basis<20).sum()} | all nb<10={(d.n_basis[nn]<10).sum()}  mode={d.value.mode().iloc[0] if nn.any() else np.nan} modeshare={(d.value==d.value.mode().iloc[0]).sum()/max(nn.sum(),1) if nn.any() else 0:.2f} min={d.value.min():.3g} med={d.value.median():.3g} max={d.value.max():.3g}")
