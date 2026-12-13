# Synthetic Dataset: What It Is and What It Assumes

**File:** `synthetic_supply_chain_disruption.csv`
**Status:** a **controlled proof of concept**. Results on this data show how our forecasting and intervention framework *would* behave if real leading signals existed. They are **not** evidence of real-world forecasting performance.

## Why we made it

On the supplied data, the tested next-week models performed about as well as the training-mean baseline. The simulator introduces persistent operating conditions so the team can measure how the forecasting and alert pipelines use information carried across weeks. [Supplied-data analysis](../../notebooks/regression/original/00_project_rework.ipynb)

## What stays the same as the real data

| | Real | Synthetic |
|---|---|---|
| Rows | 31,300 | 31,300 |
| Routes | 50 (`R1` to `R50`) | the same 50 route IDs |
| Weeks | 626 weekly dates, 2015-01-04 to 2026-12-27 | the same dates |
| Columns | 48 | the same 48 columns |
| Shipping modes | Road, Rail, Air, Sea | the same 4 modes, so the same intervention costs apply |
| Status rule | Normal < 5 days ≤ Delayed < 12 days ≤ Disrupted | the same rule |
| Disrupted share | 3.2% of route-weeks | 3.1% of route-weeks |

## What is different (the assumptions)

The tables summarize measurements from the saved datasets. Carry-over and correlation measurements use weeks before 2026-06-07. [Comparison notebook](../../notebooks/regression/08_real_vs_synthetic_comparison.ipynb) · [Signal checks](../../results/regression/comparison/data_signal_check.csv)

### 1. Temporal persistence: delays carry over from week to week

| | Real | Synthetic |
|---|---|---|
| Delay autocorrelation, 1 week apart | 0.00 | **0.56** |
| Delay autocorrelation, 4 weeks apart | 0.00 | 0.25 (fades over about a month) |
| Conditions carry over too (1-week autocorrelation of congestion, container availability, geopolitical risk, weather) | ≈ 0 | 0.53, 0.43, 0.51, 0.26 |

### 2. Shocks: disruptions come in short episodes

| | Real | Synthetic |
|---|---|---|
| Chance a Disrupted week is followed by another Disrupted week | 7% | **34%** |
| Average length of a Disrupted episode | 1.1 weeks | 1.5 weeks (longest: 12) |
| Weeks with a jump of more than 8 days from the previous week | 5.4% | 2.0% |
| Last 30 weeks (from 2026-06-07) | jump to 18.7% Disrupted | no jump (4.0% Disrupted) |
| COVID and Russia-Ukraine war flags | active in about 12% of weeks | always 0 |
| Origin event count (average) | 70.9 | 0.2 |

### 3. Feature-to-target relationships: conditions lead next week's delay

Correlation of each week-*t* condition with the delay in the **same** week and in the **next** week:

| Condition | Real: same week | Real: next week | Synthetic: same week | Synthetic: next week |
|---|---|---|---|---|
| Port congestion | +0.39 | 0.00 | +0.57 | **+0.45** |
| Container availability | −0.50 | 0.00 | −0.52 | **−0.41** |
| Geopolitical risk | +0.50 | 0.00 | +0.28 | **+0.23** |
| Weather disruption | +0.35 | 0.00 | +0.16 | +0.05 |

In the real data, conditions only explain the week they describe. In the synthetic data, **port congestion and container availability are the main leading signals**, and geopolitical risk is a weaker one.

### 4. Forecast accuracy

- This week's conditions plus last week's delay explain about **54%** of this week's delay (linear fit; typical error about 2.1 days).
- Next week's delay is harder: the best model explains about **35%** (R² 0.35 on the test weeks).
- The remaining variation is unexplained by the tested next-week model. The generator intentionally includes fresh random shocks and noisy measurements.

### Other differences to keep in mind

- **Lower delays overall:** mean delay 4.7 days (real: 6.4). Normal and Delayed shares are roughly swapped (synthetic: 64% Normal, 32% Delayed; real: 33% Normal, 64% Delayed).
- **Routes were reassigned:** the route IDs match, but each route's countries and mode do not (only 14 of 50 routes keep the same mode). Mode counts: Sea 25, Air 15, Road 5, Rail 5 (real: Rail 16, Air 12, Sea 12, Road 10). Each dataset is scored with its own route-to-mode mapping.
- **Reporting delay:** the synthetic experiments assume a week's delay is only finalized one week later, so the latest usable delay at forecast time is week *t−1*.

## Regenerate the dataset

From the repository root, use Python 3.11–3.13 and choose a new output directory:

```bash
python scripts/synthetic/generate_candidate_v2.py --output synthetic-reproduction
```

The generator writes `supply_chain_disruption_synthetic_candidate_v2.csv`, a manifest, and diagnostic tables. The generated CSV matches the repository dataset after normalizing line endings. The supplied data provides the column schema. The simulation uses fixed seed 101 and persistent route, terminal, and regional conditions, with new shocks each week. [Generator](../../scripts/synthetic/generate_candidate_v2.py) · [Parameters](../../configs/synthetic/candidate_v2.json)
