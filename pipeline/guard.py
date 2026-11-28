"""Read-only and cost guard applied to rendered SQL before it reaches the warehouse."""

import re
from dataclasses import dataclass

from pipeline import config
from pipeline.errors import GuardError, ResultTooLargeError

ALLOWED_FIRST_WORDS = frozenset({"SELECT", "WITH", "SHOW", "DESCRIBE", "DESC", "EXPLAIN"})
FORBIDDEN_WORDS = (
    "INSERT", "UPDATE", "DELETE", "MERGE", "CREATE", "DROP", "ALTER", "TRUNCATE", "COPY",
    "PUT", "GET", "CALL", "GRANT", "REVOKE", "USE",
)
FORBIDDEN_PATTERN = re.compile(r"\b(" + "|".join(FORBIDDEN_WORDS) + r")\b", re.IGNORECASE)
SELECT_PATTERN = re.compile(r"\bSELECT\b", re.IGNORECASE)
SET_OPERATOR_PATTERN = re.compile(r"\b(UNION|INTERSECT|EXCEPT|MINUS)\b", re.IGNORECASE)
FROM_PATTERN = re.compile(r"\bFROM\b", re.IGNORECASE)
WHERE_PATTERN = re.compile(r"\bWHERE\b", re.IGNORECASE)
AFTER_FROM_PATTERN = re.compile(
    r"\b(WHERE|GROUP\s+BY|HAVING|QUALIFY|ORDER\s+BY|LIMIT|WINDOW)\b", re.IGNORECASE
)
AFTER_WHERE_PATTERN = re.compile(
    r"\b(GROUP\s+BY|HAVING|QUALIFY|ORDER\s+BY|LIMIT|WINDOW)\b", re.IGNORECASE
)
STAR_PROJECTION_PATTERN = re.compile(
    r"(^\s*(DISTINCT\s+)?|,\s*)([\w\"$]+\s*\.\s*)?\*\s*(,|$|\bEXCLUDE\b|\bRENAME\b|\bREPLACE\b)",
    re.IGNORECASE,
)
GROUP_BY_PATTERN = re.compile(r"\bGROUP\s+BY\b", re.IGNORECASE)
LIMIT_PATTERN = re.compile(r"\bLIMIT\s+(\d+)\b", re.IGNORECASE)
JOIN_PATTERN = re.compile(r"\bJOIN\b", re.IGNORECASE)
ON_PATTERN = re.compile(r"\bON\b", re.IGNORECASE)
# Revelio rows must be selected by company key: RCID, or the URL / LINKEDIN_URL used to map
# vendors to RCIDs (briefs/wave3-revelio.md step 1).
RCID_PATTERN = re.compile(r"(?<![\w$])\"?(RCID|URL|LINKEDIN_URL)\"?(?![\w$])", re.IGNORECASE)
# Anything that forces the warehouse to read the whole table before returning rows.
FULL_READ_PATTERN = re.compile(
    r"\b(ORDER\s+BY|GROUP\s+BY|DISTINCT|OVER|JOIN|UNION|INTERSECT|EXCEPT|MINUS|"
    r"COUNT|SUM|AVG|MIN|MAX|MEDIAN|APPROX_COUNT_DISTINCT)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class _Views:
    """Same-length views of the SQL: `identifiers` blanks strings and comments; `keywords`
    also blanks quoted identifiers so a column named "use" is not read as a keyword."""

    identifiers: str
    keywords: str
    depth: list[int]


def check_sql(sql_text: str) -> None:
    """Raise GuardError when the rendered SQL is not a single, cheap, read-only statement."""
    views = _build_views(sql_text)
    statement = views.keywords.strip()
    if not statement:
        raise GuardError("empty SQL: nothing to run")
    if ";" in statement.rstrip(";").rstrip() or statement.endswith(";;"):
        raise GuardError("exactly one statement is allowed (found more than one ';')")
    first_word = statement.split(None, 1)[0].upper().rstrip(";")
    if first_word not in ALLOWED_FIRST_WORDS:
        raise GuardError(
            f"read-only guard: the statement starts with {first_word!r}; "
            f"allowed: {', '.join(sorted(ALLOWED_FIRST_WORDS))}"
        )
    forbidden = FORBIDDEN_PATTERN.search(views.keywords)
    if forbidden:
        raise GuardError(f"read-only guard: forbidden keyword {forbidden.group(1).upper()!r}")
    if first_word in {"SELECT", "WITH"}:
        _check_large_tables(views)


def check_result_size(row_count: int) -> None:
    """Refuse results above MAX_RESULT_ROWS so raw extracts never land on disk."""
    if row_count > config.MAX_RESULT_ROWS:
        raise ResultTooLargeError(
            f"query returned {row_count} rows, above MAX_RESULT_ROWS={config.MAX_RESULT_ROWS}; "
            "aggregate in SQL (GROUP BY market/vendor) instead of pulling raw rows"
        )


def _check_large_tables(views: _Views) -> None:
    if not _references_large_table(views.identifiers):
        return
    reading_scopes = [
        scope
        for scope in _select_scopes(views)
        if _references_large_table(scope.from_clause_identifiers)
    ]
    if not reading_scopes and not (
        WHERE_PATTERN.search(views.keywords)
        or (JOIN_PATTERN.search(views.keywords) and ON_PATTERN.search(views.keywords))
    ):
        raise GuardError(
            "cost guard: a large table is read without a WHERE clause or a JOIN ... ON filter"
        )
    sample_only = _is_pure_sample(views)
    for scope in reading_scopes:
        if STAR_PROJECTION_PATTERN.search(scope.projection):
            raise GuardError(
                "cost guard: SELECT * / t.* on a large table; name the columns you need"
            )
        has_join_on = bool(
            JOIN_PATTERN.search(scope.from_clause) and ON_PATTERN.search(scope.from_clause)
        )
        is_revelio = _references_revelio(scope.from_clause_identifiers)
        if not scope.where_clause and not has_join_on and not (sample_only and not is_revelio):
            raise GuardError(
                "cost guard: a large table is read without a WHERE clause or a JOIN ... ON filter"
            )
        if _references_revelio(scope.from_clause_identifiers) and not RCID_PATTERN.search(
            scope.where_clause_identifiers
        ):
            raise GuardError("cost guard: Revelio tables need a WHERE clause that filters on RCID")
    if GROUP_BY_PATTERN.search(views.keywords):
        return
    top_level = _own_level(views.keywords, views.depth, start=0, end=len(views.keywords), level=0)
    limits = [int(value) for value in LIMIT_PATTERN.findall(top_level)]
    if not limits:
        raise GuardError(
            "cost guard: a large table needs GROUP BY, or a LIMIT of at most "
            f"{config.MAX_SAMPLE_LIMIT}"
        )
    if limits[-1] > config.MAX_SAMPLE_LIMIT:
        raise GuardError(
            f"cost guard: LIMIT {limits[-1]} exceeds MAX_SAMPLE_LIMIT={config.MAX_SAMPLE_LIMIT} "
            "on a query without GROUP BY"
        )


def _is_pure_sample(views: _Views) -> bool:
    """A single SELECT that reads a few rows and stops, e.g. `SELECT a, b FROM t LIMIT 5`.

    The brief allows sampling the large tables; without ORDER BY, aggregates or joins the
    warehouse returns the first rows it finds instead of reading the whole table.
    """
    statement = views.keywords.strip().rstrip(";")
    if not statement.upper().startswith("SELECT"):
        return False
    if len(SELECT_PATTERN.findall(statement)) != 1 or FULL_READ_PATTERN.search(statement):
        return False
    limits = [int(value) for value in LIMIT_PATTERN.findall(statement)]
    return len(limits) == 1 and limits[0] <= config.MAX_SAMPLE_LIMIT


def _table_pattern(qualified_name: str, *, prefix: bool) -> re.Pattern[str]:
    parts = [re.escape(part) for part in qualified_name.strip(".").split(".")]
    body = r'"?\s*\.\s*"?'.join(parts)
    # A schema prefix never matches its INFORMATION_SCHEMA: column metadata reads no rows.
    tail = r'"?\s*\.(?!\s*"?INFORMATION_SCHEMA\b)' if prefix else r'"?(?![\w$])'
    return re.compile(r'(?<![\w.$"])"?' + body + tail, re.IGNORECASE)


LARGE_TABLE_PATTERNS = tuple(_table_pattern(name, prefix=False) for name in config.LARGE_TABLES)
LARGE_PREFIX_PATTERNS = tuple(
    _table_pattern(prefix, prefix=True) for prefix in config.LARGE_SCHEMA_PREFIXES
)
REVELIO_PATTERN = _table_pattern("ARCHIVE_REVELIO", prefix=True)


def _references_large_table(text: str) -> bool:
    return any(pattern.search(text) for pattern in (*LARGE_TABLE_PATTERNS, *LARGE_PREFIX_PATTERNS))


def _references_revelio(text: str) -> bool:
    return bool(REVELIO_PATTERN.search(text))


@dataclass(frozen=True)
class _Scope:
    projection: str
    from_clause: str
    from_clause_identifiers: str
    where_clause: str
    where_clause_identifiers: str


def _select_scopes(views: _Views) -> list[_Scope]:
    """Split the statement into SELECT blocks, each seen at its own parenthesis level."""
    scopes: list[_Scope] = []
    for match in SELECT_PATTERN.finditer(views.keywords):
        start = match.start()
        level = views.depth[start]
        end = _scope_end(views, start=match.end(), level=level)
        keywords = _own_level(views.keywords, views.depth, start=start, end=end, level=level)
        identifiers = _own_level(views.identifiers, views.depth, start=start, end=end, level=level)
        scopes.append(_split_clauses(keywords, identifiers))
    return scopes


def _scope_end(views: _Views, *, start: int, level: int) -> int:
    for index in range(start, len(views.keywords)):
        character = views.keywords[index]
        if character == ")" and views.depth[index] < level:
            return index
        if views.depth[index] != level:
            continue
        if character == ";":
            return index
        if SET_OPERATOR_PATTERN.match(views.keywords, index):
            return index
    return len(views.keywords)


def _own_level(text: str, depth: list[int], *, start: int, end: int, level: int) -> str:
    return "".join(
        character if depth[index] <= level else " "
        for index, character in enumerate(text[start:end], start=start)
    )


def _split_clauses(keywords: str, identifiers: str) -> _Scope:
    from_match = FROM_PATTERN.search(keywords)
    if not from_match:
        return _Scope(keywords, "", "", "", "")
    after_from = AFTER_FROM_PATTERN.search(keywords, from_match.end())
    from_end = after_from.start() if after_from else len(keywords)
    where_start = where_end = from_end
    if after_from and WHERE_PATTERN.match(keywords, after_from.start()):
        where_start = after_from.end()
        after_where = AFTER_WHERE_PATTERN.search(keywords, where_start)
        where_end = after_where.start() if after_where else len(keywords)
    projection = SELECT_PATTERN.sub("", keywords[: from_match.start()], count=1)
    return _Scope(
        projection=projection,
        from_clause=keywords[from_match.end() : from_end],
        from_clause_identifiers=identifiers[from_match.end() : from_end],
        where_clause=keywords[where_start:where_end].strip(),
        where_clause_identifiers=identifiers[where_start:where_end],
    )


def _build_views(sql_text: str) -> _Views:
    identifiers: list[str] = []
    keywords: list[str] = []
    index = 0
    length = len(sql_text)
    while index < length:
        character = sql_text[index]
        pair = sql_text[index : index + 2]
        if pair == "--" or pair == "//":
            end = sql_text.find("\n", index)
            end = length if end == -1 else end
            _append_blank(identifiers, keywords, sql_text[index:end])
        elif pair == "/*":
            end = sql_text.find("*/", index + 2)
            end = length if end == -1 else end + 2
            _append_blank(identifiers, keywords, sql_text[index:end])
        elif pair == "$$":
            end = sql_text.find("$$", index + 2)
            end = length if end == -1 else end + 2
            _append_blank(identifiers, keywords, sql_text[index:end])
        elif character == "'":
            end = _quoted_end(sql_text, index, "'")
            _append_blank(identifiers, keywords, sql_text[index:end])
        elif character == '"':
            end = _quoted_end(sql_text, index, '"')
            identifiers.append(sql_text[index:end])
            keywords.append(_blank(sql_text[index:end]))
        else:
            end = index + 1
            identifiers.append(character)
            keywords.append(character)
        index = end
    identifier_text = "".join(identifiers)
    keyword_text = "".join(keywords)
    return _Views(identifier_text, keyword_text, _depths(keyword_text))


def _quoted_end(text: str, start: int, quote: str) -> int:
    index = start + 1
    while index < len(text):
        if text[index] == "\\" and quote == "'":
            index += 2
            continue
        if text[index] == quote:
            if text[index + 1 : index + 2] == quote:
                index += 2
                continue
            return index + 1
        index += 1
    return len(text)


def _blank(text: str) -> str:
    return "".join("\n" if character == "\n" else " " for character in text)


def _append_blank(identifiers: list[str], keywords: list[str], text: str) -> None:
    blank = _blank(text)
    identifiers.append(blank)
    keywords.append(blank)


def _depths(text: str) -> list[int]:
    """Depth per character; parentheses carry the depth of the level they open from."""
    depths: list[int] = []
    level = 0
    for character in text:
        if character == "(":
            depths.append(level)
            level += 1
        elif character == ")":
            level = max(level - 1, 0)
            depths.append(level)
        else:
            depths.append(level)
    return depths
