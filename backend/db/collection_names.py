"""Collection names for the app's data in MongoDB Atlas, shared by the loader script and the API."""

WEEKLY_SALES = "weekly_sales"  # one doc per store and week: store, week_start, sales, open_days, promo_days, *_holiday_days
STORES = "stores"  # one doc per selected store: store.csv metadata
FORECAST_RESULTS = "forecast_results"  # one doc per pipeline and store: the results-file entry plus `pipeline`
CONSULTANT_SWEEP = "consultant_sweep"  # one doc per store and metric: the sweep-file entry
NEWS = "news"  # one doc per synthetic news item and store (scripts.load_context): store_id, published_at, category, ...
WEATHER = "weather"  # one doc per store and demo week, synthetic (scripts.load_context): store_id, week_start, ...
