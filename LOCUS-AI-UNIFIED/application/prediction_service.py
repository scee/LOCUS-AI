
"""
Prediction service for LOCUS AI.

Connects:
- Integrated consumption dataset
- Historical forecasting evaluation
- Future forecasting pipeline
- Forecast analytics

Supports global and territorial prediction scopes.
"""

from __future__ import annotations

import pandas as pd

from application.data_service import get_integrated_dataset

from pipeline.machine_learning import run_consumption_forecast
from pipeline.forecasting import run_future_forecast

from analytics.forecasting import (
    aggregate_forecast,
    compare_forecast_models,
    get_forecast_summary,
    get_annual_forecast_summary,
    prepare_forecast_chart_data,
)


# ============================================================
# DATA PREPARATION
# ============================================================

def _get_valid_parish_data() -> pd.DataFrame:
    """
    Return integrated observations for valid six-character
    territorial codes only.
    """

    df = get_integrated_dataset().copy()

    df["territory_code"] = (
        df["territory_code"].astype("string").str.strip()
    )

    df = df[
        df["territory_code"].str.fullmatch(
            r"[A-Z0-9]{6}",
            na=False,
        )
    ].copy()

    if df.empty:
        raise ValueError(
            "No valid parish-level observations were found."
        )

    return df


def get_prediction_territories() -> pd.DataFrame:
    """
    Return the available parish catalogue.

    Territory names are taken from the most frequent name
    associated with each valid territorial code.
    """

    df = _get_valid_parish_data()

    territories = (
        df.dropna(subset=["territory_name"])
        .groupby("territory_code")["territory_name"]
        .agg(lambda values: values.mode().iloc[0])
        .reset_index()
        .rename(
            columns={
                "territory_code": "code",
                "territory_name": "name",
            }
        )
        .sort_values("name")
        .reset_index(drop=True)
    )

    return territories


def _filter_prediction_scope(
    data: pd.DataFrame,
    scope: str,
    territory_codes: list[str] | None = None,
) -> pd.DataFrame:
    """Filter historical observations according to prediction scope."""

    if scope not in {"Global", "Territorial"}:
        raise ValueError(
            "Prediction scope must be Global or Territorial."
        )

    if scope == "Global":
        return data.copy()

    if not territory_codes:
        raise ValueError(
            "Select at least one territory for territorial predictions."
        )

    selected_codes = [
        str(code).strip()
        for code in territory_codes
    ]

    filtered = data[
        data["territory_code"].isin(selected_codes)
    ].copy()

    if filtered.empty:
        raise ValueError(
            "No historical observations were found "
            "for the selected territories."
        )

    return filtered


# ============================================================
# HISTORICAL EVALUATION
# ============================================================

def evaluate_prediction_models(
    scope: str = "Global",
    territory_codes: list[str] | None = None,
    test_months: int = 12,
) -> dict:
    """
    Evaluate Seasonal Naive and Linear Regression using
    the existing temporal holdout pipeline.
    """

    if test_months < 1:
        raise ValueError("test_months must be at least 1.")

    data = _get_valid_parish_data()

    data = _filter_prediction_scope(
        data=data,
        scope=scope,
        territory_codes=territory_codes,
    )

    result = run_consumption_forecast(
        data=data,
        test_months=test_months,
        verbose=False,
    )

    predictions = result["predictions"].copy()

    # Aggregate historical test predictions by month.
    monthly_evaluation = (
        predictions.groupby("date", as_index=False)[
            [
                "actual_consumption_kwh",
                "seasonal_naive_prediction",
                "regression_prediction",
            ]
        ]
        .sum(min_count=1)
        .sort_values("date")
        .reset_index(drop=True)
    )

    return {
        "metrics": result["metrics"],
        "predictions": predictions,
        "monthly_evaluation": monthly_evaluation,
        "model": result["model"],
    }


# ============================================================
# FUTURE FORECASTING
# ============================================================

def generate_prediction(
    scope: str = "Global",
    horizon_months: int = 12,
    territory_codes: list[str] | None = None,
    test_months: int = 12,
) -> dict:
    """
    Execute the complete prediction workflow.

    Global:
        Forecast all valid parish-level territorial series.

    Territorial:
        Forecast only the selected parishes.

    Both scopes return:
        - Future forecast
        - Aggregated monthly forecast
        - Model comparison
        - Forecast summary
        - Annual summary
        - Chart-ready data
        - Historical evaluation
    """

    if horizon_months < 1:
        raise ValueError("Forecast horizon must be at least one month.")

    if test_months < 1:
        raise ValueError("Historical test period must be at least one month.")

    data = _get_valid_parish_data()

    data = _filter_prediction_scope(
        data=data,
        scope=scope,
        territory_codes=territory_codes,
    )

    # --------------------------------------------------------
    # Future forecasting
    # --------------------------------------------------------

    forecast_result = run_future_forecast(
        data=data,
        horizon_months=horizon_months,
        verbose=False,
    )

    forecast = forecast_result["forecast"].copy()

    # --------------------------------------------------------
    # Forecast analytics
    # --------------------------------------------------------

    aggregated = aggregate_forecast(
        data=forecast,
        level="global",
    )

    comparison = compare_forecast_models(forecast)

    summary = get_forecast_summary(forecast)

    annual_summary = get_annual_forecast_summary(forecast)

    chart_data = prepare_forecast_chart_data(
        data=forecast,
        level="global",
    )

    # --------------------------------------------------------
    # Historical model evaluation
    # --------------------------------------------------------

    evaluation = evaluate_prediction_models(
        scope=scope,
        territory_codes=territory_codes,
        test_months=test_months,
    )

    return {
        "scope": scope,
        "forecast": forecast,
        "aggregated_forecast": aggregated,
        "comparison": comparison,
        "summary": summary,
        "annual_summary": annual_summary,
        "chart_data": chart_data,
        "evaluation": evaluation,
        "metadata": forecast_result["metadata"],
    }
