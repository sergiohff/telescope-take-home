"""Snowflake SQL -> DuckDB SQL for the fake warehouse.

The fake stores every Snowflake `DATABASE.SCHEMA` as one DuckDB schema named
`DATABASE__SCHEMA`, so three-part names resolve inside a single DuckDB file.
"""

from dataclasses import dataclass

import sqlglot
from sqlglot import exp
from sqlglot.dialects.snowflake import Snowflake
from sqlglot.errors import ParseError
from sqlglot.optimizer.normalize_identifiers import normalize_identifiers
from sqlglot.time import format_time

from tools.fake_mcp.metadata import MetadataError, describe_to_sql, show_to_sql

SCHEMA_SEPARATOR = "__"
GLOBAL_INFORMATION_SCHEMA = f"ALL{SCHEMA_SEPARATOR}INFORMATION_SCHEMA"
READ_ONLY_ROOTS: tuple[type[exp.Expression], ...] = (exp.Query, exp.Describe, exp.Show)


class TranslationError(Exception):
    """The statement cannot be run by the fake warehouse."""


@dataclass(frozen=True)
class Translation:
    duckdb_sql: str
    # Snowflake-style output names for the outer projection; None when it has a star.
    column_names: list[str] | None


def physical_schema(database: str, schema: str) -> str:
    return f"{database.upper()}{SCHEMA_SEPARATOR}{schema.upper()}"


def translate(statement: str) -> Translation:
    try:
        expressions = [item for item in sqlglot.parse(statement, read="snowflake") if item is not None]
    except ParseError as error:
        raise TranslationError(f"SQL compilation error: {error}") from error
    if len(expressions) != 1:
        raise TranslationError("SQL compilation error: exactly one statement is allowed per call")
    tree = expressions[0]
    if not isinstance(tree, READ_ONLY_ROOTS):
        raise TranslationError("SQL access control error: the fake warehouse is read-only")
    tree = normalize_identifiers(tree, dialect="snowflake")
    try:
        if isinstance(tree, exp.Show):
            return Translation(duckdb_sql=show_to_sql(tree), column_names=None)
        if isinstance(tree, exp.Describe):
            return Translation(duckdb_sql=describe_to_sql(tree), column_names=None)
    except MetadataError as error:
        raise TranslationError(str(error)) from error
    tree = _rewrite_flatten(tree)
    _rewrite_variant_paths(tree)
    _rewrite_to_char(tree)
    _rewrite_table_paths(tree)
    _rewrite_column_paths(tree)
    column_names = _output_names(tree)
    return Translation(duckdb_sql=tree.sql(dialect="duckdb"), column_names=column_names)


def _rewrite_flatten(tree: exp.Expression) -> exp.Expression:
    # sqlglot emits an invalid `UNNEST(input => x) AS f(SEQ, KEY, ...)` for Snowflake FLATTEN,
    # so FLATTEN over an array becomes a plain lateral UNNEST exposing only VALUE.
    for node in list(tree.find_all(exp.Lateral, exp.TableFromRows)):
        exploded = node.this
        if not isinstance(exploded, exp.Explode):
            continue
        source = exploded.this.expression if isinstance(exploded.this, exp.Kwarg) else exploded.this
        alias = node.args.get("alias")
        alias_name = alias.this if alias is not None and alias.this else exp.to_identifier("F")
        unnest = exp.Unnest(
            expressions=[source.copy()],
            alias=exp.TableAlias(this=alias_name.copy(), columns=[exp.to_identifier("VALUE")]),
        )
        node.replace(unnest)
    return tree


def _rewrite_variant_paths(tree: exp.Expression) -> None:
    # DuckDB `->` keeps JSON quoting, so `"announced_on":precision::string` would yield '"day"';
    # `->>` returns text, which casts cleanly to DATE / NUMBER / VARCHAR like Snowflake does.
    for node in list(tree.find_all(exp.JSONExtract)):
        node.replace(exp.JSONExtractScalar(this=node.this.copy(), expression=node.expression.copy()))


def _rewrite_to_char(tree: exp.Expression) -> None:
    # sqlglot drops the format argument of TO_CHAR for DuckDB (silently returning a plain cast).
    for node in list(tree.find_all(exp.ToChar)):
        pattern = node.args.get("format")
        if not isinstance(pattern, exp.Literal):
            continue
        strftime_pattern = format_time(pattern.this, Snowflake.TIME_MAPPING, Snowflake.TIME_TRIE)
        node.replace(exp.TimeToStr(this=node.this.copy(), format=exp.Literal.string(strftime_pattern or pattern.this)))


def _rewrite_table_paths(tree: exp.Expression) -> None:
    for table in tree.find_all(exp.Table):
        catalog = table.catalog
        database = table.db
        if catalog and database:
            table.set("db", exp.to_identifier(physical_schema(catalog, database)))
            table.set("catalog", None)
        elif database.upper() == "INFORMATION_SCHEMA" and not catalog:
            table.set("db", exp.to_identifier(GLOBAL_INFORMATION_SCHEMA))


def _rewrite_column_paths(tree: exp.Expression) -> None:
    for column in tree.find_all(exp.Column):
        catalog = column.args.get("catalog")
        database = column.args.get("db")
        if catalog is not None and database is not None:
            column.set("db", exp.to_identifier(physical_schema(catalog.name, database.name)))
            column.set("catalog", None)


def _output_names(tree: exp.Expression) -> list[str] | None:
    select: exp.Expression = tree
    while isinstance(select, exp.SetOperation):
        select = select.left
    if not isinstance(select, exp.Select):
        return None
    names: list[str] = []
    for projection in select.expressions:
        if isinstance(projection, exp.Star) or (
            isinstance(projection, exp.Column) and isinstance(projection.this, exp.Star)
        ):
            return None
        if isinstance(projection, exp.Alias):
            names.append(projection.alias)
        elif isinstance(projection, exp.Column):
            names.append(projection.name)
        else:
            names.append(projection.sql(dialect="snowflake").upper())
    return names
