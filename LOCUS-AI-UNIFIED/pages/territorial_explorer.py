
from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from application.data_service import get_integrated_dataset
from application.indicator_service import (
    get_available_indicators,
    get_indicator_by_territory,
)


# =========================================================
# PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="Territorial Explorer",
    page_icon="🌍",
    layout="wide",
)

dark_mode = st.session_state.get("dark_mode", False)

plotly_template = "plotly_dark" if dark_mode else "plotly_white"
grid_color = "#344454" if dark_mode else "#E2E8F0"
text_color = "#E2E8F0" if dark_mode else "#263746"
paper_color = "#1B2732" if dark_mode else "#FFFFFF"
plot_color = "#1B2732" if dark_mode else "#FFFFFF"


LEVELS = {
    "Municipality": "municipality",
    "District": "district",
    "Parish": "parish",
}


# =========================================================
# CHART THEME
# =========================================================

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
# DATA LOADING
# =========================================================

@st.cache_data(show_spinner=False)
def load_explorer_data():
    dataset = get_integrated_dataset()
    indicators = get_available_indicators()

    return dataset, indicators


@st.cache_data(show_spinner=False)
def load_territorial_indicator(
    indicator: str,
    level: str,
    start_date: str,
    end_date: str,
):
    return get_indicator_by_territory(
        indicator=indicator,
        level=level,
        start_date=start_date,
        end_date=end_date,
    )


def load_context_data(
    indicator_keys: list[str],
    level: str,
    start_date: str,
    end_date: str,
) -> pd.DataFrame:

    result = None

    for indicator in indicator_keys:
        try:
            data = load_territorial_indicator(
                indicator,
                level,
                start_date,
                end_date,
            )

        except (ValueError, KeyError, FileNotFoundError):
            continue

        if data.empty or "value" not in data.columns:
            continue

        data = data[
            ["territory_code", "territory_name", "value"]
        ].copy()

        data = data.rename(
            columns={"value": indicator}
        )

        if result is None:
            result = data
        else:
            result = result.merge(
                data[["territory_code", indicator]],
                on="territory_code",
                how="outer",
            )

    if result is None:
        return pd.DataFrame(
            columns=[
                "territory_code",
                "territory_name",
                *indicator_keys,
            ]
        )

    # Ensure all requested indicator columns exist,
    # even when an indicator has no available values.
    for indicator in indicator_keys:
        if indicator not in result.columns:
            result[indicator] = pd.NA

    result["territory_name"] = (
        result["territory_name"].fillna(
            result["territory_code"]
        )
    )

    return result.sort_values(
        "territory_name"
    ).reset_index(drop=True)

def format_value(value, unit: str) -> str:
    if pd.isna(value):
        return "N/A"

    return f"{value:,.2f} {unit}".replace(",", " ")


# =========================================================
# LOAD DATA
# =========================================================

try:
    dataset, available_indicators = load_explorer_data()

except Exception as error:
    st.error("Could not load the integrated territorial dataset.")
    st.exception(error)
    st.stop()


if dataset.empty or available_indicators.empty:
    st.warning("No usable data is currently available.")
    st.stop()


available_indicators = available_indicators.copy()

indicator_labels = {
    row["label"]: row["key"]
    for _, row in available_indicators.iterrows()
}

indicator_definitions = {
    row["key"]: {
        "label": row["label"],
        "unit": row["unit"],
        "coverage": row["coverage_percent"],
        "column": row["column"],
    }
    for _, row in available_indicators.iterrows()
}

indicator_names = list(indicator_labels.keys())

default_indicators = [
    label
    for label in ["Consumo energético"]
    if label in indicator_names
]

if not default_indicators:
    default_indicators = indicator_names[:1]


available_years = sorted(
    dataset["date"].dropna().dt.year.unique().tolist()
)

if not available_years:
    st.warning("No valid dates were found in the dataset.")
    st.stop()


# =========================================================
# PAGE HEADER
# =========================================================

st.title("Territorial Explorer")

st.caption(
    "Territorial Intelligence Workspace | "
    "Explore, investigate and understand territorial patterns."
)

st.divider()


# =========================================================
# TERRITORIAL CONTEXT
# =========================================================

st.subheader("Territorial Context")

st.caption(
    "Define the geographical and analytical context of your investigation."
)

with st.container(border=True):

    col1, col2, col3 = st.columns(3)

    with col1:
        territorial_level_label = st.selectbox(
            "Territorial Level",
            list(LEVELS.keys()),
            key="explorer_level",
        )

    territorial_level = LEVELS[territorial_level_label]

    with col2:
        selected_year = st.selectbox(
            "Reference Year",
            available_years,
            index=len(available_years) - 1,
            key="explorer_year",
        )

    start_date = f"{selected_year}-01-01"
    end_date = f"{selected_year}-12-31"

    with col3:
        selected_indicators = st.multiselect(
            "Indicators to Explore",
            indicator_names,
            default=default_indicators,
            key="explorer_indicators",
        )

    if not selected_indicators:
        st.warning("Select at least one indicator to continue.")
        st.stop()

    main_indicator_label = st.selectbox(
        "Primary Indicator",
        selected_indicators,
        key="explorer_main_indicator",
    )

    main_indicator = indicator_labels[main_indicator_label]


# =========================================================
# TERRITORIAL DATA
# =========================================================

selected_indicator_keys = [
    indicator_labels[label]
    for label in selected_indicators
]

try:
    territorial_data = load_context_data(
        indicator_keys=selected_indicator_keys,
        level=territorial_level,
        start_date=start_date,
        end_date=end_date,
    )

except Exception as error:
    st.error("Could not retrieve territorial indicator data.")
    st.exception(error)
    st.stop()


if territorial_data.empty:
    st.warning(
        "No territorial records were found for the selected "
        "year, level and indicators."
    )
    st.stop()


territorial_data = territorial_data.dropna(
    subset=selected_indicator_keys,
    how="all",
)


if territorial_data.empty:
    st.warning(
        "The selected indicators do not contain valid values "
        "for this territorial context."
    )
    st.stop()


territory_options = {
    "All Territories": None,
}

for _, row in territorial_data.iterrows():
    display_name = (
        f"{row['territory_name']} ({row['territory_code']})"
    )
    territory_options[display_name] = row["territory_code"]


selected_territory_label = st.selectbox(
    "Territory",
    list(territory_options.keys()),
    key="explorer_territory",
)

selected_territory_code = territory_options[
    selected_territory_label
]

if selected_territory_code is None:
    context_data = territorial_data.copy()
else:
    context_data = territorial_data.loc[
        territorial_data["territory_code"]
        == selected_territory_code
    ].copy()


# =========================================================
# DATA AVAILABILITY
# =========================================================

st.info(
    f"Connected dataset: {dataset['date'].min():%d/%m/%Y} "
    f"to {dataset['date'].max():%d/%m/%Y}. "
    f"Showing records for {selected_year}."
)


# =========================================================
# WORKSPACE OVERVIEW
# =========================================================

st.divider()

st.subheader("Workspace Overview")

st.caption(
    "A summary of the current territorial investigation."
)

territory_count = context_data["territory_code"].nunique()

main_definition = indicator_definitions[main_indicator]

main_values = pd.to_numeric(
    context_data[main_indicator],
    errors="coerce",
).dropna()

total_value = main_values.sum() if not main_values.empty else None
average_value = main_values.mean() if not main_values.empty else None

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric(
        "Territories in Scope",
        territory_count,
    )

with col2:
    st.metric(
        "Total Value",
        format_value(total_value, main_definition["unit"]),
    )

with col3:
    st.metric(
        "Average Value",
        format_value(average_value, main_definition["unit"]),
    )

with col4:
    st.metric(
        "Indicators Selected",
        len(selected_indicator_keys),
    )


# =========================================================
# GEOGRAPHIC EXPLORATION
# =========================================================

st.divider()

st.subheader("Geographic Exploration")

st.caption(
    "Explore the spatial context of the selected territory."
)

map_col, context_col = st.columns([1.8, 1])

with map_col:
    st.markdown("**Territorial Map**")

    st.info(
        "Geospatial integration is pending. Official CAOP "
        "geometries have not yet been connected to this page."
    )

    st.markdown(
        """
        Planned capabilities:

        - Official administrative boundaries.
        - Territorial choropleth visualisations.
        - Indicator-based geographical comparisons.
        - Interactive territorial selection.
        """
    )

with context_col:
    st.markdown("**Territorial Context**")

    st.markdown(
        f"**{territorial_level_label}**"
    )

    if selected_territory_code is None:
        st.write(
            "All territories available at the selected "
            "administrative level."
        )
    else:
        selected_row = context_data.iloc[0]

        st.write(
            f"Selected territory: **{selected_row['territory_name']}**"
        )

        st.caption(
            f"Administrative code: {selected_territory_code}"
        )

    st.divider()

    st.markdown("**Geographic Data Status**")
    st.caption("Territorial codes: available")
    st.caption("Official boundaries: pending CAOP integration")


# =========================================================
# INDICATOR EXPLORATION
# =========================================================

st.divider()

st.subheader("Indicator Exploration")

st.caption(
    "Investigate the distribution of available indicators "
    "across the selected territories."
)

if selected_territory_code is not None:
    st.info(
        "A single territory is selected. Select 'All Territories' "
        "to compare the distribution across the administrative level."
    )

for indicator_label in selected_indicators:

    indicator_key = indicator_labels[indicator_label]
    definition = indicator_definitions[indicator_key]

    indicator_data = context_data[
        ["territory_name", "territory_code", indicator_key]
    ].dropna(
        subset=[indicator_key]
    ).copy()

    if indicator_data.empty:
        st.info(
            f"No values available for {indicator_label}."
        )
        continue

    indicator_data = indicator_data.sort_values(
        indicator_key,
        ascending=False,
    )

    fig = px.bar(
        indicator_data.head(20),
        x="territory_name",
        y=indicator_key,
        title=indicator_label,
        labels={
            "territory_name": territorial_level_label,
            indicator_key: definition["unit"],
        },
    )

    fig.update_layout(
        xaxis_title=territorial_level_label,
        yaxis_title=definition["unit"],
    )

    apply_chart_theme(fig)

    st.plotly_chart(
        fig,
        use_container_width=True,
    )


# =========================================================
# ANALYTICAL RESULTS
# =========================================================

st.divider()

st.subheader("Analytical Results")

st.caption(
    "Consult outputs produced by the platform's analytical modules."
)

analysis_col, clustering_col = st.columns(2)

with analysis_col:
    with st.container(border=True):
        st.markdown("**Statistical Analysis**")

        st.write(
            "Explore statistical findings associated with "
            "the selected territorial context."
        )

        st.caption("Integration status: pending")

        st.info(
            "Descriptive statistics, correlations and other "
            "analytical outputs will be connected when the "
            "analytics service is integrated."
        )

with clustering_col:
    with st.container(border=True):
        st.markdown("**Clustering Results**")

        st.write(
            "Consult territorial groups identified by "
            "the platform's clustering module."
        )

        st.caption("Integration status: pending")

        st.info(
            "Cluster assignments and territorial profiles "
            "will be displayed when clustering results "
            "are available."
        )


# =========================================================
# TERRITORIAL INVESTIGATION
# =========================================================

st.divider()

st.subheader("Territorial Investigation")

st.caption(
    "Identify territories with the highest and lowest "
    "values for the selected indicator."
)

ranking_data = context_data[
    ["territory_code", "territory_name", main_indicator]
].dropna(
    subset=[main_indicator]
).copy()

ranking_data = ranking_data.sort_values(
    main_indicator,
    ascending=False,
).reset_index(drop=True)

if ranking_data.empty:
    st.info("No ranking data is available.")
else:
    ranking_data.index = ranking_data.index + 1
    ranking_data.index.name = "Rank"

    ranking_display = ranking_data.rename(
        columns={
            "territory_code": "Territorial Code",
            "territory_name": "Territory",
            main_indicator: main_indicator_label,
        }
    )

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**Highest Indicator Values**")

        st.dataframe(
            ranking_display.head(5),
            use_container_width=True,
        )

    with col2:
        st.markdown("**Lowest Indicator Values**")

        st.dataframe(
            ranking_display.tail(5).sort_values(
                main_indicator_label,
                ascending=True,
            ),
            use_container_width=True,
        )

    st.caption(
        "Rankings are descriptive only. Higher values do not "
        "necessarily indicate better or worse territorial performance."
    )


# =========================================================
# EVIDENCE AND EXPORT
# =========================================================

st.divider()

st.subheader("Evidence & Export")

st.caption(
    "Prepare the selected territorial data for further analysis."
)

export_data = context_data.copy()

export_data.insert(
    1,
    "Territorial Level",
    territorial_level_label,
)

export_data.insert(
    2,
    "Reference Year",
    selected_year,
)

export_data = export_data.rename(
    columns={
        "territory_code": "Territorial Code",
        "territory_name": "Territory",
    }
)

col1, col2 = st.columns(2)

with col1:
    st.metric(
        "Territories Included",
        len(export_data),
    )

with col2:
    st.metric(
        "Indicators Available",
        len(selected_indicator_keys),
    )

st.dataframe(
    export_data,
    use_container_width=True,
    hide_index=True,
)

st.download_button(
    label="Export Territorial Evidence",
    data=export_data.to_csv(
        index=False
    ).encode("utf-8-sig"),
    file_name=(
        f"locus_ai_territorial_evidence_"
        f"{selected_year}_{territorial_level}.csv"
    ),
    mime="text/csv",
)


# =========================================================
# DATA PROVENANCE
# =========================================================

with st.expander("Data Provenance & Limitations"):
    st.markdown(
        f"""
        **Current data status**

        - Energy and auxiliary indicators: integrated dataset.
        - Territorial aggregation: application indicator service.
        - Administrative names: CAOP 2025 references where available.
        - Reference year: {selected_year}.
        - Geographic boundaries: integration pending.
        - Statistical analysis: integration pending.
        - Clustering results: integration pending.

        **Important limitations**

        - Only indicators available in the integrated dataset are shown.
        - Missing values are not replaced with synthetic measurements.
        - Territorial coverage may vary between indicators.
        - NUTS II and NUTS III levels are not yet supported by the
          current territorial application service.
        - Rankings are descriptive and do not establish causality
          or territorial performance.

        **Architecture**

        This page consumes processed data through the application
        services layer. Data acquisition, transformations and
        analytical calculations remain outside the Streamlit page.
        """
    )
