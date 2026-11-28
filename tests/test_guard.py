import pytest

from pipeline import config, guard
from pipeline.errors import GuardError, ResultTooLargeError

COMPANY = config.TABLES["COMPANY_DATA"]
REVELIO = config.TABLES["RV_POSITION"]
REVIEW = config.TABLES["G2_REVIEW"]


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1",
        "select 1;",
        "  -- leading comment\nWITH a AS (SELECT 1 AS x) SELECT x FROM a",
        "SHOW TABLES IN SCHEMA ARCHIVE_G2.STANDARD",
        "DESCRIBE TABLE ARCHIVE_REVELIO.TELESCOPE.INDIVIDUAL_POSITION_202609",
        "DESC TABLE TELESCOPE_PROD.MARTS.COMPANY_DATA",
        "EXPLAIN SELECT 1",
        f"SELECT * FROM {REVIEW} LIMIT 10",
        "SELECT 'insert into x; drop table y' AS note",
        "SELECT \"use\", \"update\" FROM t",
        "SELECT 1 /* delete everything; */",
        "SELECT updated_at, get_path(v, 'a') FROM t",
    ],
)
def test_accepts_read_only_statements(sql: str) -> None:
    guard.check_sql(sql)


@pytest.mark.parametrize(
    ("sql", "reason"),
    [
        ("", "empty"),
        ("-- only a comment", "empty"),
        ("SELECT 1; SELECT 2", "one statement"),
        ("SELECT 1;;", "one statement"),
        ("DELETE FROM t", "starts with"),
        ("INSERT INTO t VALUES (1)", "starts with"),
        ("WITH a AS (SELECT 1) DELETE FROM t", "DELETE"),
        ("SELECT 1 FROM t; DROP TABLE t", "one statement"),
        ("SELECT * FROM t WHERE x = (CALL p())", "CALL"),
        ("SELECT 1 FROM t -- ok\n; USE ROLE admin", "one statement"),
        ("CREATE TABLE x AS SELECT 1", "starts with"),
    ],
)
def test_rejects_unsafe_statements(sql: str, reason: str) -> None:
    with pytest.raises(GuardError, match=reason):
        guard.check_sql(sql)


def test_company_data_without_group_by_or_limit_is_rejected() -> None:
    with pytest.raises(GuardError, match="GROUP BY"):
        guard.check_sql(f"SELECT HARMONIC_URN, HEADCOUNT FROM {COMPANY} WHERE HEADCOUNT > 10")


def test_company_data_without_filter_is_rejected() -> None:
    with pytest.raises(GuardError, match="WHERE"):
        guard.check_sql(f"SELECT STAGE, COUNT(*) FROM {COMPANY} GROUP BY STAGE")


def test_company_data_aggregated_with_join_is_accepted() -> None:
    guard.check_sql(
        f"""
        WITH vendors AS (SELECT DISTINCT domain FROM {config.TABLES['G2_VENDOR']})
        SELECT c.STAGE, COUNT(*) AS n
        FROM vendors v JOIN {COMPANY} c ON c.HARMONIC_URN = v.domain
        GROUP BY c.STAGE
        """
    )


def test_large_table_sample_limit_bounds() -> None:
    guard.check_sql(f"SELECT HARMONIC_URN FROM {COMPANY} WHERE HEADCOUNT > 0 LIMIT 1000")
    with pytest.raises(GuardError, match="LIMIT 5000"):
        guard.check_sql(f"SELECT HARMONIC_URN FROM {COMPANY} WHERE HEADCOUNT > 0 LIMIT 5000")


@pytest.mark.parametrize(
    "projection", ["*", "p.*", "DISTINCT *", "p.RCID, p.*"]
)
def test_star_on_revelio_is_rejected(projection: str) -> None:
    sql = f"SELECT {projection} FROM {REVELIO} p WHERE p.RCID = 1 LIMIT 10"
    with pytest.raises(GuardError, match=r"SELECT \*"):
        guard.check_sql(sql)


def test_count_star_on_large_table_is_accepted() -> None:
    guard.check_sql(f"SELECT RCID, COUNT(*) FROM {REVELIO} WHERE RCID IN (1, 2) GROUP BY RCID")


def test_revelio_needs_rcid_in_where() -> None:
    with pytest.raises(GuardError, match="RCID"):
        guard.check_sql(f"SELECT COUNT(*) FROM {REVELIO} WHERE STARTDATE > '2020-01-01'")
    guard.check_sql(
        f"SELECT p.rcid, COUNT(*) FROM {REVELIO} p "
        "WHERE p.rcid IN (SELECT rcid FROM cohort) GROUP BY 1"
    )


def test_quoted_and_lowercase_large_names_are_detected() -> None:
    with pytest.raises(GuardError):
        guard.check_sql('SELECT * FROM "telescope_prod"."marts"."company_data" LIMIT 5')
    with pytest.raises(GuardError, match="RCID"):
        guard.check_sql(
            'SELECT COUNT(*) FROM archive_revelio."TELESCOPE".growth_metrics_202609 WHERE 1 = 1'
        )


def test_large_name_inside_string_literal_is_ignored() -> None:
    guard.check_sql(f"SELECT '{COMPANY}' AS label FROM t")


def test_star_in_cte_over_small_table_is_accepted() -> None:
    guard.check_sql(
        f"""
        WITH stage AS (
            SELECT STAGE, COUNT(*) AS n FROM {COMPANY} WHERE HEADCOUNT > 0 GROUP BY STAGE
        )
        SELECT * FROM stage
        """
    )


def test_result_size_guard() -> None:
    guard.check_result_size(config.MAX_RESULT_ROWS)
    with pytest.raises(ResultTooLargeError, match="aggregate"):
        guard.check_result_size(config.MAX_RESULT_ROWS + 1)


SAMPLE_CASES = [
    ("SELECT HARMONIC_URN, HEADCOUNT FROM TELESCOPE_PROD.MARTS.COMPANY_DATA LIMIT 5", True),
    ("SELECT product_id FROM ARCHIVE_G2.STANDARD.BUYERINTENT_V5 LIMIT 5", True),
    ("SELECT RCID, URL FROM ARCHIVE_REVELIO.TELESCOPE.COMPANY_REF_202609 LIMIT 5", False),
    ("SELECT COUNT(*) FROM TELESCOPE_PROD.MARTS.COMPANY_DATA LIMIT 5", False),
    ("SELECT HEADCOUNT FROM TELESCOPE_PROD.MARTS.COMPANY_DATA ORDER BY HEADCOUNT LIMIT 5", False),
    ("SELECT * FROM TELESCOPE_PROD.MARTS.COMPANY_DATA LIMIT 5", False),
    ("SELECT HEADCOUNT FROM TELESCOPE_PROD.MARTS.COMPANY_DATA LIMIT 5000", False),
]


@pytest.mark.parametrize(("sql_text", "allowed"), SAMPLE_CASES)
def test_pure_samples_of_large_tables(sql_text: str, allowed: bool) -> None:
    """The brief allows sampling large tables; anything that forces a full read stays blocked."""
    if allowed:
        guard.check_sql(sql_text)
    else:
        with pytest.raises(GuardError):
            guard.check_sql(sql_text)


def test_revelio_information_schema_is_metadata_not_a_scan() -> None:
    guard.check_sql(
        "SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE FROM ARCHIVE_REVELIO.INFORMATION_SCHEMA.COLUMNS "
        "WHERE TABLE_SCHEMA = 'TELESCOPE'"
    )
    with pytest.raises(GuardError):
        guard.check_sql(f"SELECT COUNT(*) FROM {REVELIO}")


def test_revelio_company_ref_by_url_list_is_accepted() -> None:
    ref = config.TABLES["RV_COMPANY_REF"]
    guard.check_sql(f"SELECT RCID, URL FROM {ref} WHERE URL IN ('a.com', 'b.io') LIMIT 100")
    with pytest.raises(GuardError, match="RCID"):
        guard.check_sql(f"SELECT RCID, URL FROM {ref} WHERE SAAS_COMPANY = 'true' LIMIT 100")
