
import streamlit as st
import pandas as pd
import plotly.express as px

from application.prediction_service import (
    get_prediction_territories,
    generate_prediction,
)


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


def apply_chart_layout(fig, height=450):
    fig.update_layout(
        template=plotly_template,
        height=height,
        paper_bgcolor=paper_color,
        plot_bgcolor=plot_color,
        font=dict(color=text_color),
        margin=dict(l=20, r=20, t=30, b=20),
        xaxis=dict(showgrid=False),
        yaxis=dict(showgrid=True, gridcolor=grid_color),
    )
    return fig


# ============================================================
# DATA
# ============================================================

@st.cache_data(show_spinner=False)
def load_territories():
    return get_prediction_territories()


try:
    territories_df = load_territories()
except Exception as error:
    st.error(f"Unable to load territorial data: {error}")
    st.stop()


territory_names = dict(
    zip(territories_df["code"], territories_df["name"])
)


# ============================================================
# PAGE HEADER
# ============================================================

st.title("Predictions")
st.caption(
    "Explore future energy consumption trends "
    "through predictive analysis."
)

st.divider()


# ============================================================
# PREDICTION CONFIGURATION
# ============================================================

st.subheader("Prediction Configuration")
st.caption("Configure the parameters for predictive analysis.")

col1, col2 = st.columns(2)

with col1:
    analysis_scope = st.selectbox(
        "Analysis Scope",
        ["Global", "Territorial"],
    )

with col2:
    indicator = st.selectbox(
        "Indicator",
        ["Energy Consumption"],
        disabled=True,
        help=(
            "The current forecasting pipeline predicts "
            "target energy consumption in kWh."
        ),
    )


territory_codes = None

if analysis_scope == "Global":

    st.selectbox(
        "Geographical Scope",
        ["Portugal"],
        disabled=True,
    )

else:

    territory_codes = st.multiselect(
        "Select Territories",
        options=territories_df["code"].tolist(),
        default=[],
        format_func=lambda code: (
            f"{territory_names.get(code, code)} ({code})"
        ),
        help="Select one or more parishes to forecast.",
    )


col1, col2 = st.columns(2)

with col1:
    forecast_horizon = st.selectbox(
        "Forecast Horizon",
        ["1 Year", "3 Years", "5 Years", "10 Years"],
        index=0,
    )

with col2:
    test_months = st.selectbox(
        "Historical Evaluation Period",
        [6, 12, 18, 24],
        index=1,
        format_func=lambda value: f"{value} Months",
    )


horizon_months = int(forecast_horizon.split()[0]) * 12


st.divider()

col1, col2 = st.columns([3, 1])

with col1:
    st.caption(
        "Train the forecasting model, generate future predictions "
        "and evaluate historical model performance."
    )

with col2:
    run_prediction = st.button(
        "Run Prediction",
        type="primary",
        use_container_width=True,
    )


# ============================================================
# EXECUTION
# ============================================================

if run_prediction:

    if analysis_scope == "Territorial" and not territory_codes:
        st.warning("Select at least one territory.")

    else:

        try:
            with st.spinner(
                "Training models and generating predictions..."
            ):

                result = generate_prediction(
                    scope=analysis_scope,
                    horizon_months=horizon_months,
                    territory_codes=territory_codes,
                    test_months=test_months,
                )

                st.session_state["prediction_result"] = result

                st.session_state["prediction_configuration"] = {
                    "scope": analysis_scope,
                    "horizon_months": horizon_months,
                    "territory_codes": territory_codes or [],
                    "test_months": test_months,
                }

        except Exception as error:
            st.error(f"Prediction execution failed: {error}")


# ============================================================
# RESULTS
# ============================================================

result = st.session_state.get("prediction_result")
configuration = st.session_state.get("prediction_configuration")


if result is None:

    st.info(
        "Configure the prediction parameters and select "
        "'Run Prediction' to generate results."
    )

    st.stop()


forecast = result["forecast"].copy()
aggregated_forecast = result["aggregated_forecast"].copy()
comparison = result["comparison"].copy()
summary = result["summary"]
annual_summary = result["annual_summary"].copy()
evaluation = result["evaluation"]

evaluation_metrics = evaluation["metrics"]
historical_predictions = evaluation["monthly_evaluation"].copy()


st.caption(
    f"Showing the last successful execution: "
    f"{configuration['scope']} | "
    f"{configuration['horizon_months'] // 12}-year forecast | "
    f"{configuration['test_months']}-month evaluation"
)


# ============================================================
# PREDICTION OVERVIEW
# ============================================================

st.divider()

st.subheader("Prediction Overview")
st.caption("Summary of the generated future forecasts.")

regression_summary = summary["linear_regression"]
seasonal_summary = summary["seasonal_naive"]

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric(
        label="Forecast Months",
        value=summary["forecast_months"],
    )

with col2:
    st.metric(
        label="Territories Analysed",
        value=f"{summary['territories']:,}",
    )

with col3:
    st.metric(
        label="Average Monthly Forecast",
        value=(
            f"{regression_summary['average_monthly_forecast']:,.0f} kWh"
        ),
    )

with col4:
    st.metric(
        label="Forecast Until",
        value=pd.to_datetime(
            summary["forecast_end"]
        ).strftime("%b %Y"),
    )


st.caption(
    f"Forecast period: {summary['forecast_start']} "
    f"to {summary['forecast_end']}. "
    f"Underlying series: {summary['series']:,}."
)

st.info(
    "Future predictions are generated recursively. "
    "Auxiliary variables such as UPAC capacity and active CPEs "
    "are held at their latest known values throughout the forecast."
)


# ============================================================
# FORECAST VISUALISATION
# ============================================================

st.divider()

st.subheader("Forecast Visualisation")
st.caption(
    "Compare future energy consumption predictions "
    "from both forecasting models."
)

forecast_chart_data = result["chart_data"].copy()

fig_forecast = px.line(
    forecast_chart_data,
    x="date",
    y="Predicted Consumption",
    color="Model",
    markers=True,
    color_discrete_sequence=[
        "#00B8D9",
        "#7955D9",
    ],
)

fig_forecast.update_layout(
    template=plotly_template,
    height=500,
    paper_bgcolor=paper_color,
    plot_bgcolor=plot_color,
    font=dict(color=text_color),
    margin=dict(l=20, r=20, t=30, b=20),
    xaxis=dict(
        showgrid=False,
        title="Forecast Month",
    ),
    yaxis=dict(
        showgrid=True,
        gridcolor=grid_color,
        title="Predicted Consumption (kWh)",
    ),
    legend_title_text="Forecast Model",
)

st.plotly_chart(
    fig_forecast,
    use_container_width=True,
)


# ============================================================
# MODEL PERFORMANCE
# ============================================================

st.divider()

st.subheader("Model Performance")
st.caption(
    "Historical performance evaluated using a temporal holdout."
)

st.markdown(
    f"**Training period:** {evaluation_metrics['train_start']} "
    f"to {evaluation_metrics['train_end']}  \n"
    f"**Testing period:** {evaluation_metrics['test_start']} "
    f"to {evaluation_metrics['test_end']}"
)

performance_data = pd.DataFrame(
    [
        {
            "Model": "Seasonal Naive",
            "MAE": evaluation_metrics[
                "baseline_seasonal_naive"
            ]["mae"],
            "RMSE": evaluation_metrics[
                "baseline_seasonal_naive"
            ]["rmse"],
        },
        {
            "Model": "Linear Regression",
            "MAE": evaluation_metrics[
                "linear_regression"
            ]["mae"],
            "RMSE": evaluation_metrics[
                "linear_regression"
            ]["rmse"],
        },
    ]
)

col1, col2 = st.columns(2)

with col1:

    fig_mae = px.bar(
        performance_data,
        x="Model",
        y="MAE",
        color="Model",
        text_auto=",.0f",
        color_discrete_sequence=[
            "#7955D9",
            "#00B8D9",
        ],
    )

    fig_mae.update_layout(
        template=plotly_template,
        height=350,
        paper_bgcolor=paper_color,
        plot_bgcolor=plot_color,
        font=dict(color=text_color),
        showlegend=False,
        margin=dict(l=15, r=15, t=25, b=15),
        xaxis=dict(showgrid=False),
        yaxis=dict(
            showgrid=True,
            gridcolor=grid_color,
            title="MAE (kWh)",
        ),
    )

    st.plotly_chart(
        fig_mae,
        use_container_width=True,
    )

with col2:

    fig_rmse = px.bar(
        performance_data,
        x="Model",
        y="RMSE",
        color="Model",
        text_auto=",.0f",
        color_discrete_sequence=[
            "#7955D9",
            "#00B8D9",
        ],
    )

    fig_rmse.update_layout(
        template=plotly_template,
        height=350,
        paper_bgcolor=paper_color,
        plot_bgcolor=plot_color,
        font=dict(color=text_color),
        showlegend=False,
        margin=dict(l=15, r=15, t=25, b=15),
        xaxis=dict(showgrid=False),
        yaxis=dict(
            showgrid=True,
            gridcolor=grid_color,
            title="RMSE (kWh)",
        ),
    )

    st.plotly_chart(
        fig_rmse,
        use_container_width=True,
    )


st.markdown("#### Evaluation Metrics")

st.dataframe(
    performance_data,
    use_container_width=True,
    hide_index=True,
    column_config={
        "MAE": st.column_config.NumberColumn(
            format="%.2f kWh",
        ),
        "RMSE": st.column_config.NumberColumn(
            format="%.2f kWh",
        ),
    },
)


# ============================================================
# HISTORICAL EVALUATION VISUALISATION
# ============================================================

st.divider()

st.subheader("Historical Prediction Evaluation")
st.caption(
    "Compare observed consumption against model predictions "
    "during the historical test period."
)

historical_long = historical_predictions.melt(
    id_vars="date",
    value_vars=[
        "actual_consumption_kwh",
        "seasonal_naive_prediction",
        "regression_prediction",
    ],
    var_name="Series",
    value_name="Consumption",
)

historical_labels = {
    "actual_consumption_kwh": "Actual Consumption",
    "seasonal_naive_prediction": "Seasonal Naive",
    "regression_prediction": "Linear Regression",
}

historical_long["Series"] = (
    historical_long["Series"].map(historical_labels)
)

fig_historical = px.line(
    historical_long,
    x="date",
    y="Consumption",
    color="Series",
    markers=True,
    color_discrete_sequence=[
        "#263746",
        "#7955D9",
        "#00B8D9",
    ],
)

fig_historical.update_layout(
    template=plotly_template,
    height=450,
    paper_bgcolor=paper_color,
    plot_bgcolor=plot_color,
    font=dict(color=text_color),
    margin=dict(l=20, r=20, t=30, b=20),
    xaxis=dict(
        showgrid=False,
        title="Historical Test Month",
    ),
    yaxis=dict(
        showgrid=True,
        gridcolor=grid_color,
        title="Consumption (kWh)",
    ),
    legend_title_text="Series",
)

st.plotly_chart(
    fig_historical,
    use_container_width=True,
)


# ============================================================
# PREDICTION COMPARISON
# ============================================================

st.divider()

st.subheader("Prediction Comparison")
st.caption(
    "Compare the projected outcomes of the available forecasting models."
)

comparison_models = st.multiselect(
    "Select Models to Compare",
    [
        "Linear Regression",
        "Seasonal Naive",
    ],
    default=[
        "Linear Regression",
        "Seasonal Naive",
    ],
)

model_labels = {
    "Linear Regression": "regression_prediction",
    "Seasonal Naive": "seasonal_naive_prediction",
}

selected_columns = [
    model_labels[model]
    for model in comparison_models
]

if selected_columns:

    filtered_comparison = aggregated_forecast[
        ["date", *selected_columns]
    ].melt(
        id_vars="date",
        var_name="Model",
        value_name="Predicted Consumption",
    )

    reverse_labels = {
        "regression_prediction": "Linear Regression",
        "seasonal_naive_prediction": "Seasonal Naive",
    }

    filtered_comparison["Model"] = (
        filtered_comparison["Model"].map(reverse_labels)
    )

    fig_comparison = px.line(
        filtered_comparison,
        x="date",
        y="Predicted Consumption",
        color="Model",
        markers=True,
        color_discrete_sequence=[
            "#00B8D9",
            "#7955D9",
        ],
    )

    fig_comparison.update_layout(
        template=plotly_template,
        height=400,
        paper_bgcolor=paper_color,
        plot_bgcolor=plot_color,
        font=dict(color=text_color),
        margin=dict(l=20, r=20, t=20, b=20),
        xaxis=dict(showgrid=False),
        yaxis=dict(
            showgrid=True,
            gridcolor=grid_color,
            title="Predicted Consumption (kWh)",
        ),
        legend_title_text="Model",
    )

    st.plotly_chart(
        fig_comparison,
        use_container_width=True,
    )

else:
    st.info("Select at least one model to compare.")


# ============================================================
# ANNUAL FORECAST SUMMARY
# ============================================================

st.divider()

st.subheader("Annual Forecast Summary")
st.caption(
    "Aggregated predictions grouped by calendar year."
)

st.dataframe(
    annual_summary,
    use_container_width=True,
    hide_index=True,
)

st.caption(
    "Note: The first and last calendar years may contain "
    "only partial forecast periods."
)


# ============================================================
# PREDICTION INSIGHTS
# ============================================================

st.divider()

st.subheader("Prediction Insights")
st.caption(
    "Observations derived from the generated forecasts "
    "and historical model evaluation."
)

col1, col2 = st.columns(2)

with col1:

    regression_change = regression_summary["percentage_change"]

    if regression_change is not None:

        direction = (
            "increase"
            if regression_change >= 0
            else "decrease"
        )

        st.info(
            "**Linear Regression Trend**\n\n"
            f"The forecast projects a {abs(regression_change):.2f}% "
            f"{direction} between the first and last forecast months."
        )

with col2:

    seasonal_change = seasonal_summary["percentage_change"]

    if seasonal_change is not None:

        direction = (
            "increase"
            if seasonal_change >= 0
            else "decrease"
        )

        st.info(
            "**Seasonal Naive Trend**\n\n"
            f"The baseline projects a {abs(seasonal_change):.2f}% "
            f"{direction} between the first and last forecast months."
        )


st.info(
    "Historical evaluation and future projections measure different things. "
    "The MAE and RMSE above describe performance on the historical holdout, "
    "not guaranteed accuracy throughout the future forecast horizon."
)


# ============================================================
# TERRITORIAL FORECAST DETAILS
# ============================================================

if configuration["scope"] == "Territorial":

    st.divider()

    st.subheader("Territorial Forecast Details")

    selected_forecast = forecast[
        forecast["territory_code"].isin(
            configuration["territory_codes"]
        )
    ].copy()

    selected_forecast["territory_name"] = (
        selected_forecast["territory_code"].map(territory_names)
    )

    st.dataframe(
        selected_forecast,
        use_container_width=True,
        hide_index=True,
    )


# ============================================================
# EXPORT ANALYSIS
# ============================================================

st.divider()

st.subheader("Export Analysis")
st.caption("Download the generated forecasts and evaluation results.")

col1, col2, col3 = st.columns(3)

with col1:

    st.download_button(
        label="Future Forecast",
        data=forecast.to_csv(
            index=False
        ).encode("utf-8-sig"),
        file_name="future_consumption_forecast.csv",
        mime="text/csv",
        use_container_width=True,
    )

with col2:

    st.download_button(
        label="Historical Evaluation",
        data=evaluation["predictions"].to_csv(
            index=False
        ).encode("utf-8-sig"),
        file_name="historical_prediction_evaluation.csv",
        mime="text/csv",
        use_container_width=True,
    )

with col3:

    st.download_button(
        label="Model Metrics",
        data=performance_data.to_csv(
            index=False
        ).encode("utf-8-sig"),
        file_name="prediction_model_metrics.csv",
        mime="text/csv",
        use_container_width=True,
    )
