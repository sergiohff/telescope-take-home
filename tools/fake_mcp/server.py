"""Fake Snowflake MCP server: Streamable HTTP, JSON-RPC 2.0, one tool (run_snowflake_query)."""

import csv
import hmac
import io
import json
import os
import sys
import threading
import time
import uuid
from datetime import date, datetime, time as clock_time
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import duckdb

from tools.fake_mcp.translate import TranslationError, translate

ENDPOINT = "/snowflake"
PROTOCOL_VERSION = "2025-06-18"
TOOL_NAME = "run_snowflake_query"
SESSION_HEADER = "Mcp-Session-Id"
TOOL_DEFINITION = {
    "name": TOOL_NAME,
    "description": "Run one read-only SQL statement on the Snowflake warehouse and return the rows.",
    "inputSchema": {
        "type": "object",
        "properties": {"statement": {"type": "string", "description": "Snowflake SQL statement"}},
        "required": ["statement"],
    },
}
FORMATS = ("json", "csv", "markdown", "structured")


class QueryError(Exception):
    """The statement failed to compile or execute."""


def _scalar(value: object, variant_as_text: bool) -> object:
    if isinstance(value, (datetime, date, clock_time)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, (list, dict)):
        # Snowflake connectors hand ARRAY/VARIANT columns back as JSON text.
        return json.dumps(value) if variant_as_text else value
    if isinstance(value, uuid.UUID):
        return str(value)
    return value


class Warehouse:
    def __init__(self, database_path: Path) -> None:
        self._connection = duckdb.connect(str(database_path), read_only=True)

    def run(self, statement: str) -> list[dict[str, object]]:
        try:
            translation = translate(statement)
        except TranslationError as error:
            raise QueryError(str(error)) from error
        cursor = self._connection.cursor()
        try:
            result = cursor.execute(translation.duckdb_sql)
            description = result.description or []
            rows = result.fetchall()
        except duckdb.Error as error:
            raise QueryError(f"SQL execution error: {error}") from error
        finally:
            cursor.close()
        names = [column[0] for column in description]
        if translation.column_names and len(translation.column_names) == len(names):
            names = translation.column_names
        variant_as_text = os.environ.get("FAKE_MCP_VARIANT", "string") != "native"
        return [
            {name: _scalar(value, variant_as_text) for name, value in zip(names, row, strict=True)}
            for row in rows
        ]

    def close(self) -> None:
        self._connection.close()


def _render(rows: list[dict[str, object]], output_format: str) -> str:
    if output_format == "csv":
        buffer = io.StringIO()
        if rows:
            writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return buffer.getvalue()
    if output_format == "markdown":
        if not rows:
            return "(0 rows)"
        headers = list(rows[0].keys())
        lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
        for row in rows:
            cells = ["" if row[header] is None else str(row[header]).replace("|", "\\|") for header in headers]
            lines.append("| " + " | ".join(cells) + " |")
        return "\n".join(lines)
    return json.dumps(rows)


class McpHandler(BaseHTTPRequestHandler):
    server: "FakeMcpServer"
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002 - stdlib signature
        return

    def do_GET(self) -> None:
        self._send_json(405, {"error": "SSE stream over GET is not supported; use POST"})

    def do_DELETE(self) -> None:
        if not self._authorized():
            return
        session = self.headers.get(SESSION_HEADER)
        with self.server.session_lock:
            self.server.sessions.discard(session or "")
        self._send_empty(200)

    def do_POST(self) -> None:
        if self.path.split("?")[0] != ENDPOINT:
            self._send_json(404, {"error": f"unknown path {self.path}"})
            return
        if not self._authorized():
            return
        length = int(self.headers.get("Content-Length") or 0)
        try:
            message = json.loads(self.rfile.read(length) or b"null")
        except json.JSONDecodeError:
            self._send_rpc(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
            return
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or "method" not in message:
            self._send_rpc(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}})
            return
        method = str(message["method"])
        if method == "initialize":
            self._initialize(message)
            return
        session = self.headers.get(SESSION_HEADER)
        with self.server.session_lock:
            known = session in self.server.sessions
        if not known:
            self._send_json(400, {"error": f"missing or unknown {SESSION_HEADER} header"})
            return
        if "id" not in message:
            self._send_empty(202)
            return
        self._send_rpc(200, self._dispatch(method, message))

    def _authorized(self) -> bool:
        expected = f"Bearer {os.environ.get('FAKE_MCP_TOKEN', 'fake-token')}"
        supplied = self.headers.get("Authorization", "")
        if hmac.compare_digest(supplied.encode(), expected.encode()):
            return True
        self._send_json(401, {"error": "unauthorized", "message": "missing or invalid bearer token"})
        return False

    def _initialize(self, message: dict[str, object]) -> None:
        session = str(uuid.uuid4())
        with self.server.session_lock:
            self.server.sessions.add(session)
        result = {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "fake-snowflake", "version": "0.1"},
        }
        self._send_rpc(200, {"jsonrpc": "2.0", "id": message.get("id"), "result": result}, {SESSION_HEADER: session})

    def _dispatch(self, method: str, message: dict[str, object]) -> dict[str, object]:
        request_id = message.get("id")
        if method == "ping":
            return {"jsonrpc": "2.0", "id": request_id, "result": {}}
        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": request_id, "result": {"tools": [TOOL_DEFINITION]}}
        if method != "tools/call":
            return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
        params = message.get("params")
        params = params if isinstance(params, dict) else {}
        if params.get("name") != TOOL_NAME:
            return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32602, "message": f"Unknown tool: {params.get('name')}"}}
        arguments = params.get("arguments")
        statement = arguments.get("statement") if isinstance(arguments, dict) else None
        return {"jsonrpc": "2.0", "id": request_id, "result": self._call_tool(statement)}

    def _call_tool(self, statement: object) -> dict[str, object]:
        if not isinstance(statement, str) or not statement.strip():
            return {"content": [{"type": "text", "text": "Missing required argument: statement"}], "isError": True}
        print(f"[fake_mcp] {' '.join(statement.split())[:120]}", file=sys.stderr, flush=True)
        latency_ms = int(os.environ.get("FAKE_MCP_LATENCY_MS", "0") or 0)
        if latency_ms > 0:
            time.sleep(latency_ms / 1000)
        try:
            rows = self.server.warehouse.run(statement)
        except QueryError as error:
            return {"content": [{"type": "text", "text": str(error)}], "isError": True}
        output_format = os.environ.get("FAKE_MCP_FORMAT", "json").lower()
        output_format = output_format if output_format in FORMATS else "json"
        result: dict[str, object] = {
            "content": [{"type": "text", "text": _render(rows, output_format)}],
            "isError": False,
        }
        if output_format == "structured":
            result["structuredContent"] = {"rows": rows}
        return result

    def _send_rpc(self, status: int, payload: dict[str, object], headers: dict[str, str] | None = None) -> None:
        wants_stream = "text/event-stream" in self.headers.get("Accept", "")
        if os.environ.get("FAKE_MCP_SSE") == "1" and wants_stream:
            body = f"event: message\ndata: {json.dumps(payload)}\n\n".encode()
            self._send_bytes(status, body, "text/event-stream", headers)
            return
        self._send_bytes(status, json.dumps(payload).encode(), "application/json", headers)

    def _send_json(self, status: int, payload: dict[str, object]) -> None:
        self._send_bytes(status, json.dumps(payload).encode(), "application/json", None)

    def _send_empty(self, status: int) -> None:
        self._send_bytes(status, b"", None, None)

    def _send_bytes(self, status: int, body: bytes, content_type: str | None, headers: dict[str, str] | None) -> None:
        self.send_response(status)
        if content_type:
            self.send_header("Content-Type", content_type)
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class FakeMcpServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address: tuple[str, int], database_path: Path) -> None:
        super().__init__(address, McpHandler)
        self.warehouse = Warehouse(database_path)
        self.sessions: set[str] = set()
        self.session_lock = threading.Lock()

    @property
    def url(self) -> str:
        host, port = self.server_address[:2]
        return f"http://{host}:{port}{ENDPOINT}"

    def server_close(self) -> None:
        super().server_close()
        self.warehouse.close()
