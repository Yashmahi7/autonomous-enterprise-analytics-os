from typing import Any

import pandas as pd
import requests
import streamlit as st


API_BASE_URL = "http://127.0.0.1:8000"


st.set_page_config(
    page_title="Enterprise Analytics OS",
    page_icon="🏢",
    layout="wide",
)


def get_system_overview() -> dict[str, Any]:
    response = requests.get(
        f"{API_BASE_URL}/system-overview",
        timeout=10,
    )
    response.raise_for_status()
    return response.json()


st.title("🏢 Autonomous Enterprise Analytics OS")
st.write(
    "An AI-powered analytics platform for uploading datasets, asking business "
    "questions, generating dashboards, managing metrics, approvals, reports, "
    "forecasting, anomaly detection, and learning from corrections."
)

st.divider()

try:
    overview = get_system_overview()

    counts = overview["counts"]

    st.subheader("System Overview")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Datasets", counts.get("datasets", 0))

    with col2:
        st.metric("Dashboards", counts.get("dashboards", 0))

    with col3:
        st.metric("Widgets", counts.get("dashboard_widgets", 0))

    with col4:
        st.metric("Metrics", counts.get("metrics", 0))

    col5, col6, col7, col8 = st.columns(4)

    with col5:
        st.metric("Reports", counts.get("reports", 0))

    with col6:
        st.metric("Approvals", counts.get("approvals", 0))

    with col7:
        st.metric("Corrections", counts.get("corrections", 0))

    with col8:
        st.metric("Questions Asked", counts.get("questions", 0))

    st.divider()

    st.subheader("Feature Completion")

    features_df = pd.DataFrame(overview["features"])

    st.dataframe(
        features_df,
        use_container_width=True,
    )

    st.divider()

    st.subheader("Quick Navigation")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.page_link(
            "pages/1_Data_Sources.py",
            label="Upload Data",
            icon="📁",
        )

        st.page_link(
            "pages/2_Ask_Data.py",
            label="Ask Data",
            icon="🤖",
        )

        st.page_link(
            "pages/3_Dashboards.py",
            label="Dashboards",
            icon="📊",
        )

    with col2:
        st.page_link(
            "pages/5_Metric_Catalog.py",
            label="Metric Catalog",
            icon="📘",
        )

        st.page_link(
            "pages/4_Approvals.py",
            label="Approvals",
            icon="✅",
        )

        st.page_link(
            "pages/6_Reports.py",
            label="Reports",
            icon="📄",
        )

    with col3:
        st.page_link(
            "pages/7_Analytics_Center.py",
            label="Analytics Center",
            icon="📈",
        )

        st.page_link(
            "pages/8_Forecasting.py",
            label="Forecasting",
            icon="🔮",
        )

        st.page_link(
            "pages/9_Corrections.py",
            label="Corrections",
            icon="🧠",
        )

    st.divider()

    st.subheader("Database Status")

    database = overview["database"]

    col1, col2 = st.columns(2)

    with col1:
        st.metric("Backend Status", overview["status"])

    with col2:
        st.metric("Database Tables", database["total_tables"])

    with st.expander("View Database Tables"):
        st.write(database["tables"])

except requests.exceptions.RequestException as error:
    st.error("Backend is not running.")
    st.code(
        'cd "C:\\Users\\yashr\\Downloads\\Autonomous Enterprise Analytics OS\\enterprise-analytics-os"\n'
        "uvicorn backend.main:app --reload",
        language="powershell",
    )
    st.write(error)