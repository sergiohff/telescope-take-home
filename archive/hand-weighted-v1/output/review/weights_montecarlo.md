# Monte Carlo over the pillar weights

10,000 draws per sampler, seed 42, 424 qualified markets, pillars: whitespace, pull, emerging, exit, talent, buyer.

## Sanity check
alpha = 1e6*w: sampled top 15 equals today's top 15 in ALL 1000 draws (first draw overlap 15/15).

## Top 10 by P(top 15), any weighting (Dirichlet alpha = 1)
| market | today | P(top 15) | P(top 5) | median rank | rank p5-p95 |
|---|---|---|---|---|---|
| AI Legal Assistant | 1 | 79.3% | 64.7% | 2.0 | 1-68 |
| Large Language Model Operationalization (LLMOps) | 2 | 71.7% | 53.0% | 5.0 | 2-86 |
| Workload Automation | 4 | 65.2% | 27.2% | 10.0 | 2-56 |
| Insurance Analytics | 6 | 59.4% | 30.4% | 11.0 | 1-61 |
| AI Security Solutions | 8 | 55.8% | 26.6% | 12.0 | 2-81 |
| Incident Response | 21 | 52.5% | 16.6% | 15.0 | 2-60 |
| Master Data Management (MDM) | 17 | 52.1% | 25.9% | 14.0 | 1-70 |
| Agentic Analytics | 7 | 46.7% | 4.1% | 17.0 | 6-51 |
| Threat Intelligence | 5 | 45.0% | 22.4% | 19.0 | 1-165 |
| Non-Human Identity Management (NHIM) Solutions | 43 | 44.2% | 21.2% | 21.0 | 2-203 |

## Top 10 by P(top 15), near our judgment (Dirichlet alpha = 20*w/sum(w))
| market | today | P(top 15) | P(top 5) | median rank | rank p5-p95 |
|---|---|---|---|---|---|
| AI Legal Assistant | 1 | 99.9% | 99.1% | 1.0 | 1-2 |
| Large Language Model Operationalization (LLMOps) | 2 | 99.6% | 96.2% | 2.0 | 2-5 |
| Answer Engine Optimization (AEO) | 3 | 95.5% | 79.6% | 3.0 | 2-15 |
| Workload Automation | 4 | 90.0% | 44.1% | 6.0 | 3-21 |
| Agentic Analytics | 7 | 80.2% | 5.0% | 9.0 | 6-26 |
| Threat Intelligence | 5 | 74.5% | 35.8% | 8.0 | 2-51 |
| Insurance Analytics | 6 | 71.6% | 25.8% | 9.0 | 3-39 |
| AI Security Solutions | 8 | 70.4% | 24.5% | 9.0 | 3-44 |
| RFP | 9 | 70.0% | 25.1% | 10.0 | 4-38 |
| Contractor Payments | 10 | 65.6% | 12.2% | 11.0 | 5-52 |

## Today's top 15 that fall below 50% P(top 15)
- Any weighting: Answer Engine Optimization (AEO) (today #3, 42%); Threat Intelligence (today #5, 45%); Agentic Analytics (today #7, 47%); RFP (today #9, 40%); Contractor Payments (today #10, 23%); AI Recruiting (today #11, 11%); AI Code Generation (today #12, 23%); AI Coding Assistants (today #13, 10%); Identity and Access Management (IAM) (today #14, 36%); AI Proposal Generator Tools  (today #15, 43%)
- Near our judgment: Identity and Access Management (IAM) (today #14, 44%); AI Proposal Generator Tools  (today #15, 45%)

## Plain reading
AI Legal Assistant is in the top 15 under 79% of all possible weightings, so it does not depend on our weights.
5 of today's 15 stay in the top 15 in at least half of all weightings; the others are there partly because of how we chose to weight the pillars.
When weights only wobble around our judgment, the list is steadier (see the second table), so the roughly-right weights matter less than the choice of which pillars to include.
