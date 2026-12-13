# Notebook guide

Set the kernel working directory to the directory containing the notebook. Each path below is relative to the repository root.

| Directory | Workflow |
| --- | --- |
| [Shared](shared) | Run data preparation before using the merged supplied data. The exploratory notebook documents that dataset. |
| [Classification](classification) | Run correlation and feature selection (02), then baseline testing (03), tuning (03_2), and the confusion-matrix and threshold notebooks. The 04 notebooks separately check next-week status prediction. |
| [Regression on supplied data](regression/original) | Read the 00 project rework summary for context. The 01_2 notebook builds next-week labels for the 05 and 06 models. The 07–09 notebooks explore prediction spread, policy, and coefficients. The 03_5 same-week regression notebook uses the classification modeling table and its tuned CatBoost reference. |
| [Regression on synthetic data](regression/synthetic) | Run Model A (05) first to build the modeling table and feature lists. Run the tail experiments (06) and Model B (07) after that. |
| [Synthetic disruption alerts](regression/synthetic/10_disrupted_alert_cutoff.ipynb) | Read the [weight sweep](regression/synthetic/09_disrupted_weight_sweep.ipynb) first. Both notebooks build their inputs from the synthetic source CSV. They use an eight-feature selection protocol for the presentation's alert comparison. |
| [Regression comparison](regression/08_real_vs_synthetic_comparison.ipynb) | Uses committed predictions from both regression datasets to compare delay accuracy, status derived from predicted delay, and illustrative intervention costs. |

The modeling tables are documented in [data/README.md](../data/README.md). Saved outputs are documented in [results/README.md](../results/README.md).
