# Notebook guide

## Active experiment: generated synthetic data

Keep new synthetic-data notebooks directly in this directory. Run with the kernel working directory set to `notebooks/`.

1. `05_synthetic_model_a.ipynb`: current-condition model, forward correlations and feature selection.
2. `06_model_a_tail_techniques.ipynb`: Model A tail-focused comparisons.
3. `07_synthetic_model_b.ipynb`: historical feature extensions and comparisons against A.
4. `08_real_vs_synthetic_comparison.ipynb`: **start here for the final results.** Scores the saved test predictions of both datasets with the same rules, in three layers (regression, classification, intervention cost), and builds the headline comparison. Nothing is retrained. Run 05 and 07 first (and the archived 05/06 for the real data); their saved predictions are already in `results/`.

Raw synthetic CSV: `../data/synthetic/synthetic_supply_chain_disruption.csv`.
Derived model-ready CSV: `../data/preprocessed/synthetic_model_ready.csv`.
Saved synthetic results stay under `../results/synthetic_model_a/`, `../results/model_a_tail_techniques/`, and `../results/synthetic_model_b/`. The comparison is saved under `../results/real_vs_synthetic/`.

`00_project_rework.ipynb` summarizes the real-data finding (next-week delay is not predictable from the provided data).

## Archived experiment: original supplied data

Original-data notebooks and shared helpers are preserved in `archive_original_data/`. They include the original same-week status classifiers and attempts at next-week delay forecasting, prediction-spread research, policy evaluation and coefficient audits. See [the archive guide](archive_original_data/README.md).

Archived notebooks run from their own directory and use `../../data/` and `../../results/`. Saved outputs are historical and were retained; no models were rerun during this reorganization. Original source files live in `data/archive/`, old derived tables in `data/preprocessed/archive/`, and old results in `results/archive/`. Active synthetic files remain at the current directory level.
