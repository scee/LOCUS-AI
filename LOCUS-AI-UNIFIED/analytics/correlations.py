
import pandas as pd


def calculate_correlation(
    data: pd.DataFrame,
    x_column: str,
    y_column: str,
    method: str = "pearson",
) -> dict:
    """Calculate correlation between two numeric variables."""

    if method not in {"pearson", "spearman", "kendall"}:
        raise ValueError(
            "Método inválido. Usa pearson, spearman ou kendall."
        )

    required = {x_column, y_column}
    missing = required - set(data.columns)

    if missing:
        raise ValueError(f"Colunas em falta: {sorted(missing)}")

    df = data[[x_column, y_column]].copy()

    for column in [x_column, y_column]:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    df = df.dropna()

    if len(df) < 2:
        return {
            "coefficient": None,
            "method": method,
            "observations": len(df),
            "strength": "Insufficient data",
            "data": df,
        }

    coefficient = df[x_column].corr(
        df[y_column],
        method=method,
    )

    absolute_value = abs(coefficient)

    if absolute_value < 0.3:
        strength = "Weak"
    elif absolute_value < 0.7:
        strength = "Moderate"
    else:
        strength = "Strong"

    return {
        "coefficient": float(coefficient),
        "method": method,
        "observations": len(df),
        "strength": strength,
        "data": df.reset_index(drop=True),
    }


def calculate_correlation_matrix(
    data: pd.DataFrame,
    columns: list[str] | None = None,
    method: str = "pearson",
) -> pd.DataFrame:
    """Calculate a correlation matrix for numeric variables."""

    if method not in {"pearson", "spearman", "kendall"}:
        raise ValueError("Método de correlação inválido.")

    if columns is None:
        columns = data.select_dtypes(
            include="number"
        ).columns.tolist()

    missing = set(columns) - set(data.columns)

    if missing:
        raise ValueError(f"Colunas em falta: {sorted(missing)}")

    numeric_data = data[columns].apply(
        pd.to_numeric,
        errors="coerce",
    )

    return numeric_data.corr(method=method)
