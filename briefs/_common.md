# Common rules (prepended to every on-clock brief)

You are one agent in a timeboxed team working in the repo at
/Users/sergiolemoshermsdorff/Documents/telescope-take-home (Python 3.12 via uv; run
everything with `uv run ...` from the repo root).

Warehouse rules, no exceptions:
- Query only through the runner:
  - `uv run python -m pipeline.query <sql file> [--out <csv>] [--param k=v]`
  - `uv run python -m pipeline.query --sql "<inline SQL>"`
  - Never call an MCP tool directly. Never use curl or any other HTTP client.
- Use placeholders from pipeline/config.py (`{{G2_REVIEW}}`, `{{G2_REVIEW.SUBMITTED_DATE}}`,
  `{{WINDOW.RECENT_START}}`, `{{CONST.MIN_N}}`). Never hard-code table or column names.
  If a name is wrong, report it; only the supervisor edits config.py.
- Aggregate to market (category) level inside the warehouse. The guard rejects scans of the
  large tables. If it rejects you, rewrite the query; never try to get around it.
- Keep results small. Preview with `LIMIT` while developing.

Audit rules (the developer must be able to explain every number in a 45-minute review):
- Prefix every runner command with your agent name:
  `PIPELINE_AGENT=<your name> uv run python -m pipeline.query ...`. The log records who
  ran what, and logs/sql/ keeps the exact SQL behind each query.
- One SQL file per signal group, at most ~100 lines, with readable CTE names. Every file
  starts with this header:
  ```
  -- Signals:   <registry ids this file produces>
  -- Question:  <the plain-English question it answers>
  -- Method:    <2-3 lines: how, including windows, weights and filters>
  -- Assumes:   <what must be true in the data for this to be right>
  -- Rejected:  <one alternative you considered and why not>
  ```
- Every SQL file in your sql/signals/<pillar>/ folder returns long-format rows
  (`market_id, signal_id, value, n_basis, note`). The company agent's `vendors.sql` is the
  one exception (vendor detail). Build your pillar file with
  `PIPELINE_AGENT=<name> uv run python -m pipeline.run_all --pillar <pillar>`, which runs
  every file in your folder and writes output/signals/<pillar>.csv. Never write that CSV by hand.
- All logic lives in SQL files (plus the shared pipeline code). No one-off pandas or manual
  edits to output files. Every output must be reproducible by re-running your SQL.
- Your notes file has a `## Decisions` section. Each line: the decision, why, and the
  number that supports it (e.g. "Used 1/k attribution: REVIEW_FOR_CATEGORIES is 62% empty").

Team rules:
- Write only your own files (listed in your brief). Read anything.
- No git commands. No edits to contracts/, pipeline/, sql/foundation/ or README.md.
- Definitions are frozen in contracts/definitions.md. If the data shows a definition
  doesn't fit, keep it, and propose the change in your return with numbers.
- Never invent a value. Null with a note beats a guess.
- Time box: your brief states when to stop. At the stop time, write what you have and return.

Return format (under 350 words):
- `status`: OK | DEGRADED | BLOCKED
- `ran`: SQL files and row counts
- `outputs`: paths written
- `data_problems`: each with a number (e.g. "34% of reviews have empty REVIEW_FOR_CATEGORIES")
- `proposed_changes`: definition or config changes, with evidence
- `out_of_scope`: anything you needed but don't own
