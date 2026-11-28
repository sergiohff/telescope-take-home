"""`uv run python -m tools.fake_mcp --port 8765 [--reseed]`"""

import argparse
import sys

from tools.fake_mcp.seed import ensure_seeded
from tools.fake_mcp.server import TOOL_NAME, FakeMcpServer


def main() -> int:
    parser = argparse.ArgumentParser(description="Local fake of the Snowflake MCP server")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--reseed", action="store_true", help="rebuild the synthetic warehouse first")
    arguments = parser.parse_args()
    database_path = ensure_seeded(reseed=arguments.reseed)
    server = FakeMcpServer((arguments.host, arguments.port), database_path)
    print(f"[fake_mcp] database {database_path}", file=sys.stderr)
    print(f"[fake_mcp] tool {TOOL_NAME}(statement) at {server.url}", file=sys.stderr)
    print(server.url, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("[fake_mcp] stopped", file=sys.stderr)
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
