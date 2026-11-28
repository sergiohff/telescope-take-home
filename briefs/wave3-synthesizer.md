# Wave 3: synthesizer (2:15-2:45, model fable)

MODE: IMPLEMENT. Role: synthesizer. Stop at 2:45 on the clock.
Prepend briefs/_common.md, with one difference: you do NOT query the warehouse at all.

Read:
- contracts/
- prep/market-design.md (the reasoning)
- every output/signals/*_notes.md
- output/foundation/funnel.csv and output/run_meta.json

Run `uv run python -m pipeline.validate`, then `uv run python -m pipeline.score`, then read:
- output/report.md
- output/scored_markets.csv
- output/robustness.csv

Your files:
- output/synthesis.md (the only file you write)

Write synthesis.md, at most 1 page, for the README and the walkthrough:
1. **Tensions:** for each thesis tension, the rule we used and what it did to the ranking,
   with one concrete market as the example. The four tensions:
   - fragmented vs complacent incumbent
   - emerging vs enough evidence (watchlist)
   - emerging vs exit history (parent-level exits)
   - fragmented vs pull (G5)
2. **Does the shortlist make sense?** For each of the top 5, one sentence on whether a VC
   would recognize it as plausible, and the most likely artifact if it isn't (e.g. a
   review campaign, a domain-match failure, a tiny basis).
3. **Robustness:**
   - how many of the top 15 are robust
   - which pillar removal moves the ranking most
   - what that says about the weights
4. **Surprises in the data** (from the notes files), each with a number.
5. **Proposed last-minute changes** (at most 3), each with the expected effect. The supervisor decides.

Do not edit scoring code or config. Do not change rankings by hand.
