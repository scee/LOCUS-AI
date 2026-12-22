from functools import lru_cache
from pathlib import Path

import pandas as pd

from pipeline.acquisition import load_dataset


PROJECT_ROOT = Path(__file__).resolve().parents[1]

INTEGRATED_DATASET_PATH = (
    PROJECT_ROOT / "data" / "processed" / "consumo_integrado.csv"
)

MODELLING_DATASET_PATH = (
    PROJECT_ROOT / "data" / "processed" / "consumo_integrado_modelacao.csv"
)

REQUIRED_COLUMNS = {
    "date",
    "territory_code",
    "territory_name",
    "voltage_level",
    "target_consumption_kwh",
}


def _validate_dataset(df: pd.DataFrame, path: Path) -> pd.DataFrame:
    if df.empty:
        raise ValueError(f"O dataset está vazio: {path}")

    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Colunas obrigatórias em falta: {sorted(missing)}")

    df = df.copy()

    df["territory_code"] = df["territory_code"].astype("string").str.strip()
    df["territory_name"] = df["territory_name"].astype("string").str.strip()
    df["voltage_level"] = df["voltage_level"].astype("string").str.strip()

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    if df["date"].isna().any():
        raise ValueError("Foram encontradas datas inválidas.")

    df["target_consumption_kwh"] = pd.to_numeric(
        df["target_consumption_kwh"],
        errors="coerce"
    )
    if df["target_consumption_kwh"].isna().any():
        raise ValueError("Foram encontrados valores de consumo inválidos.")

    return df


@lru_cache(maxsize=4)
def _load_cached_dataset(path_string: str, modified_time: int) -> pd.DataFrame:
    path = Path(path_string)

    df = load_dataset(
        path,
        separator=";",
        encoding="utf-8-sig"
    )

    return _validate_dataset(df, path)


def _load_dataset(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Dataset não encontrado: {path}")

    df = _load_cached_dataset(
        str(path.resolve()),
        path.stat().st_mtime_ns
    )

    return df.copy()


def get_integrated_dataset() -> pd.DataFrame:
    """Devolve o dataset integrado completo."""
    return _load_dataset(INTEGRATED_DATASET_PATH)


def get_modelling_dataset() -> pd.DataFrame:
    """Devolve o dataset reservado à modelação."""
    return _load_dataset(MODELLING_DATASET_PATH)


def clear_dataset_cache() -> None:
    _load_cached_dataset.cache_clear()


def get_dataset_info(dataset: str = "integrated") -> dict:
    paths = {
        "integrated": INTEGRATED_DATASET_PATH,
        "modelling": MODELLING_DATASET_PATH,
    }

    if dataset not in paths:
        raise ValueError("Dataset inválido. Usa 'integrated' ou 'modelling'.")

    path = paths[dataset]

    if not path.exists():
        raise FileNotFoundError(f"Dataset não encontrado: {path}")

    return {
        "name": path.name,
        "path": str(path),
        "size_mb": round(path.stat().st_size / (1024 ** 2), 2),
        "exists": True,
    }


def get_dataset_summary(dataset: str = "integrated") -> dict:
    if dataset == "integrated":
        df = get_integrated_dataset()
    elif dataset == "modelling":
        df = get_modelling_dataset()
    else:
        raise ValueError("Dataset inválido. Usa 'integrated' ou 'modelling'.")

    return {
        "dataset": dataset,
        "rows": len(df),
        "columns": len(df.columns),
        "column_names": df.columns.tolist(),
        "date_range": {
            "start": df["date"].min(),
            "end": df["date"].max(),
        },
        "territories": int(df["territory_code"].nunique()),
        "territorial_names": int(df["territory_name"].nunique()),
        "voltage_levels": sorted(df["voltage_level"].dropna().unique().tolist()),
        "missing_values": df.isna().sum().astype(int).to_dict(),
        "negative_consumption": int((df["target_consumption_kwh"] < 0).sum()),
        "zero_consumption": int((df["target_consumption_kwh"] == 0).sum()),
        "duplicate_keys": int(
            df.duplicated(
                ["date", "territory_code", "voltage_level"]
            ).sum()
        ),
    }


def get_available_territories(dataset: str = "integrated") -> pd.DataFrame:
    if dataset == "integrated":
        df = get_integrated_dataset()
    elif dataset == "modelling":
        df = get_modelling_dataset()
    else:
        raise ValueError("Dataset inválido. Usa 'integrated' ou 'modelling'.")

    return (
        df[["territory_code", "territory_name"]]
        .drop_duplicates()
        .sort_values(
            ["territory_code", "territory_name"],
            na_position="last"
        )
        .reset_index(drop=True)
    )


def get_available_dates(dataset: str = "integrated") -> list:
    if dataset == "integrated":
        df = get_integrated_dataset()
    elif dataset == "modelling":
        df = get_modelling_dataset()
    else:
        raise ValueError("Dataset inválido. Usa 'integrated' ou 'modelling'.")

    return sorted(df["date"].dropna().unique().tolist())
