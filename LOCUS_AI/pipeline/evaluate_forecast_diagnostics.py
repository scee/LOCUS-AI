"""Diagnóstico detalhado dos erros da experiência 02 do LOCUS AI.

Executar a partir da raiz do projeto:
    python -m pipeline.evaluate_forecast_diagnostics

Colocar este ficheiro em pipeline/evaluate_forecast_diagnostics.py.
"""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EXPERIMENT_DIR = ROOT / "reports" / "machine_learning" / "experiencia_02_corrigida"
PREDICTIONS_FILE = EXPERIMENT_DIR / "previsoes_consumo_teste.csv"
TERRITORIAL_METRICS_FILE = EXPERIMENT_DIR / "avaliacao_erros_por_territorio.csv"
OUTPUT_DIR = EXPERIMENT_DIR / "diagnostico_erros"

PREDICTION_COLUMNS = {
    "baseline": "seasonal_naive_prediction",
    "regression": "regression_prediction",
}


def read_csv(path: Path, **kwargs) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Ficheiro não encontrado: {path}")
    return pd.read_csv(path, sep=None, engine="python", encoding="utf-8-sig", **kwargs)


def main() -> None:
    print("[1/6] A carregar previsões e métricas territoriais...")
    predictions = read_csv(PREDICTIONS_FILE)
    territorial = read_csv(TERRITORIAL_METRICS_FILE)

    # Normalizar nomes de colunas (incluindo eventual BOM UTF-8).
    predictions.columns = predictions.columns.astype(str).str.replace("\ufeff", "", regex=False).str.strip()
    territorial.columns = territorial.columns.astype(str).str.replace("\ufeff", "", regex=False).str.strip()

    required_predictions = {
        "date", "territory_code", "voltage_level", "actual_consumption_kwh",
        *PREDICTION_COLUMNS.values(),
    }
    required_metrics = {
        "territory_code", "territory_name", "voltage_level", "WAPE_pct", "model"
    }
    missing = required_predictions - set(predictions.columns)
    if missing:
        raise ValueError(f"Colunas em falta nas previsões: {sorted(missing)}")
    missing = required_metrics - set(territorial.columns)
    if missing:
        raise ValueError(f"Colunas em falta nas métricas territoriais: {sorted(missing)}")

    for df in (predictions, territorial):
        df["territory_code"] = df["territory_code"].astype("string").str.strip()
        df["voltage_level"] = df["voltage_level"].astype("string").str.strip()
    predictions["date"] = pd.to_datetime(predictions["date"], errors="raise")
    for col in ["actual_consumption_kwh", *PREDICTION_COLUMNS.values()]:
        predictions[col] = pd.to_numeric(predictions[col], errors="coerce")

    if predictions[list(required_predictions - {"date", "territory_code", "voltage_level"})].isna().any().any():
        raise ValueError("Existem valores não numéricos ou omissos nas colunas de consumo/previsão.")

    print("[2/6] A identificar os 20 piores WAPE e as 20 maiores melhorias...")
    wide = territorial.pivot_table(
        index=["territory_code", "territory_name", "voltage_level"],
        columns="model", values="WAPE_pct", aggfunc="first"
    ).reset_index()
    wide.columns.name = None
    if not {"baseline", "regression"}.issubset(wide.columns):
        raise ValueError("O ficheiro territorial tem de conter baseline e regression para cada série.")
    if wide[["baseline", "regression"]].isna().any().any():
        raise ValueError("Há combinações território/tensão sem métricas para um dos modelos.")

    wide["improvement_wape_pp"] = wide["baseline"] - wide["regression"]
    # Positivo = regressão reduz WAPE; negativo = regressão piora WAPE.
    worst_regression = wide.nlargest(20, "regression").copy()
    worst_regression["selection_reason"] = "20_maior_WAPE_regressao"
    positive_improvements = wide[wide["improvement_wape_pp"] > 0]
    best_improvement = positive_improvements.nlargest(20, "improvement_wape_pp").copy()
    best_improvement["selection_reason"] = "20_maior_melhoria_regressao"

    selected = pd.concat([worst_regression, best_improvement], ignore_index=True)
    selected = selected.drop_duplicates(["territory_code", "voltage_level"], keep="first")
    selected_keys = selected[["territory_code", "voltage_level"]].drop_duplicates()

    print("[3/6] A extrair evolução mensal dos territórios selecionados...")
    monthly = predictions.merge(
        selected_keys, on=["territory_code", "voltage_level"], how="inner", validate="many_to_one"
    )
    name_map = territorial[["territory_code", "territory_name"]].drop_duplicates()
    if name_map.groupby("territory_code")["territory_name"].nunique().gt(1).any():
        # A designação pode variar entre grupos; usar a chave completa abaixo.
        monthly = monthly.merge(
            territorial[["territory_code", "voltage_level", "territory_name"]].drop_duplicates(),
            on=["territory_code", "voltage_level"], how="left", validate="many_to_one"
        )
    else:
        monthly = monthly.merge(name_map, on="territory_code", how="left", validate="many_to_one")

    monthly["baseline_error"] = monthly["seasonal_naive_prediction"] - monthly["actual_consumption_kwh"]
    monthly["regression_error"] = monthly["regression_prediction"] - monthly["actual_consumption_kwh"]
    monthly["actual_abs"] = monthly["actual_consumption_kwh"].abs()
    monthly["regression_to_actual_ratio"] = np.where(
        monthly["actual_abs"] > 0,
        monthly["regression_prediction"].abs() / monthly["actual_abs"],
        np.nan,
    )
    monthly = monthly.sort_values(["territory_code", "voltage_level", "date"])

    print("[4/6] A identificar previsões negativas e sobrestimações extremas...")
    anomaly_frames = []
    for model_name, pred_col in PREDICTION_COLUMNS.items():
        part = monthly[[
            "date", "territory_code", "territory_name", "voltage_level",
            "actual_consumption_kwh", pred_col,
        ]].copy()
        part = part.rename(columns={pred_col: "prediction"})
        part["model"] = model_name
        part["error"] = part["prediction"] - part["actual_consumption_kwh"]
        part["absolute_error"] = part["error"].abs()
        part["negative_prediction"] = part["prediction"] < 0
        actual_abs = part["actual_consumption_kwh"].abs()
        part["prediction_over_2x_actual"] = (
            (actual_abs > 0) & (part["prediction"].abs() >= 2 * actual_abs)
        )
        anomaly_frames.append(part)
    anomalies = pd.concat(anomaly_frames, ignore_index=True)

    # Limite estatístico descritivo: percentil 99 do erro absoluto de cada modelo.
    thresholds = anomalies.groupby("model")["absolute_error"].quantile(0.99).to_dict()
    anomalies["absolute_error_q99_exceeded"] = anomalies.apply(
        lambda row: row["absolute_error"] > thresholds[row["model"]], axis=1
    )
    anomalies["anomaly_reason"] = anomalies.apply(
        lambda row: ";".join([
            reason for condition, reason in [
                (row["negative_prediction"], "previsao_negativa"),
                (row["prediction_over_2x_actual"], "previsao_abs_2x_real"),
                (row["absolute_error_q99_exceeded"], "erro_absoluto_acima_q99"),
            ] if condition
        ]), axis=1
    )
    anomalies = anomalies[anomalies["anomaly_reason"] != ""].copy()

    print("[5/6] A calcular resumo da magnitude do consumo e das anomalias...")
    magnitude = monthly.groupby(
        ["territory_code", "territory_name", "voltage_level"], dropna=False
    ).agg(
        months=("date", "nunique"),
        actual_total_kwh=("actual_consumption_kwh", "sum"),
        actual_mean_kwh=("actual_consumption_kwh", "mean"),
        actual_median_kwh=("actual_consumption_kwh", "median"),
        actual_min_kwh=("actual_consumption_kwh", "min"),
        actual_max_kwh=("actual_consumption_kwh", "max"),
    ).reset_index()
    selected = selected.merge(
        magnitude, on=["territory_code", "territory_name", "voltage_level"],
        how="left", validate="one_to_one"
    )
    anomaly_summary = anomalies.groupby("model").agg(
        anomaly_rows=("anomaly_reason", "size"),
        negative_predictions=("negative_prediction", "sum"),
        predictions_over_2x_actual=("prediction_over_2x_actual", "sum"),
        errors_above_q99=("absolute_error_q99_exceeded", "sum"),
    ).reset_index()

    print("[6/6] A guardar os resultados...")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    selected.sort_values(["selection_reason", "regression"], ascending=[True, False]).to_csv(
        OUTPUT_DIR / "territorios_selecionados_top20.csv", sep=";", index=False, encoding="utf-8-sig"
    )
    monthly.to_csv(
        OUTPUT_DIR / "evolucao_mensal_territorios_selecionados.csv", sep=";", index=False, encoding="utf-8-sig"
    )
    anomalies.sort_values(["model", "absolute_error"], ascending=[True, False]).to_csv(
        OUTPUT_DIR / "anomalias_previsoes.csv", sep=";", index=False, encoding="utf-8-sig"
    )
    anomaly_summary.to_csv(
        OUTPUT_DIR / "resumo_anomalias.csv", sep=";", index=False, encoding="utf-8-sig"
    )

    print("\nDIAGNÓSTICO CONCLUÍDO")
    print(f"Combinações selecionadas: {len(selected)}")
    print(f"Séries mensais selecionadas: {monthly[[ 'territory_code', 'voltage_level' ]].drop_duplicates().shape[0]}")
    print(f"Observações mensais extraídas: {len(monthly)}")
    print(f"Registos sinalizados como anomalia: {len(anomalies)}")
    print("\nResumo das anomalias:")
    print(anomaly_summary.to_string(index=False))
    print(f"\nPercentis 99 do erro absoluto por modelo: {thresholds}")
    print(f"\nFicheiros guardados em: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
