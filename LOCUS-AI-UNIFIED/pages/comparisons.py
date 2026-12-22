
import streamlit as st
import pandas as pd
import plotly.express as px

from application.data_service import get_integrated_dataset
from application.indicator_service import (
    get_available_indicators,
    get_indicator_by_territory,
)


# =========================================================
# THEME CONFIGURATION
# =========================================================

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


def apply_chart_theme(fig):
    fig.update_layout(
        template=plotly_template,
        paper_bgcolor=paper_color,
        plot_bgcolor=plot_color,
        font_color=text_color,
        margin=dict(l=20, r=20, t=40, b=20),
    )
    fig.update_xaxes(gridcolor=grid_color)
    fig.update_yaxes(gridcolor=grid_color)
    return fig


# =========================================================
# DATA
# =========================================================

@st.cache_data(show_spinner="Loading comparison data...")
def load_base_data():
    dataset = get_integrated_dataset()

    dataset["date"] = pd.to_datetime(
        dataset["date"],
        errors="coerce",
    )

    dataset = dataset.dropna(subset=["date"])

    return dataset


@st.cache_data(show_spinner="Loading available indicators...")
def load_indicators():
    return get_available_indicators()


@st.cache_data(show_spinner="Preparing territorial comparison...")
def load_territorial_indicator(
    indicator,
    level,
    start_date,
    end_date,
):
    return get_indicator_by_territory(
        indicator=indicator,
        level=level,
        start_date=start_date,
        end_date=end_date,
    )


def get_indicator_metadata(indicator_key, indicators_df):
    match = indicators_df.loc[
        indicators_df["key"] == indicator_key
    ]

    if match.empty:
        return {
            "label": indicator_key,
            "unit": "",
        }

    row = match.iloc[0]

    return {
        "label": row["label"],
        "unit": row["unit"],
    }


def get_period_data(
    indicator,
    level,
    start_year,
    end_year,
):
    return load_territorial_indicator(
        indicator,
        level,
        f"{start_year}-01-01",
        f"{end_year}-12-31",
    )


def get_territory_options(indicator, level, year):
    data = get_period_data(
        indicator,
        level,
        year,
        year,
    )

    if data.empty:
        return pd.DataFrame(
            columns=["territory_code", "territory_name"]
        )

    return (
        data[
            ["territory_code", "territory_name"]
        ]
        .dropna(subset=["territory_name"])
        .drop_duplicates("territory_code")
        .sort_values("territory_name")
        .reset_index(drop=True)
    )


def get_territory_value(
    indicator,
    level,
    start_year,
    end_year,
    territory_code=None,
):
    data = get_period_data(
        indicator,
        level,
        start_year,
        end_year,
    )

    if territory_code is not None:
        data = data.loc[
            data["territory_code"] == territory_code
        ]

    if data.empty:
        return None

    values = pd.to_numeric(
        data["value"],
        errors="coerce",
    ).dropna()

    if values.empty:
        return None

    return float(values.sum())


# =========================================================
# PAGE HEADER
# =========================================================

st.title("Comparisons")

st.caption(
    "Compare territorial indicators and explore "
    "differences across regions and time periods."
)

st.divider()


# =========================================================
# LOAD DATA
# =========================================================

try:
    base_data = load_base_data()
    indicators_df = load_indicators()

except Exception as error:
    st.error("Unable to load the data required for comparisons.")
    st.caption(str(error))
    st.stop()


if base_data.empty or indicators_df.empty:
    st.warning("No data is currently available for comparisons.")
    st.stop()


available_years = sorted(
    base_data["date"].dt.year.dropna().unique().tolist()
)

indicator_options = indicators_df["key"].tolist()

indicator_labels = {
    row["key"]: row["label"]
    for _, row in indicators_df.iterrows()
}

if not available_years or not indicator_options:
    st.warning("There are no valid years or indicators available.")
    st.stop()


latest_year = max(available_years)
earliest_year = min(available_years)

territorial_levels = {
    "Parish": "parish",
    "Municipality": "municipality",
    "District": "district",
}


# =========================================================
# COMPARISON CONFIGURATION
# =========================================================

st.subheader("Comparison Configuration")
st.caption("Define the parameters for your comparison.")

comparison_type = st.selectbox(
    "Comparison Type",
    [
        "Territory Comparison",
        "Indicator Comparison",
        "Time Period Comparison",
    ],
)

territorial_level_label = st.selectbox(
    "Territorial Level",
    list(territorial_levels.keys()),
)

territorial_level = territorial_levels[
    territorial_level_label
]


if comparison_type == "Territory Comparison":

    indicator = st.selectbox(
        "Indicator",
        indicator_options,
        format_func=lambda key: indicator_labels[key],
    )

    reference_year = st.selectbox(
        "Reference Year",
        available_years,
        index=len(available_years) - 1,
    )

    territory_options = get_territory_options(
        indicator,
        territorial_level,
        reference_year,
    )

    if territory_options.empty:
        st.warning(
            "No territories have data for this indicator and year."
        )
        st.stop()

    territory_lookup = dict(
        zip(
            territory_options["territory_name"],
            territory_options["territory_code"],
        )
    )

    selected_names = st.multiselect(
        "Select Territories to Compare",
        options=list(territory_lookup.keys()),
        default=list(territory_lookup.keys())[:2],
    )

    selected_codes = [
        territory_lookup[name]
        for name in selected_names
    ]


elif comparison_type == "Indicator Comparison":

    reference_indicator = st.selectbox(
        "Reference Indicator",
        indicator_options,
        format_func=lambda key: indicator_labels[key],
    )

    reference_year = st.selectbox(
        "Reference Year",
        available_years,
        index=len(available_years) - 1,
    )

    territory_options = get_territory_options(
        reference_indicator,
        territorial_level,
        reference_year,
    )

    territory_lookup = dict(
        zip(
            territory_options["territory_name"],
            territory_options["territory_code"],
        )
    )

    territory_names = [
        "All Territories"
    ] + list(territory_lookup.keys())

    selected_territory_name = st.selectbox(
        "Territory",
        territory_names,
    )

    selected_indicators = st.multiselect(
        "Select Indicators to Compare",
        options=indicator_options,
        default=indicator_options[:2],
        format_func=lambda key: indicator_labels[key],
    )

    selected_territory_code = (
        territory_lookup.get(selected_territory_name)
        if selected_territory_name != "All Territories"
        else None
    )


else:

    indicator = st.selectbox(
        "Indicator",
        indicator_options,
        format_func=lambda key: indicator_labels[key],
    )

    territory_options = get_territory_options(
        indicator,
        territorial_level,
        latest_year,
    )

    territory_lookup = dict(
        zip(
            territory_options["territory_name"],
            territory_options["territory_code"],
        )
    )

    territory_names = [
        "All Territories"
    ] + list(territory_lookup.keys())

    selected_territory_name = st.selectbox(
        "Territory",
        territory_names,
    )

    selected_territory_code = (
        territory_lookup.get(selected_territory_name)
        if selected_territory_name != "All Territories"
        else None
    )

    col1, col2 = st.columns(2)

    with col1:
        start_year = st.selectbox(
            "First Period",
            available_years,
            index=0,
        )

    with col2:
        end_year = st.selectbox(
            "Second Period",
            available_years,
            index=len(available_years) - 1,
        )

    if start_year >= end_year:
        st.error(
            "The second period must be later than the first."
        )


# =========================================================
# COMPARISON DATA
# =========================================================

comparison_data = pd.DataFrame()
export_data = pd.DataFrame()

if comparison_type == "Territory Comparison":

    if selected_codes:
        comparison_data = get_period_data(
            indicator,
            territorial_level,
            reference_year,
            reference_year,
        )

        comparison_data = comparison_data.loc[
            comparison_data["territory_code"].isin(
                selected_codes
            )
        ].copy()

        comparison_data = comparison_data.rename(
            columns={
                "territory_name": "Territory",
                "value": "Value",
            }
        )

        export_data = comparison_data[
            [
                "territory_code",
                "Territory",
                "Value",
                "unit",
                "coverage_percent",
            ]
        ].copy()


elif comparison_type == "Indicator Comparison":

    records = []

    for indicator_key in selected_indicators:

        value = get_territory_value(
            indicator=indicator_key,
            level=territorial_level,
            start_year=reference_year,
            end_year=reference_year,
            territory_code=selected_territory_code,
        )

        metadata = get_indicator_metadata(
            indicator_key,
            indicators_df,
        )

        records.append({
            "Indicator": metadata["label"],
            "Value": value,
            "Unit": metadata["unit"],
            "Indicator Key": indicator_key,
        })

    comparison_data = pd.DataFrame(records)
    export_data = comparison_data.copy()


else:

    if start_year < end_year:

        first_value = get_territory_value(
            indicator=indicator,
            level=territorial_level,
            start_year=start_year,
            end_year=start_year,
            territory_code=selected_territory_code,
        )

        second_value = get_territory_value(
            indicator=indicator,
            level=territorial_level,
            start_year=end_year,
            end_year=end_year,
            territory_code=selected_territory_code,
        )

        comparison_data = pd.DataFrame([
            {
                "Year": start_year,
                "Value": first_value,
            },
            {
                "Year": end_year,
                "Value": second_value,
            },
        ])

        export_data = comparison_data.copy()


# =========================================================
# COMPARISON OVERVIEW
# =========================================================

st.divider()

st.subheader("Comparison Overview")
st.caption("Summary of the selected comparison.")


if comparison_type == "Territory Comparison":

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric(
            "Territories Selected",
            len(selected_codes),
        )

    with col2:
        st.metric(
            "Indicator",
            indicator_labels[indicator],
        )

    with col3:
        st.metric(
            "Reference Year",
            reference_year,
        )


elif comparison_type == "Indicator Comparison":

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric(
            "Indicators Selected",
            len(selected_indicators),
        )

    with col2:
        st.metric(
            "Territory",
            selected_territory_name,
        )

    with col3:
        st.metric(
            "Reference Year",
            reference_year,
        )


else:

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric(
            "Indicator",
            indicator_labels[indicator],
        )

    with col2:
        st.metric(
            "First Period",
            start_year,
        )

    with col3:
        st.metric(
            "Second Period",
            end_year,
        )


# =========================================================
# VISUAL COMPARISON
# =========================================================

st.divider()

st.subheader("Visual Comparison")
st.caption(
    "Visualise differences across the selected comparison."
)


if comparison_type == "Territory Comparison":

    if comparison_data.empty:
        st.info(
            "No data is available for the selected territories."
        )

    else:

        fig_comparison = px.bar(
            comparison_data,
            x="Territory",
            y="Value",
            color="Territory",
            text_auto=".2s",
            hover_data=[
                "territory_code",
                "coverage_percent",
            ],
        )

        fig_comparison.update_layout(
            xaxis_title="Territory",
            yaxis_title=indicator_labels[indicator],
            showlegend=False,
        )

        apply_chart_theme(fig_comparison)

        st.plotly_chart(
            fig_comparison,
            use_container_width=True,
        )


elif comparison_type == "Indicator Comparison":

    valid_data = comparison_data.dropna(
        subset=["Value"]
    ) if not comparison_data.empty else pd.DataFrame()

    if valid_data.empty:
        st.info(
            "No valid values are available for the selected indicators."
        )

    else:

        fig_comparison = px.bar(
            valid_data,
            x="Indicator",
            y="Value",
            color="Indicator",
            text_auto=".2s",
        )

        fig_comparison.update_layout(
            xaxis_title="Indicator",
            yaxis_title="Value",
            showlegend=False,
        )

        apply_chart_theme(fig_comparison)

        st.plotly_chart(
            fig_comparison,
            use_container_width=True,
        )

        st.caption(
            "Note: indicators may use different units and scales. "
            "Their absolute values should not be interpreted as "
            "directly equivalent measurements."
        )


else:

    if start_year < end_year:

        valid_data = comparison_data.dropna(
            subset=["Value"]
        )

        if valid_data.empty:
            st.info(
                "No valid data is available for the selected periods."
            )

        else:

            fig_comparison = px.bar(
                valid_data,
                x="Year",
                y="Value",
                color="Year",
                text_auto=".2s",
                barmode="group",
            )

            fig_comparison.update_layout(
                xaxis_title="Year",
                yaxis_title=indicator_labels[indicator],
                showlegend=False,
            )

            apply_chart_theme(fig_comparison)

            st.plotly_chart(
                fig_comparison,
                use_container_width=True,
            )


# =========================================================
# GEOGRAPHICAL COMPARISON
# =========================================================

st.divider()

st.subheader("Geographical Comparison")

st.caption(
    "Explore the spatial distribution of the selected indicators."
)

col1, col2 = st.columns(2)

with col1:
    st.markdown("**Comparison A**")
    st.info(
        "Geographical visualisation will be available "
        "once territorial boundary integration is completed."
    )

with col2:
    st.markdown("**Comparison B**")
    st.info(
        "The second geographical view will allow spatial "
        "differences between territories or indicators to be explored."
    )


# =========================================================
# COMPARISON INSIGHTS
# =========================================================

st.divider()

st.subheader("Comparison Insights")
st.caption("Key observations from the selected comparison.")


if comparison_type == "Territory Comparison":

    valid_data = comparison_data.dropna(
        subset=["Value"]
    ) if not comparison_data.empty else pd.DataFrame()

    if valid_data.empty:
        st.info(
            "Select territories with available data to generate insights."
        )

    else:

        highest = valid_data.loc[
            valid_data["Value"].idxmax()
        ]

        lowest = valid_data.loc[
            valid_data["Value"].idxmin()
        ]

        st.info(
            f"**{highest['Territory']}** has the highest "
            f"{indicator_labels[indicator]} value "
            f"({highest['Value']:,.2f}), while "
            f"**{lowest['Territory']}** has the lowest "
            f"({lowest['Value']:,.2f})."
        )


elif comparison_type == "Indicator Comparison":

    valid_data = comparison_data.dropna(
        subset=["Value"]
    ) if not comparison_data.empty else pd.DataFrame()

    if valid_data.empty:
        st.info(
            "Select indicators with available data to generate insights."
        )

    else:

        highest = valid_data.loc[
            valid_data["Value"].idxmax()
        ]

        st.info(
            f"The highest recorded value is for "
            f"**{highest['Indicator']}** "
            f"({highest['Value']:,.2f} {highest['Unit']}). "
            "Remember that indicators may have different units."
        )


else:

    valid_data = comparison_data.dropna(
        subset=["Value"]
    ) if not comparison_data.empty else pd.DataFrame()

    if len(valid_data) == 2:

        first_value = valid_data.iloc[0]["Value"]
        second_value = valid_data.iloc[1]["Value"]

        variation = (
            (second_value - first_value) / abs(first_value) * 100
            if first_value != 0
            else None
        )

        if variation is None:
            variation_text = "Percentage variation cannot be calculated."
        else:
            direction = (
                "increased"
                if variation > 0
                else "decreased"
                if variation < 0
                else "remained unchanged"
            )

            variation_text = (
                f"The indicator {direction} by "
                f"{abs(variation):.2f}% between "
                f"{start_year} and {end_year}."
            )

        st.info(variation_text)

    else:
        st.info(
            "Insufficient data to calculate the variation between periods."
        )


# =========================================================
# EXPORT COMPARISON
# =========================================================

st.divider()

st.subheader("Export Comparison")
st.caption(
    "Download the data used in the current comparison."
)


if export_data.empty:

    st.info(
        "There is no comparison data available to export."
    )

else:

    st.download_button(
        label="Download Comparison Data",
        data=export_data.to_csv(
            index=False
        ).encode("utf-8-sig"),
        file_name="locus_ai_comparison.csv",
        mime="text/csv",
    )


# =========================================================
# DATA PROVENANCE
# =========================================================

st.divider()

with st.expander("Data Sources & Limitations"):

    st.markdown(
        """
        **Current data integration**

        - Comparisons use the integrated E-REDES dataset.
        - Territorial aggregation uses the CAOP 2025 reference.
        - Available indicators and their units are obtained
          from the application indicator service.
        - Missing indicator values are not replaced with
          synthetic values.

        **Current limitations**

        - Geographical comparison views are pending boundary integration.
        - Indicators may have different units and scales.
        - The available temporal coverage depends on the integrated dataset.
        - Some indicators may have incomplete territorial coverage.

        **Architecture**

        The page consumes processed data through the application
        services layer. Data acquisition and analytical processing
        remain outside the Streamlit interface.
        """
    )
