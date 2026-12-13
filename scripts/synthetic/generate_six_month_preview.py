"""Extend the original fixed-seed preview to 26 weeks; no model fitting.

Usage: python scripts/synthetic/generate_six_month_preview.py --output <new-dir>
"""
import argparse
import csv
import io
import json
import shutil
import sys
from pathlib import Path

from generate_preview import CONFIG, ROOT, SOURCE, sha, simulate, validate


def csv_bytes(rows, columns):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Use a new output directory to preserve prior deliverables")
    source = SOURCE.read_bytes()
    schema = next(csv.reader(io.StringIO(source.decode("utf-8-sig"))))
    original = json.loads(CONFIG.read_text(encoding="utf-8"))
    config = dict(original, rows=26, version="synthetic-six-month-preview-v1")
    rows, audit = simulate(config, schema)
    checks = validate(rows, audit, schema, config)
    baseline, baseline_audit = simulate(original, schema)
    assert rows[:5] == baseline
    assert audit["ledgers"][:5] == baseline_audit["ledgers"]
    assert (rows, audit) == simulate(config, schema)
    checks += ["first five observations and ledgers exactly match original seed/config",
               "26-week deterministic replay; no seed search or parameter changes"]
    diagnostics = []
    for i, (row, ledger) in enumerate(zip(rows, audit["ledgers"]), 1):
        stages = ledger["stages"]
        diagnostics.append(dict(week=i, date=row["date"],
            delay_days=row["shipping_delay_days"], status=row["route_status"],
            congestion_index=row["port_congestion_index"],
            demand_tonnes=round(ledger["demand_tonnes"], 2),
            origin_capacity_tonnes=round(stages[0]["capacity"], 2),
            prior_backlog_tonnes=round(sum(s["previous_backlog"] for s in stages), 2),
            end_backlog_tonnes=round(sum(s["backlog"] for s in stages), 2),
            queue_clearance_days=round(sum(s["clearance_days"] for s in stages), 3),
            active_events=row["origin_active_event_count"] + row["destination_active_event_count"]))
    outputs = {"supply_chain_disruption_synthetic_26_weeks.csv": csv_bytes(rows, schema),
               "weekly_diagnostics.csv": csv_bytes(diagnostics, list(diagnostics[0]))}
    assert len(list(csv.DictReader(io.StringIO(next(iter(outputs.values())).decode())))) == 26
    assert sha(SOURCE.read_bytes()) == sha(source)
    manifest = dict(synthetic=True, scope="26-week, one-route preview only; not production data",
        config=config, source_sha256=sha(source),
        base_config_sha256=sha(CONFIG.read_bytes()),
        simulator_sha256=sha((ROOT / "scripts/synthetic/generate_preview.py").read_bytes()),
        wrapper_sha256=sha(Path(__file__).read_bytes()),
        output_sha256={name: sha(content) for name, content in outputs.items()},
        checks=checks, audit=audit,
        assumptions="Uncalibrated hypotheses; fictional terminal/country attributes; zero-travel-lag stages; finalized delay published one week later; reporting-only status excluded from forecasting inputs.",
        selection="Original seed 101 and parameters unchanged; first 26 weeks, no score/seed/path selection")
    outputs["manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    args.output.mkdir(parents=True)
    for name, content in outputs.items():
        (args.output / name).write_bytes(content)
    assets = ROOT / ".agents/skills/orx-figures/assets"
    for name in ("orx_chart.py", "orx-chart.html"):
        shutil.copyfile(assets / name, args.output / name)
    # Keep a rerunnable chart script beside the figure and underlying CSV.
    chart_code = '''import csv
from pathlib import Path
from orx_chart import render_chart
base = Path(__file__).resolve().parent
with (base / "weekly_diagnostics.csv").open(newline="", encoding="utf-8") as handle:
    rows = list(csv.DictReader(handle))
points = [dict(step=int(r["week"]), label=r["date"], delay=float(r["delay_days"]),
               clearance=float(r["queue_clearance_days"]), backlog=float(r["end_backlog_tonnes"])) for r in rows]
render_chart(base / "weekly_delays.html", title="Synthetic route: six months of delay and backlog",
    subtitle="One route, seed 101; simulated observations, no fitted model or uncertainty interval. Parameters unchanged from five-row preview.",
    x_label="Retained week (1 = 2015-01-04)",
    metrics=[dict(key="delay", label="Published delay", type="line", unit="days", yLabel="Delay (days)"),
             dict(key="clearance", label="Queue clearance contribution", type="line", unit="days", yLabel="Queue contribution (days)"),
             dict(key="backlog", label="End-of-week workload across handling stages", type="line", unit="tonnes", yLabel="Handling-stage backlog (tonnes)")],
    series=[dict(name="Synthetic route R1", points=points, color="#0072B2")])
'''
    chart_path = args.output / "render_chart.py"
    chart_path.write_text(chart_code, encoding="utf-8")
    # Import locally so vendored assets, rather than project dependencies, render the chart.
    sys.path.insert(0, str(args.output.resolve()))
    exec(compile(chart_code, str(chart_path), "exec"), {"__file__": str(chart_path)})
    peak = max(diagnostics, key=lambda r: r["delay_days"])
    columns = ["date", "delay_days", "status", "congestion_index", "prior_backlog_tonnes", "end_backlog_tonnes", "queue_clearance_days"]
    table = "| " + " | ".join(columns) + " |\n|" + "---|" * len(columns) + "\n"
    table += "\n".join("| " + " | ".join(str(row[k]) for k in columns) + " |" for row in diagnostics)
    note = f'''# Synthetic six-month preview

[48-column CSV](supply_chain_disruption_synthetic_26_weeks.csv) | [Weekly diagnostics](weekly_diagnostics.csv) | [Interactive chart](weekly_delays.html) | [Manifest and queue ledger](manifest.json)

26 consecutive Sundays, {rows[0]['date']} to {rows[-1]['date']}, one fictional India–United States sea route. Seed 101, all physical/noise parameters and 104-week hidden burn-in unchanged. The first five observations reproduce the previous preview exactly. No rerolling, selected shock, gradual delay ramp, forecasting fit or performance-driven changes.

Backlog carries across weeks by B(t)=max(0,B(t-1)+arrivals(t)-capacity(t)). Queue clearance contributes 7*B(t)/capacity(t) days per terminal. Demand, weather, random events and spare capacity determine whether backlog grows or drains; a large delay is not itself propagated. Independent delay noise or a one-off local surprise can produce a large delay without a later backlog effect. Backlog sums handling-stage workloads, not distinct cargo inventory. Stage ledgers preserve full precision.

Peak sampled delay is {peak['delay_days']} days on {peak['date']}; {sum(r['delay_days'] >= 12 for r in diagnostics)} of 26 weeks meet the 12-day disruption threshold. These descriptive values characterize this single generated sample, not forecast performance or real shipping. The declared random process can produce a quiet interval; no severe event is guaranteed. A deliberately imposed capacity-loss example would be a separately labeled scenario with a matched no-shock comparison, not a replacement chosen for appearance.

{table}

## Scope and assumptions

Capacity and workload rates are uncalibrated hypotheses. Scores include measurement noise; high utilization alone need not mean an existing queue. Terminal stages retain the original zero-travel-lag approximation even though route transit metadata is 35 days: this is weekly service conditions, not tracking an actual shipment cohort. No cross-route domino effects are modeled in this single-route preview. Country numerical attributes are fictional. Finalized delay provisionally becomes known a week later. Status is reporting-only and must stay out of forecasting inputs.

Full network contention, 50-route generation, all scenarios/seeds, training, policy evaluation and realism validation remain deferred. This extension preserves the original five-row deliverables. No full production dataset was created. Checks passed: {', '.join(checks)}. Queue conservation checked across {audit['queue_conservation_checks']} simulated stage transitions including burn-in.

Reproduce using the existing Python interpreter from repository root: `python scripts/synthetic/generate_six_month_preview.py --output <new-artifact-directory>`. Chart script is saved alongside its input CSV. Stop here for review before full generation.
'''
    (args.output / "review.md").write_text(note, encoding="utf-8")
    print(json.dumps(dict(rows=len(rows), columns=len(schema), checks=checks,
        peak=peak, diagnostics=diagnostics), indent=2))


if __name__ == "__main__":
    main()
