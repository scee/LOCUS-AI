
import pandas as pd

from application.data_service import get_integrated_dataset
from application.analysis_service import get_analysis_indicators
from analytics.clustering import run_clustering


def get_clustering_data(
    indicators: list[str],
    start_year: int,
    end_year: int,
) -> pd.DataFrame:
    """
    Build one territorial profile per territory.

    Voltage levels are summed within each territory and month.
    The resulting monthly values are then averaged across the
    selected period.
    """

    if not indicators:
        raise ValueError("Select at least one indicator.")

    if start_year > end_year:
        raise ValueError("Start year cannot be later than end year.")

    available_indicators = get_analysis_indicators()

    invalid_indicators = [
        indicator
        for indicator in indicators
        if indicator not in available_indicators
    ]

    if invalid_indicators:
        raise ValueError(
            f"Unavailable indicators: {invalid_indicators}"
        )

    indicator_columns = [
        available_indicators[indicator]
        for indicator in indicators
    ]

    df = get_integrated_dataset()

    df = df[
        df["date"].dt.year.between(start_year, end_year)
    ].copy()

    # Keep individual parish codes and exclude aggregate/placeholders.
    df["territory_code"] = (
        df["territory_code"].astype("string").str.strip()
    )

    df = df[
        df["territory_code"].str.fullmatch(
            r"[A-Z0-9]{6}", na=False
        )
    ]

    if df.empty:
        return pd.DataFrame(
            columns=[
                "territory_code",
                "territory_name",
                *indicator_columns,
            ]
        )

    # Ensure selected indicators are numeric.
    for column in indicator_columns:
        df[column] = pd.to_numeric(
            df[column], errors="coerce"
        )

    # Combine voltage levels within each territory and month.
    monthly_data = (
        df.groupby(
            ["territory_code", "date"],
            as_index=False,
        )[indicator_columns]
        .sum(min_count=1)
    )

    # Use the most frequent available name for each territorial code.
    territory_names = (
        df.dropna(subset=["territory_name"])
        .groupby("territory_code")["territory_name"]
        .agg(lambda values: values.mode().iloc[0])
        .rename("territory_name")
    )

    monthly_data = monthly_data.merge(
        territory_names,
        left_on="territory_code",
        right_index=True,
        how="left",
    )

    # Average the monthly territorial values across the selected period.
    territorial_data = (
        monthly_data.groupby(
            ["territory_code", "territory_name"],
            as_index=False,
        )[indicator_columns]
        .mean()
    )

    # Remove indicators with no usable values in the selected period.
    usable_columns = [
        column
        for column in indicator_columns
        if territorial_data[column].notna().any()
    ]

    if not usable_columns:
        raise ValueError(
            "No selected indicators contain usable data in this period."
        )

    return territorial_data[
        ["territory_code", "territory_name", *usable_columns]
    ].sort_values("territory_name").reset_index(drop=True)


def execute_clustering(
    indicators: list[str],
    start_year: int,
    end_year: int,
    algorithm: str = "K-Means",
    normalization: str = "StandardScaler",
    distance_metric: str = "Euclidean",
    n_clusters: int = 3,
    max_iterations: int = 300,
    linkage_method: str = "Ward",
    eps: float = 0.5,
    min_samples: int = 5,
) -> dict:
    """Prepare territorial data and execute the selected algorithm."""

    available_indicators = get_analysis_indicators()

    territorial_data = get_clustering_data(
        indicators=indicators,
        start_year=start_year,
        end_year=end_year,
    )

    feature_columns = [
        available_indicators[indicator]
        for indicator in indicators
        if available_indicators[indicator] in territorial_data.columns
    ]

    if len(feature_columns) < 2:
        raise ValueError(
            "At least two indicators with available data are required."
        )

    return run_clustering(
        data=territorial_data,
        feature_columns=feature_columns,
        algorithm=algorithm,
        normalization=normalization,
        distance_metric=distance_metric,
        n_clusters=n_clusters,
        max_iterations=max_iterations,
        linkage_method=linkage_method,
        eps=eps,
        min_samples=min_samples,
    )
