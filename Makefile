.PHONY: all rank setup fake foundation v0 validate score notebook run-all test clean-cache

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

score:            ## scope gates only (output/foundation/gates.csv); the ranking is `make rank`
	uv run python -m pipeline.run_all --score-only

notebook:         ## regenerate walkthrough.ipynb from tools/, execute it, export output/walkthrough.html
	uv run python -m tools.build_notebook
	uv run jupyter nbconvert --to notebook --execute --inplace walkthrough.ipynb
	uv run jupyter nbconvert --to html --output-dir output --output walkthrough walkthrough.ipynb

run-all:          ## the whole pipeline from SQL to report
	uv run python -m pipeline.run_all

test:
	uv run pytest -q

clean-cache:      ## delete cached warehouse aggregates
	rm -rf cache/

rank:             ## learned ranking: 3 aggregated queries, then the offline models (output/model, output/review)
	PIPELINE_AGENT=model-ranking uv run python -m pipeline.query sql/review/review_growth_history.sql --out output/review/review_growth_history.csv
	PIPELINE_AGENT=model-ranking uv run python -m pipeline.query sql/review/backtest_labels.sql --out output/review/backtest_labels.csv
	PIPELINE_AGENT=model-ranking uv run python -m pipeline.query sql/model/current_features.sql --out output/model/current_features.csv
	uv run python review/backtest.py
	uv run python review/demand_forecast.py
	uv run python review/model_ranking.py

all: run-all rank notebook  ## everything, from SQL to the notebook
