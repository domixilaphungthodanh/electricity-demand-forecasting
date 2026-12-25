"""Predict all 24 UTC hours using load available by the previous UTC day."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data/germany_load.csv"
REPORTS = ROOT / "reports"
NAMES = ["Naive 24h", "Naive 168h", "Ridge", "Gradient Boosting"]


def load_series():
    frame = pd.read_csv(DATA, parse_dates=["timestamp_utc"])
    load = frame.set_index("timestamp_utc")["load_mw"]
    if str(load.index.tz) != "UTC":
        raise ValueError("Expected UTC timestamps")
    if not load.index.equals(pd.date_range(load.index[0], load.index[-1], freq="h")):
        raise ValueError("Expected consecutive, unique hours")
    if not np.isfinite(load).all() or (load <= 0).any():
        raise ValueError("Load must be positive and finite")
    return load


def features(load, targets):
    local = targets.tz_convert("Europe/Berlin")
    hour_angle = 2 * np.pi * local.hour / 24
    year_angle = 2 * np.pi * (local.dayofyear - 1) / 365.2425
    x = pd.DataFrame(index=targets)
    x["hour_sin"], x["hour_cos"] = np.sin(hour_angle), np.cos(hour_angle)
    x["year_sin"], x["year_cos"] = np.sin(year_angle), np.cos(year_angle)
    for weekday in range(7):
        x[f"weekday_{weekday}"] = (local.dayofweek == weekday).astype(int)
    cutoff = targets.normalize()
    for lag in (24, 48, 72, 168, 336):
        source = targets - pd.Timedelta(hours=lag)
        if not (source < cutoff).all():
            raise ValueError("A lag crosses the forecast cutoff")
        x[f"lag_{lag}"] = load.reindex(source).to_numpy()
    daily_mean = load.resample("D").mean()
    x["previous_day_mean"] = daily_mean.reindex(cutoff - pd.Timedelta(days=1)).to_numpy()
    return x


def fit_models(x, y):
    models = {
        "Ridge": make_pipeline(StandardScaler(), Ridge(alpha=20.0)),
        "Gradient Boosting": HistGradientBoostingRegressor(
            max_iter=200, learning_rate=0.07, max_leaf_nodes=31, random_state=42
        ),
    }
    with threadpool_limits(limits=2):
        for model in models.values():
            model.fit(x, y)
    return models


def predict(models, x):
    values = pd.DataFrame({"Naive 24h": x["lag_24"], "Naive 168h": x["lag_168"]})
    with threadpool_limits(limits=2):
        for name, model in models.items():
            values[name] = model.predict(x)
    return values[NAMES]


def scores(prediction, truth):
    error = prediction.sub(truth, axis="index")
    return pd.DataFrame({
        "mae_mw": error.abs().mean(),
        "rmse_mw": (error ** 2).mean() ** 0.5,
        "wmape_pct": 100 * error.abs().sum() / truth.sum(),
    }).sort_values("mae_mw")


def draw(load, test, future, best):
    start = test.index[-168]
    fig, axes = plt.subplots(2, 1, figsize=(10, 6), layout="constrained")
    axes[0].plot(load.loc[start:test.index[-1]] / 1000, label="Thực tế", color="#1A3654")
    axes[0].plot(test[best].tail(168) / 1000, "--", label=best, color="#AC4018")
    axes[0].set_title("Tuần cuối tập kiểm tra · UTC", loc="left")
    axes[1].plot(load.tail(48) / 1000, label="Thực tế", color="#1A3654")
    axes[1].plot(future / 1000, ".--", label=best, color="#AC4018")
    axes[1].axvline(future.index[0], color=".55", linewidth=1)
    axes[1].set_title("Dự báo 24 giờ từ 01/10/2020 00:00 UTC", loc="left")
    for ax in axes:
        ax.grid(alpha=.2)
        ax.set_ylabel("Phụ tải (GW)")
        ax.legend(frameon=False)
    fig.savefig(REPORTS / "forecast.png", dpi=150)
    plt.close(fig)


def main():
    REPORTS.mkdir(exist_ok=True)
    load = load_series()
    x = features(load, load.index).dropna()
    y = load.loc[x.index]
    train = x.index.year <= 2018
    valid = x.index.year == 2019
    test = x.index.year == 2020

    validation = predict(fit_models(x.loc[train], y.loc[train]), x.loc[valid])
    ranking = scores(validation, y.loc[valid])
    best = ranking.index[0]

    evaluated = predict(fit_models(x.loc[train | valid], y.loc[train | valid]), x.loc[test])
    test_scores = scores(evaluated, y.loc[test])
    by_lead = pd.concat(
        {lead + 1: scores(evaluated.loc[evaluated.index.hour == lead],
                          y.loc[evaluated.index[evaluated.index.hour == lead]])
         for lead in range(24)}, names=["lead_hours", "model"]
    )
    final = fit_models(x, y) if best in NAMES[2:] else {}
    targets = pd.date_range(load.index[-1] + pd.Timedelta(hours=1), periods=24, freq="h")
    upcoming = features(load, targets)
    if upcoming.isna().any().any():
        raise ValueError("Incomplete forecast inputs")
    values = predict(final, upcoming)[best] if final else upcoming[
        "lag_24" if best == "Naive 24h" else "lag_168"
    ]
    forecast = values.rename("forecast_mw")
    ranking.to_csv(REPORTS / "validation_metrics.csv")
    test_scores.to_csv(REPORTS / "test_metrics.csv")
    by_lead.to_csv(REPORTS / "test_by_lead.csv")
    evaluated.assign(actual_mw=y.loc[test]).rename_axis("timestamp_utc").to_csv(
        REPORTS / "test_predictions.csv"
    )
    forecast.rename_axis("timestamp_utc").to_csv(REPORTS / "forecast.csv")
    draw(load, evaluated, forecast, best)
    print(f"{len(load)} observations; {valid.sum()} validation hours; {test.sum()} test hours")
    print(f"Selected: {best}\n{ranking.round(2)}\n\n{test_scores.round(2)}")
    print(f"Forecast range: {forecast.min():.0f} to {forecast.max():.0f} MW")


if __name__ == "__main__":
    main()
