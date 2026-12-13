"""Shared setup for the next-week delay notebooks (05_next_week_delay_model_a / _model_b).

Both notebooks import from here, so model A and model B go through the identical pipeline:
the same rows and split, the same regressor and early-stopping rule, the same baselines,
the same scores per test period, the same bootstrap, and the same format for saved results.
Only the feature list differs. A later comparison notebook can read the saved results.
"""
import json
import os
import warnings

import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor, early_stopping
from sklearn.metrics import (average_precision_score, f1_score, mean_absolute_error, mean_squared_error,
                             precision_score, r2_score, recall_score)

DATA_PATH = "../../../data/preprocessed/regression/original/next_week_delay_dataset.csv"
RESULTS_DIR = "../../../results/regression/original/next_week_delay"
TARGET = "target_delay_next_week"
TARGET_STATUS = "target_status_next_week"

# Model A: the 7 features chosen in 02_2, at week t
FEATURES_A = ["geopolitical_risk_score", "port_congestion_index", "weather_disruption_score",
              "origin_active_event_risk", "destination_active_event_risk",
              "covid_supply_shock_active", "russia_ukraine_war_active"]
# Model B: A + 12 history features (3 signals x 4 summaries), all from weeks up to t
SIGNALS = ["port_congestion_index", "weather_disruption_score", "geopolitical_risk_score"]
HISTORY_FEATURES = [f"{col}_{kind}" for col in SIGNALS for kind in ["lag1", "delta1", "roll4_mean", "roll4_max"]]
FEATURES_B = FEATURES_A + HISTORY_FEATURES

# 02_3: from this target week on (the last 30 weeks), delays shift up and Disrupted jumps to ~19%
SHIFT_START = pd.Timestamp("2026-06-07")
PERIODS = ["all test weeks", "before 2026-06-07", "last 30 weeks"]

# Business rule (verified on all rows in 01_2): Normal < 5 <= Delayed < 12 <= Disrupted
STATUS_ORDER = ["Normal", "Delayed", "Disrupted"]
DELAYED_FROM, DISRUPTED_FROM = 5.0, 12.0

# Fixed LightGBM settings: no tuning, the same for both models. n_estimators is only the upper
# limit; the actual number of trees is chosen by early stopping (see fit_with_early_stopping).
MODEL_PARAMS = {
    "objective": "regression",      # L2 (squared error)
    "n_estimators": 2000,
    "learning_rate": 0.03,
    "num_leaves": 15,
    "min_child_samples": 50,
    "subsample": 0.8,
    "subsample_freq": 1,
    "colsample_bytree": 0.8,
    "reg_lambda": 1.0,
    "random_state": 42,
    "n_jobs": -1,
    "deterministic": True,
    "force_row_wise": True,
    "verbose": -1,
}
EARLY_STOPPING_ROUNDS = 100

# Readable names for tables
NICE_NAMES = {"geopolitical_risk_score": "Geopolitical risk", "port_congestion_index": "Port congestion",
              "weather_disruption_score": "Weather disruption", "origin_active_event_risk": "Origin event risk",
              "destination_active_event_risk": "Destination event risk", "covid_supply_shock_active": "COVID flag",
              "russia_ukraine_war_active": "Russia-Ukraine war flag"}
SUFFIX_NAMES = {"_lag1": ": last week", "_delta1": ": change since last week",
                "_roll4_mean": ": 4-week mean", "_roll4_max": ": 4-week max"}


def readable(name):
    """'port_congestion_index_roll4_max' -> 'Port congestion: 4-week max'."""
    for suffix, text in SUFFIX_NAMES.items():
        if name.endswith(suffix):
            return NICE_NAMES[name[:-len(suffix)]] + text
    return NICE_NAMES.get(name, name)


def delay_to_status(delay):
    """Map delays (days) to statuses with the business rule; boundaries belong to the higher status."""
    delay = np.asarray(delay, dtype=float)
    return np.select([delay < DELAYED_FROM, delay < DISRUPTED_FROM], ["Normal", "Delayed"], "Disrupted").astype(object)


def load_dataset(path=DATA_PATH):
    """The next-week dataset as (df, train, test), split by the `split` column.

    Adds `delay_this_week` (week t's delay), used ONLY by the persistence baseline, never as a feature.
    It is the previous row's label: for route r, the label of week t-1 is the delay of week t.
    A route's first kept row (week 2015-01-11) has no previous row, so it is missing there. Those 50 rows
    are all in train; every test row has it (the first test week's value comes from the last train label,
    a delay already known at the end of week t).
    """
    df = pd.read_csv(path)
    for col in ["date", "target_date"]:
        df[col] = pd.to_datetime(df[col], format="%m/%d/%Y")
    df = df.sort_values(["route_id", "date"]).reset_index(drop=True)

    previous = df.groupby("route_id")[["target_date", TARGET]].shift(1)
    df["delay_this_week"] = previous[TARGET]
    has_previous = previous["target_date"].notna()
    assert (previous.loc[has_previous, "target_date"] == df.loc[has_previous, "date"]).all()

    train = df[df["split"] == "train"].reset_index(drop=True)
    test = df[df["split"] == "test"].reset_index(drop=True)
    assert test["delay_this_week"].notna().all()
    assert (delay_to_status(df[TARGET]) == df[TARGET_STATUS].to_numpy()).all()
    return df, train, test


def test_periods(test):
    """The 3 test periods as boolean masks over the test rows."""
    target_date = test["target_date"].to_numpy()
    return {
        "all test weeks": np.ones(len(test), dtype=bool),
        "before 2026-06-07": target_date < SHIFT_START.to_datetime64(),
        "last 30 weeks": target_date >= SHIFT_START.to_datetime64(),
    }


def make_model(**overrides):
    """The one fixed regressor used by both notebooks."""
    return LGBMRegressor(**{**MODEL_PARAMS, **overrides})


def validation_slice(train):
    """Chronological validation slice: the last 20% of TRAINING target weeks. Returns (fit_part, valid_part)."""
    weeks = np.sort(train["target_date"].unique())
    valid_start = weeks[int(0.8 * len(weeks))]
    return train[train["target_date"] < valid_start], train[train["target_date"] >= valid_start]


def _fit_with_eval(model, fit_part, valid_part, features, callbacks=None):
    """Fit while tracking the validation L2 after every tree."""
    with warnings.catch_warnings():
        # LightGBM >= 4.6 renames eval_set; the old name still works and keeps older versions supported
        warnings.filterwarnings("ignore", message=".*eval_set.*deprecated.*")
        return model.fit(fit_part[features], fit_part[TARGET],
                         eval_set=[(valid_part[features], valid_part[TARGET])], eval_metric="l2",
                         callbacks=callbacks)


def validation_curve(train, features, n_trees=(1, 10, 50, 100, 250, 500)):
    """Validation RMSE after n trees (no early stopping), vs. predicting the fit part's mean.

    Uses only the training weeks (fit part -> validation slice). Shows whether more trees would have helped.
    """
    fit_part, valid_part = validation_slice(train)
    model = _fit_with_eval(make_model(n_estimators=max(n_trees)), fit_part, valid_part, features)
    rmse = np.sqrt(model.evals_result_["valid_0"]["l2"])
    mean_rmse = float(np.sqrt(mean_squared_error(valid_part[TARGET],
                                                 np.full(len(valid_part), fit_part[TARGET].mean()))))
    curve = pd.DataFrame({"trees": list(n_trees), "validation RMSE": [rmse[n - 1] for n in n_trees]})
    curve["minus training-mean RMSE"] = curve["validation RMSE"] - mean_rmse
    return curve.set_index("trees"), mean_rmse


def fit_with_early_stopping(train, features):
    """Choose the number of trees on the validation slice, then refit on all training rows with that number.

    1) fit on the first 80% of training target weeks, stop when the validation L2 hasn't improved for
       EARLY_STOPPING_ROUNDS trees; 2) refit make_model(n_estimators=best) on all training rows.
    Returns (final_model, info dict).
    """
    fit_part, valid_part = validation_slice(train)
    probe = _fit_with_eval(make_model(), fit_part, valid_part, features,
                           callbacks=[early_stopping(EARLY_STOPPING_ROUNDS, verbose=False)])
    best_trees = int(max(probe.best_iteration_, 1))
    valid_pred = probe.predict(valid_part[features], num_iteration=best_trees)
    final_model = make_model(n_estimators=best_trees).fit(train[features], train[TARGET])
    info = {
        "fit_rows": len(fit_part), "valid_rows": len(valid_part),
        "valid_first_target_week": str(valid_part["target_date"].min().date()),
        "valid_last_target_week": str(valid_part["target_date"].max().date()),
        "chosen_n_estimators": best_trees,
        "valid_mae_model": mean_absolute_error(valid_part[TARGET], valid_pred),
        "valid_mae_fit_part_mean": mean_absolute_error(valid_part[TARGET],
                                                       np.full(len(valid_part), fit_part[TARGET].mean())),
        "valid_rmse_model": float(np.sqrt(mean_squared_error(valid_part[TARGET], valid_pred))),
        "valid_rmse_fit_part_mean": float(np.sqrt(mean_squared_error(
            valid_part[TARGET], np.full(len(valid_part), fit_part[TARGET].mean())))),
    }
    return final_model, info


def baseline_predictions(train, test):
    """The 3 baselines, computed identically in both notebooks.

    - training mean / training median: one number (from all training labels) for every test row
    - persistence: next week's delay = this week's delay (`delay_this_week`, available for every test row)
    """
    return {
        "Training mean": np.full(len(test), train[TARGET].mean()),
        "Training median": np.full(len(test), train[TARGET].median()),
        "Persistence (this week's delay)": test["delay_this_week"].to_numpy(),
    }


def regression_scores(y_true, y_pred):
    """MAE, RMSE, R^2, and MAE on the rows whose true next-week status is Disrupted."""
    y_true, y_pred = np.asarray(y_true, dtype=float), np.asarray(y_pred, dtype=float)
    disrupted = y_true >= DISRUPTED_FROM
    return {
        "mae": mean_absolute_error(y_true, y_pred),
        "rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "r2": r2_score(y_true, y_pred),
        "mae_disrupted_weeks": mean_absolute_error(y_true[disrupted], y_pred[disrupted]) if disrupted.any() else np.nan,
    }


def status_scores(y_true, predicted_delay):
    """Scores after mapping predicted delays to statuses with delay_to_status.

    y_true: true next-week delays or true statuses. Disrupted PR-AUC ranks rows by the predicted delay
    (threshold-free); its random level is the Disrupted rate of these rows.
    """
    y_true = np.asarray(y_true)
    true_status = delay_to_status(y_true) if np.issubdtype(y_true.dtype, np.number) else y_true.astype(object)
    predicted_delay = np.asarray(predicted_delay, dtype=float)
    predicted_status = delay_to_status(predicted_delay)
    per_status = f1_score(true_status, predicted_status, labels=STATUS_ORDER, average=None, zero_division=0)
    is_true, is_pred = true_status == "Disrupted", predicted_status == "Disrupted"
    return {
        "macro_f1": f1_score(true_status, predicted_status, labels=STATUS_ORDER, average="macro", zero_division=0),
        "f1_normal": per_status[0], "f1_delayed": per_status[1], "f1_disrupted": per_status[2],
        "disrupted_precision": precision_score(is_true, is_pred, zero_division=0),
        "disrupted_recall": recall_score(is_true, is_pred, zero_division=0),
        "disrupted_pr_auc": average_precision_score(is_true, predicted_delay),
        "disrupted_rate": is_true.mean(),
        "predicted_disrupted_rows": int(is_pred.sum()),
    }


def random_guess_status_scores(y_true):
    """Expected scores of guessing each status at random at its share of these rows."""
    rate = (np.asarray(y_true, dtype=float) >= DISRUPTED_FROM).mean()
    return {"macro_f1": 1 / 3, "f1_disrupted": rate, "disrupted_precision": rate, "disrupted_recall": rate,
            "disrupted_pr_auc": rate, "disrupted_rate": rate}


def score_table(test, predictions, score_function):
    """One row per (period, predictor): score_function(true delays, predicted delays) for each test period."""
    y = test[TARGET].to_numpy()
    rows = []
    for period, mask in test_periods(test).items():
        for name, pred in predictions.items():
            rows.append({"period": period, "predictor": name, **score_function(y[mask], pred[mask])})
        if score_function is status_scores:
            rows.append({"period": period, "predictor": "Random guess", **random_guess_status_scores(y[mask])})
    return pd.DataFrame(rows).set_index(["period", "predictor"])


def week_block_bootstrap(test, model_pred, baseline_pred, n_resamples=1000, seed=42):
    """95% interval for MAE(model) - MAE(baseline) per test period, resampling whole target weeks.

    All 50 routes of a target week stay together, so week-to-week shocks shared by routes are kept.
    Negative = the model has the smaller error.
    """
    y = test[TARGET].to_numpy()
    ae_model, ae_base = np.abs(y - model_pred), np.abs(y - baseline_pred)
    rng = np.random.default_rng(seed)
    rows = []
    for period, mask in test_periods(test).items():
        weeks = test["target_date"].to_numpy()[mask]
        unique_weeks, week_index = np.unique(weeks, return_inverse=True)
        n_weeks = len(unique_weeks)
        # per-week sums of absolute errors and row counts, so a resample is a cheap sum
        sum_model = np.bincount(week_index, weights=ae_model[mask], minlength=n_weeks)
        sum_base = np.bincount(week_index, weights=ae_base[mask], minlength=n_weeks)
        count = np.bincount(week_index, minlength=n_weeks)
        draws = rng.integers(0, n_weeks, size=(n_resamples, n_weeks))
        diffs = (sum_model[draws].sum(1) - sum_base[draws].sum(1)) / count[draws].sum(1)
        rows.append({"period": period, "target weeks": n_weeks,
                     "MAE difference": ae_model[mask].mean() - ae_base[mask].mean(),
                     "95% interval low": np.percentile(diffs, 2.5), "95% interval high": np.percentile(diffs, 97.5)})
    return pd.DataFrame(rows).set_index("period")


def gain_share(model, features):
    """LightGBM gain per feature as % of the total, largest first."""
    gain = pd.Series(model.booster_.feature_importance(importance_type="gain"), index=features)
    return (100 * gain / gain.sum()).sort_values(ascending=False)


def _long(table, family):
    long = table.reset_index().melt(id_vars=["period", "predictor"], var_name="metric", value_name="value")
    long.insert(1, "family", family)
    return long.dropna(subset=["value"])


def save_results(model_name, test, model_pred, regression_df, status_df, bootstrap_df, settings,
                 results_dir=RESULTS_DIR):
    """Save one model's results in the shared format: results/regression/original/next_week_delay/<model_a|model_b>/.

    - test_predictions.csv: one row per test row (true and predicted delay and status)
    - scores.csv: long format, one row per (period, family, predictor, metric); families are
      'regression', 'status' and 'bootstrap' (MAE difference model - training mean)
    - settings.json: features, model parameters, chosen n_estimators, validation slice, baseline choices
    """
    folder = os.path.join(results_dir, model_name.lower().replace(" ", "_"))
    os.makedirs(folder, exist_ok=True)

    predictions_df = pd.DataFrame({
        "date": test["date"], "route_id": test["route_id"], "target_date": test["target_date"],
        "true_delay": test[TARGET], "predicted_delay": model_pred,
        "true_status": test[TARGET_STATUS], "predicted_status": delay_to_status(model_pred),
    })
    predictions_df.to_csv(os.path.join(folder, "test_predictions.csv"), index=False, date_format="%m/%d/%Y")

    boot = bootstrap_df.reset_index().assign(predictor=f"{model_name} - Training mean")
    boot = boot.set_index(["period", "predictor"])
    scores = pd.concat([_long(regression_df, "regression"), _long(status_df, "status"), _long(boot, "bootstrap")])
    scores.insert(0, "model", model_name)
    scores.to_csv(os.path.join(folder, "scores.csv"), index=False)

    with open(os.path.join(folder, "settings.json"), "w", encoding="utf-8") as f:
        json.dump({"model": model_name, **settings}, f, indent=2,
                  default=lambda value: value.item() if hasattr(value, "item") else str(value))
    return folder
