# Handoff: models phase (A, B, C), then final deliverables

Written by the supervisor session at 16:25 BRT (2:33 on the clock), because it is reaching its usage
limit. You are the new supervisor. Read this file, then `START_HERE.md` (rules of the repo) and the
Telescope company profile (loaded by the hooks). Everything below is state, not history.

## Hard limits (do not cross)

| Clock | BRT | What |
|---|---|---|
| 0:00 | 13:52:16 | challenge started (logs/clock.md) |
| 3:45 | 17:37 | README final + commit proposed to the developer |
| 3:50 | 17:42 | **last warehouse query** (developer's rule) |
| 4:00 | 17:52 | hard stop, no exceptions |

The developer's instruction: "run the three models; if the 4-hour limit comes we stop and keep what we
have." Keep what you have = every finished model is written to files and the notebook; an unfinished
one becomes a "next step" in the README. **Never let a model run block the README.**

Recommended timebox: C by 16:50, B by 17:15 (its warehouse query before 17:00), A only if B is done
before 17:10, README + docs/HOW_IT_WAS_BUILT.md from 17:15, clock end + commit proposal by 17:37.

## State at handoff

- Pipeline complete and validated. Last full `run_all` 15:48-15:50 BRT; last warehouse query
  15:50:07 BRT. Outputs in `output/` are final unless a model changes nothing in them (they should not).
- Ranking: 424 ranked markets, 15 watchlist, 4 too new. Top 5: AI Legal Assistant 84.1, LLMOps 82.0,
  AEO 79.2, Workload Automation 75.8, Threat Intelligence 74.4. Bands: ranks 1-10 core, 11-15 bubble.
- Tests: `uv run pytest -q` -> 132 passed, 17 skipped (the fake-warehouse column test is skipped on purpose).
- Notebook: generated from `tools/build_notebook.py` + `tools/notebook_text.py` + `tools/notebook_code.py`.
  **Never edit walkthrough.ipynb by hand**: `tests/test_report.py::test_committed_notebook_is_current`
  pins it to the generator. `make notebook` regenerates, executes and exports `output/walkthrough.html`
  (code hidden). It has 8 charts, 0 errors, and a reader-first structure (sections 1-8 + appendix).
- Commits: 485df7e (on-clock pipeline), a785f64 (phase 2). Everything after a785f64 is uncommitted
  (G2 = 100, Pepper match check, notebook v2-v4, this file) unless the developer approved the
  checkpoint commit proposed at handoff; check `git log -1`.
- Decisions so far, with reasons and top-15 overlaps: `logs/agent_runs.md` (append to it at every step).

## Rules that bite (from the profile; the developer explains every number in the walkthrough)

- Open every working turn with exactly:
  `[router] intent=data-take-home risk=low autonomy=A2 loaded=profile:telescope agent=<agents or none>`
- Warehouse only through `PIPELINE_AGENT=<name> uv run python -m pipeline.query <file.sql> --out <csv>`.
  Aggregate to market level in the warehouse; the guard rejects scans; never work around it.
  Placeholders from `pipeline/config.py` (`{{G2_REVIEW.SUBMITTED_DATE}}`, `{{CONST.MIN_N}}`...);
  includes via `-- @include foundation/market_reviews.sql`. Every SQL file starts with the 5-line
  header (Signals / Question / Method / Assumes / Rejected).
- Every git write needs the developer's approval, one at a time. Propose Conventional Commit messages; never push.
- No hand edits of outputs; logic only in SQL and pipeline/review code. Log every change in agent_runs.md.
- Model budget: opus for you; any subagent on sonnet.
- Dependencies: **scikit-learn and scipy are not installed** (numpy + pandas are). Either ask the developer
  to approve `uv add --group models scikit-learn` (state why), or use the numpy-only versions below.

## Why these models (what to say in the walkthrough)

The ranking is a transparent scoring of Telescope's thesis. Its weak point: the weights are our
judgment, and there is no label of "markets that turned out right", so nothing was fitted or validated.
The three models make the ranking defend itself with data, in increasing order of strength:
C removes the dependence on our exact weights; B tests the core demand assumption out of time; A
learns weights from a proxy outcome. The developer's background is time-series modelling (a 4D CNN on
satellite image time series), so B's out-of-time validation is the part to frame carefully.

---

## C. Monte Carlo over the weights (SMAA) - offline, ~15 min, do first

**Question:** how likely is each market to be in the top 15 if we do not trust our weights?

- New file `review/weights_montecarlo.py` (pattern: `review/missing_pillar_test.py`). Offline only.
- Load `inputs = load_inputs(REPO/"output")`, `result = score_markets(...)`. Take the qualified
  markets' pillar scores for the 6 scored pillars (`[p for p, w in config.WEIGHTS.items() if w > 0]`;
  leadership is weight 0 and stays out).
- Vectorised, do NOT call score_markets 10,000 times: P = pillar matrix (n x 6), M = notna mask.
  For weight samples W (k x 6): totals = (P.fillna(0) @ W.T) / (M @ W.T)  (same renormalisation as
  `scoring.weighted_total`). Rank per sample (descending), ties by market_id as `rank_totals` does.
- Two samplers, 10,000 draws each (seed 42):
  1. **Any weighting:** Dirichlet(alpha = 1 for every pillar) - flat over all weight vectors.
  2. **Near our judgment:** Dirichlet(alpha = 20 * w / sum(w)) - centred on our weights, with noise.
- Per market: P(top 15), P(top 5), median rank, 5th-95th percentile rank. Write
  `output/review/weights_montecarlo.csv` (market-level, safe to commit).
- Sanity check: with alpha huge (e.g. 1e6 * w) the top 15 must equal today's top 15.
- Notebook: add a code cell + markdown in section 7 ("How much does the list move...") showing a bar
  chart of P(top 15) for the 25 most likely markets under both samplers; one sentence on how to read it.
  Add to `tools/notebook_code.py` / `tools/notebook_text.py`, insert in `CELLS` in
  `tools/build_notebook.py`, then `make notebook` and `uv run pytest -q`.
- Log in agent_runs.md: the top 10 by P(top 15) under each sampler, and which current top-15 markets
  fall below 50%.

## B. Out-of-time test of the demand signal (time series) - needs ONE query before 17:00, ~40 min

**Question:** does a market's review growth in one year predict its growth the next year? Pull (P1/P2)
is 20% of the score and the G5 gate; this checks that assumption out of time, and fits a small forecaster.

1. **SQL** `sql/review/review_growth_history.sql` (copy the include pattern of
   `sql/checks/campaign_exposure.sql`): `-- @include foundation/leaves.sql` and
   `-- @include foundation/market_reviews.sql`. `market_reviews` keeps every date (window_name is null
   outside recent/prior), so bucket on `review_date`:
   - W0 2022-10-01..2023-09-30, W1 2023-10-01..2024-09-30, W2 2024-10-01..2025-09-30, W3 2025-10-01..2026-09-30
     (W2 = prior, W3 = recent in the pipeline). Hard-code these dates in the SQL with a comment, or add
     WINDOW entries to config only if trivial.
   - Per market_id: weighted reviews per window (SUM(weight)), distinct products reviewed per window,
     products whose first review falls in the window. One row per market (~2,400 rows, 13 columns).
   - Run: `PIPELINE_AGENT=demand-forecast uv run python -m pipeline.query sql/review/review_growth_history.sql --out output/review/review_growth_history.csv`
     (dry-run first with `--dry-run`).
2. **Model** `review/demand_forecast.py`, offline on that CSV:
   - Keep non-excluded markets with >= 50 weighted reviews in each of W0-W2 (state the count).
   - Growth g_t = log((R_t + 20*G_t) / (R_{t-1} + 20)) - log(G_t)  where G_t = G2-wide ratio R_t/R_{t-1}
     summed over markets (same shrinkage idea as P1; relative to G2).
   - **Persistence:** Spearman(g_2, g_3) and Spearman(g_1, g_2) (pandas `.corr(method="spearman")`).
   - **Forecaster, out-of-time:** train on features at t=1 -> target g_2; test on features at t=2 ->
     target g_3. Features: g_t, g_{t-1}, log volume R_t, new-product share at t, products at t.
     Models: (i) persistence baseline (predict g_{t+1} = g_t), (ii) ridge regression (numpy closed form
     on standardised features, lambda 1.0), (iii) gradient boosting only if scikit-learn was approved.
   - Metrics on the test year: Spearman(pred, actual), RMSE vs the baseline, and **top-decile hit rate**
     (share of the predicted top 10% that land in the actual top 10%). Also: of today's top 15, how many
     had above-median g_2 (did their growth already show a year earlier?).
   - Outputs: `output/review/demand_forecast.csv` (per market: actual, predicted) and
     `output/review/demand_forecast.md` (numbers + one paragraph of interpretation).
3. **Notebook:** section 7, one chart (predicted vs actual growth on the test year, today's top 15
   highlighted) + the persistence numbers. **Do not feed the forecast into the score** at this stage
   (no time to re-review it); present it as validation of the pull pillar.
4. Interpretation guide: high persistence (rho > 0.4) supports scoring on past growth; near zero means
   pull is noisy and its 0.20 weight should be questioned in the README.

## A. Backtest with a proxy label (supervised) - only if B is done before 17:10; otherwise README "next step"

**Question:** if we had scored markets in Sep 2024, would the high scorers have attracted more
early-stage venture activity in the next two years? Learn the weights from that.

- **Label (proxy):** per market, early-stage rounds (pre_seed, seed, angel, series_a) announced
  2024-10-01..2026-09-30 among the market's vendors, per active product (same bridge as
  `sql/signals/capital/early_rounds.sql`: vendor_company -> COMPANY_FUNDING.CB_UUID -> CB_FUNDING_ROUNDS).
  Alternative label: count of vendors founded 2023+ that got a first review in W2-W3.
- **Features as of 2024-09-30 only** (no leakage): G2 review growth W1->W2 (from B's CSV), top-3 share in
  W1-W2, new-product share W1-W2, early rounds 2022-10..2024-09 per product, parent-level exits before
  2024-10. **Excluded:** every Harmonic snapshot field (headcount and traffic growth are as of 2026 and
  would leak), Revelio.
- **Model:** ridge / logistic regression (numpy) and, if approved, gradient boosting; cross-validation
  grouped by parent category (siblings share exits and vendors). Report: Spearman between our
  hand-weighted score (recomputed on the 2024 features) and the label; the learned coefficients vs our
  weights; out-of-fold Spearman of the model.
- **Caveats to state:** the label is a proxy for "a good market"; one label window only, so no true
  out-of-time test; venture activity is partly what we are trying to anticipate (reflexive).
- If not built: write exactly this spec as the first "with more time" item in the README.

---

## Then the deliverables (must exist by 17:37)

1. `README.md` (~1 page, the brief asks for it): how a market is defined and qualified, how the ranking
   works, what was deliberately left out, what we would do next (A/B/C status), what surprised / blocked
   / misled us, setup + `make run-all`, `make notebook`. Add a short **"What the review changed"**
   section (source: notebook section 7 table, agent_runs.md). Material: `tools/notebook_text.py`
   (APPROACH, PILLARS, LIMITATIONS), `output/synthesis.md` (stale on numbers; do not copy numbers from it),
   `output/review/methodology.md`, `output/review/face_validity.md`.
2. `docs/HOW_IT_WAS_BUILT.md` from `logs/agent_runs.md`: the team (agents, models, what each produced),
   which decisions were human (developer: go, G2 = 100, commit choices, aggregates-only output, missing-
   pillar test request, Pepper flag, this models phase), the guardrails (runner guard, query log,
   no row-level data in git, read-every-SQL-before-merge, every change re-run with top-15 overlap).
3. `logs/clock.md`: fill "3:00 feature freeze" (the developer's freeze was 2:45 = 16:37), "3:45 README
   final and committed" and "End (last warehouse query)" with the actual time from `logs/query_log.csv`.
4. Final checks: `uv run pytest -q`, `make notebook`, `git status`. Propose ONE commit to the developer, e.g.
   `docs: add README, build notes and model checks` (body: what each model showed). Row-level files
   stay git-ignored (see .gitignore); `output/review/*.csv` written by A/B/C are market-level and fine.

## Where things are

| What | Where |
|---|---|
| Rules of the repo | START_HERE.md, company profile (hooks), briefs/_common.md |
| Every decision + overlaps | logs/agent_runs.md |
| Scoring / gates / weights | pipeline/scoring.py, pipeline/config.py |
| Report | output/report.md (pipeline/report*.py) |
| Reviews | output/review/methodology.md, output/review/face_validity.md, review/ scripts |
| Offline test helpers | review/compare_top15.py, review/missing_pillar_test.py, review/methodology/q*.py |
| Notebook source | tools/build_notebook.py, tools/notebook_text.py, tools/notebook_code.py |
