# Face-validity review (agent face-validity, 14:58 BRT, run of 14:53)

Read-only toward the pipeline. Queries (3, all through the runner, PIPELINE_AGENT=face-validity):
`sql/review/seller_exclusion.sql` (20 rows), `sql/review/funded_young_sensitivity.sql` (20 rows),
`sql/review/funded_young_list.sql` (50 rows). One earlier seller_exclusion run was wrong (leaf count computed
only over the top-20 markets) and was rewritten; the final version reproduces `n_reviews_last24` of
output/foundation/markets.csv to within rounding in all 20 markets.

## 1. Mature markets (source: output/scored_markets.csv, matched by exact market_name)

Matched: CRM (179), Accounting (65), ERP Systems (634), Help Desk (58), Core HR (241), Marketing Automation (36).
No market named "HRIS" exists; Core HR is the closest. Also seen: Accounting Practice Management (1592, rank 263),
Accounting Firms and Marketing Automation Consulting (excluded as Services), CRM for Startups (gated G1;G2).

| Market | Status | Failed gates | Rank (of 368) | Whitespace | Pull | Emerging | Exit | Talent | Buyer | Leadership | Total |
|---|---|---|---|---|---|---|---|---|---|---|---|
| CRM | qualified | none | 27 | 98.8 | 60.1 | 59.1 | 55.4 | 58.3 | 23.0 | 83.1 | 68.0 |
| Accounting | qualified | none | 88 | 88.2 | 43.7 | 45.4 | 60.3 | 72.0 | 16.2 | 35.1 | 58.7 |
| ERP Systems | qualified | none | 122 | 96.3 | 33.5 | 47.6 | 43.0 | 51.9 | 32.2 | 35.1 | 55.3 |
| Help Desk | qualified | none | 133 | 88.7 | 38.5 | 35.0 | 59.4 | 17.6 | 44.2 | 87.1 | 54.1 |
| Core HR | qualified | none | 136 | 68.1 | 74.0 | 40.5 | 50.7 | 36.6 | 16.7 | 35.1 | 53.8 |
| Marketing Automation | qualified | none | 156 | 99.0 | 13.7 | 46.4 | 43.9 | 28.4 | 24.6 | 88.4 | 51.9 |

Findings:
- 1.1 None is gated; all six rank 27-156 of 368, i.e. mid-pack, not at the bottom and not in the top 20. Gates do not remove mature markets.
- 1.2 Mid-pack is plausible for five of six: Emerging is 35-48 and Pull 13-44 (except Core HR 74).
- 1.3 CRM at 27 is the one that ranks high. Cause: Whitespace 98.8 (path = fragmentation, `scored_markets.csv`: fragmentation 98.8, complacency 85.9), 465 products
  so the top-3 review share is tiny, plus Leadership 83.1. The whitespace signal reads "many products" as "fragmented", which is true of CRM in the share sense but not as an opportunity.
- 1.4 Whitespace (weight 0.25) is 88-99 in five of the six mature markets. The pillar rewards size-driven fragmentation; it is the main reason mature markets are not lower.
  Emerging/Pull keep them out of the top 20; none is robust or mostly_robust.

## 2. Top 20 ranked markets

Sources: output/foundation/markets.csv, output/checks/campaign_exposure.csv, output/review/seller_exclusion.csv, output/signals/company_vendors.csv.

| Rank | Market | Products | Coverage | Incentive share recent (prior) | Seller-invited share of attributed last24 (excluded) |
|---|---|---|---|---|---|
| 1 | LLMOps | 69 | 0.94 | 0.61 (0.48) | 0.16 (84 of 519) |
| 2 | AI Legal Assistant | 53 | 0.98 | 0.32 (0.30) | 0.56 (276 of 491) |
| 3 | AEO | 208 | 0.98 | 0.17 (0.14) | 0.40 (910 of 2,268) |
| 4 | AI Security Solutions | 35 | 0.97 | 0.67 (0.21) | 0.12 (27 of 218) |
| 5 | Threat Intelligence | 78 | 1.00 | 0.32 (0.18) | 0.55 (327 of 595) |
| 6 | Insurance Analytics | 11 | 1.00 | 0.49 (0.70) | 0.31 (79 of 251) |
| 7 | Agentic Analytics | 26 | 1.00 | 0.64 (0.49) | 0.38 (211 of 557) |
| 8 | IAM | 84 | 0.96 | 0.65 (0.31) | 0.59 (764 of 1,302) |
| 9 | AI Code Generation | 42 | 0.86 | 0.57 (0.30) | 0.08 (111 of 1,330) |
| 10 | Billing | 205 | 0.96 | 0.35 (0.31) | 0.43 (639 of 1,478) |
| 11 | Incident Response | 50 | 1.00 | 0.47 (0.50) | 0.46 (129 of 284) |
| 12 | MDM | 45 | 0.98 | 0.35 (0.40) | 0.52 (171 of 330) |
| 13 | RFP | 69 | 1.00 | 0.13 (0.19) | 0.52 (211 of 407) |
| 14 | Contractor Payments | 56 | 1.00 | 0.32 (0.37) | 0.84 (3,730 of 4,429) |
| 15 | AI Coding Assistants | 41 | 0.90 | 0.62 (0.30) | 0.13 (133 of 1,056) |
| 16 | AI Recruiting | 109 | 0.99 | 0.28 (0.04) | 0.38 (271 of 711) |
| 17 | Conversational Interface Agents | 31 | 1.00 | 0.43 (0.68) | 0.42 (395 of 930) |
| 18 | Data Exchange Platforms | 24 | 0.88 | 0.44 (0.23) | 0.06 (10 of 173) |
| 19 | AI Proposal Generator Tools | 46 | 1.00 | 0.19 (0.28) | 0.62 (297 of 477) |
| 20 | MDR | 58 | 1.00 | 0.32 (0.28) | 0.82 (863 of 1,058) |

- 2.1 Coverage is 0.86-1.00 (median about 0.98); the lowest are AI Code Generation 0.857, Data Exchange 0.875, Threat/AI Coding 0.90. Coverage is not a weakness here.
- 2.2 Incentive share rose by at least 25 points in 4 top-20 markets (AI Security 0.21 to 0.67, IAM 0.31 to 0.65, AI Coding Assistants 0.30 to 0.62, AI Code Generation 0.30 to 0.57); 14 of 20 markets have a recent incentive share above 0.30.
  Organic-only P1 stays above 1.0 in all 19 markets where it is defined (Insurance Analytics is null).
- 2.3 Seller-invited reviews (already excluded) are 3,730 of 4,429 in Contractor Payments (84%) and 863 of 1,058 in MDR (82%); the surviving base in those markets is 698 and 196 reviews, so P1 and the whitespace signals there rest on a small, non-random remainder.
  Eight top-20 markets exclude at least 50% of their attributed reviews (Legal, Threat Intel, IAM, MDM, RFP, Contractor Payments, MDR, Proposal Generator).
- 2.4 Domain-match failures (company_vendors.csv, vendor_name vs domain; I cannot verify against Harmonic beyond the names, so confidence is stated):
  - Pepper (pepper.inc), AEO: likely wrong. Harmonic row shows founded 2017, 868 staff, Series A last funded 2022, while the other AEO vendors are 2022-2025 startups of 15-450 people. A mismatch of this kind makes AEO's young headcount and E1 look different from a true AEO vendor. Highest-confidence failure.
  - Euna Solutions (eunasolutions.com, founded 2019, 687 staff, RFP) and LevelBlue (levelblue.com, founded 2024, 879 staff, Incident Response and MDR): domain matches the vendor, but both are carve-outs or mergers of old businesses, so "young" is a founding-date artifact (name matches, company is not a startup).
  - Naman Sarawagi (refrens.com), Billing: vendor is a person's name, domain is the product site. Match is plausible but the vendor identity is not the company.
  - Storypeach Technologies Private Limited (wisemonk.io, Contractor Payments), Redsnack Technologies (heymilo.ai, AI Recruiting), Innvo AI (chamelio.ai, Legal): legal-entity name differs from brand domain; most likely correct rebrands, flagged only for manual check.
  - PNL Fintech B.V. (finom.co) and Butler Labs (eve.legal, product Eve): legal entity vs brand, believed correct.
  Name-vs-domain screening of all 293 vendor rows in the top 20 found only these 8 young-vendor candidates; only Pepper is a probable wrong match.

## 3. Young vendors and heavily funded scale-ups

Sources: output/review/funded_young_sensitivity.csv (aggregate), output/review/funded_young_list.csv (vendor rows).
Funded = FUNDING_STAGE in series_c, series_d, series_e, series_late, private_equity, post_ipo, OR total funding (COMPANY_FUNDING.TOTAL_FUNDING_USD) >= $100M. Young = founded >= 2017 and headcount 10-1000.

- 3.1 Top 20 markets have 344 young vendor-market pairs (264 distinct vendors). 50 pairs (45 distinct vendors) are funded: 28 by late stage and 48 by funding total (overlap exists). That is 14.5% of young pairs.
- 3.2 Examples: Legora (Series E, $1.42B, 942 staff, AI Legal), EvenUp (Series E, $370M, 836), LegalOn (Series E, $200M), Together AI ($1.33B, LLMOps), Langchain ($460M, 462), Exa ($357M), Cursor ($3.4B, 828, AI Coding Assistants and AI Code Generation),
  Moonshot AI ($8.3B), Decagon (Series D, $481M), Profound (Series D, $335M, AEO), Orca Security ($632M, AI Security), Tines, Torq, Filigran (security), Oyster, Finom, WRITER.
  Several are listed as "Who to call" in the report (Legora, EvenUp, Langchain, Exa, Profound, Orca).
- 3.3 The funded vendors are concentrated in the top ranks: 9 in LLMOps, 6 in AI Legal, 5 in AI Security, 5 each in Incident Response and AI Coding Assistants.
- 3.4 Sensitivity (young vendors not funded; E1 numerator only, denominator = all matched vendors). Rank is the current rank.

| Rank | Market | n young (funded) | E1 full | E1 excl. | T1 full | T1 excl. (n) | T2 full | T2 excl. (n) |
|---|---|---|---|---|---|---|---|---|
| 1 | LLMOps | 28 (9) | 0.459 | 0.262 | 0.468 | 0.468 (16) | 0.359 | 0.360 (13) |
| 2 | AI Legal Assistant | 23 (6) | 0.451 | 0.294 | 0.310 | 0.206 (14) | 0.450 | -0.050 (6) |
| 3 | AEO | 31 (1) | 0.154 | 0.104 | 0.333 | 0.214 (13) | 0.160 | 0.151 (4) |
| 4 | AI Security Solutions | 17 (5) | 0.500 | 0.235 | 0.112 | 0.238 (8) | 0.171 | 0.200 (7) |
| 5 | Threat Intelligence | 19 (1) | 0.264 | 0.208 | 0.028 | 0.000 (15) | -0.025 | -0.035 (10) |
| 6 | Insurance Analytics | 3 (0) | 0.273 | 0.182 | 0.295 | 0.129 (2) | 0.308 | 0.079 (2) |
| 7 | Agentic Analytics | 6 (1) | 0.231 | 0.192 | 0.166 | 0.059 (3) | 0.224 | 0.121 (3) |
| 8 | IAM | 18 (2) | 0.250 | 0.181 | 0.076 | 0.110 (12) | 0.129 | 0.103 (9) |
| 9 | AI Code Generation | 9 (3) | 0.257 | 0.114 | 0.370 | 0.232 (4) | 0.353 | 0.212 (2) |
| 10 | Billing | 35 (2) | 0.183 | 0.120 | 0.159 | 0.159 (23) | 0.182 | 0.160 (17) |
| 11 | Incident Response | 12 (5) | 0.267 | 0.111 | 0.211 | 0.000 (5) | 0.282 | -0.067 (3) |
| 12 | MDM | 6 (0) | 0.140 | 0.140 | 0.154 | 0.154 (6) | 0.105 | 0.105 (3) |
| 13 | RFP | 25 (1) | 0.362 | 0.261 | 0.176 | 0.262 (16) | 0.166 | 0.235 (7) |
| 14 | Contractor Payments | 20 (2) | 0.364 | 0.255 | 0.331 | 0.266 (14) | 0.283 | 0.283 (8) |
| 15 | AI Coding Assistants | 14 (5) | 0.424 | 0.182 | 0.116 | 0.116 (6) | 0.071 | 0.071 (5) |
| 16 | AI Recruiting | 29 (2) | 0.269 | 0.111 | 0.104 | 0.180 (12) | 0.182 | 0.077 (6) |
| 17 | Conversational Interface Agents | 12 (2) | 0.429 | 0.286 | 0.203 | 0.250 (6) | 0.308 | 0.400 (5) |
| 18 | Data Exchange Platforms | 8 (1) | 0.381 | 0.286 | -0.055 | -0.055 (5) | -0.094 | -0.144 (4) |
| 19 | AI Proposal Generator Tools | 18 (0) | 0.391 | 0.326 | 0.217 | 0.233 (13) | 0.214 | 0.176 (6) |
| 20 | MDR | 11 (2) | 0.200 | 0.109 | 0.102 | 0.043 (6) | 0.181 | 0.000 (5) |

(E1 full here, for LLMOps 0.459, matches the 46% in output/report.md; n_matched differs slightly from the scored basis only where noted by the pipeline.)
Note: the T1/T2 excluded values with n < 5 (Insurance Analytics, Agentic Analytics, AI Code Generation T2, AEO T2, MDR none) would be null under MIN_N = 5; they are shown for information.

- 3.5 E1 falls in 18 of 20 markets (MDM and Proposal Generator are unchanged or barely changed). The largest E1 drops: AI Security 0.50 to 0.235, AI Coding Assistants 0.42 to 0.18, LLMOps 0.46 to 0.26, AI Code Generation 0.26 to 0.11, Incident Response 0.27 to 0.11, AI Recruiting 0.27 to 0.11.
- 3.6 The median growth effect is mixed in sign: excluding scale-ups lowers T2 sharply in AI Legal (0.45 to -0.05, n=6) and Incident Response, but raises T1 in AI Security, RFP and Conversational Interface. Funded companies are not uniformly the fast growers.
- 3.7 Shares of young vendors that are funded in the top-3 markets: LLMOps 32%, AI Legal 26%, AEO 3%. AEO's young share is therefore mostly genuine small startups; LLMOps and AI Legal depend materially on scale-ups.

## Recommended changes (at most 3)

1. Cap young vendors by funding in E1 (series_c or later, or >= $100M total funding does not count as "young emerging"). Expected effect: E1 drops 0.1-0.25 in LLMOps, AI Security, AI Coding, AI Code Generation, AI Legal, Incident Response; ranks 1, 2, 4 and 15 weaken; AEO, MDM, Proposal Generator stay as they are. Needs a one-line decision by the supervisor because "young" is frozen in contracts/definitions.md. A cheaper option is to disclose it in the README as a limitation with the 3.4 table.
2. Add a match-quality screen for young vendors with headcount above 500 or last funded before 2023 while founded 2017+ (Pepper, Euna, LevelBlue), or at minimum drop Pepper from AEO. Expected effect: AEO loses one 868-person "young" vendor; AEO "Who to call" is cleaner; the rest are not materially affected.
3. Down-weight Whitespace for markets with more than about 200 products, or compute fragmentation among markets of comparable size. Expected effect: CRM drops from rank 27, mature markets (Accounting, ERP, Help Desk, Marketing Automation) drop further; top-20 membership is mostly unchanged because the top 20 have 11-208 products.
