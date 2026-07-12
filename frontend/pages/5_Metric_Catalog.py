from typing import Any

import pandas as pd
import requests
import streamlit as st


API_BASE_URL = "http://127.0.0.1:8000"


st.set_page_config(
    page_title="Metric Catalog",
    page_icon="📘",
    layout="wide",
)


st.title("📘 Metric Catalog")
st.write(
    "Create and manage business metrics so analytics results stay consistent."
)

st.divider()


def get_metrics() -> dict[str, Any]:
    response = requests.get(
        f"{API_BASE_URL}/metrics",
        timeout=10,
    )
    response.raise_for_status()
    return response.json()


def create_metric(payload: dict[str, Any]) -> requests.Response:
    return requests.post(
        f"{API_BASE_URL}/metrics",
        json=payload,
        timeout=10,
    )


def delete_metric(metric_id: str) -> requests.Response:
    return requests.delete(
        f"{API_BASE_URL}/metrics/{metric_id}",
        timeout=10,
    )


def create_sample_election_metrics() -> None:
    sample_metrics = [
        {
            "name": "total_votes",
            "display_name": "Total Votes",
            "description": "Total number of votes counted in the selected dataset.",
            "formula": 'SUM("Total Votes")',
            "metric_type": "business",
            "aggregation_type": "SUM",
            "source_column": "Total Votes",
            "business_definition": "Measures total votes received across candidates, parties, states, or constituencies.",
            "status": "active",
        },
        {
            "name": "winning_candidate",
            "display_name": "Winning Candidate",
            "description": "Candidate with the highest total votes.",
            "formula": 'ORDER BY "Total Votes" DESC LIMIT 1',
            "metric_type": "business",
            "aggregation_type": "RANK",
            "source_column": "Candidate",
            "business_definition": "Identifies the candidate ranked number one by total votes.",
            "status": "active",
        },
        {
            "name": "party_wise_votes",
            "display_name": "Party-wise Votes",
            "description": "Total votes grouped by party.",
            "formula": 'SUM("Total Votes") GROUP BY "Party"',
            "metric_type": "business",
            "aggregation_type": "SUM",
            "source_column": "Party",
            "business_definition": "Shows how many votes each political party received.",
            "status": "active",
        },
        {
            "name": "total_candidates",
            "display_name": "Total Candidates",
            "description": "Number of candidates in the dataset.",
            "formula": 'COUNT(DISTINCT "Candidate")',
            "metric_type": "business",
            "aggregation_type": "COUNT DISTINCT",
            "source_column": "Candidate",
            "business_definition": "Counts unique candidates in the election dataset.",
            "status": "active",
        },
        {
            "name": "vote_share_percentage",
            "display_name": "Vote Share %",
            "description": "Candidate or party votes as a percentage of total votes.",
            "formula": '("Total Votes" / SUM("Total Votes")) * 100',
            "metric_type": "calculated",
            "aggregation_type": "PERCENTAGE",
            "source_column": "Total Votes",
            "business_definition": "Explains what percentage of total votes belongs to a candidate, party, or group.",
            "status": "active",
        },
    ]

    created_count = 0
    skipped_count = 0

    for metric in sample_metrics:
        response = create_metric(metric)

        if response.status_code == 200:
            created_count += 1
        else:
            skipped_count += 1

    st.success(
        f"Sample metrics created: {created_count}. Already existing/skipped: {skipped_count}."
    )


st.subheader("Create New Metric")

with st.form("create_metric_form"):
    col1, col2 = st.columns(2)

    with col1:
        name = st.text_input(
            "Metric Name",
            placeholder="Example: total_votes",
        )

        display_name = st.text_input(
            "Display Name",
            placeholder="Example: Total Votes",
        )

        metric_type = st.selectbox(
            "Metric Type",
            options=["business", "calculated", "kpi", "dimension"],
        )

        aggregation_type = st.selectbox(
            "Aggregation Type",
            options=[
                "SUM",
                "COUNT",
                "COUNT DISTINCT",
                "AVERAGE",
                "MAX",
                "MIN",
                "RANK",
                "PERCENTAGE",
                "CUSTOM",
            ],
        )

    with col2:
        source_column = st.text_input(
            "Source Column",
            placeholder="Example: Total Votes",
        )

        status = st.selectbox(
            "Status",
            options=["active", "draft", "inactive"],
        )

        formula = st.text_area(
            "Formula / Logic",
            placeholder='Example: SUM("Total Votes")',
            height=100,
        )

    description = st.text_area(
        "Description",
        placeholder="Short explanation of this metric",
        height=90,
    )

    business_definition = st.text_area(
        "Business Definition",
        placeholder="Explain this metric in simple business language",
        height=100,
    )

    create_button = st.form_submit_button(
        "Create Metric",
        type="primary",
    )

if create_button:
    if not name.strip():
        st.error("Metric name is required.")
    else:
        payload = {
            "name": name,
            "display_name": display_name or name,
            "description": description,
            "formula": formula,
            "metric_type": metric_type,
            "aggregation_type": aggregation_type,
            "source_column": source_column,
            "business_definition": business_definition,
            "status": status,
        }

        try:
            response = create_metric(payload)

            if response.status_code == 200:
                st.success("Metric created successfully.")
                st.rerun()
            else:
                try:
                    error_detail = response.json().get(
                        "detail",
                        "Failed to create metric.",
                    )
                except Exception:
                    error_detail = response.text

                st.error(error_detail)

        except requests.exceptions.RequestException as error:
            st.error("Could not connect to backend.")
            st.write(error)


st.divider()

col1, col2 = st.columns([1, 3])

with col1:
    if st.button("Create Sample Election Metrics"):
        try:
            create_sample_election_metrics()
            st.rerun()
        except requests.exceptions.RequestException as error:
            st.error("Could not connect to backend.")
            st.write(error)

with col2:
    st.info(
        "Use sample metrics if you want ready-made election metrics like Total Votes, Winning Candidate and Vote Share %."
    )


st.divider()

st.subheader("Available Metrics")

try:
    metrics_response = get_metrics()
    metrics = metrics_response.get("metrics", [])

    if not metrics:
        st.info("No metrics created yet.")
        st.stop()

    metrics_df = pd.DataFrame(metrics)

    visible_columns = [
        "id",
        "name",
        "display_name",
        "metric_type",
        "aggregation_type",
        "source_column",
        "status",
        "description",
        "formula",
        "business_definition",
        "created_at",
    ]

    visible_columns = [
        column
        for column in visible_columns
        if column in metrics_df.columns
    ]

    st.dataframe(
        metrics_df[visible_columns],
        use_container_width=True,
    )

    st.divider()

    st.subheader("Metric Details")

    metric_options = {
        f"{metric.get('display_name') or metric.get('name')} | {metric.get('status')}": metric
        for metric in metrics
    }

    selected_metric_label = st.selectbox(
        "Select Metric",
        options=list(metric_options.keys()),
    )

    selected_metric = metric_options[selected_metric_label]

    with st.container(border=True):
        st.markdown(
            f"### {selected_metric.get('display_name') or selected_metric.get('name')}"
        )

        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Metric Type", selected_metric.get("metric_type") or "-")

        with col2:
            st.metric("Aggregation", selected_metric.get("aggregation_type") or "-")

        with col3:
            st.metric("Status", selected_metric.get("status") or "-")

        st.write("**Metric Name:**", selected_metric.get("name"))
        st.write("**Source Column:**", selected_metric.get("source_column") or "-")
        st.write("**Description:**", selected_metric.get("description") or "-")
        st.write(
            "**Business Definition:**",
            selected_metric.get("business_definition") or "-",
        )

        st.write("**Formula / Logic:**")
        st.code(selected_metric.get("formula") or "-", language="sql")

        delete_button = st.button(
            "Delete Selected Metric",
            type="secondary",
        )

        if delete_button:
            response = delete_metric(selected_metric["id"])

            if response.status_code == 200:
                st.success("Metric deleted successfully.")
                st.rerun()
            else:
                st.error("Failed to delete metric.")

except requests.exceptions.RequestException as error:
    st.error("Backend is not running or Metric Catalog API is unavailable.")
    st.code("uvicorn backend.main:app --reload", language="powershell")
    st.write(error)