# Results directory

Current synthetic experiments write directly into this directory:

- `synthetic_model_a/`: selected current-condition forecasting.
- `model_a_tail_techniques/`: Model A tail-focused comparisons.
- `synthetic_model_b/`: historical-feature comparisons.

`archive/` preserves the original-data experiment groups: `baseline/`, `tuning/`, `forward_prediction/`, `delay_regression/`, and `next_week_delay/`. Their files were moved unchanged. Archived notebook sources/helpers now read and write these archived locations, keeping future legacy reruns separate from synthetic outputs. Saved notebook outputs still show historical paths printed at their original execution time.
