.PHONY: setup fake foundation v0 validate score notebook run-all test clean-cache

setup:            ## install the environment
	uv sync

fake:             ## start the local fake warehouse on :8765 (pre-clock testing only)
	uv run python -m tools.fake_mcp --port 8765

foundation:       ## market list and gate inputs
	uv run python -m pipeline.query sql/foundation/markets.sql --out output/foundation/markets.csv

v0:               ## G2-only safety-net signals
	uv run python -m pipeline.query sql/foundation/v0_demand_core.sql --out output/signals/demand.csv

validate:         ## check every signal file against the registry
	uv run python -m pipeline.validate

score:            ## gates, scores, robustness, shortlist, report
	uv run python -m pipeline.score

notebook:         ## re-execute the walkthrough notebook in place
	uv run jupyter nbconvert --to notebook --execute --inplace walkthrough.ipynb

run-all:          ## the whole pipeline from SQL to report
	uv run python -m pipeline.run_all

test:
	uv run pytest -q

clean-cache:      ## delete cached warehouse aggregates
	rm -rf cache/
