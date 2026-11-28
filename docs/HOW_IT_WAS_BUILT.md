# How it was built

Source: `logs/agent_runs.md` (written at every launch and return), `logs/clock.md`, `logs/query_log.csv`.

## Setup before the clock

- A Telescope company profile for EngineOS (routing, warehouse rules, auditability, git rules), loaded by hooks for this repo.
- Market design and contracts frozen before the clock; a critic agent reviewed them
  (6 serious and 4 minor findings applied).
- One brief per agent so each agent has one question, one folder and the audit header for its SQL.
- Built offline before the challenge: runner, guard, MCP client, scoring, report, notebook, a local fake warehouse (tests only, never used for results).

## The team

| Agent | Model | Wave | Produced | Status |
|---|---|---|---|---|
| discovery-g2 | sonnet | 0 | confirmed G2 columns (`output/discovery/g2.md`) | OK |
| discovery-companies | sonnet | 0 | Harmonic columns; found no highlights or leadership columns | DEGRADED (null shares not measured, scan barred) |
| discovery-crunchbase | sonnet | 0 | nested id and money column paths | DEGRADED (Revelio schema rejected by the guard, not bypassed) |
| supervisor | opus | 1 | foundation SQL, G2-only safety-net ranking | OK |
| demand | sonnet | 2 | 5 SQL files, 12 signals | OK |
| company | sonnet | 2 | young-vendor, vendor-mix signals (L1 null by design) | OK |
| capital | sonnet | 2 | exits, early rounds, leader titles | OK |
| revelio | sonnet | 3 | young-vendor churn (26 of 30 markets valued) | OK (its 432 hard-coded domain pairs were rejected and rewritten) |
| synthesizer | opus | 3 | a synthesis of tensions and proposals | OK, all 3 proposals accepted; numbers later stale |
| critic | opus (read-only) | 4 | 4 serious and 5 minor findings | DEGRADED, no blocking finding |
| methodology-reviewer | opus (critic, read-only, offline) | review | 30 sensitivity variants, 8 findings | OK |
| face-validity | sonnet | review | mature-market check, top-20 coverage, funded "young" vendors | OK |
| supervisor 2 (handoff) | opus | models | model B (time series, out of time) and its one query; notebook and README integration | OK |
| model-C-weights | sonnet | models | Monte Carlo over weights, offline (dropped with the hand weights) | OK, sanity check passed |
| model-A-backtest | sonnet | models | proxy-label backtest and its query (`review/backtest.py`) | OK (3 SQL compile failures before the run) |
| docs-writer | sonnet | models | README and this file, from the logs | OK |
| supervisor 2 | opus | learned ranking | `sql/model/current_features.sql` and `review/model_ranking.py` (ridge, grouped CV, bootstrap) | OK |
| docs-writer, notebook-writer | sonnet | learned ranking | notebook and README rewritten from the approved narrative | OK |

Query counts per agent are in `logs/query_log.csv`: 201 queries by 12 agents (189 ok, 12 errors); the last one, at 16:40 BRT, built the current-feature table for the learned ranking.

## Decisions that were the developer's

- Start of the clock ("go", 13:52:16 BRT) and the 4-hour stop; model budget (opus for the supervisor, sonnet for workers).
- Outputs are market-level aggregates only; row-level files are git-ignored.
- Relaxing the guard for Revelio column metadata only; delegating the vendor-solicited rule to the supervisor.
- G2 gate = 100 (the contract rule), after the supervisor found 150 kept only 42% of markets.
- The missing-pillar test, the Pepper match flag, and the notebook readability requests.
- The models phase (three model checks), and every git commit, one at a time.
- The final phase: after the model checks, the developer asked for learned weights instead of hand-set ones and approved a one-paragraph narrative; the notebook and README were rewritten around it. The hand-weighted pillar score is kept only as history.

## Guardrails

- Every query goes through the runner guard (no writes, no scans of large tables); a rejection is never worked around.
- Query log with agent name plus the exact SQL archived in `logs/sql/`.
- No row-level data in git; the token only in `.env`.
- The supervisor read every agent SQL file before merging.
- Every change re-run end to end, with top-15 overlap logged in `logs/agent_runs.md`.
- No hand edits of outputs; logic only in SQL and pipeline code. The notebook is generated, and a test pins it to its generator.

## Timeline (BRT)

| Time | Event |
|---|---|
| 13:52 | go; wave 0 launched |
| 13:56 | schema confirmed, `config.py` patched |
| 14:01 | first full run (G2-only safety net), 1,946 markets |
| about 14:03-14:22 | waves 2 and 3 (demand, company, capital, revelio, synthesizer); critic after |
| later | developer-approved commit 485df7e; methodology and face-validity reviews; phase 2 changes; commit a785f64 |
| 15:50 | G2 = 100 final run; last warehouse query 15:50:07 |
| 16:25 | handoff to a new supervisor session (usage limit); models phase |
| 16:28-16:31 | models A, B, C run in parallel (two sonnet agents + supervisor); last warehouse query 16:30:48 |
| 16:39-16:50 | learned-weights ranking built (last warehouse query 16:40:00, `current_features.sql`); one-paragraph narrative approved; notebook and README rewritten from it |
| 16:55-17:20 | notebook rebuilt as a full walkthrough with executed code; consistency pass across the package (gates-only scoring output, forecast keyed on the model's top 15); commit `cea26e7` at 17:20 |
| 17:24-17:36 | packaging: offline run instructions, push to the private repo, process scaffolding removed (`f149b2f`, 17:32), then this timeline corrected in the final commit |
| 17:53 | end of the 4-hour window (first warehouse query 13:53:37) |

The developer asked for the three model checks (C weights, B time series, A backtest) after reading the first notebook; the handoff to a
second supervisor session happened because the first account reached its usage limit. Both sessions ran under the same EngineOS company profile.

## What went wrong, and was caught

- **Proxy returned the first page only** (6,552 of 13,166 rows): the client now pages and refuses partial results.
- **Snowflake rejected a correlated EXISTS** in `leaves.sql`; rewritten as a derived table. `PARENTRY` was an id path, not names.
- **Seller filter too broad** (`%seller%` also dropped organic reviews): found on review of the demand SQL, fixed in two files.
- **Hard-coded domain pairs** in the Revelio SQL, not reproducible: rewritten to take a parameter built in `run_all`.
- **A transient `IncompleteRead`** mid-run: the client now retries it once.
- **Growth ratios up to 311x** from a one-review base: shrinkage plus "too new" status.
- **G2 gate left at 150** instead of the contract rule: caught while writing the notebook.
- **A first notebook claim** ("ranks 1-10 stable under every change") corrected to what the sensitivity chart shows.
- **Hand edits to the notebook** broke its generator test; all cells now live in `tools/`.
- **Rejected proposals:** leaf-level exits (capital agent), the funded cap on every young signal (variant A), flagging old large vendors by hand (Pepper stays a flag).
