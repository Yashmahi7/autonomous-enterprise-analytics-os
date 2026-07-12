from typing import Any

import pandas as pd
import requests
import streamlit as st


API_BASE_URL = "http://127.0.0.1:8000"


st.set_page_config(
    page_title="Corrections Center",
    page_icon="🧠",
    layout="wide",
)


st.title("🧠 Corrections Center")
st.write(
    "Store user corrections so the analytics system can learn from previous mistakes."
)

st.divider()


def get_corrections() -> dict[str, Any]:
    response = requests.get(
        f"{API_BASE_URL}/corrections-center",
        timeout=10,
    )
    response.raise_for_status()
    return response.json()


def create_correction(payload: dict[str, Any]) -> requests.Response:
    return requests.post(
        f"{API_BASE_URL}/corrections-center",
        json=payload,
        timeout=10,
    )


def create_sample_correction() -> requests.Response:
    return requests.post(
        f"{API_BASE_URL}/corrections-center/sample",
        timeout=10,
    )


def delete_correction(correction_id: str) -> requests.Response:
    return requests.delete(
        f"{API_BASE_URL}/corrections-center/{correction_id}",
        timeout=10,
    )


st.subheader("Create New Correction")

with st.form("create_correction_form"):
    question = st.text_area(
        "Original Question",
        placeholder="Example: Show top 10 candidates by total votes",
        height=80,
    )

    correction_type = st.selectbox(
        "Correction Type",
        options=["sql", "metric", "chart", "business_logic", "other"],
    )

    status = st.selectbox(
        "Status",
        options=["active", "inactive"],
    )

    wrong_sql = st.text_area(
        "Wrong SQL / Wrong Output",
        placeholder="Paste wrong SQL or wrong output here",
        height=120,
    )

    corrected_sql = st.text_area(
        "Corrected SQL / Correct Output",
        placeholder="Paste corrected SQL or corrected output here",
        height=120,
    )

    explanation = st.text_area(
        "Explanation",
        placeholder="Explain what was wrong and how it was corrected.",
        height=100,
    )

    create_button = st.form_submit_button(
        "Save Correction",
        type="primary",
    )

if create_button:
    if not question.strip():
        st.error("Question is required.")
    else:
        payload = {
            "question": question,
            "wrong_sql": wrong_sql,
            "corrected_sql": corrected_sql,
            "correction_type": correction_type,
            "explanation": explanation,
            "status": status,
        }

        try:
            response = create_correction(payload)

            if response.status_code == 200:
                st.success("Correction saved successfully.")
                st.rerun()
            else:
                try:
                    error_detail = response.json().get(
                        "detail",
                        "Failed to save correction.",
                    )
                except Exception:
                    error_detail = response.text

                st.error(error_detail)

        except requests.exceptions.RequestException as error:
            st.error("Could not connect to backend.")
            st.write(error)


st.divider()

if st.button("Create Sample Correction"):
    try:
        response = create_sample_correction()

        if response.status_code == 200:
            st.success("Sample correction created.")
            st.rerun()
        else:
            st.error("Failed to create sample correction.")

    except requests.exceptions.RequestException as error:
        st.error("Could not connect to backend.")
        st.write(error)


st.divider()

st.subheader("Saved Corrections")

try:
    corrections_response = get_corrections()
    corrections = corrections_response.get("corrections", [])

    if not corrections:
        st.info("No corrections saved yet.")
        st.stop()

    corrections_df = pd.DataFrame(corrections)

    visible_columns = [
        "id",
        "question",
        "correction_type",
        "status",
        "explanation",
        "created_at",
    ]

    visible_columns = [
        column
        for column in visible_columns
        if column in corrections_df.columns
    ]

    st.dataframe(
        corrections_df[visible_columns],
        use_container_width=True,
    )

    st.divider()

    st.subheader("Correction Details")

    correction_options = {
        f"{correction['question'][:70]} | {correction['correction_type']} | {correction['status']}": correction
        for correction in corrections
    }

    selected_correction_label = st.selectbox(
        "Select Correction",
        options=list(correction_options.keys()),
    )

    selected_correction = correction_options[selected_correction_label]

    with st.container(border=True):
        st.markdown("### Correction Details")

        col1, col2 = st.columns(2)

        with col1:
            st.metric("Type", selected_correction.get("correction_type") or "-")

        with col2:
            st.metric("Status", selected_correction.get("status") or "-")

        st.write("**Question:**")
        st.write(selected_correction.get("question") or "-")

        st.write("**Explanation:**")
        st.write(selected_correction.get("explanation") or "-")

        st.write("**Wrong SQL / Wrong Output:**")
        st.code(selected_correction.get("wrong_sql") or "-", language="sql")

        st.write("**Corrected SQL / Correct Output:**")
        st.code(selected_correction.get("corrected_sql") or "-", language="sql")

        if st.button("Delete Selected Correction"):
            response = delete_correction(selected_correction["id"])

            if response.status_code == 200:
                st.success("Correction deleted successfully.")
                st.rerun()
            else:
                st.error("Failed to delete correction.")

except requests.exceptions.RequestException as error:
    st.error("Backend is not running or Corrections Center API is unavailable.")
    st.code("uvicorn backend.main:app --reload", language="powershell")
    st.write(error)