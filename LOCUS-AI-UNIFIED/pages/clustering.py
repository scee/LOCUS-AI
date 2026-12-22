
import streamlit as st
import pandas as pd
import plotly.express as px

from application.data_service import get_integrated_dataset
from application.analysis_service import get_analysis_indicators
from application.clustering_service import execute_clustering


# ============================================================
# THEME CONFIGURATION
# ============================================================

dark_mode = st.session_state.get("dark_mode", False)

if dark_mode:
    plotly_template = "plotly_dark"
    grid_color = "#344454"
    text_color = "#E2E8F0"
    paper_color = "#1B2732"
    plot_color = "#1B2732"
else:
    plotly_template = "plotly_white"
    grid_color = "#E2E8F0"
    text_color = "#263746"
    paper_color = "#FFFFFF"
    plot_color = "#FFFFFF"


# ============================================================
# DATA CONFIGURATION
# ============================================================

@st.cache_data(show_spinner=False)
def load_clustering_configuration():
    dataset = get_integrated_dataset()
    indicator_mapping = get_analysis_indicators()

    available_years = sorted(
        pd.to_datetime(dataset["date"], errors="coerce")
        .dropna()
        .dt.year
        .unique()
        .tolist()
    )

    return indicator_mapping, available_years


try:
    indicator_mapping, available_years = load_clustering_configuration()
except Exception as error:
    st.error(f"Unable to load clustering data: {error}")
    st.stop()


if not available_years:
    st.error("No valid years are available in the integrated dataset.")
    st.stop()


indicator_options = list(indicator_mapping.keys())

default_indicators = [
    indicator
    for indicator in [
        "Energy Consumption",
        "UPAC Capacity",
        "Active CPEs",
    ]
    if indicator in indicator_options
]

if len(default_indicators) < 2:
    default_indicators = indicator_options[:2]


# ============================================================
# PAGE HEADER
# ============================================================

st.title("Clustering")
st.caption(
    "Explore territorial patterns through "
    "unsupervised machine learning."
)

st.divider()


# ============================================================
# CLUSTERING CONFIGURATION
# ============================================================

st.subheader("Clustering Configuration")
st.caption("Configure the parameters for the clustering analysis.")

col1, col2 = st.columns(2)

with col1:
    algorithm = st.selectbox(
        "Clustering Algorithm",
        [
            "K-Means",
            "Hierarchical Clustering",
            "DBSCAN",
        ],
    )

with col2:
    normalization = st.selectbox(
        "Normalization Method",
        [
            "StandardScaler",
            "MinMaxScaler",
            "RobustScaler",
            "None",
        ],
    )


col1, col2 = st.columns(2)

with col1:
    if algorithm == "K-Means":
        distance_metric = st.selectbox(
            "Distance Metric",
            ["Euclidean"],
            help="K-Means uses Euclidean distance.",
        )

    elif algorithm == "Hierarchical Clustering":
        distance_metric = st.selectbox(
            "Distance Metric",
            ["Euclidean", "Manhattan", "Cosine"],
        )

    else:
        distance_metric = st.selectbox(
            "Distance Metric",
            ["Euclidean", "Manhattan", "Cosine"],
        )

with col2:
    st.selectbox(
        "Territorial Scope",
        ["All Available Parishes"],
        disabled=True,
        help=(
            "The current clustering service operates at parish level. "
            "Additional territorial levels can be integrated later."
        ),
    )


st.markdown("#### Input Indicators")

indicators = st.multiselect(
    "Select indicators for clustering",
    options=indicator_options,
    default=default_indicators,
    help="Each selected indicator becomes a feature in the clustering model.",
)


st.markdown("#### Time Period")

col1, col2 = st.columns(2)

with col1:
    start_year = st.selectbox(
        "Start Year",
        available_years,
        index=0,
    )

with col2:
    end_year = st.selectbox(
        "End Year",
        available_years,
        index=len(available_years) - 1,
    )


if start_year > end_year:
    st.error("Start year cannot be later than end year.")


# ============================================================
# ALGORITHM PARAMETERS
# ============================================================

st.markdown("#### Algorithm Parameters")

if algorithm == "K-Means":

    col1, col2 = st.columns(2)

    with col1:
        n_clusters = st.slider(
            "Number of Clusters (K)",
            min_value=2,
            max_value=10,
            value=3,
        )

    with col2:
        max_iterations = st.slider(
            "Maximum Iterations",
            min_value=100,
            max_value=1000,
            value=300,
            step=100,
        )

elif algorithm == "Hierarchical Clustering":

    col1, col2 = st.columns(2)

    with col1:
        n_clusters = st.slider(
            "Number of Clusters",
            min_value=2,
            max_value=10,
            value=3,
        )

    with col2:
        linkage_method = st.selectbox(
            "Linkage Method",
            ["Ward", "Complete", "Average", "Single"],
        )

    if linkage_method == "Ward" and distance_metric != "Euclidean":
        st.warning("Ward linkage requires Euclidean distance.")

elif algorithm == "DBSCAN":

    col1, col2 = st.columns(2)

    with col1:
        eps = st.slider(
            "Epsilon (Neighborhood Radius)",
            min_value=0.1,
            max_value=5.0,
            value=0.5,
            step=0.1,
        )

    with col2:
        min_samples = st.slider(
            "Minimum Samples",
            min_value=2,
            max_value=20,
            value=5,
        )


# ============================================================
# EXECUTION
# ============================================================

st.divider()

col1, col2 = st.columns([3, 1])

with col1:
    st.caption(
        "Run the clustering process using the selected configuration."
    )

with col2:
    run_button = st.button(
        "Run Clustering",
        type="primary",
        use_container_width=True,
    )


if run_button:

    if len(indicators) < 2:
        st.warning("Select at least two indicators.")

    elif start_year > end_year:
        st.warning("Invalid time period.")

    elif (
        algorithm == "Hierarchical Clustering"
        and linkage_method == "Ward"
        and distance_metric != "Euclidean"
    ):
        st.warning("Ward linkage requires Euclidean distance.")

    else:
        try:
            with st.spinner("Analysing territorial patterns..."):

                result = execute_clustering(
                    indicators=indicators,
                    start_year=start_year,
                    end_year=end_year,
                    algorithm=algorithm,
                    normalization=normalization,
                    distance_metric=distance_metric,
                    n_clusters=(
                        n_clusters
                        if algorithm != "DBSCAN"
                        else 3
                    ),
                    max_iterations=(
                        max_iterations
                        if algorithm == "K-Means"
                        else 300
                    ),
                    linkage_method=(
                        linkage_method
                        if algorithm == "Hierarchical Clustering"
                        else "Ward"
                    ),
                    eps=(
                        eps
                        if algorithm == "DBSCAN"
                        else 0.5
                    ),
                    min_samples=(
                        min_samples
                        if algorithm == "DBSCAN"
                        else 5
                    ),
                )

                st.session_state["clustering_result"] = result
                st.session_state["clustering_configuration"] = {
                    "algorithm": algorithm,
                    "normalization": normalization,
                    "distance_metric": distance_metric,
                    "indicators": indicators,
                    "start_year": start_year,
                    "end_year": end_year,
                }

        except Exception as error:
            st.error(f"Clustering execution failed: {error}")


# ============================================================
# RESULTS
# ============================================================

result = st.session_state.get("clustering_result")
configuration = st.session_state.get("clustering_configuration")


if result is None:

    st.info(
        "Configure the clustering parameters and select "
        "'Run Clustering' to generate results."
    )

    st.stop()


assignments = result["assignments"].copy()
cluster_profile = result["profile"].copy()
metrics = result["metrics"]
feature_columns = result["feature_columns"]

# Translate internal column names into UI labels.
column_labels = {
    column: label
    for label, column in indicator_mapping.items()
}

display_labels = {
    column: column_labels.get(column, column)
    for column in feature_columns
}

assignments = assignments.rename(columns=display_labels)
cluster_profile = cluster_profile.rename(columns=display_labels)

display_features = [
    display_labels[column]
    for column in feature_columns
]

st.caption(
    f"Showing the last successful execution: "
    f"{configuration['algorithm']} | "
    f"{configuration['start_year']}–{configuration['end_year']}"
)


# ============================================================
# CLUSTER OVERVIEW
# ============================================================

st.divider()

st.subheader("Cluster Overview")
st.caption("Summary of the clustering results.")

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric(
        label="Total Clusters",
        value=metrics["number_of_clusters"],
    )

with col2:
    st.metric(
        label="Territories Analysed",
        value=f"{metrics['territories_analysed']:,}",
    )

with col3:
    st.metric(
        label="Average Cluster Size",
        value=f"{metrics['average_cluster_size']:.1f}",
    )

with col4:
    silhouette = metrics["silhouette_score"]

    st.metric(
        label="Silhouette Score",
        value=(
            f"{silhouette:.3f}"
            if silhouette is not None
            else "N/A"
        ),
        help=(
            "Measures how well separated the clusters are. "
            "Higher values generally indicate better separation."
        ),
    )


if metrics["noise_count"] > 0:
    st.info(
        f"DBSCAN identified {metrics['noise_count']:,} "
        "territories as noise."
    )

if metrics["imputed_values"] > 0:
    st.caption(
        f"{metrics['imputed_values']:,} missing indicator values "
        "were imputed using the median."
    )


# ============================================================
# CLUSTER VISUALISATION
# ============================================================

st.divider()

st.subheader("Cluster Visualisation")
st.caption(
    "Explore the distribution of territories across identified clusters."
)

if len(display_features) >= 2:

    col1, col2 = st.columns(2)

    with col1:
        x_axis = st.selectbox(
            "X Axis",
            display_features,
            index=0,
            key="cluster_x",
        )

    with col2:
        y_axis = st.selectbox(
            "Y Axis",
            display_features,
            index=min(1, len(display_features) - 1),
            key="cluster_y",
        )

    fig_clusters = px.scatter(
        assignments,
        x=x_axis,
        y=y_axis,
        color="cluster",
        hover_name="territory_name",
        hover_data={
            "territory_code": True,
            "cluster_id": True,
            x_axis: ":,.2f",
            y_axis: ":,.2f",
        },
        color_discrete_sequence=[
            "#00B8D9",
            "#7955D9",
            "#B87948",
            "#2E9D72",
            "#D95D5D",
            "#8B929B",
        ],
    )

    fig_clusters.update_traces(
        marker=dict(
            size=9,
            line=dict(width=0.5, color="#FFFFFF"),
            opacity=0.8,
        )
    )

    fig_clusters.update_layout(
        template=plotly_template,
        height=500,
        paper_bgcolor=paper_color,
        plot_bgcolor=plot_color,
        font=dict(color=text_color),
        margin=dict(l=20, r=20, t=30, b=20),
        xaxis=dict(showgrid=True, gridcolor=grid_color),
        yaxis=dict(showgrid=True, gridcolor=grid_color),
        legend_title_text="Cluster",
    )

    st.plotly_chart(
        fig_clusters,
        use_container_width=True,
    )

else:
    st.info("At least two indicators are required for cluster visualisation.")


# ============================================================
# CLUSTER CHARACTERISTICS
# ============================================================

st.divider()

st.subheader("Cluster Characteristics")
st.caption(
    "Compare the average indicator values across identified clusters."
)

if not cluster_profile.empty:

    profile_long = cluster_profile.melt(
        id_vars="cluster",
        value_vars=display_features,
        var_name="Indicator",
        value_name="Average Value",
    )

    fig_profile = px.bar(
        profile_long,
        x="cluster",
        y="Average Value",
        color="Indicator",
        barmode="group",
        color_discrete_sequence=[
            "#00B8D9",
            "#7955D9",
            "#B87948",
            "#2E9D72",
            "#D95D5D",
            "#8B929B",
        ],
    )

    fig_profile.update_layout(
        template=plotly_template,
        height=400,
        paper_bgcolor=paper_color,
        plot_bgcolor=plot_color,
        font=dict(color=text_color),
        margin=dict(l=20, r=20, t=20, b=20),
        xaxis=dict(showgrid=False),
        yaxis=dict(showgrid=True, gridcolor=grid_color),
    )

    st.plotly_chart(
        fig_profile,
        use_container_width=True,
    )

    st.markdown("#### Cluster Summary")

    st.dataframe(
        cluster_profile,
        use_container_width=True,
        hide_index=True,
    )

else:
    st.info("No cluster profiles are available for this execution.")


# ============================================================
# TERRITORIAL DISTRIBUTION
# ============================================================

st.divider()

st.subheader("Territorial Distribution")
st.caption(
    "Explore the geographical distribution of territories "
    "across the identified clusters."
)

st.info(
    "Geographical visualisation will be available "
    "once territorial boundary data is integrated."
)


# ============================================================
# CLUSTER INSIGHTS
# ============================================================

st.divider()

st.subheader("Cluster Insights")
st.caption(
    "Observations derived from the current clustering results."
)

if not cluster_profile.empty:

    cluster_sizes = metrics["cluster_sizes"]

    if cluster_sizes:
        largest_cluster = max(
            cluster_sizes,
            key=cluster_sizes.get,
        )

        largest_size = cluster_sizes[largest_cluster]

        st.info(
            f"**Largest cluster: {largest_cluster}**\n\n"
            f"Contains {largest_size:,} territories, "
            f"representing "
            f"{largest_size / metrics['territories_analysed']:.1%} "
            "of the analysed territories."
        )

    insight_columns = st.columns(2)

    for index, feature in enumerate(display_features):

        if feature not in cluster_profile.columns:
            continue

        highest_cluster = cluster_profile.loc[
            cluster_profile[feature].idxmax()
        ]

        with insight_columns[index % 2]:
            st.info(
                f"**{feature}**\n\n"
                f"{highest_cluster['cluster']} has the highest "
                f"average value: "
                f"{highest_cluster[feature]:,.2f}."
            )

else:
    st.info(
        "No cluster insights can be generated because "
        "the execution did not identify any clusters."
    )


# ============================================================
# TERRITORY ASSIGNMENTS
# ============================================================

st.divider()

st.subheader("Territory Assignments")
st.caption(
    "Inspect the cluster assigned to each analysed territory."
)

search = st.text_input(
    "Search territory",
    placeholder="Enter a territory name or code...",
)

filtered_assignments = assignments.copy()

if search:
    filtered_assignments = filtered_assignments[
        filtered_assignments["territory_name"]
        .astype(str)
        .str.contains(search, case=False, na=False)
        |
        filtered_assignments["territory_code"]
        .astype(str)
        .str.contains(search, case=False, na=False)
    ]

st.dataframe(
    filtered_assignments,
    use_container_width=True,
    hide_index=True,
)


# ============================================================
# EXPORT ANALYSIS
# ============================================================

st.divider()

st.subheader("Export Analysis")
st.caption("Download the clustering results for further analysis.")

col1, col2 = st.columns(2)

with col1:
    st.download_button(
        label="Cluster Assignments",
        data=assignments.to_csv(index=False).encode("utf-8-sig"),
        file_name="cluster_assignments.csv",
        mime="text/csv",
        use_container_width=True,
    )

with col2:
    st.download_button(
        label="Cluster Summary",
        data=cluster_profile.to_csv(index=False).encode("utf-8-sig"),
        file_name="cluster_summary.csv",
        mime="text/csv",
        use_container_width=True,
    )
