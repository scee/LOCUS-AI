from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import pandas as pd

from application.data_service import get_integrated_dataset


PROJECT_ROOT = Path(__file__).resolve().parents[1]
REFERENCE_DIR = PROJECT_ROOT / "data" / "reference" / "caop" / "referencias"

PARISH_REFERENCE_PATH = REFERENCE_DIR / "caop_freguesias_2025.csv"
ADMIN_REFERENCE_PATH = REFERENCE_DIR / "referencia_administrativa_CAOP2025.csv"


INDICATORS = {
    "consumption": {
        "column": "target_consumption_kwh",
        "label": "Consumo energético",
        "unit": "kWh",
    },
    "upac_installations": {
        "column": "upac_installations",
        "label": "Instalações UPAC",
        "unit": "instalações",
    },
    "upac_capacity": {
        "column": "upac_capacity_kw",
        "label": "Capacidade UPAC",
        "unit": "kW",
    },
    "active_cpes": {
        "column": "active_cpes",
        "label": "CPEs activos",
        "unit": "CPEs",
    },
    "contracts_by_power_band": {
        "column": "contracts_by_power_band",
        "label": "Contratos por escalão de potência",
        "unit": "contratos",
    },
    "contracted_power": {
        "column": "contracted_power",
        "label": "Potência contratada",
        "unit": "kW",
    },
    "power_contracts": {
        "column": "power_contracts",
        "label": "Contratos de potência",
        "unit": "contratos",
    },
}


def _get_indicator_definition(indicator: str) -> dict:
    if indicator not in INDICATORS:
        raise ValueError(
            f"Indicador desconhecido: {indicator}. "
            f"Disponíveis: {list(INDICATORS)}"
        )
    return INDICATORS[indicator]


@lru_cache(maxsize=1)
def _load_territorial_references() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Loads official CAOP 2025 parish and administrative references."""

    if not PARISH_REFERENCE_PATH.exists():
        raise FileNotFoundError(PARISH_REFERENCE_PATH)

    if not ADMIN_REFERENCE_PATH.exists():
        raise FileNotFoundError(ADMIN_REFERENCE_PATH)

    parishes = pd.read_csv(
        PARISH_REFERENCE_PATH,
        dtype="string",
        encoding="utf-8-sig",
    ).fillna("")

    administration = pd.read_csv(
        ADMIN_REFERENCE_PATH,
        dtype="string",
        encoding="utf-8-sig",
    ).fillna("")

    required_parish = {"code", "official_name", "municipality"}
    required_admin = {"level", "code", "name"}

    if not required_parish.issubset(parishes.columns):
        raise ValueError("Estrutura inesperada na referência CAOP de freguesias.")

    if not required_admin.issubset(administration.columns):
        raise ValueError("Estrutura inesperada na referência administrativa CAOP.")

    parishes["code"] = parishes["code"].str.strip()
    administration["code"] = administration["code"].str.strip()
    administration["level"] = administration["level"].str.strip().str.lower()

    parishes["municipality_code"] = parishes["code"].str[:4]
    parishes["district_code"] = parishes["code"].str[:2]

    return parishes, administration


def _prepare_data(
    territory_code: str | None = None,
    voltage_level: str | None = None,
    start_date=None,
    end_date=None,
) -> pd.DataFrame:

    df = get_integrated_dataset()

    if territory_code is not None:
        code = str(territory_code).strip()
        df = df.loc[df["territory_code"] == code]

    if voltage_level is not None:
        df = df.loc[df["voltage_level"] == voltage_level]

    if start_date is not None:
        df = df.loc[df["date"] >= pd.Timestamp(start_date)]

    if end_date is not None:
        df = df.loc[df["date"] <= pd.Timestamp(end_date)]

    return df.copy()


def _numeric_series(df: pd.DataFrame, indicator: str) -> pd.Series:
    column = _get_indicator_definition(indicator)["column"]

    if column not in df.columns:
        raise ValueError(f"Coluna não encontrada: {column}")

    values = pd.to_numeric(df[column], errors="coerce")

    if values.notna().sum() == 0:
        raise ValueError(
            f"O indicador '{indicator}' não contém valores numéricos válidos."
        )

    return values


def get_available_indicators() -> pd.DataFrame:
    df = get_integrated_dataset()
    records = []

    for key, definition in INDICATORS.items():
        column = definition["column"]

        if column not in df.columns:
            continue

        values = pd.to_numeric(df[column], errors="coerce")

        records.append({
            "key": key,
            "label": definition["label"],
            "column": column,
            "unit": definition["unit"],
            "aggregation": "sum",
            "available_values": int(values.notna().sum()),
            "missing_values": int(values.isna().sum()),
            "coverage_percent": round(values.notna().mean() * 100, 2),
        })

    return pd.DataFrame(records)


def get_indicator_summary(
    indicator: str,
    territory_code: str | None = None,
    voltage_level: str | None = None,
    start_date=None,
    end_date=None,
) -> dict:

    definition = _get_indicator_definition(indicator)

    df = _prepare_data(
        territory_code,
        voltage_level,
        start_date,
        end_date,
    )

    values = _numeric_series(df, indicator)
    valid = values.dropna()

    return {
        "indicator": indicator,
        "label": definition["label"],
        "unit": definition["unit"],
        "records": int(len(df)),
        "valid_records": int(valid.size),
        "missing_records": int(values.isna().sum()),
        "coverage_percent": round(
            valid.size / len(df) * 100, 2
        ) if len(df) else 0.0,
        "total": float(valid.sum()) if not valid.empty else None,
        "mean": float(valid.mean()) if not valid.empty else None,
        "median": float(valid.median()) if not valid.empty else None,
        "minimum": float(valid.min()) if not valid.empty else None,
        "maximum": float(valid.max()) if not valid.empty else None,
    }


def get_indicator_timeseries(
    indicator: str,
    territory_code: str | None = None,
    voltage_level: str | None = None,
    start_date=None,
    end_date=None,
    frequency: str = "month",
) -> pd.DataFrame:

    definition = _get_indicator_definition(indicator)

    if frequency not in {"month", "year"}:
        raise ValueError("frequency deve ser 'month' ou 'year'.")

    df = _prepare_data(
        territory_code,
        voltage_level,
        start_date,
        end_date,
    )

    df["_indicator_value"] = _numeric_series(df, indicator)

    if frequency == "month":
        df["_period"] = df["date"].dt.to_period("M").dt.to_timestamp()
    else:
        df["_period"] = df["date"].dt.to_period("Y").dt.to_timestamp()

    result = (
        df.groupby("_period")["_indicator_value"]
        .sum(min_count=1)
        .reset_index()
        .rename(columns={
            "_period": "date",
            "_indicator_value": "value",
        })
        .sort_values("date")
        .reset_index(drop=True)
    )

    result["indicator"] = indicator
    result["unit"] = definition["unit"]

    return result


def compare_territories(
    indicator: str,
    territory_codes: list[str],
    voltage_level: str | None = None,
    start_date=None,
    end_date=None,
) -> pd.DataFrame:

    _get_indicator_definition(indicator)

    if not territory_codes:
        raise ValueError("É necessário indicar pelo menos um território.")

    df = _prepare_data(
        voltage_level=voltage_level,
        start_date=start_date,
        end_date=end_date,
    )

    df["_indicator_value"] = _numeric_series(df, indicator)

    selected = [str(code).strip() for code in territory_codes]
    df = df.loc[df["territory_code"].isin(selected)]

    return (
        df.groupby(
            ["territory_code", "territory_name"],
            dropna=False,
        )["_indicator_value"]
        .agg(
            total=lambda x: x.sum(min_count=1),
            mean="mean",
            valid_records="count",
            total_records="size",
        )
        .reset_index()
        .sort_values("total", ascending=False, na_position="last")
        .reset_index(drop=True)
    )


def get_indicator_by_territory(
    indicator: str,
    level: str = "parish",
    voltage_level: str | None = None,
    start_date=None,
    end_date=None,
) -> pd.DataFrame:
    """Aggregates an indicator using official CAOP 2025 territorial names."""

    if level not in {"parish", "municipality", "district"}:
        raise ValueError(
            "level deve ser 'parish', 'municipality' ou 'district'."
        )

    definition = _get_indicator_definition(indicator)

    df = _prepare_data(
        voltage_level=voltage_level,
        start_date=start_date,
        end_date=end_date,
    )

    df["_indicator_value"] = _numeric_series(df, indicator)

    # Exclude aggregate codes and placeholders.
    df = df.loc[
        df["territory_code"].str.fullmatch(r"[A-Z0-9]{6}", na=False)
    ].copy()

    # Replace dataset names with official CAOP reference names.
    df = df.drop(columns=["territory_name"], errors="ignore")

    parishes, administration = _load_territorial_references()

    if level == "parish":
        reference = parishes[["code", "official_name"]].rename(
            columns={
                "code": "territory_code",
                "official_name": "territory_name",
            }
        )
        df = df.merge(reference, on="territory_code", how="left")
        group_column = "territory_code"

    elif level == "municipality":
        df["territory_code"] = df["territory_code"].str[:4]

        reference = (
            parishes[["municipality_code", "municipality"]]
            .drop_duplicates()
            .rename(columns={
                "municipality_code": "territory_code",
                "municipality": "territory_name",
            })
        )

        df = df.merge(reference, on="territory_code", how="left")
        group_column = "territory_code"

    else:
        df["territory_code"] = df["territory_code"].str[:2]

        reference = (
            administration.loc[
                administration["level"] == "district",
                ["code", "name"],
            ]
            .drop_duplicates("code")
            .rename(columns={
                "code": "territory_code",
                "name": "territory_name",
            })
        )

        df = df.merge(reference, on="territory_code", how="left")
        group_column = "territory_code"

    result = (
        df.groupby(group_column, as_index=False)
        .agg(
            value=("_indicator_value", lambda x: x.sum(min_count=1)),
            valid_records=("_indicator_value", "count"),
            total_records=("_indicator_value", "size"),
            territory_name=("territory_name", "first"),
        )
        .sort_values("value", ascending=False, na_position="last")
        .reset_index(drop=True)
    )

    result["coverage_percent"] = (
        result["valid_records"] / result["total_records"] * 100
    ).round(2)

    result["indicator"] = indicator
    result["unit"] = definition["unit"]

    return result
