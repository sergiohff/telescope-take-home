# Launch sheet (on-clock)

Each brief is pasted into one Agent call with `briefs/_common.md` prepended.

| Clock | Wave | Agents (one message, in parallel) | Agent type / model |
|---|---|---|---|
| 0:00 | 0 | discovery g2, discovery companies, discovery crunchbase | general-purpose / sonnet |
| 0:15 | - | supervisor patches pipeline/config.py from output/discovery/*.md | main session |
| 0:15 | 1 | supervisor: sql/foundation, funnel, G2-only v0 ranking | main session |
| 0:45 | 2 | demand, company, capital | general-purpose / sonnet |
| 2:15 | 3 | synthesizer, revelio | general-purpose / opus, general-purpose / sonnet |
| 2:45 | 4 | critic | critic |
| 3:00 | - | supervisor: fixes, final run, notebook, README | main session |

## Before launching wave 2
- [ ] output/foundation/markets.csv, output/foundation/funnel.csv and output/run_meta.json exist
- [ ] the G2-only v0 ranked CSV exists (the safety net)
- [ ] sql/foundation/ includes run under `--dry-run` and once for real

## Supervisor time budget per wave
Merge each return as it arrives. Validate it, check the notes, and re-run
`uv run python -m pipeline.score`. Don't wait for the whole wave before looking at results.
