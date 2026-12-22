
import pandas as pd


def calculate_descriptive_statistics(
    data: pd.DataFrame,
    column: str,
) -> dict:
    """Calculate descriptive statistics for a numeric column."""

    if column not in data.columns:
        raise ValueError(f"Coluna não encontrada: {column}")

    values = pd.to_numeric(data[column], errors="coerce").dropna()

    if values.empty:
        return {
            "count": 0,
            "mean": None,
            "median": None,
            "std": None,
            "variance": None,
            "min": None,
            "max": None,
            "q1": None,
            "q3": None,
        }

    return {
        "count": int(values.count()),
        "mean": float(values.mean()),
        "median": float(values.median()),
        "std": float(values.std()),
        "variance": float(values.var()),
        "min": float(values.min()),
        "max": float(values.max()),
        "q1": float(values.quantile(0.25)),
        "q3": float(values.quantile(0.75)),
    }


def calculate_distribution(
    data: pd.DataFrame,
    column: str,
) -> pd.Series:
    """Return cleaned numeric values for distribution visualisation."""

    if column not in data.columns:
        raise ValueError(f"Coluna não encontrada: {column}")

    return (
        pd.to_numeric(data[column], errors="coerce")
        .dropna()
        .reset_index(drop=True)
    )


def calculate_grouped_statistics(
    data: pd.DataFrame,
    group_column: str,
    value_column: str,
) -> pd.DataFrame:
    """Calculate descriptive statistics grouped by a column."""

    required = {group_column, value_column}
    missing = required - set(data.columns)

    if missing:
        raise ValueError(f"Colunas em falta: {sorted(missing)}")

    df = data.copy()
    df[value_column] = pd.to_numeric(
        df[value_column], errors="coerce"
    )
    df = df.dropna(subset=[group_column, value_column])

    if df.empty:
        return pd.DataFrame()

    return (
        df.groupby(group_column)[value_column]
        .agg(["count", "mean", "median", "std", "min", "max"])
        .reset_index()
    )
