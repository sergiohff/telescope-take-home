# Methodology review (phase 1)

Reviewer: methodology-reviewer (critic agent, opus, read-only, offline). Saved by the supervisor
from the agent's return at 1:10 on the clock. Scripts: `review/methodology/q1.py`-`q8.py`
(`uv run python review/methodology/q4.py` from the repo root; in-memory rescoring of output/, no
warehouse, no writes). Numbers below are against the run before phase 2.

## Findings, most important first

1. **Below rank ~11 the order is within noise; the cut at 15 is a coin flip.** #1 82.30, #5 74.51,
   #7 72.66, #15 70.40, #16 70.31. Ranks 8-13 lie within 0.6 points; 4 markets within +/-1 point of #15.
   In 30 sensitivity variants: LLMOps, Threat Intelligence, IAM in 30/30; AI Legal, AEO, AI Security,
   Insurance Analytics, Agentic Analytics 29/30; AI Code Generation, Billing 28; RFP 27. Fragile:
   Incident Response 24, MDM 21, Contractor Payments 18, AI Coding Assistants 13. Most frequent
   entrant: AI Recruiting (15/30). Random tie-breaking (100 draws): median overlap 14, minimum 13.
2. **Leadership is one heuristic signal, mostly zeros, and it punishes zero but not missing.**
   L1 null everywhere; L2 null for 26% of qualified markets and 70% of non-null values are 0, so 191
   markets tie at percentile 35.1 (7 of the top 15). A market with L2 null has its 0.05 weight
   redistributed; a market with L2 = 0 gets 35.1. 8 top-30 L2 values rest on n_basis < 10.
   Spearman with other pillars <= 0.25.
3. **Missing pillars raise totals through per-market renormalisation.** Talent null for 90
   qualified markets, leadership for 96. Insurance Analytics (#6) has both null; scoring a null
   pillar as 50 drops it from the top 15.
4. **Young-vendor medians rest on thin bases.** n_basis < 10 among qualified: P3 100, T1 103,
   T2 117 markets. Demand signals are solid (median n_basis 171-432, none < 20).
5. **No redundant pair.** W_top3_share vs W_hhi rho 0.98 (W_hhi is an annotation, no double count);
   E1 vs E3 0.70; T1 vs T2 0.64; P1 vs P2 0.46 (pull is not double-counted; dropping P2 gives
   overlap 11); pillars pairwise <= 0.35; fragmentation vs complacency -0.08.
6. **Tie blocks:** L2 191 markets; E3 67 at zero rounds; exits tied by parent (105 distinct exit
   pillar values across 368 markets).
7. **G3/G4 do filter, except G3's B2B half.** Of 790 markets past the size gates, G3 fails 82, G4 45.
   The B2B half of G3 removes 1 market (median 0.97); the solo-share half removes 81. G4 off lets in
   AI Search Visibility Optimization Tools (software share 0.51), a sibling of AEO (#3).
8. **Tuned values are stable; weights are sensitive mainly to buyer.** G2 min reviews 100 -> overlap
   13, 250 -> 9; G5 0.8 / 1.0 -> 14; each pillar +/-0.05 -> 12-15 (buyer moves most); equal weights -> 8.

## Recommendations

- R1. Present the top 15 as bands: a core (ranks 1-11) and a bubble (12-15 plus the closest
  challengers), stating the score gap.
- R2. Make leadership (L2) an annotation, weight 0 (expected overlap 13: AI Recruiting and Data
  Exchange Platforms in; Incident Response and MDM out, both already fragile).
- R3. Flag markets ranked on missing pillars (optionally score null pillars as 50).
- R4. Note that AI Search Visibility is an AEO sibling removed by G4. min_n 10 on young-vendor
  medians is defensible but optional (overlap 13).

## Appendix: top-15 overlap by variant (vs the pre-phase-2 top 15)

| Variant | Qualified | Overlap |
|---|---|---|
| G2 >= 100 / 150 (base) / 250 | 424 / 368 / 275 | 13 / 15 / 9 |
| G5 >= 0.8 / 0.9 (base) / 1.0 | 446 / 368 / 292 | 14 / 15 / 14 |
| Equal weights | 368 | 8 |
| Each pillar +/-0.05 | 368 | 12-15 |
| Leadership dropped | 368 | 13 |
| G3 off / G4 off / both off | 402 / 390 / 427 | 12 / 14 / 11 |
| E3 dropped / E1 dropped / P2 dropped / T2 dropped | 368 | 14 / 14 / 11 / 15 |
| W_hhi replaces top-3 share | 368 | 13 |
| Null pillar scored as 50 | 368 | 14 |
| min_n 10 on P3/T1/T2/L2 | 368 | 13 |
| Random tie-break (100 draws) | 368 | median 14, min 13 |
