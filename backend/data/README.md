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

## Layout

```
data/
  raw/       # Kaggle CSVs (not in git)
  outputs/   # generated tables and plots (not in git)
  sample/    # template sample data
```
