"""Build the synthetic warehouse into one DuckDB file (deterministic, seed 42)."""

import json
import os
import random
import sys
import time
from datetime import date, datetime
from pathlib import Path

import duckdb
import pandas as pd

from tools.fake_mcp.naming import NameFactory
from tools.fake_mcp.seed_companies import build_registry, build_unrelated_companies, harmonic_tables, revelio_tables
from tools.fake_mcp.seed_crunchbase import crunchbase_tables
from tools.fake_mcp.seed_g2 import build_g2_world
from tools.fake_mcp.seed_reviews import build_reviews
from tools.fake_mcp.translate import SCHEMA_SEPARATOR, physical_schema

SEED = 42
# Bump when generation logic changes so stale files are rebuilt automatically.
SEED_VERSION = "1"
DEFAULT_DATABASE_PATH = Path(__file__).resolve().parent / "fake_warehouse.duckdb"
META_SCHEMA = "FAKE_META"
JSON_COLUMNS = frozenset({"announced_on@ACQUISITIONS", "started_on@JOBS", "ended_on@JOBS"})
BIGINT_COLUMNS = frozenset({"NPS", "REVIEW_ID", "VALUE_RANK", "NUM_FUNDING_ROUNDS", "PARENT_ID", "SENIORITY"})
SNOWFLAKE_TYPES = """
    CASE
        WHEN data_type = 'JSON' THEN 'VARIANT'
        WHEN data_type LIKE '%[]' THEN 'ARRAY'
        WHEN data_type IN ('VARCHAR') THEN 'TEXT'
        WHEN data_type IN ('BIGINT', 'INTEGER', 'HUGEINT') OR data_type LIKE 'DECIMAL%' THEN 'NUMBER'
        WHEN data_type = 'DOUBLE' THEN 'FLOAT'
        WHEN data_type LIKE 'TIMESTAMP%' THEN 'TIMESTAMP_NTZ'
        ELSE data_type
    END
"""


def database_path() -> Path:
    override = os.environ.get("FAKE_MCP_DB")
    return Path(override) if override else DEFAULT_DATABASE_PATH


def _column_type(table: str, column: str, values: pd.Series) -> str:
    if f"{column}@{table.rsplit('.', 1)[-1]}" in JSON_COLUMNS:
        return "JSON"
    if column in BIGINT_COLUMNS:
        return "BIGINT"
    sample = next((value for value in values if value is not None), None)
    if isinstance(sample, bool):
        return "BOOLEAN"
    if isinstance(sample, int):
        return "BIGINT"
    if isinstance(sample, float):
        return "DOUBLE"
    if isinstance(sample, datetime):
        return "TIMESTAMP"
    if isinstance(sample, date):
        return "DATE"
    if isinstance(sample, list):
        return "VARCHAR[]"
    return "VARCHAR"


def _load_table(connection: duckdb.DuckDBPyConnection, qualified_name: str, frame: pd.DataFrame) -> None:
    database, schema, table = qualified_name.split(".")
    target_schema = physical_schema(database, schema)
    connection.execute(f'CREATE SCHEMA IF NOT EXISTS "{target_schema}"')
    clean = frame.astype(object).where(frame.notna(), None)
    casts = ", ".join(
        f'CAST("{column}" AS {_column_type(qualified_name, column, clean[column])}) AS "{column}"'
        for column in clean.columns
    )
    connection.register("staging_frame", clean)
    connection.execute(f'CREATE TABLE "{target_schema}"."{table}" AS SELECT {casts} FROM staging_frame')
    connection.unregister("staging_frame")


def _create_information_schemas(connection: duckdb.DuckDBPyConnection, databases: set[str]) -> None:
    for database in sorted(databases) + ["ALL"]:
        target = f"{database}{SCHEMA_SEPARATOR}INFORMATION_SCHEMA"
        prefix_filter = "" if database == "ALL" else f"AND table_schema LIKE '{database}{SCHEMA_SEPARATOR}%'"
        source_filter = (
            f"table_schema LIKE '%{SCHEMA_SEPARATOR}%' AND table_schema NOT LIKE '%INFORMATION_SCHEMA' "
            f"AND table_schema <> '{META_SCHEMA}' {prefix_filter}"
        )
        connection.execute(f'CREATE SCHEMA IF NOT EXISTS "{target}"')
        connection.execute(
            f"""
            CREATE VIEW "{target}"."COLUMNS" AS
            SELECT split_part(table_schema, '{SCHEMA_SEPARATOR}', 1) AS TABLE_CATALOG,
                   split_part(table_schema, '{SCHEMA_SEPARATOR}', 2) AS TABLE_SCHEMA,
                   table_name AS TABLE_NAME, column_name AS COLUMN_NAME,
                   ordinal_position AS ORDINAL_POSITION, is_nullable AS IS_NULLABLE,
                   {SNOWFLAKE_TYPES} AS DATA_TYPE, CAST(NULL AS VARCHAR) AS COMMENT
            FROM information_schema.columns WHERE {source_filter}
            """
        )
        connection.execute(
            f"""
            CREATE VIEW "{target}"."TABLES" AS
            SELECT split_part(table_schema, '{SCHEMA_SEPARATOR}', 1) AS TABLE_CATALOG,
                   split_part(table_schema, '{SCHEMA_SEPARATOR}', 2) AS TABLE_SCHEMA,
                   table_name AS TABLE_NAME,
                   CASE WHEN table_type = 'VIEW' THEN 'VIEW' ELSE 'BASE TABLE' END AS TABLE_TYPE
            FROM information_schema.tables WHERE {source_filter}
            """
        )


def build_tables() -> dict[str, pd.DataFrame]:
    generator = random.Random(SEED)
    names = NameFactory(generator)
    world = build_g2_world(generator, names)
    tables = dict(world.tables)
    tables["ARCHIVE_G2.STANDARD.REVIEW_V5"] = build_reviews(generator, names, world)
    unrelated = build_unrelated_companies(generator, names)
    registry = build_registry(generator, world.vendors, unrelated)
    tables.update(crunchbase_tables(generator, names, registry))
    big_names = [company.name for company in registry.companies if company.kind == "incumbent"]
    tables.update(harmonic_tables(generator, registry, big_names))
    tables.update(revelio_tables(generator, registry))
    return tables


def seed_database(path: Path) -> None:
    started = time.monotonic()
    tables = build_tables()
    temporary = path.with_suffix(".building.duckdb")
    temporary.unlink(missing_ok=True)
    connection = duckdb.connect(str(temporary))
    try:
        for qualified_name, frame in tables.items():
            _load_table(connection, qualified_name, frame)
        _create_information_schemas(connection, {name.split(".")[0] for name in tables})
        connection.execute(f'CREATE SCHEMA "{META_SCHEMA}"')
        connection.execute(f'CREATE TABLE "{META_SCHEMA}"."INFO" AS SELECT ? AS SEED_VERSION, ? AS ROW_COUNTS', [
            SEED_VERSION, json.dumps({name: len(frame) for name, frame in tables.items()}),
        ])
    finally:
        connection.close()
    temporary.replace(path)
    print(f"[fake_mcp] seeded {path} in {time.monotonic() - started:.1f}s", file=sys.stderr)


def _seed_version(path: Path) -> str | None:
    try:
        connection = duckdb.connect(str(path), read_only=True)
    except duckdb.Error:
        return None
    try:
        row = connection.execute(f'SELECT SEED_VERSION FROM "{META_SCHEMA}"."INFO"').fetchone()
        return str(row[0]) if row else None
    except duckdb.Error:
        return None
    finally:
        connection.close()


def ensure_seeded(reseed: bool = False) -> Path:
    path = database_path()
    if reseed or not path.exists() or _seed_version(path) != SEED_VERSION:
        seed_database(path)
    return path
