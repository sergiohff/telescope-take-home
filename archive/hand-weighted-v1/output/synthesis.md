# Synthesis: what the ranking says, and where to doubt it

Sources: output/report.md, scored_markets.csv, shortlist.csv, watchlist.csv and robustness.csv from the supervisor's 14:26 BRT run. There are 368 ranked markets, 3 too new to rank and 23 on the watchlist. The other sources are the `*_notes.md` files (demand_notes.md refreshed 14:27) and logs/agent_runs.md. Revelio churn (T3) is shown as an annotation for the top 30 and is never scored.

## 1. Tensions: the rule, and what it did

| Tension | Rule we used | Effect on the ranking | Example |
|---|---|---|---|
| Fragmented vs complacent incumbent | Whitespace = re-ranked percentile of max(Fragmentation, Complacency); one strong path is enough | Paths split almost evenly (188 fragmentation, 180 complacency), so concentrated markets can still rank high | **Insurance Analytics (#6)**: the top 3 hold 93% of reviews (fragmentation percentile 2.3), but incumbents lost 0.20 stars year over year, so complacency 78.6 carries it |
| Emerging vs enough evidence | Size gates G1 (>= 10 reviewed products) and G2 (>= 150 reviews in 24 months). Size-only failures with P1 >= 1.5 and >= 5 products go to the watchlist. Markets that pass every gate but have fewer than 10 prior reviews are marked `too_new` and listed, not ranked | 23 watchlist and 3 too_new markets, none ranked | **Ambient AI Scribe Platforms**: 15 products, 67 reviews, 1.91x G2, so watchlist only. **AI Agent Observability**: 218 reviews, but its prior window is too thin, so too_new |
| Emerging vs exit history | Exits are measured at the parent category, 2016-10 to 2026-09 (a closed decision). X3 is not normalized | Sibling leaves share one exit score, so the pillar barely separates markets. Dropping it moves the top 15 by 4.7 ranks on average | **LLMOps, AI Code Generation and AI Coding Assistants** all score Exit 48.0 (parent Generative AI). The "379 distinct acquirers" listed for AI Security Solutions belong to its parent, Artificial Intelligence (16,993 vendors) |
| Fragmented vs pull (G5) | G5: P1 >= 0.9x G2 growth, applied before ranking | G5 is the biggest gate (670 to 371, -299). 162 of those 299 are more fragmented than the qualified median (top-3 share 0.51) | **Chatbots**: 266 products and the top 3 hold 17%, but P1 is 0.59, so it is excluded. **Subscription Management** (top 3 16%, P1 0.87) misses by 0.03 |

## 2. Does the top 5 make sense?

1. **LLMOps (82.4)**: a VC would recognize it immediately (LangChain, Arize, OpenRouter in "who to call"). It stays in the top 15 in 8 of 8 variants. Watch: 27% of its switch reviews have no Harmonic match.
2. **AI Legal Assistant (81.9)**: plausible and well known (Legora, EvenUp), and robust. Likely artifact: a **small basis**. It has 176 recent reviews and about 40 prior reviews (implied by the shrunk P1 2.32 and g = 1.48).
3. **AEO (77.1)**: a recognizable 2025-26 category (Profound, Peec AI), but not strictly robust (#33 with equal weights). It leans on whitespace 99.9. Likely artifacts: **cross-listing** (SEO tools spread 1/k across leaves deflate its top-3 share of 19%). A possible **domain-match failure** is Pepper (pepper.inc: 868 people, last funded 2022). Buyers skew small (Buyer 27).
4. **AI Security Solutions (74.8)**: the theme is plausible, and its evidence is the thinnest in the top 5. It has 35 products, 164 recent reviews and about 28 prior. It falls to #23 when pull is dropped. Its top "young" vendor is Orca Security (cloud security, last funded 2022), and 21% of its switch reviews are unmatched.
5. **Threat Intelligence (74.5)**: real, but a VC would call it **mature**, not emerging: talent is 21 and P1 only 1.27. It ranks on fragmentation (top 3 hold 27%), mid-market/enterprise buyers (68%) and a 16% parent exit rate. That makes it a consolidation or exit play. It falls to #28 when whitespace is dropped.

## 3. Robustness

- **2 of the top 15 are robust** (LLMOps, AI Legal Assistant). **8 are mostly robust** (in the top 15 under at least 6 of the 8 variants): ranks 1-6, IAM (#8) and Billing (#9).
- **Dropping Whitespace moves the ranking most**: 7 of the top 15 stay, and the Spearman correlation with the base rank is 0.76 over 368 markets. Next come equal weights (8/15 stay, mean shift 15.1), dropping Pull (8/15) and dropping Emerging (10/15). Dropping Exit, Talent, Buyer or Leadership keeps 11-13 of the 15 (mean shift 3.1-4.7).
- **What it says about the weights:** Whitespace, Pull and Emerging carry 65% of the weight and decide the order. The other 35% acts as a tiebreaker for three reasons:
  - Exit is flat across sibling leaves.
  - Leadership is one mostly-zero signal: 7 of the top 15 have L2 = 0 and tie at percentile 35.1.
  - Talent is missing for 90 of the 368 ranked markets.
- Whitespace swings the most because a max of two percentiles produces many extreme scores.

## 4. Surprises in the data

- **The first vendor-solicited filter was wrong.** The '%seller%' rule also matched the organic source, which leaves 60% of recent and 72% of prior reviews out. The fix took non-seller reviews from 142,940/66,084 to 353,377/239,181. G2-wide growth is 1.48x for reviews and 1.12x for distinct buyers.
- **Unshrunk growth ratios blew up on tiny bases.** P1 reached 311 (Reporting / Nonprofit PM share products). With shrinkage the maximum is 8.6 over all markets and 4.7 among ranked ones.
- **The B2B and software gates barely bite.** G3_b2b has a median of 0.98 and G4 a median of 0.83, so G3 and G4 together remove only 120 of 790 markets.
- **Many reviews skip the direction question.** 1,000,440 of 3.9M reviews leave "right direction?" blank. Name matching was unnecessary, because 92% of switch reviews carry a product id.
- **Young vendors are scarce.** 430 of 1,780 matched markets have none. Engineering growth (T2) is non-null in only 486 markets.
- **Exit data is messy:**
  - EXITED_AT dates go back to 1792.
  - 84% of acquisition prices are null.
  - Acquired domains that redirect hide up to 717 exits (at most about 4%).
  - Revelio churn ranges from 0.11 to 0.25 across 26 of the top 30, so it barely separates markets.

## 5. Changes applied (14:26 run) and the observed effect

| Change | Observed effect |
|---|---|
| P1/P2 shrunk toward the G2 ratio, pseudo-count 20, null when prior < 10 | **My prediction was wrong: AI Security Solutions stays #4.** Its P1 fell from 4.01 to 2.74, which is still high in percentile terms. Its pull is carried by P2 (3.43x, 99th percentile) and backed by Emerging 96 and Buyer 91. The top 15 kept the same members with small reorders: Incident Response 8→11, IAM 9→8, Billing 11→9. The watchlist fell from 58 to 23 because thin-base growth now sits below 1.5x |
| Null-P1 markets moved to `too_new` | 3 markets left the ranking (AI Voice Dictation, AI Agent Observability, Online HR). The top 15 is unchanged. Ranked markets went 362 → 368 (the shrinkage let 9 more pass G5) |
| `mostly_robust` column | 8 of the top 15 flagged, against 2 strictly robust. No rank changes |

**New proposals (the supervisor decides):**
1. **Show "parent-level" on every exit bullet in "why now", or drop exit facts from it.** Expected effect: no rank change. It stops AI Security Solutions' top-5 card from citing the Artificial Intelligence parent's 379 acquirers as evidence about the market itself.
2. **Flag top-15 markets whose top "who to call" vendor was last funded more than 3 years ago and has more than 400 people** as possible domain-match or cross-listing artifacts (Pepper in AEO, Orca in AI Security Solutions). Expected effect: no rank change. It adds a confidence caveat that a partner would otherwise catch in the walkthrough.
