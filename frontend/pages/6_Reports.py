from typing import Any

import pandas as pd
import requests
import streamlit as st


API_BASE_URL = "http://127.0.0.1:8000"


st.set_page_config(
    page_title="Reports",
    page_icon="📄",
    layout="wide",
)


st.title("📄 Reports")
st.write(
    "Generate downloadable dashboard reports from saved dashboard widgets."
)

st.divider()


def get_dashboards() -> dict[str, Any]:
    response = requests.get(
        f"{API_BASE_URL}/dashboards",
        timeout=10,
    )
    response.raise_for_status()
    return response.json()


def get_reports() -> dict[str, Any]:
    response = requests.get(
        f"{API_BASE_URL}/reports",
        timeout=10,
    )
    response.raise_for_status()
    return response.json()


def generate_dashboard_report(payload: dict[str, Any]) -> requests.Response:
    return requests.post(
        f"{API_BASE_URL}/reports/generate-dashboard",
        json=payload,
        timeout=30,
    )


def delete_report(report_id: str) -> requests.Response:
    return requests.delete(
        f"{API_BASE_URL}/reports/{report_id}",
        timeout=10,
    )


def download_report(report_id: str) -> requests.Response:
    return requests.get(
        f"{API_BASE_URL}/reports/{report_id}/download",
        timeout=20,
    )


st.subheader("Generate Dashboard Report")

try:
    dashboards_response = get_dashboards()
    dashboards = dashboards_response.get("dashboards", [])

    if not dashboards:
        st.warning("No dashboards found. Create a dashboard first.")
    else:
        dashboard_options = {
            f"{dashboard['name']} | {dashboard['status']}": dashboard["id"]
            for dashboard in dashboards
        }

        selected_dashboard_label = st.selectbox(
            "Select Dashboard",
            options=list(dashboard_options.keys()),
        )

        selected_dashboard_id = dashboard_options[selected_dashboard_label]

        report_name = st.text_input(
            "Report Name",
            value="Election Analysis Report",
        )

        report_type = st.selectbox(
            "Report Type",
            options=["html"],
        )

        if st.button("Generate Report", type="primary"):
            if not report_name.strip():
                st.error("Report name is required.")
            else:
                payload = {
                    "dashboard_id": selected_dashboard_id,
                    "report_name": report_name,
                    "report_type": report_type,
                }

                response = generate_dashboard_report(payload)

                if response.status_code == 200:
                    st.success("Report generated successfully.")
                    st.rerun()
                else:
                    try:
                        error_detail = response.json().get(
                            "detail",
                            "Failed to generate report.",
                        )
                    except Exception:
                        error_detail = response.text

                    st.error(error_detail)

except requests.exceptions.RequestException as error:
    st.error("Could not connect to backend or dashboards API.")
    st.write(error)


st.divider()

st.subheader("Generated Reports")

try:
    reports_response = get_reports()
    reports = reports_response.get("reports", [])

    if not reports:
        st.info("No reports generated yet.")
        st.stop()

    reports_df = pd.DataFrame(reports)

    visible_columns = [
        "id",
        "report_name",
        "report_type",
        "status",
        "file_path",
        "created_at",
    ]

    visible_columns = [
        column
        for column in visible_columns
        if column in reports_df.columns
    ]

    st.dataframe(
        reports_df[visible_columns],
        use_container_width=True,
    )

    st.divider()

    report_options = {
        f"{report['report_name']} | {report['status']}": report
        for report in reports
    }

    selected_report_label = st.selectbox(
        "Select Report",
        options=list(report_options.keys()),
    )

    selected_report = report_options[selected_report_label]

    with st.container(border=True):
        st.markdown(f"### {selected_report['report_name']}")
        st.write("**Type:**", selected_report.get("report_type"))
        st.write("**Status:**", selected_report.get("status"))
        st.write("**Created At:**", selected_report.get("created_at"))
        st.write("**File Path:**", selected_report.get("file_path"))

        col1, col2 = st.columns(2)

        with col1:
            if st.button("Download Selected Report", type="primary"):
                response = download_report(selected_report["id"])

                if response.status_code == 200:
                    st.download_button(
                        label="Click to Download HTML Report",
                        data=response.content,
                        file_name=f"{selected_report['report_name']}.html",
                        mime="text/html",
                    )
                else:
                    st.error("Failed to download report.")

        with col2:
            if st.button("Delete Selected Report"):
                response = delete_report(selected_report["id"])

                if response.status_code == 200:
                    st.success("Report deleted successfully.")
                    st.rerun()
                else:
                    st.error("Failed to delete report.")

except requests.exceptions.RequestException as error:
    st.error("Backend is not running or Reports API is unavailable.")
    st.code("uvicorn backend.main:app --reload", language="powershell")
    st.write(error)