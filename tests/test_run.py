"""Tests for generated scenario figures."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import matplotlib.figure
import pandas as pd
import yaml

import run


class ScenarioFiguresTest(unittest.TestCase):
    def test_capacity_figure_keeps_zero_nuclear_and_places_legend_outside(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data_dir = root / "data"
            output_dir = root / "results"
            data_dir.mkdir()
            config = {
                "data": {"year": 2017},
                "scenarios": {
                    "A": {"name": "CO2-limiet, geen kernenergie"},
                },
            }
            config_path = root / "config.yaml"
            config_path.write_text(yaml.safe_dump(config), encoding="utf-8")
            pd.DataFrame(
                {"load_mw": [100]}, index=pd.DatetimeIndex(["2017-01-01"])
            ).to_csv(data_dir / "nl_2017.csv", index_label="timestamp")

            network = SimpleNamespace(
                generators=SimpleNamespace(
                    p_nom_opt=pd.Series(
                        {
                            "solar": 30,
                            "wind": 0,
                            "wind_offshore": 0,
                            "gas": 70,
                            "nuclear": 0,
                        }
                    )
                ),
                generators_t=SimpleNamespace(
                    p=pd.DataFrame({"solar": [0], "gas": [100]})
                ),
                loads_t=SimpleNamespace(p_set=pd.DataFrame({"demand": [100]})),
                objective=1_000_000_000,
            )
            figures = []

            def capture_figure(figure, *_args, **_kwargs):
                figures.append(figure)

            with (
                patch.object(run, "CONFIG_PATH", config_path),
                patch.object(run, "DATA_DIR", data_dir),
                patch.object(run, "OUTPUT_DIR", output_dir),
                patch.object(run, "solve_scenario", return_value=network),
                patch.object(
                    matplotlib.figure.Figure, "savefig", autospec=True,
                    side_effect=capture_figure,
                ),
            ):
                run.run_all()

            capacity_axes = figures[0].axes[0]
            legend = capacity_axes.get_legend()
            labels = [text.get_text() for text in legend.get_texts()]
            nuclear_bars = next(
                container
                for container in capacity_axes.containers
                if container.get_label() == "kernenergie"
            )
            legend_anchor = legend.get_bbox_to_anchor().transformed(
                capacity_axes.transAxes.inverted()
            )

            self.assertIn("kernenergie", labels)
            self.assertIn("wind op land", labels)
            self.assertIn("wind op zee", labels)
            self.assertTrue(all(bar.get_height() == 0 for bar in nuclear_bars))
            self.assertGreater(legend_anchor.x0, 1)
            self.assertEqual(capacity_axes.get_ylabel(), "Geoptimaliseerd vermogen (MW)")
            self.assertEqual(capacity_axes.get_title(), "Opgesteld vermogen per scenario")

            cost_axes = figures[1].axes[0]
            self.assertEqual(
                cost_axes.get_ylabel(), "Jaarlijkse systeemkosten (miljard €/jaar)"
            )
            self.assertEqual(cost_axes.get_title(), "Totale systeemkosten per scenario")


if __name__ == "__main__":
    unittest.main()
