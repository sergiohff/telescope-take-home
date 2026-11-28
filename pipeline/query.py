"""Query runner: render -> guard -> (cache) -> warehouse -> result guard -> CSV -> log.

    uv run python -m pipeline.query signals/demand/pull.sql --param market=123
    uv run python -m pipeline.query --sql "SELECT 1" --dry-run
"""

import argparse
import csv
import hashlib
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import pandas

from pipeline import guard
from pipeline.errors import PipelineError, TemplateError
from pipeline.mcp_client import McpClient
from pipeline.sql_template import REPO_ROOT, SQL_ROOT, render_file, render_sql

OUTPUT_ROOT = REPO_ROOT / "output"
CACHE_ROOT = REPO_ROOT / "cache"
LOG_PATH = REPO_ROOT / "logs" / "query_log.csv"
SQL_ARCHIVE = REPO_ROOT / "logs" / "sql"
LOG_HEADER = ("utc_time", "agent", "source", "sql_sha1_12", "rows", "seconds", "status", "error")
# Every log row names the agent that ran it, so each number in the output can be traced to
# who produced it and with which exact SQL (logs/sql/<sha>.sql).
AGENT_ENV = "PIPELINE_AGENT"
PREVIEW_ROWS = 5

_client: McpClient | None = None


def get_client() -> McpClient:
    """One client per process so the MCP session handshake runs once."""
    global _client
    if _client is None:
        _client = McpClient.from_env()
    return _client


def set_client(client: McpClient | None) -> None:
    """Replace the process client (tests and notebooks pointing at a fake server)."""
    global _client
    _client = client


def run_sql(
    sql_text: str,
    *,
    params: dict[str, str] | None = None,
    source: str = "run_sql",
    use_cache: bool = False,
) -> pandas.DataFrame:
    """Render, guard, run and log inline SQL; return the rows as a DataFrame."""
    rendered = render_sql(sql_text, params=params)
    check_and_log(rendered, source=source)
    return execute(rendered, source=source, use_cache=use_cache)


def check_and_log(rendered_sql: str, *, source: str) -> None:
    """Apply the SQL guard; a rejection is logged like any other failed query."""
    _archive_sql(rendered_sql)
    try:
        guard.check_sql(rendered_sql)
    except PipelineError as error:
        _append_log(source=source, digest=sql_digest(rendered_sql), rows=0, seconds=0.0,
                    status="error", error=str(error))
        raise


def execute(rendered_sql: str, *, source: str, use_cache: bool) -> pandas.DataFrame:
    """Run already-rendered, already-guarded SQL with caching, the result guard and the log."""
    digest = sql_digest(rendered_sql)
    cache_path = CACHE_ROOT / f"{digest}.csv"
    if use_cache and cache_path.is_file():
        frame = pandas.read_csv(cache_path)
        _append_log(source=source, digest=digest, rows=len(frame), seconds=0.0, status="cached")
        return frame
    started = time.monotonic()
    rows: list[dict[str, object]] = []
    try:
        rows = get_client().query(rendered_sql)
        guard.check_result_size(len(rows))
    except PipelineError as error:
        seconds = time.monotonic() - started
        _append_log(source=source, digest=digest, rows=len(rows), seconds=seconds,
                    status="error", error=str(error))
        raise
    seconds = time.monotonic() - started
    frame = pandas.DataFrame(rows)
    # Snowflake upper-cases unquoted identifiers; every output contract uses lowercase names.
    frame.columns = [str(column).lower() for column in frame.columns]
    if use_cache:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(cache_path, index=False)
    _append_log(source=source, digest=digest, rows=len(frame), seconds=seconds, status="ok")
    return frame


def sql_digest(rendered_sql: str) -> str:
    """Full sha1 of the rendered SQL: the cache key; its first 12 chars go to the log."""
    return hashlib.sha1(rendered_sql.encode("utf-8")).hexdigest()


def resolve_sql_path(argument: str) -> Path:
    """Accept a path relative to the repo root, to sql/, or absolute."""
    candidate = Path(argument)
    for path in (candidate, REPO_ROOT / candidate, SQL_ROOT / candidate):
        if path.is_file():
            return path.resolve()
    raise TemplateError([f"SQL file not found: {argument} (looked in repo root and sql/)"])


def default_output_path(sql_path: Path) -> Path:
    """output/<path under sql/ without .sql>.csv; files outside sql/ use their stem."""
    if sql_path.is_relative_to(SQL_ROOT):
        relative = sql_path.relative_to(SQL_ROOT).with_suffix(".csv")
    else:
        relative = Path(sql_path.stem + ".csv")
    return OUTPUT_ROOT / relative


def parse_params(pairs: list[str]) -> dict[str, str]:
    """--param k=v pairs into a dict; values are validated by the template renderer."""
    params: dict[str, str] = {}
    for pair in pairs:
        key, separator, value = pair.partition("=")
        if not separator or not key.strip():
            raise TemplateError([f"--param must look like name=value, got {pair!r}"])
        params[key.strip()] = value
    return params


def main(argv: list[str] | None = None) -> int:
    """CLI entry point; returns the process exit code."""
    arguments = _parser().parse_args(argv)
    try:
        params = parse_params(arguments.param)
        if arguments.sql is not None:
            source = "inline"
            rendered = render_sql(arguments.sql, params=params)
            out_path = Path(arguments.out) if arguments.out else None
        else:
            sql_path = resolve_sql_path(arguments.file)
            source = _source_label(sql_path)
            rendered = render_file(sql_path, params=params)
            out_path = Path(arguments.out) if arguments.out else default_output_path(sql_path)
        if arguments.dry_run:
            guard.check_sql(rendered)
            print(rendered)
            print(f"-- dry run: guard passed, sha1 {sql_digest(rendered)[:12]}, no query sent")
            return 0
        check_and_log(rendered, source=source)
        started = time.monotonic()
        frame = execute(rendered, source=source, use_cache=arguments.cache)
        seconds = time.monotonic() - started
    except PipelineError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    if out_path is not None:
        out_path = out_path if out_path.is_absolute() else REPO_ROOT / out_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(out_path, index=False)
    print(f"rows: {len(frame)}")
    print(f"seconds: {seconds:.2f}")
    print(f"output: {_display_path(out_path) if out_path else '(stdout preview only)'}")
    if not frame.empty:
        print(frame.head(PREVIEW_ROWS).to_string(index=False))
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m pipeline.query", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("file", nargs="?", help="SQL file, relative to the repo root or sql/")
    target.add_argument("--sql", help="inline SQL instead of a file")
    parser.add_argument("--out", help="CSV output path (default: output/<sql path>.csv)")
    parser.add_argument("--param", action="append", default=[], metavar="NAME=VALUE",
                        help="value for {{PARAM.NAME}}; repeatable")
    parser.add_argument("--cache", action="store_true",
                        help="reuse cache/<sha1>.csv when present, and write it after a run")
    parser.add_argument("--dry-run", action="store_true",
                        help="render and guard only; print the SQL, send nothing")
    return parser


def _source_label(sql_path: Path) -> str:
    if sql_path.is_relative_to(SQL_ROOT):
        return sql_path.relative_to(SQL_ROOT).as_posix()
    return _display_path(sql_path)


def _display_path(path: Path) -> str:
    return path.relative_to(REPO_ROOT).as_posix() if path.is_relative_to(REPO_ROOT) else str(path)


def _archive_sql(rendered_sql: str) -> None:
    """Keep the exact rendered SQL behind every logged query (SQL only, never results)."""
    SQL_ARCHIVE.mkdir(parents=True, exist_ok=True)
    archive_path = SQL_ARCHIVE / f"{sql_digest(rendered_sql)[:12]}.sql"
    if not archive_path.is_file():
        archive_path.write_text(rendered_sql, encoding="utf-8")


def _append_log(
    *, source: str, digest: str, rows: int, seconds: float, status: str, error: str = ""
) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    is_new = not LOG_PATH.is_file()
    with LOG_PATH.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if is_new:
            writer.writerow(LOG_HEADER)
        writer.writerow([
            datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            os.environ.get(AGENT_ENV, "supervisor"),
            source,
            digest[:12],
            rows,
            f"{seconds:.2f}",
            status,
            " ".join(error.split())[:200],
        ])


if __name__ == "__main__":
    sys.exit(main())
