
import streamlit as st
import pandas as pd
import plotly.express as px

from application.data_service import get_integrated_dataset
from application.indicator_service import (
    get_available_indicators,
    get_indicator_summary,
    get_indicator_timeseries,
    get_indicator_by_territory,
)


# =========================================
# THEME
# =========================================

dark_mode = st.session_state.get("dark_mode", False)

if dark_mode:
    plotly_template = "plotly_dark"
    grid_color = "#344454"
    text_color = "#E2E8F0"
    paper_color = "#1B2732"
    plot_color = "#1B2732"
    fill_color = "rgba(0, 184, 217, 0.20)"
else:
    plotly_template = "plotly_white"
    grid_color = "#E2E8F0"
    text_color = "#263746"
    paper_color = "#FFFFFF"
    plot_color = "#FFFFFF"
    fill_color = "rgba(0, 184, 217, 0.12)"


# =========================================
# DATA
# =========================================

st.title("Dashboard")
st.caption(
    "Territorial Intelligence | "
    "Energy consumption and territorial indicators"
)

st.divider()


@st.cache_data(show_spinner=False)
def load_dashboard_data():
    dataset = get_integrated_dataset()
    indicators = get_available_indicators()

    consumption_summary = get_indicator_summary("consumption")

    timeseries = get_indicator_timeseries(
        indicator="consumption",
        frequency="month",
    )

    territorial_data = get_indicator_by_territory(
        indicator="consumption",
        level="municipality",
    )

    return (
        dataset,
        indicators,
        consumption_summary,
        timeseries,
        territorial_data,
    )


try:
    with st.spinner("Loading territorial data..."):
        (
            dataset,
            indicators,
            consumption_summary,
            timeseries,
            territorial_data,
        ) = load_dashboard_data()

except Exception as error:
    st.error("Unable to load Dashboard data.")
    st.exception(error)
    st.stop()


# =========================================
# KEY METRICS
# =========================================

st.subheader("Key Metrics")

col1, col2, col3 = st.columns(3)

total_consumption = consumption_summary["total"] or 0
total_territories = dataset.loc[
    dataset["territory_code"].str.fullmatch(r"[A-Z0-9]{6}", na=False),
    "territory_code",
].nunique()

available_indicators = int(
    (indicators["available_values"] > 0).sum()
)

with col1:
    st.metric(
        label="Energy Consumption",
        value=f"{total_consumption / 1e9:,.2f} TWh",
        help="Total recorded energy consumption in the integrated dataset.",
    )

with col2:
    st.metric(
        label="Territories Analysed",
        value=f"{total_territories:,}",
        help="Unique parish codes with records in the integrated dataset.",
    )

with col3:
    st.metric(
        label="Available Indicators",
        value=str(available_indicators),
        help="Indicators with at least one available observation.",
    )


# =========================================
# ENERGY OVERVIEW
# =========================================

st.divider()

st.subheader("Energy Overview")
st.caption("Monthly electricity consumption overview.")

if timeseries.empty:
    st.info("No monthly consumption data available.")

else:
    chart_data = timeseries.copy()
    chart_data["Consumption (TWh)"] = chart_data["value"] / 1e9

    fig = px.area(
        chart_data,
        x="date",
        y="Consumption (TWh)",
        markers=True,
    )

    fig.update_traces(
        line_color="#00B8D9",
        fillcolor=fill_color,
    )

    fig.update_layout(
        template=plotly_template,
        height=350,
        margin=dict(l=20, r=20, t=20, b=20),
        showlegend=False,
        paper_bgcolor=paper_color,
        plot_bgcolor=plot_color,
        font=dict(color=text_color),
        xaxis=dict(
            showgrid=False,
            title=None,
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor=grid_color,
            title=None,
            zeroline=False,
        ),
    )

    st.plotly_chart(
        fig,
        use_container_width=True,
    )


# =========================================
# TERRITORIAL OVERVIEW
# =========================================

st.divider()

st.subheader("Territorial Overview")
st.caption("Explore and compare energy consumption across territories.")

col1, col2 = st.columns([1.5, 1])

with col1:
    st.markdown("#### Energy Consumption by Territory")

    if territorial_data.empty:
        st.info("No territorial data available.")

    else:
        chart_territories = territorial_data.dropna(
            subset=["value", "territory_name"]
        ).head(5).copy()

        chart_territories["Consumption (TWh)"] = (
            chart_territories["value"] / 1e9
        )

        fig_territory = px.bar(
            chart_territories,
            x="Consumption (TWh)",
            y="territory_name",
            orientation="h",
            labels={
                "territory_name": "",
                "Consumption (TWh)": "Consumption (TWh)",
            },
        )

        fig_territory.update_traces(
            marker_color="#00B8D9",
        )

        fig_territory.update_layout(
            template=plotly_template,
            height=350,
            margin=dict(l=10, r=20, t=20, b=20),
            showlegend=False,
            paper_bgcolor=paper_color,
            plot_bgcolor=plot_color,
            font=dict(color=text_color),
            yaxis=dict(autorange="reversed"),
            xaxis=dict(
                showgrid=True,
                gridcolor=grid_color,
            ),
        )

        st.plotly_chart(
            fig_territory,
            use_container_width=True,
        )

with col2:
    st.markdown("#### Geographic Distribution")

    with st.container(border=True):
        st.markdown(
            """
            <div style="
                height: 290px;
                display: flex;
                flex-direction: column;
                align-items: center;
                justify-content: center;
                color: #718096;
                text-align: center;
            ">
                <div style="font-size: 3rem;">🗺️</div>
                <div style="font-weight: 600;">
                    Territorial Map
                </div>
                <div style="font-size: 0.85rem;">
                    Geospatial integration pending
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


# =========================================
# DATA & PLATFORM STATUS
# =========================================

st.divider()

st.subheader("Data & Platform Status")
st.caption("Current status of the integrated dataset and indicators.")

col1, col2 = st.columns(2)

with col1:
    st.markdown("#### Integrated Dataset")

    with st.container(border=True):
        st.markdown("**Energy Dataset**")

        st.metric(
            "Records",
            f"{len(dataset):,}",
        )

        st.caption(
            f"Period: {dataset['date'].min():%Y-%m} "
            f"to {dataset['date'].max():%Y-%m}"
        )

        st.success("Dataset loaded successfully.")

with col2:
    st.markdown("#### Indicator Coverage")

    with st.container(border=True):
        if indicators.empty:
            st.warning("No indicator information available.")

        else:
            coverage_data = indicators[
                ["label", "coverage_percent"]
            ].copy()

            coverage_data = coverage_data.rename(
                columns={
                    "label": "Indicator",
                    "coverage_percent": "Coverage (%)",
                }
            )

            st.dataframe(
                coverage_data,
                hide_index=True,
                use_container_width=True,
            )


st.divider()

st.caption(
    "LOCUS AI | Territorial Intelligence Platform"
)
