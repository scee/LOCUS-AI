import numpy as np
import pandas as pd
from pipeline.machine_learning import run_consumption_forecast


def test_forecast_uses_temporal_holdout_and_returns_metrics():
    dates = pd.date_range("2021-01-01", periods=36, freq="MS")
    rows = []
    for code, scale in [("010101", 1.0), ("010102", 2.0)]:
        for i, date in enumerate(dates):
            value = scale * (100 + i + 10 * np.sin(2 * np.pi * date.month / 12))
            rows.append({
                "date": date, "territory_code": code, "voltage_level": "BT",
                "target_consumption_kwh": value,
                "upac_capacity_kw": float(i),
            })
    result = run_consumption_forecast(pd.DataFrame(rows), test_months=6)
    metrics = result["metrics"]
    assert metrics["test_months"] == 6
    assert metrics["train_rows"] > 0
    assert metrics["test_rows"] == 12
    assert metrics["baseline_seasonal_naive"]["mae"] >= 0
    assert metrics["linear_regression"]["rmse"] >= 0
    assert len(result["predictions"]) == 12


def test_forecast_rejects_duplicate_series_month():
    rows = pd.DataFrame({
        "date": ["2021-01-01", "2021-01-01"],
        "territory_code": ["010101", "010101"],
        "voltage_level": ["BT", "BT"],
        "target_consumption_kwh": [100, 110],
    })
    try:
        run_consumption_forecast(rows)
    except ValueError as exc:
        assert "duplicados" in str(exc)
    else:
        raise AssertionError("Era esperada uma exceção para duplicados.")
