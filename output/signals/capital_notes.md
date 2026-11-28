# Capital pillar notes

## SQL files
- sql/signals/capital/exits.sql: X1, X2, X3 (parent level, repeated on every leaf of the parent)
- sql/signals/capital/early_rounds.sql: E3
- sql/signals/capital/leaders.sql: L2 (only markets passing G1/G2 using config GATE_MIN_PRODUCTS / GATE_MIN_REVIEWS_LAST24)

## Decisions
- Parent = G2 direct parent_id; a leaf with parent_id 0 is its own parent. Parent vendors = distinct matched Harmonic URNs across the parent's leaves (194,714 vendor-parent pairs over 188 parents).
- Exited = COMPANY_FUNDING exit_type acquired/ipo with exited_at in exit_window OR a Crunchbase acquisition/IPO of the same cb_uuid in the window (union, for recall). Mart flags 16535 exits, Crunchbase 14759, union 16590: mart-only 1831, Crunchbase-only 55.
- X3 counts distinct acquirer uuids from Crunchbase acquisitions only (the mart has no acquirer id); n_basis = Crunchbase acquisitions of parent vendors (13,266 total). Mart-only exits do not enter X3.
- X2 funding = COMPANY_FUNDING total raised, falling back to the sum of Crunchbase funding_rounds when empty; needs price_usd and >= 5M raised. Disclosed prices: 2,676 acquisitions have a price, 1,814 also pass the 5M funding filter. Parents with >= 3 disclosed: 133 of 188.
- min_n = 5 applied to X1 (parent vendors) and X3 (acquisitions); X2 uses its own >= 3 rule.
- E3 counts distinct rounds (org, type, date) of pre_seed/seed/angel/series_a/series_b in last24 for vendors of active products, divided by active products; not split 1/k across leaves. Null when active products < 5.
- L2: young vendor needs founded year >= 2017 and headcount 10-1000; leader = current job title matching founder/chief/C?O/president; hit = past non-advisor job at another vendor of the same market. Nulls when < 5 young vendors.

## EXIT_TYPE values seen (COMPANY_FUNDING, all rows)
- '' (empty string, no exit) 2,778,023; acquired 241,874; ipo 45,895. EXITED_AT has junk old dates (min 1792); the exit window bounds it.

## Exit counts per parent (exit_window)

| parent | vendors | exits (union) | mart | crunchbase | CB acquisitions | distinct acquirers | disclosed prices (>=5M raised) |
|---|---|---|---|---|---|---|---|
| Artificial Intelligence | 16993 | 635 | 630 | 551 | 438 | 379 | 69 |
| Marketing | 8680 | 635 | 633 | 569 | 524 | 454 | 55 |
| Collaboration & Productivity | 7041 | 459 | 458 | 409 | 365 | 323 | 39 |
| HR | 5739 | 507 | 506 | 453 | 427 | 344 | 47 |
| Generative AI | 5455 | 167 | 167 | 148 | 121 | 114 | 22 |
| E-Commerce | 4954 | 431 | 429 | 377 | 346 | 300 | 38 |
| Content Management | 4855 | 374 | 373 | 337 | 311 | 262 | 43 |
| Accounting & Finance | 4673 | 447 | 445 | 403 | 376 | 302 | 55 |
| Sales Tools | 4411 | 257 | 257 | 223 | 189 | 169 | 17 |
| AI Agents | 4373 | 126 | 125 | 116 | 90 | 84 | 20 |
| Customer Service | 3836 | 302 | 300 | 267 | 244 | 224 | 25 |
| Vertical Industry | 3660 | 305 | 305 | 266 | 253 | 217 | 23 |
| Education | 3384 | 271 | 271 | 251 | 232 | 201 | 19 |
| IT Management | 2991 | 335 | 332 | 299 | 264 | 217 | 45 |
| Project, Portfolio & Program Management | 2767 | 116 | 115 | 100 | 88 | 83 | 8 |
| Marketplace Apps | 2705 | 415 | 414 | 383 | 344 | 284 | 47 |
| Health Care | 2665 | 312 | 312 | 266 | 241 | 212 | 32 |
| IT Infrastructure | 2424 | 286 | 286 | 252 | 220 | 194 | 33 |
| Governance, Risk & Compliance | 2404 | 234 | 232 | 204 | 185 | 158 | 20 |
| Real Estate | 2321 | 192 | 192 | 175 | 164 | 133 | 14 |
| Development | 2261 | 210 | 210 | 185 | 159 | 139 | 29 |
| ERP | 1966 | 125 | 124 | 110 | 106 | 93 | 14 |
| Talent Management | 1934 | 182 | 182 | 160 | 152 | 137 | 16 |
| Supply Chain & Logistics | 1928 | 235 | 235 | 207 | 195 | 172 | 23 |
| Process Automation | 1875 | 125 | 124 | 114 | 103 | 95 | 13 |
| Construction Management | 1786 | 130 | 130 | 116 | 109 | 87 | 8 |
| Recruiting | 1770 | 145 | 145 | 130 | 125 | 106 | 8 |
| Digital Advertising Tech | 1767 | 238 | 238 | 212 | 185 | 167 | 36 |
| Analytics Tools & Software | 1668 | 174 | 174 | 151 | 134 | 121 | 19 |
| Event Management | 1659 | 96 | 96 | 84 | 77 | 75 | 6 |
| Health Care Operations | 1651 | 278 | 277 | 246 | 229 | 198 | 25 |
| Training eLearning | 1638 | 169 | 169 | 153 | 142 | 130 | 14 |
| Social Media Marketing | 1553 | 103 | 103 | 92 | 88 | 81 | 8 |
| Sales Acceleration | 1543 | 103 | 102 | 92 | 80 | 75 | 18 |
| Asset Management | 1501 | 137 | 137 | 122 | 109 | 100 | 13 |
| Distribution | 1434 | 129 | 129 | 108 | 98 | 83 | 6 |
| Legal | 1414 | 134 | 133 | 119 | 108 | 93 | 7 |
| Environmental, Quality and Safety Management | 1293 | 106 | 105 | 87 | 83 | 73 | 13 |
| Lead Generation | 1252 | 66 | 66 | 61 | 54 | 54 | 6 |
| Office Management Software | 1243 | 109 | 109 | 97 | 87 | 78 | 14 |
| Synthetic Media | 1241 | 39 | 39 | 33 | 29 | 28 | 4 |
| Inventory Management | 1232 | 111 | 111 | 92 | 83 | 74 | 6 |
| Restaurant | 1196 | 87 | 87 | 77 | 72 | 64 | 10 |
| Payment | 1162 | 190 | 188 | 168 | 140 | 130 | 23 |
| Talent Acquisition Suites | 1075 | 109 | 109 | 96 | 87 | 78 | 8 |
| Procurement | 1056 | 122 | 120 | 105 | 99 | 87 | 16 |
| Identity Management | 1034 | 126 | 125 | 119 | 106 | 96 | 18 |
| Retail | 1030 | 128 | 128 | 110 | 104 | 94 | 15 |
| CAD & PLM | 1025 | 114 | 113 | 105 | 94 | 86 | 18 |
| Data Privacy | 1017 | 112 | 111 | 105 | 91 | 85 | 15 |
| Manufacturing | 1008 | 121 | 120 | 109 | 101 | 95 | 16 |
| Call & Contact Center | 972 | 86 | 86 | 71 | 64 | 60 | 10 |
| Deep Learning | 950 | 62 | 61 | 60 | 46 | 45 | 6 |
| Video | 950 | 83 | 83 | 74 | 62 | 57 | 10 |
| Web Hosting | 921 | 68 | 68 | 60 | 57 | 54 | 6 |
| Automotive | 887 | 98 | 97 | 93 | 85 | 76 | 7 |
| Conversational Intelligence | 882 | 74 | 73 | 66 | 60 | 59 | 7 |
| Business Intelligence | 868 | 90 | 90 | 81 | 75 | 73 | 7 |
| Patient Experience | 865 | 127 | 127 | 113 | 105 | 96 | 12 |
| Monitoring | 858 | 103 | 103 | 92 | 81 | 69 | 16 |
| Hotel | 854 | 95 | 94 | 86 | 81 | 62 | 3 |
| POS | 837 | 62 | 61 | 53 | 45 | 43 | 4 |
| System Security | 831 | 135 | 134 | 124 | 107 | 97 | 24 |
| Content Marketing | 804 | 77 | 77 | 71 | 64 | 62 | 9 |
| Ambulatory | 790 | 79 | 79 | 75 | 71 | 61 | 1 |
| Cloud Data Integration | 786 | 109 | 109 | 94 | 83 | 78 | 13 |
| Quote Management | 761 | 79 | 79 | 69 | 64 | 62 | 8 |
| DevOps | 759 | 64 | 64 | 59 | 52 | 48 | 9 |
| Cryptocurrency | 756 | 59 | 59 | 50 | 44 | 39 | 13 |
| Design | 751 | 60 | 60 | 54 | 47 | 43 | 6 |
| DevSecOps																											 | 747 | 124 | 124 | 114 | 103 | 82 | 24 |
| Supply Chain Management | 730 | 103 | 103 | 96 | 91 | 81 | 15 |
| Hosting | 725 | 64 | 64 | 55 | 50 | 47 | 6 |
| Insurance | 716 | 83 | 82 | 71 | 66 | 58 | 6 |
| Property Management  | 706 | 31 | 31 | 27 | 26 | 24 | 3 |
| Web Security | 697 | 96 | 95 | 87 | 77 | 74 | 19 |
| Nonprofit | 694 | 61 | 61 | 51 | 49 | 47 | 2 |
| Agentic AI | 686 | 17 | 17 | 15 | 10 | 9 | 0 |
| Fitness | 665 | 31 | 31 | 28 | 26 | 20 | 2 |
| Cloud Security | 651 | 130 | 130 | 115 | 102 | 87 | 28 |
| Vulnerability Management | 650 | 93 | 93 | 83 | 76 | 66 | 22 |
| Conversion Rate Optimization Tools | 640 | 59 | 59 | 49 | 41 | 39 | 9 |
| Travel & Expense | 628 | 94 | 93 | 82 | 74 | 69 | 10 |
| CAD | 627 | 58 | 58 | 52 | 45 | 42 | 4 |
| Rapid Application Development (RAD) | 611 | 42 | 42 | 37 | 32 | 31 | 4 |
| Utilities | 567 | 99 | 98 | 84 | 79 | 73 | 6 |
| IoT Management | 565 | 69 | 69 | 64 | 55 | 54 | 16 |
| Backup | 561 | 68 | 68 | 60 | 50 | 47 | 7 |
| Confidentiality | 557 | 44 | 44 | 39 | 35 | 35 | 6 |
| Photography | 544 | 25 | 25 | 21 | 20 | 20 | 4 |
| Network Security | 539 | 98 | 98 | 93 | 80 | 71 | 23 |
| Demand Generation | 533 | 44 | 43 | 36 | 31 | 30 | 6 |
| Data Integration Tools | 527 | 58 | 57 | 53 | 49 | 49 | 7 |
| Natural Language Processing (NLP) | 519 | 27 | 27 | 25 | 23 | 23 | 4 |
| Agriculture | 515 | 48 | 48 | 37 | 34 | 31 | 6 |
| Knowledge Management | 514 | 39 | 38 | 35 | 32 | 31 | 6 |
| Sports | 498 | 48 | 48 | 41 | 40 | 37 | 4 |
| Team Collaboration | 490 | 47 | 47 | 42 | 38 | 37 | 3 |
| Database Software | 486 | 45 | 45 | 43 | 37 | 35 | 9 |
| Mobile Development | 474 | 47 | 47 | 42 | 38 | 37 | 5 |
| Account-Based Data | 458 | 47 | 47 | 40 | 37 | 37 | 4 |
| Blockchain | 440 | 36 | 36 | 31 | 25 | 24 | 5 |
| Education ERP | 435 | 26 | 26 | 22 | 22 | 20 | 3 |
| Travel Arrangement | 434 | 23 | 23 | 22 | 22 | 21 | 1 |
| Association Management | 429 | 20 | 20 | 17 | 17 | 16 | 0 |
| Tax Software | 421 | 38 | 38 | 35 | 32 | 30 | 5 |
| Public Sector | 415 | 51 | 50 | 47 | 43 | 37 | 4 |
| Data Security | 410 | 71 | 71 | 66 | 55 | 51 | 17 |
| Laboratory | 396 | 35 | 35 | 30 | 27 | 26 | 3 |
| Application Development | 396 | 21 | 21 | 18 | 17 | 17 | 3 |
| Life Sciences | 391 | 57 | 57 | 50 | 43 | 40 | 10 |
| Pre-Employment Screening | 379 | 39 | 39 | 36 | 35 | 34 | 2 |
| Oil and Gas | 378 | 57 | 57 | 47 | 42 | 37 | 3 |
| Food | 377 | 49 | 49 | 43 | 41 | 38 | 5 |
| Reservation | 367 | 40 | 40 | 33 | 28 | 25 | 4 |
| Construction | 366 | 28 | 28 | 27 | 24 | 22 | 2 |
| Student Information Systems (SIS) | 364 | 32 | 32 | 26 | 26 | 25 | 2 |
| Transportation | 364 | 29 | 29 | 26 | 21 | 21 | 1 |
| Software Design | 360 | 10 | 10 | 8 | 7 | 7 | 1 |
| CI/CD Tools | 353 | 57 | 57 | 53 | 48 | 44 | 15 |
| Public Relations (PR) | 350 | 34 | 34 | 31 | 27 | 26 | 5 |
| Local Marketing | 339 | 22 | 22 | 20 | 18 | 17 | 2 |
| Risk Assessment | 329 | 33 | 33 | 28 | 27 | 26 | 5 |
| 3D Design | 308 | 22 | 22 | 20 | 16 | 16 | 5 |
| Endpoint Protection | 305 | 54 | 54 | 47 | 39 | 33 | 8 |
| Internal Communications | 299 | 31 | 31 | 28 | 27 | 27 | 4 |
| On-Demand Delivery | 293 | 45 | 44 | 44 | 39 | 37 | 10 |
| Graphic Design | 291 | 15 | 15 | 13 | 13 | 13 | 1 |
| Dental | 291 | 11 | 11 | 10 | 10 | 9 | 0 |
| Medical Imaging | 267 | 43 | 43 | 37 | 26 | 23 | 5 |
| Church | 262 | 8 | 8 | 8 | 8 | 8 | 0 |
| Aviation | 260 | 26 | 26 | 23 | 20 | 17 | 2 |
| Email Security | 253 | 42 | 42 | 38 | 34 | 29 | 9 |
| Clinical Research | 245 | 40 | 40 | 35 | 32 | 30 | 2 |
| Public Safety | 241 | 36 | 35 | 35 | 35 | 32 | 4 |
| Account-Based Execution | 240 | 22 | 22 | 21 | 20 | 20 | 7 |
| Containerization | 235 | 48 | 48 | 43 | 37 | 32 | 13 |
| Specialty Practice Management | 222 | 10 | 10 | 10 | 8 | 8 | 2 |
| Brand Advocacy | 215 | 25 | 25 | 24 | 22 | 22 | 2 |
| Law Enforcement | 212 | 29 | 29 | 27 | 22 | 22 | 3 |
| Pharmacy | 211 | 27 | 27 | 23 | 21 | 21 | 1 |
| Commerce | 210 | 31 | 31 | 23 | 20 | 19 | 4 |
| Big Data | 209 | 37 | 37 | 32 | 29 | 29 | 10 |
| Data Recovery | 202 | 50 | 50 | 47 | 39 | 37 | 7 |
| Virtual Reality | 196 | 19 | 19 | 16 | 11 | 11 | 1 |
| Apparel | 196 | 10 | 10 | 10 | 9 | 8 | 0 |
| Partnerships Management | 193 | 22 | 22 | 20 | 19 | 19 | 3 |
| Localization | 190 | 10 | 10 | 9 | 9 | 9 | 1 |
| Augmented Reality | 186 | 25 | 25 | 22 | 16 | 16 | 0 |
| Game Development | 182 | 24 | 24 | 19 | 17 | 16 | 3 |
| Marine | 174 | 15 | 15 | 15 | 13 | 11 | 0 |
| Veterinary | 171 | 9 | 9 | 7 | 7 | 7 | 2 |
| Web Accessibility | 159 | 14 | 14 | 14 | 13 | 12 | 4 |
| Web Frameworks | 159 | 9 | 9 | 8 | 8 | 8 | 0 |
| Consumer Goods Software | 157 | 26 | 26 | 22 | 21 | 20 | 3 |
| Pet Care | 157 | 5 | 5 | 5 | 5 | 4 | 0 |
| Storage Management | 141 | 32 | 32 | 31 | 23 | 21 | 2 |
| User Threat Prevention | 137 | 31 | 31 | 30 | 26 | 22 | 8 |
| Account-Based Marketing | 133 | 15 | 15 | 14 | 14 | 14 | 2 |
| Stock Media | 131 | 18 | 18 | 17 | 16 | 15 | 1 |
| Source Code Management | 129 | 15 | 15 | 14 | 12 | 12 | 0 |
| Zero Trust Architecture | 128 | 25 | 25 | 23 | 17 | 16 | 8 |
| Editor | 122 | 4 | 4 | 4 | 3 | 3 | 0 |
| Museum | 120 | 7 | 7 | 7 | 7 | 7 | 0 |
| NoSQL Databases | 120 | 12 | 12 | 11 | 9 | 9 | 2 |
| PreSales | 117 | 4 | 4 | 4 | 4 | 4 | 0 |
| Integrated Development Environments (IDE) | 117 | 11 | 11 | 11 | 10 | 10 | 3 |
| Performing Arts | 114 | 5 | 5 | 5 | 5 | 5 | 0 |
| Mobile Analytics | 111 | 20 | 20 | 18 | 14 | 13 | 3 |
| Political | 106 | 6 | 6 | 6 | 5 | 5 | 0 |
| Security | 98 | 17 | 17 | 15 | 12 | 12 | 4 |
| B2B Marketplaces | 92 | 15 | 15 | 14 | 9 | 9 | 2 |
| Architecture | 91 | 6 | 6 | 6 | 5 | 5 | 0 |
| Winery | 91 | 7 | 7 | 6 | 6 | 6 | 0 |
| Cannabis Industry | 77 | 9 | 9 | 9 | 8 | 8 | 0 |
| AR Development | 72 | 15 | 15 | 15 | 13 | 13 | 0 |
| Application Security | 66 | 10 | 9 | 9 | 8 | 8 | 2 |
| IT Hardware | 60 | 16 | 16 | 12 | 11 | 11 | 2 |
| VR Development | 49 | 6 | 6 | 5 | 4 | 4 | 0 |
| Web Accelerator | 45 | 4 | 4 | 4 | 4 | 4 | 0 |
| 221 | 41 | 1 | 1 | 1 | 1 | 1 | 1 |
| IT Software | 39 | 4 | 4 | 3 | 3 | 3 | 1 |
| Zero Trust | 38 | 8 | 8 | 8 | 5 | 5 | 2 |
| Website Accessibility | 35 | 3 | 3 | 3 | 3 | 3 | 0 |
| Wine, Beer and Spirits | 27 | 5 | 5 | 5 | 5 | 5 | 0 |
| 1015484 | 17 | 0 | 0 | 0 | 0 | 0 | 0 |
| 1014981 | 13 | 3 | 3 | 2 | 2 | 2 | 0 |
| Hospitality | 8 | 0 | 0 | 0 | 0 | 0 | 0 |

## Cross-checks and data problems
- COMPANY_DATA status over parent vendors (distinct URNs): acquired 10,889 (6,529 also mart-flagged in window), public 1,234 (531 flagged), closed 1,666, active 128,866 (2,027 flagged as exited while status is active). Status has no date, so the 5,063 acquired/public-but-unflagged are partly pre-2016 exits; it is shown here, not used in the signal.
- Mart-only exits (1,831) vs Crunchbase-only (55): the mart is the broader source; Crunchbase confirms ~89% of mart flags (Crunchbase 14,759 vs mart 16,535).
- Acquisitions missed because the domain redirects to the acquirer: such a vendor matches the acquirer's Harmonic company and shows as not exited. Estimate from an exact vendor-name join to Crunchbase organizations: 717 of 5,881 vendors with no Harmonic match are acquired in the window (upper bound; namesakes inflate it). Against ~16,600 detected exits that is at most ~4%, realistically 1-3% (about 200-700 acquisitions). Not corrected.
- Acquisition price null on 84% of Crunchbase acquisitions; X2 is null where fewer than 3 disclosed (see table).
- E3 is biased down in low-coverage markets (unmatched vendors contribute no rounds). Funding rounds dated after the snapshot are excluded by the last24 window.
- L2 is null for most gated markets with < 5 young vendors; see capital.csv notes.

## Proposed changes
- Exit parents are broad (up to 17k vendors), so X1 differs little across top parents (4-8%); consider a deeper ancestor or leaf-level X1 if the exit pillar does not discriminate.
- X3 is a raw count that scales with parent size; consider dividing by exits (acquirer diversity) if it just tracks vendor count.
