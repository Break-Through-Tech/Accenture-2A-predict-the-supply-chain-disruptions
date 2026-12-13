# Final Presentation Outline

This outline follows the 15 slides in the final Accenture 2A presentation for Break Through Tech AI Studio.

| # | Slide | What the team covered |
| --- | --- | --- |
| 1 | Supply Chain Disruptions | Introduced the Accenture 2A final project. |
| 2 | Meet Our Team | Introduced the seven fellows and their universities. |
| 3 | Our AI Studio Coach & Challenge Advisor | Introduced Swagath Babu and Calvin Miller. |
| 4 | Presentation Agenda | Previewed the motivation, project goals, business impact, approaches, resources, and findings. |
| 5 | Motivation | Used the March 2021 Suez Canal blockage to illustrate the impact of supply chain disruptions. |
| 6 | Project Overview | Framed the forecasting task around 31,300 observations across 50 routes and 626 weeks. The chart showed 32.8% Normal, 64.0% Delayed, and 3.2% Disrupted. Earlier warnings could give teams time to reroute, adjust inventory, or notify customers. |
| 7 | Goal | Laid out three steps: forecast ahead, flag severe delays for possible intervention, and measure forecast accuracy. |
| 8 | Business Impact | Discussed the effects of delays on inventory, costs, and delivery commitments, plus the trade-off between false alarms and missed warnings. |
| 9 | Our Approaches | Introduced multiclass classification and two regression analyses, one on the supplied data and one on synthetic data. |
| 10 | Multiclass Classification | Classified route status as Normal, Delayed, or Disrupted and compared disruption thresholds. The tuned CatBoost confusion matrix showed 41.2% of disruptions caught and 58.3% classified as Delayed. |
| 11 | Linear Regression (1) | Used week *t* information to forecast the same route's delay in week *t+1* on the supplied data. Predictions clustered between 6.26 and 6.32 days, close to the historical average. |
| 12 | Linear Regression (2) | Used weighted Models A and B as false-alarm benchmarks. On synthetic data, lowering each unweighted model's alert cutoff to around 7 predicted days matched its weighted counterpart's false-alarm count. At those cutoffs, both unweighted models caught about 55% of actual delays of 12 days or more on the synthetic test set. |
| 13 | Resources We Leveraged | Listed the five supplied CSVs for commodities, country metadata, geopolitical events, trade routes, and weekly operations, plus the generated synthetic dataset. |
| 14 | Summary of Insights & Key Findings | Recapped the CatBoost results, the near-constant forecasts on supplied data, and the synthetic alert results. The team recommended improving predictions before applying interventions. |
| 15 | Thank You | Closed the presentation. |

The **12-day cutoff** defines an actual disruption. The **roughly 7-day cutoff** on slide 12 is an alert threshold applied to predicted delay. The team selected it on development folds to approximate the weighted model's false-alarm rate, then evaluated it on the synthetic test set. [Weight sweep](notebooks/regression/synthetic/09_disrupted_weight_sweep.ipynb) · [Alert-cutoff analysis](notebooks/regression/synthetic/10_disrupted_alert_cutoff.ipynb)
