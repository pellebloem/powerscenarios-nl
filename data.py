"""Download OPSD data and prepare Dutch hourly load and renewable profiles."""

import argparse
from pathlib import Path

import pandas as pd
import yaml


ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config.yaml"
MAX_MISSING_FRACTION = 0.01


def prepare_data(year=None, output_path=None):
    """Write hourly load and normalized solar, onshore-wind, and offshore-wind profiles."""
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
    incomplete_hours = selected.isna().any(axis=1)
    missing_count = int(incomplete_hours.sum())
    if missing_count > expected_hours * MAX_MISSING_FRACTION:
        missing_columns = selected.columns[selected.isna().any()].tolist()
        raise ValueError(
            f"OPSD data for {year} has {missing_count} incomplete hours in "
            f"{missing_columns}, exceeding the {MAX_MISSING_FRACTION:.0%} limit."
        )
    if missing_count:
        missing_by_column = selected.isna().sum()
        missing_summary = ", ".join(
            f"{column}: {count}"
            for column, count in missing_by_column[missing_by_column > 0].items()
        )
        print(
            f"Dropping {missing_count} incomplete hourly observations for {year} "
            f"({missing_summary})."
        )
        selected = selected.loc[~incomplete_hours]

    solar = selected[columns["solar"]]
    wind = selected[columns["wind"]]
    wind_offshore = selected[columns["wind_offshore"]]
    for label, generation in (
        ("solar", solar),
        ("onshore wind", wind),
        ("offshore wind", wind_offshore),
    ):
        if generation.max() <= 0 or generation.min() < 0:
            raise ValueError(f"OPSD {label} generation must be non-negative and non-zero.")

    profiles = pd.DataFrame(
        {
            "load_mw": selected[columns["load"]],
            "solar_cf": solar / solar.max(),
            "wind_cf": wind / wind.max(),
            "wind_offshore_cf": wind_offshore / wind_offshore.max(),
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
