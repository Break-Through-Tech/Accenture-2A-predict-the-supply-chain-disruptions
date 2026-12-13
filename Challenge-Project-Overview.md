# Challenge Project Overview

- **Project:** Accenture 2A · Supply Chain Disruptions
- **Host company:** Accenture
- **Program:** Break Through Tech AI Studio · Fall 2026
- **Challenge advisor:** Calvin Miller · [calvin.miller@accenture.com](mailto:calvin.miller@accenture.com)
- **AI Studio coach:** Swagath Babu · [swagath.babu@breakthroughtech.org](mailto:swagath.babu@breakthroughtech.org)

## The Challenge

Logistics teams need advance notice of severe shipping delays so they can reroute shipments, adjust inventory, or notify customers. An alert is valuable only if it identifies enough disruptions to justify the false alarms it creates.

The team explored two questions using weekly operating data for 50 trade routes:

- **Multiclass classification.** How well can we classify a route's status as Normal, Delayed, or Disrupted using same-week conditions? We compared classifiers and tuned disruption thresholds to examine the trade-off between missed disruptions and false alarms. [Classification notebooks](notebooks/classification)
- **Next-week delay regression.** Can current conditions and available history predict the same route's delay in days one week ahead? We compared linear regression and boosted models with simple baselines on later weeks. We ran the analysis on the supplied data and on a controlled synthetic dataset designed with temporal persistence. [Regression notebooks](notebooks/regression)

## Success Criteria

| Area | How we assessed it |
| --- | --- |
| Route-status classification | Compare macro-F1 and multiclass ROC-AUC. Report Disrupted precision, recall, and PR-AUC, and use confusion matrices to show where the model misclassifies disruptions. |
| Next-week delay accuracy | Measure MAE, RMSE, and R² on held-out weeks with a chronological split. Compare against the training mean and latest available delay to assess forecast skill. |
| Value of historical information | Compare current-week predictors with models that add operating history or previously finalized delays. Match the evaluation period and rows to isolate the added value of history. |
| Early warning trade-off | Define an actual disruption as a delay of 12 days or more. Report disruptions caught and false alarms at each alert threshold. Compare weighted and unweighted models at similar false-alarm counts, as shown in the final presentation. |

## Findings and Scope

- **Classification:** The tuned CatBoost configuration caught about 41% of disruptions in cross-validation and classified about 58% as Delayed. [Confusion matrices](notebooks/classification/03_3_confusion_matrices.ipynb)
- **Forecasting:** On supplied data, next-week predictions clustered around 6.3 days and matched the training-mean baseline. On synthetic data, the boosted model with delay history reached 1.80 days MAE versus 2.29 for the baseline. These synthetic results describe performance under the simulation's assumptions. [Saved comparison](results/regression/comparison/headline_comparison.csv)
- **Alerts:** The final presentation reported that an alert threshold of roughly 7 predicted days caught about 55% of actual disruptions on the synthetic test set. The cutoff was chosen on development folds to approximate the weighted model's false-alarm rate. [Alert-cutoff analysis](notebooks/regression/synthetic/10_disrupted_alert_cutoff.ipynb)

The repository includes an illustrative intervention-cost analysis. Applying interventions remains a follow-up that depends on better forecasting for severe delays and on validating costs and effects. [Comparison notebook](notebooks/regression/08_real_vs_synthetic_comparison.ipynb)

## Data and Reproduction

The supplied dataset covers 50 routes over 626 weeks, yielding 31,300 route-week observations. The project combines weekly operations with route, country, commodity, and event data. The data guide documents the sources, modeling tables, and synthetic dataset assumptions. [Data guide](data/README.md)

Use the setup and notebook guides to reproduce the workflows. [Setup instructions](HOW-TO-RUN.md) · [Notebook guide](notebooks/README.md) · [Saved results](results/README.md)
