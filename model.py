"""Build and solve a single-node PyPSA model for Dutch electricity scenarios."""

import numpy as np
import pandas as pd
import pypsa


def annualized_capital_cost(technology, discount_rate):
    """Return annualized investment plus fixed O&M cost in EUR/MW/year."""
    rate = discount_rate
    lifetime = technology["lifetime_years"]
    annuity = rate / (1 - (1 + rate) ** -lifetime)
    investment = technology["investment_eur_per_kw"] * 1000
    return investment * (
        annuity + technology["fixed_om_percent_per_year"] / 100
    )


def build_network(profiles, config, scenario, snapshot_weight=1.0):
    """Create a one-bus network with extendable generation and a CO2 limit."""
    profiles = profiles.copy()
    if profiles.index.tz is not None:
        profiles.index = profiles.index.tz_convert(None)
    required = {"load_mw", "solar_cf", "wind_cf", "wind_offshore_cf"}
    if not required.issubset(profiles.columns):
        raise ValueError(f"Profiles must include {sorted(required)}.")
    if profiles.empty or profiles[list(required)].isna().any().any():
        raise ValueError("Profiles must contain complete hourly observations.")
    if not profiles.index.is_monotonic_increasing or profiles.index.has_duplicates:
        raise ValueError("Profile timestamps must be unique and increasing.")
    if not np.isfinite(snapshot_weight) or snapshot_weight <= 0:
        raise ValueError("Snapshot weight must be a positive finite number.")
    if (profiles["load_mw"] < 0).any():
        raise ValueError("Load must be non-negative.")
    for column in ("solar_cf", "wind_cf", "wind_offshore_cf"):
        if ((profiles[column] < 0) | (profiles[column] > 1)).any():
            raise ValueError(f"{column} must be between 0 and 1.")

    model_config = config["model"]
    technologies = model_config["technologies"]
    nuclear_capacity = scenario["nuclear_capacity_mw"]
    if not 0 <= nuclear_capacity <= model_config["nuclear_capacity_limit_mw"]:
        raise ValueError("Scenario nuclear capacity must be within the configured limit.")
    network = pypsa.Network()
    network.set_snapshots(profiles.index)
    network.snapshot_weightings = network.snapshot_weightings * snapshot_weight
    network.add("Carrier", "AC")
    network.add("Bus", "NL", carrier="AC")
    network.add("Load", "demand", bus="NL", p_set=profiles["load_mw"])

    emissions = technologies["gas"]["co2_tonnes_per_mwh_th"]
    network.add("Carrier", "solar", co2_emissions=0.0)
    network.add("Carrier", "wind", co2_emissions=0.0)
    network.add("Carrier", "wind_offshore", co2_emissions=0.0)
    network.add("Carrier", "gas", co2_emissions=emissions)
    network.add(
        "Carrier",
        "nuclear",
        co2_emissions=technologies["nuclear"]["co2_tonnes_per_mwh_th"],
    )

    renewable_profiles = {
        "solar": "solar_cf",
        "wind": "wind_cf",
        "wind_offshore": "wind_offshore_cf",
    }
    for name, technology in technologies.items():
        efficiency = technology["efficiency"]
        fuel_cost = technology.get("fuel_cost_eur_per_mwh_th", 0)
        marginal_cost = technology["variable_cost_eur_per_mwh"] + (
            fuel_cost
            / efficiency
            * (scenario["gas_price_multiplier"] if name == "gas" else 1)
            if name in ("gas", "nuclear")
            else 0
        )
        generator = {
            "bus": "NL",
            "carrier": name,
            "p_nom_extendable": True,
            "capital_cost": annualized_capital_cost(
                technology, model_config["discount_rate"]
            ),
            "marginal_cost": marginal_cost,
            "efficiency": efficiency,
        }
        if name in renewable_profiles:
            generator["p_max_pu"] = profiles[renewable_profiles[name]]
        if name == "nuclear":
            generator["p_nom_max"] = nuclear_capacity
        network.add("Generator", name, **generator)

    network.add(
        "GlobalConstraint",
        "co2_limit",
        type="primary_energy",
        carrier_attribute="co2_emissions",
        sense="<=",
        constant=model_config["co2_limit_tonnes"],
    )
    return network


def solve_scenario(
    profiles,
    config,
    scenario,
    solver_name="highs",
    snapshot_weight=1.0,
    solver_options=None,
):
    """Solve a scenario and return its optimized PyPSA network."""
    network = build_network(profiles, config, scenario, snapshot_weight)
    options = {"user_bound_scale": -5, **(solver_options or {})}
    status, condition = network.optimize(
        solver_name=solver_name,
        solver_options=options,
    )
    if status != "ok" or condition != "optimal":
        raise RuntimeError(f"Optimization failed: {status} / {condition}")
    assert_hourly_balance(network)
    return network


def assert_hourly_balance(network, tolerance=1e-5):
    """Raise if total generation does not meet the load in every snapshot."""
    generation = network.generators_t.p.sum(axis=1)
    demand = network.loads_t.p_set.sum(axis=1)
    if not np.allclose(generation, demand, atol=tolerance, rtol=0):
        errors = (generation - demand).abs()
        raise AssertionError(
            f"Hourly generation-load mismatch; maximum absolute error is {errors.max():.6g} MW."
        )
