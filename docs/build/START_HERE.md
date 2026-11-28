# Handoff: Telescope take-home, ready to start the clock

> **ON THE CLOCK (started 13:52:16 BRT). Current state and next steps: read `HANDOFF_MODELS.md` first.**
> The sections below describe the pre-clock state and the rules; the rules still apply.

You are the supervisor session for a timeboxed (under 4 hours) data take-home. The Telescope
company profile (EngineOS, loaded by the hooks for this repo) holds the operating rules:
routing, waves, warehouse rules, auditability, git. Follow it. This file is the state.

## Objective
Rank early-stage B2B SaaS markets from Telescope's Snowflake warehouse, reached through an
MCP proxy. Deliver: runnable code, a ~1-page README, and a ranked shortlist with signals.
Then a 45-minute walkthrough where the developer explains every number and every agent's work.
The brief is at /Users/sergiolemoshermsdorff/Downloads/Technical_Take_Home.md. Read lines
1-44 and 63-80 only; lines 45-61 hold the credential. Never copy it.

## State (commit 35b32d5 on main, plus this file and the .env URL support)
- Gate: pre-clock, everything built. Risk low. No warehouse contact has happened yet.
- **Built and tested** (137 offline tests pass; a full dry run against tools/fake_mcp
  reproduced the planted patterns):
  - pipeline/: client, guard, runner, query log, scoring, report, run_all
  - sql/foundation/: markets, review attribution, vendor-to-company mapping, the G2-only safety net
  - walkthrough.ipynb
- Design and rules:
  - contracts/: frozen definitions, signal registry, layout and waves
  - prep/market-design.md: the reasoning
  - prep/schema-reference.md: column guesses from public docs
- Team: briefs/ holds one ready-to-paste brief per on-clock agent; briefs/README.md is the launch sheet.
- Explainability:
  - docs/ARCHITECTURE.md explains every file.
  - logs/agent_runs.md is the run log (append to it).
  - logs/clock.md holds the checkpoints (fill it in).

## Decisions already made (don't reopen)
- Market = cleaned G2 leaf category. Reviews attributed 1/k across a product's leaves.
  Vendor-sourced reviews are excluded.
- Five gates, plus a watchlist for markets that fail only the size gates and are growing fast.
- Percentile scoring. Whitespace = the re-ranked better of fragmentation vs complacency.
- Weights: whitespace .25, pull .20, emerging .20, exit .15, talent .10, buyer .05, leadership .05.
- Exits are measured at the parent category. min_n = 5. Nulls are shown, never estimated.
- Agents query only through the runner, with `PIPELINE_AGENT=<name>`. Every SQL file
  carries the audit header.
- No MCP server is registered in Claude Code. The runner talks to the proxy directly, so
  the clock starts at the first runner query.

## Known gotchas
- The runner lowercases column names (Snowflake upper-cases unquoted identifiers).
- The guard rejects the Snowflake GET() function; use `col:path` or GET_PATH.
- Crunchbase columns are lowercase and must be double-quoted. Dates may be `{precision, value}` variants.
- Two companies can share a rank-1 domain. vendor_company.sql keeps one match per product.
- Models (usage limit of this account): supervisor, synthesizer and critic on opus;
  discovery, pillar and Revelio agents on sonnet. A sonnet unit that FAILS twice is re-run once on opus.
- tools/fake_mcp is for pre-clock testing only. Never use its output for results.

## Starting the clock (only when the developer says "go")
1. Check `.env` exists, without printing it: `test -f .env && grep -c MCP_BEARER_TOKEN .env`.
   It must hold MCP_BEARER_TOKEN and PIPELINE_MCP_URL.
2. Write the start time (BRT) in logs/clock.md.
3. Launch wave 0 per briefs/README.md: 3 discovery agents in ONE message, each with
   briefs/_common.md + briefs/wave0-discovery.md and its SOURCE.
4. Patch pipeline/config.py from output/discovery/*.md. Then run
   `uv run python -m pipeline.run_all`. That's the G2-only safety net; checkpoint 1:30 at the latest.
5. Continue with waves 2-4 per briefs/README.md. At every launch and return, append to logs/agent_runs.md.
6. 3:00 feature freeze. 3:30 docs/HOW_IT_WAS_BUILT.md. 3:45 final README and a commit
   (with the developer's approval). 4:00: queries stop.
