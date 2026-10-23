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
