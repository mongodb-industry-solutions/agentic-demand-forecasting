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

## Layout

```
data/
  raw/       # Kaggle CSVs (not in git)
  outputs/   # generated tables and plots (not in git)
  sample/    # template sample data
```
