import json
from typing import Any

import pandas as pd
import plotly.express as px
import requests
import streamlit as st


API_BASE_URL = "http://127.0.0.1:8000"


st.set_page_config(
    page_title="Dashboards",
    page_icon="📊",
    layout="wide",
)


st.title("📊 Dashboards")
st.write("Create dashboards and view saved analytics widgets.")

st.divider()


def get_dashboards() -> dict[str, Any]:
    response = requests.get(
        f"{API_BASE_URL}/dashboards",
        timeout=10,
    )
    response.raise_for_status()
    return response.json()


def get_dashboard_detail(dashboard_id: str) -> dict[str, Any]:
    response = requests.get(
        f"{API_BASE_URL}/dashboards/{dashboard_id}",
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


def create_auto_chart(df: pd.DataFrame, title: str):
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
            title=title,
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
                title=title,
            )

    plot_df = chart_df[[numeric_column]].dropna().copy()

    if not plot_df.empty:
        plot_df["Rank"] = range(1, len(plot_df) + 1)

        return px.bar(
            plot_df.head(10),
            x="Rank",
            y=numeric_column,
            title=title,
        )

    return None


def safe_dict(value: Any) -> dict:
    if value is None:
        return {}

    if isinstance(value, dict):
        return value

    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return {}

    return {}


def render_kpi(df: pd.DataFrame) -> None:
    chart_df = convert_possible_numeric_columns(df)
    numeric_column = get_best_numeric_column(chart_df)

    if numeric_column is None:
        st.info("No numeric value found for KPI.")
        return

    value = chart_df[numeric_column].dropna().iloc[0]

    st.metric(
        label=numeric_column,
        value=f"{value:,.0f}" if isinstance(value, (int, float)) else value,
    )


def render_widget(widget: dict[str, Any]) -> None:
    with st.container(border=True):
        st.markdown(f"### {widget['title']}")

        col1, col2 = st.columns(2)

        with col1:
            st.write(f"**Type:** {widget['widget_type']}")

        with col2:
            st.write(f"**Status:** {widget['status']}")

        if widget.get("description"):
            st.write(widget["description"])

        data_config = safe_dict(widget.get("data_config"))
        result_preview = data_config.get("result_preview", [])

        if not result_preview:
            st.info(
                "This widget has no saved result data yet. "
                "Manual widgets only store title and description."
            )
            st.caption(
                f"Position: ({widget['position_x']}, {widget['position_y']}) | "
                f"Size: {widget['width']} × {widget['height']}"
            )
            return

        result_df = pd.DataFrame(result_preview)
        result_df = clean_column_names(result_df)

        widget_type = widget["widget_type"]

        if widget_type == "chart":
            chart = create_auto_chart(
                result_df,
                title=widget["title"],
            )

            if chart is not None:
                st.plotly_chart(
                    chart,
                    use_container_width=True,
                )
            else:
                st.warning("Chart could not be created from saved result.")

        elif widget_type == "table":
            st.dataframe(
                result_df,
                use_container_width=True,
            )

        elif widget_type == "kpi":
            render_kpi(result_df)

        else:
            st.dataframe(
                result_df,
                use_container_width=True,
            )

        with st.expander("View saved result data"):
            st.dataframe(
                result_df,
                use_container_width=True,
            )

        saved_sql = data_config.get("generated_sql")

        if saved_sql:
            with st.expander("View generated SQL"):
                st.code(saved_sql, language="sql")

        st.caption(
            f"Position: ({widget['position_x']}, {widget['position_y']}) | "
            f"Size: {widget['width']} × {widget['height']}"
        )


st.subheader("Create New Dashboard")

with st.form("create_dashboard_form"):
    dashboard_name = st.text_input(
        "Dashboard Name",
        placeholder="Example: Election Analysis Dashboard",
    )

    dashboard_description = st.text_area(
        "Description",
        placeholder="Short description of this dashboard",
        height=100,
    )

    create_dashboard_button = st.form_submit_button(
        "Create Dashboard",
        type="primary",
    )

if create_dashboard_button:
    if not dashboard_name.strip():
        st.error("Please enter dashboard name.")
    else:
        try:
            response = requests.post(
                f"{API_BASE_URL}/dashboards",
                json={
                    "name": dashboard_name,
                    "description": dashboard_description,
                },
                timeout=10,
            )

            if response.status_code == 200:
                st.success("Dashboard created successfully.")
                st.rerun()
            else:
                try:
                    error_detail = response.json().get(
                        "detail",
                        "Failed to create dashboard.",
                    )
                except Exception:
                    error_detail = response.text

                st.error(error_detail)

        except requests.exceptions.RequestException as error:
            st.error("Could not connect to backend.")
            st.write(error)


st.divider()

st.subheader("Available Dashboards")

try:
    dashboards_response = get_dashboards()
    dashboards = dashboards_response.get("dashboards", [])

    if not dashboards:
        st.info("No dashboards created yet.")
        st.stop()

    dashboards_df = pd.DataFrame(dashboards)

    st.dataframe(
        dashboards_df,
        use_container_width=True,
    )

    dashboard_options = {
        f"{dashboard['name']} | {dashboard['status']}": dashboard["id"]
        for dashboard in dashboards
    }

    selected_dashboard_label = st.selectbox(
        "Select Dashboard",
        options=list(dashboard_options.keys()),
    )

    selected_dashboard_id = dashboard_options[selected_dashboard_label]

    st.divider()

    dashboard_detail = get_dashboard_detail(selected_dashboard_id)

    dashboard = dashboard_detail["dashboard"]
    widgets = dashboard_detail["widgets"]

    st.markdown(f"# {dashboard['name']}")

    if dashboard.get("description"):
        st.write(dashboard["description"])

    st.metric("Total Widgets", len(widgets))

    if widgets:
        for widget in widgets:
            render_widget(widget)
    else:
        st.info("No widgets added to this dashboard yet.")

except requests.exceptions.RequestException as error:
    st.error("Backend is not running or dashboard API is unavailable.")
    st.code("uvicorn backend.main:app --reload", language="powershell")
    st.write(error)