"""Extract the Germany load series from the versioned hourly OPSD file."""
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlretrieve

import pandas as pd

ROOT = Path(__file__).resolve().parent
URL = "https://data.open-power-system-data.org/time_series/2020-10-06/time_series_60min_singleindex.csv"


def prepare():
    column = "DE_load_actual_entsoe_transparency"
    local_source = ROOT / "data/opsd_source.csv"
    with TemporaryDirectory() as temporary:
        if not local_source.exists():
            local_source = Path(temporary) / "opsd_source.csv"
            urlretrieve(URL, local_source)
        frame = pd.read_csv(local_source, usecols=["utc_timestamp", column])
    frame["utc_timestamp"] = pd.to_datetime(frame["utc_timestamp"], utc=True)
    expected = pd.date_range("2015-01-01", "2020-10-01", inclusive="left", freq="h", tz="UTC")
    load = frame.set_index("utc_timestamp")[column].reindex(expected)
    if load.isna().any() or (load <= 0).any():
        raise ValueError("The specified OPSD snapshot is incomplete or invalid")
    load.rename_axis("timestamp_utc").rename("load_mw").to_csv(ROOT / "data/germany_load.csv")


if __name__ == "__main__":
    prepare()
