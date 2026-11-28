"""Emulation of Snowflake SHOW / DESCRIBE over the fake INFORMATION_SCHEMA views."""

import re

from sqlglot import exp

SAFE_NAME = re.compile(r"^[A-Za-z0-9_$]+$")
ALL_COLUMNS = '"ALL__INFORMATION_SCHEMA"."COLUMNS"'
ALL_TABLES = '"ALL__INFORMATION_SCHEMA"."TABLES"'


class MetadataError(Exception):
    """The SHOW / DESCRIBE form is not emulated."""


def _literal(name: str) -> str:
    if not SAFE_NAME.match(name):
        raise MetadataError(f"SQL compilation error: unsupported object name {name!r}")
    return f"'{name.upper()}'"


def _scope_filters(scope: exp.Expression | None, scope_kind: str) -> list[str]:
    if not isinstance(scope, exp.Table):
        return []
    if scope_kind == "DATABASE":
        return [f"TABLE_CATALOG = {_literal(scope.name)}"]
    if scope_kind == "SCHEMA":
        filters = [f"TABLE_SCHEMA = {_literal(scope.name)}"]
        if scope.db:
            filters.append(f"TABLE_CATALOG = {_literal(scope.db)}")
        return filters
    if scope_kind == "TABLE":
        filters = [f"TABLE_NAME = {_literal(scope.name)}"]
        if scope.db:
            filters.append(f"TABLE_SCHEMA = {_literal(scope.db)}")
        if scope.catalog:
            filters.append(f"TABLE_CATALOG = {_literal(scope.catalog)}")
        return filters
    return []


def _where(filters: list[str]) -> str:
    return f" WHERE {' AND '.join(filters)}" if filters else ""


def show_to_sql(show: exp.Show) -> str:
    kind = str(show.name).upper()
    filters = _scope_filters(show.args.get("scope"), str(show.args.get("scope_kind") or "").upper())
    like = show.args.get("like")
    if isinstance(like, exp.Literal):
        pattern = like.this.replace("'", "''")
        column = {"TABLES": "TABLE_NAME", "SCHEMAS": "TABLE_SCHEMA", "DATABASES": "TABLE_CATALOG", "COLUMNS": "COLUMN_NAME"}.get(kind)
        if column:
            filters.append(f"{column} ILIKE '{pattern}'")
    if kind == "TABLES":
        return (
            'SELECT TABLE_NAME AS "name", TABLE_CATALOG AS "database_name", TABLE_SCHEMA AS "schema_name", '
            f"'TABLE' AS \"kind\" FROM {ALL_TABLES}{_where(filters)} ORDER BY 2, 3, 1"
        )
    if kind == "SCHEMAS":
        return (
            'SELECT DISTINCT TABLE_SCHEMA AS "name", TABLE_CATALOG AS "database_name" '
            f"FROM {ALL_TABLES}{_where(filters)} ORDER BY 2, 1"
        )
    if kind == "DATABASES":
        return f'SELECT DISTINCT TABLE_CATALOG AS "name" FROM {ALL_TABLES}{_where(filters)} ORDER BY 1'
    if kind == "COLUMNS":
        return (
            'SELECT TABLE_NAME AS "table_name", TABLE_SCHEMA AS "schema_name", COLUMN_NAME AS "column_name", '
            'DATA_TYPE AS "data_type", TABLE_CATALOG AS "database_name" '
            f"FROM {ALL_COLUMNS}{_where(filters)} ORDER BY 5, 2, 1, ORDINAL_POSITION"
        )
    raise MetadataError(f"SQL compilation error: SHOW {kind} is not supported by the fake warehouse")


def describe_to_sql(describe: exp.Describe) -> str:
    table = describe.this
    if not isinstance(table, exp.Table):
        raise MetadataError("SQL compilation error: only DESCRIBE TABLE is supported by the fake warehouse")
    filters = _scope_filters(table, "TABLE")
    return (
        'SELECT COLUMN_NAME AS "name", DATA_TYPE AS "type", \'COLUMN\' AS "kind", '
        f'CASE WHEN IS_NULLABLE = \'YES\' THEN \'Y\' ELSE \'N\' END AS "null?" FROM {ALL_COLUMNS}'
        f"{_where(filters)} ORDER BY ORDINAL_POSITION"
    )
