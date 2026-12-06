# Results directory

Current synthetic experiments write directly into this directory:

- `synthetic_model_a/`: selected current-condition forecasting.
- `model_a_tail_techniques/`: Model A tail-focused comparisons.
- `synthetic_model_b/`: historical-feature comparisons.
- `real_vs_synthetic/`: the real vs. synthetic comparison from `notebooks/08_real_vs_synthetic_comparison.ipynb` (data signal check, all scores, headline table and chart).

`archive/` preserves the original-data experiment groups: `baseline/`, `tuning/`, `forward_prediction/`, `delay_regression/`, and `next_week_delay/`. Their files were moved unchanged. Archived notebook sources/helpers now read and write these archived locations, keeping future legacy reruns separate from synthetic outputs. Saved notebook outputs still show historical paths printed at their original execution time.
