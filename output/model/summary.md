# Learned ranking: summary

Trained on 905 markets as of Sep 2024 (target: early-stage rounds per product, Oct 2024 - Sep 2026).
Out-of-fold rank correlation, grouped by parent category: 0.524.
Ranked today: 770 markets that pass the scope gates G1-G4 and have >= 50 reviews in the last year.
Of today's top 15, 11 stay in the top 15 in at least 80% of 1000 bootstrap refits.

## Learned weights (standardised; 90% bootstrap interval)

| Signal | Weight | Share | 90% interval |
|---|---|---|---|
| review growth vs G2 | -0.055 | 8% | -0.106 to -0.004 |
| review volume | +0.112 | 15% | +0.073 to +0.150 |
| share of new products | +0.066 | 9% | +0.022 to +0.115 |
| early-stage rounds per product | +0.450 | 61% | +0.387 to +0.503 |
| exits in the parent category | +0.050 | 7% | -0.006 to +0.108 |

## Top 15

| Rank | Market | Parent | P(top 15) | Main driver |
|---|---|---|---|---|
| 1 | AI SDK | Generative AI | 100% | early-stage rounds per product |
| 2 | Unified APIs | Development | 100% | early-stage rounds per product |
| 3 | Financial Reconciliation | Accounting & Finance | 100% | early-stage rounds per product |
| 4 | Secure Code Review | DevSecOps | 100% | early-stage rounds per product |
| 5 | AI Proposal Generator Tools | Artificial Intelligence | 100% | early-stage rounds per product |
| 6 | AI Orchestration | Artificial Intelligence | 100% | early-stage rounds per product |
| 7 | Enterprise AI Chatbots | Artificial Intelligence | 100% | early-stage rounds per product |
| 8 | Anti-Money Laundering (AML) | Governance, Risk & Compliance | 100% | early-stage rounds per product |
| 9 | Non-Human Identity Management (NHIM) Solutions | Artificial Intelligence | 99% | early-stage rounds per product |
| 10 | AI Note-Taking Software | Artificial Intelligence | 87% | early-stage rounds per product |
| 11 | Cryptocurrency Payment Gateways | Cryptocurrency | 73% | early-stage rounds per product |
| 12 | AI SOC Agents | System Security | 76% | early-stage rounds per product |
| 13 | AI Agents For Business Operations | AI Agents | 80% | early-stage rounds per product |
| 14 | Embedded Integration Platforms | Cloud Data Integration | 66% | early-stage rounds per product |
| 15 | Financial Close | Accounting & Finance | 43% | early-stage rounds per product |
