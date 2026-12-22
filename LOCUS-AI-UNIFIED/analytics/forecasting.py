
"""
Forecast analytics for LOCUS AI.

This module transforms future forecasting outputs into analytical
summaries suitable for the application and Streamlit interface.

Responsibilities:
- Aggregate forecasts nationally or by selected territories.
- Compare Linear Regression and Seasonal Naive predictions.
- Calculate differences between model predictions.
- Generate monthly and annual summaries.
- Prepare chart-ready data.

Forecast generation and model training remain in pipeline/forecasting.py.
"""

from __future__ import annotations

import pandas as pd


FORECAST_COLUMNS = [
    "date",
    "territory_code",
    "voltage_level",
    "regression_prediction",
    "seasonal_naive_prediction",
]

MODEL_COLUMNS = [
    "regression_prediction",
    "seasonal_naive_prediction",
]


def _validate_forecast_data(data: pd.DataFrame) -> pd.DataFrame:
    """Validate and standardise the forecast DataFrame."""

    if not isinstance(data, pd.DataFrame):
        raise TypeError("Forecast data must be a pandas DataFrame.")

    missing = set(FORECAST_COLUMNS) - set(data.columns)

    if missing:
        raise ValueError(
            f"Missing required forecast columns: {sorted(missing)}"
        )

    df = data[FORECAST_COLUMNS].copy()

    df["date"] = pd.to_datetime(df["date"], errors="coerce")

    for column in MODEL_COLUMNS:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    df["territory_code"] = (
        df["territory_code"].astype("string").str.strip()
    )

    df["voltage_level"] = (
        df["voltage_level"].astype("string").str.strip()
    )

    df = df.dropna(
        subset=["date", "territory_code", "voltage_level"]
    )

    if df.empty:
        raise ValueError("No valid forecast observations available.")

    if df.duplicated(
        subset=["date", "territory_code", "voltage_level"]
    ).any():
        raise ValueError(
            "Duplicate observations found for "
            "date × territory_code × voltage_level."
        )

    return df.sort_values(
        ["date", "territory_code", "voltage_level"]
    ).reset_index(drop=True)


def aggregate_forecast(
    data: pd.DataFrame,
    level: str = "global",
    territory_codes: list[str] | None = None,
) -> pd.DataFrame:
    """
    Aggregate forecasts by month.

    Parameters
    ----------
    data:
        Forecast output from pipeline.forecasting.run_future_forecast.
    level:
        'global' aggregates all available territories.
        'territorial' aggregates selected territories.
    territory_codes:
        Optional list of territory codes. Required for territorial level.

    Returns
    -------
    DataFrame:
        One row per month with aggregated predictions from both models.
    """

    df = _validate_forecast_data(data)

    if level not in {"global", "territorial"}:
        raise ValueError(
            "level must be either 'global' or 'territorial'."
        )

    if level == "territorial":

        if not territory_codes:
            raise ValueError(
                "At least one territory code is required "
                "for territorial aggregation."
            )

        selected_codes = [
            str(code).strip()
            for code in territory_codes
        ]

        df = df[
            df["territory_code"].isin(selected_codes)
        ].copy()

        if df.empty:
            raise ValueError(
                "No forecast observations found for the selected territories."
            )

    aggregated = (
        df.groupby("date", as_index=False)[MODEL_COLUMNS]
        .sum(min_count=1)
        .sort_values("date")
        .reset_index(drop=True)
    )

    return aggregated


def compare_forecast_models(
    data: pd.DataFrame,
) -> pd.DataFrame:
    """
    Compare Linear Regression and Seasonal Naive predictions.

    Returns monthly predictions and absolute/percentage differences.
    Percentage differences are calculated relative to Seasonal Naive.
    """

    df = _validate_forecast_data(data)

    aggregated = (
        df.groupby("date", as_index=False)[MODEL_COLUMNS]
        .sum(min_count=1)
        .sort_values("date")
        .reset_index(drop=True)
    )

    aggregated["absolute_difference"] = (
        aggregated["regression_prediction"]
        - aggregated["seasonal_naive_prediction"]
    ).abs()

    denominator = aggregated["seasonal_naive_prediction"].abs()

    aggregated["percentage_difference"] = (
        aggregated["absolute_difference"]
        .div(denominator.where(denominator != 0))
        .mul(100)
    )

    return aggregated


def get_forecast_summary(
    data: pd.DataFrame,
) -> dict:
    """
    Generate a summary of the forecast period.

    Values represent aggregated consumption across all territories
    and voltage levels for the selected forecast horizon.
    """

    df = _validate_forecast_data(data)

    monthly = (
        df.groupby("date", as_index=False)[MODEL_COLUMNS]
        .sum(min_count=1)
        .sort_values("date")
        .reset_index(drop=True)
    )

    regression_values = monthly["regression_prediction"].dropna()
    seasonal_values = monthly["seasonal_naive_prediction"].dropna()

    def model_summary(values: pd.Series) -> dict:
        if values.empty:
            return {
                "total_forecast": None,
                "average_monthly_forecast": None,
                "first_month_value": None,
                "last_month_value": None,
                "absolute_change": None,
                "percentage_change": None,
            }

        first_value = float(values.iloc[0])
        last_value = float(values.iloc[-1])

        absolute_change = last_value - first_value

        percentage_change = (
            float((absolute_change / abs(first_value)) * 100)
            if first_value != 0
            else None
        )

        return {
            "total_forecast": float(values.sum()),
            "average_monthly_forecast": float(values.mean()),
            "first_month_value": first_value,
            "last_month_value": last_value,
            "absolute_change": float(absolute_change),
            "percentage_change": percentage_change,
        }

    return {
        "forecast_start": str(monthly["date"].min().date()),
        "forecast_end": str(monthly["date"].max().date()),
        "forecast_months": int(monthly["date"].nunique()),
        "territories": int(df["territory_code"].nunique()),
        "series": int(
            df[["territory_code", "voltage_level"]]
            .drop_duplicates()
            .shape[0]
        ),
        "linear_regression": model_summary(regression_values),
        "seasonal_naive": model_summary(seasonal_values),
    }


def get_annual_forecast_summary(
    data: pd.DataFrame,
) -> pd.DataFrame:
    """
    Aggregate monthly forecasts into annual consumption totals.

    The annual values are sums of the monthly predictions.
    """

    df = _validate_forecast_data(data)

    df["year"] = df["date"].dt.year

    annual = (
        df.groupby("year", as_index=False)[MODEL_COLUMNS]
        .sum(min_count=1)
        .sort_values("year")
        .reset_index(drop=True)
    )

    return annual


def prepare_forecast_chart_data(
    data: pd.DataFrame,
    level: str = "global",
    territory_codes: list[str] | None = None,
) -> pd.DataFrame:
    """
    Prepare aggregated forecasts in long format for Plotly charts.

    Returns:
        date | Model | Predicted Consumption
    """

    aggregated = aggregate_forecast(
        data=data,
        level=level,
        territory_codes=territory_codes,
    )

    chart_data = aggregated.melt(
        id_vars="date",
        value_vars=MODEL_COLUMNS,
        var_name="Model",
        value_name="Predicted Consumption",
    )

    model_labels = {
        "regression_prediction": "Linear Regression",
        "seasonal_naive_prediction": "Seasonal Naive",
    }

    chart_data["Model"] = chart_data["Model"].map(model_labels)

    return chart_data.sort_values(
        ["date", "Model"]
    ).reset_index(drop=True)
