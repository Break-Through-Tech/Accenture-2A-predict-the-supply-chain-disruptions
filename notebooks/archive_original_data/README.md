# Original-data notebook archive

These notebooks use the original supplied data or derived original-data tables, rather than the newly generated synthetic experiment. Preserve them as historical reference. Their saved outputs and execution counts are unchanged; source changes only repair paths after relocation.

Run with the kernel working directory set to `notebooks/archive_original_data/`. `tuning_setup.py` and `next_week_setup.py` remain beside their importing notebooks. Relative data/results paths now start with `../../`. Original source files are in `data/archive/`, derived tables in `data/preprocessed/archive/`, and old results in `results/archive/` (repository-relative). Paths in archived notebooks/helpers point to these locations; no data or results were regenerated. Running preparation/tuning notebooks may overwrite those outputs.

The active synthetic notebooks remain one directory up in `notebooks/`, and the canonical raw synthetic CSV is `data/synthetic/synthetic_supply_chain_disruption.csv` relative to the repository root.

## Inventory

- `01_2_next_week_delay_dataset.ipynb`
- `01_data_preparation.ipynb`
- `02_1_correlation_tests.ipynb`
- `02_2_feature_selection.ipynb`
- `02_3_iid_validation.ipynb`
- `02_exploratory_analysis.ipynb`
- `03_2_baseline_model_tuning_catboost.ipynb`
- `03_2_baseline_model_tuning_lightgbm.ipynb`
- `03_2_baseline_model_tuning_logistic_regression.ipynb`
- `03_2_baseline_model_tuning_random_forest.ipynb`
- `03_2_baseline_model_tuning_xgboost.ipynb`
- `03_3_confusion_matrices.ipynb`
- `03_4_disruption_threshold_recall.ipynb`
- `03_5_delay_regression_catboost.ipynb`
- `03_baseline_model_testing.ipynb`
- `04_forward_prediction_comparison.ipynb`
- `04_next_week_prediction.ipynb`
- `05_next_week_delay_model_a.ipynb`
- `05_next_week_delay_model_b.ipynb`
- `06_next_week_delay_linear_a.ipynb`
- `06_next_week_delay_linear_b.ipynb`
- `07_prediction_spread_research.ipynb`
- `08_intervention_policy_evaluation.ipynb`
- `09_coefficient_and_data_audit.ipynb`

Shared helpers: `tuning_setup.py`, `next_week_setup.py`.
