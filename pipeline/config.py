"""Single source of truth for warehouse names, definitions and scoring knobs.

Column names are hypotheses from public vendor docs (prep/schema-reference.md) until
on-clock discovery confirms them. SQL files reference these through placeholders, so
discovery patches this file only:

    {{G2_REVIEW}}                 -> fully qualified table name
    {{G2_REVIEW.SUBMITTED_DATE}}  -> SQL expression for that column

Column values are raw SQL expressions, which lets a mapping unwrap a VARIANT
(e.g. Crunchbase `{precision, value}` dates) in one place.
"""

from datetime import date

# Warehouse tables ---------------------------------------------------------------------

TABLES: dict[str, str] = {
    # Telescope marts (Harmonic-sourced companies)
    "COMPANY_DATA": "TELESCOPE_PROD.MARTS.COMPANY_DATA",
    "COMPANY_FUNDING": "TELESCOPE_PROD.MARTS.COMPANY_FUNDING",
    "COMPANY_IDENTIFIERS": "TELESCOPE_PROD.MARTS.COMPANY_IDENTIFIERS",
    # G2 October 2026 snapshot
    "G2_PRODUCT": "ARCHIVE_G2.STANDARD.PRODUCT",
    "G2_VENDOR": "ARCHIVE_G2.STANDARD.VENDOR",
    "G2_CATEGORY": "ARCHIVE_G2.STANDARD.CATEGORY",
    "G2_CATEGORY_PRODUCT": "ARCHIVE_G2.STANDARD.CATEGORY_PRODUCT",
    "G2_REVIEW": "ARCHIVE_G2.STANDARD.REVIEW_V5",
    # Crunchbase (lowercase columns must be double-quoted)
    "CB_ORGANIZATIONS": "CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC.ORGANIZATIONS",
    "CB_ACQUISITIONS": "CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC.ACQUISITIONS",
    "CB_IPOS": "CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC.IPOS",
    "CB_FUNDING_ROUNDS": "CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC.FUNDING_ROUNDS",
    "CB_PEOPLE": "CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC.PEOPLE",
    "CB_JOBS": "CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC.JOBS",
    # Revelio September 2026 snapshot (always filter by RCID)
    "RV_COMPANY_REF": "ARCHIVE_REVELIO.TELESCOPE.COMPANY_REF_202609",
    "RV_GROWTH": "ARCHIVE_REVELIO.TELESCOPE.GROWTH_METRICS_202609",
    "RV_POSITION": "ARCHIVE_REVELIO.TELESCOPE.INDIVIDUAL_POSITION_202609",
}

# Columns (SQL expressions) ------------------------------------------------------------

COLUMNS: dict[str, dict[str, str]] = {
    # G2 confirmed by discovery-g2 (output/discovery/g2.md). Text fields use '' for missing,
    # not NULL; roots have PARENT_ID = 0. SWITCH_FROM_PRODUCT_ID is TEXT (TRY_TO_NUMBER it).
    "G2_CATEGORY": {
        "ID": "CATEGORY_ID",
        "NAME": "NAME",
        "PARENT_ID": "PARENT_ID",
        "PARENTRY": "PARENTRY",
        "DEPTH": "PARENTRY_DEPTH",
    },
    "G2_CATEGORY_PRODUCT": {
        "CATEGORY_ID": "CATEGORY_ID",
        "PRODUCT_ID": "PRODUCT_ID",
    },
    "G2_PRODUCT": {
        "ID": "ID",
        "NAME": "NAME",
        "DOMAIN": "DOMAIN",
        "VENDOR_ID": "VENDOR_ID",
    },
    "G2_VENDOR": {
        "ID": "ID",
        "NAME": "NAME",
        "COMPANY_WEBSITE": "COMPANY_WEBSITE",
    },
    "G2_REVIEW": {
        "ID": "SURVEY_RESPONSE_ID",
        "PRODUCT_ID": "PRODUCT_ID",
        "SUBMITTED_DATE": "SUBMITTED_AT",
        "STAR_RATING": "STAR_RATING",
        "NPS": "NPS",
        "RIGHT_DIRECTION": "IS_THIS_PRODUCT_HEADED_IN_THE_RIGHT_DIRECTION",
        "SWITCHED": "DID_YOU_SWITCH_FROM_ANOTHER_SOFTWARE",
        "PREVIOUS_SOLUTION": "WHICH_SOFTWARE_DID_YOU_SWITCH_FROM",
        "SWITCH_FROM_PRODUCT_ID": "SWITCH_FROM_PRODUCT_ID",
        "SWITCH_REASON": "WHY_DID_YOU_SWITCH",
        "SEGMENT": "COMPANY_SEGMENT",
        "COMPANY_SIZE": "COMPANY_SIZE",
        "BUYER_COMPANY": "COMPANY",  # 33% populated; there is no buyer-domain column
        "SOURCE": "REVIEW_SOURCE",  # long descriptive text, e.g. 'Invitation from seller'
        "ORGANIC": "ORGANIC",
        "FOR_CATEGORIES": "CATEGORIES",  # comma-joined names; attribution uses CATEGORY_PRODUCT
    },
    "COMPANY_IDENTIFIERS": {
        "URN": "HARMONIC_URN",
        "TYPE": "IDENTIFIER_TYPE",
        "VALUE": "IDENTIFIER_VALUE",
        "RANK": "VALUE_RANK",
    },
    # Confirmed by discovery-companies (output/discovery/companies.md). Growth columns are
    # fractions (0.125 = +12.5%). There is no highlights or leadership-history column, so
    # L1 cannot come from this table.
    "COMPANY_DATA": {
        "URN": "HARMONIC_URN",
        "FOUNDED_DATE": "FOUNDED_DATE",
        "FOUNDED_YEAR": "FOUNDED_YEAR",
        "HEADCOUNT": "HEADCOUNT",
        "HEADCOUNT_GROWTH_365D": "HEADCOUNT_GROWTH_365D",
        "ENG_GROWTH_365D": "HEADCOUNT_DEPT_GROWTH_365D_ENGINEERING",
        "TRAFFIC_GROWTH_365D": "WEB_TRAFFIC_GROWTH_365D",
        "CUSTOMER_TYPE": "CUSTOMER_TYPE",
        "CUSTOMER_TYPES": "CUSTOMER_TYPES",  # ARRAY
        "TECHNOLOGY_TYPES": "TECHNOLOGY_TYPES",  # ARRAY
        "IS_SOFTWARE": "IS_SOFTWARE",
        "STAGE": "FUNDING_STAGE",
        "STATUS": "COMPANY_STATUS",
        "LAST_ROUND_AT": "LAST_ROUND_AT",
    },
    "COMPANY_FUNDING": {
        "URN": "HARMONIC_URN",
        "CB_UUID": "CB_UUID",
        "TOTAL_FUNDING_USD": "TOTAL_RAISED_USD",
        "EXIT_TYPE": "EXIT_TYPE",
        "EXITED_AT": "EXITED_AT",
    },
    # Crunchbase confirmed by discovery-crunchbase (output/discovery/crunchbase.md): ids and
    # money are nested variants; acquisition price is null on 84% of rows.
    "CB_ACQUISITIONS": {
        "ACQUIREE_UUID": '"acquiree_identifier":uuid::string',
        "ACQUIRER_UUID": '"acquirer_identifier":uuid::string',
        "ANNOUNCED_ON": '"announced_on":value::date',
        "PRICE_USD": '"price":value_usd::number',
    },
    "CB_IPOS": {
        "ORG_UUID": '"organization_identifier":uuid::string',
        "WENT_PUBLIC_ON": '"went_public_on"::date',
    },
    "CB_FUNDING_ROUNDS": {
        "ORG_UUID": '"funded_organization_identifier":uuid::string',
        "ANNOUNCED_ON": '"announced_on"::date',
        "INVESTMENT_TYPE": '"investment_type"',
        "RAISED_USD": '"money_raised":value_usd::number',
    },
    "CB_JOBS": {
        "PERSON_UUID": '"person_identifier":uuid::string',
        "ORG_UUID": '"organization_identifier":uuid::string',
        "TITLE": '"title"',
        "IS_CURRENT": '"is_current"',
        "STARTED_ON": '"started_on":value::date',
        "ENDED_ON": '"ended_on":value::date',
    },
    "RV_COMPANY_REF": {
        "RCID": "RCID",
        "URL": "URL",
        "LINKEDIN_URL": "LINKEDIN_URL",
        "SAAS": "SAAS_COMPANY",
        "IS_DOMAIN_PRIMARY": "IS_DOMAIN_PRIMARY",
        "EMPLOYEE_COUNT": '"COUNT"',  # modeled headcount; quoted because COUNT is a function name
    },
    # Revelio confirmed from ARCHIVE_REVELIO.INFORMATION_SCHEMA (output/discovery/revelio_columns.csv).
    # A snapshot, not a monthly series: windows are columns (CHURN_1M..5Y), rows split by CATEGORY_TYPE.
    "RV_GROWTH": {
        "RCID": "RCID",
        "CATEGORY_TYPE": "CATEGORY_TYPE",
        "CATEGORY": "CATEGORY",
        "CHURN": "CHURN_1Y",
        "GROWTH": "GROWTH_1Y",
    },
}

# Guard: tables that must never be scanned ------------------------------------------

LARGE_TABLES: frozenset[str] = frozenset(
    {
        "TELESCOPE_PROD.MARTS.COMPANY_DATA",
        "ARCHIVE_G2.STANDARD.TRAFFIC",
        "ARCHIVE_G2.STANDARD.TRAFFIC_V2",
        "ARCHIVE_G2.STANDARD.BUYERINTENT",
        "ARCHIVE_G2.STANDARD.BUYERINTENT_V5",
        "ARCHIVE_G2.CUSTOM.FEATURE_QUESTIONS",
    }
)
LARGE_SCHEMA_PREFIXES: tuple[str, ...] = ("ARCHIVE_REVELIO.",)
MAX_RESULT_ROWS = 20_000
MAX_SAMPLE_LIMIT = 1_000

# Definitions (mirror contracts/definitions.md) ----------------------------------------

RECENT = (date(2025, 10, 1), date(2026, 9, 30))
PRIOR = (date(2024, 10, 1), date(2025, 9, 30))
LAST24 = (PRIOR[0], RECENT[1])
EXIT_WINDOW = (date(2016, 10, 1), date(2026, 9, 30))

YOUNG_FOUNDED_FROM_YEAR = 2017
YOUNG_HEADCOUNT_MIN = 10
YOUNG_HEADCOUNT_MAX = 1_000
MIN_N = 5
# Funded-scale-up cap on "young vendor" (phase-2 sensitivity): when on, a vendor at Series C or
# later (or PE / post-IPO) or with >= YOUNG_MAX_FUNDING_USD raised is not young.
YOUNG_FUNDED_CAP_ON = 1
YOUNG_MAX_FUNDING_USD = 100_000_000
# Growth ratios (P1/P2): below this prior-window base a market is "too new to rank"; above
# it the ratio is shrunk toward the G2-wide ratio with this pseudo-count.
GROWTH_MIN_PRIOR = 10
GROWTH_PSEUDO_COUNT = 20
# Report flag: G2 incentive campaigns (gift cards, in-app, G2 Gives) rose by at least this many
# points of a market's review mix between windows (sql/checks/campaign_exposure.sql).
CAMPAIGN_SHIFT_FLAG = 0.25
EXIT_MULTIPLE_MIN_FUNDING_USD = 5_000_000
EXIT_MULTIPLE_MIN_DISCLOSED = 3

GREENFIELD_TERMS: tuple[str, ...] = (
    "spreadsheet", "excel", "google sheets", "in-house", "in house", "homegrown",
    "home grown", "manual", "paper", "none", "nothing", "email",
)

# Gates (TUNE values are set once by the supervisor after profiling) -------------------

GATE_MIN_PRODUCTS = 10
# Contract rule: keep the top ~60% of non-excluded markets by volume, never below 100. On the real
# data 150 kept only 42% (817 of 1,946), so the rule lands on its floor (developer decision, 1:59).
GATE_MIN_REVIEWS_LAST24 = 100
GATE_MAX_SOLO_SHARE = 0.20
GATE_MIN_B2B_VENDOR_SHARE = 0.60
GATE_MIN_SOFTWARE_VENDOR_SHARE = 0.60
GATE_MIN_COVERAGE_FOR_VENDOR_GATES = 0.50
GATE_MIN_PULL = 0.9
WATCHLIST_MIN_PULL = 1.5
WATCHLIST_MIN_PRODUCTS = 5

# Scoring -----------------------------------------------------------------------------

WEIGHTS: dict[str, float] = {
    "whitespace": 0.25,
    "pull": 0.20,
    "emerging": 0.20,
    "exit": 0.15,
    "talent": 0.10,
    "buyer": 0.05,
    # Phase-2 review (output/review/methodology.md): L1 has no source column and L2 is 70% zeros
    # (191 markets tied), punishing zero but not missing. Kept as an annotation, not scored; the
    # other weights renormalise per market, so this equals spreading 0.05 proportionally.
    "leadership": 0.0,
}
SHORTLIST_DEPTH = 5
SHORTLIST_NEXT = 10
# Shortlist markets within this many points of #15 (and challengers just below) form the
# "bubble" band: their order flips under reasonable sensitivity variants.
BUBBLE_POINTS = 1.0
# "Who to call" match check: an early stage with this many staff is inconsistent (Pepper in AEO:
# 868 people, Series A, last funded 2022), a sign the domain may map to the wrong company.
MATCH_CHECK_MIN_HEADCOUNT = 500
MATCH_CHECK_EARLY_STAGES: tuple[str, ...] = ("pre_seed", "angel", "seed", "series_a")
ROBUST_TOP_N = 15
