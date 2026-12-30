"""Run all configured scenarios and save results and comparison figures."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import yaml

from model import solve_scenario


ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config.yaml"
PROFILE_PATH = ROOT / "data" / "nl_2019.csv"
OUTPUT_DIR = ROOT / "results"


def run_all():
    """Solve configured scenarios and write CSV results and PNG figures."""
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    if not PROFILE_PATH.exists():
        raise FileNotFoundError(f"{PROFILE_PATH} not found; run `python data.py` first.")
    profiles = pd.read_csv(PROFILE_PATH, index_col="timestamp", parse_dates=True)
    if profiles.index.tz is None:
        profiles.index = profiles.index.tz_localize("UTC")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    capacities = {}
    costs = []
    for scenario_id, scenario in config["scenarios"].items():
        network = solve_scenario(profiles, config, scenario)
        capacities[scenario["name"]] = network.generators.p_nom_opt
        costs.append(
            {
                "scenario": scenario_id,
                "name": scenario["name"],
                "system_cost_eur": network.objective,
            }
        )
        dispatch = network.generators_t.p.copy()
        dispatch["load_mw"] = network.loads_t.p_set["demand"]
        dispatch.to_csv(OUTPUT_DIR / f"dispatch_{scenario_id}.csv", index_label="timestamp")
        print(
            f"{scenario_id}: {scenario['name']} — "
            f"total cost €{network.objective:,.0f}/year"
        )

    capacities_frame = pd.DataFrame(capacities).fillna(0)
    capacities_frame.index.name = "technology"
    capacities_frame.to_csv(OUTPUT_DIR / "capacities.csv")
    costs_frame = pd.DataFrame(costs)
    costs_frame.to_csv(OUTPUT_DIR / "system_costs.csv", index=False)

    axes = capacities_frame.T.plot(kind="bar", figsize=(10, 6))
    axes.set_ylabel("Optimized capacity (MW)")
    axes.set_xlabel("Scenario")
    axes.set_title("Generation capacity by scenario")
    axes.legend(title="Technology")
    axes.figure.tight_layout()
    axes.figure.savefig(OUTPUT_DIR / "capacity_mix.png", dpi=160)
    plt.close(axes.figure)

    axes = costs_frame.set_index("name")["system_cost_eur"].plot(
        kind="bar", figsize=(10, 6), color="#4472c4"
    )
    axes.set_ylabel("Annual system cost (€)")
    axes.set_xlabel("Scenario")
    axes.set_title("Total system costs by scenario")
    axes.figure.tight_layout()
    axes.figure.savefig(OUTPUT_DIR / "system_costs.png", dpi=160)
    plt.close(axes.figure)

    print(f"Results and figures saved in {OUTPUT_DIR}")


if __name__ == "__main__":
    run_all()
