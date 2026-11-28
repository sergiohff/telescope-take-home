"""The real proxy answers in the Snowflake SQL API shape, wrapped as {query_id, result_set}."""

import json

import pytest

from pipeline.mcp_results import TruncatedResultError, rows_from_tool_result

ROW_TYPE = [{"name": "MARKET_ID", "type": "fixed"}, {"name": "EXCLUDED_REASON", "type": "text"}]


def _wrapped(data: list[list[str]], num_rows: int) -> dict[str, object]:
    result_set = {
        "data": data,
        "resultSetMetaData": {"numRows": num_rows, "rowType": ROW_TYPE},
        "statementHandle": "h",
    }
    return {"structuredContent": [{"query_id": "q", "result_set": result_set}]}


def test_unwraps_snowflake_rows_with_column_names() -> None:
    rows = rows_from_tool_result(_wrapped([["19", ""], ["20", "services"]], num_rows=2))
    assert rows == [
        {"MARKET_ID": "19", "EXCLUDED_REASON": None},
        {"MARKET_ID": "20", "EXCLUDED_REASON": "services"},
    ]


def test_result_set_as_json_text() -> None:
    payload = _wrapped([["19", "other"]], num_rows=1)
    item = payload["structuredContent"][0]  # type: ignore[index]
    item["result_set"] = json.dumps(item["result_set"])
    assert rows_from_tool_result(payload) == [{"MARKET_ID": "19", "EXCLUDED_REASON": "other"}]


def test_partial_result_is_refused() -> None:
    with pytest.raises(TruncatedResultError) as caught:
        rows_from_tool_result(_wrapped([["19", ""]], num_rows=5000))
    assert (caught.value.returned, caught.value.expected) == (1, 5000)
