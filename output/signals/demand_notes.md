# Demand pillar notes (agent: demand)

Refreshed 14:3x BRT after two supervisor changes (see Decisions).

## SQL files used
sql/signals/demand/01_core.sql (P1, P2, B1, G3_solo, E2), 02_concentration.sql (W_top3_share, W_hhi),
03_incumbents.sql (W_leader_rating_decay, W_leader_direction_no), 04_switching.sql (W_leader_net_switch_out,
A_greenfield_switch_share), 05_switch_to_young.sql (A_switch_to_young_share). Built with
`PIPELINE_AGENT=demand uv run python -m pipeline.run_all --pillar demand`; validate passes.

## Attribution and counts
- Attribution mode: fractional 1/k per leaf (foundation market_reviews; output/run_meta.json). Vendor-solicited = REVIEW_SOURCE starting 'invitation from a seller' or containing 'on behalf of seller'.
- G2-wide non-seller reviews (raw, before 1/k): recent 353,377; prior 239,181 (ratio 1.48).
- G2-wide distinct buyer company names: recent 50,507; prior 44,990 (ratio 1.12). Buyer key is populated on ~33% of reviews.
- Per-market weighted counts are the n_basis column of demand.csv (P1 = recent reviews, E2 = active products, W_top3_share = last24 reviews).
- Of 2,394 markets in markets.csv, rows exist for 2,258 (P1, P2, B1, G3), 2,193 (E2, W_top3_share, W_hhi, incumbent signals) and 1,830 (the two switch annotations). Missing ones have no non-seller reviews (or no switch reviews) in the windows; P1/P2 are also null where the prior base is below 10.

## Switching
- Non-seller switch reviews (switched = Yes): 34,653 recent, 33,188 prior. With a named previous product: 34,612 / 33,171 (99.9% / 99.9%).
- Match to a PRODUCT id via SWITCH_FROM_PRODUCT_ID: 31,902 / 34,653 = 92.1% recent, 30,332 / 33,188 = 91.4% prior. Names were not used for matching.
- Greenfield uses a whole-word regex over the normalized PREVIOUS_SOLUTION name with the definitions.md terms (plus spreadsheets, inhouse).
- A_switch_to_young_share: the note column gives the share of switch reviews whose vendor has no Harmonic match.

## Decisions
- (Supervisor) Vendor-solicited filter changed from '%seller%' to LOWER(source) LIKE 'invitation from a seller%' OR '%on behalf of seller%' in foundation/market_reviews.sql and 04_switching.sql: the old rule also dropped the ORGANIC source (written without invitation, text mentions a seller). Non-seller reviews rose from 142,940 to 353,377 (recent) and 66,084 to 239,181 (prior).
- (Supervisor) P1/P2 in 01_core.sql are null when the prior base is below 10; above that they are shrunk toward the G2-wide ratio g with a pseudo-count of 20: ((recent + 20*g) / (prior + 20)) / g. This removes the tiny-base blow-ups (max P1 was 311, now 8.6).
- Used SWITCH_FROM_PRODUCT_ID over name matching: 92% of switch reviews carry a numeric id, and names are duplicated across products.
- W_leader_direction_no denominator = recent incumbent reviews with a non-empty answer (Yes/No/I don't know), so the rate of asking the question does not count.
- Incumbent signals are null when weighted incumbent reviews < 5 in either window (CONST.MIN_N); note says so.
- Net switch-out credits a switch-out to the market of the named incumbent product, weighted 1/k by that product's leaves; same-vendor switches are not removed.
- Unmatched Harmonic vendors stay in the A_switch_to_young_share denominator (frozen definition), disclosed per row.
- HHI and top3 use vendor_id, not product, so a vendor's second SKU in a market is one competitor.

## Data problems
- Reviews and switch counts are now larger and more balanced across windows (ratio 1.48), so the earlier "prior window too thin" worry is resolved.
- Markets sharing the same products (for example Medical Spa and Spa and Salon Management) get identical values.
- Consumer-heavy 3D/animation markets still show high G3_solo_share (3D Painting 0.61, 3D Rendering 0.57, Animation 0.56); G3 should drop them.
- Buyer key (company name) is populated on only about 33% of reviews, so P2 rests on that subset.
- Some extremes are small-market artifacts (W_top3_share = 1.0 in several markets with 3 or fewer vendors).

## Extremes (5 lowest and 5 highest per signal, markets with n_basis >= 30)
- A_greenfield_switch_share (n_basis>=30; 597 markets)
  - low: Brand Intelligence 0.000 (n=81); Web Data Providers 0.000 (n=70); Unified APIs 0.000 (n=37); E-Signature APIs 0.000 (n=60); Customer Service Automation 0.000 (n=74)
  - high: Email Template Builder 0.353 (n=172); Transactional Email 0.277 (n=86); Cloud Email Security 0.263 (n=59); AI Marketing Agents 0.258 (n=76); Pop-Up Builder 0.224 (n=93)
- A_switch_to_young_share (n_basis>=30; 597 markets)
  - low: Business Automation Platforms (BAPs) 0.000 (n=36); SD-WAN 0.000 (n=33); Audio Conferencing 0.000 (n=48); File Migration 0.000 (n=32); Online Proofing 0.000 (n=33)
  - high: Web Data Providers 0.924 (n=70); Data Privacy Management 0.924 (n=79); AI Assistants for Financial Services 0.889 (n=45); AI Avatar Generators 0.878 (n=55); Google Workspace Communication Tools 0.862 (n=227)
- B1_mid_ent_share (n_basis>=30; 1294 markets)
  - low: Virtual Mailbox 0.000 (n=41); Cryptocurrency Mining 0.012 (n=42); Landscape Design 0.013 (n=58); 3D Painting 0.019 (n=656); Auto Shop Management 0.020 (n=101)
  - high: Cloud Migration Assessment Tools 0.873 (n=30); Value Stream Management 0.871 (n=52); SaaS Security Posture Management (SSPM) Solutions 0.863 (n=35); Cloud Infrastructure Entitlement Management (CIEM) 0.846 (n=38); Mobile Data Security 0.834 (n=89)
- E2_new_product_share (n_basis>=30; 843 markets)
  - low: Build Automation 0.000 (n=36); Endpoint Protection Platforms 0.024 (n=42); Healthcare HR 0.031 (n=32); Value Stream Management 0.033 (n=30); Employee Communications 0.037 (n=54)
  - high: AI Grading Tools 0.974 (n=39); Other GRC Tools 0.906 (n=32); Emerging AI Software 0.861 (n=287); Answer Engine Optimization (AEO) 0.822 (n=208); Conversational AI Survey Platforms 0.818 (n=33)
- G3_solo_share (n_basis>=30; 1294 markets)
  - low: Title Production 0.000 (n=43); Value Selling Tools 0.000 (n=85); Board Management 0.000 (n=154); Software Asset Management Tools 0.000 (n=43); Package Tracking 0.000 (n=41)
  - high: Cryptocurrency Mining 0.843 (n=42); 3D Painting 0.608 (n=656); 3D Rendering 0.571 (n=789); Animation 0.562 (n=746); Drawing 0.559 (n=47)
- P1_review_growth_rel (n_basis>=30; 1240 markets)
  - low: Other Analytics 0.209 (n=92); Child Care 0.211 (n=53); Value Stream Management 0.225 (n=52); Stock Photos 0.227 (n=479); Software Development Analytics Tools 0.228 (n=78)
  - high: 3D Modeling 8.642 (n=1012); Animation 4.841 (n=746); AI Coding Assistants 4.705 (n=821); Nonprofit CRM 4.631 (n=802); AI SDK 4.576 (n=635)
- P2_buyer_breadth_growth_rel (n_basis>=30; 1250 markets)
  - low: Other Analytics 0.241 (n=31); Financial Wellness 0.288 (n=33); WordPress Developers 0.308 (n=55); Freelancer Management Systems 0.328 (n=137); Urban Planning and Design 0.354 (n=31)
  - high: 3D Modeling 11.987 (n=1086); Animation 6.500 (n=1165); Insurance Agency Management Systems 5.045 (n=279); Emerging AI Software 4.948 (n=2176); 3D Rendering 4.902 (n=1061)
- W_hhi (n_basis>=30; 811 markets)
  - low: Digital Marketing 0.012 (n=331); Software Developer Services 0.017 (n=214); Other Analytics 0.021 (n=130); Lead Generation Services 0.022 (n=146); SEO Services 0.022 (n=235)
  - high: Plagiarism Checker 0.635 (n=38); Financial Wellness 0.585 (n=39); Nonprofit CRM 0.555 (n=61); WordPress Developers 0.554 (n=46); Cloud Consulting 0.544 (n=51)
- W_leader_direction_no (n_basis>=30; 988 markets)
  - low: Secure Access Service Edge (SASE) Platforms 0.000 (n=40); Studio Management 0.000 (n=77); Unified APIs 0.000 (n=47); Shipping Insurance 0.000 (n=52); Title Production 0.000 (n=43)
  - high: Corporate Tax 0.385 (n=78); Cross Border E-Commerce 0.335 (n=30); Freight Management 0.171 (n=52); Sales Tax and VAT Compliance 0.170 (n=95); Payment Card Issuance 0.125 (n=51)
- W_leader_net_switch_out (n_basis>=30; 1341 markets)
  - low: Dental Practice Management -0.641 (n=188); Medical Spa -0.617 (n=116); Spa and Salon Management -0.617 (n=116); Key Value Databases -0.601 (n=59); Patient Scheduling -0.580 (n=32)
  - high: Transactional Email 0.831 (n=119); Customer-to-Customer (C2C) Community Marketing 0.718 (n=50); Spreadsheets 0.593 (n=729); Google Workspace Office Tools 0.518 (n=128); Other IT Infrastructure 0.487 (n=57)
- W_leader_rating_decay (n_basis>=30; 1282 markets)
  - low: Payroll Services -1.846 (n=80); Mobile Attribution -1.161 (n=40); Healthcare Risk Management -0.963 (n=31); Load Board -0.888 (n=31); Employee Vacation & PTO Tracking -0.844 (n=205)
  - high: Data Modeling 0.844 (n=60); Child Care 0.675 (n=245); Desktop Database 0.639 (n=42); Supply Chain Business Networks 0.623 (n=35); Prompt Management Tools 0.603 (n=113)
- W_top3_share (n_basis>=30; 1508 markets)
  - low: Digital Marketing 0.111 (n=688); Other Analytics 0.151 (n=465); Software Developer Services 0.152 (n=455); Subscription Management 0.161 (n=231); Lead Generation Services 0.162 (n=612)
  - high: Certinia Consulting 1.000 (n=114); Outplacement 1.000 (n=82); Hard Drive Partitioning 1.000 (n=222); MPM and MbM Technology for Process Manufacturing 1.000 (n=30); Payroll Software for Mac 1.000 (n=205)