"""Load and validate the Rossmann train/store CSVs."""

from pathlib import Path

import pandas as pd

DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"

TRAIN_COLUMNS = {
    "Store", "DayOfWeek", "Date", "Sales", "Customers",
    "Open", "Promo", "StateHoliday", "SchoolHoliday",
}
STORE_COLUMNS = {
    "Store", "StoreType", "Assortment", "CompetitionDistance",
    "CompetitionOpenSinceMonth", "CompetitionOpenSinceYear",
}


def _read_csv(path: Path, required: set[str], **kwargs) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(
            f"{path} not found. See backend/data/README.md for download instructions."
        )
    df = pd.read_csv(path, **kwargs)
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"{path.name} is missing columns: {sorted(missing)}")
    return df


def load_train(data_dir: Path = DEFAULT_DATA_DIR) -> pd.DataFrame:
    """Daily sales per store, sorted by Store and Date."""
    df = _read_csv(
        data_dir / "train.csv",
        TRAIN_COLUMNS,
        parse_dates=["Date"],
        dtype={"StateHoliday": str},  # mixes 0 and "a"/"b"/"c"
    )
    return df.sort_values(["Store", "Date"]).reset_index(drop=True)


def load_stores(data_dir: Path = DEFAULT_DATA_DIR) -> pd.DataFrame:
    """Store metadata, one row per store."""
    return _read_csv(data_dir / "store.csv", STORE_COLUMNS)


def load_joined(data_dir: Path = DEFAULT_DATA_DIR) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (daily sales joined with store metadata, store metadata)."""
    train = load_train(data_dir)
    stores = load_stores(data_dir)
    joined = train.merge(stores, on="Store", how="left", validate="many_to_one")
    return joined, stores
