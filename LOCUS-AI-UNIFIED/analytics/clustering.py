
import pandas as pd

from sklearn.cluster import (
    AgglomerativeClustering,
    DBSCAN,
    KMeans,
)
from sklearn.impute import SimpleImputer
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import (
    MinMaxScaler,
    RobustScaler,
    StandardScaler,
)


SCALERS = {
    "StandardScaler": StandardScaler,
    "MinMaxScaler": MinMaxScaler,
    "RobustScaler": RobustScaler,
    "None": None,
}

DISTANCE_METRICS = {
    "Euclidean": "euclidean",
    "Manhattan": "manhattan",
    "Cosine": "cosine",
}


def run_clustering(
    data: pd.DataFrame,
    feature_columns: list[str],
    algorithm: str = "K-Means",
    normalization: str = "StandardScaler",
    distance_metric: str = "Euclidean",
    n_clusters: int = 3,
    max_iterations: int = 300,
    linkage_method: str = "Ward",
    eps: float = 0.5,
    min_samples: int = 5,
) -> dict:
    """
    Run clustering on territorial observations.

    The input must contain one row per territory and the selected
    numeric feature columns. Missing feature values are median-imputed.
    """

    if not feature_columns:
        raise ValueError("Select at least one clustering indicator.")

    required_columns = {"territory_code", "territory_name", *feature_columns}
    missing_columns = required_columns - set(data.columns)

    if missing_columns:
        raise ValueError(
            f"Required columns are missing: {sorted(missing_columns)}"
        )

    if algorithm not in {
        "K-Means",
        "Hierarchical Clustering",
        "DBSCAN",
    }:
        raise ValueError(f"Unsupported clustering algorithm: {algorithm}")

    if normalization not in SCALERS:
        raise ValueError(f"Unsupported normalization method: {normalization}")

    if distance_metric not in DISTANCE_METRICS:
        raise ValueError(f"Unsupported distance metric: {distance_metric}")

    df = data[
        ["territory_code", "territory_name", *feature_columns]
    ].copy()

    for column in feature_columns:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    df = df.replace([float("inf"), float("-inf")], pd.NA)

    # A territory without any selected indicator cannot be clustered.
    df = df.dropna(subset=feature_columns, how="all").reset_index(drop=True)

    if len(df) < 2:
        raise ValueError(
            "At least two territories with available indicator data are required."
        )

    # Impute missing values using the median of each indicator.
    imputer = SimpleImputer(strategy="median")
    feature_data = imputer.fit_transform(df[feature_columns])

    # Normalization
    scaler_class = SCALERS[normalization]
    if scaler_class is None:
        scaled_data = feature_data
    else:
        scaler = scaler_class()
        scaled_data = scaler.fit_transform(feature_data)

    # Clustering
    if algorithm == "K-Means":
        if n_clusters < 2 or n_clusters > len(df):
            raise ValueError(
                "The number of clusters must be between 2 and the "
                "number of available territories."
            )

        if distance_metric != "Euclidean":
            raise ValueError(
                "K-Means uses Euclidean distance. Select Euclidean "
                "for this algorithm."
            )

        model = KMeans(
            n_clusters=n_clusters,
            max_iter=max_iterations,
            n_init=10,
            random_state=42,
        )
        labels = model.fit_predict(scaled_data)

    elif algorithm == "Hierarchical Clustering":
        if n_clusters < 2 or n_clusters > len(df):
            raise ValueError(
                "The number of clusters must be between 2 and the "
                "number of available territories."
            )

        metric = DISTANCE_METRICS[distance_metric]

        if linkage_method == "Ward" and metric != "euclidean":
            raise ValueError(
                "Ward linkage requires Euclidean distance."
            )

        linkage = linkage_method.lower()

        model = AgglomerativeClustering(
            n_clusters=n_clusters,
            metric=metric,
            linkage=linkage,
        )
        labels = model.fit_predict(scaled_data)

    else:
        model = DBSCAN(
            eps=eps,
            min_samples=min_samples,
            metric=DISTANCE_METRICS[distance_metric],
        )
        labels = model.fit_predict(scaled_data)

    # Preserve original indicator values for interpretation.
    results = df.copy()
    results["cluster_id"] = labels

    cluster_ids = sorted(
        label for label in set(labels) if label != -1
    )

    cluster_names = {
        cluster_id: f"Cluster {index + 1}"
        for index, cluster_id in enumerate(cluster_ids)
    }
    cluster_names[-1] = "Noise"

    results["cluster"] = results["cluster_id"].map(cluster_names)

    # Cluster profile based on the original, unscaled values.
    clustered_data = results[results["cluster_id"] != -1]

    if clustered_data.empty:
        profile = pd.DataFrame(columns=["cluster", *feature_columns])
    else:
        profile = (
            clustered_data.groupby("cluster")[feature_columns]
            .mean()
            .reset_index()
        )

    cluster_sizes = (
        results[results["cluster_id"] != -1]
        .groupby("cluster")
        .size()
        .to_dict()
    )

    noise_count = int((results["cluster_id"] == -1).sum())
    number_of_clusters = len(cluster_ids)

    # Silhouette is undefined for one cluster or one cluster per sample.
    silhouette = None
    silhouette_data = results[results["cluster_id"] != -1]

    if (
        number_of_clusters >= 2
        and len(silhouette_data) > number_of_clusters
    ):
        valid_indices = silhouette_data.index.to_numpy()
        silhouette = float(
            silhouette_score(
                scaled_data[valid_indices],
                labels[valid_indices],
                metric=DISTANCE_METRICS[distance_metric],
            )
        )

    metrics = {
        "algorithm": algorithm,
        "territories_analysed": int(len(results)),
        "number_of_clusters": number_of_clusters,
        "noise_count": noise_count,
        "average_cluster_size": (
            float(sum(cluster_sizes.values()) / number_of_clusters)
            if number_of_clusters
            else 0.0
        ),
        "silhouette_score": silhouette,
        "cluster_sizes": cluster_sizes,
        "imputed_values": int(
            df[feature_columns].isna().sum().sum()
        ),
    }

    return {
        "assignments": results,
        "profile": profile,
        "metrics": metrics,
        "feature_columns": feature_columns,
    }
