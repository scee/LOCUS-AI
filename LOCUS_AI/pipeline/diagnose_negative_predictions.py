"""
Diagnóstico detalhado de previsões negativas — LOCUS AI.

Reproduz a preparação temporal da Experiência 02, carrega o modelo
LinearRegression já treinado e identifica as previsões negativas.
Exporta valores originais, valores transformados pelo pré-processamento
e contribuições lineares por variável.

Executar a partir da raiz do projeto:
    python -m pipeline.diagnose_negative_predictions
"""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from pipeline.machine_learning import (
    TARGET,
    SERIES_KEYS,
    DEFAULT_AUXILIARY_FEATURES,
    _prepare_input,
    _add_lag_features,
)


ROOT = Path(__file__).resolve().parents[1]
EXPERIMENT_DIR = (
    ROOT / "reports" / "machine_learning" / "experiencia_02_corrigida"
)
DATA_FILE = ROOT / "data" / "processed" / "consumo_integrado_modelacao.csv"
MODEL_FILE = EXPERIMENT_DIR / "modelo_regressao_consumo.joblib"
PREDICTIONS_FILE = EXPERIMENT_DIR / "previsoes_consumo_teste.csv"
OUTPUT_DIR = EXPERIMENT_DIR / "diagnostico_erros"
OUTPUT_FILE = OUTPUT_DIR / "previsoes_negativas_detalhe.csv"
SUMMARY_FILE = OUTPUT_DIR / "resumo_previsoes_negativas.json"


def load_modeling_data() -> pd.DataFrame:
    if not DATA_FILE.exists():
        raise FileNotFoundError(f"Dataset não encontrado: {DATA_FILE}")
    return _prepare_input(DATA_FILE)


def rebuild_test_features(data: pd.DataFrame, test_months: int = 12):
    auxiliary = [c for c in DEFAULT_AUXILIARY_FEATURES if c in data.columns]
    featured = _add_lag_features(data, auxiliary)
    featured = featured.dropna(subset=["lag_12"]).copy()

    dates = sorted(featured["date"].dropna().unique())
    if len(dates) <= test_months:
        raise ValueError(
            f"Existem apenas {len(dates)} meses elegíveis; "
            f"são necessários mais de {test_months}."
        )

    cutoff = pd.Timestamp(dates[-test_months])
    train = featured.loc[featured["date"] < cutoff].copy()
    test = featured.loc[featured["date"] >= cutoff].copy()

    numeric_features = [
        "lag_1", "lag_2", "lag_3", "lag_6", "lag_12",
        "rolling_mean_3", "rolling_mean_6",
        "month_sin", "month_cos", "year",
    ] + [f"{c}_lag_1" for c in auxiliary]

    categorical_features = ["voltage_level"]
    numeric_features = list(dict.fromkeys(
        c for c in numeric_features if c in featured.columns
    ))
    feature_columns = numeric_features + categorical_features

    return train, test, feature_columns


def read_saved_predictions() -> pd.DataFrame:
    if not PREDICTIONS_FILE.exists():
        raise FileNotFoundError(
            f"Previsões guardadas não encontradas: {PREDICTIONS_FILE}"
        )
    return pd.read_csv(
        PREDICTIONS_FILE,
        sep=";",
        encoding="utf-8-sig",
        dtype={"territory_code": "string"},
        parse_dates=["date"],
    )


def main() -> None:
    print("[1/6] A verificar os ficheiros da Experiência 02...", flush=True)
    for path in (MODEL_FILE, DATA_FILE, PREDICTIONS_FILE):
        if not path.exists():
            raise FileNotFoundError(f"Ficheiro necessário não encontrado: {path}")

    print("[2/6] A carregar modelo e dados...", flush=True)
    model = joblib.load(MODEL_FILE)
    data = load_modeling_data()

    print("[3/6] A reconstruir as features e a divisão temporal...", flush=True)
    train, test, feature_columns = rebuild_test_features(data, test_months=12)

    if not hasattr(model, "named_steps") or not {
        "preprocess", "regression"
    }.issubset(model.named_steps):
        raise TypeError(
            "O artefacto carregado não corresponde ao Pipeline esperado "
            "com etapas 'preprocess' e 'regression'."
        )

    saved = read_saved_predictions()
    keys = ["date", *SERIES_KEYS]

    # Recalcular as previsões com o modelo persistido para assegurar que
    # o diagnóstico corresponde exatamente ao artefacto guardado.
    X_test = test[feature_columns]
    recalculated = model.predict(X_test)

    reconstructed = test[keys].copy()
    reconstructed["actual_consumption_kwh"] = test[TARGET].to_numpy()
    reconstructed["regression_prediction_recalculated"] = recalculated

    saved_subset = saved[
        keys + [
            "actual_consumption_kwh",
            "seasonal_naive_prediction",
            "regression_prediction",
        ]
    ].copy()

    comparison = reconstructed.merge(
        saved_subset,
        on=keys,
        how="left",
        validate="one_to_one",
        suffixes=("_recalculated", "_saved"),
    )

    if comparison["regression_prediction"].isna().any():
        raise ValueError(
            "Existem observações reconstruídas sem correspondência no CSV "
            "de previsões guardadas."
        )

    max_difference = float(
        np.max(np.abs(
            comparison["regression_prediction_recalculated"].to_numpy()
            - comparison["regression_prediction"].to_numpy()
        ))
    )
    if max_difference > 1e-5:
        raise ValueError(
            "As previsões reconstruídas não coincidem com o CSV guardado. "
            f"Diferença absoluta máxima: {max_difference:.8f}. "
            "Verifique se o dataset, modelo e previsões pertencem à mesma execução."
        )

    negative_mask = comparison["regression_prediction_recalculated"] < 0
    negative_keys = comparison.loc[negative_mask, keys].copy()

    print(
        f"      Previsões negativas identificadas: {len(negative_keys)}.",
        flush=True,
    )

    if negative_keys.empty:
        print("Não foram encontradas previsões negativas.", flush=True)
        return

    print("[4/6] A recuperar variáveis originais e transformadas...", flush=True)
    negative_test = test.merge(
        negative_keys,
        on=keys,
        how="inner",
        validate="one_to_one",
    ).sort_values(keys).reset_index(drop=True)

    X_negative = negative_test[feature_columns]
    preprocess = model.named_steps["preprocess"]
    regression = model.named_steps["regression"]

    transformed = preprocess.transform(X_negative)
    if hasattr(transformed, "toarray"):
        transformed = transformed.toarray()
    transformed = np.asarray(transformed)

    try:
        transformed_names = preprocess.get_feature_names_out()
    except Exception:
        transformed_names = np.array(
            [f"transformed_feature_{i}" for i in range(transformed.shape[1])]
        )

    coefficients = np.asarray(regression.coef_).reshape(-1)
    if transformed.shape[1] != len(coefficients):
        raise ValueError(
            "Número de features transformadas diferente do número de coeficientes."
        )

    intercept = float(np.asarray(regression.intercept_).reshape(-1)[0])
    contributions = transformed * coefficients.reshape(1, -1)

    detail = negative_test[
        keys + [TARGET, "territory_name", "month", "year",
                "lag_1", "lag_2", "lag_3", "lag_6", "lag_12",
                "rolling_mean_3", "rolling_mean_6",
                "month_sin", "month_cos"]
    ].copy()

    # Adicionar variáveis auxiliares originais e desfasadas utilizadas.
    auxiliary_lag_columns = [
        f"{c}_lag_1" for c in DEFAULT_AUXILIARY_FEATURES
        if f"{c}_lag_1" in negative_test.columns
    ]
    for column in auxiliary_lag_columns:
        detail[column] = negative_test[column].to_numpy()

    # Valores transformados efetivamente recebidos pela regressão.
    for index, name in enumerate(transformed_names):
        safe_name = str(name).replace(" ", "_")
        detail[f"transformed__{safe_name}"] = transformed[:, index]
        detail[f"contribution__{safe_name}"] = contributions[:, index]

    detail["model_intercept"] = intercept
    detail["sum_feature_contributions"] = contributions.sum(axis=1)
    detail["regression_prediction_reconstructed"] = (
        intercept + contributions.sum(axis=1)
    )

    detail = detail.merge(
        saved_subset,
        on=keys,
        how="left",
        validate="one_to_one",
    )

    # Identificar os valores em falta nas features numéricas antes da imputação.
    numeric_missing = X_negative.isna()
    detail["missing_numeric_feature_count"] = numeric_missing.sum(axis=1).to_numpy()
    detail["missing_numeric_features"] = numeric_missing.apply(
        lambda row: ", ".join(row.index[row].tolist()), axis=1
    ).to_numpy()

    print("[5/6] A calcular resumo e verificações...", flush=True)
    detail["prediction_to_actual_ratio"] = np.where(
        detail["actual_consumption_kwh"] != 0,
        detail["regression_prediction"] / detail["actual_consumption_kwh"],
        np.nan,
    )
    detail["absolute_error_regression"] = np.abs(
        detail["regression_prediction"] - detail["actual_consumption_kwh"]
    )
    detail["baseline_error"] = (
        detail["seasonal_naive_prediction"] - detail["actual_consumption_kwh"]
    )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    detail.to_csv(OUTPUT_FILE, sep=";", index=False, encoding="utf-8-sig")

    summary = {
        "negative_predictions": int(len(detail)),
        "distinct_territories": int(detail["territory_code"].nunique()),
        "months": sorted(
            detail["date"].dt.strftime("%Y-%m").dropna().unique().tolist()
        ),
        "voltage_levels": sorted(
            detail["voltage_level"].dropna().astype(str).unique().tolist()
        ),
        "mean_actual_consumption_kwh": float(
            detail["actual_consumption_kwh"].mean()
        ),
        "mean_negative_prediction_kwh": float(
            detail["regression_prediction"].mean()
        ),
        "minimum_prediction_kwh": float(
            detail["regression_prediction"].min()
        ),
        "maximum_prediction_kwh": float(
            detail["regression_prediction"].max()
        ),
        "mean_baseline_prediction_kwh": float(
            detail["seasonal_naive_prediction"].mean()
        ),
        "mean_missing_numeric_features": float(
            detail["missing_numeric_feature_count"].mean()
        ),
        "max_recalculation_difference": max_difference,
        "output_file": str(OUTPUT_FILE),
    }

    with SUMMARY_FILE.open("w", encoding="utf-8") as file:
        json.dump(summary, file, ensure_ascii=False, indent=2)

    print("[6/6] Diagnóstico concluído.", flush=True)
    print(f"Previsões negativas: {len(detail)}")
    print(f"Territórios distintos: {summary['distinct_territories']}")
    print(f"Meses: {', '.join(summary['months'])}")
    print(
        "Consumo real médio: "
        f"{summary['mean_actual_consumption_kwh']:.3f} kWh"
    )
    print(
        "Previsão negativa média: "
        f"{summary['mean_negative_prediction_kwh']:.3f} kWh"
    )
    print(
        "Diferença máxima face às previsões guardadas: "
        f"{max_difference:.10f}"
    )
    print(f"\nFicheiros guardados em:\n{OUTPUT_DIR}")


if __name__ == "__main__":
    main()
