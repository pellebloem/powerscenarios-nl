"""Run all configured scenarios and save results and comparison figures."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import yaml

from model import solve_scenario


ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config.yaml"
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "results"


def run_all():
    """Solve configured scenarios and write CSV results and PNG figures."""
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    year = config["data"]["year"]
    profile_path = DATA_DIR / f"nl_{year}.csv"
    if not profile_path.exists():
        raise FileNotFoundError(f"{profile_path} not found; run `python data.py` first.")
    profiles = pd.read_csv(profile_path, index_col="timestamp", parse_dates=True)
    if profiles.index.tz is None:
        profiles.index = profiles.index.tz_localize("UTC")
    if profiles.empty:
        raise ValueError(f"{profile_path} contains no hourly profiles.")

    expected_hours = (
        8784
        if pd.Timestamp(year=year, month=12, day=31).is_leap_year
        else 8760
    )
    snapshot_weight = expected_hours / len(profiles)
    if snapshot_weight != 1:
        print(
            f"Annualizing {len(profiles)} available hours to {expected_hours} "
            f"hours with a snapshot weight of {snapshot_weight:.6f}."
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    capacities = {}
    costs = []
    for scenario_id, scenario in config["scenarios"].items():
        network = solve_scenario(
            profiles, config, scenario, snapshot_weight=snapshot_weight
        )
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
            f"annualized cost €{network.objective:,.0f}/year"
        )

    capacities_frame = pd.DataFrame(capacities).fillna(0)
    capacities_frame.index.name = "technology"
    capacities_frame.to_csv(OUTPUT_DIR / "capacities.csv")
    costs_frame = pd.DataFrame(costs)
    costs_frame.to_csv(OUTPUT_DIR / "system_costs.csv", index=False)

    plotted_capacities = capacities_frame.loc[
        capacities_frame.ne(0).any(axis=1)
        | capacities_frame.index.isin(["nuclear", "wind", "wind_offshore"])
    ].rename(
        index={
            "solar": "zon",
            "wind": "wind op land",
            "wind_offshore": "wind op zee",
            "nuclear": "kernenergie",
        }
    )
    axes = plotted_capacities.T.plot(kind="bar", figsize=(10, 6))
    axes.set_ylabel("Geoptimaliseerd vermogen (MW)")
    axes.set_xlabel("Scenario")
    axes.set_title("Opgesteld vermogen per scenario")
    axes.legend(title="Technologie", loc="upper left", bbox_to_anchor=(1.02, 1))
    axes.figure.tight_layout(rect=(0, 0, 0.82, 1))
    axes.figure.savefig(OUTPUT_DIR / "capacity_mix.png", dpi=160)
    plt.close(axes.figure)

    costs_in_billions = (
        costs_frame.set_index("name")["system_cost_eur"] / 1_000_000_000
    )
    axes = costs_in_billions.plot(
        kind="bar", figsize=(10, 6), color="#4472c4"
    )
    axes.set_ylabel("Jaarlijkse systeemkosten (miljard €/jaar)")
    axes.set_xlabel("Scenario")
    axes.set_title("Totale systeemkosten per scenario")
    axes.set_ylim(0, costs_in_billions.max() * 1.15)
    for container in axes.containers:
        axes.bar_label(container, fmt="%.2f", padding=3)
    axes.figure.tight_layout()
    axes.figure.savefig(OUTPUT_DIR / "system_costs.png", dpi=160)
    plt.close(axes.figure)

    print(f"Results and figures saved in {OUTPUT_DIR}")


if __name__ == "__main__":
    run_all()
