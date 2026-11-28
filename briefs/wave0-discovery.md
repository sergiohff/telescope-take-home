# Wave 0: discovery (3 agents in parallel, 0:00-0:15, model sonnet)

Launch three agents with this brief, with SOURCE set to one of:
- `g2`: ARCHIVE_G2.STANDARD (PRODUCT, VENDOR, CATEGORY, CATEGORY_PRODUCT, REVIEW_V5)
- `companies`: TELESCOPE_PROD.MARTS (COMPANY_DATA, COMPANY_FUNDING, COMPANY_IDENTIFIERS)
- `crunchbase`: CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC (ORGANIZATIONS, ACQUISITIONS, IPOS,
  FUNDING_ROUNDS, PEOPLE, JOBS), plus ARCHIVE_REVELIO.TELESCOPE.*_202609 column lists only

---

MODE: AUDIT (read-only). Role: discovery for SOURCE=<source>. Stop at 0:15 on the clock.
Prepend briefs/_common.md.

Goal: confirm the real table and column names for your source against pipeline/config.py,
so the supervisor can patch that one file.

Allowed queries only:
- `<DB>.INFORMATION_SCHEMA.COLUMNS` filtered by TABLE_SCHEMA and TABLE_NAME
- `SELECT <named columns> FROM <table> LIMIT 5`
- For tables that are NOT large: `COUNT(*)`, `MIN/MAX` of date columns, and the null share
  of the columns config.py uses

Never COUNT(*) or MIN/MAX on COMPANY_DATA or any Revelio table; use INFORMATION_SCHEMA row
counts if available.

Check specifically:
- g2:
  - Is REVIEW_FOR_CATEGORIES present, and what share is non-empty?
  - What does CATEGORY.PARENTRY look like (path string, array, id list)? Is there a parent id column?
  - The MAX of the review date.
  - The distinct values of REVIEW_SOURCE, USER_COMPANY_SEGMENT, USER_COMPANY_SIZE and GOING_IN_RIGHT_DIRECTION.
  - How a product links to its vendor.
- companies:
  - Are tags, customer type, technology type and highlights flat columns or VARIANT/ARRAY? Show an example value of each.
  - Which columns hold the 365d headcount, engineering headcount and web traffic % change? Fraction (0.25) or percent (25)?
  - The founded date column and its type.
  - IDENTIFIER_TYPE values, and the VALUE format for domains.
  - EXIT_TYPE values.
- crunchbase:
  - Are columns flat (`"price_usd"`) or nested (`"price"`)? How are dates stored (variant `{precision,value}`)?
  - The `investment_type` values.
  - For Revelio: the CHURN_* and growth column names, and the COMPANY_REF columns.

Write only: `output/discovery/<source>.md`, containing:
1. A table of config key → confirmed SQL expression → example value
2. Mismatches with config.py
3. Answers to the checks above

Return per _common.md, with `proposed_changes` written as exact config.py edits
(key: old → new).
