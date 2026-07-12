from typing import Any

import pandas as pd
import plotly.express as px
import requests
import streamlit as st


API_BASE_URL = "http://127.0.0.1:8000"


st.set_page_config(
    page_title="Forecasting",
    page_icon="🔮",
    layout="wide",
)


st.title("🔮 Forecasting Center")
st.write(
    "Generate simple forecasts for numeric columns using a linear trend model."
)

st.divider()


def get_datasets() -> dict[str, Any]:
    response = requests.get(
        f"{API_BASE_URL}/forecasting-center/datasets",
        timeout=10,
    )
    response.raise_for_status()
    return response.json()


def get_columns(dataset_id: str) -> dict[str, Any]:
    response = requests.get(
        f"{API_BASE_URL}/forecasting-center/columns/{dataset_id}",
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def generate_forecast(payload: dict[str, Any]) -> dict[str, Any]:
    response = requests.post(
        f"{API_BASE_URL}/forecasting-center/forecast",
        json=payload,
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


try:
    datasets_response = get_datasets()
    datasets = datasets_response.get("datasets", [])

    if not datasets:
        st.warning("No datasets found. Upload a dataset first.")
        st.stop()

    dataset_options = {
        f"{dataset['name']} | {dataset['physical_name']} | Rows: {dataset['row_count']}": dataset["id"]
        for dataset in datasets
    }

    selected_dataset_label = st.selectbox(
        "Select Dataset",
        options=list(dataset_options.keys()),
    )

    selected_dataset_id = dataset_options[selected_dataset_label]

    columns_response = get_columns(selected_dataset_id)

    numeric_columns = columns_response.get("numeric_columns", [])
    date_columns = columns_response.get("date_columns", [])

    if not numeric_columns:
        st.warning("This dataset has no numeric columns available for forecasting.")
        st.stop()

    selected_numeric_column = st.selectbox(
        "Select Numeric Column",
        options=numeric_columns,
    )

    date_options = ["No date column"] + date_columns

    selected_date_column = st.selectbox(
        "Select Date Column",
        options=date_options,
    )

    periods = st.slider(
        "Forecast Periods",
        min_value=1,
        max_value=50,
        value=10,
        step=1,
    )

    if st.button("Generate Forecast", type="primary"):
        payload = {
            "dataset_id": selected_dataset_id,
            "numeric_column": selected_numeric_column,
            "date_column": None if selected_date_column == "No date column" else selected_date_column,
            "periods": periods,
        }

        with st.spinner("Generating forecast..."):
            forecast_result = generate_forecast(payload)

        st.session_state["forecast_result"] = forecast_result

    if "forecast_result" in st.session_state:
        result = st.session_state["forecast_result"]

        st.success(result["message"])

        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Dataset", result["dataset"])

        with col2:
            st.metric("Column", result["numeric_column"])

        with col3:
            st.metric("Periods", result["periods"])

        st.write("**Method:**", result["method"])
        st.write("**Slope:**", round(result["slope"], 4))

        combined_df = pd.DataFrame(result["combined_data"])

        st.subheader("Forecast Chart")

        fig = px.line(
            combined_df,
            x="period",
            y="value",
            color="type",
            markers=True,
            title=f"Forecast for {result['numeric_column']}",
        )

        st.plotly_chart(
            fig,
            use_container_width=True,
        )

        st.subheader("Forecast Values")

        forecast_df = pd.DataFrame(result["forecast_data"])

        st.dataframe(
            forecast_df,
            use_container_width=True,
        )

        with st.expander("View actual trend data"):
            actual_df = pd.DataFrame(result["actual_data"])

            st.dataframe(
                actual_df,
                use_container_width=True,
            )

except requests.exceptions.RequestException as error:
    st.error("Backend is not running or Forecasting API is unavailable.")
    st.code("uvicorn backend.main:app --reload", language="powershell")
    st.write(error)