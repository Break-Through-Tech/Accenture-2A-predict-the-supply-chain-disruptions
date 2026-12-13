# Supply Chain Disruption Forecasting

Accenture 2A is a Break Through Tech AI Studio project on shipping delays and disruption alerts. The supplied dataset covers 50 trade routes over 626 weeks (31,300 observations).

## Experiments

| Experiment | Scope | Main finding |
| --- | --- | --- |
| [Multiclass classification](notebooks/classification) | Classify route status as Normal, Delayed, or Disrupted. The main benchmark uses same-week inputs and compares classifiers and alert thresholds. | Tuned CatBoost identified about 41% of disruptions in cross-validation. See the [CatBoost evaluation](notebooks/classification/03_2_baseline_model_tuning_catboost.ipynb). |
| [Delay regression](notebooks/regression) | Forecast next week's delay in days using a chronological split. Compare linear models and boosted extensions on supplied and synthetic data. | On supplied data, the forecasts matched the training-mean baseline at about 2.61 days MAE. On synthetic data, the boosted model with delay history reached 1.80 days MAE versus 2.29 for the baseline. See the [comparison](notebooks/regression/08_real_vs_synthetic_comparison.ipynb) and [saved scores](results/regression/comparison/headline_comparison.csv). |

The synthetic dataset is a controlled simulation with built-in temporal persistence. Its results describe performance under those assumptions. Intervention costs and effects are illustrative. See the [challenge overview](Challenge-Project-Overview.md), [data guide](data/README.md), and [presentation outline](PRESENTATION-OUTLINE.md).

## Run locally

Use Python 3.11–3.13. From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
jupyter notebook
```

See [setup instructions](HOW-TO-RUN.md) for Windows and platform dependencies. The [notebook guide](notebooks/README.md) lists run order and working directories. Saved results are grouped under [classification](results/classification) and [regression](results/regression).

## Team

| Name | GitHub |
| --- | --- |
| John Huynh | [@johnhyh24](https://github.com/johnhyh24) |
| Jordan Gasaatura | [@Jordan-G-CS](https://github.com/Jordan-G-CS) |
| Maruah Abedin | [@maruuu26](https://github.com/maruuu26) |
| Yala Huang Feng | [@yalah5084](https://github.com/yalah5084) |
| Timothy Do | [@t1modo](https://github.com/t1modo) |
| Tinuola Gbadamosi | [@ggt-tinu](https://github.com/ggt-tinu) |
| Boutheine Teyeb | [@boutheinet](https://github.com/boutheinet) |

Thank you to Accenture, our Break Through Tech coach Swagath, and our challenge advisor Calvin for their guidance.
