from pathlib import Path

import pandas as pd

from application.data_service import get_integrated_dataset
from pipeline.normalization import (
    normalize_admin_code,
    normalize_territorial_name,
    validate_admin_code_format,
    compare_territorial_code_name,
)
from pipeline.territorial_validation import load_caop_references


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CAOP_REFERENCE_DIR = (
    PROJECT_ROOT / "data" / "reference" / "caop" / "referencias"
)


def _load_references() -> dict:
    return load_caop_references(CAOP_REFERENCE_DIR)


def _get_parish_records() -> pd.DataFrame:
    df = get_integrated_dataset()

    mask = df["territory_code"].str.fullmatch(
        r"[A-Z0-9]{6}", na=False
    )

    return df.loc[mask].copy()


def get_territorial_catalog(level: str = "parish") -> pd.DataFrame:
    if level not in {"district", "municipality", "parish"}:
        raise ValueError("Nível territorial inválido.")

    df = _get_parish_records()

    territories = (
        df[["territory_code", "territory_name"]]
        .drop_duplicates()
        .copy()
    )

    if level == "municipality":
        territories["territory_code"] = territories["territory_code"].str[:4]

    elif level == "district":
        territories["territory_code"] = territories["territory_code"].str[:2]

    result = (
        territories.groupby("territory_code", as_index=False)
        .agg(
            territory_name=(
                "territory_name",
                lambda values: (
                    values.dropna().mode().iloc[0]
                    if not values.dropna().mode().empty
                    else None
                ),
            )
        )
        .sort_values("territory_code")
        .reset_index(drop=True)
    )

    result["territory_code"] = result["territory_code"].astype("string")

    return result


def search_territories(
    query: str,
    level: str = "parish",
) -> pd.DataFrame:
    catalog = get_territorial_catalog(level)

    if not query or not query.strip():
        return catalog.iloc[0:0].copy()

    query_text = query.strip().casefold()
    normalized_query = normalize_territorial_name(query_text)

    code_match = catalog["territory_code"].str.casefold().str.contains(
        query_text, na=False, regex=False
    )

    normalized_names = catalog["territory_name"].map(
        normalize_territorial_name
    )

    name_match = normalized_names.str.contains(
        normalized_query or query_text,
        na=False,
        regex=False,
    )

    return catalog.loc[code_match | name_match].reset_index(drop=True)


def get_territory_data(
    territory_code: str,
    level: str = "parish",
    voltage_level: str | None = None,
    start_date=None,
    end_date=None,
) -> pd.DataFrame:

    if level not in {"parish", "municipality", "district"}:
        raise ValueError("Nível territorial inválido.")

    code = normalize_admin_code(territory_code)

    if code is None:
        raise ValueError("Código territorial inválido ou vazio.")

    validation = validate_admin_code_format(code, level)

    if not validation["valid_format"]:
        raise ValueError(f"Código inválido para {level}: {code}")

    # Only standard six-character parish codes.
    df = _get_parish_records()

    if level == "parish":
        mask = df["territory_code"] == code
    else:
        mask = df["territory_code"].str.startswith(code, na=False)

    result = df.loc[mask].copy()

    if voltage_level is not None:
        result = result.loc[
            result["voltage_level"] == voltage_level
        ]

    if start_date is not None:
        result = result.loc[
            result["date"] >= pd.Timestamp(start_date)
        ]

    if end_date is not None:
        result = result.loc[
            result["date"] <= pd.Timestamp(end_date)
        ]

    return result.sort_values("date").reset_index(drop=True)


def validate_territory(
    territory_code: str,
    territory_name: str | None = None,
) -> dict:

    code = normalize_admin_code(territory_code)

    if code is None:
        raise ValueError("Código territorial inválido ou vazio.")

    level_by_length = {
        2: "district",
        4: "municipality",
        6: "parish",
    }

    level = level_by_length.get(len(code))

    if level is None:
        return {
            "code": code,
            "valid_format": False,
            "status": "invalid_format",
        }

    format_result = validate_admin_code_format(code, level)
    references = _load_references()

    if territory_name is None:
        candidates = []

        for version, by_code in references.items():
            reference = by_code.get(code)

            if reference:
                candidates.append({
                    "version": version,
                    **reference,
                })

        return {
            **format_result,
            "reference_found": bool(candidates),
            "reference_candidates": candidates,
        }

    result = compare_territorial_code_name(
        code,
        territory_name,
        references,
    )

    return {
        **format_result,
        **result,
    }


def get_territorial_hierarchy(territory_code: str) -> dict:
    code = normalize_admin_code(territory_code)

    if code is None or len(code) != 6:
        raise ValueError(
            "É necessário fornecer um código de freguesia com 6 caracteres."
        )

    return {
        "district_code": code[:2],
        "municipality_code": code[:4],
        "parish_code": code,
    }


def get_territorial_filter_options() -> dict:
    df = get_integrated_dataset()

    return {
        "districts": get_territorial_catalog("district"),
        "municipalities": get_territorial_catalog("municipality"),
        "parishes": get_territorial_catalog("parish"),
        "voltage_levels": sorted(
            df["voltage_level"].dropna().unique().tolist()
        ),
        "dates": sorted(df["date"].dropna().unique().tolist()),
    }
