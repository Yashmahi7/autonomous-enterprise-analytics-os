from typing import Any

import pandas as pd
import requests
import streamlit as st


API_BASE_URL = "http://127.0.0.1:8000"


st.set_page_config(
    page_title="Approvals",
    page_icon="✅",
    layout="wide",
)


st.title("✅ Approvals")
st.write(
    "Review, approve, reject, and manage analytics approval requests."
)

st.divider()


def get_approvals() -> dict[str, Any]:
    response = requests.get(
        f"{API_BASE_URL}/approvals",
        timeout=10,
    )
    response.raise_for_status()
    return response.json()


def create_approval(payload: dict[str, Any]) -> requests.Response:
    return requests.post(
        f"{API_BASE_URL}/approvals",
        json=payload,
        timeout=10,
    )


def create_sample_approval() -> requests.Response:
    return requests.post(
        f"{API_BASE_URL}/approvals/sample",
        timeout=10,
    )


def approve_approval(
    approval_id: str,
    notes: str,
) -> requests.Response:
    return requests.post(
        f"{API_BASE_URL}/approvals/{approval_id}/approve",
        json={
            "approver_notes": notes,
        },
        timeout=10,
    )


def reject_approval(
    approval_id: str,
    notes: str,
) -> requests.Response:
    return requests.post(
        f"{API_BASE_URL}/approvals/{approval_id}/reject",
        json={
            "approver_notes": notes,
        },
        timeout=10,
    )


def delete_approval(approval_id: str) -> requests.Response:
    return requests.delete(
        f"{API_BASE_URL}/approvals/{approval_id}",
        timeout=10,
    )


def status_badge(status: str) -> str:
    if status == "approved":
        return "🟢 Approved"

    if status == "rejected":
        return "🔴 Rejected"

    return "🟡 Pending"


def risk_badge(risk_level: str) -> str:
    if risk_level == "high":
        return "🔴 High"

    if risk_level == "low":
        return "🟢 Low"

    return "🟡 Medium"


st.subheader("Create New Approval Request")

with st.form("create_approval_form"):
    col1, col2 = st.columns(2)

    with col1:
        title = st.text_input(
            "Approval Title",
            placeholder="Example: Approve Election Analysis Dashboard",
        )

        request_type = st.selectbox(
            "Request Type",
            options=[
                "dashboard_publish",
                "metric_change",
                "sql_query",
                "data_access",
                "report_export",
            ],
        )

        object_type = st.selectbox(
            "Object Type",
            options=[
                "dashboard",
                "metric",
                "query",
                "dataset",
                "report",
            ],
        )

    with col2:
        object_id = st.text_input(
            "Object ID",
            placeholder="Optional",
        )

        requested_by = st.text_input(
            "Requested By",
            value="Analytics System",
        )

        risk_level = st.selectbox(
            "Risk Level",
            options=["low", "medium", "high"],
            index=1,
        )

    description = st.text_area(
        "Description",
        placeholder="Explain what needs approval.",
        height=100,
    )

    create_button = st.form_submit_button(
        "Create Approval Request",
        type="primary",
    )

if create_button:
    if not title.strip():
        st.error("Approval title is required.")
    else:
        payload = {
            "title": title,
            "description": description,
            "request_type": request_type,
            "object_type": object_type,
            "object_id": object_id or None,
            "requested_by": requested_by,
            "risk_level": risk_level,
        }

        try:
            response = create_approval(payload)

            if response.status_code == 200:
                st.success("Approval request created successfully.")
                st.rerun()
            else:
                try:
                    error_detail = response.json().get(
                        "detail",
                        "Failed to create approval request.",
                    )
                except Exception:
                    error_detail = response.text

                st.error(error_detail)

        except requests.exceptions.RequestException as error:
            st.error("Could not connect to backend.")
            st.write(error)


st.divider()

if st.button("Create Sample Approval Request"):
    try:
        response = create_sample_approval()

        if response.status_code == 200:
            st.success("Sample approval request created.")
            st.rerun()
        else:
            st.error("Failed to create sample approval request.")

    except requests.exceptions.RequestException as error:
        st.error("Could not connect to backend.")
        st.write(error)


st.divider()

st.subheader("Approval Requests")

try:
    approvals_response = get_approvals()
    approvals = approvals_response.get("approvals", [])

    if not approvals:
        st.info("No approval requests created yet.")
        st.stop()

    approvals_df = pd.DataFrame(approvals)

    visible_columns = [
        "id",
        "title",
        "request_type",
        "object_type",
        "requested_by",
        "risk_level",
        "status",
        "created_at",
        "updated_at",
    ]

    visible_columns = [
        column
        for column in visible_columns
        if column in approvals_df.columns
    ]

    st.dataframe(
        approvals_df[visible_columns],
        use_container_width=True,
    )

    st.divider()

    st.subheader("Review Approval")

    approval_options = {
        f"{approval['title']} | {approval['status']} | {approval['risk_level']}": approval
        for approval in approvals
    }

    selected_approval_label = st.selectbox(
        "Select Approval Request",
        options=list(approval_options.keys()),
    )

    selected_approval = approval_options[selected_approval_label]

    with st.container(border=True):
        st.markdown(f"### {selected_approval['title']}")

        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Status", status_badge(selected_approval["status"]))

        with col2:
            st.metric("Risk", risk_badge(selected_approval["risk_level"]))

        with col3:
            st.metric("Requested By", selected_approval.get("requested_by") or "-")

        st.write("**Request Type:**", selected_approval.get("request_type") or "-")
        st.write("**Object Type:**", selected_approval.get("object_type") or "-")
        st.write("**Object ID:**", selected_approval.get("object_id") or "-")
        st.write("**Description:**", selected_approval.get("description") or "-")
        st.write("**Approver Notes:**", selected_approval.get("approver_notes") or "-")
        st.write("**Created At:**", selected_approval.get("created_at") or "-")
        st.write("**Updated At:**", selected_approval.get("updated_at") or "-")

        notes = st.text_area(
            "Approver Notes",
            placeholder="Write approval or rejection notes here.",
            height=100,
        )

        col1, col2, col3 = st.columns(3)

        with col1:
            approve_button = st.button(
                "Approve",
                type="primary",
            )

        with col2:
            reject_button = st.button(
                "Reject",
                type="secondary",
            )

        with col3:
            delete_button = st.button(
                "Delete Request",
                type="secondary",
            )

        if approve_button:
            response = approve_approval(
                approval_id=selected_approval["id"],
                notes=notes,
            )

            if response.status_code == 200:
                st.success("Approval request approved.")
                st.rerun()
            else:
                st.error("Failed to approve request.")

        if reject_button:
            response = reject_approval(
                approval_id=selected_approval["id"],
                notes=notes,
            )

            if response.status_code == 200:
                st.success("Approval request rejected.")
                st.rerun()
            else:
                st.error("Failed to reject request.")

        if delete_button:
            response = delete_approval(selected_approval["id"])

            if response.status_code == 200:
                st.success("Approval request deleted.")
                st.rerun()
            else:
                st.error("Failed to delete request.")

except requests.exceptions.RequestException as error:
    st.error("Backend is not running or Approvals API is unavailable.")
    st.code("uvicorn backend.main:app --reload", language="powershell")
    st.write(error)