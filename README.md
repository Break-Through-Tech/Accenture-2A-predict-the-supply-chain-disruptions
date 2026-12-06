# AI System Predicting Supply Chain Disruptions

---

### 👥 **Team Members**


| Name             | GitHub Handle | Contribution                                                             |
|------------------|---------------|--------------------------------------------------------------------------|
| John Huynh    | @johnhyh24 | N/A |
| Jordan Gasaatura   | @Jordan-G-CS     | N/A |
| Maruah Abedin     | @maruuu26  | N/A |
| Yala Huang Feng     | @yalah5084       | N/A |
| Timothy Do       | @t1modo    | N/A |
| Tinuola Gbadamosi       | @ggt-tinu    | N/A |
| Boutheine Teyeb       | @boutheinet    | N/A |

---

## 🎯 **Project Highlights**

- **Tested whether next week's shipping delay can be predicted** from Accenture's provided route data, using LightGBM and linear regression with a strict time-ordered (chronological) split.
- **Showed that the provided data has no usable signal for next-week forecasting:** every model matched the simple "predict the training average" baseline (R² ≈ 0), and no Disrupted week was caught. The same features explain about half of the **same** week's delay (R² 0.54), so they describe the present week but do not anticipate the next one.
- **Built a controlled synthetic dataset with known leading signals** as a proof of concept. On it, the same pipeline beats the baseline (R² 0.35 vs. 0.00, status macro-F1 0.48 vs. 0.26).
- **Connected forecasts to money:** an intervention policy (expedite, reroute, etc.) that decides with the forecast and is billed with the actual outcome. A perfect forecast would save 13% (real) and 10% (synthetic) of disruption costs. Our models save about 0% on both, because the rare 12+ day delays are still not predicted. This shows what kind of data a real deployment would need.

---

## 👩🏽‍💻 **Setup and Installation**

> For a more detailed walkthrough, see [HOW-TO-RUN.md](HOW-TO-RUN.md).

**Quick start** (Python 3.11–3.13; on Mac, run `brew install libomp` first, which LightGBM and XGBoost need):

```bash
git clone https://github.com/Break-Through-Tech/Accenture-2A-predict-the-supply-chain-disruptions.git
cd Accenture-2A-predict-the-supply-chain-disruptions
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
jupyter notebook                   # then open the notebooks/ folder
```


**Where to start:** [notebooks/08_real_vs_synthetic_comparison.ipynb](notebooks/08_real_vs_synthetic_comparison.ipynb) holds the final side-by-side results. [notebooks/00_project_rework.ipynb](notebooks/00_project_rework.ipynb) explains the real-data finding. [PRESENTATION-OUTLINE.md](PRESENTATION-OUTLINE.md) maps the story onto the final slides. The synthetic-data notebooks are `05_synthetic_model_a.ipynb`, `06_model_a_tail_techniques.ipynb` and `07_synthetic_model_b.ipynb`. Original-data notebooks and their shared helpers are preserved in [notebooks/archive_original_data/](notebooks/archive_original_data). See the [notebook guide](notebooks/README.md) for paths and workflow. Original inputs, derived tables and results are separated under `data/archive/`, `data/preprocessed/archive/` and `results/archive/`.

---

## 🏗️ **Project Overview**

This project was completed for the **Break Through Tech AI Program (AI Studio, Fall 2026)**, with **Accenture** as host company.

**Objective.** Build an AI system that predicts supply chain disruptions on 50 shipping routes and recommends whether to act (for example, expedite or reroute a shipment) before a disruption hits.

**Scope.** For each route and week, we forecast **next week's shipping delay** (in days), then turn it into a status with the business rule: **Normal** under 5 days, **Delayed** 5 to under 12, **Disrupted** 12 or more. A cost model then decides whether an intervention is worth paying for.

**Why it matters.** A Disrupted shipment costs far more than a delayed one. If a disruption can be seen a week ahead, a targeted intervention can be cheaper than the disruption itself. A model that cannot see ahead, however, wastes money on false alarms. So the honest question is not only "how accurate is the model?" but also "does acting on it save money?"

**Our story in three steps:**
1. **We tested it honestly** on the provided data, and next week's delay was not predictable.
2. **We found out why:** the data's features explain the week they describe, but nothing carries over to the next week.
3. **We showed what would happen with real signal,** using a controlled synthetic dataset with built-in leading signals and the same pipeline, rules and cost model.

---

## 📊 **Data Exploration**

**Provided (real) data** ([data/archive/](data/archive)): weekly route operations, trade routes, country metadata, geopolitical events and commodity prices (CSV and Excel). Merged into one table of **31,300 route-weeks** (50 routes × 626 weeks, 2015 to 2026) with 48 columns, including shipping delay, port congestion, container availability, weather, geopolitical risk, event counts and prices.

**Synthetic data** ([data/synthetic/](data/synthetic)): the same 50 route IDs, weeks, columns and 4 shipping modes, generated so that conditions in week *t* carry information about week *t+1*. **It is a controlled proof of concept, not real shipping data.** All assumptions are documented in [data/synthetic/README.md](data/synthetic/README.md).

**Key insight from exploration (the core finding):**

| Check (weeks before 2026-06-07) | Real data | Synthetic data |
|---|---|---|
| Delay carries over to next week (autocorrelation) | 0.00 | 0.56 |
| Port congestion vs. **this** week's delay | +0.39 | +0.57 |
| Port congestion vs. **next** week's delay | 0.00 | +0.45 |
| Container availability vs. **next** week's delay | 0.00 | −0.41 |

In the real data, each week behaves as if it were drawn independently: conditions explain the **current** week's delay but say nothing about the next one. The full table is in `results/real_vs_synthetic/data_signal_check.csv`.

**Challenges and assumptions**
- Delays in the real data jump sharply in the last 30 weeks (from 2026-06-07: 18.7% Disrupted vs. about 2.4% before), and no feature anticipates the jump.
- Disrupted weeks are rare (about 3% of route-weeks), which makes them hard to predict.
- The synthetic setup assumes a week's delay is only finalized one week later, so the latest usable delay at forecast time is week *t−1*.

---

## 🧠 **Model Development**

**Label.** For each route at week *t*, the target is the same route's delay in week *t+1*. Next week's values are never used as inputs.

**Split.** Chronological, by target week: training on weeks up to 2024-08-04 and testing on the **same 125 later weeks** (2024-08-11 to 2026-12-27, 6,250 route-weeks) for both datasets. All 50 routes of a week stay on the same side of the split. The synthetic models also use expanding-window cross-validation with a 14-day gap to avoid leakage.

**Models.**
- *Real data:* LightGBM and linear regression, each on feature set A (7 current-week features) and B (A plus 12 history features: lags, changes, 4-week mean and max).
- *Synthetic data:* linear regression on 5 selected current-week features (Model A), plus history features (Model B), plus delay history (B+delay), plus a gradient-boosting version (B+delay GBM). Features were chosen by forward selection on validation folds only.

**Baselines.** Training mean (predict the average for everyone), and a naive "last known delay" forecast.

**Evaluation: three layers, reported separately for each dataset**

| Layer | Question | Metrics |
|---|---|---|
| 1. Regression | How many days off is the predicted delay? | MAE, RMSE, R² |
| 2. Classification | Is the predicted status (5 / 12-day rule) right? | macro-F1, Disrupted precision and recall |
| 3. Intervention policy | Does acting on the forecast save money vs. never acting? | savings in USD and % |

**Decision rule (Layer 3).** Each mode has one intervention with a cost and a number of days it removes (Road: 12,000 USD and 4 days; Rail: 15,000 and 5; Air: 20,000 and 3; Sea: 25,000 and 7). A route-week costs 0 / 10,000 / 50,000 USD when Normal / Delayed / Disrupted (advisor's illustrative values). The policy **decides with the predicted delay** and is **billed with the actual delay**.

---

## 📈 **Results & Key Findings**

![Real vs. synthetic comparison](results/real_vs_synthetic/headline_comparison.png)

Most accurate model on each dataset, scored on the same test weeks with the same rules (from [notebook 08](notebooks/08_real_vs_synthetic_comparison.ipynb)):

| | Real data | Synthetic data *(proof of concept)* |
|---|---|---|
| Most accurate model | Linear A (all 4 models are equal) | B+delay (gradient boosting) |
| **Layer 1:** MAE, days (training mean) | 2.61 (2.61) | **1.80** (2.29) |
| **Layer 1:** R² | −0.03 | **0.35** |
| **Layer 2:** macro-F1 (random guess = 0.33) | 0.26 | **0.48** |
| **Layer 2:** Disrupted weeks caught | 0% | 4% |
| **Layer 3:** savings vs. never acting | 0% | −0.3% |
| **Layer 3:** savings with a perfect forecast | 13.3% (7.8M USD) | 9.9% (3.1M USD) |

**Key findings**
1. **Real data: next-week forecasting is not supported.** All four models predict about 6.3 days for every route-week, the same as the training average. Every week is called "Delayed", no Disrupted week is caught, and no intervention is ever triggered.
2. **The features are not useless, they are just not forward-looking.** On the same week, the same features reach R² 0.54, and a same-week status classifier reaches ROC-AUC 0.82.
3. **Synthetic data: when leading signals exist, the same pipeline finds them.** Every synthetic model beats the baseline in Layers 1 and 2. Delay history adds the most.
4. **Accuracy does not automatically mean savings.** Even on synthetic data, the models rarely predict the 12+ day weeks that interventions target, so savings stay near zero. Acting without a good forecast (always intervening, or copying last week's delay) **loses** money on both datasets.

All per-model scores: `results/real_vs_synthetic/all_scores.csv`.

---

## 🚀 **Next Steps**

**Limitations**
- The provided data contains no week-to-week signal, so no model trained on it can forecast next week.
- Synthetic results show how the framework behaves under our assumptions. They do **not** show real-world performance.
- Costs and intervention values are illustrative, not measured.
- The script that generated the synthetic data is not in the repository yet (see [data/synthetic/README.md](data/synthetic/README.md)).

**With more time or data**
- **Add truly forward-looking data:** scheduled port closures or strikes, weather and congestion **forecasts**, booked shipment volumes, carrier schedules. These are known at week *t* and describe week *t+1*.
- **Focus on the rare, severe weeks:** models that target 12+ day delays directly (for example, a dedicated "Disrupted next week?" classifier with cost-aware thresholds).
- **Use measured costs** from Accenture or carriers in place of the illustrative values.

---

## 📝 **License**

Not chosen yet. The license will be selected with our Challenge Advisor's approval.

---

## 📄 **References**

- Break Through Tech AI Studio challenge brief: [Challenge-Project-Overview.md](Challenge-Project-Overview.md)
- scikit-learn, LightGBM and pandas documentation

---

## 🙏 **Acknowledgements**

Thank you to our Challenge Advisor **Ashok Shivarajan**, our AI Studio Coach **Swagath Babu**, and **Calvin** for guidance and feedback, including the recommendation to present the real-data finding honestly and extend it with a controlled synthetic experiment.
