import json
import threading
from collections.abc import Iterator
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from pipeline import query
from pipeline.errors import (
    WarehouseAuthError,
    WarehouseConfigError,
    WarehouseQueryError,
)
from pipeline.mcp_client import McpClient, load_token, load_url, select_tool
from pipeline.mcp_results import rows_from_tool_result

TOKEN = "test-token-not-real"
SQL_TOOL = {
    "name": "run_query",
    "inputSchema": {"type": "object", "properties": {"sql": {"type": "string"}}},
}


@dataclass
class StubState:
    tools: list[dict[str, object]] = field(default_factory=lambda: [SQL_TOOL])
    call_result: dict[str, object] = field(default_factory=dict)
    use_sse: bool = False
    session_id: str | None = "session-123"
    forced_statuses: list[int] = field(default_factory=list)
    requests: list[tuple[dict[str, str], dict[str, object]]] = field(default_factory=list)


def make_handler(state: StubState) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args: object) -> None:
            return

        def do_POST(self) -> None:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            state.requests.append((dict(self.headers.items()), body))
            if state.forced_statuses:
                self._send(state.forced_statuses.pop(0), b"proxy says no", "text/plain")
                return
            if "id" not in body:
                self._send(202, b"", "application/json")
                return
            result = self._result(body["method"])
            message = {"jsonrpc": "2.0", "id": body["id"], **result}
            if state.use_sse:
                noise = json.dumps({"jsonrpc": "2.0", "method": "notifications/progress"})
                payload = f"event: message\ndata: {noise}\n\ndata: {json.dumps(message)}\n\n"
                self._send(200, payload.encode(), "text/event-stream")
            else:
                self._send(200, json.dumps(message).encode(), "application/json")

        def _result(self, method: str) -> dict[str, object]:
            if method == "initialize":
                return {"result": {"protocolVersion": "2025-06-18", "capabilities": {}}}
            if method == "tools/list":
                return {"result": {"tools": state.tools}}
            if method == "tools/call":
                return state.call_result
            return {"error": {"code": -32601, "message": f"unknown method {method}"}}

        def _send(self, status: int, payload: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            if state.session_id:
                self.send_header("Mcp-Session-Id", state.session_id)
            self.end_headers()
            self.wfile.write(payload)

    return Handler


@pytest.fixture
def stub() -> Iterator[tuple[StubState, McpClient]]:
    state = StubState()
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(state))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    client = McpClient(url=f"http://127.0.0.1:{server.server_port}/mcp", token=TOKEN)
    yield state, client
    server.shutdown()
    server.server_close()


def text_result(text: str) -> dict[str, object]:
    return {"result": {"content": [{"type": "text", "text": text}]}}


def test_handshake_headers_session_and_tool_call(stub: tuple[StubState, McpClient]) -> None:
    state, client = stub
    state.call_result = {"result": {"structuredContent": {"rows": [{"N": 1}]}, "content": []}}
    assert client.query("SELECT 1 AS N") == [{"N": 1}]
    methods = [body.get("method") for _, body in state.requests]
    assert methods == ["initialize", "notifications/initialized", "tools/list", "tools/call"]
    first_headers, first_body = state.requests[0]
    assert first_headers["Authorization"] == f"Bearer {TOKEN}"
    assert "text/event-stream" in first_headers["Accept"]
    assert "Mcp-Session-Id" not in first_headers
    assert first_body["params"]["clientInfo"] == {"name": "telescope-pipeline", "version": "0.1"}
    for headers, _ in state.requests[1:]:
        assert headers["Mcp-Session-Id"] == "session-123"
    call_body = state.requests[-1][1]
    assert call_body["params"] == {"name": "run_query", "arguments": {"sql": "SELECT 1 AS N"}}
    client.query("SELECT 2")
    assert [body.get("method") for _, body in state.requests[4:]] == ["tools/call"]


def test_sse_response_picks_matching_id(stub: tuple[StubState, McpClient]) -> None:
    state, client = stub
    state.use_sse = True
    state.call_result = text_result(json.dumps([{"A": 1}, {"A": 2}]))
    assert client.query("SELECT A") == [{"A": 1}, {"A": 2}]


def test_tool_error_and_rpc_error(stub: tuple[StubState, McpClient]) -> None:
    state, client = stub
    state.call_result = {
        "result": {"isError": True, "content": [{"type": "text", "text": "invalid identifier X"}]}
    }
    with pytest.raises(WarehouseQueryError, match="invalid identifier X"):
        client.query("SELECT X")
    state.call_result = {"error": {"code": -32000, "message": "warehouse is down"}}
    with pytest.raises(WarehouseQueryError, match="warehouse is down"):
        client.query("SELECT 1")


@pytest.mark.parametrize("status", [401, 403])
def test_auth_error_never_shows_token(stub: tuple[StubState, McpClient], status: int) -> None:
    state, client = stub
    state.forced_statuses = [status]
    with pytest.raises(WarehouseAuthError) as raised:
        client.query("SELECT 1")
    assert TOKEN not in str(raised.value)
    assert str(status) in str(raised.value)


def test_retries_once_on_5xx(stub: tuple[StubState, McpClient]) -> None:
    state, client = stub
    state.call_result = text_result("A\n1")
    state.forced_statuses = [502]
    assert client.query("SELECT 1 AS A") == [{"A": "1"}]
    state.forced_statuses = [503, 503]
    with pytest.raises(WarehouseQueryError, match="after one retry"):
        client.query("SELECT 1")


def test_connection_error_is_retried_then_raised() -> None:
    client = McpClient(url="http://127.0.0.1:9/mcp", token=TOKEN, timeout_seconds=2)
    with pytest.raises(WarehouseQueryError, match="after one retry"):
        client.query("SELECT 1")


@pytest.mark.parametrize(
    ("result", "expected"),
    [
        ({"structuredContent": [{"A": 1}]}, [{"A": 1}]),
        ({"structuredContent": {"data": [{"A": 1}]}}, [{"A": 1}]),
        ({"structuredContent": {"results": [{"A": 1}]}}, [{"A": 1}]),
        ({"structuredContent": {"columns": ["A", "B"], "rows": [[1, 2]]}}, [{"A": 1, "B": 2}]),
        (
            {"structuredContent": {"columns": [{"name": "A"}], "rows": [[3]]}},
            [{"A": 3}],
        ),
        (text_result(json.dumps({"rows": [{"A": 1}]}))["result"], [{"A": 1}]),
        (text_result(json.dumps({"columns": ["A"], "rows": [[7]]}))["result"], [{"A": 7}]),
        (text_result("A,B\n1,x\n2,\n")["result"], [{"A": "1", "B": "x"}, {"A": "2", "B": None}]),
        (
            text_result("| A | B |\n|---|:--|\n| 1 | x |\n| 2 |  |")["result"],
            [{"A": "1", "B": "x"}, {"A": "2", "B": None}],
        ),
        ({"content": [{"type": "text", "text": ""}]}, []),
        ({"content": []}, []),
    ],
)
def test_result_shapes(result: dict[str, object], expected: list[dict[str, object]]) -> None:
    assert rows_from_tool_result(result) == expected


def test_tool_selection_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    def tool(name: str, *properties: str) -> dict[str, object]:
        return {"name": name, "inputSchema": {"properties": {key: {} for key in properties}}}

    tools = [tool("list_tables", "schema"), tool("execute", "statement"), tool("run_sql", "sql")]
    assert select_tool(tools, None) == ("run_sql", "sql")
    assert select_tool([tool("a", "sql"), tool("b", "query")], None) == ("b", "query")
    assert select_tool(tools, "execute") == ("execute", "statement")
    with pytest.raises(WarehouseQueryError, match="not found"):
        select_tool(tools, "missing")
    with pytest.raises(WarehouseQueryError, match="no tool"):
        select_tool([tool("list_tables", "schema")], None)


def test_url_and_token_configuration(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # tmp_path stands in for the repo root so a developer's real .env never leaks into the test.
    monkeypatch.delenv("PIPELINE_MCP_URL", raising=False)
    with pytest.raises(WarehouseConfigError, match="PIPELINE_MCP_URL"):
        load_url(tmp_path)
    monkeypatch.delenv("MCP_BEARER_TOKEN", raising=False)
    with pytest.raises(WarehouseConfigError, match="MCP_BEARER_TOKEN"):
        load_token(tmp_path)
    (tmp_path / ".env").write_text(
        "OTHER=1\nexport MCP_BEARER_TOKEN='from-dotenv'\nPIPELINE_MCP_URL=http://127.0.0.1:1/x\n"
    )
    assert load_token(tmp_path) == "from-dotenv"
    assert load_url(tmp_path) == "http://127.0.0.1:1/x"
    monkeypatch.setenv("MCP_BEARER_TOKEN", "from-env")
    assert load_token(tmp_path) == "from-env"


def test_runner_writes_log_and_refuses_large_results(
    stub: tuple[StubState, McpClient], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    state, client = stub
    monkeypatch.setattr(query, "LOG_PATH", tmp_path / "query_log.csv")
    monkeypatch.setattr(query, "CACHE_ROOT", tmp_path / "cache")
    monkeypatch.setattr(query, "SQL_ARCHIVE", tmp_path / "sql")
    monkeypatch.setenv(query.AGENT_ENV, "demand")
    monkeypatch.setattr(query.guard.config, "MAX_RESULT_ROWS", 2)
    query.set_client(client)
    try:
        state.call_result = text_result(json.dumps([{"N": 1}, {"N": 2}]))
        frame = query.run_sql("SELECT N FROM t WHERE N > {{CONST.MIN_N}}", use_cache=True)
        # The runner lower-cases Snowflake's upper-cased identifiers for the output contracts.
        assert frame["n"].tolist() == [1, 2]
        cached = query.run_sql("SELECT N FROM t WHERE N > {{CONST.MIN_N}}", use_cache=True)
        assert cached["n"].tolist() == [1, 2]
        state.call_result = text_result(json.dumps([{"N": 1}, {"N": 2}, {"N": 3}]))
        with pytest.raises(query.guard.ResultTooLargeError):
            query.run_sql("SELECT N FROM t")
    finally:
        query.set_client(None)
    lines = (tmp_path / "query_log.csv").read_text().splitlines()
    assert lines[0] == "utc_time,agent,source,sql_sha1_12,rows,seconds,status,error"
    assert [line.split(",")[1] for line in lines[1:]] == ["demand", "demand", "demand"]
    assert [line.split(",")[6] for line in lines[1:]] == ["ok", "cached", "error"]
    assert len(list((tmp_path / "sql").glob("*.sql"))) == 2
