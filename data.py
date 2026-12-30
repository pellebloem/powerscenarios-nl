"""Download OPSD data and prepare Dutch hourly load and renewable profiles."""

import argparse
from pathlib import Path

import pandas as pd
import yaml


ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config.yaml"


def prepare_data(year=None, output_path=None):
    """Write one year of Dutch load and normalized solar/wind profiles."""
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))["data"]
    year = config["year"] if year is None else year
    columns = config["columns"]
    source_columns = list(columns.values())

    raw = pd.read_csv(config["url"], usecols=source_columns)
    timestamps = pd.to_datetime(raw.pop(columns["timestamp"]), utc=True)
    selected = raw.loc[timestamps.dt.year == year].copy()
    selected.index = timestamps[timestamps.dt.year == year]
    selected = selected.sort_index()

    if selected.empty:
        raise ValueError(f"No OPSD observations found for {year}.")
    expected_hours = (
        8784
        if pd.Timestamp(year=year, month=12, day=31).is_leap_year
        else 8760
    )
    expected_index = pd.date_range(
        f"{year}-01-01", periods=expected_hours, freq="h", tz="UTC"
    )
    if not selected.index.equals(expected_index):
        raise ValueError(
            f"OPSD data for {year} must contain every UTC hour "
            f"({expected_hours} observations); found {len(selected)}."
        )
    if selected.isna().any().any():
        missing = selected.columns[selected.isna().any()].tolist()
        raise ValueError(f"Missing OPSD observations in {year}: {missing}")

    solar = selected[columns["solar"]]
    wind = selected[columns["wind"]]
    for label, generation in (("solar", solar), ("wind", wind)):
        if generation.max() <= 0 or generation.min() < 0:
            raise ValueError(f"OPSD {label} generation must be non-negative and non-zero.")

    profiles = pd.DataFrame(
        {
            "load_mw": selected[columns["load"]],
            "solar_cf": solar / solar.max(),
            "wind_cf": wind / wind.max(),
        },
        index=selected.index,
    )
    profiles.index.name = "timestamp"
    output_path = Path(output_path or ROOT / "data" / f"nl_{year}.csv")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    profiles.to_csv(output_path)
    print(f"Wrote {len(profiles)} hourly observations to {output_path}")
    return profiles


def main():
    """Parse command-line options and prepare the requested year."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--year", type=int, default=None, help="OPSD calendar year (default: config.yaml)"
    )
    parser.add_argument("--output", type=Path, default=None, help="output CSV path")
    args = parser.parse_args()
    prepare_data(year=args.year, output_path=args.output)


if __name__ == "__main__":
    main()
