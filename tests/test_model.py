"""Tests for basic model invariants."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import yaml

from data import prepare_data
from model import build_network, solve_scenario


class DataPreparationTest(unittest.TestCase):
    def _raw_data(self):
        timestamps = pd.date_range("2017-01-01", periods=8760, freq="h", tz="UTC")
        raw = pd.DataFrame(
            {
                "utc_timestamp": [
                    "2016-12-31T23:00:00Z",
                    *timestamps,
                    "2018-01-01T00:00:00Z",
                ],
                "NL_load_actual_entsoe_transparency": [10, *range(8760), 40],
                "NL_solar_generation_actual": [100, 5, *([10] * 8759), 15],
                "NL_wind_onshore_generation_actual": [100, 10, *([20] * 8759), 30],
                "NL_wind_offshore_generation_actual": [
                    200, 10, *([20] * 8759), 40
                ],
            }
        )
        return timestamps, raw

    def test_selects_year_and_normalizes_generation(self):
        """The generated profiles contain only the selected year and bounded factors."""
        timestamps, raw = self._raw_data()
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "profiles.csv"
            with patch("data.pd.read_csv", return_value=raw):
                profiles = prepare_data(year=2017, output_path=output_path)

        self.assertEqual(len(profiles), 8760)
        self.assertEqual(profiles["load_mw"].iloc[:2].tolist(), [0, 1])
        self.assertEqual(profiles["solar_cf"].iloc[:2].tolist(), [0.5, 1.0])
        self.assertEqual(profiles["wind_cf"].iloc[:2].tolist(), [0.5, 1.0])
        self.assertEqual(profiles["wind_offshore_cf"].iloc[:2].tolist(), [0.5, 1.0])


    def test_drops_a_small_number_of_incomplete_hours(self):
        """Missing measurements are omitted rather than replaced with zero."""
        timestamps, raw = self._raw_data()
        missing_timestamp = timestamps[199]
        raw.loc[200, "NL_solar_generation_actual"] = None
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "profiles.csv"
            with patch("data.pd.read_csv", return_value=raw):
                profiles = prepare_data(year=2017, output_path=output_path)

        self.assertEqual(len(profiles), 8759)
        self.assertNotIn(missing_timestamp, profiles.index)

    def test_rejects_years_with_too_many_incomplete_hours(self):
        """Years with gaps above the supported threshold are rejected."""
        _, raw = self._raw_data()
        raw.loc[1:88, "NL_solar_generation_actual"] = None
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "profiles.csv"
            with patch("data.pd.read_csv", return_value=raw):
                with self.assertRaisesRegex(ValueError, "exceeding the 1% limit"):
                    prepare_data(year=2017, output_path=output_path)


class HourlyBalanceTest(unittest.TestCase):
    def test_supply_matches_load_every_hour(self):
        """A solved small network supplies the full load in every snapshot."""
        with open("config.yaml", encoding="utf-8") as file:
            config = yaml.safe_load(file)
        profiles = pd.DataFrame(
            {
                "load_mw": [100.0, 120.0, 90.0],
                "solar_cf": [0.8, 0.5, 0.0],
                "wind_cf": [0.4, 0.7, 0.3],
                "wind_offshore_cf": [0.6, 0.3, 0.1],
            },
            index=pd.date_range("2019-01-01", periods=3, freq="h", tz="UTC"),
        )

        network = solve_scenario(profiles, config, config["scenarios"]["A"])
        supply = network.generators_t.p.sum(axis=1)
        demand = network.loads_t.p_set.sum(axis=1)

        self.assertTrue((supply - demand).abs().max() < 1e-5)
        self.assertEqual(
            network.generators_t.p_max_pu["wind"].tolist(),
            profiles["wind_cf"].tolist(),
        )
        self.assertEqual(
            network.generators_t.p_max_pu["wind_offshore"].tolist(),
            profiles["wind_offshore_cf"].tolist(),
        )

    def test_snapshot_weight_applies_to_annual_cost_and_emissions(self):
        with open("config.yaml", encoding="utf-8") as file:
            config = yaml.safe_load(file)
        profiles = pd.DataFrame(
            {
                "load_mw": [100.0, 120.0],
                "solar_cf": [0.8, 0.5],
                "wind_cf": [0.4, 0.7],
                "wind_offshore_cf": [0.6, 0.3],
            },
            index=pd.date_range("2017-01-01", periods=2, freq="h", tz="UTC"),
        )
        network = build_network(
            profiles, config, config["scenarios"]["A"], snapshot_weight=1.25
        )

        self.assertTrue((network.snapshot_weightings == 1.25).all().all())


if __name__ == "__main__":
    unittest.main()
