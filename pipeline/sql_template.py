"""Render SQL templates: config placeholders, CLI params and foundation includes."""

import re
from collections.abc import Mapping
from datetime import date
from pathlib import Path

from pipeline import config
from pipeline.errors import TemplateError

REPO_ROOT = Path(__file__).resolve().parents[1]
SQL_ROOT = REPO_ROOT / "sql"

PLACEHOLDER_PATTERN = re.compile(r"\{\{\s*([^{}]*?)\s*\}\}")
INCLUDE_PATTERN = re.compile(r"^[ \t]*--[ \t]*@include[ \t]+(\S+)[ \t]*$", re.MULTILINE)
PARAM_VALUE_PATTERN = re.compile(r"^[A-Za-z0-9_.,'\- ]+$")

WINDOWS: dict[str, date] = {
    "RECENT_START": config.RECENT[0],
    "RECENT_END": config.RECENT[1],
    "PRIOR_START": config.PRIOR[0],
    "PRIOR_END": config.PRIOR[1],
    "LAST24_START": config.LAST24[0],
    "LAST24_END": config.LAST24[1],
    "EXIT_START": config.EXIT_WINDOW[0],
    "EXIT_END": config.EXIT_WINDOW[1],
}


def render_sql(
    sql_text: str,
    *,
    params: Mapping[str, str] | None = None,
    sql_root: Path | None = None,
) -> str:
    """Inline includes, then replace every placeholder; raise TemplateError listing all problems."""
    return _render(sql_text, params=params, sql_root=sql_root, origin="<inline>")


def render_file(
    path: Path,
    *,
    params: Mapping[str, str] | None = None,
    sql_root: Path | None = None,
) -> str:
    """Render a template file from disk."""
    if not path.is_file():
        raise TemplateError([f"SQL file not found: {path}"])
    text = path.read_text(encoding="utf-8")
    return _render(text, params=params, sql_root=sql_root, origin=str(path.resolve()))


def _render(
    sql_text: str,
    *,
    params: Mapping[str, str] | None,
    sql_root: Path | None,
    origin: str,
) -> str:
    root = sql_root or SQL_ROOT
    problems: list[str] = []
    expanded = _expand_includes(sql_text, root=root, stack=(origin,), problems=problems)
    rendered = _replace_placeholders(expanded, params=params or {}, problems=problems)
    if problems:
        raise TemplateError(_unique(problems))
    return rendered


def _expand_includes(
    sql_text: str, *, root: Path, stack: tuple[str, ...], problems: list[str]
) -> str:
    def replace(match: re.Match[str]) -> str:
        relative = match.group(1)
        target = (root / relative).resolve()
        if not target.is_relative_to(root.resolve()):
            problems.append(f"include escapes the sql/ folder: {relative}")
            return match.group(0)
        if str(target) in stack:
            chain = " -> ".join((*stack, str(target)))
            problems.append(f"include cycle: {chain}")
            return match.group(0)
        if not target.is_file():
            problems.append(f"include file not found: sql/{relative}")
            return match.group(0)
        body = target.read_text(encoding="utf-8")
        inner = _expand_includes(body, root=root, stack=(*stack, str(target)), problems=problems)
        return f"-- begin include {relative}\n{inner.rstrip()}\n-- end include {relative}"

    return INCLUDE_PATTERN.sub(replace, sql_text)


def _replace_placeholders(
    sql_text: str, *, params: Mapping[str, str], problems: list[str]
) -> str:
    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        value = _resolve(name, params)
        if isinstance(value, str):
            return value
        problems.append(value.message)
        return match.group(0)

    return PLACEHOLDER_PATTERN.sub(replace, sql_text)


class _Problem:
    def __init__(self, message: str) -> None:
        self.message = message


def _resolve(name: str, params: Mapping[str, str]) -> str | _Problem:
    head, _, tail = name.partition(".")
    if not tail:
        if name in config.TABLES:
            return config.TABLES[name]
        return _Problem(f"unknown table placeholder {{{{{name}}}}}")
    if head == "WINDOW":
        if tail in WINDOWS:
            return f"'{WINDOWS[tail].isoformat()}'::date"
        return _Problem(f"unknown window {{{{{name}}}}} (known: {', '.join(WINDOWS)})")
    if head == "CONST":
        constant = getattr(config, tail, None)
        if isinstance(constant, bool) or not isinstance(constant, int | float):
            return _Problem(f"unknown numeric constant {{{{{name}}}}}")
        return repr(constant)
    if head == "PARAM":
        if tail not in params:
            return _Problem(f"missing --param {tail}=... for {{{{{name}}}}}")
        param_value = params[tail]
        if not PARAM_VALUE_PATTERN.match(param_value):
            return _Problem(f"param {tail} has characters outside [A-Za-z0-9_.,'- ]")
        return param_value
    columns = config.COLUMNS.get(head)
    if columns is None:
        return _Problem(f"unknown placeholder {{{{{name}}}}}")
    if tail not in columns:
        return _Problem(f"unknown column {{{{{name}}}}} (known for {head}: {', '.join(columns)})")
    return columns[tail]


def _unique(problems: list[str]) -> list[str]:
    return list(dict.fromkeys(problems))
