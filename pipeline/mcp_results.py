"""Turn an MCP tools/call result into rows, whatever shape the SQL tool answers in."""

import csv
import io
import json
from collections.abc import Mapping


def rows_from_tool_result(result: Mapping[str, object]) -> list[dict[str, object]]:
    """Rows from a tools/call result: structuredContent first, then each text content item."""
    structured = _rows_from_value(result.get("structuredContent"))
    if structured is not None:
        return structured
    rows: list[dict[str, object]] = []
    content = result.get("content")
    for item in content if isinstance(content, list) else []:
        if isinstance(item, dict) and item.get("type") == "text":
            rows.extend(_rows_from_text(str(item.get("text", ""))))
    return rows


class TruncatedResultError(RuntimeError):
    """The proxy returned fewer rows than Snowflake reports; never rank on a partial result."""

    def __init__(self, returned: int, expected: int) -> None:
        super().__init__(f"proxy returned {returned} of {expected} rows (first partition only)")
        self.returned = returned
        self.expected = expected


def _rows_from_value(value: object) -> list[dict[str, object]] | None:
    if isinstance(value, list) and value and all(
        isinstance(row, dict) and "result_set" in row for row in value
    ):
        # The real proxy wraps each statement as {query_id, result_set}.
        rows: list[dict[str, object]] = []
        for row in value:
            nested = _rows_from_value(_decoded(row["result_set"]))
            rows.extend(nested or [])
        return rows
    if isinstance(value, list) and all(isinstance(row, dict) for row in value):
        return [dict(row) for row in value]
    if not isinstance(value, dict):
        return None
    if "result_set" in value:
        return _rows_from_value(_decoded(value["result_set"]))
    metadata, data = value.get("resultSetMetaData"), value.get("data")
    if isinstance(metadata, dict) and isinstance(data, list):
        return _rows_from_snowflake(metadata, data)
    columns, column_rows = value.get("columns"), value.get("rows")
    if isinstance(columns, list) and isinstance(column_rows, list):
        names = [_column_name(column) for column in columns]
        if all(isinstance(row, list) for row in column_rows):
            return [dict(zip(names, row, strict=False)) for row in column_rows]
    for key in ("rows", "data", "results", "result"):
        nested = _rows_from_value(value.get(key)) if key in value else None
        if nested is not None:
            return nested
    return None


def _decoded(value: object) -> object:
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value
    return value


def _rows_from_snowflake(
    metadata: Mapping[str, object], data: list[object]
) -> list[dict[str, object]]:
    """Snowflake SQL API shape: column names in resultSetMetaData.rowType, rows as lists."""
    row_type = metadata.get("rowType")
    names = [_column_name(column) for column in row_type] if isinstance(row_type, list) else []
    expected = metadata.get("numRows")
    if isinstance(expected, int) and expected > len(data):
        raise TruncatedResultError(returned=len(data), expected=expected)
    return [
        {name: (cell if cell != "" else None) for name, cell in zip(names, row, strict=False)}
        for row in data
        if isinstance(row, list)
    ]


def _column_name(column: object) -> str:
    if isinstance(column, dict):
        return str(column.get("name", ""))
    return str(column)


def _rows_from_text(text: str) -> list[dict[str, object]]:
    if not text.strip():
        return []
    try:
        decoded = json.loads(text)
    except json.JSONDecodeError:
        decoded = None
    else:
        parsed = _rows_from_value(decoded)
        if parsed is not None:
            return parsed
        if isinstance(decoded, dict):
            return [decoded]
    lines = [line for line in text.strip().splitlines() if line.strip()]
    if len(lines) >= 2 and lines[0].lstrip().startswith("|") and _is_separator(lines[1]):
        return _rows_from_markdown(lines)
    reader = csv.DictReader(io.StringIO(text.strip()))
    return [
        {str(key): (value if value != "" else None) for key, value in row.items()}
        for row in reader
    ]


def _is_separator(line: str) -> bool:
    stripped = line.strip()
    return bool(stripped) and set(stripped) <= set("|:- ") and "-" in stripped


def _rows_from_markdown(lines: list[str]) -> list[dict[str, object]]:
    def cells(line: str) -> list[str]:
        return [cell.strip() for cell in line.strip().strip("|").split("|")]

    header = cells(lines[0])
    return [
        {name: (value if value != "" else None) for name, value in zip(header, cells(line), strict=False)}
        for line in lines[2:]
        if not _is_separator(line)
    ]
