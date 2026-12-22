
"""
Future monthly consumption forecasting for LOCUS AI.

Models:
1. Linear Regression: recursive monthly forecasting using historical
   consumption lags, calendar features and auxiliary variables.
2. Seasonal Naive: recursive baseline using the same month of the
   previous year.

Auxiliary variables are held at their latest known value per series.
This is an explicit forecasting assumption, not an observed future value.

Series granularity:
territory_code × voltage_level
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from pipeline.machine_learning import (
    TARGET,
    SERIES_KEYS,
    DEFAULT_AUXILIARY_FEATURES,
    _prepare_input,
    _add_lag_features,
)


def _build_model(
    numeric_features: list[str],
    categorical_features: list[str],
) -> Pipeline:
    """Build the same preprocessing and regression structure used in training."""

    numeric_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
            ("scaler", StandardScaler()),
        ]
    )

    categorical_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore")),
        ]
    )

    preprocess = ColumnTransformer(
        transformers=[
            ("numeric", numeric_pipeline, numeric_features),
            ("categorical", categorical_pipeline, categorical_features),
        ]
    )

    return Pipeline(
        steps=[
            ("preprocess", preprocess),
            ("regression", LinearRegression()),
        ]
    )


def _get_feature_columns(
    featured: pd.DataFrame,
    auxiliary_features: list[str],
) -> tuple[list[str], list[str]]:
    """Identify numeric and categorical model inputs."""

    numeric_features = [
        "lag_1",
        "lag_2",
        "lag_3",
        "lag_6",
        "lag_12",
        "rolling_mean_3",
        "rolling_mean_6",
        "month_sin",
        "month_cos",
        "year",
    ] + [f"{column}_lag_1" for column in auxiliary_features]

    numeric_features = list(
        dict.fromkeys(
            column
            for column in numeric_features
            if column in featured.columns
        )
    )

    categorical_features = ["voltage_level"]

    return numeric_features, categorical_features


def _build_future_features(
    forecast_date: pd.Timestamp,
    series_key: tuple[str, str],
    consumption_history: dict[pd.Timestamp, float],
    auxiliary_values: dict[str, float],
    numeric_features: list[str],
    auxiliary_features: list[str],
) -> dict:
    """Build the feature row for one future month and one series."""

    row = {
        "voltage_level": series_key[1],
        "month": forecast_date.month,
        "year": forecast_date.year,
        "month_sin": np.sin(2 * np.pi * forecast_date.month / 12),
        "month_cos": np.cos(2 * np.pi * forecast_date.month / 12),
    }

    for lag in (1, 2, 3, 6, 12):
        reference_date = forecast_date - pd.DateOffset(months=lag)
        row[f"lag_{lag}"] = consumption_history.get(reference_date, np.nan)

    row["rolling_mean_3"] = np.nanmean(
        [
            row["lag_1"],
            row["lag_2"],
            row["lag_3"],
        ]
    )

    row["rolling_mean_6"] = np.nanmean(
        [
            row["lag_1"],
            row["lag_2"],
            row["lag_3"],
            row["lag_6"],
        ]
    )

    for column in auxiliary_features:
        row[f"{column}_lag_1"] = auxiliary_values.get(column, np.nan)

    return {
        column: row.get(column, np.nan)
        for column in numeric_features + ["voltage_level"]
    }


def _initialise_series_histories(
    data: pd.DataFrame,
    auxiliary_features: list[str],
) -> tuple[dict, dict, dict]:
    """
    Prepare independent consumption histories for each territorial series.

    Regression and Seasonal Naive maintain separate histories because
    their recursive predictions can differ.
    """

    regression_histories = {}
    seasonal_histories = {}
    auxiliary_histories = {}

    for series_key, group in data.groupby(SERIES_KEYS, sort=False):

        group = group.sort_values("date")

        consumption_history = {
            pd.Timestamp(row["date"]): float(row[TARGET])
            for _, row in group.iterrows()
        }

        regression_histories[series_key] = consumption_history.copy()
        seasonal_histories[series_key] = consumption_history.copy()

        latest_auxiliary = {}

        for column in auxiliary_features:
            if column not in group.columns:
                continue

            valid_values = pd.to_numeric(
                group[column],
                errors="coerce",
            ).dropna()

            if not valid_values.empty:
                latest_auxiliary[column] = float(valid_values.iloc[-1])

        auxiliary_histories[series_key] = latest_auxiliary

    return (
        regression_histories,
        seasonal_histories,
        auxiliary_histories,
    )


def _recursive_forecast(
    model: Pipeline,
    data: pd.DataFrame,
    horizon_months: int,
    numeric_features: list[str],
    auxiliary_features: list[str],
) -> pd.DataFrame:
    """Generate future monthly predictions for every available series."""

    last_historical_date = data["date"].max()

    future_dates = pd.date_range(
        start=last_historical_date + pd.DateOffset(months=1),
        periods=horizon_months,
        freq="MS",
    )

    (
        regression_histories,
        seasonal_histories,
        auxiliary_histories,
    ) = _initialise_series_histories(data, auxiliary_features)

    forecast_rows = []

    for forecast_date in future_dates:

        for series_key in regression_histories:

            regression_history = regression_histories[series_key]
            seasonal_history = seasonal_histories[series_key]
            auxiliary_values = auxiliary_histories[series_key]

            # Build recursive Linear Regression features.
            feature_row = _build_future_features(
                forecast_date=forecast_date,
                series_key=series_key,
                consumption_history=regression_history,
                auxiliary_values=auxiliary_values,
                numeric_features=numeric_features,
                auxiliary_features=auxiliary_features,
            )

            feature_frame = pd.DataFrame([feature_row])

            regression_prediction = float(
                model.predict(feature_frame)[0]
            )

            # Seasonal Naive uses the same month of the previous year.
            seasonal_reference_date = (
                forecast_date - pd.DateOffset(months=12)
            )

            seasonal_prediction = seasonal_history.get(
                seasonal_reference_date,
                np.nan,
            )

            # Update separate histories for recursive predictions.
            regression_history[forecast_date] = regression_prediction

            if pd.notna(seasonal_prediction):
                seasonal_history[forecast_date] = float(
                    seasonal_prediction
                )

            forecast_rows.append(
                {
                    "date": forecast_date,
                    "territory_code": series_key[0],
                    "voltage_level": series_key[1],
                    "regression_prediction": regression_prediction,
                    "seasonal_naive_prediction": seasonal_prediction,
                }
            )

    return pd.DataFrame(forecast_rows)



def run_future_forecast(
    data: pd.DataFrame | str | Path,
    horizon_months: int = 12,
    auxiliary_features: list[str] | None = None,
    output_dir: str | Path | None = None,
    verbose: bool = True,
) -> dict:
    """
    Train on all eligible parish-level historical observations
    and generate future monthly consumption forecasts.

    Only valid six-character territorial codes are retained.
    Aggregate and placeholder codes are excluded.
    """

    if horizon_months < 1:
        raise ValueError("horizon_months must be at least 1.")

    if verbose:
        print("[1/4] Preparing historical observations...", flush=True)

    df = _prepare_input(data)

    # Keep only valid six-character territorial codes.
    df = df[
        df["territory_code"]
        .astype("string")
        .str.fullmatch(r"[A-Z0-9]{6}", na=False)
    ].copy()

    if df.empty:
        raise ValueError(
            "No valid parish-level observations available for forecasting."
        )

    auxiliary_features = (
        auxiliary_features
        if auxiliary_features is not None
        else DEFAULT_AUXILIARY_FEATURES
    )

    auxiliary_features = [
        column
        for column in auxiliary_features
        if column in df.columns
    ]

    featured = _add_lag_features(df, auxiliary_features)

    training_data = featured.dropna(subset=["lag_12"]).copy()

    if training_data.empty:
        raise ValueError(
            "Insufficient historical data for training: "
            "no observations contain a 12-month lag."
        )

    numeric_features, categorical_features = _get_feature_columns(
        featured,
        auxiliary_features,
    )

    feature_columns = numeric_features + categorical_features

    if verbose:
        print(
            f"      Valid historical observations: {len(df):,}; "
            f"eligible training observations: {len(training_data):,}; "
            f"territorial series: {df.groupby(SERIES_KEYS).ngroups:,}.",
            flush=True,
        )

    if verbose:
        print("[2/4] Training final Linear Regression model...", flush=True)

    model = _build_model(
        numeric_features=numeric_features,
        categorical_features=categorical_features,
    )

    model.fit(
        training_data[feature_columns],
        training_data[TARGET],
    )

    if verbose:
        print("[3/4] Generating recursive future forecasts...", flush=True)

    forecasts = _recursive_forecast(
        model=model,
        data=df,
        horizon_months=horizon_months,
        numeric_features=numeric_features,
        auxiliary_features=auxiliary_features,
    )

    if forecasts.empty:
        raise ValueError("No future forecasts could be generated.")

    last_historical_date = df["date"].max()

    metadata = {
        "target": TARGET,
        "series_keys": SERIES_KEYS,
        "historical_start": str(df["date"].min().date()),
        "historical_end": str(last_historical_date.date()),
        "forecast_start": str(forecasts["date"].min().date()),
        "forecast_end": str(forecasts["date"].max().date()),
        "horizon_months": int(horizon_months),
        "historical_rows": int(len(df)),
        "training_rows": int(len(training_data)),
        "series_count": int(df.groupby(SERIES_KEYS).ngroups),
        "forecast_rows": int(len(forecasts)),
        "excluded_aggregate_rows": int(
            len(_prepare_input(data))
            - len(df)
        ),
        "model": "Linear Regression",
        "baseline": "Seasonal Naive",
        "auxiliary_features": auxiliary_features,
        "auxiliary_assumption": (
            "Latest known auxiliary values are held constant "
            "throughout the forecast horizon."
        ),
        "recursive_forecasting": True,
    }

    if verbose:
        print(
            "[4/4] Forecast completed: "
            f"{metadata['forecast_rows']:,} predictions; "
            f"{metadata['forecast_start']} to {metadata['forecast_end']}.",
            flush=True,
        )

    if output_dir is not None:

        destination = Path(output_dir)
        destination.mkdir(parents=True, exist_ok=True)

        forecasts.to_csv(
            destination / "future_consumption_forecast.csv",
            sep=";",
            index=False,
            encoding="utf-8-sig",
        )

        with (
            destination / "future_consumption_forecast_metadata.json"
        ).open("w", encoding="utf-8") as file:
            json.dump(
                metadata,
                file,
                ensure_ascii=False,
                indent=2,
            )

        try:
            import joblib

            joblib.dump(
                model,
                destination / "future_consumption_model.joblib",
            )
        except ImportError:
            pass

    return {
        "forecast": forecasts,
        "model": model,
        "metadata": metadata,
        "feature_columns": feature_columns,
    }
