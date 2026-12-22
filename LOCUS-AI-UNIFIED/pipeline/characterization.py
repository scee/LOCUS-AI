from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any
import json
import math
import pandas as pd


SUPPORTED_FORMATS = {".csv"}
DEFAULT_CHUNK_SIZE = 100_000
MAX_DISTINCT_TRACK = 50_000


def _is_missing(value: Any) -> bool:
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def _safe_number(value: Any):
    if _is_missing(value):
        return None
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def profile_csv(
    file_path: str | Path,
    separator: str = ";",
    encoding: str = "utf-8-sig",
    chunksize: int = DEFAULT_CHUNK_SIZE,
    max_distinct_track: int = MAX_DISTINCT_TRACK,
) -> tuple[dict, list[dict]]:
    """
    Faz profiling de um CSV por blocos, sem carregar o ficheiro inteiro.

    A cardinalidade é exata enquanto o conjunto de valores distintos não
    ultrapassar max_distinct_track. Acima desse limite é reportada como
    '>= limite' e marcada como truncada.

    A deteção de duplicados globais não é executada nesta função: exige
    estratégia própria de hashing/armazenamento e pode consumir muita memória.
    """
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(path)
    if path.suffix.lower() != ".csv":
        raise ValueError(f"Formato não suportado nesta fase: {path.suffix}")

    total_rows = 0
    column_order: list[str] | None = None
    stats: dict[str, dict] = {}
    chunk_errors = 0

    reader = pd.read_csv(
        path,
        sep=separator,
        encoding=encoding,
        chunksize=chunksize,
        low_memory=False,
        on_bad_lines="error",
    )

    for chunk_number, chunk in enumerate(reader, start=1):
        total_rows += len(chunk)

        if column_order is None:
            column_order = list(chunk.columns)
            for col in column_order:
                stats[col] = {
                    "null_count": 0,
                    "non_null_count": 0,
                    "distinct_values": set(),
                    "distinct_truncated": False,
                    "numeric_count": 0,
                    "numeric_invalid_count": 0,
                    "numeric_sum": 0.0,
                    "numeric_min": None,
                    "numeric_max": None,
                    "negative_count": 0,
                    "zero_count": 0,
                    "string_min_length": None,
                    "string_max_length": None,
                    "string_length_sum": 0,
                    "string_count": 0,
                    "sample_values": [],
                }

        # Garante que alterações inesperadas no esquema entre blocos são detetadas.
        if list(chunk.columns) != column_order:
            raise ValueError(
                f"Esquema de colunas inconsistente no bloco {chunk_number}."
            )

        for col in column_order:
            s = chunk[col]
            st = stats[col]

            nulls = int(s.isna().sum())
            st["null_count"] += nulls
            st["non_null_count"] += int(len(s) - nulls)

            # Cardinalidade limitada para evitar crescimento ilimitado de memória.
            if not st["distinct_truncated"]:
                for value in s.dropna().unique():
                    value = str(value)
                    if len(st["distinct_values"]) < max_distinct_track:
                        st["distinct_values"].add(value)
                    else:
                        st["distinct_truncated"] = True
                        st["distinct_values"].clear()
                        break

            # Amostra de valores para inspeção manual.
            if len(st["sample_values"]) < 5:
                for value in s.dropna().astype(str).tolist():
                    if len(st["sample_values"]) < 5:
                        st["sample_values"].append(value[:120])

            # Estatísticas numéricas: conversão apenas para profiling,
            # sem alterar o DataFrame nem os dados de origem.
            numeric = pd.to_numeric(s, errors="coerce")
            valid_numeric = numeric.dropna()
            st["numeric_count"] += int(valid_numeric.size)
            st["numeric_invalid_count"] += int(s.notna().sum() - valid_numeric.size)

            if not valid_numeric.empty:
                vals = valid_numeric.astype("float64")
                st["numeric_sum"] += float(vals.sum())
                chunk_min = float(vals.min())
                chunk_max = float(vals.max())
                st["numeric_min"] = chunk_min if st["numeric_min"] is None else min(st["numeric_min"], chunk_min)
                st["numeric_max"] = chunk_max if st["numeric_max"] is None else max(st["numeric_max"], chunk_max)
                st["negative_count"] += int((vals < 0).sum())
                st["zero_count"] += int((vals == 0).sum())

            # Comprimento dos valores textuais.
            text = s.dropna().astype(str)
            if not text.empty:
                lengths = text.str.len()
                mn, mx = int(lengths.min()), int(lengths.max())
                st["string_min_length"] = mn if st["string_min_length"] is None else min(st["string_min_length"], mn)
                st["string_max_length"] = mx if st["string_max_length"] is None else max(st["string_max_length"], mx)
                st["string_length_sum"] += int(lengths.sum())
                st["string_count"] += int(lengths.size)

    if column_order is None:
        column_order = []

    file_summary = {
        "dataset": path.name,
        "path": str(path),
        "rows": total_rows,
        "columns": len(column_order),
        "size_mb": round(path.stat().st_size / (1024 ** 2), 3),
        "chunksize": chunksize,
        "chunks_processed": math.ceil(total_rows / chunksize) if total_rows else 0,
        "profiling_status": "success",
    }

    column_rows = []
    for col in column_order:
        st = stats[col]
        null_pct = (st["null_count"] / total_rows * 100) if total_rows else 0.0
        numeric_count = st["numeric_count"]
        mean = st["numeric_sum"] / numeric_count if numeric_count else None
        distinct_count = (
            f">={max_distinct_track}" if st["distinct_truncated"]
            else len(st["distinct_values"])
        )
        avg_len = (
            st["string_length_sum"] / st["string_count"]
            if st["string_count"] else None
        )

        # Tipo inferido a partir do comportamento observado na leitura.
        if numeric_count == st["non_null_count"] and st["non_null_count"] > 0:
            inferred_type = "numeric"
        elif numeric_count == 0 and st["non_null_count"] > 0:
            inferred_type = "text_or_date"
        elif numeric_count > 0 and numeric_count < st["non_null_count"]:
            inferred_type = "mixed"
        else:
            inferred_type = "empty"

        column_rows.append({
            "dataset": path.name,
            "column": col,
            "inferred_type": inferred_type,
            "non_null_count": st["non_null_count"],
            "null_count": st["null_count"],
            "null_percentage": round(null_pct, 4),
            "distinct_count": distinct_count,
            "distinct_truncated": st["distinct_truncated"],
            "numeric_count": numeric_count,
            "numeric_invalid_count": st["numeric_invalid_count"],
            "numeric_min": st["numeric_min"],
            "numeric_max": st["numeric_max"],
            "numeric_mean": mean,
            "negative_count": st["negative_count"],
            "zero_count": st["zero_count"],
            "average_text_length": avg_len,
            "min_text_length": st["string_min_length"],
            "max_text_length": st["string_max_length"],
            "sample_values": " | ".join(st["sample_values"]),
        })

    return file_summary, column_rows


def build_quality_alerts(file_summary: dict, column_rows: list[dict]) -> list[dict]:
    """Gera alertas de investigação; não classifica automaticamente valores como erros."""
    alerts = []
    for col in column_rows:
        prefix = f"{file_summary['dataset']} :: {col['column']}"
        if col["null_count"] > 0:
            alerts.append({
                "dataset": file_summary["dataset"],
                "column": col["column"],
                "severity": "info",
                "alert": "Valores em falta",
                "detail": f"{col['null_count']} valores em falta ({col['null_percentage']}%).",
            })
        if col["negative_count"] > 0:
            alerts.append({
                "dataset": file_summary["dataset"],
                "column": col["column"],
                "severity": "review",
                "alert": "Valores negativos",
                "detail": f"{col['negative_count']} valores negativos; validar semântica da variável.",
            })
        if col["distinct_count"] == 1 and col["non_null_count"] > 0:
            alerts.append({
                "dataset": file_summary["dataset"],
                "column": col["column"],
                "severity": "review",
                "alert": "Variável constante",
                "detail": "A coluna tem apenas um valor distinto nos registos não nulos.",
            })
        if col["inferred_type"] == "mixed":
            alerts.append({
                "dataset": file_summary["dataset"],
                "column": col["column"],
                "severity": "review",
                "alert": "Possível mistura de tipos",
                "detail": "Alguns valores são convertíveis em número e outros não.",
            })
        if col["distinct_truncated"]:
            alerts.append({
                "dataset": file_summary["dataset"],
                "column": col["column"],
                "severity": "info",
                "alert": "Cardinalidade limitada",
                "detail": "Foram encontrados pelo menos 50 000 valores distintos; contagem truncada para limitar memória.",
            })
    return alerts


def save_profile_reports(
    file_summaries: list[dict],
    column_profiles: list[dict],
    alerts: list[dict],
    output_dir: str | Path,
) -> None:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)

    pd.DataFrame(file_summaries).to_csv(
        output / "profiling_datasets.csv", sep=";", index=False, encoding="utf-8-sig"
    )
    pd.DataFrame(column_profiles).to_csv(
        output / "profiling_colunas.csv", sep=";", index=False, encoding="utf-8-sig"
    )
    pd.DataFrame(alerts).to_csv(
        output / "profiling_alertas.csv", sep=";", index=False, encoding="utf-8-sig"
    )

    payload = {
        "datasets": file_summaries,
        "columns": column_profiles,
        "alerts": alerts,
    }
    with open(output / "profiling_completo.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2, default=str)
