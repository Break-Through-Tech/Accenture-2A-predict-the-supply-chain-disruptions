# Final Presentation Outline

A slide-by-slide guide for updating the deck, so it tells the same story as the README. Order matters: **real-data findings first, synthetic second.**

## Advisor's conditions (check before presenting)

- [ ] Real-data findings are kept: what we tested, how we evaluated it, and why it did not work (slides 3 to 5)
- [ ] Synthetic work is called a **controlled proof of concept** every time it appears, never "validation"
- [ ] Synthetic data assumptions are shown: persistence, shocks, feature-to-target links, noise (slide 6)
- [ ] Chronological split; regression, classification and intervention results shown **separately** for each dataset (slides 4, 7, 8)
- [ ] Same routes, modes and cost framework on both datasets (slides 6 and 8)

## Slides

| # | Slide | Key message | Visual / source |
|---|---|---|---|
| 1 | Title | AI system to predict supply chain disruptions (Accenture, Break Through Tech AI Studio) | — |
| 2 | The problem | Forecast next week's delay per route, turn it into Normal / Delayed / Disrupted, and decide whether paying for an intervention saves money | The 5 / 12-day rule and the cost table (README, Model Development) |
| 3 | How we tested it (real data) | Next-week label, chronological split (train until 2024-08-04, test on the last 125 weeks), LightGBM and linear models, training-mean baseline | Split diagram or table from `00_project_rework.ipynb` |
| 4 | Result on real data | Every model equals the training mean (R² ≈ 0). Every week is called Delayed, 0 Disrupted weeks caught, 0 USD saved. A perfect forecast would save 13% | Layer 1 to 3 tables for "Real" in notebook 08 |
| 5 | Why it didn't work | The data has no week-to-week memory (autocorrelation 0.00). Features explain the **same** week (R² 0.54) but not the next one (correlation 0.00). This is a property of the data, not of the models | `results/real_vs_synthetic/data_signal_check.csv` (Real column) |
| 6 | Synthetic data: a controlled proof of concept | Why we built it, and its assumptions: delay carries over (0.56), congestion and container availability lead next week, short disruption episodes, about two-thirds noise. Same route IDs, weeks, columns and modes | Tables in `data/synthetic/README.md` |
| 7 | Result on synthetic data (Layers 1 and 2) | The same pipeline beats the baseline: MAE 1.80 vs. 2.29, R² 0.35, macro-F1 0.48. Delay history helps most | Layer 1 and 2 tables for "Synthetic" in notebook 08 |
| 8 | Money (Layer 3), both datasets | Savings stay near 0% on both, because 12+ day weeks are rarely predicted. Acting without a good forecast loses money. A perfect forecast would save 10 to 13% | `results/real_vs_synthetic/headline_comparison.png` |
| 9 | Takeaways | (1) We tested honestly and documented that the data cannot forecast next week. (2) With leading signals, the framework works end to end. (3) Savings need signals for **severe** weeks | — |
| 10 | Next steps | Add forward-looking data (port closure schedules, weather and congestion forecasts, booked volumes), target the 12+ day weeks directly, use measured costs | README, Next Steps |

## Wording to reuse

- "We tested whether the available data supports forward prediction, documented that it does not, and used a controlled synthetic environment to show how the forecasting and decision framework works when real leading signals are present."
- "Synthetic results describe our simulation, not real-world shipping."
