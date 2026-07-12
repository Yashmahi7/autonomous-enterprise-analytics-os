from typing import Any

import pandas as pd
import requests
import streamlit as st


API_BASE_URL = "http://127.0.0.1:8000"


st.set_page_config(
    page_title="Database Connectors",
    page_icon="🗄️",
    layout="wide",
)


st.title("🗄️ Database Connectors")
st.write(
    "Create and test database connections for SQLite, PostgreSQL, and MySQL."
)

st.divider()


def get_connectors() -> dict[str, Any]:
    response = requests.get(
        f"{API_BASE_URL}/database-connectors",
        timeout=10,
    )
    response.raise_for_status()
    return response.json()


def create_connector(payload: dict[str, Any]) -> requests.Response:
    return requests.post(
        f"{API_BASE_URL}/database-connectors",
        json=payload,
        timeout=10,
    )


def create_sample_local_connector() -> requests.Response:
    return requests.post(
        f"{API_BASE_URL}/database-connectors/sample-local",
        timeout=10,
    )


def test_connector(connector_id: str) -> requests.Response:
    return requests.post(
        f"{API_BASE_URL}/database-connectors/{connector_id}/test",
        timeout=20,
    )


def get_connector_tables(connector_id: str) -> requests.Response:
    return requests.get(
        f"{API_BASE_URL}/database-connectors/{connector_id}/tables",
        timeout=20,
    )


def delete_connector(connector_id: str) -> requests.Response:
    return requests.delete(
        f"{API_BASE_URL}/database-connectors/{connector_id}",
        timeout=10,
    )


st.subheader("Create New Database Connector")

with st.form("create_database_connector_form"):
    col1, col2 = st.columns(2)

    with col1:
        name = st.text_input(
            "Connector Name",
            placeholder="Example: Company PostgreSQL Database",
        )

        database_type = st.selectbox(
            "Database Type",
            options=["sqlite", "postgresql", "mysql"],
        )

        connection_url = st.text_input(
            "Connection URL",
            placeholder="Optional. Example: sqlite:///storage/metadata.db",
            type="password",
        )

    with col2:
        host = st.text_input(
            "Host",
            placeholder="Example: localhost",
        )

        port = st.number_input(
            "Port",
            min_value=0,
            value=0,
        )

        database_name = st.text_input(
            "Database Name / SQLite Path",
            placeholder="Example: storage/metadata.db",
        )

    col3, col4 = st.columns(2)

    with col3:
        username = st.text_input(
            "Username",
            placeholder="Optional",
        )

    with col4:
        password = st.text_input(
            "Password",
            placeholder="Optional",
            type="password",
        )

    status = st.selectbox(
        "Status",
        options=["active", "inactive"],
    )

    create_button = st.form_submit_button(
        "Create Connector",
        type="primary",
    )

if create_button:
    if not name.strip():
        st.error("Connector name is required.")
    else:
        payload = {
            "name": name,
            "database_type": database_type,
            "connection_url": connection_url or None,
            "host": host or None,
            "port": int(port) if port else None,
            "database_name": database_name or None,
            "username": username or None,
            "password": password or None,
            "status": status,
        }

        try:
            response = create_connector(payload)

            if response.status_code == 200:
                st.success("Database connector created successfully.")
                st.rerun()
            else:
                try:
                    error_detail = response.json().get(
                        "detail",
                        "Failed to create connector.",
                    )
                except Exception:
                    error_detail = response.text

                st.error(error_detail)

        except requests.exceptions.RequestException as error:
            st.error("Could not connect to backend.")
            st.write(error)


st.divider()

if st.button("Create Sample Local Metadata Connector"):
    try:
        response = create_sample_local_connector()

        if response.status_code == 200:
            st.success("Sample local connector created.")
            st.rerun()
        else:
            st.error("Failed to create sample connector.")

    except requests.exceptions.RequestException as error:
        st.error("Could not connect to backend.")
        st.write(error)


st.divider()

st.subheader("Available Database Connectors")

try:
    connectors_response = get_connectors()
    connectors = connectors_response.get("connectors", [])

    if not connectors:
        st.info("No database connectors created yet.")
        st.stop()

    connectors_df = pd.DataFrame(connectors)

    visible_columns = [
        "id",
        "name",
        "database_type",
        "connection_url",
        "host",
        "port",
        "database_name",
        "username",
        "status",
        "last_test_status",
        "last_error",
        "created_at",
    ]

    visible_columns = [
        column
        for column in visible_columns
        if column in connectors_df.columns
    ]

    st.dataframe(
        connectors_df[visible_columns],
        use_container_width=True,
    )

    st.divider()

    st.subheader("Connector Details")

    connector_options = {
        f"{connector['name']} | {connector['database_type']} | {connector.get('last_test_status')}": connector
        for connector in connectors
    }

    selected_connector_label = st.selectbox(
        "Select Connector",
        options=list(connector_options.keys()),
    )

    selected_connector = connector_options[selected_connector_label]

    with st.container(border=True):
        st.markdown(f"### {selected_connector['name']}")

        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Database Type", selected_connector.get("database_type"))

        with col2:
            st.metric("Status", selected_connector.get("status"))

        with col3:
            st.metric("Last Test", selected_connector.get("last_test_status") or "-")

        st.write("**Database Name:**", selected_connector.get("database_name") or "-")
        st.write("**Host:**", selected_connector.get("host") or "-")
        st.write("**Port:**", selected_connector.get("port") or "-")
        st.write("**Username:**", selected_connector.get("username") or "-")
        st.write("**Connection URL:**", selected_connector.get("connection_url") or "-")

        if selected_connector.get("last_error"):
            st.error(selected_connector["last_error"])

        col1, col2, col3 = st.columns(3)

        with col1:
            test_button = st.button(
                "Test Connection",
                type="primary",
            )

        with col2:
            tables_button = st.button(
                "Show Tables",
            )

        with col3:
            delete_button = st.button(
                "Delete Connector",
            )

        if test_button:
            response = test_connector(selected_connector["id"])

            if response.status_code == 200:
                st.success("Connection test successful.")
                st.rerun()
            else:
                try:
                    error_detail = response.json().get(
                        "detail",
                        "Connection test failed.",
                    )
                except Exception:
                    error_detail = response.text

                st.error(error_detail)

        if tables_button:
            response = get_connector_tables(selected_connector["id"])

            if response.status_code == 200:
                tables_result = response.json()

                st.success(
                    f"Found {tables_result['total_tables']} tables."
                )

                tables_df = pd.DataFrame(
                    {
                        "tables": tables_result["tables"],
                    }
                )

                st.dataframe(
                    tables_df,
                    use_container_width=True,
                )
            else:
                try:
                    error_detail = response.json().get(
                        "detail",
                        "Failed to load tables.",
                    )
                except Exception:
                    error_detail = response.text

                st.error(error_detail)

        if delete_button:
            response = delete_connector(selected_connector["id"])

            if response.status_code == 200:
                st.success("Connector deleted successfully.")
                st.rerun()
            else:
                st.error("Failed to delete connector.")

except requests.exceptions.RequestException as error:
    st.error("Backend is not running or Database Connectors API is unavailable.")
    st.code("uvicorn backend.main:app --reload", language="powershell")
    st.write(error)