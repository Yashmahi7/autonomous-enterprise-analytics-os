from typing import Any

import pandas as pd
import plotly.express as px
import requests
import streamlit as st


API_BASE_URL = "http://127.0.0.1:8000"


st.set_page_config(
    page_title="Analytics Center",
    page_icon="📈",
    layout="wide",
)


st.title("📈 Analytics Center")
st.write(
    "Analyze datasets, view statistics, and detect anomalies automatically."
)

st.divider()


def get_datasets() -> dict[str, Any]:
    response = requests.get(
        f"{API_BASE_URL}/analytics-center/datasets",
        timeout=10,
    )
    response.raise_for_status()
    return response.json()


def get_summary(dataset_id: str) -> dict[str, Any]:
    response = requests.get(
        f"{API_BASE_URL}/analytics-center/summary/{dataset_id}",
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def detect_anomalies(
    dataset_id: str,
    numeric_column: str,
    threshold: float,
) -> dict[str, Any]:
    response = requests.post(
        f"{API_BASE_URL}/analytics-center/anomalies",
        json={
            "dataset_id": dataset_id,
            "numeric_column": numeric_column,
            "z_score_threshold": threshold,
        },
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

    if st.button("Analyze Dataset", type="primary"):
        with st.spinner("Analyzing dataset..."):
            st.session_state["analytics_summary"] = get_summary(selected_dataset_id)

    if "analytics_summary" in st.session_state:
        summary = st.session_state["analytics_summary"]

        dataset = summary["dataset"]

        st.divider()
        st.subheader("Dataset Overview")

        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Rows", dataset["row_count"])

        with col2:
            st.metric("Columns", dataset["column_count"])

        with col3:
            st.metric("Numeric Columns", len(summary["numeric_columns"]))

        st.write("**Dataset:**", dataset["name"])
        st.write("**File:**", dataset["physical_name"])

        st.subheader("Data Preview")
        st.dataframe(
            pd.DataFrame(summary["preview"]),
            use_container_width=True,
        )

        st.subheader("Numeric Summary")

        numeric_summary = summary.get("numeric_summary", [])

        if numeric_summary:
            numeric_summary_df = pd.DataFrame(numeric_summary)

            st.dataframe(
                numeric_summary_df,
                use_container_width=True,
            )

            chart_df = numeric_summary_df.copy()

            fig = px.bar(
                chart_df,
                x="column",
                y="mean",
                title="Average value by numeric column",
            )

            st.plotly_chart(
                fig,
                use_container_width=True,
            )
        else:
            st.info("No numeric columns found.")

        st.subheader("Missing Values")

        missing_values = summary.get("missing_values", {})

        missing_df = pd.DataFrame(
            [
                {
                    "column": column,
                    "missing_values": value,
                }
                for column, value in missing_values.items()
            ]
        )

        st.dataframe(
            missing_df,
            use_container_width=True,
        )

        st.divider()

        st.subheader("Anomaly Detection")

        numeric_columns = summary.get("numeric_columns", [])

        if not numeric_columns:
            st.info("No numeric columns available for anomaly detection.")
            st.stop()

        selected_numeric_column = st.selectbox(
            "Select Numeric Column",
            options=numeric_columns,
        )

        threshold = st.slider(
            "Z-score Threshold",
            min_value=1.0,
            max_value=5.0,
            value=2.5,
            step=0.1,
        )

        if st.button("Detect Anomalies"):
            with st.spinner("Detecting anomalies..."):
                anomaly_result = detect_anomalies(
                    dataset_id=selected_dataset_id,
                    numeric_column=selected_numeric_column,
                    threshold=threshold,
                )

                st.session_state["anomaly_result"] = anomaly_result

    if "anomaly_result" in st.session_state:
        anomaly_result = st.session_state["anomaly_result"]

        st.subheader("Anomaly Results")

        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Total Rows", anomaly_result["total_rows"])

        with col2:
            st.metric("Anomalies Found", anomaly_result["anomaly_count"])

        with col3:
            st.metric("Threshold", anomaly_result["threshold"])

        st.write("**Mean:**", round(anomaly_result["mean"], 2))
        st.write("**Standard Deviation:**", round(anomaly_result["std"], 2))

        chart_data = pd.DataFrame(anomaly_result["chart_data"])

        if not chart_data.empty:
            fig = px.scatter(
                chart_data,
                x="row_number",
                y=anomaly_result["numeric_column"],
                color="is_anomaly",
                title=f"Anomaly detection for {anomaly_result['numeric_column']}",
            )

            st.plotly_chart(
                fig,
                use_container_width=True,
            )

        anomalies = anomaly_result.get("anomalies", [])

        if anomalies:
            st.subheader("Anomaly Rows")
            st.dataframe(
                pd.DataFrame(anomalies),
                use_container_width=True,
            )
        else:
            st.success("No anomalies found for this threshold.")

except requests.exceptions.RequestException as error:
    st.error("Backend is not running or Analytics Center API is unavailable.")
    st.code("uvicorn backend.main:app --reload", language="powershell")
    st.write(error)