"""Generate ONLY the five-row synthetic review preview; Python standard library.

Run from repository root with Python 3.11-3.13:
  python scripts/synthetic/generate_preview.py --output <artifacts>/synthetic-preview
No training, source mutations, scenario grids, or full-data generation.
"""
import argparse
import csv
import hashlib
import io
import json
import math
import platform
import random
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "configs/synthetic/preview_v1.json"
SOURCE = ROOT / "data/preprocessed/archive/supply_chain_disruption.csv"
STREAMS = ("global", "regional", "weather", "events", "demand", "capacity",
           "prices", "measurement", "delay")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def bounded(x):
    return min(100, max(0, x))


def status(delay):
    return "Normal" if delay < 5 else "Delayed" if delay < 12 else "Disrupted"


def queue_step(backlog, arrivals, capacity):
    if min(backlog, arrivals, capacity) < 0:
        raise ValueError("Queue inputs must be nonnegative")
    service = min(backlog + arrivals, capacity)
    remaining = backlog + arrivals - service
    assert math.isclose(backlog + arrivals, service + remaining, abs_tol=1e-8)
    return service, remaining


def simulate(config, schema):
    """Forward-only state updates. Hidden burn-in is never exported as data."""
    assert 1 <= config["rows"] <= 26, "Review previews are limited to 26 weeks"
    p = config["parameters"]
    seeds = {name: int(sha(f'{config["seed"]}:{name}'.encode()), 16) for name in STREAMS}
    rng = {name: random.Random(value) for name, value in seeds.items()}
    terminals = config["terminals"]
    countries = config["countries"]
    route = config["route"]
    assert route["shipping_method"] == "Sea" and route["distance_km"] > 0
    assert route["estimated_transit_days"] > 0
    assert [t["country"] for t in terminals] == [route["origin_country"], route["destination_country"]]
    regions = list(dict.fromkeys(countries[t["country"]]["event_region"] for t in terminals))
    regional, weather, events = ({g: 0.0 for g in regions} for _ in range(3))
    backlog = {t["id"]: 0.0 for t in terminals}
    log_prices = {name: math.log(value) for name, value in p["price_means"].items()}
    common = 0.0
    rows, retained_ledger, metadata = [], [], []
    max_backlog = 0.0
    queue_checks = 0
    start = date.fromisoformat(config["start_date"])
    assert start.weekday() == 6
    for step in range(-config["burn_in_weeks"], config["rows"]):
        week = start + timedelta(weeks=step)
        common = p["global_phi"] * common + rng["global"].gauss(0, p["global_sd"])
        for g in regions:
            regional[g] = p["regional_phi"] * regional[g] + rng["regional"].gauss(0, p["regional_sd"])
            weather[g] = p["weather_phi"] * weather[g] + rng["weather"].gauss(0, p["weather_sd"])
            if events[g] > 0:
                if rng["events"].random() < p["event_recovery_probability"]:
                    events[g] = 0.0
            elif rng["events"].random() < p["event_onset_probability"]:
                events[g] = rng["events"].uniform(p["event_severity_min"], p["event_severity_max"])
        adverse_weather = {g: min(1, max(0, p["weather_base"] + weather[g])) for g in regions}
        prices = {}
        for name, mean in p["price_means"].items():
            log_prices[name] = (math.log(mean) + p["price_phi"] * (log_prices[name] - math.log(mean))
                                + p["price_global_loading"] * common + rng["prices"].gauss(0, p["price_log_sd"]))
            prices[name] = round(math.exp(log_prices[name]), 4)
        commodity = bounded(p["commodity_stress_base"] + p["commodity_stress_loading"] * common)
        log_demand = (common + p["regional_demand_weight"] * sum(regional.values()) / len(regions)
                      + rng["demand"].gauss(0, p["demand_log_sd"]))
        # Reference demand is the zero-driver median; no lognormal mean correction.
        demand = p["mean_demand_tonnes"] * math.exp(log_demand)
        arrival = demand
        stages = []
        for terminal in terminals:
            g = countries[terminal["country"]]["event_region"]
            event_active = int(events[g] > 0)
            capacity = max(p["capacity_floor_tonnes"], terminal["nominal_capacity"] * math.exp(
                -p["weather_capacity_coefficient"] * adverse_weather[g]
                + math.log(1 - p["event_capacity_loss"]) * event_active
                + rng["capacity"].gauss(0, p["capacity_log_sd"])))
            previous = backlog[terminal["id"]]
            service, remaining = queue_step(previous, arrival, capacity)
            backlog[terminal["id"]] = remaining
            stages.append(dict(terminal=terminal["id"], previous_backlog=previous, arrivals=arrival,
                               capacity=capacity, service=service, backlog=remaining,
                               clearance_days=7 * remaining / capacity,
                               utilization=service / capacity))
            # Destination handles origin dispatch in same week: zero travel-lag approximation.
            arrival = service
            queue_checks += 1
            max_backlog = max(max_backlog, remaining)
        qdays = sum(s["clearance_days"] for s in stages)
        surprise = (rng["delay"].uniform(p["surprise_min_days"], p["surprise_max_days"])
                    if rng["delay"].random() < p["surprise_probability"] else 0)
        # Standard Student-t from a standard normal and independent chi-square.
        df = p["delay_t_df"]
        noise = rng["delay"].gauss(0, 1) / math.sqrt(rng["delay"].gammavariate(df / 2, 2) / df)
        delay = round(max(0, p["baseline_delay_days"] - p["schedule_slack_days"] + qdays + surprise
                          + p["delay_scale_days"] * (1 + p["delay_queue_scale_coefficient"] * qdays) * noise), 2)
        utilization = sum(s["utilization"] for s in stages) / len(stages)
        noisy = lambda value: round(bounded(value + rng["measurement"].gauss(0, p["measurement_sd_points"])), 2)
        row = dict(date=week.isoformat(), **route, shipping_delay_days=delay, route_status=status(delay),
                   port_congestion_index=noisy(100 * utilization),
                   container_availability_index=noisy(100 - 70 * utilization),
                   weather_disruption_score=noisy(100 * sum(adverse_weather.values()) / len(regions)),
                   geopolitical_risk_score=noisy(sum(events.values()) / len(regions)),
                   trade_volume_tonnes=round(stages[0]["service"], 2),
                   freight_cost_usd=round(p["representative_shipment_tonnes"] * route["distance_km"]
                       * p["freight_usd_per_tonne_km"] * (1 + p["freight_fuel_loading"]
                       * (prices["oil_usd_per_barrel"] / p["price_means"]["oil_usd_per_barrel"] - 1)
                       + p["freight_scarcity_loading"] * utilization), 2),
                   carbon_emissions_tonnes=round(stages[0]["service"] * route["distance_km"]
                       * p["emission_g_co2e_per_tonne_km"] / 1e6, 2),
                   covid_supply_shock_active=0, russia_ukraine_war_active=0, events_warmup=0,
                   fuel_cost_index=round(prices["oil_usd_per_barrel"], 2),
                   commodity_price_index=round(commodity, 2),
                   **{name: value for name, value in prices.items() if name != "oil_usd_per_barrel"})
        for prefix, country in zip(("origin", "destination"), (route["origin_country"], route["destination_country"])):
            row.update({f"{prefix}_{key}": value for key, value in countries[country].items()})
            severity = events[countries[country]["event_region"]]
            row[f"{prefix}_active_event_count"] = int(severity > 0)
            row[f"{prefix}_active_event_risk"] = round(severity, 2)
        assert set(row) == set(schema) and len(schema) == 48
        assert all(math.isfinite(v) for v in row.values() if isinstance(v, (float, int)))
        assert min(delay, row["trade_volume_tonnes"], row["carbon_emissions_tonnes"], row["freight_cost_usd"]) >= 0
        assert all(0 <= row[k] <= 100 for k in ("port_congestion_index", "container_availability_index", "weather_disruption_score", "geopolitical_risk_score", "commodity_price_index"))
        assert all(value > 0 for value in prices.values())
        assert stages[1]["arrivals"] == stages[0]["service"]
        if step >= 0:
            rows.append(row)
            retained_ledger.append(dict(date=week.isoformat(), demand_tonnes=demand, stages=stages,
                                        surprise_delay_days=surprise, delay_noise=noise))
            metadata.append(dict(date=week.isoformat(), prices=prices, event_severity=dict(events),
                                 operational_available_at=week.isoformat(),
                                 finalized_delay_and_status_available_at=(week + timedelta(days=7)).isoformat()))
    return rows, dict(stream_seeds=seeds, ledgers=retained_ledger, weekly_shared_metadata=metadata,
                      queue_conservation_checks=queue_checks, max_backlog_all_weeks_tonnes=max_backlog,
                      final_backlog_tonnes=backlog)


def validate(rows, audit, schema, config):
    """Structural checks plus targeted edge cases; no statistical skill claims."""
    assert len(rows) == config["rows"] and len({(r["date"], r["route_id"]) for r in rows}) == config["rows"]
    assert [r["date"] for r in rows] == [(date.fromisoformat(config["start_date"]) + timedelta(weeks=i)).isoformat() for i in range(config["rows"])]
    assert (status(4.99), status(5), status(11.99), status(12)) == ("Normal", "Delayed", "Delayed", "Disrupted")
    assert queue_step(2, 0, 1) == (1, 1)
    assert queue_step(2, 3, 0) == (0, 5)
    assert queue_step(0, 0, 0) == (0, 0)
    assert queue_step(8, 3, 20) == (11, 0)
    assert bounded(-1e20) == 0 and bounded(1e20) == 100
    for row, shared, ledger in zip(rows, audit["weekly_shared_metadata"], audit["ledgers"]):
        assert len(row) == len(schema) == 48 and row["route_status"] == status(row["shipping_delay_days"])
        assert row["fuel_cost_index"] == round(shared["prices"]["oil_usd_per_barrel"], 2)
        for prefix in ("origin", "destination"):
            country = row[f"{prefix}_country"]
            for key, value in config["countries"][country].items():
                assert row[f"{prefix}_{key}"] == value
            region = row[f"{prefix}_event_region"]
            assert row[f"{prefix}_active_event_risk"] == round(shared["event_severity"][region], 2)
            assert row[f"{prefix}_active_event_count"] == int(shared["event_severity"][region] > 0)
        assert row["trade_volume_tonnes"] == round(ledger["stages"][0]["service"], 2)
    return ["48-column exact source header/order", "consecutive unique Sunday route-weeks",
            "nonnegative flows/delays and finite values; positive capacities/prices",
            "bounded observation scores and exact rounded-delay status; 5/12 boundaries",
            "all-stage queue conservation and origin-dispatch/destination-arrival continuity",
            "country/event/shared-price consistency", "zero demand/capacity, queue drain, extreme score bounds"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source_bytes, config_bytes = SOURCE.read_bytes(), CONFIG.read_bytes()
    config = json.loads(config_bytes)
    schema = next(csv.reader(io.StringIO(source_bytes.decode("utf-8-sig"))))
    rows, audit = simulate(config, schema)
    checks = validate(rows, audit, schema, config)
    again, again_audit = simulate(config, schema)
    assert rows == again and audit == again_audit
    checks.append("identical in-memory replay with fixed seed and named streams")
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=schema, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    csv_bytes = buffer.getvalue().encode("utf-8")
    parsed = list(csv.DictReader(io.StringIO(csv_bytes.decode())))
    assert len(parsed) == 5 and list(parsed[0]) == schema
    assert sha(SOURCE.read_bytes()) == sha(source_bytes)
    checks.extend(["CSV round-trip: exactly five data rows", "source merged CSV unchanged"])
    manifest = dict(synthetic=True, scope="FIVE-ROW REVIEW PREVIEW ONLY", config=config,
                    schema=schema, source_used_for="header order only; no fitting/calibration",
                    calibration_interval=None, source_sha256=sha(source_bytes), config_sha256=sha(config_bytes),
                    generator_sha256=sha(Path(__file__).read_bytes()), csv_sha256=sha(csv_bytes),
                    python=sys.version, executable=sys.executable, platform=platform.platform(),
                    dependencies="Python standard library only; no external packages",
                    stream_derivation="SHA256(ASCII master_seed:name) as integer -> random.Random; replaces NumPy SeedSequence for dependency-free preview",
                    checks=checks, audit=audit,
                    mechanism_registry={"global": "demand and commodity prices; fuel affects cost only",
                        "regional": "demand", "weather_and_events": "terminal capacity, then queue clearance; no extra direct delay term",
                        "surprise": "distinct local additive service delay only",
                        "terminal_mapping": "fictional hubs, not inferred source ports"},
                    availability={"operational_scores_events_prices": "end of current week (provisional)",
                        "delay_and_status": "end of following week (provisional)",
                        "route_status": "reporting-only; exclude from every future forecast feature set",
                        "cost_emissions": "exclude until lineage/timing review"})
    selected = ["date", "trade_volume_tonnes", "port_congestion_index", "container_availability_index",
                "weather_disruption_score", "shipping_delay_days", "route_status"]
    table = "| " + " | ".join(selected) + " |\n|" + "---|" * len(selected) + "\n"
    table += "\n".join("| " + " | ".join(str(row[k]) for k in selected) + " |" for row in rows)
    note = f"""# SYNTHETIC five-week review preview

[Five-row CSV](supply_chain_disruption_synthetic_preview.csv) · [Parameters, provenance and audit](manifest.json)

Seed {config['seed']}, fixed before first generation. These are the first five retained consecutive Sundays after {config['burn_in_weeks']} hidden weeks; no seed search, handpicked rows or class balancing. India → United States, Sea, fictional 18,000 km sea corridor / 35 scheduled days. R1 is a synthetic replacement identity, not the original rail route. All 48 original columns retain their original order; dates use canonical ISO format.

{table}

## What the numbers mean

Demand arrives at fictional SYN_IND_SEA_01. Dispatch then reaches fictional SYN_USA_SEA_01 in the same modeled week: an explicit zero-travel-lag stage approximation, despite the scheduled transit metadata. Each stage serves min(previous backlog + arrivals, capacity), carrying any remainder forward. Trade volume is origin dispatch, not end-to-end deliveries. Delay is a representative route-week service-conditions metric: max(0, 3-day baseline − 1-day schedule slack + sum of 7×backlog/capacity + distinct local surprise + centered t(5) noise), rounded to two decimals. It is not the eventual transit delay of a departure cohort. Previous workload can affect later weeks; spare capacity can clear it. Neither monotonic delay nor certain persistence is imposed.

Global/regional demand factors and regional weather evolve forward; regional events recover probabilistically without future end-date exposure. Weather/events affect capacity only, then delay through backlog. Measurement scores are noisy and clipped, not exact delay encodings. Delay noise scale increases with queue clearance time. Capacity noise is independent; global factors affect demand and prices, not capacity again. One route owns each terminal in this preview, so no allocation ambiguity arises.

Delay and reporting-only status provisionally finalize one week later; week-t scores/events/prices are assumed available at the end of t. The CSV is a retrospective outcome table, not an as-of forecasting table. Sidecar dates record these availability assumptions. Status uses rounded delay: Normal <5, Delayed 5–<12, Disrupted ≥12. **Exclude route_status from future forecasting inputs**, even after publication. Forecast labels/features are deferred; cost/emissions need timing review before feature use.

## Units, provenance and scope

All country numeric attributes are fictional scenario constants, including GDP/person (USD), population (persons) and scores (0–100); they are not national statistics. Country names, ISO codes and region mappings identify geography. Nominal capacities are declared terminal hypotheses, not inferred ports or national totals; country capacity scores are metadata only in this subset. Prices are synthetic USD/barrel (legacy fuel_cost_index), USD/MMBtu gas, and USD/tonne steel/wheat/copper. Commodity stress is 0–100. Event risk is sum of published severities (at most one active event per region here). Costs are USD per fixed 20-tonne shipment. Emissions are dispatched tonnes × km × 10 g CO2e/tonne-km / 10^6, in tonnes CO2e; no idle emissions. All these units/rates are assumptions. Mean-demand configuration names the zero-driver median, without a lognormal mean correction.

All parameters and stream seeds are embedded in manifest.json. No source values were fitted or calibrated: the original merged CSV supplies its header only. Baseline, slack, mode, terminal capacities and topology are fixed for this one route, allowing route heterogeneity in a future extension but not demonstrating it here. Major legacy scenario flags are zero throughout (disabled); events_warmup=0 because simulated event history is complete. Physical burn-in is separate from event-source coverage.

Departures/deferred work: 1 route instead of 50; 5 retained weeks instead of 626; no cross-route shared-terminal contention, route-parameter sampling, full joins/raw exports, multi-event overlap, demand seasonality, scenario grid, historical shock schedules, train/test splits, forecast export, model training, policy evaluation, statistical calibration or realism/forecasting claims. The plan's full 104-week burn-in is retained (109 total simulated weeks, two terminals, two regions); burn-in rows are not exported. Named SHA-256-derived standard-library streams replace NumPy SeedSequence to avoid dependencies. No backlog cap or forced delay maximum is applied. Five rows illustrate mechanism coherence, **not evidence of forecast accuracy, real-world realism or long-run queue stability**. A network stability audit is required before full generation.

## Verification and review

{chr(10).join('- ' + check for check in checks)}

The manifest contains full-precision stage ledgers for all five retained weeks plus burn-in maxima/final state. Rounded CSV flow/emission fields may differ from full-precision ledger arithmetic by display rounding. Tests cover {audit['queue_conservation_checks']} stage transitions including burn-in, then replay the same small simulation in memory without exporting additional samples. Multi-route shared-key checks remain deferred because this preview has one route.

Before authorizing full generation, review the delay definition/publication lag, feasible route/transit approximation, country attributes and units, queue/measurement assumptions, and whether the displayed scale makes sense. No full dataset, training, commits or publication have been performed. Approval is required before expanding beyond five exported rows.

Reproduce from repository root using Python 3.11–3.13: `python scripts/synthetic/generate_preview.py --output <artifacts-root>/synthetic-preview`. The script refuses to overwrite existing deliverables. Code: scripts/synthetic/generate_preview.py; config: configs/synthetic/preview_v1.json. No external dependencies or environment installation required.
"""
    outputs = {"supply_chain_disruption_synthetic_preview.csv": csv_bytes,
               "manifest.json": (json.dumps(manifest, indent=2) + "\n").encode(),
               "review.md": note.encode()}
    args.output.mkdir(parents=True, exist_ok=True)
    for name in outputs:
        if (args.output / name).exists():
            raise FileExistsError(f"Preserving existing file: {args.output / name}")
    for name, content in outputs.items():
        with (args.output / name).open("xb") as handle:
            handle.write(content)
    print(json.dumps(dict(rows=len(parsed), columns=len(schema), seed=config["seed"], checks=checks,
                          key_rows=[{k: r[k] for k in selected} for r in rows]), indent=2))


if __name__ == "__main__":
    main()
