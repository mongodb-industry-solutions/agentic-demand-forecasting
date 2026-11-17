# Data

## Rossmann Store Sales

Source: [Kaggle — Rossmann Store Sales](https://www.kaggle.com/c/rossmann-store-sales)

Daily sales history for 1,115 Rossmann stores (Jan 1 2013 – Jul 31 2015), plus store metadata
including competitor opening dates.

| File | Contents |
|---|---|
| `train.csv` | Store, DayOfWeek, Date, Sales, Customers, Open, Promo, StateHoliday, SchoolHoliday |
| `store.csv` | Store, StoreType, Assortment, CompetitionDistance, CompetitionOpenSinceMonth/Year, Promo2 fields |

### Download

1. Accept the competition rules on Kaggle (required before downloading).
2. Download `train.csv` and `store.csv` via the browser, or with the Kaggle CLI:
   ```bash
   kaggle competitions download -c rossmann-store-sales
   ```
3. Place both files in `backend/data/raw/`.

### Licensing

The dataset is distributed under Kaggle competition rules, which restrict redistribution.

- `raw/` and `outputs/` are gitignored and dockerignored. Never commit or ship raw data.
- Only small, aggregated, reviewed outputs may be committed.

## Baseline forecast (MFG-735)

Blind baseline for the selected stores: simple exponential smoothing trained on pre-event weeks
only, held flat across the post-event period. From `backend/`:

```bash
uv run --group analysis python -m scripts.baseline_forecast
```

Writes `outputs/baseline_results.json` (gitignored; contains weekly actuals from the dataset).

### Metrics

Each store is scored with RMSE (error in sales units) and MAPE (error as % of actual sales):

- **Main number:** all post-event weeks.
- **Supplementary number (`normal_weeks`):** the same RMSE/MAPE, but only on post-event weeks with
  the store's usual number of open days (the most common `OpenDays` value, 6 for these stores).
  This excludes weeks distorted by holidays or closures, so it shows how well the baseline does
  when nothing unusual happens.

The script prints both; the JSON holds them under `rmse`/`mape` and `normal_weeks`.

Run it with `python -m` via `uv` as shown; calling `python scripts/baseline_forecast.py` directly
fails with `ModuleNotFoundError: No module named 'analysis'`.

## Agentic forecast (MFG-744)

A LangGraph workflow per store: `sense → (event? forecast : end)`, checkpointed to MongoDB.

- **sense:** looks up the store's competitor opening in `store.csv` (a metadata lookup, not detection
  from the sales series) and writes `event_flag` and `event_date` into the graph state.
- **forecast:** runs only when an event was flagged. Same SES as the baseline (alpha and starting level
  from pre-event weeks), but expanding-window: each post-event week is forecast one step ahead from
  earlier weeks only, then the level is updated with that week's actual.
- Nodes call their tools directly; no LLM decides routing or tool use.

Needs `MONGODB_URI` and `DATABASE_NAME` in `backend/.env` (see `.env.example`). From `backend/`:

```bash
uv run --group analysis --group agentic python -m scripts.agentic_forecast [--stores 882 685]
uv run --group analysis python -m scripts.compare_pipelines
```

Writes `outputs/agentic_results.json` (same format as the baseline, tagged `"pipeline": "agentic"`;
gitignored). Stores without an event end after `sense` and are left out of the file. Each run uses a
fresh MongoDB thread per store (`store-<id>-<timestamp>`) in the `agentic_checkpoints` collections, and
the script reads the state back through a new connection to confirm it persisted.

### Baseline vs agentic

RMSE in sales units; MAPE in %. Both pipelines are scored on the same post-event weeks.

| Store | Scope | Weeks | Baseline RMSE | Agentic RMSE | Baseline MAPE | Agentic MAPE |
|---|---|---|---|---|---|---|
| 882 | All weeks | 115 | 20,820 | 7,016 | 59.4 | 16.3 |
| 882 | Normal weeks | 90 | 19,514 | 5,976 | 53.3 | 13.2 |
| 685 | All weeks | 86 | 15,844 | 8,999 | 49.5 | 26.6 |
| 685 | Normal weeks | 68 | 14,784 | 8,536 | 44.0 | 24.1 |

The gain comes mostly from the forecast updating after the event (and from one-step-ahead
forecasting being easier than a long flat horizon), not from a more complex model.

## Layout

```
data/
  raw/       # Kaggle CSVs (not in git)
  outputs/   # generated tables and plots (not in git)
  sample/    # template sample data
```

## Simulated consultant (MFG-751)

A third comparison point between the frozen baseline (never updates) and the agentic pipeline
(reacts every week): how a human demand planner behaves. Same SES model, but the published forecast
only changes at a monthly review, and only if the forecast has drifted from actuals by more than a
threshold. The consultant does not know about the event; it reacts only through that gate.

```bash
uv run --group analysis python -m scripts.consultant_forecast   # writes outputs/simulated_consultant_results.json
uv run --group analysis python -m scripts.consultant_sweep      # threshold x seed sensitivity -> outputs/consultant_sweep.json
uv run --group analysis python -m scripts.compare_pipelines     # all three side by side
uv run --group analysis --with pytest pytest tests              # unit checks (synthetic data)
```

Defaults (all in `analysis/consultant.py`, none tuned on post-event results):

| Knob | Default | Why |
|---|---|---|
| Cadence | 4 weeks, from the first post-event week | Monthly S&OP review cycle |
| Jitter | +/- 3 days around each nominal review date, seeded (default seed 0), mapped to the containing week | Real reviews aren't mechanically regular. On weekly data this moves a review by at most one week. |
| Deviation metric | `mape`: mean absolute % error over the weeks since the last review (`bias`: absolute mean signed % error) | Consultants read % misses |
| Threshold | 1.5x the model's in-sample pre-event MAPE (10% if that is unusable) | "React when the miss is clearly bigger than normal noise"; derived from pre-event data only |
| Adjustment | Re-level with SES (the baseline's alpha) on all data up to the review | Same model family as the other pipelines, so the comparison isolates cadence and gating |

A review in week *w* only sees weeks before *w*; the new forecast applies from week *w* on. The
output matches the other pipelines (`series`, `rmse`, `mape`, `normal_weeks`) with `"pipeline":
"simulated_consultant"`; `model` also carries the settings and a `review_log` (review date, jitter,
deviation, adjusted or held, level).

### Reading the result

- The default threshold is derived per store, so it differs a lot: store 685's noisy pre-event
  history gives a much higher gate than store 882's. Store 882 has only 12 pre-event weeks, so its
  threshold rests on few observations.
- The sweep reports RMSE min/mean/max across jitter seeds per threshold. Use it, not a single run,
  when claiming how the consultant compares.
- A threshold that is too low also fires on pure noise ("nervous planning"); `consultant_sweep`
  shows where that starts to matter.

## Agent memory (MFG-751)

Long-term, cross-thread memory using `langgraph-store-mongodb` (`MongoDBStore`), in the
`agent_memory` collection of the configured database. It is separate from the `MongoDBSaver`
checkpoints, which only persist one run's thread; the store is keyed by namespace, so any later run
or graph can read what an earlier one wrote. Infrastructure only: no agent reads or writes it yet.

- `agentic/memory.py`: `build_store(connector)`; `build_graph(..., store=...)` accepts it (optional).
- Uses the existing `MONGODB_URI` / `DATABASE_NAME`; no new variables.
- Check it works (writes, reads back through a new client, deletes; prints no values):
  `uv run --group agentic python -m scripts.memory_smoke_test`
- No vector index is configured, so search is by namespace only.

### Live consultant endpoint (MFG-751, interactive sweep)

`GET /api/consultant-sweep?store_id=882&threshold=15&jitter_seed=3&metric=mape` re-runs
`analysis.consultant.run_consultant` with those settings and returns the consultant result in the
shared format (incl. `model.review_log` and `model.default_threshold_pct`). `threshold` is optional
(omit for the documented default); `metric` is `mape` or `bias`; inputs are range-checked and the
store must be one with baseline results. Compute is a few milliseconds; the first call after a
server start also loads `train.csv` (about a second).

`GET /api/consultant-sweep/curve?store_id=882&metric=mape` serves the precomputed threshold x seed
curve from `outputs/consultant_sweep.json` (run `scripts.consultant_sweep` first). Baseline and
agentic are never recomputed; the frontend overlays them from `/api/forecast/{store_id}`.

## Live replay (MFG-751)

`GET /api/replay?store_id=882&decisions=16:a,20:h&jitter_seed=0&metric=mape[&threshold=PCT]` drives
the live demo (`analysis/replay.py`). Sales arrive one week at a time over a window of 12 pre-event
weeks plus 28 scored weeks after the opening month. Four lines: `baseline` (flat), `agent` (SES level
that starts learning when its event check fires, then updates weekly), `alone` (the automatic
consultant rule, monthly with jitter) and `assisted` (a human with the agent's input). The human
decides at scheduled reviews and at agent alerts (the event flag, and drift of the agent from the
published forecast above the threshold). `a` = adjust (publish the agent's level), `h` = hold.

Stateless: send the decisions made so far; the response holds every week before the next undecided
prompt (`rows`, with cumulative RMSE over scored weeks), the prompt itself (`pending`, including the
rule's advice), and at the end a `summary` that reveals the event date. Weeks after the stop point
are never returned. Differences from the pipelines: the clock starts at the window start and the agent
learns during the opening month, so replay numbers are not the full-period table numbers.

Scripted presenters over 10 jitter seeds (default settings, 28 scored weeks, RMSE, "alone" / "assisted"
/ agent): store 882 7,755 / 7,442-7,487 / 6,640; store 685 10,337 / 9,989-10,337 / 10,101. The agent's
help is worth a few percent, mostly through timing; an assisted line that never adjusts equals the baseline.
