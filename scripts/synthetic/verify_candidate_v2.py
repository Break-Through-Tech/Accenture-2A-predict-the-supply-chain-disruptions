"""Independent saved-file audit; reads candidate, never generates observations."""
import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = Path("C:/Users/Tim/.local/share/openresearch/files/accenture-2a")
CANDIDATE = BASE / "synthetic-candidate-v2"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        return reader.fieldnames, list(reader)


def main():
    manifest = json.loads((CANDIDATE / "manifest.json").read_text(encoding="utf-8"))
    checked_files = []
    for name, expected in manifest["artifact_sha256"].items():
        assert digest(CANDIDATE / name) == expected, name
        checked_files.append(name)
    expected_sources = {
        "data/preprocessed/archive/supply_chain_disruption.csv": "cc7f36f8953dc0db729c01655daef40b0ee36083b715a37cf96408ad3bb2d262",
        "data/archive/weekly_route_operations.csv": "abe025b8782ab0733d2c6b6224cbef35ef11e0197d17d38f3b84743c275f4b51",
    }
    for name, expected in expected_sources.items():
        assert digest(ROOT / name) == expected, name
    # Persisted fingerprints describe the immutable generation snapshot. The
    # working generator may differ only by this archive-path relocation.
    snapshot_text = (CANDIDATE / "generator_source_snapshot.py").read_text(encoding="utf-8")
    working_text = (ROOT / "scripts/synthetic/generate_candidate_v2.py").read_text(encoding="utf-8")
    assert working_text == snapshot_text.replace(
        "data/preprocessed/supply_chain_disruption.csv",
        "data/preprocessed/archive/supply_chain_disruption.csv")
    assert digest(CANDIDATE / "generator_source_snapshot.py") == manifest["generator_sha256"]
    assert digest(ROOT / "configs/synthetic/candidate_v2.json") == manifest["config_sha256"]
    columns, rows = read_csv(CANDIDATE / "supply_chain_disruption_synthetic_candidate_v2.csv")
    source_columns, _ = read_csv(ROOT / "data/preprocessed/archive/supply_chain_disruption.csv")
    assert columns == source_columns and len(columns) == 48
    assert len(rows) == 31300
    groups, annual = defaultdict(list), defaultdict(Counter)
    for row in rows:
        groups[row["route_id"]].append(row)
        d = float(row["shipping_delay_days"])
        label = "Normal" if d < 5 else "Delayed" if d < 12 else "Disrupted"
        assert row["route_status"] == label and 0 <= d <= 21
        annual[row["date"][:4]][label] += 1
    assert len(groups) == 50
    expected_dates = [(date(2015, 1, 4) + timedelta(weeks=i)).isoformat() for i in range(626)]
    for key, seq in groups.items():
        assert [r["date"] for r in seq] == expected_dates, key
    _, annual_export = read_csv(CANDIDATE / "annual_class_mix.csv")
    labels = ("Normal", "Delayed", "Disrupted")
    for row in annual_export:
        counts = annual[row["scope"]]
        assert sum(counts.values()) == int(row["n"])
        for label in labels:
            assert counts[label] == int(row[label + "_count"])
            assert abs(100 * counts[label] / int(row["n"]) - float(row[label + "_pct"])) < .000051
    _, dictionary = read_csv(CANDIDATE / "field_dictionary_and_lineage.csv")
    assert [r["field"] for r in dictionary] == columns
    # Prior artifacts remain byte-identical to their own originally saved output hashes.
    prior_checked = []
    preview = BASE / "synthetic-preview"
    old = json.loads((preview / "manifest.json").read_text(encoding="utf-8"))
    assert digest(preview / "supply_chain_disruption_synthetic_preview.csv") == old["csv_sha256"]
    prior_checked.append("five-row CSV unchanged against its saved hash")
    six = BASE / "synthetic-six-month-preview"
    old = json.loads((six / "manifest.json").read_text(encoding="utf-8"))
    for name, expected in old["output_sha256"].items():
        assert digest(six / name) == expected
        prior_checked.append("six-month " + name + " unchanged against its saved hash")
    report = dict(passed=True, generated_observations=0, candidate_rows=len(rows), columns=len(columns),
        artifact_hashes_checked=checked_files, original_source_hashes=expected_sources,
        prior_preview_checks=prior_checked,
        independent_checks=["saved CSV exact schema and row/date/status checks",
            "saved annual counts/percentages independently recomputed from saved CSV",
            "dictionary covers all48 columns in order", "generator/config/snapshot source fingerprints"],
        limitations="Design tolerances are separate; this audit does not turn their misses into passes. Preexisting untracked notebooks/results have no initial byte-level snapshot; no edits were made to them.")
    target = CANDIDATE / "saved_file_validation.json"
    with target.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    diagnostics = json.loads((CANDIDATE / "diagnostics.json").read_text(encoding="utf-8"))
    misses = [r for r in diagnostics["design_tolerance_checks"] if not r["passed"]]
    table = "| Year | Status | Actual | Target | Difference | Registered tolerance |\n|---|---|---:|---:|---:|---:|\n"
    mixes = {r["scope"]: r for r in diagnostics["annual_mix"]}
    targets = manifest["configuration"]["target_status_proportions"]
    for miss in misses:
        year, label = miss["group"], miss["label"]
        table += f"| {year} | {label} | {mixes[year][label+'_pct']:.2f}% | {100*targets[label]:.2f}% | {miss['difference_pp']:+.2f} pp | ±{miss['tolerance_pp']:.2f} pp |\n"
    text = """# Saved-file validation and annual review addendum

The provisional statistical candidate has been retained unchanged after its first generation. No reroll, year adjustment, relabeling, or further observations were generated. This independent audit read the saved exports and recomputed checks; it did not train a model.

[Saved-file audit](saved_file_validation.json) | [Review and full annual table](review.md) | [Diagnostics](diagnostics.json)

The saved candidate has 31,300 data rows and 48 columns in the exact original order. All 50 routes have 626 consecutive Sundays. Rounded-delay status mappings match the 5/12 rules. Annual counts and percentages independently recomputed from the saved candidate match the exported annual table. All 11 manifest-listed artifact fingerprints, generator/config/snapshot fingerprints, and both original merged/weekly source fingerprints match. Earlier five-row and six-month data exports match their saved fingerprints. Existing untracked notebooks/results had no initial byte-level snapshot; none were edited.

## Annual design checks that missed tolerance

These five misses are material review findings, not implementation failures and not hidden by the passed saved-file audit. All other 34 global/annual mix cells were within the registered tolerances. Annual counts include all weeks and routes, without balancing individual years.

""" + table + """
Overall proportions are 64.42% Normal, 32.49% Delayed, and 3.08% Disrupted. Annual Normal proportions span 55.62–70.68%; annual Disrupted proportions span 1.50–4.42%. All three labels are present in every year. This is a candidate for review; it does not satisfy every annual tolerance.

The final 30 weeks contain 60 of 965 disruptions (6.22% of all disruptions), compared with 4.79% of route-week exposure. Their disruption rate is 4.00%, versus 3.08% overall, a ratio of 1.297. This passes the registered 1.5 ratio criterion, but is not exact temporal uniformity. No original-data final-period percentage was independently verified in this task.

Published delays span 0–21 days: median 4.03, 90th percentile 8.55, 95th 10.59, and 99th 15.60 days. Explicit structural zeros number 1,376 (4.40%). Top-coding affects 59 rows (0.188%); the uncapped 99.9th percentile is 23.61 days and maximum is 46.36 days. This range convention is disclosed rather than treated as a physical limit.

Route-demeaned delay lag-1 correlation is 0.561. Route-demeaned current congestion versus next-week delay correlation is 0.459, and current availability versus next-week delay correlation is −0.418. These are descriptive dependence checks on synthetic data, not forecasting scores. Mean pairwise delay correlations are 0.194 for shared terminals, 0.105 for shared regions without a shared terminal, and 0.012 for disjoint endpoint regions. Complete regional event episodes last 2.73 weeks on average (median 2; 95th percentile 7.35); boundary-censored episodes are excluded from that duration summary. Fixed route mean delays range from 3.34 to 6.26 days, separate from within-route temporal dependence.

The main review choices are whether the annual variation is acceptable, whether the explicit stationary statistical approximation suits the learning task, and whether the 4% structural on-schedule gate, 21-day top-coding, and provisional one-week delay publication are appropriate. No empirical realism or model accuracy has been established. Status remains reporting-only and must be excluded from forecasting inputs.
"""
    with (CANDIDATE / "validation_addendum.md").open("x", encoding="utf-8") as handle:
        handle.write(text)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
