"""
Previsão inicial do consumo energético do LOCUS AI.

Variável-alvo: consumo observado (kWh).
Série: código de freguesia × nível de tensão.
Validação: holdout temporal (últimos N meses), sem divisão aleatória.

Modelos:
1) baseline sazonal: valor observado no mesmo mês do ano anterior (lag 12);
2) regressão linear multivariável com lags, estatísticas móveis, calendário
   e variáveis auxiliares territoriais/energéticas disponíveis.

A previsão E-REDES (previsao-de-consumo.csv) não é usada como rótulo nem
como variável explicativa nesta primeira experiência.
"""
from __future__ import annotations

from pathlib import Path
import json

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


TARGET = "target_consumption_kwh"
SERIES_KEYS = ["territory_code", "voltage_level"]
DEFAULT_AUXILIARY_FEATURES = [
    "upac_installations",
    "upac_capacity_kw",
    "active_cpes",
    "contracts_by_power_band",
    "contracted_power",
    "power_contracts",
]


def _prepare_input(data: pd.DataFrame | str | Path) -> pd.DataFrame:
    if isinstance(data, (str, Path)):
        df = pd.read_csv(data, sep=";", encoding="utf-8-sig", dtype={"territory_code": "string"})
    else:
        df = data.copy()

    required = {"date", *SERIES_KEYS, TARGET}
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f"Colunas obrigatórias em falta: {sorted(missing)}")

    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.to_period("M").dt.to_timestamp()
    df[TARGET] = pd.to_numeric(df[TARGET], errors="coerce")
    df["territory_code"] = df["territory_code"].astype("string")
    df["voltage_level"] = df["voltage_level"].astype("string")
    df = df.dropna(subset=["date", *SERIES_KEYS, TARGET])
    if df.duplicated(["date", *SERIES_KEYS]).any():
        raise ValueError("Existem duplicados por date × territory_code × voltage_level.")
    return df.sort_values([*SERIES_KEYS, "date"]).reset_index(drop=True)


def _add_lag_features(df: pd.DataFrame, auxiliary_features: list[str]) -> pd.DataFrame:
    result = df.copy()
    result["month"] = result["date"].dt.month
    result["year"] = result["date"].dt.year
    result["month_sin"] = np.sin(2 * np.pi * result["month"] / 12)
    result["month_cos"] = np.cos(2 * np.pi * result["month"] / 12)

    # Junção por data deslocada, em vez de shift por número de linhas:
    # garante que lag_12 representa efetivamente o mesmo mês do ano anterior,
    # mesmo quando uma série tem meses em falta.
    for lag in (1, 2, 3, 6, 12):
        lagged = df[["date", *SERIES_KEYS, TARGET]].copy()
        lagged["date"] = lagged["date"] + pd.DateOffset(months=lag)
        lagged = lagged.rename(columns={TARGET: f"lag_{lag}"})
        result = result.merge(lagged, on=["date", *SERIES_KEYS], how="left", validate="one_to_one")

    result["rolling_mean_3"] = result[["lag_1", "lag_2", "lag_3"]].mean(axis=1)
    result["rolling_mean_6"] = result[["lag_1", "lag_2", "lag_3", "lag_6"]].mean(axis=1)

    # Variáveis auxiliares também são desfasadas um mês: para prever o
    # consumo do mês t só usamos informação auxiliar disponível até t-1.
    for col in auxiliary_features:
        if col in result.columns:
            lagged_aux = df[["date", *SERIES_KEYS, col]].copy()
            lagged_aux["date"] = lagged_aux["date"] + pd.DateOffset(months=1)
            lagged_aux = lagged_aux.rename(columns={col: f"{col}_lag_1"})
            result = result.merge(
                lagged_aux, on=["date", *SERIES_KEYS], how="left",
                validate="one_to_one",
            )
            result[f"{col}_lag_1"] = pd.to_numeric(
                result[f"{col}_lag_1"], errors="coerce"
            )
    return result


def _metrics(actual: pd.Series, predicted: np.ndarray) -> dict:
    return {
        "mae": float(mean_absolute_error(actual, predicted)),
        "rmse": float(np.sqrt(mean_squared_error(actual, predicted))),
    }


def run_consumption_forecast(
    data: pd.DataFrame | str | Path,
    test_months: int = 12,
    auxiliary_features: list[str] | None = None,
    output_dir: str | Path | None = None,
    verbose: bool = True,
) -> dict:
    """
    Treina e avalia baseline sazonal e regressão linear.

    Retorna dicionário com métricas, previsões de teste e modelo ajustado.
    Se output_dir for indicado, guarda previsões, métricas e modelo.
    """
    if test_months < 1:
        raise ValueError("test_months tem de ser >= 1.")

    if verbose:
        print("[1/4] A preparar observações e séries temporais...", flush=True)
    df = _prepare_input(data)
    aux = auxiliary_features if auxiliary_features is not None else DEFAULT_AUXILIARY_FEATURES
    aux = [c for c in aux if c in df.columns]
    featured = _add_lag_features(df, aux)
    if verbose:
        print(f"      Observações carregadas: {len(df):,}; séries: "
              f"{df.groupby(SERIES_KEYS).ngroups:,}.", flush=True)

    # Sem lag sazonal não há baseline comparável nem histórico anual suficiente.
    featured = featured.dropna(subset=["lag_12"]).copy()
    if featured.empty:
        raise ValueError("Dados insuficientes: não existem observações com lag sazonal de 12 meses.")

    unique_dates = sorted(featured["date"].dropna().unique())
    if len(unique_dates) <= test_months:
        raise ValueError(
            f"Existem apenas {len(unique_dates)} meses elegíveis; "
            f"são necessários mais de {test_months}."
        )
    cutoff = pd.Timestamp(unique_dates[-test_months])
    train = featured[featured["date"] < cutoff].copy()
    test = featured[featured["date"] >= cutoff].copy()
    if train.empty or test.empty:
        raise ValueError("A divisão temporal produziu treino ou teste vazio.")
    if verbose:
        print(f"[2/4] Divisão temporal: treino={len(train):,}; teste={len(test):,}; "
              f"período de teste={test['date'].min():%Y-%m} a {test['date'].max():%Y-%m}.",
              flush=True)

    numeric_features = [
        "lag_1", "lag_2", "lag_3", "lag_6", "lag_12",
        "rolling_mean_3", "rolling_mean_6", "month_sin", "month_cos", "year",
    ] + [f"{c}_lag_1" for c in aux]
    categorical_features = ["voltage_level"]
    numeric_features = list(dict.fromkeys(c for c in numeric_features if c in featured.columns))

    numeric_pipeline = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
        ("scaler", StandardScaler()),
    ])
    categorical_pipeline = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore")),
    ])
    preprocess = ColumnTransformer(transformers=[
        ("numeric", numeric_pipeline, numeric_features),
        ("categorical", categorical_pipeline, categorical_features),
    ])
    model = Pipeline(steps=[
        ("preprocess", preprocess),
        ("regression", LinearRegression()),
    ])

    feature_columns = numeric_features + categorical_features
    if verbose:
        print("[3/4] A treinar regressão linear...", flush=True)
    model.fit(train[feature_columns], train[TARGET])
    regression_predictions = model.predict(test[feature_columns])
    seasonal_predictions = test["lag_12"].to_numpy()

    predictions = test[["date", *SERIES_KEYS, TARGET]].copy()
    predictions = predictions.rename(columns={TARGET: "actual_consumption_kwh"})
    predictions["seasonal_naive_prediction"] = seasonal_predictions
    predictions["regression_prediction"] = regression_predictions

    results = {
        "target": TARGET,
        "series_keys": SERIES_KEYS,
        "train_start": str(train["date"].min().date()),
        "train_end": str(train["date"].max().date()),
        "test_start": str(test["date"].min().date()),
        "test_end": str(test["date"].max().date()),
        "train_rows": int(len(train)),
        "test_rows": int(len(test)),
        "test_months": int(test["date"].nunique()),
        "baseline_seasonal_naive": _metrics(test[TARGET], seasonal_predictions),
        "linear_regression": _metrics(test[TARGET], regression_predictions),
        "feature_columns": feature_columns,
    }

    if verbose:
        print("[4/4] Avaliação concluída: "
              f"baseline MAE={results['baseline_seasonal_naive']['mae']:.2f}; "
              f"regressão MAE={results['linear_regression']['mae']:.2f}.", flush=True)

    if output_dir is not None:
        destination = Path(output_dir)
        destination.mkdir(parents=True, exist_ok=True)
        predictions.to_csv(
            destination / "previsoes_consumo_teste.csv",
            sep=";", index=False, encoding="utf-8-sig",
        )
        with (destination / "metricas_previsao_consumo.json").open("w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        try:
            import joblib
            joblib.dump(model, destination / "modelo_regressao_consumo.joblib")
        except ImportError:
            pass

    return {
        "metrics": results,
        "predictions": predictions,
        "model": model,
        "featured_data": featured,
    }
