# Supply Chain Disruption Forecasting with Accenture

## Project overview

Accenture 2A is a Break Through Tech AI Studio project that asks whether weekly operating conditions can predict shipping delays and identify routes at risk of disruption one week ahead. A reliable alert could give logistics teams time to reroute shipments, adjust inventory, or notify customers. Missed disruptions leave less time to respond, and false alarms can trigger unnecessary interventions. We evaluated delay accuracy, disruption detection, and the cost of acting on forecasts under an illustrative intervention policy. [Challenge overview](Challenge-Project-Overview.md)

## Project highlights

- Benchmarked five same-week classifiers. Tuned CatBoost caught 41.2% of disruptions on average across stratified validation folds.
- Tested next-week forecasts on later weeks of the supplied data. Delay predictions matched the training-mean baseline at about 2.61 days mean absolute error (MAE), and disruption classification was near the no-skill reference.
- Built a controlled synthetic dataset with persistent operating conditions. A boosted model using delay history reduced next-week MAE from 2.29 to 1.80 days under the simulation assumptions.
- Tuned alert cutoffs in the simulation. The resulting alerts caught about 55% of severe delays, with roughly one actual disruption per five alerts.

## Run locally

1. Clone the repository and enter its root directory.

   ```bash
   git clone https://github.com/Break-Through-Tech/Accenture-2A-predict-the-supply-chain-disruptions.git
   cd Accenture-2A-predict-the-supply-chain-disruptions
   ```

2. Create and activate a virtual environment with Python 3.11–3.13. For macOS or Linux, the commands below use Python 3.12.

   ```bash
   python3.12 -m venv .venv
   source .venv/bin/activate
   ```

   Use these commands in Windows PowerShell.

   ```powershell
   py -3.12 -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

3. Install the dependencies and start Jupyter from the repository root.

   ```bash
   python -m pip install -r requirements.txt
   jupyter notebook
   ```

4. Open the [supplied-versus-synthetic regression comparison](notebooks/regression/08_real_vs_synthetic_comparison.ipynb) and run its cells in order to reproduce the comparison from committed predictions. Use `notebooks/regression/` as its kernel working directory. To retrain, follow the [notebook run order](notebooks/README.md) and use each notebook's containing directory as its kernel working directory. The modeling tables are included, and training notebooks may overwrite saved outputs.

See the [platform setup guide](HOW-TO-RUN.md) for prerequisites and troubleshooting.

| Directory | Contents |
| --- | --- |
| [`data/`](data) | Supplied CSVs, merged and model-ready tables, and the synthetic dataset |
| [`notebooks/`](notebooks) | Data preparation, EDA, classification, regression, and alert evaluation |
| [`scripts/synthetic/`](scripts/synthetic) and [`configs/synthetic/`](configs/synthetic) | Synthetic data generation, validation, and simulation settings |
| [`results/`](results) | Saved predictions, model scores, settings, and figures |

## Data exploration

The project-supplied files form a weekly panel of 50 routes across 626 weeks, from January 2015 through December 2026. Each observation describes one route in one week. The merged table has 31,300 rows and 48 columns. [Supplied data guide](data_comprehension.md)

| Source CSV | Rows | Coverage |
| --- | ---: | --- |
| [Weekly route operations](data/archive/weekly_route_operations.csv) | 31,300 | Volume, delay, status, costs, congestion, weather and risk |
| [Trade routes](data/archive/trade_routes.csv) | 50 | Route endpoints, transport mode, distance and estimated transit time |
| [Country metadata](data/archive/country_metadata.csv) | 10 | Country, region, port capacity and logistics indicators |
| [Commodity market](data/archive/commodity_market.csv) | 626 | Weekly commodity prices and a stress index |
| [Geopolitical events](data/archive/geopolitical_events.csv) | 10,003 | Dated events with region, duration and risk increase |

Data preparation joins route and country details to operations, joins commodity prices by date, and summarizes active events by week at each route endpoint. The merge retains the operations file's oil and commodity stress measures where the source files disagree. It flags the first 52 weeks because events that started before 2015 are absent from the source. The merged table has no missing values. The team retained high-delay observations and all disruption examples. Status is **Normal** below 5 days, **Delayed** from 5 to under 12 days, and **Disrupted** at 12 days or more. The same-week classifiers exclude the delay used to derive the label. [Data preparation](notebooks/shared/01_data_preparation.ipynb)

The [synthetic dataset](data/synthetic/README.md) has the same row count and schema. A fixed-seed simulator introduces persistent route, terminal, and regional conditions plus new shocks each week. The data matches the supplied panel's calendar and route IDs, with separately generated route assignments. The forecasting experiments assume that finalized delay is published one week after observation.

![Boxplot of shipping delay showing the upper tail](results/eda/supplied_delay_distribution.png)

*Figure 1. High-delay observations extend beyond the upper whisker and include the severe cases the alert is intended to catch. Across all supplied route-weeks, 32.8% were Normal, 64.0% Delayed, and 3.2% Disrupted. [Exploratory analysis](notebooks/shared/02_exploratory_analysis.ipynb)*

![Quarterly share of disrupted route-weeks with a marker at June 7, 2026](results/eda/supplied_disruption_by_quarter.png)

*Figure 2. The line shows quarterly averages, and the dashed marker identifies June 7, 2026. Disrupted route-weeks rose from 2.1% in the earlier test weeks to 18.7% in the final 30 weeks, making the later period a distinct test of how the models handle a shift in disruption rates. [Time-split analysis](notebooks/classification/02_3_iid_validation.ipynb)*

In the supplied data before the late-2026 shift, congestion correlated 0.39 with delay in the same week and about 0.01 with next week's delay. One-week delay autocorrelation was about 0.00 in the supplied data and 0.56 in the synthetic data. [Saved signal checks](results/regression/comparison/data_signal_check.csv)

## Model development

- **Same-week classification.** We compared logistic regression, random forest, CatBoost, LightGBM, and XGBoost using the same seven operating and event features. Logistic regression gave a simple reference, and the tree ensembles could capture nonlinear relationships. Five stratified folds kept the rare class represented in validation. We tracked macro-F1, which gives each class equal weight, alongside disruption precision, recall, and precision–recall performance. [Baseline testing](notebooks/classification/03_baseline_model_testing.ipynb) · [Tuning utilities](notebooks/classification/tuning_setup.py)
- **Next-week classification and delay regression.** Within each route, we aligned week *t* features with week *t+1* labels, built lag and rolling features from data available through week *t*, and held out the last 125 target weeks. The supplied regression workflow compared ordinary least squares and ridge for interpretable estimates, and LightGBM for nonlinear effects, against training-mean, median, and persistence baselines. The forward classification workflow reused tuned CatBoost and LightGBM settings and selected disruption thresholds on an earlier validation block. [Target preparation](notebooks/regression/original/01_2_next_week_delay_dataset.ipynb) · [Forward classification](notebooks/classification/04_forward_prediction_comparison.ipynb)
- **Synthetic forecasts and alerts.** Expanding-window validation tested current conditions, rolling history, and finalized delays through week *t−1*. Training excluded labels that would still be unpublished at each evaluation boundary. The delay-history experiments compared linear and nonlinear extensions. A separate alert experiment chose cutoffs on development folds to approximate the false-alarm rate of models weighted toward severe delays. [Synthetic Model B](notebooks/regression/synthetic/07_synthetic_model_b.ipynb) · [Alert cutoff experiment](notebooks/regression/synthetic/10_disrupted_alert_cutoff.ipynb)

## Code highlights

| File or function | Role |
| --- | --- |
| [Data preparation notebook](notebooks/shared/01_data_preparation.ipynb) | Joins the five supplied sources and checks the route-week grid. |
| [`tuning_setup.py`](notebooks/classification/tuning_setup.py) | `make_folds` shares stratified splits across models, and `cross_validated_threshold` scores disruption thresholds across folds. |
| [`next_week_setup.py`](notebooks/regression/original/next_week_setup.py) | `fit_with_early_stopping` selects the number of boosting rounds using later training weeks. `baseline_predictions` and `week_block_bootstrap` provide reference forecasts and uncertainty estimates. |
| [`generate_candidate_v2.py`](scripts/synthetic/generate_candidate_v2.py) | `simulate` generates route-week records from the simulation settings, and `validate` checks the output. |
| [Comparison notebook](notebooks/regression/08_real_vs_synthetic_comparison.ipynb) | Reads saved predictions and compares delay errors, inferred status, and illustrative intervention costs. |

## Results and key findings

| Same-week CatBoost (mean across 5 folds) | Macro-F1 | Disruption precision | Disruption recall |
| --- | ---: | ---: | ---: |
| Baseline | 0.548 | 17.0% | 72.2% |
| Tuned | 0.610 | 34.0% | 41.2% |

Tuned CatBoost improved macro-F1 and disruption precision at the cost of recall. When the target moved one week ahead, the CatBoost and LightGBM variants achieved disruption PR-AUC of **0.049–0.063** on the chronological test set, close to the **0.061** no-skill reference. [Baseline scores](results/classification/baseline/catboost/cv_fold_scores.csv) · [Tuned scores](results/classification/tuning/catboost/cv_fold_scores.csv) · [Forward scores](results/classification/forward_prediction/comparison_scores.csv)

| Next-week delay on held-out weeks | Best model by MAE | Model MAE | Training-mean MAE | Model R² | Disruption recall at 12 predicted days |
| --- | --- | ---: | ---: | ---: | ---: |
| Supplied data | Linear A | 2.61 days | 2.61 days | −0.025 | 0.0% |
| Synthetic data | Gradient boosting with delay history | 1.80 days | 2.29 days | 0.346 | 3.7% |

In the separate synthetic alert experiment, unweighted models A and B caught **55.3%** and **54.8%** of the 217 actual disruptions using prediction cutoffs of **6.89** and **7.00** days, respectively. They generated **513** and **488** false alarms, for precision of **19.0%** and **19.6%**. An observed delay of at least 12 days still defines an actual disruption. [Regression scores](results/regression/comparison/headline_comparison.csv) · [Alert results](notebooks/regression/synthetic/10_disrupted_alert_cutoff.ipynb)

## Discussion and reflection

The same-week features helped classify current conditions, but their associations largely disappeared at a one-week horizon in the supplied data. Forward classification also performed near chance on an earlier validation period, so the late-2026 shift alone does not explain the result. In the simulation, operating conditions persisted by design, and models could use that history to improve average forecast accuracy. Severe delays were still hard to predict. Lowering the alert threshold caught more of them at the cost of many false alarms.

The policy comparison used illustrative costs and intervention effects. Under those assumptions, the lowest-MAE supplied-data model saved 0% relative to never intervening, and the lowest-MAE synthetic model increased costs by about 0.35%. The simulation shows how the workflow behaves when leading signals exist and leaves field performance to be tested with operational data. [Intervention comparison](notebooks/regression/08_real_vs_synthetic_comparison.ipynb)

## Next steps

- Obtain timestamped operational inputs available before forecast issuance, such as booking backlogs, terminal dwell times, and schedule changes. Verify when each field becomes available before adding it to a model.
- Reassess performance with rolling chronological backtests, reporting disruption precision and recall separately in normal and high-disruption periods.
- Estimate the cost and effectiveness of specific interventions with logistics teams, then choose alert thresholds against the resulting cost and capacity constraints.

## License

The repository currently has no published open-source license.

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
