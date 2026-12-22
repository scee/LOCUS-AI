
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]

EXPERIMENT_DIR = (
    ROOT
    / "reports"
    / "machine_learning"
    / "experiencia_02_corrigida"
)

PREDICTIONS_FILE = EXPERIMENT_DIR / "previsoes_consumo_teste.csv"

MODELING_DATA_FILE = (
    ROOT
    / "data"
    / "processed"
    / "consumo_integrado_modelacao.csv"
)


def calculate_metrics(group: pd.DataFrame, prediction_column: str) -> pd.Series:
    actual = group["actual_consumption_kwh"].to_numpy(dtype=float)
    predicted = group[prediction_column].to_numpy(dtype=float)

    errors = predicted - actual
    absolute_errors = np.abs(errors)

    total_actual = np.abs(actual).sum()

    return pd.Series({
        "observations": len(group),
        "MAE": absolute_errors.mean(),
        "RMSE": np.sqrt(np.mean(errors ** 2)),
        "WAPE_pct": (
            absolute_errors.sum() / total_actual * 100
            if total_actual != 0 else np.nan
        ),
        "Bias": errors.mean(),
    })


def main():
    print("[1/4] A carregar previsões...")

    predictions = pd.read_csv(
        PREDICTIONS_FILE,
        sep=None,
        engine="python",
        encoding="utf-8-sig",
    )

    modeling_data = pd.read_csv(
        MODELING_DATA_FILE,
        sep=None,
        engine="python",
        encoding="utf-8-sig",
        dtype={"territory_code": "string"},
    )

    predictions["territory_code"] = (
        predictions["territory_code"].astype("string")
    )

    print("[2/4] A recuperar nomes dos territórios...")

    territory_names = (
        modeling_data[["territory_code", "territory_name"]]
        .drop_duplicates()
    )

    if territory_names["territory_code"].duplicated().any():
        raise ValueError(
            "Existem códigos territoriais associados a vários nomes."
        )

    predictions = predictions.merge(
        territory_names,
        on="territory_code",
        how="left",
        validate="many_to_one",
    )

    if predictions["territory_name"].isna().any():
        raise ValueError(
            "Existem previsões sem correspondência de nome territorial."
        )

    print("[3/4] A calcular métricas por território e nível de tensão...")

    group_keys = ["territory_code", "territory_name", "voltage_level"]

    results = []

    for model_name, prediction_column in [
        ("baseline", "seasonal_naive_prediction"),
        ("regression", "regression_prediction"),
    ]:
        metrics = (
            predictions
            .groupby(group_keys, observed=True)
            .apply(
                lambda group: calculate_metrics(
                    group, prediction_column
                ),
                include_groups=False,
            )
            .reset_index()
        )

        metrics["model"] = model_name
        results.append(metrics)

    by_territory = pd.concat(results, ignore_index=True)

    print("[4/4] A calcular métricas por nível de tensão...")

    voltage_results = []

    for model_name, prediction_column in [
        ("baseline", "seasonal_naive_prediction"),
        ("regression", "regression_prediction"),
    ]:
        metrics = (
            predictions
            .groupby("voltage_level", observed=True)
            .apply(
                lambda group: calculate_metrics(
                    group, prediction_column
                ),
                include_groups=False,
            )
            .reset_index()
        )

        metrics["model"] = model_name
        voltage_results.append(metrics)

    by_voltage = pd.concat(voltage_results, ignore_index=True)

    by_territory.to_csv(
        EXPERIMENT_DIR / "avaliacao_erros_por_territorio.csv",
        sep=";",
        index=False,
        encoding="utf-8-sig",
    )

    by_voltage.to_csv(
        EXPERIMENT_DIR / "avaliacao_erros_por_nivel_tensao.csv",
        sep=";",
        index=False,
        encoding="utf-8-sig",
    )

    print("\nAVALIAÇÃO CONCLUÍDA")
    print(f"Previsões analisadas: {len(predictions):,}")
    print(f"Combinações território/tensão: {len(group_keys)}")

    print("\nResultados por nível de tensão:")
    print(by_voltage.to_string(index=False))

    print("\nFicheiros guardados em:")
    print(EXPERIMENT_DIR)


if __name__ == "__main__":
    main()
