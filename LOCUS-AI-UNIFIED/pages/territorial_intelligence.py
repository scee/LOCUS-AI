from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st


from application.data_service import get_integrated_dataset
from application.indicator_service import (
    get_available_indicators,
    get_indicator_by_territory,
    get_indicator_summary,
    get_indicator_timeseries,
)
from application.territorial_service import get_territory_data


# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Territorial Intelligence Hub",
    page_icon="🌍",
    layout="wide",
)

dark_mode = st.session_state.get("dark_mode", False)

plotly_template = "plotly_dark" if dark_mode else "plotly_white"
text_color = "#E2E8F0" if dark_mode else "#263746"
grid_color = "#344454" if dark_mode else "#E2E8F0"
paper_color = "#1B2732" if dark_mode else "#FFFFFF"
plot_color = "#1B2732" if dark_mode else "#FFFFFF"


# ==================================================
# CONSTANTS
# ==================================================

LEVEL_LABELS = {
    "parish": "Freguesia",
    "municipality": "Município",
    "district": "Distrito",
}

LEVEL_OPTIONS = {
    "Freguesia": "parish",
    "Município": "municipality",
    "Distrito": "district",
}

SIGNAL_THRESHOLDS = {
    "high": 10.0,
    "medium": 5.0,
}

DEFAULT_INDICATOR = "consumption"


# ==================================================
# CHART THEME
# ==================================================

def apply_chart_theme(fig):
    fig.update_layout(
        template=plotly_template,
        font=dict(color=text_color),
        paper_bgcolor=paper_color,
        plot_bgcolor=plot_color,
        margin=dict(l=20, r=20, t=45, b=20),
        legend_title_text="",
    )

    fig.update_xaxes(
        gridcolor=grid_color,
        zerolinecolor=grid_color,
    )

    fig.update_yaxes(
        gridcolor=grid_color,
        zerolinecolor=grid_color,
    )

    return fig


# ==================================================
# DATA HELPERS
# ==================================================

@st.cache_data(show_spinner=False)
def load_page_data():
    dataset = get_integrated_dataset()
    indicators = get_available_indicators()

    return dataset, indicators


def get_indicator_definition(indicators: pd.DataFrame) -> dict:
    definitions = {}

    for _, row in indicators.iterrows():
        definitions[row["key"]] = {
            "label": row["label"],
            "column": row["column"],
            "unit": row["unit"],
            "coverage_percent": row["coverage_percent"],
            "available_values": row["available_values"],
        }

    return definitions


def format_value(value, unit: str, decimals: int = 2) -> str:
    if pd.isna(value):
        return "N/A"

    formatted = f"{value:,.{decimals}f}".replace(",", " ")
    return f"{formatted} {unit}"


def format_variation(value) -> str:
    if pd.isna(value):
        return "N/A"

    return f"{value:+.2f}%"


def calculate_signal(variation):
    if pd.isna(variation):
        return "Dados insuficientes", "N/A"

    absolute_variation = abs(variation)

    if absolute_variation >= SIGNAL_THRESHOLDS["high"]:
        priority = "Alta"
    elif absolute_variation >= SIGNAL_THRESHOLDS["medium"]:
        priority = "Média"
    else:
        priority = "Baixa"

    if variation >= SIGNAL_THRESHOLDS["medium"]:
        signal = "Aumento significativo"
    elif variation <= -SIGNAL_THRESHOLDS["medium"]:
        signal = "Redução significativa"
    else:
        signal = "Variação moderada"

    return signal, priority


def get_comparison_periods(dataset: pd.DataFrame):
    latest_date = pd.Timestamp(dataset["date"].max())

    current_start = (
        latest_date - pd.DateOffset(months=11)
    ).replace(day=1)

    previous_end = current_start - pd.Timedelta(days=1)

    previous_start = (
        current_start - pd.DateOffset(months=12)
    ).replace(day=1)

    return (
        previous_start,
        previous_end,
        current_start,
        latest_date,
    )


def get_territorial_comparison(
    indicator: str,
    level: str,
    previous_start,
    previous_end,
    current_start,
    current_end,
) -> pd.DataFrame:

    previous = get_indicator_by_territory(
        indicator=indicator,
        level=level,
        start_date=previous_start,
        end_date=previous_end,
    )

    current = get_indicator_by_territory(
        indicator=indicator,
        level=level,
        start_date=current_start,
        end_date=current_end,
    )

    if previous.empty and current.empty:
        return pd.DataFrame()

    previous = previous[
        ["territory_code", "value"]
    ].rename(
        columns={"value": "previous_value"}
    )

    current = current[
        [
            "territory_code",
            "territory_name",
            "value",
            "valid_records",
            "total_records",
            "coverage_percent",
        ]
    ].rename(
        columns={"value": "current_value"}
    )

    result = current.merge(
        previous,
        on="territory_code",
        how="left",
    )

    result["variation_percent"] = result.apply(
        lambda row: (
            (
                (row["current_value"] - row["previous_value"])
                / abs(row["previous_value"])
            ) * 100
            if pd.notna(row["previous_value"])
            and row["previous_value"] != 0
            else None
        ),
        axis=1,
    )

    signals = result["variation_percent"].apply(calculate_signal)

    result["signal"] = signals.apply(lambda item: item[0])
    result["priority"] = signals.apply(lambda item: item[1])

    result["territory_name"] = result["territory_name"].fillna(
        result["territory_code"]
    )

    return result.sort_values(
        "variation_percent",
        key=lambda values: values.abs(),
        ascending=False,
        na_position="last",
    ).reset_index(drop=True)


def get_territory_timeseries(
    territory_code: str,
    level: str,
    indicator_column: str,
) -> pd.DataFrame:

    data = get_territory_data(
        territory_code=territory_code,
        level=level,
    )

    if data.empty or indicator_column not in data.columns:
        return pd.DataFrame(columns=["date", "value"])

    data = data.copy()

    data[indicator_column] = pd.to_numeric(
        data[indicator_column],
        errors="coerce",
    )

    data = data.dropna(subset=[indicator_column])

    if data.empty:
        return pd.DataFrame(columns=["date", "value"])

    data["date"] = (
        data["date"].dt.to_period("M").dt.to_timestamp()
    )

    result = (
        data.groupby("date")[indicator_column]
        .sum(min_count=1)
        .reset_index(name="value")
        .sort_values("date")
        .reset_index(drop=True)
    )

    return result


# ==================================================
# LOAD DATA
# ==================================================

try:
    dataset, available_indicators = load_page_data()

except Exception as error:
    st.error(
        "Não foi possível carregar os dados necessários "
        "para a Inteligência Territorial."
    )
    st.exception(error)
    st.stop()


if dataset.empty:
    st.warning("O dataset integrado não contém registos.")
    st.stop()


if available_indicators.empty:
    st.warning(
        "Não foram encontrados indicadores disponíveis "
        "no dataset integrado."
    )
    st.stop()


indicator_definitions = get_indicator_definition(
    available_indicators
)

indicator_options = {
    definition["label"]: key
    for key, definition in indicator_definitions.items()
}

if DEFAULT_INDICATOR in indicator_definitions:
    default_indicator_label = indicator_definitions[
        DEFAULT_INDICATOR
    ]["label"]
else:
    default_indicator_label = next(iter(indicator_options))


previous_start, previous_end, current_start, latest_date = (
    get_comparison_periods(dataset)
)


# ==================================================
# HEADER
# ==================================================

st.title("Territorial Intelligence Hub")

st.caption(
    "Monitor territorial indicators, identify relevant changes "
    "and access analytical insights."
)

st.divider()

st.success(
    "Connected to the integrated LOCUS AI dataset. "
    "All displayed measurements are obtained from the available data."
)


# ==================================================
# TERRITORIAL PULSE
# ==================================================

st.subheader("Territorial Pulse")

pulse_col1, pulse_col2, pulse_col3, pulse_col4 = st.columns(4)

try:
    consumption_summary = get_indicator_summary(
        indicator="consumption",
    )

    total_consumption = consumption_summary["total"]

except (ValueError, KeyError):
    total_consumption = None


territory_count = (
    dataset.loc[
        dataset["territory_code"].str.fullmatch(
            r"[A-Z0-9]{6}",
            na=False,
        ),
        "territory_code",
    ]
    .nunique()
)

with pulse_col1:
    st.metric(
        "Territories Monitored",
        f"{territory_count:,}".replace(",", " "),
    )

with pulse_col2:
    st.metric(
        "Available Indicators",
        len(available_indicators),
    )

with pulse_col3:
    st.metric(
        "Total Consumption",
        format_value(
            total_consumption,
            "kWh",
            decimals=0,
        ),
    )

with pulse_col4:
    st.metric(
        "Latest Data",
        latest_date.strftime("%m/%Y"),
    )

st.caption(
    f"Available dataset period: "
    f"{dataset['date'].min():%m/%Y} to {latest_date:%m/%Y}."
)

st.divider()


# ==================================================
# TERRITORIAL SIGNALS
# ==================================================

st.subheader("Territorial Signals")

st.caption(
    "Territorial variations are calculated by comparing "
    "the latest 12 months with the previous 12 months."
)

signal_col1, signal_col2 = st.columns([1, 2])

with signal_col1:
    signal_indicator_label = st.selectbox(
        "Indicator for signal detection",
        list(indicator_options.keys()),
        index=list(indicator_options.keys()).index(
            default_indicator_label
        ),
        key="hub_signal_indicator",
    )

    signal_indicator = indicator_options[
        signal_indicator_label
    ]

    signal_level_label = st.selectbox(
        "Territorial level",
        ["Município", "Distrito", "Freguesia"],
        key="hub_signal_level",
    )

    signal_level = LEVEL_OPTIONS[signal_level_label]

with signal_col2:
    st.markdown("##### Comparison period")

    st.write(
        f"**Previous period:** "
        f"{previous_start:%d/%m/%Y} to {previous_end:%d/%m/%Y}"
    )

    st.write(
        f"**Current period:** "
        f"{current_start:%d/%m/%Y} to {latest_date:%d/%m/%Y}"
    )

try:
    signal_data = get_territorial_comparison(
        indicator=signal_indicator,
        level=signal_level,
        previous_start=previous_start,
        previous_end=previous_end,
        current_start=current_start,
        current_end=latest_date,
    )

except Exception as error:
    signal_data = pd.DataFrame()
    st.warning(
        "Não foi possível calcular os sinais territoriais "
        "para o indicador seleccionado."
    )
    st.exception(error)


if signal_data.empty:
    st.info(
        "Não existem dados suficientes para calcular "
        "variações territoriais neste período."
    )

else:
    valid_signals = signal_data.dropna(
        subset=["variation_percent"]
    )

    high_signals = valid_signals[
        valid_signals["priority"] == "Alta"
    ]

    medium_signals = valid_signals[
        valid_signals["priority"] == "Média"
    ]

    signal_metric1, signal_metric2, signal_metric3 = st.columns(3)

    with signal_metric1:
        st.metric(
            "Territories Compared",
            len(valid_signals),
        )

    with signal_metric2:
        st.metric(
            "High Priority Signals",
            len(high_signals),
        )

    with signal_metric3:
        average_variation = (
            valid_signals["variation_percent"].mean()
            if not valid_signals.empty
            else None
        )

        st.metric(
            "Average Variation",
            format_variation(average_variation),
        )

    signal_display_col1, signal_display_col2 = st.columns(2)

    with signal_display_col1:
        st.markdown("##### Territories requiring attention")

        if high_signals.empty:
            st.info("No high-priority signals detected.")

        else:
            for _, row in high_signals.head(8).iterrows():
                with st.container(border=True):
                    st.markdown(
                        f"**{row['territory_name']}**"
                    )

                    st.write(
                        f"{row['signal']} · "
                        f"{format_variation(row['variation_percent'])}"
                    )

                    st.caption(
                        f"Code: {row['territory_code']} "
                        f"· Priority: {row['priority']}"
                    )

    with signal_display_col2:
        st.markdown("##### Other relevant variations")

        if medium_signals.empty:
            st.info("No medium-priority signals detected.")

        else:
            for _, row in medium_signals.head(8).iterrows():
                with st.container(border=True):
                    st.markdown(
                        f"**{row['territory_name']}**"
                    )

                    st.write(
                        f"{row['signal']} · "
                        f"{format_variation(row['variation_percent'])}"
                    )

                    st.caption(
                        f"Code: {row['territory_code']} "
                        f"· Priority: {row['priority']}"
                    )


st.divider()


# ==================================================
# GEOGRAPHICAL OVERVIEW
# ==================================================

st.subheader("Geographical Overview")

map_col1, map_col2 = st.columns([2, 1])

with map_col1:
    st.info(
        "Geospatial integration is pending. The current project "
        "does not yet expose a connected territorial geometry service."
    )

    st.markdown(
        """
        The map will be connected to the official CAOP geometries
        through the `geospatial` layer.

        Planned capabilities:

        - Territorial choropleth maps.
        - Municipality and parish boundaries.
        - Indicator-based territorial visualisation.
        - Interactive territorial selection.
        """
    )

with map_col2:
    st.markdown("##### Available geographical data")

    st.metric(
        "Territorial records",
        f"{territory_count:,}".replace(",", " "),
    )

    st.metric(
        "Administrative levels",
        "3",
    )

    st.caption(
        "District, municipality and parish codes are available "
        "in the integrated territorial dataset."
    )


st.divider()


# ==================================================
# INDICATOR MONITORING
# ==================================================

st.subheader("Indicator Monitoring")

st.caption(
    "Explore the historical evolution of available indicators."
)

monitor_col1, monitor_col2 = st.columns([1, 2])

with monitor_col1:
    monitored_indicator_label = st.selectbox(
        "Indicator",
        list(indicator_options.keys()),
        index=list(indicator_options.keys()).index(
            default_indicator_label
        ),
        key="hub_monitor_indicator",
    )

    monitored_indicator = indicator_options[
        monitored_indicator_label
    ]

    monitoring_scope = st.selectbox(
        "Monitoring scope",
        [
            "National",
            "Individual territory",
        ],
        key="hub_monitor_scope",
    )

    selected_territory_code = None
    selected_territory_name = None
    selected_level = None

    if monitoring_scope == "Individual territory":
        monitored_level_label = st.selectbox(
            "Territorial level",
            ["Município", "Distrito", "Freguesia"],
            key="hub_monitor_level",
        )

        selected_level = LEVEL_OPTIONS[
            monitored_level_label
        ]

        try:
            territory_options = get_indicator_by_territory(
                indicator=monitored_indicator,
                level=selected_level,
            )

            territory_options = territory_options.dropna(
                subset=["territory_code"]
            )

            territory_options["territory_name"] = (
                territory_options["territory_name"].fillna(
                    territory_options["territory_code"]
                )
            )

            territory_options["display_name"] = (
                territory_options["territory_name"]
                + " ("
                + territory_options["territory_code"]
                + ")"
            )

            territory_options = territory_options.sort_values(
                "territory_name"
            )

            if territory_options.empty:
                st.warning(
                    "Não existem territórios disponíveis "
                    "para este indicador."
                )
            else:
                selected_display = st.selectbox(
                    "Territory",
                    territory_options["display_name"].tolist(),
                    key="hub_monitor_territory",
                )

                selected_row = territory_options.loc[
                    territory_options["display_name"]
                    == selected_display
                ].iloc[0]

                selected_territory_code = (
                    selected_row["territory_code"]
                )

                selected_territory_name = (
                    selected_row["territory_name"]
                )

        except Exception as error:
            st.warning(
                "Não foi possível carregar o catálogo "
                "territorial para este indicador."
            )
            st.exception(error)


with monitor_col2:
    definition = indicator_definitions[
        monitored_indicator
    ]

    try:
        if monitoring_scope == "National":
            trend_data = get_indicator_timeseries(
                indicator=monitored_indicator,
                frequency="month",
            )

            chart_title = (
                f"National evolution · {monitored_indicator_label}"
            )

        elif selected_territory_code is not None:
            trend_data = get_territory_timeseries(
                territory_code=selected_territory_code,
                level=selected_level,
                indicator_column=definition["column"],
            )

            chart_title = (
                f"{monitored_indicator_label} · "
                f"{selected_territory_name}"
            )

        else:
            trend_data = pd.DataFrame(
                columns=["date", "value"]
            )
            chart_title = monitored_indicator_label

        if trend_data.empty:
            st.info(
                "Não existem valores disponíveis para "
                "a selecção efectuada."
            )

        else:
            fig = px.line(
                trend_data,
                x="date",
                y="value",
                markers=True,
                title=chart_title,
            )

            fig.update_layout(
                xaxis_title="Date",
                yaxis_title=definition["unit"],
            )

            apply_chart_theme(fig)

            st.plotly_chart(
                fig,
                use_container_width=True,
            )

    except Exception as error:
        st.error(
            "Não foi possível gerar a série temporal "
            "do indicador seleccionado."
        )
        st.exception(error)


st.divider()


# ==================================================
# TERRITORIAL MONITORING SUMMARY
# ==================================================

st.subheader("Territorial Monitoring Summary")

st.caption(
    "Territorial values and coverage for the selected indicator."
)

summary_col1, summary_col2 = st.columns([1, 2])

with summary_col1:
    summary_indicator_label = st.selectbox(
        "Summary indicator",
        list(indicator_options.keys()),
        index=list(indicator_options.keys()).index(
            default_indicator_label
        ),
        key="hub_summary_indicator",
    )

    summary_indicator = indicator_options[
        summary_indicator_label
    ]

    summary_level_label = st.selectbox(
        "Summary territorial level",
        ["Município", "Distrito", "Freguesia"],
        key="hub_summary_level",
    )

    summary_level = LEVEL_OPTIONS[
        summary_level_label
    ]

with summary_col2:
    st.markdown("##### Dataset coverage")

    summary_definition = indicator_definitions[
        summary_indicator
    ]

    st.metric(
        "Indicator coverage",
        f"{summary_definition['coverage_percent']:.2f}%",
    )

    st.caption(
        f"{summary_definition['available_values']:,} valid records "
        f"for {summary_indicator_label.lower()}."
    )


try:
    summary_data = get_indicator_by_territory(
        indicator=summary_indicator,
        level=summary_level,
    )

except Exception as error:
    summary_data = pd.DataFrame()

    st.warning(
        "Não foi possível gerar o resumo territorial."
    )
    st.exception(error)


if summary_data.empty:
    st.info(
        "Não existem dados territoriais disponíveis "
        "para o indicador seleccionado."
    )

else:
    summary_data = summary_data.copy()

    summary_data["territory_name"] = (
        summary_data["territory_name"].fillna(
            summary_data["territory_code"]
        )
    )

    summary_data = summary_data.rename(
        columns={
            "territory_code": "Territorial Code",
            "territory_name": "Territory",
            "value": "Total",
            "valid_records": "Valid Records",
            "total_records": "Total Records",
            "coverage_percent": "Coverage (%)",
        }
    )

    summary_data = summary_data[
        [
            "Territorial Code",
            "Territory",
            "Total",
            "Valid Records",
            "Total Records",
            "Coverage (%)",
        ]
    ]

    st.dataframe(
        summary_data,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Total": st.column_config.NumberColumn(
                format="%.2f",
            ),
            "Coverage (%)": st.column_config.NumberColumn(
                format="%.2f%%",
            ),
        },
    )

    csv = summary_data.to_csv(
        index=False
    ).encode("utf-8-sig")

    st.download_button(
        label="Export Monitoring Data",
        data=csv,
        file_name=(
            f"territorial_monitoring_"
            f"{summary_indicator}_{summary_level}.csv"
        ),
        mime="text/csv",
    )


st.divider()


# ==================================================
# ANALYTICAL SHORTCUTS
# ==================================================

st.subheader("Explore Further")

st.caption(
    "Access the analytical modules for a deeper investigation "
    "of territorial patterns."
)

shortcut_col1, shortcut_col2 = st.columns(2)

with shortcut_col1:
    with st.container(border=True):
        st.markdown("##### Statistical Analysis")

        st.write(
            "Explore distributions, descriptive statistics "
            "and relationships between indicators."
        )

        st.page_link(
            "pages/statistical_analysis.py",
            label="Open Statistical Analysis",
            icon="📊",
        )

    with st.container(border=True):
        st.markdown("##### Clustering")

        st.write(
            "Identify groups of territories with similar "
            "characteristics."
        )

        st.page_link(
            "pages/clustering.py",
            label="Open Clustering",
            icon="🔗",
        )

with shortcut_col2:
    with st.container(border=True):
        st.markdown("##### Predictions")

        st.write(
            "Explore forecasts and potential future "
            "developments in territorial indicators."
        )

        st.page_link(
            "pages/predictions.py",
            label="Open Predictions",
            icon="📈",
        )

    with st.container(border=True):
        st.markdown("##### Comparisons")

        st.write(
            "Compare indicators, territories and their "
            "evolution over time."
        )

        st.page_link(
            "pages/comparisons.py",
            label="Open Comparisons",
            icon="⚖️",
        )


# ==================================================
# DATA STATUS
# ==================================================

with st.expander("Data Sources & Limitations"):
    st.markdown(
        """
        **Current data integration**

        - The page uses the integrated E-REDES dataset.
        - Territorial indicators are loaded through the application
          services layer.
        - Territorial names are obtained from the CAOP 2025
          administrative reference where supported.
        - Historical monitoring uses the dates available in the dataset.
        - Territorial signals compare two consecutive 12-month periods.

        **Current limitations**

        - Geospatial boundaries are not yet connected.
        - The current integrated dataset does not provide all
          planned socioeconomic indicators.
        - Indicators with insufficient historical coverage may not
          produce meaningful territorial variations.
        - A zero value in the previous comparison period prevents
          percentage variation from being calculated.

        **Architecture**

        This page consumes processed data through the application
        services layer. Data acquisition, transformations and
        analytical calculations remain outside the Streamlit page.
        """
    )