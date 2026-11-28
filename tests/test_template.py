from pathlib import Path

import pytest

from pipeline import config
from pipeline.errors import TemplateError
from pipeline.sql_template import render_file, render_sql


def test_table_column_window_and_const_placeholders() -> None:
    rendered = render_sql(
        "SELECT {{G2_REVIEW.SUBMITTED_DATE}} FROM {{G2_REVIEW}} "
        "WHERE d BETWEEN {{WINDOW.RECENT_START}} AND {{ WINDOW.EXIT_END }} "
        "HAVING COUNT(*) >= {{CONST.MIN_N}} AND s > {{CONST.GATE_MAX_SOLO_SHARE}}"
    )
    assert rendered == (
        f"SELECT {config.COLUMNS['G2_REVIEW']['SUBMITTED_DATE']} FROM {config.TABLES['G2_REVIEW']} "
        "WHERE d BETWEEN '2025-10-01'::date AND '2026-09-30'::date "
        "HAVING COUNT(*) >= 5 AND s > 0.2"
    )


def test_column_expression_is_inlined_verbatim() -> None:
    assert render_sql("{{CB_ACQUISITIONS.ANNOUNCED_ON}}") == '"announced_on":value::date'


def test_params_are_rendered_and_validated() -> None:
    assert render_sql("WHERE id IN ({{PARAM.ids}})", params={"ids": "'a-1', 'b_2'"}) == (
        "WHERE id IN ('a-1', 'b_2')"
    )
    with pytest.raises(TemplateError, match="characters outside"):
        render_sql("{{PARAM.x}}", params={"x": "1; DROP TABLE t"})


def test_every_problem_is_reported_at_once() -> None:
    with pytest.raises(TemplateError) as raised:
        render_sql(
            "{{NOPE}} {{G2_REVIEW.NOPE}} {{WINDOW.NOPE}} {{CONST.WEIGHTS}} {{PARAM.missing}}"
            "\n-- @include foundation/absent.sql\n"
        )
    problems = raised.value.problems
    assert len(problems) == 6
    assert any("absent.sql" in problem for problem in problems)
    assert any("--param missing" in problem for problem in problems)


def test_includes_are_recursive(tmp_path: Path) -> None:
    foundation = tmp_path / "foundation"
    foundation.mkdir()
    (foundation / "inner.sql").write_text("inner AS (SELECT {{CONST.MIN_N}} AS n)")
    (foundation / "outer.sql").write_text("outer AS (SELECT 1),\n-- @include foundation/inner.sql\n")
    rendered = render_sql(
        "WITH\n  -- @include foundation/outer.sql\nSELECT * FROM inner", sql_root=tmp_path
    )
    assert "outer AS (SELECT 1)," in rendered
    assert "inner AS (SELECT 5 AS n)" in rendered
    assert "@include" not in rendered


def test_include_cycle_is_detected(tmp_path: Path) -> None:
    foundation = tmp_path / "foundation"
    foundation.mkdir()
    (foundation / "a.sql").write_text("-- @include foundation/b.sql")
    (foundation / "b.sql").write_text("-- @include foundation/a.sql")
    with pytest.raises(TemplateError, match="include cycle"):
        render_file(foundation / "a.sql", sql_root=tmp_path)


def test_include_cannot_escape_sql_root(tmp_path: Path) -> None:
    with pytest.raises(TemplateError, match="escapes"):
        render_sql("-- @include ../pyproject.toml", sql_root=tmp_path)


def test_missing_file() -> None:
    with pytest.raises(TemplateError, match="not found"):
        render_file(Path("/nonexistent/x.sql"))
