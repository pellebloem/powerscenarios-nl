"""Tests for the CO2 and nuclear-cost sensitivity analysis."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd
import yaml

import sensitivity


class SensitivityTest(unittest.TestCase):
    def test_sweep_scales_nuclear_costs_and_records_constraint_shadow_price(self):
        with open("config.yaml", encoding="utf-8") as file:
            config = yaml.safe_load(file)
        profiles = pd.DataFrame(
            {"load_mw": [100, 100]},
            index=pd.date_range("2017-01-01", periods=2, freq="h"),
        )
        observed = []

        def fake_solve(_profiles, experiment_config, _scenario, **kwargs):
            observed.append(
                (
                    experiment_config["model"]["co2_limit_tonnes"],
                    experiment_config["model"]["technologies"]["nuclear"][
                        "investment_eur_per_kw"
                    ],
                    kwargs["solver_options"],
                )
            )
            return SimpleNamespace(
                global_constraints=pd.DataFrame(
                    {"mu": [-125.0]}, index=["co2_limit"]
                ),
                generators=SimpleNamespace(
                    p_nom_opt=pd.Series({"nuclear": 500.0})
                ),
                generators_t=SimpleNamespace(
                    p=pd.DataFrame({"nuclear": [1.0, 2.0]})
                ),
                objective=10_000.0,
            )

        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.object(sensitivity, "COST_REDUCTIONS_PERCENT", [0, 50]),
                patch.object(sensitivity, "CO2_LIMIT_FACTORS", [0.5, 1.0]),
                patch.object(sensitivity, "solve_scenario", side_effect=fake_solve),
            ):
                results = sensitivity.run_sensitivity(profiles, config, directory)

            self.assertTrue((Path(directory) / "nuclear_sensitivity.csv").exists())
            self.assertTrue((Path(directory) / "nuclear_sensitivity.png").exists())

        self.assertEqual(len(observed), 3)
        self.assertTrue(all(item[2] == {"log_to_console": False} for item in observed))
        half_cost_point = results[
            (results["co2_limit_mt"] == 20)
            & (results["nuclear_cost_factor"] == 0.5)
        ].iloc[0]
        self.assertEqual(
            half_cost_point["co2_shadow_price_eur_per_tonne"], 125.0
        )


if __name__ == "__main__":
    unittest.main()
