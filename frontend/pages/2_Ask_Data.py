from typing import Any

import pandas as pd
import plotly.express as px
import requests
import streamlit as st


API_BASE_URL = "http://127.0.0.1:8000"


st.set_page_config(
    page_title="Ask Data",
    page_icon="🤖",
    layout="wide",
)


st.title("🤖 Ask Your Data")
st.write(
    "Select an uploaded dataset and ask a business question. "
    "The system will generate SQL, validate it, run it safely, "
    "show results, create an automatic chart, and let you save it to a dashboard."
)

st.divider()


def get_datasets() -> dict[str, Any]:
    response = requests.get(
        f"{API_BASE_URL}/questions/datasets",
        timeout=10,
    )
    response.raise_for_status()
    return response.json()


def get_dashboards() -> dict[str, Any]:
    response = requests.get(
        f"{API_BASE_URL}/dashboards",
        timeout=10,
    )
    response.raise_for_status()
    return response.json()


def clean_column_names(df: pd.DataFrame) -> pd.DataFrame:
    cleaned_df = df.copy()
    cleaned_df.columns = [str(column).strip() for column in cleaned_df.columns]
    return cleaned_df


def convert_possible_numeric_columns(df: pd.DataFrame) -> pd.DataFrame:
    converted_df = clean_column_names(df)

    text_column_keywords = [
        "candidate",
        "name",
        "party",
        "state",
        "constituency",
        "pc name",
        "category",
        "region",
        "market",
        "country",
    ]

    for column in converted_df.columns:
        column_lower = column.lower()

        if any(keyword in column_lower for keyword in text_column_keywords):
            continue

        cleaned_values = (
            converted_df[column]
            .astype(str)
            .str.strip()
            .str.replace(",", "", regex=False)
            .str.replace("%", "", regex=False)
            .str.replace("₹", "", regex=False)
            .str.replace("$", "", regex=False)
        )

        cleaned_values = cleaned_values.replace(
            {
                "-": None,
                "": None,
                "nan": None,
                "None": None,
                "NA": None,
                "N/A": None,
            }
        )

        numeric_values = pd.to_numeric(
            cleaned_values,
            errors="coerce",
        )

        if numeric_values.notna().sum() > 0:
            converted_df[column] = numeric_values

    return converted_df


def get_best_numeric_column(df: pd.DataFrame) -> str | None:
    numeric_columns = df.select_dtypes(include="number").columns.tolist()

    if not numeric_columns:
        return None

    priority_keywords = [
        "total votes",
        "votes",
        "vote",
        "count",
        "sales",
        "profit",
        "revenue",
        "amount",
        "price",
        "score",
        "quantity",
        "value",
    ]

    for keyword in priority_keywords:
        for column in numeric_columns:
            if keyword in column.lower():
                return column

    return numeric_columns[0]


def get_best_text_column(
    original_df: pd.DataFrame,
    numeric_column: str,
) -> str | None:
    possible_text_columns = [
        column
        for column in original_df.columns
        if column != numeric_column
    ]

    if not possible_text_columns:
        return None

    priority_keywords = [
        "candidate",
        "candidate name",
        "name",
        "party",
        "state",
        "constituency",
        "pc name",
        "category",
        "region",
        "market",
        "country",
    ]

    for keyword in priority_keywords:
        for column in possible_text_columns:
            if keyword in column.lower():
                return column

    return possible_text_columns[0]


def create_auto_chart(df: pd.DataFrame):
    if df.empty:
        return None

    original_df = clean_column_names(df)
    chart_df = convert_possible_numeric_columns(original_df)

    numeric_column = get_best_numeric_column(chart_df)

    if numeric_column is None:
        first_column = original_df.columns[0]

        count_df = (
            original_df[first_column]
            .astype(str)
            .value_counts()
            .reset_index()
        )

        count_df.columns = [first_column, "Count"]

        return px.bar(
            count_df.head(15),
            x=first_column,
            y="Count",
            title=f"Count by {first_column}",
        )

    text_column = get_best_text_column(
        original_df=original_df,
        numeric_column=numeric_column,
    )

    if text_column:
        plot_df = pd.DataFrame(
            {
                text_column: original_df[text_column].astype(str),
                numeric_column: chart_df[numeric_column],
            }
        )

        plot_df = (
            plot_df.dropna()
            .sort_values(by=numeric_column, ascending=False)
            .head(10)
        )

        if not plot_df.empty:
            return px.bar(
                plot_df,
                x=text_column,
                y=numeric_column,
                title=f"Top 10 {text_column} by {numeric_column}",
            )

    plot_df = chart_df[[numeric_column]].dropna().copy()

    if not plot_df.empty:
        plot_df["Rank"] = range(1, len(plot_df) + 1)

        return px.bar(
            plot_df.head(10),
            x="Rank",
            y=numeric_column,
            title=f"Top 10 values by {numeric_column}",
        )

    return None


def show_result(result: dict[str, Any]) -> None:
    st.success(result["message"])

    col1, col2 = st.columns(2)

    with col1:
        st.metric("Rows Returned", result["row_count"])

    with col2:
        st.metric("Execution Time", f"{result['execution_time_ms']} ms")

    st.subheader("Generated SQL")
    st.code(result["generated_sql"], language="sql")

    ai_explanation = result.get("ai_explanation")

    if ai_explanation:
        st.subheader("AI Explanation")
        st.info(ai_explanation)

    st.subheader("Result Preview")

    result_preview = result.get("result_preview", [])
    result_df = pd.DataFrame(result_preview)
    result_df = clean_column_names(result_df)

    if result_df.empty:
        st.info("No rows returned.")
        return

    st.dataframe(
        result_df,
        use_container_width=True,
    )

    st.subheader("Automatic Chart")

    chart = create_auto_chart(result_df)

    if chart is not None:
        st.plotly_chart(
            chart,
            use_container_width=True,
        )
    else:
        st.warning("No suitable chart could be created for this result.")

    st.divider()

    st.subheader("Save Result to Dashboard")

    try:
        dashboards_response = get_dashboards()
        dashboards = dashboards_response.get("dashboards", [])

        if not dashboards:
            st.warning("No dashboards found. Create one from the Dashboards page first.")
            return

        dashboard_options = {
            f"{dashboard['name']} | {dashboard['status']}": dashboard["id"]
            for dashboard in dashboards
        }

        selected_dashboard_label = st.selectbox(
            "Select Dashboard",
            options=list(dashboard_options.keys()),
        )

        selected_dashboard_id = dashboard_options[selected_dashboard_label]

        widget_title = st.text_input(
            "Widget Title",
            value=result["question"][:80],
        )

        widget_type = st.selectbox(
            "Widget Type",
            options=["chart", "table", "kpi"],
        )

        widget_description = st.text_area(
            "Widget Description",
            value=(
                f"Question: {result['question']}\n"
                f"Dataset: {result['dataset']}"
            ),
            height=100,
        )

        save_widget_button = st.button(
            "Save This Result to Dashboard",
            type="primary",
        )

        if save_widget_button:
            payload = {
                "dashboard_id": selected_dashboard_id,
                "title": widget_title,
                "widget_type": widget_type,
                "description": widget_description,
                "data_config": {
                    "question": result["question"],
                    "dataset": result["dataset"],
                    "generated_sql": result["generated_sql"],
                    "columns": result["columns"],
                    "result_preview": result_preview,
                },
                "visualization_config": {
                    "auto_chart": chart is not None,
                    "chart_engine": "plotly",
                },
                "position_x": 0,
                "position_y": 0,
                "width": 6,
                "height": 4,
            }

            save_response = requests.post(
                f"{API_BASE_URL}/dashboards/widgets",
                json=payload,
                timeout=10,
            )

            if save_response.status_code == 200:
                st.success("Result saved to dashboard successfully.")
            else:
                try:
                    error_detail = save_response.json().get(
                        "detail",
                        "Failed to save widget.",
                    )
                except Exception:
                    error_detail = save_response.text

                st.error(error_detail)

    except requests.exceptions.RequestException as error:
        st.error("Could not connect to dashboard API.")
        st.write(error)


try:
    datasets_response = get_datasets()
    datasets = datasets_response.get("datasets", [])

    if not datasets:
        st.warning("No datasets found. Upload a CSV first from the Data Sources page.")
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

    question = st.text_area(
        "Ask a question",
        placeholder=(
            "Example: Show top 10 candidates by total votes / "
            "Which candidate has the highest votes?"
        ),
        height=120,
    )

    ask_button = st.button(
        "Ask Data",
        type="primary",
    )

    if ask_button:
        if not question.strip():
            st.error("Please enter a question.")
            st.stop()

        with st.spinner("Generating SQL and running analysis..."):
            response = requests.post(
                f"{API_BASE_URL}/questions/ask",
                json={
                    "dataset_id": selected_dataset_id,
                    "question": question,
                },
                timeout=120,
            )

        if response.status_code == 200:
            result = response.json()

            st.session_state["last_ask_result"] = result
            st.session_state["last_dataset_label"] = selected_dataset_label

        else:
            try:
                error_detail = response.json().get("detail", "Unknown error")
            except Exception:
                error_detail = response.text

            st.error("Ask Data failed.")
            st.write(error_detail)

    if "last_ask_result" in st.session_state:
        show_result(st.session_state["last_ask_result"])

except requests.exceptions.RequestException as error:
    st.error("Could not connect to backend.")
    st.code("uvicorn backend.main:app --reload", language="powershell")
    st.write(error)