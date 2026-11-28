"""Minimal MCP (Streamable HTTP, JSON-RPC 2.0) client for the warehouse SQL tool.

Standard library only. The URL comes from PIPELINE_MCP_URL and has no default on purpose:
nothing in this repo may reach the real warehouse unless the operator points it there.
"""

import http.client
import itertools
import json
import os
import socket
import urllib.error
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from pipeline import config
from pipeline.errors import WarehouseAuthError, WarehouseConfigError, WarehouseQueryError
from pipeline.mcp_results import TruncatedResultError, rows_from_tool_result

REPO_ROOT = Path(__file__).resolve().parents[1]
PROTOCOL_VERSION = "2025-06-18"
CLIENT_INFO = {"name": "telescope-pipeline", "version": "0.1"}
REQUEST_TIMEOUT_SECONDS = 120.0
SQL_ARGUMENT_NAMES = ("query", "sql", "statement")
MAX_TOOL_PAGES = 20


def setting(name: str, repo_root: Path = REPO_ROOT) -> str:
    """A setting from the environment, else from <repo>/.env; empty string when absent.

    .env support matters because sessions started from a desktop app do not inherit
    terminal exports.
    """
    value = os.environ.get(name, "").strip()
    if value:
        return value
    env_file = repo_root / ".env"
    if env_file.is_file():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            key, separator, raw_value = line.strip().removeprefix("export ").partition("=")
            if separator and key.strip() == name:
                return raw_value.strip().strip("'\"")
    return ""


def load_token(repo_root: Path = REPO_ROOT) -> str:
    """MCP_BEARER_TOKEN from the environment, else from <repo>/.env."""
    token = setting("MCP_BEARER_TOKEN", repo_root)
    if token:
        return token
    raise WarehouseConfigError(
        "MCP_BEARER_TOKEN is not set (export it or add MCP_BEARER_TOKEN=... to .env)"
    )


def load_url(repo_root: Path = REPO_ROOT) -> str:
    """PIPELINE_MCP_URL from the environment or .env; deliberately no default in code."""
    url = setting("PIPELINE_MCP_URL", repo_root)
    if not url:
        raise WarehouseConfigError(
            "PIPELINE_MCP_URL is not set; export it or add PIPELINE_MCP_URL=... to .env"
        )
    if not url.startswith(("http://", "https://")):
        raise WarehouseConfigError("PIPELINE_MCP_URL must start with http:// or https://")
    return url


@dataclass
class _HttpResponse:
    status: int
    headers: Mapping[str, str]
    body: str


@dataclass
class McpClient:
    """One MCP session; the handshake runs lazily on the first query and is then reused."""

    url: str
    token: str = field(repr=False)
    tool_override: str | None = None
    timeout_seconds: float = REQUEST_TIMEOUT_SECONDS
    session_id: str | None = field(default=None, init=False)
    protocol_version: str | None = field(default=None, init=False)
    tool_name: str | None = field(default=None, init=False)
    argument_name: str | None = field(default=None, init=False)
    _ids: itertools.count = field(default_factory=lambda: itertools.count(1), init=False)

    @classmethod
    def from_env(cls) -> "McpClient":
        """Build a client from PIPELINE_MCP_URL, MCP_BEARER_TOKEN/.env and PIPELINE_MCP_TOOL."""
        override = os.environ.get("PIPELINE_MCP_TOOL", "").strip() or None
        return cls(url=load_url(), token=load_token(), tool_override=override)

    def query(self, sql_text: str) -> list[dict[str, object]]:
        """Run one SQL statement and return all its rows, paging past the proxy's partition cap."""
        try:
            return self._query_once(sql_text)
        except TruncatedResultError as truncated:
            return self._query_paged(sql_text, truncated)

    def _query_paged(
        self, sql_text: str, truncated: TruncatedResultError
    ) -> list[dict[str, object]]:
        # The proxy returns only Snowflake's first result partition. Re-run the same
        # (already guarded) statement in deterministic pages; ORDER BY ALL keeps pages disjoint.
        if truncated.expected > config.MAX_RESULT_ROWS:
            raise WarehouseQueryError(
                f"result has {truncated.expected} rows, above MAX_RESULT_ROWS; aggregate further"
            )
        body = sql_text.strip().rstrip(";")
        page_size = max(1, int(truncated.returned * 0.9))
        rows: list[dict[str, object]] = []
        while len(rows) < truncated.expected:
            paged_sql = (
                f"SELECT * FROM (\n{body}\n) AS paged ORDER BY ALL "
                f"LIMIT {page_size} OFFSET {len(rows)}"
            )
            try:
                page = self._query_once(paged_sql)
            except TruncatedResultError as smaller:
                page_size = max(1, int(smaller.returned * 0.9))
                continue
            if not page:
                break
            rows.extend(page)
        if len(rows) != truncated.expected:
            raise WarehouseQueryError(
                f"paging returned {len(rows)} of {truncated.expected} rows; refusing a partial result"
            )
        return rows

    def _query_once(self, sql_text: str) -> list[dict[str, object]]:
        if self.tool_name is None or self.argument_name is None:
            self.connect()
        assert self.tool_name is not None and self.argument_name is not None
        result = self._request(
            "tools/call",
            {"name": self.tool_name, "arguments": {self.argument_name: sql_text}},
        )
        if result.get("isError"):
            raise WarehouseQueryError(_error_text(result) or "the warehouse tool reported an error")
        return rows_from_tool_result(result)

    def connect(self) -> None:
        """initialize -> notifications/initialized -> tools/list, then pick the SQL tool."""
        initialize_result = self._request(
            "initialize",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": CLIENT_INFO,
            },
        )
        negotiated = initialize_result.get("protocolVersion")
        self.protocol_version = negotiated if isinstance(negotiated, str) else PROTOCOL_VERSION
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self.tool_name, self.argument_name = select_tool(self._list_tools(), self.tool_override)

    def _list_tools(self) -> list[dict[str, object]]:
        tools: list[dict[str, object]] = []
        cursor: object = None
        for _ in range(MAX_TOOL_PAGES):
            params = {"cursor": cursor} if cursor else {}
            result = self._request("tools/list", params)
            page = result.get("tools")
            if isinstance(page, list):
                tools.extend(tool for tool in page if isinstance(tool, dict))
            cursor = result.get("nextCursor")
            if not cursor:
                break
        return tools

    def _request(self, method: str, params: dict[str, object]) -> dict[str, object]:
        request_id = next(self._ids)
        payload = {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}
        response = self._post(payload)
        message = _find_message(response, request_id)
        error = message.get("error")
        if error is not None:
            text = error.get("message") if isinstance(error, dict) else str(error)
            raise WarehouseQueryError(f"{method} failed: {text}")
        result = message.get("result")
        if not isinstance(result, dict):
            raise WarehouseQueryError(f"{method} returned no result object")
        return result

    def _post(self, payload: dict[str, object]) -> _HttpResponse:
        # Retry exactly once: the proxy drops idle connections and long queries can time out.
        try:
            return self._post_once(payload)
        except _RetryableError:
            try:
                return self._post_once(payload)
            except _RetryableError as error:
                raise WarehouseQueryError(f"request failed after one retry: {error}") from None

    def _post_once(self, payload: dict[str, object]) -> _HttpResponse:
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
        if self.protocol_version:
            headers["MCP-Protocol-Version"] = self.protocol_version
        request = urllib.request.Request(
            self.url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST"
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                body = response.read().decode("utf-8")
                status = response.status
                response_headers = response.headers
        except urllib.error.HTTPError as error:
            raise _http_error(error) from None
        except (TimeoutError, socket.timeout) as error:
            raise _RetryableError(f"timed out after {self.timeout_seconds:.0f}s") from error
        except urllib.error.URLError as error:
            raise _RetryableError(f"connection error: {error.reason}") from error
        except ConnectionError as error:
            raise _RetryableError(f"connection error: {error}") from error
        except http.client.IncompleteRead as error:
            # Seen on the real proxy mid-run: the response body was cut off. A read-only query is safe to resend.
            raise _RetryableError(f"incomplete response: {len(error.partial)} bytes read") from error
        session_id = response_headers.get("Mcp-Session-Id")
        if session_id:
            self.session_id = session_id
        return _HttpResponse(status, dict(response_headers.items()), body)


class _RetryableError(Exception):
    """Timeout, connection failure or HTTP 5xx: worth one more attempt."""


def _http_error(error: urllib.error.HTTPError) -> Exception:
    if error.code in (401, 403):
        return WarehouseAuthError(
            f"warehouse rejected the bearer token (HTTP {error.code}); "
            "check MCP_BEARER_TOKEN and that it has not expired"
        )
    detail = _read_error_body(error)
    if error.code >= 500:
        return _RetryableError(f"HTTP {error.code}: {detail}")
    return WarehouseQueryError(f"HTTP {error.code}: {detail}")


def _read_error_body(error: urllib.error.HTTPError) -> str:
    try:
        return error.read().decode("utf-8", errors="replace")[:500] or error.reason
    except OSError:
        return str(error.reason)


def select_tool(tools: list[dict[str, object]], override: str | None) -> tuple[str, str]:
    """Return (tool name, SQL argument name) following the frozen selection rule."""
    candidates: list[tuple[int, int, str, str]] = []
    for tool in tools:
        name = tool.get("name")
        if not isinstance(name, str):
            continue
        argument = _sql_argument(tool)
        if override is not None:
            if name == override:
                if argument is None:
                    raise WarehouseQueryError(
                        f"tool {override!r} has no query/sql/statement argument"
                    )
                return name, argument
            continue
        if argument is None:
            continue
        lowered = name.lower()
        name_rank = 0 if ("query" in lowered or "sql" in lowered) else 1
        candidates.append((name_rank, SQL_ARGUMENT_NAMES.index(argument), name, argument))
    names = ", ".join(str(tool.get("name")) for tool in tools) or "none"
    if override is not None:
        raise WarehouseQueryError(f"PIPELINE_MCP_TOOL={override!r} not found; tools: {names}")
    if not candidates:
        raise WarehouseQueryError(f"no tool takes a query/sql/statement argument; tools: {names}")
    _, _, name, argument = min(candidates)
    return name, argument


def _sql_argument(tool: dict[str, object]) -> str | None:
    schema = tool.get("inputSchema")
    properties = schema.get("properties") if isinstance(schema, dict) else None
    if not isinstance(properties, dict):
        return None
    return next((name for name in SQL_ARGUMENT_NAMES if name in properties), None)


def _find_message(response: _HttpResponse, request_id: int) -> dict[str, object]:
    content_type = next(
        (value for key, value in response.headers.items() if key.lower() == "content-type"), ""
    )
    messages = (
        _sse_messages(response.body)
        if "text/event-stream" in content_type
        else _json_messages(response.body)
    )
    for message in messages:
        if message.get("id") == request_id:
            return message
    raise WarehouseQueryError(f"no JSON-RPC response with id {request_id} (HTTP {response.status})")


def _json_messages(body: str) -> list[dict[str, object]]:
    if not body.strip():
        return []
    try:
        decoded = json.loads(body)
    except json.JSONDecodeError as error:
        raise WarehouseQueryError(f"response is not JSON: {body[:200]!r}") from error
    items = decoded if isinstance(decoded, list) else [decoded]
    return [item for item in items if isinstance(item, dict)]


def _sse_messages(body: str) -> list[dict[str, object]]:
    messages: list[dict[str, object]] = []
    data_lines: list[str] = []
    for line in [*body.splitlines(), ""]:
        if line.startswith("data:"):
            data_lines.append(line[5:].removeprefix(" "))
        elif not line.strip() and data_lines:
            try:
                decoded = json.loads("\n".join(data_lines))
            except json.JSONDecodeError:
                decoded = None
            data_lines = []
            items = decoded if isinstance(decoded, list) else [decoded]
            messages.extend(item for item in items if isinstance(item, dict))
    return messages


def _error_text(result: dict[str, object]) -> str:
    content = result.get("content")
    if not isinstance(content, list):
        return ""
    texts = [
        str(item.get("text", ""))
        for item in content
        if isinstance(item, dict) and item.get("type") == "text"
    ]
    return "\n".join(text for text in texts if text)

