from typing import Any

import pandas as pd
import requests
import streamlit as st


API_BASE_URL = "http://127.0.0.1:8000"


st.set_page_config(
    page_title="Security & Roles",
    page_icon="🔐",
    layout="wide",
)


st.title("🔐 Security & Roles")
st.write(
    "Manage users, roles, and feature-level permissions for the analytics platform."
)

st.divider()


def get_roles() -> dict[str, Any]:
    response = requests.get(
        f"{API_BASE_URL}/security-center/roles",
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def get_users() -> dict[str, Any]:
    response = requests.get(
        f"{API_BASE_URL}/security-center/users",
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def create_role(payload: dict[str, Any]) -> requests.Response:
    return requests.post(
        f"{API_BASE_URL}/security-center/roles",
        json=payload,
        timeout=60,
    )


def create_user(payload: dict[str, Any]) -> requests.Response:
    return requests.post(
        f"{API_BASE_URL}/security-center/users",
        json=payload,
        timeout=60,
    )


def seed_roles() -> requests.Response:
    return requests.post(
        f"{API_BASE_URL}/security-center/seed-roles",
        timeout=60,
    )


def create_sample_user() -> requests.Response:
    return requests.post(
        f"{API_BASE_URL}/security-center/sample-user",
        timeout=60,
    )


def delete_user(user_id: str) -> requests.Response:
    return requests.delete(
        f"{API_BASE_URL}/security-center/users/{user_id}",
        timeout=30,
    )


def delete_role(role_id: str) -> requests.Response:
    return requests.delete(
        f"{API_BASE_URL}/security-center/roles/{role_id}",
        timeout=30,
    )


def show_api_error(response: requests.Response, default_message: str) -> None:
    try:
        error_detail = response.json().get("detail", default_message)
    except Exception:
        error_detail = response.text or default_message

    st.error(error_detail)


tab1, tab2, tab3 = st.tabs(
    [
        "Roles",
        "Users",
        "Access Matrix",
    ]
)


with tab1:
    st.subheader("Create New Role")

    with st.form("create_role_form"):
        role_name = st.text_input(
            "Role Name",
            placeholder="Example: Data Manager",
        )

        description = st.text_area(
            "Description",
            placeholder="Explain what this role can do.",
            height=80,
        )

        st.write("Permissions")

        col1, col2 = st.columns(2)

        with col1:
            can_upload_data = st.checkbox("Can Upload Data")
            can_ask_data = st.checkbox("Can Ask Data", value=True)
            can_create_dashboard = st.checkbox("Can Create Dashboard")
            can_manage_metrics = st.checkbox("Can Manage Metrics")

        with col2:
            can_approve_requests = st.checkbox("Can Approve Requests")
            can_generate_reports = st.checkbox("Can Generate Reports")
            can_manage_connectors = st.checkbox("Can Manage Connectors")
            can_manage_security = st.checkbox("Can Manage Security")

        status = st.selectbox(
            "Status",
            options=["active", "inactive"],
        )

        create_role_button = st.form_submit_button(
            "Create Role",
            type="primary",
        )

    if create_role_button:
        if not role_name.strip():
            st.error("Role name is required.")
        else:
            payload = {
                "role_name": role_name,
                "description": description,
                "can_upload_data": can_upload_data,
                "can_ask_data": can_ask_data,
                "can_create_dashboard": can_create_dashboard,
                "can_manage_metrics": can_manage_metrics,
                "can_approve_requests": can_approve_requests,
                "can_generate_reports": can_generate_reports,
                "can_manage_connectors": can_manage_connectors,
                "can_manage_security": can_manage_security,
                "status": status,
            }

            try:
                response = create_role(payload)

                if response.status_code == 200:
                    st.success("Role created successfully.")
                    st.rerun()
                else:
                    show_api_error(response, "Failed to create role.")

            except requests.exceptions.RequestException as error:
                st.error("Could not connect to backend.")
                st.write(error)

    st.divider()

    if st.button("Create Sample Roles"):
        try:
            with st.spinner("Creating sample roles... please wait."):
                response = seed_roles()

            if response.status_code == 200:
                result = response.json()

                st.success(
                    f"Sample roles processed. Created: {result.get('created', 0)}, "
                    f"skipped existing: {result.get('skipped_existing', 0)}."
                )

                st.rerun()
            else:
                show_api_error(response, "Failed to create sample roles.")

        except requests.exceptions.ReadTimeout:
            st.error(
                "Request timed out. Backend may still be processing. "
                "Refresh the page once and check if roles were created."
            )

        except requests.exceptions.RequestException as error:
            st.error("Could not connect to backend.")
            st.write(error)

    st.divider()

    st.subheader("Available Roles")

    try:
        roles_response = get_roles()
        roles = roles_response.get("roles", [])

        if not roles:
            st.info("No roles created yet.")
        else:
            roles_df = pd.DataFrame(roles)

            st.dataframe(
                roles_df,
                use_container_width=True,
            )

            role_options = {
                f"{role['role_name']} | {role['status']}": role
                for role in roles
            }

            selected_role_label = st.selectbox(
                "Select Role to Delete",
                options=list(role_options.keys()),
            )

            selected_role = role_options[selected_role_label]

            if st.button("Delete Selected Role"):
                try:
                    response = delete_role(selected_role["id"])

                    if response.status_code == 200:
                        st.success("Role deleted successfully.")
                        st.rerun()
                    else:
                        show_api_error(response, "Failed to delete role.")

                except requests.exceptions.RequestException as error:
                    st.error("Could not connect to backend.")
                    st.write(error)

    except requests.exceptions.RequestException as error:
        st.error("Could not load roles.")
        st.write(error)


with tab2:
    st.subheader("Create New User")

    try:
        roles_response = get_roles()
        roles = roles_response.get("roles", [])
        role_names = [role["role_name"] for role in roles]

        if not role_names:
            st.warning("No roles found. Create sample roles first.")
            role_names = ["Viewer"]

    except requests.exceptions.RequestException:
        role_names = ["Viewer"]

    with st.form("create_user_form"):
        full_name = st.text_input(
            "Full Name",
            placeholder="Example: Yashraj Patra",
        )

        email = st.text_input(
            "Email",
            placeholder="Example: user@example.com",
        )

        role_name = st.selectbox(
            "Role",
            options=role_names,
        )

        status = st.selectbox(
            "User Status",
            options=["active", "inactive"],
        )

        create_user_button = st.form_submit_button(
            "Create User",
            type="primary",
        )

    if create_user_button:
        if not full_name.strip() or not email.strip():
            st.error("Full name and email are required.")
        else:
            payload = {
                "full_name": full_name,
                "email": email,
                "role_name": role_name,
                "status": status,
            }

            try:
                response = create_user(payload)

                if response.status_code == 200:
                    st.success("User created successfully.")
                    st.rerun()
                else:
                    show_api_error(response, "Failed to create user.")

            except requests.exceptions.RequestException as error:
                st.error("Could not connect to backend.")
                st.write(error)

    st.divider()

    if st.button("Create Sample User"):
        try:
            with st.spinner("Creating sample user... please wait."):
                response = create_sample_user()

            if response.status_code == 200:
                st.success(response.json().get("message", "Sample user processed."))
                st.rerun()
            else:
                show_api_error(response, "Failed to create sample user.")

        except requests.exceptions.ReadTimeout:
            st.error(
                "Request timed out. Backend may still be processing. "
                "Refresh the page once and check if user was created."
            )

        except requests.exceptions.RequestException as error:
            st.error("Could not connect to backend.")
            st.write(error)

    st.divider()

    st.subheader("Available Users")

    try:
        users_response = get_users()
        users = users_response.get("users", [])

        if not users:
            st.info("No users created yet.")
        else:
            users_df = pd.DataFrame(users)

            st.dataframe(
                users_df,
                use_container_width=True,
            )

            user_options = {
                f"{user['full_name']} | {user['email']} | {user['role_name']}": user
                for user in users
            }

            selected_user_label = st.selectbox(
                "Select User to Delete",
                options=list(user_options.keys()),
            )

            selected_user = user_options[selected_user_label]

            if st.button("Delete Selected User"):
                try:
                    response = delete_user(selected_user["id"])

                    if response.status_code == 200:
                        st.success("User deleted successfully.")
                        st.rerun()
                    else:
                        show_api_error(response, "Failed to delete user.")

                except requests.exceptions.RequestException as error:
                    st.error("Could not connect to backend.")
                    st.write(error)

    except requests.exceptions.RequestException as error:
        st.error("Could not load users.")
        st.write(error)


with tab3:
    st.subheader("Access Matrix")

    try:
        roles_response = get_roles()
        roles = roles_response.get("roles", [])

        if not roles:
            st.info("No roles available. Create sample roles first.")
        else:
            access_rows = []

            permissions = [
                "can_upload_data",
                "can_ask_data",
                "can_create_dashboard",
                "can_manage_metrics",
                "can_approve_requests",
                "can_generate_reports",
                "can_manage_connectors",
                "can_manage_security",
            ]

            for role in roles:
                row = {
                    "role_name": role["role_name"],
                    "description": role.get("description"),
                }

                for permission in permissions:
                    row[permission] = "✅" if role.get(permission) else "❌"

                access_rows.append(row)

            access_df = pd.DataFrame(access_rows)

            st.dataframe(
                access_df,
                use_container_width=True,
            )

    except requests.exceptions.RequestException as error:
        st.error("Could not load access matrix.")
        st.write(error)