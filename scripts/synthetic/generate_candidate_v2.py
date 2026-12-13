"""Stationary educational synthetic candidate; stdlib only, no model training.

Reproduce from repository root:
  python scripts/synthetic/generate_candidate_v2.py --output <new-artifact-dir>

Every output is new; refuses an existing output directory. Parameters are
calibrated analytically before any weekly outcomes are sampled. This is a
statistical service-conditions model, NOT a physical queue simulation.
"""
import argparse
import csv
import hashlib
import io
import json
import math
import platform
import random
import statistics as st
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "configs/synthetic/candidate_v2.json"
SOURCE = ROOT / "data/preprocessed/archive/supply_chain_disruption.csv"
NORMAL = st.NormalDist()
LABELS = ("Normal", "Delayed", "Disrupted")


def sha(value):
    return hashlib.sha256(value).hexdigest()


def stream(seed, name):
    value = int(sha(f"{seed}:{name}".encode()), 16)
    return random.Random(value), value


def ar(previous, phi, rng):
    return phi * previous + math.sqrt(1 - phi * phi) * rng.gauss(0, 1)


def clip(value):
    return max(0, min(100, value))


def classify(delay):
    return "Normal" if delay < 5 else "Delayed" if delay < 12 else "Disrupted"


def quantile(values, probability):
    values = sorted(values)
    at = (len(values) - 1) * probability
    lo = int(at)
    return values[lo] + (values[min(lo + 1, len(values) - 1)] - values[lo]) * (at - lo)


def summary(values):
    return dict(n=len(values), minimum=min(values), mean=st.mean(values),
                p50=quantile(values, .5), p90=quantile(values, .9),
                p95=quantile(values, .95), p99=quantile(values, .99),
                p999=quantile(values, .999), maximum=max(values))


def corr(x, y):
    return st.correlation(x, y) if len(x) > 1 and st.pstdev(x) > 0 and st.pstdev(y) > 0 else None


def countries():
    # All quantitative country values below are FICTIONAL scenario metadata.
    records = [
        ("India", "IND", "South Asia", "Asia", "Lower middle income", 3000, 1000000000, 65, 60, 45, 19.0, 72.8),
        ("United States", "USA", "North America", "North America", "High income", 50000, 300000000, 80, 78, 30, 33.7, -118.3),
        ("China", "CHN", "East Asia & Pacific", "Asia", "Upper middle income", 10000, 1100000000, 82, 76, 55, 31.2, 121.5),
        ("Germany", "DEU", "Europe & Central Asia", "Europe", "High income", 45000, 80000000, 78, 80, 65, 53.5, 10.0),
        ("Japan", "JPN", "East Asia & Pacific", "Asia", "High income", 38000, 110000000, 80, 79, 50, 35.4, 139.6),
        ("Brazil", "BRA", "Latin America & Caribbean", "South America", "Upper middle income", 8500, 190000000, 60, 56, 35, -24.0, -46.3),
        ("United Kingdom", "GBR", "Europe & Central Asia", "Europe", "High income", 42000, 60000000, 74, 78, 60, 51.9, 1.3),
        ("France", "FRA", "Europe & Central Asia", "Europe", "High income", 40000, 60000000, 75, 77, 55, 49.5, .1),
        ("Canada", "CAN", "North America", "North America", "High income", 44000, 35000000, 77, 75, 62, 49.3, -123.1),
        ("Australia", "AUS", "East Asia & Pacific", "Oceania", "High income", 46000, 22000000, 76, 74, 58, -33.9, 151.2),
    ]
    keys = ("country", "iso3", "region", "event_region", "income_group", "gdp_per_capita", "population",
            "port_capacity_index", "logistics_performance_index", "trade_dependency_score", "latitude", "longitude")
    return {r[0]: dict(zip(keys, r)) for r in records}


def great_circle(a, b):
    lat1, lat2 = math.radians(a["latitude"]), math.radians(b["latitude"])
    dlon = math.radians(b["longitude"] - a["longitude"])
    angle = math.sin((lat2 - lat1) / 2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2)**2
    return 6371 * 2 * math.asin(math.sqrt(min(1, angle)))


def topology(config):
    rng, seed = stream(config["seed"], "topology")
    country_map = countries()
    names = list(country_map)
    pairs = [(names[i], names[(i + offset) % 10]) for offset in range(1, 5) for i in range(10)]
    corridors = [("United States", "Canada"), ("Canada", "United States"),
                 ("Germany", "France"), ("France", "Germany"), ("Germany", "France")]
    specifications = [(a, b, "Sea" if i < 25 else "Air") for i, (a, b) in enumerate(pairs)]
    specifications += [(a, b, mode) for mode in ("Road", "Rail") for a, b in corridors]
    routes = []
    for i, (a, b, mode) in enumerate(specifications, 1):
        direct = great_circle(country_map[a], country_map[b])
        # Hypothetical corridor distances, not recovered/validated shipping lanes.
        distance = round(direct * 1.8 + 800) if mode == "Sea" else round(direct * 1.05)
        if mode in ("Road", "Rail"):
            distance = 800 if a in ("Canada", "United States") else 1000
        speed = {"Sea": 550, "Air": 7000, "Road": 600, "Rail": 500}[mode]
        handling = {"Sea": 4, "Air": 2, "Road": 1, "Rail": 2}[mode]
        bias = rng.gauss(0, 1)
        mult = rng.uniform(*config["economics"]["volume_route_multiplier_range"])
        routes.append(dict(route_id=f"R{i}", numeric_route_key=i, original_id_crosswalk=f"R{i:05d}",
            origin_country=a, destination_country=b, shipping_method=mode,
            trade_route_type=("Consumer Goods", "Agriculture", "Energy", "Manufacturing")[i % 4],
            distance_km=distance, estimated_transit_days=math.ceil(distance / speed) + handling,
            route_bias=bias, volume_multiplier=mult,
            origin_terminal=f"SYN_{country_map[a]['iso3']}_{mode.upper()}",
            destination_terminal=f"SYN_{country_map[b]['iso3']}_{mode.upper()}"))
    assert len(routes) == config["routes"] == 50
    return country_map, routes, seed


def calibrate(config, routes):
    """Quantiles of KNOWN stationary fixed-route mixture; no sampled outcomes."""
    shares = config["variance_shares"]
    assert math.isclose(sum(shares.values()), 1)
    bias_sd, dynamic_sd = math.sqrt(shares["route_bias"]), math.sqrt(1 - shares["route_bias"])
    offsets = [bias_sd * r["route_bias"] for r in routes]

    def cdf(x):
        return st.mean(NORMAL.cdf((x - b) / dynamic_sd) for b in offsets)

    def inverse(probability):
        low, high = -12.0, 12.0
        for _ in range(100):
            mid = (low + high) / 2
            if cdf(mid) < probability:
                low = mid
            else:
                high = mid
        return (low + high) / 2

    p0 = config["zero_delay_probability"]
    target = config["target_status_proportions"]
    # Rounded delay first reaches 5/12 at uncapped positive delay 4.995/11.995.
    thresholds = (4.995, 11.995)
    qs = [inverse((target["Normal"] - p0) / (1 - p0)),
          inverse((1 - target["Disrupted"] - p0) / (1 - p0))]
    scale = math.log(thresholds[1] / thresholds[0]) / (qs[1] - qs[0])
    location = math.log(thresholds[0]) - scale * qs[0]
    expected = [p0 + (1 - p0) * cdf((math.log(d) - location) / scale) for d in thresholds]
    assert abs(expected[0] - target["Normal"]) < 1e-12
    assert abs(1 - expected[1] - target["Disrupted"]) < 1e-12
    return dict(log_delay_location=location, log_delay_scale=scale, dynamic_sd=dynamic_sd,
        mixture_quantiles=qs, expected_status_proportions={"Normal": expected[0], "Delayed": expected[1] - expected[0], "Disrupted": 1 - expected[1]},
        expected_cap_probability=(1 - p0) * (1 - cdf((math.log(config["delay_cap_days"]) - location) / scale)),
        method="Analytic stationary Gaussian mixture conditional on the once-drawn 50 route offsets; shared drivers affect dependence but not each route marginal. No pilot or outcome fitting.")


def endpoint_factor(mapping, origin, destination):
    # Distinct endpoints independent -> sqrt(2); same region -> avoid double count.
    keys = sorted({origin, destination})
    return sum(mapping[k] for k in keys) / math.sqrt(len(keys))


def simulate(config, schema, country_map, routes, calibration, weeks=None):
    weeks = config["weeks"] if weeks is None else weeks
    names = ("route_state", "terminal_state", "regional_risk", "weather", "global_demand",
             "prices", "measurement", "volume", "delay", "zero")
    streams = {name: stream(config["seed"], name) for name in names}
    rng = {name: pair[0] for name, pair in streams.items()}
    phi, shares, obs, econ = (config[k] for k in ("ar_phi", "variance_shares", "observations", "economics"))
    regions = sorted({c["event_region"] for c in country_map.values()})
    terminals = sorted({r[key] for r in routes for key in ("origin_terminal", "destination_terminal")})
    # Stationary initialization and fixed burn-in make calendar position irrelevant.
    route_states = {r["route_id"]: rng["route_state"].gauss(0, 1) for r in routes}
    terminal_states = {key: rng["terminal_state"].gauss(0, 1) for key in terminals}
    risks = {key: rng["regional_risk"].gauss(0, 1) for key in regions}
    weather = {key: rng["weather"].gauss(0, 1) for key in regions}
    price_states = {key: rng["prices"].gauss(0, 1) for key in econ["price_means"]}
    global_demand = rng["global_demand"].gauss(0, 1)
    rows, regional_history, terminal_history = [], [], []
    unbounded, uncapped_positive, stress_history = [], [], []
    cap_count = zero_count = 0
    static_keys = ("route_id", "origin_country", "destination_country", "shipping_method", "trade_route_type", "distance_km", "estimated_transit_days")
    country_keys = ("region", "event_region", "income_group", "port_capacity_index", "logistics_performance_index", "trade_dependency_score", "gdp_per_capita", "population", "iso3")
    for step in range(-config["burn_in_weeks"], weeks):
        week = date.fromisoformat(config["start_date"]) + timedelta(weeks=step)
        global_demand = ar(global_demand, phi["global_demand"], rng["global_demand"])
        for name, mapping in (("regional_risk", risks), ("weather", weather), ("terminal_state", terminal_states), ("route_state", route_states)):
            for key in mapping:
                mapping[key] = ar(mapping[key], phi[name], rng[name])
        for key in price_states:
            price_states[key] = ar(price_states[key], phi["prices"], rng["prices"])
        # Prices share an energy/global loading; one canonical source for all routes.
        prices = {key: round(mean * math.exp(econ["price_log_sd"] * (econ["price_global_loading"] * global_demand
                    + math.sqrt(1 - econ["price_global_loading"]**2) * price_states[key])), 4) for key, mean in econ["price_means"].items()}
        # Observed event activity is a current threshold episode, not a sampled future duration.
        events = {g: (round(obs["event_severity_base"] + obs["event_severity_loading"] * (risks[g] - obs["event_activation_threshold"]), 2)
                      if risks[g] > obs["event_activation_threshold"] else 0) for g in regions}
        for route in routes:
            route_id, mode = route["route_id"], route["shipping_method"]
            a, b = route["origin_country"], route["destination_country"]
            ga, gb = country_map[a]["event_region"], country_map[b]["event_region"]
            local = route_states[route_id]
            terminal = endpoint_factor(terminal_states, route["origin_terminal"], route["destination_terminal"])
            risk = endpoint_factor(risks, ga, gb)
            wet = endpoint_factor(weather, ga, gb)
            operational = obs["operational_route_loading"] * local + obs["operational_terminal_loading"] * terminal
            noisy = lambda x: round(clip(x + rng["measurement"].gauss(0, obs["measurement_sd_points"])), 2)
            # ALL measurements generated before independent delay innovations.
            row = dict(date=week.isoformat(), **{key: route[key] for key in static_keys},
                port_congestion_index=noisy(obs["congestion_center"] + obs["congestion_loading"] * operational),
                container_availability_index=noisy(obs["container_center"] + obs["container_loading"] * operational),
                weather_disruption_score=noisy(obs["weather_center"] + obs["weather_loading"] * wet),
                geopolitical_risk_score=noisy(obs["risk_center"] + obs["risk_loading"] * risk),
                trade_volume_tonnes=round(econ["mode_base_volume_tonnes"][mode] * route["volume_multiplier"] * math.exp(
                    econ["volume_global_loading"] * global_demand + rng["volume"].gauss(0, econ["volume_innovation_sd"])
                    + econ["volume_terminal_loading"] * terminal + econ["volume_risk_loading"] * risk + econ["volume_weather_loading"] * wet), 2),
                freight_cost_usd=round(econ["representative_shipment_tonnes"] * route["distance_km"] * econ["mode_freight_usd_per_tonne_km"][mode]
                    * math.exp(econ["freight_fuel_loading"] * math.log(prices["oil_usd_per_barrel"] / econ["price_means"]["oil_usd_per_barrel"])
                               + econ["freight_stress_loading"] * operational), 2),
                covid_supply_shock_active=0, russia_ukraine_war_active=0, events_warmup=0,
                fuel_cost_index=round(prices["oil_usd_per_barrel"], 2),
                commodity_price_index=round(clip(econ["commodity_stress_center"] + econ["commodity_stress_global_loading"] * global_demand), 2),
                **{key: value for key, value in prices.items() if key != "oil_usd_per_barrel"})
            row["carbon_emissions_tonnes"] = round(row["trade_volume_tonnes"] * route["distance_km"] * econ["mode_emission_g_co2e_per_tonne_km"][mode] / 1e6, 2)
            for prefix, country, region in (("origin", a, ga), ("destination", b, gb)):
                row.update({f"{prefix}_{key}": country_map[country][key] for key in country_keys})
                row[f"{prefix}_active_event_count"] = int(events[region] > 0)
                row[f"{prefix}_active_event_risk"] = events[region]
            predictable = (math.sqrt(shares["route_bias"]) * route["route_bias"] + math.sqrt(shares["route_state"]) * local
                + math.sqrt(shares["terminal_state"]) * terminal + math.sqrt(shares["regional_risk"]) * risk + math.sqrt(shares["weather"]) * wet)
            z = predictable + math.sqrt(shares["weekly_innovation"]) * rng["delay"].gauss(0, 1)
            positive_delay = math.exp(calibration["log_delay_location"] + calibration["log_delay_scale"] * z)
            structural_zero = rng["zero"].random() < config["zero_delay_probability"]
            raw_delay = 0 if structural_zero else positive_delay
            delay = round(min(config["delay_cap_days"], raw_delay), config["delay_rounding_decimals"])
            row.update(shipping_delay_days=delay, route_status=classify(delay))
            if step >= 0:
                assert set(row) == set(schema) and len(row) == 48
                rows.append(row)
                unbounded.append(raw_delay)
                if not structural_zero:
                    uncapped_positive.append(positive_delay)
                cap_count += int(raw_delay >= config["delay_cap_days"])
                zero_count += int(structural_zero)
                stress_history.append((route_id, week.isoformat(), predictable))
        if step >= 0:
            regional_history += [dict(date=week.isoformat(), event_region=g, active_event_count=int(events[g] > 0),
                                      active_event_risk=events[g]) for g in regions]
            # Audit latent terminal state; NEVER a forecasting feature.
            terminal_history += [dict(date=week.isoformat(), synthetic_terminal=key, latent_state=terminal_states[key]) for key in terminals]
    return rows, dict(stream_seeds={key: value[1] for key, value in streams.items()},
        uncapped_delay_summary=summary(unbounded), uncapped_positive_delay_summary=summary(uncapped_positive),
        genuinely_capped_count=cap_count, structural_zero_count=zero_count,
        regions=regional_history, terminals=terminal_history, stress_history=stress_history)


def proportions(rows, scope):
    count = Counter(r["route_status"] for r in rows)
    return dict(scope=scope, n=len(rows), **{f"{key}_count": count[key] for key in LABELS},
                **{f"{key}_pct": round(100 * count[key] / len(rows), 4) for key in LABELS})


def partition_indices(config):
    # Eligible target indexes 2..625 -> 624 targets, first/last origin excluded.
    fit_end = 2 + config["chronological_diagnostic_partitions"]["fit_target_weeks"]
    val_end = fit_end + config["chronological_diagnostic_partitions"]["validation_target_weeks"]
    return fit_end, val_end


def diagnostics(rows, audit, config, routes):
    by_route, annual = defaultdict(list), defaultdict(list)
    by_date = defaultdict(list)
    for row in rows:
        by_route[row["route_id"]].append(row)
        annual[row["date"][:4]].append(row)
        by_date[row["date"]].append(row)
    global_mix = proportions(rows, "global")
    annual_mix = [proportions(values, key) for key, values in sorted(annual.items())]
    fit_end, val_end = partition_indices(config)
    partitions = defaultdict(list)
    for sequence in by_route.values():
        for target_index in range(2, len(sequence)):
            part = "fit_target" if target_index < fit_end else "validation_target" if target_index < val_end else "test_target"
            partitions[part].append(sequence[target_index])
    partition_mix = [proportions(partitions[key], key) for key in ("fit_target", "validation_target", "test_target")]
    keys = ("shipping_delay_days", "port_congestion_index", "geopolitical_risk_score", "weather_disruption_score", "container_availability_index")
    temporal = {}
    for key in keys:
        xx, yy, dx, dy = [], [], [], []
        for sequence in by_route.values():
            values = [r[key] for r in sequence]
            mean = st.mean(values)
            xx += values[:-1]
            yy += values[1:]
            dx += [v - mean for v in values[:-1]]
            dy += [v - mean for v in values[1:]]
        temporal[key] = dict(pooled_lag1=corr(xx, yy), within_route_demeaned_lag1=corr(dx, dy))
    forward = {}
    for key in keys[1:]:
        x, y = [], []
        for sequence in by_route.values():
            mx, my = st.mean(r[key] for r in sequence), st.mean(r["shipping_delay_days"] for r in sequence)
            x += [r[key] - mx for r in sequence[:-1]]
            y += [r["shipping_delay_days"] - my for r in sequence[1:]]
        forward[key] = corr(x, y)
    # Dependence grouping derives from topology, not selected high-correlation pairs.
    topo = {r["route_id"]: r for r in routes}
    pairs = defaultdict(list)
    route_ids = list(by_route)
    for i, first in enumerate(route_ids):
        for second in route_ids[i + 1:]:
            a, b = topo[first], topo[second]
            shared_terminal = bool({a["origin_terminal"], a["destination_terminal"]} & {b["origin_terminal"], b["destination_terminal"]})
            ca = {countries()[a[k]]["event_region"] for k in ("origin_country", "destination_country")}
            cb = {countries()[b[k]]["event_region"] for k in ("origin_country", "destination_country")}
            group = "shared_terminal" if shared_terminal else "shared_region_only" if ca & cb else "no_shared_endpoint_region"
            pairs[group].append(corr([r["shipping_delay_days"] for r in by_route[first]], [r["shipping_delay_days"] for r in by_route[second]]))
    dependence = {key: dict(pairs=len(values), mean_within_pair_delay_correlation=st.mean(values), median=st.median(values)) for key, values in pairs.items()}
    last_dates = sorted(by_date)[-30:]
    last = [r for d in last_dates for r in by_date[d]]
    mix30 = proportions(last, "final_30_weeks")
    disrupted_total, disrupted_last = global_mix["Disrupted_count"], mix30["Disrupted_count"]
    final = dict(**mix30, first_date=last_dates[0], last_date=last_dates[-1],
        exposure_share_pct=100 * len(last) / len(rows), disruption_share_pct=100 * disrupted_last / disrupted_total,
        rate_ratio_to_global=(disrupted_last / len(last)) / (disrupted_total / len(rows)),
        per_week_disruptions_final30=disrupted_last / 30,
        per_week_disruptions_full=disrupted_total / config["weeks"])
    episodes, open_episodes = [], []
    region_sequences = defaultdict(list)
    for row in audit["regions"]:
        region_sequences[row["event_region"]].append(row)
    for region, seq in region_sequences.items():
        run = 0
        left_censored = False
        for j, row in enumerate(seq):
            if row["active_event_count"]:
                if run == 0:
                    left_censored = (j == 0)
                run += 1
            elif run:
                (open_episodes if left_censored else episodes).append(run)
                run = 0
        if run:
            open_episodes.append(run)
    active_severity = [r["active_event_risk"] for r in audit["regions"] if r["active_event_count"]]
    heterogeneity = [dict(route_id=key, mean_delay=st.mean(r["shipping_delay_days"] for r in values),
                          disrupted_pct=100 * sum(r["route_status"] == "Disrupted" for r in values) / len(values)) for key, values in by_route.items()]
    tolerances = config["review_tolerances_registered_before_generation"]
    checks = []
    for scope, mixes, tolerance in (("global", [global_mix], tolerances["global_absolute_percentage_points"]),
                                    ("annual", annual_mix, tolerances["annual_absolute_percentage_points"])):
        for mix in mixes:
            for label in LABELS:
                difference = mix[label + "_pct"] - 100 * config["target_status_proportions"][label]
                checks.append(dict(scope=scope, group=mix["scope"], label=label, difference_pp=difference,
                                   tolerance_pp=tolerance[label], passed=abs(difference) <= tolerance[label]))
    return dict(global_mix=global_mix, annual_mix=annual_mix, partition_mix=partition_mix,
        temporal_correlations=temporal, within_route_current_observable_vs_next_week_delay=forward,
        shared_endpoint_dependence=dependence, final_30=final, design_tolerance_checks=checks,
        final30_rate_ratio_passed=final["rate_ratio_to_global"] <= tolerances["final_30_disruption_rate_ratio_max"],
        route_heterogeneity=heterogeneity,
        event_diagnostics=dict(active_region_week_pct=100 * len(active_severity) / len(audit["regions"]),
            severity=summary(active_severity), complete_episode_duration_weeks=summary(episodes),
            boundary_censored_episodes=len(open_episodes),
            note="Episodes are threshold excursions of stationary regional Gaussian risk; durations are NOT scheduled in advance. Boundary-censored runs omitted from complete-duration summary."),
        delay_summary=summary([r["shipping_delay_days"] for r in rows]),
        structural_zero_count=audit["structural_zero_count"],
        top_coded_count=audit["genuinely_capped_count"],
        published_at_21_count=sum(r["shipping_delay_days"] == 21 for r in rows),
        uncapped_delay_summary=audit["uncapped_delay_summary"],
        uncapped_positive_delay_summary=audit["uncapped_positive_delay_summary"])


def validate(rows, config, schema, country_map, routes, audit):
    assert len(rows) == config["weeks"] * config["routes"] == 31300
    assert len({(r["route_id"], r["date"]) for r in rows}) == len(rows)
    assert [classify(x) for x in (4.99, 5, 11.99, 12)] == ["Normal", "Delayed", "Delayed", "Disrupted"]
    assert [clip(x) for x in (-1e30, 1e30)] == [0, 100]
    shared = {}
    route_dates = defaultdict(list)
    shared_keys = ("fuel_cost_index", "commodity_price_index", "natural_gas_price", "steel_price", "wheat_price", "copper_price")
    region_lookup = {(r["date"], r["event_region"]): r for r in audit["regions"]}
    for row in rows:
        assert set(row) == set(schema) and len(row) == 48
        assert all(math.isfinite(v) for v in row.values() if isinstance(v, (int, float)))
        assert 0 <= row["shipping_delay_days"] <= 21 and row["route_status"] == classify(row["shipping_delay_days"])
        assert min(row[k] for k in ("trade_volume_tonnes", "freight_cost_usd", "carbon_emissions_tonnes", "distance_km", "estimated_transit_days")) > 0
        assert all(0 <= row[k] <= 100 for k in ("port_congestion_index", "container_availability_index", "weather_disruption_score", "geopolitical_risk_score", "commodity_price_index"))
        assert all(row[k] > 0 for k in shared_keys if k != "commodity_price_index")
        value = tuple(row[k] for k in shared_keys)
        assert shared.setdefault(row["date"], value) == value
        for prefix in ("origin", "destination"):
            country = country_map[row[prefix + "_country"]]
            for key, expected in country.items():
                if key not in ("country", "latitude", "longitude"):
                    assert row[prefix + "_" + key] == expected
            event = region_lookup[row["date"], country["event_region"]]
            assert row[prefix + "_active_event_count"] == event["active_event_count"]
            assert row[prefix + "_active_event_risk"] == event["active_event_risk"]
        expected_emissions = round(row["trade_volume_tonnes"] * row["distance_km"] * config["economics"]["mode_emission_g_co2e_per_tonne_km"][row["shipping_method"]] / 1e6, 2)
        assert row["carbon_emissions_tonnes"] == expected_emissions
        route_dates[row["route_id"]].append(row["date"])
    expected_dates = [(date.fromisoformat(config["start_date"]) + timedelta(weeks=i)).isoformat() for i in range(config["weeks"])]
    assert all(dates == expected_dates for dates in route_dates.values())
    assert expected_dates[-1] == "2026-12-27"
    for route in routes:
        if route["shipping_method"] in ("Road", "Rail"):
            assert {route["origin_country"], route["destination_country"]} in ({"United States", "Canada"}, {"Germany", "France"})
    return ["31,300 unique rows, 50 routes x626 consecutive Sundays; exact 48-column schema/order",
        "correct rounded-delay 5/12 statuses; finite nonnegative bounded delay/observations",
        "positive flow/cost/prices; emissions recomputed from exported flow",
        "many-to-one weekly commodity, country and event consistency",
        "feasible intercontinental Sea/Air; Road/Rail restricted to connected corridors",
        "no future-label construction or feature feedback; no calendar-specific regime changes"]


def csv_bytes(rows, fields=None):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields or list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode()


def field_dictionary(schema):
    a = ["geopolitical_risk_score", "port_congestion_index", "weather_disruption_score", "origin_active_event_risk", "destination_active_event_risk", "covid_supply_shock_active", "russia_ukraine_war_active"]
    out = []
    for field in schema:
        if field in a:
            role, timing = "A7 current input; B19 includes A7", "end_of_week_t"
        elif field == "route_status":
            role, timing = "reporting only; EXCLUDE from every forecast feature set", "end_of_week_t_plus_1"
        elif field == "shipping_delay_days":
            role, timing = "outcome; future shifted target; delay-history extension only when published", "end_of_week_t_plus_1"
        elif field in ("date", "route_id"):
            role, timing = "join/split key", "static_or_week_key"
        elif field in ("freight_cost_usd", "carbon_emissions_tonnes"):
            role, timing = "exclude primary inputs pending timing/lineage review", "retrospective_week_t"
        elif any(field.endswith("_" + k) for k in ("country", "region", "income_group", "iso3", "population", "gdp_per_capita", "port_capacity_index", "logistics_performance_index", "trade_dependency_score")) or field in ("shipping_method", "trade_route_type", "distance_km", "estimated_transit_days"):
            role, timing = "static metadata/extension; fictional numeric country attributes", "static"
        elif field == "events_warmup":
            role, timing = "audit only; always zero", "static"
        else:
            role, timing = "known current extended field, excluded from primary A/B", "end_of_week_t"
        if field == "shipping_delay_days":
            units, mechanism = "days, 0..21", "structural on-schedule gate or top-coded lognormal response to latent current stress + fresh noise"
        elif field == "route_status":
            units, mechanism = "categorical", "derived only after delay rounding: <5, [5,12), >=12"
        elif field in ("port_congestion_index", "container_availability_index", "weather_disruption_score", "geopolitical_risk_score"):
            units, mechanism = "index points 0..100", "noisy current latent-state measurement; no realized delay input"
        elif field.endswith("active_event_risk"):
            units, mechanism = "severity points >=0, may exceed100", "current regional risk threshold severity; one episode per region maximum"
        elif field.endswith("active_event_count"):
            units, mechanism = "integer 0/1", "current regional risk threshold activity"
        elif field in ("covid_supply_shock_active", "russia_ukraine_war_active"):
            units, mechanism = "binary, always0", "disabled legacy flags; NOT historical reconstructions"
        elif field == "fuel_cost_index":
            units, mechanism = "USD/barrel under legacy index name", "canonical shared synthetic oil price rounded2"
        elif field == "commodity_price_index":
            units, mechanism = "index0..100", "shared global-demand stress measurement"
        elif field in ("natural_gas_price", "steel_price", "wheat_price", "copper_price"):
            units = "USD/MMBtu" if field == "natural_gas_price" else "USD/tonne"
            mechanism = "positive shared log-price mean-reverting factor"
        elif field == "trade_volume_tonnes":
            units, mechanism = "tonnes/week", "statistical origin dispatch throughput; no demand/backlog or cargo-conservation claim"
        elif field == "freight_cost_usd":
            units, mechanism = "USD per20-tonne representative shipment", "mode/distance/fuel/current stress hypothesis; excludes realized delay"
        elif field == "carbon_emissions_tonnes":
            units, mechanism = "tonnes CO2e/week", "exported dispatch tonnes x km x mode gCO2e/tonne-km /1e6; no idle emissions"
        elif field == "distance_km":
            units, mechanism = "km", "hypothetical feasible-mode corridor distance, not recovered shipping lane"
        elif field == "estimated_transit_days":
            units, mechanism = "days", "declared mode travel/handling approximation; unrelated to actual cargo tracking"
        elif field.endswith("gdp_per_capita"):
            units, mechanism = "fictional USD/person", "constant country scenario attribute, not national statistics"
        elif field.endswith("population"):
            units, mechanism = "fictional persons", "constant positive integer country scenario attribute"
        elif field.endswith(("capacity_index", "performance_index", "dependency_score")):
            units, mechanism = "fictional index0..100", "constant country scenario metadata; not a physical terminal capacity"
        else:
            units, mechanism = "identifier/category", "canonical static mapping or simulation calendar"
        out.append(dict(field=field, units=units, mechanism=mechanism, forecast_role=role, available_at=timing))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Preserving prior deliverables: use a NEW output directory")
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    source_bytes = SOURCE.read_bytes()
    schema = next(csv.reader(io.StringIO(source_bytes.decode("utf-8-sig"))))
    country_map, routes, topology_seed = topology(config)
    calibration = calibrate(config, routes)
    rows, audit = simulate(config, schema, country_map, routes, calibration)
    checks = validate(rows, config, schema, country_map, routes, audit)
    prefix, _ = simulate(config, schema, country_map, routes, calibration, weeks=52)
    assert rows[:len(prefix)] == prefix
    checks.append("future truncation: independent first52-week simulation exactly equals full candidate prefix")
    # Changing only delay-noise streams must leave ALL observed predictors unchanged.
    # Stream isolation is verified directly with a controlled RNG substitution below.
    original_stream = globals()["stream"]
    def altered_stream(seed, name):
        return original_stream(seed + 1 if name in ("delay", "zero") else seed, name)
    globals()["stream"] = altered_stream
    try:
        changed, _ = simulate(config, schema, country_map, routes, calibration, weeks=2)
    finally:
        globals()["stream"] = original_stream
    for original, altered in zip(rows, changed):
        assert {k: v for k, v in original.items() if k not in ("shipping_delay_days", "route_status")} == {k: v for k, v in altered.items() if k not in ("shipping_delay_days", "route_status")}
    checks.append("independent delay/zero-stream perturbation leaves all46 non-outcome columns unchanged")
    report = diagnostics(rows, audit, config, routes)
    candidate = csv_bytes(sorted(rows, key=lambda r: (int(r["route_id"][1:]), r["date"])), schema)
    assert len(list(csv.DictReader(io.StringIO(candidate.decode())))) == 31300
    assert sha(SOURCE.read_bytes()) == sha(source_bytes)
    checks += ["CSV round-trip exactly31,300 data rows /48 ordered columns", "original merged source SHA256 unchanged"]
    fields = field_dictionary(schema)
    outputs = {
        "supply_chain_disruption_synthetic_candidate_v2.csv": candidate,
        "annual_class_mix.csv": csv_bytes(report["annual_mix"]),
        "partition_class_mix.csv": csv_bytes(report["partition_mix"]),
        "global_class_mix.csv": csv_bytes([report["global_mix"]]),
        "route_heterogeneity.csv": csv_bytes(report["route_heterogeneity"]),
        "synthetic_routes.csv": csv_bytes(routes),
        "fictional_country_metadata.csv": csv_bytes(list(country_map.values())),
        "regional_event_history.csv": csv_bytes(audit["regions"]),
        "field_dictionary_and_lineage.csv": csv_bytes(fields),
        "config.json": (json.dumps(config, indent=2) + "\n").encode(),
        "diagnostics.json": (json.dumps(report, indent=2) + "\n").encode(),
    }
    # Latent terminal history is summarized, not exported as a tempting model input.
    manifest = dict(synthetic=True, provisional=True, type="educational statistical simulation, NOT physical queue model",
        seed=config["seed"], configuration=config, calibration=calibration,
        streams=dict(topology=topology_seed, **audit["stream_seeds"]),
        stream_derivation="SHA256(master_seed:name) integer -> Python random.Random; standard-library replacement for SeedSequence",
        environment=dict(python=sys.version, executable=sys.executable, platform=platform.platform(), dependencies="standard library only"),
        source_sha256=sha(source_bytes), source_used_for="48-column header only; no empirical calibration",
        generator_sha256=sha(Path(__file__).read_bytes()), config_sha256=sha(CONFIG.read_bytes()),
        generation_order="stationary current states -> shared commodities/events -> current covariates -> independent current delay innovation/gate -> rounded delay -> status; no future reads",
        checks=checks, forecast_export_created=False, model_training_performed=False,
        timing=dict(issue="end of week t", operational_fields="available end of t, provisional", finalized_delay_and_status="available end of t+1, provisional",
                    next_week_target="delay at same route,date+7; not exported here", excluded="status, hidden states, future outcomes/events; cost/emissions pending timing audit"),
        partition_note="Mix-only diagnostic using eligible target dates from indexes2..625, 399fit/100validation/125test. NOT a sealed test performance assessment. No future model scores; maturity purging still required.",
        artifact_sha256={name: sha(content) for name, content in outputs.items()},
        scope_changes=["physical queue proposal replaced by explicit stationary statistical latent stress",
                       "user-requested approximate class marginals now intentional benchmark design",
                       "4% structural on-schedule atom; lognormal positive delays top-coded at21days",
                       "one fixed seed/scenario; no historical shock reconstruction; no annual balancing or end-period shock"],
        all_design_checks_retained=True)
    outputs["manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    outputs["specification.md"] = specification(config, calibration).encode()
    outputs["review.md"] = review(config, calibration, report, checks).encode()
    # Save an audit snapshot of source (run from repo for ROOT-relative paths).
    outputs["generator_source_snapshot.py"] = Path(__file__).read_bytes()
    args.output.mkdir(parents=True)
    for name, content in outputs.items():
        with (args.output / name).open("xb") as handle:
            handle.write(content)
    print(json.dumps(dict(output=str(args.output), checks=checks, global_mix=report["global_mix"],
        annual_mix=report["annual_mix"], partition_mix=report["partition_mix"], final30=report["final_30"],
        temporal=report["temporal_correlations"], forward=report["within_route_current_observable_vs_next_week_delay"],
        cap_count=report["top_coded_count"], tolerance_misses=[r for r in report["design_tolerance_checks"] if not r["passed"]]), indent=2))


def specification(config, cal):
    return f"""# Educational synthetic candidate v2: frozen design

This supersedes the accepted plan's generation mechanism for this candidate only. It is a statistical simulation of weekly service conditions, **not a physical queue/capacity or shipment inventory model**. Both earlier previews and all original source data remain separate. No claim is made about original dataset provenance; failure to find forward signal alone does not establish fabricated data.

## Mechanism

For each route, terminal and event region, standardized state evolves x[t]=phi*x[t-1]+sqrt(1-phi²)*epsilon[t], with independent standard-normal innovations. States initialize stationary, then run104 hidden weeks. Route phi=.82, terminal phi=.75, regional-risk phi=.78, weather phi=.45. There are50 route states, mode-specific shared country terminals, and5 event regions. Fixed route biases are drawn once. All parameters are educational hypotheses.

For a route, T is the normalized sum of its two terminal states. R and W are normalized sums over unique endpoint regions (same region counted once). Each has stationary variance1. Composite stress Z=sqrt(.04)*route_bias+sqrt(.44)*route_state+sqrt(.20)*T+sqrt(.16)*R+sqrt(.06)*W+sqrt(.10)*fresh_noise. The common pathways appear once; no extra additive event penalty double counts R. Predictors are noisy current-state measurements, generated before independent delay noise: congestion=clip(50+17*(.8*route_state+.6*T)+N(0,12²)); availability=clip(70-13*(.8*route_state+.6*T)+noise); risk=clip(40+18*R+noise); weather=clip(30+15*W+noise). Scores are rounded2. No score uses current or future realized delay.

With independent probability.04 the route-week is on schedule, delay=0 (a structural atom, not noise clipping). Otherwise raw_delay=exp(mu+sigma*Z), then top-code at21days and round2. Published status is derived last: Normal<5, Delayed[5,12), Disrupted>=12. There is no clipping-at-zero Gaussian mechanism in this candidate; positive lognormal values and a declared zero gate replace it. Positive delays arbitrarily close to0 are possible, but rare under the chosen scale; 0..21 is support, not a requirement to fill every narrow interval uniformly.

Calibration uses a known finite mixture of50 Gaussian route marginals. Conditional on drawn route offsets b[r], Z~N(sqrt(.04)*b[r],.96). Solve the mixture CDF at (0.64-.04)/.96 and (0.968-.04)/.96, obtaining q_low/q_high; mu+sigma*q_low=log(4.995), mu+sigma*q_high=log(11.995). These account for rounded-delay class boundaries. Parameters are mu={cal['log_delay_location']:.12f}, sigma={cal['log_delay_scale']:.12f}. Expected marginal class proportions are64/32.8/3.2%; expected top-code share={100*cal['expected_cap_probability']:.4f}%. This is analytic distribution design, with no sampled outcomes or per-year ranks. Correlation of shared Gaussian states affects uncertainty/dependence, not each route's stationary marginal; same-region endpoint normalization is essential. Finite realized annual/global proportions may differ. Parameters and tolerance rules were fixed before sampling outcomes; no pilot, reroll or retrospective adjustment occurred.

Current noisy states inform a future state because E[x[t+1]|x[t]]=phi*x[t], while next-week innovations remain unknown. Thus forward predictability is an intentional design property. Histories may denoise states but no improvement of B over A is promised. The lognormal response is nonlinear and there are multiple partially observed states, an independent on-schedule gate and fresh outcome noise. This process is not an exact single-feature encoding of delay. Fixed route means add heterogeneity but temporal diagnostics also remove those means.

## Events, dispatch, geography and economics

Regional event activity is the current latent risk crossing .75. Active severity=20+40*(risk-.75), otherwise0. There is at most one active episode per region; durations are threshold excursions, with no future end date available. Gaussian regional risk also represents diffuse geopolitical pressure outside named active episodes. This is a simplified statistical event representation, not a calibrated onset/recovery point process. Event indicators/severities are shared consistently across all routes touching the region. The pandemic/war legacy flags are constant0: no historical event reconstruction.

50 synthetic route identities replace source route definitions:25Sea,15Air,5Road,5Rail. All intercontinental pairs use Sea/Air; Road/Rail are US–Canada or Germany–France corridors. Synthetic terminal IDs denote shared statistical handling conditions, not recovered real ports. Sea distances use a declared conservative detour of1.8*great-circle distance+800km between approximate coastal locations; Air uses1.05*great-circle; land corridors use800/1000km. These are hypothetical feasible-mode distances, not validated shipping lanes. Transit is ceil(distance/mode_speed)+handling days (Sea550km/day+4, Air7000+2, Road600+1, Rail500+2). Departure-cohort inventory is not tracked. Country scores/GDP/populations are fictional internally consistent metadata, never national statistics or empirically causal capacity priors.

Trade volume is a positive log-linear weekly dispatch surrogate using mode scale, fixed route multiplier, current global demand, current terminal/risk/weather pressures and independent noise. It is neither latent demand nor conserved throughput from a queue. Costs are mode/distance/fuel/current-stress based per20-tonne shipment; emissions use exported dispatch tonnes*km*mode gCO2e/tonne-km/10^6. No idle emissions or operational treatment is modeled. All rates are hypotheses. Shared positive prices use stationary log factors; fuel_cost_index aliases the shared oil USD/barrel price. Gas is USD/MMBtu; steel/wheat/copper USD/tonne. See config.json for every registered coefficient and field_dictionary_and_lineage.csv for all48 fields.

## Timing and downstream contract

At end of week t, current operational scores/events/prices are assumed available. Finalized delay[t] and status[t] become available at end of t+1; these are provisional reporting assumptions. This CSV is retrospective, not an as-of feature matrix. Status remains reporting only and is excluded from every forecast input set. Latest finalized delay available for an issue at end of t is delay[t-1].

Future A7: geopolitical_risk_score, port_congestion_index, weather_disruption_score, origin_active_event_risk, destination_active_event_risk, covid_supply_shock_active, russia_ukraine_war_active. The last2 are constant here, disclosed rather than imputed historical effects. Future B19 adds lag1/delta1/roll4_mean/roll4_max of congestion/weather/risk. Histories use only currently available observations, partial windows up to4, drop first/last observed week. Shift target to same route,date+7 and use target dates for399fit/100validation/125test target-week partitions, all routes together. Purge labels not published at first validation/test issue time. No forecasting export, feature fitting, model training or performance assessment is included in this candidate.

Advisor downstream evaluation remains continuous regression, mapped5/12 classifications, then financial policy using predicted delay to decide and actual next-week delay for modeled cost. Penalties0/10000/50000USD; mode Z/k: Road12000/4, Rail15000/5, Air20000/3, Sea25000/7. These are exercise assumptions per route-week representative decision, not measured savings or effects. Policy evaluation is deferred.

## Scope and audit gates

Target mix and delay range were user-requested benchmark design goals, superseding the earlier plan's no-marginal-target preference. Predeclared tolerances: global ±2pp Normal/Delayed, ±.8pp Disrupted; annual ±5pp Normal/Delayed, ±1.5pp Disrupted; last30-week disruption-rate/global-rate<=1.5. All years and misses retained. These tolerances are review criteria, not significance intervals. No annual exact matching, terminal end shock, year-specific normalization or selected quiet/severe seed. Seed101 follows the existing preview, but this is a different mechanism and does not reproduce its first observations. Dates after the request date are simulation labels, not future observations.

The queue-conservation proposal, fully causal event/capacity mechanism, physical transit delays, calibrated national attributes, multiple seeds/scenarios, regime changes, feature tables, model/policy evaluation and empirical realism validation remain deferred. Intentional stationary stress avoids any built-in final-period disruption spike, but random clusters remain possible. A single candidate cannot establish robust forecast skill or real-world validity. Because full candidate marginals are inspected for design review, future reported forecasting tests must be labeled synthetic benchmarks under this frozen design; never tune the generator using their model scores.
"""


def review(config, calibration, report, checks):
    gm, last = report["global_mix"], report["final_30"]
    table = "| Year | Rows | Normal n (%) | Delayed n (%) | Disrupted n (%) |\n|---|---:|---:|---:|---:|\n"
    for row in report["annual_mix"]:
        table += f"| {row['scope']} | {row['n']} | " + " | ".join(f"{row[k+'_count']} ({row[k+'_pct']:.2f}%)" for k in LABELS) + " |\n"
    misses = [r for r in report["design_tolerance_checks"] if not r["passed"]]
    top = report["top_coded_count"]
    return f"""# PROVISIONAL educational synthetic candidate v2

[31,300-row,48-column candidate](supply_chain_disruption_synthetic_candidate_v2.csv) | [Specification and assumptions](specification.md) | [Config](config.json) | [Manifest/checks](manifest.json) | [Diagnostics](diagnostics.json) | [All-field dictionary and availability](field_dictionary_and_lineage.csv)

**Statistical simulation, not a physical queue model or empirical shipping data.** Fifty routes x626 Sundays,2015-01-04–2026-12-27. Seed101,104 hidden burn-in weeks, one stationary scenario. Both earlier previews and original datasets are preserved. No model training, model forecasts, forecast scores, commits or publication. Original provenance remains unverified; weak forward signal does not prove fake data.

## Class composition

Requested64% Normal/32.8% Delayed/3.2% Disrupted. Actual: {gm['Normal_pct']:.2f}% / {gm['Delayed_pct']:.2f}% / {gm['Disrupted_pct']:.2f}%, derived from rounded delay using <5,[5,12),>=12. Mixture-calibrated distribution parameters were solved analytically before weekly outcomes, not fitted to outcomes or model scores. Every year is retained; no per-year rank allocation.

{table}

[Annual counts/percentages](annual_class_mix.csv) | [Chronological target-partition composition](partition_class_mix.csv) | [Global counts](global_class_mix.csv)

Predeclared tolerance checks: {len(misses)} miss(es) of{len(report['design_tolerance_checks'])}; details, including all misses, remain in diagnostics.json. Global ±2pp Normal/Delayed,±.8pp Disrupted; annual ±5pp Normal/Delayed,±1.5pp Disrupted. Last30-week rate-ratio<=1.5 review criterion: {'PASS' if report['final30_rate_ratio_passed'] else 'MISS — retained without adjustment'}.

Final30 weeks contain{last['Disrupted_count']} disruptions among1500 rows ({last['Disrupted_pct']:.2f}% row rate), or{last['per_week_disruptions_final30']:.2f} per week vs{last['per_week_disruptions_full']:.2f} overall. They account for{last['disruption_share_pct']:.2f}% of all disruptions versus{last['exposure_share_pct']:.2f}% of route-week exposure; rate ratio={last['rate_ratio_to_global']:.3f}. There is no special final-period shock or adjustment.

## Spread and clipping disclosure

Delay summary: {json.dumps(report['delay_summary'], sort_keys=True)}.

Explicit on-schedule structural zeros: {report['structural_zero_count']} ({100*report['structural_zero_count']/gm['n']:.2f}%). Positive delays use a lognormal response to stationary stress, with an independent4% on-schedule gate. True top-coding at21days affects{top} rows ({100*top/gm['n']:.3f}%); published exactly21 count={report['published_at_21_count']} (may additionally reflect rounding). The uncapped distribution, including structural zeros: {json.dumps(report['uncapped_delay_summary'], sort_keys=True)}. Its tail is disclosed, not silently removed. The21-day cap is an educational range convention, not an established maximum physical delay.

## Forward-signal mechanism and diagnostics

Current route, shared-terminal, regional-risk and weather states persist stochastically and affect positive delay; observations measure these states with12-point Gaussian noise. Future states have new independent innovations, plus new outcome noise and an independent on-schedule gate. Current/future realized delay never generates predictors. This deliberately permits forward signal while retaining uncertainty. It does not guarantee any model's accuracy or B's advantage. Independent52-week regeneration preserved the full candidate prefix; perturbing only delay/zero streams left all46 other columns unchanged.

Lag1 correlations (pooled and route-demeaned): {json.dumps(report['temporal_correlations'], sort_keys=True)}.

Route-demeaned current-observable vs next-week delay correlations (descriptive associations, **not forecasting scores**): {json.dumps(report['within_route_current_observable_vs_next_week_delay'], sort_keys=True)}.

Shared-endpoint dependence (all route pairs grouped from topology, not selected by outcomes): {json.dumps(report['shared_endpoint_dependence'], sort_keys=True)}.

Event diagnostics: {json.dumps(report['event_diagnostics'], sort_keys=True)}. Episodes are threshold excursions with recovery, not known future durations. [Route mean delay and disruption rates](route_heterogeneity.csv) distinguish fixed heterogeneity from temporal persistence. [Synthetic route/terminal crosswalk](synthetic_routes.csv), [fictional country metadata](fictional_country_metadata.csv), and [regional event observations](regional_event_history.csv) document shared keys. No terminal identities were inferred from original data.

## Review and limits

Please review the requested mix/spread, temporal dependence, explicit structural-zero gate and21-day top-coding, the stationary statistical approximation, and provisional week-later delay publication. Country numerical metadata, travel/cost/emissions rates and event mechanisms are hypotheses. Annual balance and observed associations do not establish physical realism. Full physical queues/cargo conservation, multiple-seed robustness, A/B feature exports, maturity-aware partitions, model fitting and financial policy assessment remain separate future work. Reporting-only status must stay out of forecast feature sets; current delay history requires its publication lag. Two legacy historical-shock flags are constant0 here, so A7 has five varying inputs.

Passed implementation checks:
{chr(10).join('- '+item for item in checks)}

Source: scripts/synthetic/generate_candidate_v2.py; parameters: configs/synthetic/candidate_v2.json. A generator source snapshot is saved for audit. Reproduce with Python3.11–3.13 from repository root using `python scripts/synthetic/generate_candidate_v2.py --output <new-directory>`. Standard library only, no project dependency changes. Existing directories are never overwritten.
"""


if __name__ == "__main__":
    main()
