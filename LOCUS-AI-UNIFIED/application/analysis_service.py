
import pandas as pd

from application.data_service import get_integrated_dataset

from analytics.descriptive import (
    calculate_descriptive_statistics,
    calculate_distribution,
    calculate_grouped_statistics,
)

from analytics.correlations import (
    calculate_correlation,
    calculate_correlation_matrix,
)


# ============================================================
# CONFIGURATION
# ============================================================

ANALYSIS_INDICATORS = {
    "Energy Consumption": "target_consumption_kwh",
    "UPAC Installations": "upac_installations",
    "UPAC Capacity": "upac_capacity_kw",
    "Active CPEs": "active_cpes",
    "Contracts by Power Band": "contracts_by_power_band",
    "Contracted Power": "contracted_power",
    "Power Contracts": "power_contracts",
}


# ============================================================
# DATA ACCESS
# ============================================================

def get_analysis_indicators() -> dict:
    """Return indicators available for statistical analysis."""

    df = get_integrated_dataset()

    return {
        label: column
        for label, column in ANALYSIS_INDICATORS.items()
        if column in df.columns
        and pd.to_numeric(df[column], errors="coerce").notna().any()
    }


def get_analysis_data(
    indicator: str,
    territory: str | None = None,
    start_year: int | None = None,
    end_year: int | None = None,
    voltage_level: str | None = None,
) -> pd.DataFrame:
    """Retrieve real dataset records for statistical analysis."""

    df = get_integrated_dataset()

    column = ANALYSIS_INDICATORS.get(indicator, indicator)

    if column not in df.columns:
        raise ValueError(f"Indicador não disponível: {indicator}")

    if territory and territory != "All Territories":
        df = df[
            df["territory_name"].astype("string") == territory
        ]

    if start_year is not None:
        df = df[df["date"].dt.year >= start_year]

    if end_year is not None:
        df = df[df["date"].dt.year <= end_year]

    if voltage_level and voltage_level != "All":
        df = df[df["voltage_level"] == voltage_level]

    df = df.copy()
    df[column] = pd.to_numeric(df[column], errors="coerce")

    return df


# ============================================================
# DESCRIPTIVE ANALYSIS
# ============================================================

def get_descriptive_analysis(
    indicator: str,
    territory: str | None = None,
    start_year: int | None = None,
    end_year: int | None = None,
    voltage_level: str | None = None,
) -> dict:
    """Return descriptive statistics and distribution data."""

    column = ANALYSIS_INDICATORS.get(indicator, indicator)

    df = get_analysis_data(
        indicator,
        territory,
        start_year,
        end_year,
        voltage_level,
    )

    return {
        "indicator": column,
        "statistics": calculate_descriptive_statistics(df, column),
        "distribution": calculate_distribution(df, column),
        "data": df,
    }


def get_grouped_analysis(
    indicator: str,
    group_column: str = "territory_name",
    territory: str | None = None,
    start_year: int | None = None,
    end_year: int | None = None,
    voltage_level: str | None = None,
) -> pd.DataFrame:
    """Return descriptive statistics grouped by a dataset column."""

    column = ANALYSIS_INDICATORS.get(indicator, indicator)

    df = get_analysis_data(
        indicator,
        territory,
        start_year,
        end_year,
        voltage_level,
    )

    return calculate_grouped_statistics(
        df,
        group_column,
        column,
    )


# ============================================================
# CORRELATION ANALYSIS
# ============================================================

def get_correlation_analysis(
    x_indicator: str,
    y_indicator: str,
    territory: str | None = None,
    start_year: int | None = None,
    end_year: int | None = None,
    voltage_level: str | None = None,
    method: str = "pearson",
) -> dict:
    """Return correlation results for two available indicators."""

    x_column = ANALYSIS_INDICATORS.get(x_indicator, x_indicator)
    y_column = ANALYSIS_INDICATORS.get(y_indicator, y_indicator)

    df = get_integrated_dataset()

    required_columns = {x_column, y_column}
    missing = required_columns - set(df.columns)

    if missing:
        raise ValueError(
            f"Indicadores não disponíveis: {sorted(missing)}"
        )

    if territory and territory != "All Territories":
        df = df[df["territory_name"] == territory]

    if start_year is not None:
        df = df[df["date"].dt.year >= start_year]

    if end_year is not None:
        df = df[df["date"].dt.year <= end_year]

    if voltage_level and voltage_level != "All":
        df = df[df["voltage_level"] == voltage_level]

    return calculate_correlation(
        df,
        x_column,
        y_column,
        method,
    )


def get_analysis_correlation_matrix(
    territory: str | None = None,
    start_year: int | None = None,
    end_year: int | None = None,
    voltage_level: str | None = None,
    method: str = "pearson",
) -> pd.DataFrame:
    """Return the correlation matrix for available indicators."""

    df = get_integrated_dataset()

    if territory and territory != "All Territories":
        df = df[df["territory_name"] == territory]

    if start_year is not None:
        df = df[df["date"].dt.year >= start_year]

    if end_year is not None:
        df = df[df["date"].dt.year <= end_year]

    if voltage_level and voltage_level != "All":
        df = df[df["voltage_level"] == voltage_level]

    columns = [
        column
        for column in ANALYSIS_INDICATORS.values()
        if column in df.columns
        and pd.to_numeric(df[column], errors="coerce").notna().any()
    ]

    return calculate_correlation_matrix(
        df,
        columns=columns,
        method=method,
    )
