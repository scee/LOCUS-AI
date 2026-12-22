
import streamlit as st
import pandas as pd
import plotly.express as px

from application.analysis_service import (
    get_analysis_indicators,
    get_analysis_data,
    get_descriptive_analysis,
    get_correlation_analysis,
    get_analysis_correlation_matrix,
)
from application.data_service import get_integrated_dataset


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
# DATA LOADING
# ============================================================

@st.cache_data
def load_dataset():
    return get_integrated_dataset()


@st.cache_data
def load_indicators():
    return get_analysis_indicators()


try:
    dataset = load_dataset()
    available_indicators = load_indicators()

except Exception as error:
    st.error("Unable to load the statistical analysis data.")
    st.exception(error)
    st.stop()


if not available_indicators:
    st.warning("No indicators are currently available.")
    st.stop()


indicator_labels = list(available_indicators.keys())

territories = sorted(
    dataset["territory_name"]
    .dropna()
    .astype(str)
    .unique()
    .tolist()
)

years = sorted(
    dataset["date"].dt.year.dropna().unique().tolist()
)

voltage_levels = sorted(
    dataset["voltage_level"]
    .dropna()
    .astype(str)
    .unique()
    .tolist()
)

if not years:
    st.warning("No valid dates were found in the dataset.")
    st.stop()


# ============================================================
# PAGE HEADER
# ============================================================

st.title("Statistical Analysis")

st.caption(
    "Explore statistical patterns, distributions "
    "and relationships across territorial indicators."
)

st.divider()


# ============================================================
# ANALYSIS CONFIGURATION
# ============================================================

st.subheader("Analysis Configuration")
st.caption("Select the data you want to investigate.")

col1, col2 = st.columns(2)

with col1:
    indicator = st.selectbox(
        "Indicator",
        indicator_labels,
        index=0,
    )

with col2:
    territory_options = ["All Territories"] + territories

    territory = st.selectbox(
        "Territory",
        territory_options,
        index=0,
    )

st.markdown("#### Time Period")

col1, col2, col3 = st.columns(3)

with col1:
    start_year = st.selectbox(
        "Start Year",
        years,
        index=0,
    )

with col2:
    end_year = st.selectbox(
        "End Year",
        years,
        index=len(years) - 1,
    )

with col3:
    voltage_options = ["All"] + voltage_levels

    voltage_level = st.selectbox(
        "Voltage Level",
        voltage_options,
        index=0,
    )


if start_year > end_year:
    st.error("Start year cannot be later than end year.")
    st.stop()


# ============================================================
# DESCRIPTIVE STATISTICS
# ============================================================

st.divider()

st.subheader("Descriptive Statistics")

st.caption(
    "Summary statistics for the selected indicator "
    "and territorial context."
)

try:
    descriptive_result = get_descriptive_analysis(
        indicator=indicator,
        territory=territory,
        start_year=start_year,
        end_year=end_year,
        voltage_level=voltage_level,
    )

except Exception as error:
    st.error("Unable to calculate descriptive statistics.")
    st.exception(error)
    st.stop()


statistics = descriptive_result["statistics"]
distribution = descriptive_result["distribution"]
analysis_data = descriptive_result["data"]

if statistics["count"] == 0:
    st.warning("No observations are available for the selected filters.")
    st.stop()


col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric(
        label="Mean",
        value=f"{statistics['mean']:,.2f}",
    )

with col2:
    st.metric(
        label="Median",
        value=f"{statistics['median']:,.2f}",
    )

with col3:
    st.metric(
        label="Standard Deviation",
        value=f"{statistics['std']:,.2f}",
    )

with col4:
    st.metric(
        label="Variance",
        value=f"{statistics['variance']:,.2f}",
    )

st.caption(
    f"{statistics['count']:,} valid observations"
)

# Additional descriptive information

with st.expander("Additional descriptive statistics"):
    extra_stats = pd.DataFrame(
        {
            "Statistic": [
                "Minimum",
                "First Quartile",
                "Third Quartile",
                "Maximum",
            ],
            "Value": [
                statistics["min"],
                statistics["q1"],
                statistics["q3"],
                statistics["max"],
            ],
        }
    )

    st.dataframe(
        extra_stats,
        hide_index=True,
        use_container_width=True,
    )


# ============================================================
# STATISTICAL DISTRIBUTION
# ============================================================

st.divider()

st.subheader("Statistical Distribution")

st.caption(
    "Explore the distribution and temporal evolution "
    "of the selected indicator."
)

col1, col2 = st.columns(2)

with col1:
    st.markdown("#### Value Distribution")

    distribution_df = pd.DataFrame(
        {"Value": distribution}
    )

    fig_hist = px.histogram(
        distribution_df,
        x="Value",
        nbins=40,
        labels={
            "Value": indicator,
            "count": "Observations",
        },
    )

    fig_hist.update_traces(
        marker_color="#00B8D9",
        marker_line_color="#FFFFFF",
        marker_line_width=0.5,
    )

    fig_hist.update_layout(
        template=plotly_template,
        height=350,
        paper_bgcolor=paper_color,
        plot_bgcolor=plot_color,
        font=dict(color=text_color),
        margin=dict(l=20, r=20, t=20, b=20),
        showlegend=False,
    )

    st.plotly_chart(
        fig_hist,
        use_container_width=True,
    )


with col2:
    st.markdown("#### Indicator Trend")

    trend_data = analysis_data.dropna(
        subset=[descriptive_result["indicator"]]
    ).copy()

    trend_data["month"] = (
        trend_data["date"].dt.to_period("M").dt.to_timestamp()
    )

    trend_data = (
        trend_data.groupby("month")[
            descriptive_result["indicator"]
        ]
        .sum(min_count=1)
        .reset_index()
        .sort_values("month")
    )

    if trend_data.empty:
        st.info("No temporal observations available.")
    else:
        fig_trend = px.line(
            trend_data,
            x="month",
            y=descriptive_result["indicator"],
            markers=True,
            labels={
                "month": "Date",
                descriptive_result["indicator"]: indicator,
            },
        )

        fig_trend.update_traces(
            line_color="#7955D9",
            marker_color="#7955D9",
            line_width=2,
        )

        fig_trend.update_layout(
            template=plotly_template,
            height=350,
            paper_bgcolor=paper_color,
            plot_bgcolor=plot_color,
            font=dict(color=text_color),
            margin=dict(l=20, r=20, t=20, b=20),
            showlegend=False,
            xaxis=dict(showgrid=False, title=None),
            yaxis=dict(
                showgrid=True,
                gridcolor=grid_color,
                title=None,
            ),
        )

        st.plotly_chart(
            fig_trend,
            use_container_width=True,
        )


st.markdown("#### Statistical Spread")

fig_box = px.box(
    distribution_df,
    y="Value",
    points="outliers",
    labels={"Value": indicator},
)

fig_box.update_traces(
    marker_color="#7955D9",
    line_color="#7955D9",
)

fig_box.update_layout(
    template=plotly_template,
    height=350,
    paper_bgcolor=paper_color,
    plot_bgcolor=plot_color,
    font=dict(color=text_color),
    margin=dict(l=20, r=20, t=20, b=20),
    showlegend=False,
)

st.plotly_chart(
    fig_box,
    use_container_width=True,
)


# ============================================================
# CORRELATION ANALYSIS
# ============================================================

st.divider()

st.subheader("Correlation Analysis")

st.caption(
    "Explore relationships between two available indicators."
)

col1, col2 = st.columns(2)

with col1:
    x_indicator = st.selectbox(
        "First Indicator",
        indicator_labels,
        index=0,
    )

with col2:
    default_y_index = (
        1 if len(indicator_labels) > 1 else 0
    )

    y_indicator = st.selectbox(
        "Second Indicator",
        indicator_labels,
        index=default_y_index,
    )


if x_indicator == y_indicator:
    st.warning(
        "Select two different indicators to calculate correlation."
    )

else:
    try:
        correlation_result = get_correlation_analysis(
            x_indicator=x_indicator,
            y_indicator=y_indicator,
            territory=territory,
            start_year=start_year,
            end_year=end_year,
            voltage_level=voltage_level,
            method="pearson",
        )

    except Exception as error:
        st.error("Unable to calculate correlation.")
        st.exception(error)
        correlation_result = None

    if correlation_result is not None:

        correlation_value = correlation_result["coefficient"]
        correlation_data = correlation_result["data"]

        if correlation_value is None:
            st.warning(
                "Insufficient valid observations to calculate correlation."
            )

        else:
            fig_correlation = px.scatter(
                correlation_data,
                x=correlation_data.columns[0],
                y=correlation_data.columns[1],
                labels={
                    correlation_data.columns[0]: x_indicator,
                    correlation_data.columns[1]: y_indicator,
                },
)


            fig_correlation.update_traces(
                marker=dict(
                    size=7,
                    color="#00B8D9",
                    opacity=0.55,
                ),
            )

            fig_correlation.update_layout(
                template=plotly_template,
                height=450,
                paper_bgcolor=paper_color,
                plot_bgcolor=plot_color,
                font=dict(color=text_color),
                margin=dict(l=20, r=20, t=20, b=20),
                showlegend=False,
                xaxis=dict(
                    showgrid=True,
                    gridcolor=grid_color,
                ),
                yaxis=dict(
                    showgrid=True,
                    gridcolor=grid_color,
                ),
            )

            st.plotly_chart(
                fig_correlation,
                use_container_width=True,
            )

            st.markdown("#### Correlation Strength")

            if correlation_value >= 0.7:
                strength = "Strong Positive"
            elif correlation_value >= 0.3:
                strength = "Moderate Positive"
            elif correlation_value > -0.3:
                strength = "Weak"
            elif correlation_value > -0.7:
                strength = "Moderate Negative"
            else:
                strength = "Strong Negative"

            col1, col2, col3 = st.columns(3)

            with col1:
                st.metric(
                    "Pearson Correlation",
                    f"{correlation_value:.3f}",
                )

            with col2:
                st.metric(
                    "Relationship Strength",
                    strength,
                )

            with col3:
                st.metric(
                    "Valid Observations",
                    f"{correlation_result['observations']:,}",
                )

            st.caption(
                "Correlation measures linear association, not causation. "
                "Observations may share territorial and temporal structure."
            )


# ============================================================
# CORRELATION MATRIX
# ============================================================

st.divider()

st.subheader("Correlation Matrix")

st.caption(
    "Explore correlations between all available numeric indicators."
)

try:
    correlation_matrix = get_analysis_correlation_matrix(
        territory=territory,
        start_year=start_year,
        end_year=end_year,
        voltage_level=voltage_level,
        method="pearson",
    )

except Exception as error:
    st.error("Unable to generate the correlation matrix.")
    st.exception(error)
    correlation_matrix = pd.DataFrame()


if correlation_matrix.empty:
    st.info("No correlation matrix is available for these filters.")

else:
    display_names = {
        column: label
        for label, column in available_indicators.items()
    }

    correlation_matrix = correlation_matrix.rename(
        index=display_names,
        columns=display_names,
    )

    fig_matrix = px.imshow(
        correlation_matrix,
        text_auto=".2f",
        color_continuous_scale="RdBu",
        color_continuous_midpoint=0,
        zmin=-1,
        zmax=1,
        aspect="auto",
    )

    fig_matrix.update_layout(
        template=plotly_template,
        height=450,
        paper_bgcolor=paper_color,
        plot_bgcolor=plot_color,
        font=dict(color=text_color),
        coloraxis_colorbar=dict(title="Correlation"),
        margin=dict(l=20, r=20, t=20, b=20),
    )

    st.plotly_chart(
        fig_matrix,
        use_container_width=True,
    )


# ============================================================
# DATA COVERAGE
# ============================================================

st.divider()

st.subheader("Data Coverage")

st.caption(
    "Overview of the observations available for the selected analysis."
)

total_observations = len(analysis_data)

total_territories = (
    analysis_data["territory_code"].nunique()
    if not analysis_data.empty
    else 0
)

total_months = (
    analysis_data["date"].dt.to_period("M").nunique()
    if not analysis_data.empty
    else 0
)

indicator_column = descriptive_result["indicator"]

valid_observations = analysis_data[indicator_column].notna().sum()

data_completeness = (
    valid_observations / total_observations * 100
    if total_observations
    else 0
)

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric("Territories", f"{total_territories:,}")

with col2:
    st.metric("Observations", f"{total_observations:,}")

with col3:
    st.metric("Months Covered", f"{total_months:,}")

with col4:
    st.metric("Data Completeness", f"{data_completeness:.1f}%")


# ============================================================
# EXPORT ANALYSIS
# ============================================================

st.divider()

st.subheader("Export Analysis")

st.caption(
    "Download the data and statistical results."
)

descriptive_export = pd.DataFrame(
    [statistics]
).T.reset_index()

descriptive_export.columns = [
    "Statistic",
    "Value",
]

correlation_export = correlation_matrix

territory_export = analysis_data

col1, col2, col3 = st.columns(3)

with col1:
    st.download_button(
        label="Descriptive Statistics",
        data=descriptive_export.to_csv(
            index=False
        ).encode("utf-8-sig"),
        file_name="descriptive_statistics.csv",
        mime="text/csv",
        use_container_width=True,
    )

with col2:
    st.download_button(
        label="Correlation Matrix",
        data=correlation_export.to_csv().encode("utf-8-sig"),
        file_name="correlation_matrix.csv",
        mime="text/csv",
        use_container_width=True,
        disabled=correlation_export.empty,
    )

with col3:
    st.download_button(
        label="Territorial Data",
        data=territory_export.to_csv(
            index=False
        ).encode("utf-8-sig"),
        file_name="territorial_data.csv",
        mime="text/csv",
        use_container_width=True,
    )


# ============================================================
# STATISTICAL INSIGHTS
# ============================================================

st.divider()

st.subheader("Statistical Insights")

st.caption(
    "Observations derived from the current statistical analysis."
)

col1, col2 = st.columns(2)

with col1:
    mean_value = statistics["mean"]
    median_value = statistics["median"]

    if mean_value > median_value:
        distribution_message = (
            "The mean is higher than the median, suggesting "
            "a distribution with a longer upper tail."
        )
    elif mean_value < median_value:
        distribution_message = (
            "The mean is lower than the median, suggesting "
            "a distribution with a longer lower tail."
        )
    else:
        distribution_message = (
            "The mean and median are approximately equal."
        )

    st.info(
        f"**Distribution**\n\n{distribution_message}"
    )

with col2:
    if trend_data.empty or len(trend_data) < 2:
        trend_message = (
            "There are insufficient temporal observations "
            "to evaluate the trend."
        )
    else:
        first_value = trend_data.iloc[0][indicator_column]
        last_value = trend_data.iloc[-1][indicator_column]

        if first_value == 0:
            trend_message = (
                "The initial aggregated value is zero. "
                "Percentage variation cannot be calculated."
            )
        else:
            variation = (
                (last_value - first_value)
                / abs(first_value)
            ) * 100

            direction = (
                "increased"
                if variation > 0
                else "decreased"
                if variation < 0
                else "remained stable"
            )

            trend_message = (
                f"The aggregated indicator {direction} by "
                f"{abs(variation):.2f}% between the first "
                f"and last observed months."
            )

    st.info(
        f"**Temporal Evolution**\n\n{trend_message}"
    )


with st.expander("Data provenance and limitations"):
    st.write(
        "- Primary source: integrated territorial dataset."
    )
    st.write(
        "- Observations retain their original territorial, "
        "temporal and voltage-level granularity."
    )
    st.write(
        "- Missing values are excluded from the relevant "
        "statistical calculations. No imputation is performed."
    )
    st.write(
        "- Correlations describe associations between available "
        "records and should not be interpreted as causal effects."
    )
    st.write(
        "- Aggregated monthly trends use the sum of available "
        "records for each month."
    )
