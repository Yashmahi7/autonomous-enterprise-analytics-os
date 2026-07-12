import requests
import streamlit as st


API_BASE_URL = "http://127.0.0.1:8000"


st.set_page_config(
    page_title="Data Sources",
    page_icon="📁",
    layout="wide",
)


st.title("📁 Data Sources")
st.write("Upload CSV or Excel files and register them in the metadata database.")

st.divider()


uploaded_file = st.file_uploader(
    "Upload a CSV or Excel file",
    type=["csv", "xlsx", "xls"],
)

if uploaded_file is not None:
    st.info(f"Selected file: {uploaded_file.name}")

    if st.button("Upload and Save Metadata"):
        files = {
            "file": (
                uploaded_file.name,
                uploaded_file.getvalue(),
                uploaded_file.type,
            )
        }

        try:
            response = requests.post(
                f"{API_BASE_URL}/sources/upload-file",
                files=files,
                timeout=60,
            )

            if response.status_code == 200:
                result = response.json()

                st.success(result["message"])

                col1, col2 = st.columns(2)

                with col1:
                    st.metric("Rows", result["rows"])

                with col2:
                    st.metric("Columns", result["columns"])

                st.subheader("Detected Columns")

                for column in result["column_names"]:
                    st.write(f"✅ {column}")

            else:
                st.error(response.json().get("detail", "Upload failed."))

        except requests.exceptions.RequestException as error:
            st.error(f"Could not connect to backend: {error}")


st.divider()


st.subheader("Registered Data Sources")

try:
    response = requests.get(
        f"{API_BASE_URL}/sources",
        timeout=10,
    )

    if response.status_code == 200:
        data = response.json()

        st.metric("Total Data Sources", data["total"])

        if data["data_sources"]:
            st.dataframe(
                data["data_sources"],
                use_container_width=True,
            )
        else:
            st.info("No data sources uploaded yet.")

    else:
        st.error("Could not fetch data sources.")

except requests.exceptions.RequestException:
    st.warning("Backend is not running. Start it first.")