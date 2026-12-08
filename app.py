
import streamlit as st
import pandas as pd
import tempfile
from pathlib import Path
from datetime import datetime

from config import INVALID_FILE, FAILED_FILE
from main import run_customer_upsert


# ==========================================================
# PAGE CONFIGURATION
# ==========================================================

st.set_page_config(
    page_title="Bulk Customer Data Upsert",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ==========================================================
# SESSION STATE
# ==========================================================

if "last_processing_result" not in st.session_state:
    st.session_state["last_processing_result"] = None

if "processing_history" not in st.session_state:
    st.session_state["processing_history"] = []


# ==========================================================
# HELPER FUNCTION - NORMALIZE CSV HEADERS
# ==========================================================

def normalize_csv_columns(dataframe):
    """
    Normalize CSV column names to support headers such as:
    Customer ID, customer-id, customer_id and BOM headers.
    """

    dataframe.columns = (
        dataframe.columns.astype(str)
        .str.strip()
        .str.lstrip("\ufeff")
        .str.lower()
        .str.replace(r"[\s\-]+", "_", regex=True)
    )

    return dataframe


# ==========================================================
# CUSTOM CSS
# ==========================================================

st.markdown("""
<style>

/* -------- MAIN APPLICATION -------- */

.stApp {
    background-color: #F3F6FB;
    color: #172B4D;
}

[data-testid="stAppViewContainer"] {
    background-color: #F3F6FB;
}

.block-container {
    padding-top: 2rem;
    padding-bottom: 2rem;
    max-width: 1450px;
}

/* -------- TYPOGRAPHY -------- */

h1, h2, h3, h4 {
    color: #17365D !important;
    font-weight: 700 !important;
}

p {
    color: #34465E;
}

.main-title {
    font-size: 34px;
    font-weight: 750;
    color: #17365D !important;
    margin-bottom: 5px;
}

.sub-title {
    font-size: 15px;
    color: #64748B !important;
    margin-bottom: 20px;
}

.section-title {
    font-size: 22px;
    font-weight: 700;
    color: #17365D !important;
}

/* -------- SIDEBAR -------- */

section[data-testid="stSidebar"] {
    background-color: #142B49;
    border-right: 1px solid #243F60;
}

section[data-testid="stSidebar"] * {
    color: #EAF1F8;
}

section[data-testid="stSidebar"] h1,
section[data-testid="stSidebar"] h2,
section[data-testid="stSidebar"] h3 {
    color: #FFFFFF !important;
}

section[data-testid="stSidebar"] p {
    color: #B8C9DC !important;
}

section[data-testid="stSidebar"] hr {
    border-color: #38506D;
}

/* Sidebar navigation */

section[data-testid="stSidebar"] [data-testid="stRadio"] label {
    color: #EAF1F8 !important;
    font-weight: 500;
}

section[data-testid="stSidebar"] [data-testid="stRadio"] label p {
    color: #EAF1F8 !important;
}

/* -------- METRIC CARDS -------- */

div[data-testid="stMetric"] {
    background-color: #FFFFFF !important;
    border: 1px solid #DFE7F0;
    border-radius: 13px;
    padding: 20px;
    min-height: 125px;
    box-shadow: 0 3px 10px rgba(20, 43, 73, 0.05);
}

div[data-testid="stMetricLabel"],
div[data-testid="stMetricLabel"] p {
    color: #52647A !important;
    font-size: 14px !important;
    font-weight: 600 !important;
}

div[data-testid="stMetricValue"],
div[data-testid="stMetricValue"] div {
    color: #142B49 !important;
    font-size: 30px !important;
    font-weight: 750 !important;
}

div[data-testid="stMetricDelta"] {
    font-weight: 600;
}

/* -------- STATUS BOXES -------- */

.status-box {
    background-color: #E6F5EC;
    color: #167447 !important;
    border: 1px solid #C7E8D3;
    padding: 14px 18px;
    border-radius: 9px;
    font-weight: 600;
    margin: 15px 0;
}

.info-box {
    background-color: #EAF2FC;
    color: #24558A !important;
    border: 1px solid #D1E1F5;
    padding: 14px 18px;
    border-radius: 9px;
    margin: 12px 0;
}

.warning-box {
    background-color: #FFF5E5;
    color: #956014 !important;
    border: 1px solid #F4DEB6;
    padding: 14px 18px;
    border-radius: 9px;
}

/* -------- CONTENT CARDS -------- */

.content-card {
    background-color: #FFFFFF;
    border: 1px solid #DFE7F0;
    border-radius: 12px;
    padding: 22px;
    min-height: 155px;
    box-shadow: 0 2px 8px rgba(20, 43, 73, 0.04);
}

.card-heading {
    color: #17365D !important;
    font-size: 18px;
    font-weight: 700;
    margin-bottom: 10px;
}

.card-description {
    color: #64748B !important;
    font-size: 14px;
    line-height: 1.7;
}

/* -------- BUTTONS -------- */

.stButton > button {
    background-color: #2166B1;
    color: #FFFFFF !important;
    border: none;
    border-radius: 8px;
    padding: 10px 22px;
    font-weight: 600;
    transition: 0.2s ease;
}

.stButton > button:hover {
    background-color: #174D88;
    color: #FFFFFF !important;
    border: none;
}

/* -------- FILE UPLOADER -------- */

div[data-testid="stFileUploader"] {
    background-color: #FFFFFF;
    border: 1px dashed #8BA8C8;
    border-radius: 12px;
    padding: 18px;
}

div[data-testid="stFileUploader"] * {
    color: #34465E;
}

/* -------- INPUT FIELDS -------- */

.stTextInput input,
.stNumberInput input {
    background-color: #FFFFFF;
    color: #172B4D !important;
    border: 1px solid #C9D5E3;
    border-radius: 8px;
}

/* -------- DATA TABLES -------- */

div[data-testid="stDataFrame"] {
    background-color: #FFFFFF;
    border-radius: 10px;
}

/* -------- DIVIDERS -------- */

hr {
    border-color: #DCE5EF;
}

/* -------- FOOTER -------- */

.footer {
    text-align: center;
    color: #718096 !important;
    font-size: 13px;
    padding: 20px;
}

</style>
""", unsafe_allow_html=True)


# ==========================================================
# SIDEBAR
# ==========================================================

with st.sidebar:

    st.markdown("# 📊 Customer Manager")

    st.markdown(
        "Bulk Customer Data Upsert Platform"
    )

    st.divider()

    st.markdown("### NAVIGATION")

    page = st.radio(
        "Select Page",
        [
            "Dashboard",
            "Upload Customers",
            "Validation Reports",
            "Processing History"
        ],
        label_visibility="collapsed"
    )

    st.divider()

    st.markdown("### SYSTEM STATUS")

    st.success("Application Ready")

    st.info(
        "MySQL integration is connected through "
        "the customer processing backend."
    )

    st.divider()

    st.caption("Version 1.0.0")

    st.caption("Python | Streamlit | MySQL")


# ==========================================================
# DASHBOARD PAGE
# ==========================================================

if page == "Dashboard":

    result = st.session_state.get(
        "last_processing_result"
    )

    stats = result.get("stats", {}) if result else {}

    st.markdown(
        '<div class="main-title">'
        'Customer Data Dashboard'
        '</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="sub-title">'
        'Monitor customer records, data validation '
        'and database operations from one place.'
        '</div>',
        unsafe_allow_html=True
    )

    if result:
        status_message = (
            "Application is ready | "
            "Latest CSV processing completed successfully"
        )
    else:
        status_message = (
            "Application is ready | "
            "Waiting for first CSV processing"
        )

    st.markdown(
        f'<div class="status-box">'
        f'&#10003; {status_message}'
        f'</div>',
        unsafe_allow_html=True
    )

    st.write("")

    # FIRST ROW OF METRICS

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        label="Total Records",
        value=stats.get("total_records", 0),
        help="Total customer records processed"
    )

    col2.metric(
        label="Inserted Records",
        value=stats.get("inserted_records", 0),
        help="New customer records inserted"
    )

    col3.metric(
        label="Updated Records",
        value=stats.get("updated_records", 0),
        help="Existing customer records updated"
    )

    col4.metric(
        label="Duplicate Records",
        value=stats.get("duplicate_records", 0),
        help="Duplicate records detected"
    )

    # SECOND ROW OF METRICS

    col5, col6, col7, col8 = st.columns(4)

    col5.metric(
        label="Valid Records",
        value=stats.get("valid_records", 0)
    )

    col6.metric(
        label="Invalid Emails",
        value=stats.get("invalid_emails", 0)
    )

    col7.metric(
        label="Invalid Mobiles",
        value=stats.get("invalid_mobiles", 0)
    )

    col8.metric(
        label="Failed Records",
        value=stats.get("failed_records", 0)
    )

    # PROCESSING OVERVIEW

    st.markdown(
        '<div class="section-title">'
        'Processing Overview'
        '</div>',
        unsafe_allow_html=True
    )

    st.write("")

    left, right = st.columns(2)

    with left:

        st.markdown("""
        <div class="content-card">

        <div class="card-heading">
        🗄️ Database Operations
        </div>

        <div class="card-description">

        • Insert new customer records into MySQL.

        <br><br>

        • Update existing customer details when changes
        are detected.

        <br><br>

        • Skip records when no changes are detected.

        <br><br>

        • Process records using configurable batches.

        </div>
        </div>
        """, unsafe_allow_html=True)

    with right:

        st.markdown("""
        <div class="content-card">

        <div class="card-heading">
        🛡️ Data Validation
        </div>

        <div class="card-description">

        • Validate customer email addresses.

        <br><br>

        • Validate mobile numbers.

        <br><br>

        • Detect duplicate customer records.

        <br><br>

        • Separate invalid and failed records.

        </div>
        </div>
        """, unsafe_allow_html=True)

    st.write("")
    st.divider()

    st.markdown(
        '<div class="section-title">'
        'How the System Works'
        '</div>',
        unsafe_allow_html=True
    )

    step1, step2, step3, step4 = st.columns(4)

    with step1:
        st.markdown("""
        <div class="content-card">
        <div class="card-heading">01. Upload</div>
        <div class="card-description">
        Upload the customer CSV dataset.
        </div>
        </div>
        """, unsafe_allow_html=True)

    with step2:
        st.markdown("""
        <div class="content-card">
        <div class="card-heading">02. Validate</div>
        <div class="card-description">
        Clean, validate and identify duplicates.
        </div>
        </div>
        """, unsafe_allow_html=True)

    with step3:
        st.markdown("""
        <div class="content-card">
        <div class="card-heading">03. Upsert</div>
        <div class="card-description">
        Insert new records and update changed records.
        </div>
        </div>
        """, unsafe_allow_html=True)

    with step4:
        st.markdown("""
        <div class="content-card">
        <div class="card-heading">04. Reports</div>
        <div class="card-description">
        View processing statistics and download reports.
        </div>
        </div>
        """, unsafe_allow_html=True)


# ==========================================================
# UPLOAD CUSTOMERS PAGE
# ==========================================================

elif page == "Upload Customers":

    st.title("Upload Customer Data")

    st.markdown(
        '<div class="sub-title">'
        'Upload a CSV file to process customer records '
        'and update the MySQL database.'
        '</div>',
        unsafe_allow_html=True
    )

    st.divider()

    st.markdown("### Select Customer CSV File")

    uploaded_file = st.file_uploader(
        "Choose a CSV file",
        type=["csv"],
        help="Upload a CSV containing customer records."
    )

    if uploaded_file is not None:

        st.write("Uploaded filename:", uploaded_file.name)

        # READ CUSTOMER ID SAFELY

        try:

            uploaded_file.seek(0)

            uploaded_sample = pd.read_csv(
                uploaded_file,
                nrows=1,
                encoding="utf-8-sig"
            )

            uploaded_sample = normalize_csv_columns(
                uploaded_sample
            )

            if not uploaded_sample.empty:

                if "customer_id" in uploaded_sample.columns:

                    st.write(
                        "Uploaded customer ID:",
                        uploaded_sample["customer_id"].iloc[0]
                    )

                else:

                    st.info(
                        "Customer ID column was not found in "
                        "the preview. Please check the CSV headers."
                    )

            else:

                st.warning(
                    "The uploaded CSV file is empty."
                )

        except pd.errors.EmptyDataError:

            st.error(
                "The uploaded CSV file is empty or has no header row."
            )

        except Exception as error:

            st.error(
                f"Unable to read CSV: {error}"
            )

        finally:

            uploaded_file.seek(0)

        st.success("File selected successfully!")

        st.write("Uploaded file size:", f"{uploaded_file.size / 1024:.2f} KB")

        col1, col2 = st.columns(2)

        with col1:
            st.metric(
                "File Name",
                uploaded_file.name
            )

        with col2:
            st.metric(
                "File Size",
                f"{uploaded_file.size / 1024:.2f} KB"
            )

        st.divider()

        st.markdown("### File Preview")

        try:

            uploaded_file.seek(0)

            preview = pd.read_csv(
                uploaded_file,
                nrows=10,
                encoding="utf-8-sig"
            )

            st.dataframe(
                preview,
                use_container_width=True,
                hide_index=True
            )

        except pd.errors.EmptyDataError:

            st.error(
                "Unable to preview the CSV because it is empty."
            )

        except Exception as error:

            st.error(
                f"Unable to preview CSV: {error}"
            )

        finally:

            uploaded_file.seek(0)

        st.divider()

        st.markdown("### Process Customer Records")

        st.warning(
            "Processing will validate the uploaded records "
            "and insert or update eligible customers in MySQL."
        )

        if st.button(
            "Process CSV",
            type="primary",
            use_container_width=True
        ):

            temporary_path = None

            try:

                # Save uploaded CSV to a temporary file.

                Path("data").mkdir(
                    parents=True,
                    exist_ok=True
                )

                with tempfile.NamedTemporaryFile(
                    mode="wb",
                    suffix=".csv",
                    prefix="customer_upload_",
                    dir="data",
                    delete=False
                ) as temporary_file:

                    temporary_file.write(
                        uploaded_file.getvalue()
                    )

                    temporary_path = Path(
                        temporary_file.name
                    )

                # Create output folders.

                Path(INVALID_FILE).parent.mkdir(
                    parents=True,
                    exist_ok=True
                )

                Path(FAILED_FILE).parent.mkdir(
                    parents=True,
                    exist_ok=True
                )

                with st.spinner(
                    "Processing customer records. Please wait..."
                ):

                    result = run_customer_upsert(
                        input_file=temporary_path,
                        invalid_file=INVALID_FILE,
                        failed_file=FAILED_FILE,
                    )

                # Save latest processing result.

                st.session_state[
                    "last_processing_result"
                ] = result

                # Save processing history.

                stats = result["stats"]

                history_record = {
                    "Date & Time": datetime.now().strftime(
                        "%d-%m-%Y %H:%M:%S"
                    ),
                    "File Name": uploaded_file.name,
                    "Total Records": stats.get("total_records", 0),
                    "Inserted": stats.get("inserted_records", 0),
                    "Updated": stats.get("updated_records", 0),
                    "Unchanged": stats.get("unchanged_records", 0),
                    "Duplicates": stats.get("duplicate_records", 0),
                    "Invalid Emails": stats.get("invalid_emails", 0),
                    "Invalid Mobiles": stats.get("invalid_mobiles", 0),
                    "Failed": stats.get("failed_records", 0),
                    "Execution Time (sec)": stats.get("execution_time", 0)
                }

                st.session_state[
                    "processing_history"
                ].append(history_record)

                st.success(
                    "Customer CSV processing completed successfully!"
                )

            except Exception as error:

                st.error(
                    f"Processing failed: {error}"
                )

            finally:

                if temporary_path and temporary_path.exists():
                    temporary_path.unlink()

    else:

        st.info(
            "Please upload a customer CSV file to see its preview."
        )

    # DISPLAY LATEST PROCESSING SUMMARY

    result = st.session_state.get(
        "last_processing_result"
    )

    if result:

        stats = result["stats"]

        st.divider()

        st.markdown("### Processing Summary")

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Total Records",
            stats.get("total_records", 0)
        )

        col2.metric(
            "Valid Records",
            stats.get("valid_records", 0)
        )

        col3.metric(
            "Duplicate Records",
            stats.get("duplicate_records", 0)
        )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Inserted",
            stats.get("inserted_records", 0)
        )

        col2.metric(
            "Updated",
            stats.get("updated_records", 0)
        )

        col3.metric(
            "Unchanged",
            stats.get("unchanged_records", 0)
        )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Invalid Emails",
            stats.get("invalid_emails", 0)
        )

        col2.metric(
            "Invalid Mobiles",
            stats.get("invalid_mobiles", 0)
        )

        col3.metric(
            "Failed Records",
            stats.get("failed_records", 0)
        )

        st.caption(
            f"Execution time: "
            f"{stats.get('execution_time', 0)} seconds"
        )

        st.divider()

        st.markdown("### Download Processing Reports")

        invalid_path = Path(result["invalid_file"])
        failed_path = Path(result["failed_file"])

        col1, col2 = st.columns(2)

        with col1:

            if invalid_path.exists():

                st.download_button(
                    "Download Invalid Records",
                    data=invalid_path.read_bytes(),
                    file_name="invalid_records.csv",
                    mime="text/csv",
                    use_container_width=True
                )

            else:

                st.info("Invalid records report not available.")

        with col2:

            if failed_path.exists():

                st.download_button(
                    "Download Failed Records",
                    data=failed_path.read_bytes(),
                    file_name="failed_records.csv",
                    mime="text/csv",
                    use_container_width=True
                )

            else:

                st.info("Failed records report not available.")

    st.divider()

    st.markdown("### Required CSV Columns")

    st.write(
        "Your dataset should contain the following fields:"
    )

    st.code(
        "customer_id, first_name, last_name, "
        "email, mobile, address",
        language="text"
    )


# ==========================================================
# VALIDATION REPORTS PAGE
# ==========================================================

elif page == "Validation Reports":

    st.title("Validation Reports")

    st.markdown(
        '<div class="sub-title">'
        'Review invalid customer records, validation errors '
        'and failed database operations.'
        '</div>',
        unsafe_allow_html=True
    )

    st.divider()

    result = st.session_state.get(
        "last_processing_result"
    )

    if not result:

        st.info(
            "No validation reports available yet. "
            "Upload and process a customer CSV first."
        )

    else:

        stats = result["stats"]

        invalid_path = Path(result["invalid_file"])
        failed_path = Path(result["failed_file"])

        # REPORT METRICS

        st.markdown("### Validation Overview")

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Total Records",
            stats.get("total_records", 0)
        )

        col2.metric(
            "Valid Records",
            stats.get("valid_records", 0)
        )

        col3.metric(
            "Duplicate Records",
            stats.get("duplicate_records", 0)
        )

        col4.metric(
            "Failed Records",
            stats.get("failed_records", 0)
        )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Invalid Emails",
            stats.get("invalid_emails", 0)
        )

        col2.metric(
            "Invalid Mobiles",
            stats.get("invalid_mobiles", 0)
        )

        col3.metric(
            "Unchanged Records",
            stats.get("unchanged_records", 0)
        )

        st.divider()

        # INVALID RECORDS

        st.markdown("### Invalid Customer Records")

        if invalid_path.exists():

            try:

                invalid_df = pd.read_csv(invalid_path)

                if not invalid_df.empty:

                    st.warning(
                        f"{len(invalid_df)} invalid records found."
                    )

                    st.dataframe(
                        invalid_df,
                        use_container_width=True,
                        hide_index=True
                    )

                    st.download_button(
                        "Download Invalid Records CSV",
                        data=invalid_path.read_bytes(),
                        file_name="invalid_records.csv",
                        mime="text/csv",
                        use_container_width=True
                    )

                else:

                    st.success(
                        "No invalid customer records found."
                    )

            except Exception as error:

                st.error(
                    f"Unable to read invalid records report: {error}"
                )

        else:

            st.info(
                "Invalid records report is not available."
            )

        st.divider()

        # FAILED RECORDS

        st.markdown("### Failed Customer Records")

        if failed_path.exists():

            try:

                failed_df = pd.read_csv(failed_path)

                if not failed_df.empty:

                    st.error(
                        f"{len(failed_df)} failed records found."
                    )

                    st.dataframe(
                        failed_df,
                        use_container_width=True,
                        hide_index=True
                    )

                    st.download_button(
                        "Download Failed Records CSV",
                        data=failed_path.read_bytes(),
                        file_name="failed_records.csv",
                        mime="text/csv",
                        use_container_width=True
                    )

                else:

                    st.success(
                        "No failed customer records found."
                    )

            except Exception as error:

                st.error(
                    f"Unable to read failed records report: {error}"
                )

        else:

            st.info(
                "Failed records report is not available."
            )

        st.divider()

        st.caption(
            "Reports display the results of the latest "
            "successfully processed CSV file."
        )


# ==========================================================
# PROCESSING HISTORY PAGE
# ==========================================================

elif page == "Processing History":

    st.title("Processing History")

    st.markdown(
        '<div class="sub-title">'
        'Track previous customer data processing operations '
        'and review processing statistics.'
        '</div>',
        unsafe_allow_html=True
    )

    st.divider()

    history = st.session_state.get(
        "processing_history", []
    )

    if not history:

        st.info(
            "No processing history available. "
            "Process your first customer CSV to get started."
        )

    else:

        history_df = pd.DataFrame(history)

        # OVERALL STATISTICS

        st.markdown("### Overall Processing Summary")

        total_runs = len(history)

        total_inserted = sum(
            item["Inserted"] for item in history
        )

        total_updated = sum(
            item["Updated"] for item in history
        )

        total_failed = sum(
            item["Failed"] for item in history
        )

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Total Runs",
            total_runs
        )

        col2.metric(
            "Total Inserted",
            total_inserted
        )

        col3.metric(
            "Total Updated",
            total_updated
        )

        col4.metric(
            "Total Failed",
            total_failed
        )

        st.divider()

        # PROCESSING ACTIVITY

        st.markdown("### Processing Activity")

        st.dataframe(
            history_df[
                [
                    "Date & Time",
                    "File Name",
                    "Total Records",
                    "Inserted",
                    "Updated",
                    "Unchanged",
                    "Duplicates",
                    "Failed",
                    "Execution Time (sec)"
                ]
            ],
            use_container_width=True,
            hide_index=True
        )

        st.divider()

        # LATEST PROCESSING RUN

        st.markdown("### Latest Processing Details")

        latest = history[-1]

        st.write(
            f"**File Name:** {latest['File Name']}"
        )

        st.write(
            f"**Processed On:** {latest['Date & Time']}"
        )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Total Records",
            latest["Total Records"]
        )

        col2.metric(
            "Inserted",
            latest["Inserted"]
        )

        col3.metric(
            "Updated",
            latest["Updated"]
        )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Duplicates",
            latest["Duplicates"]
        )

        col2.metric(
            "Failed",
            latest["Failed"]
        )

        col3.metric(
            "Execution Time",
            f"{latest['Execution Time (sec)']} sec"
        )

        st.divider()

        # DOWNLOAD HISTORY

        st.markdown("### Export Processing History")

        history_csv = history_df.to_csv(
            index=False
        ).encode("utf-8")

        st.download_button(
            "Download Processing History CSV",
            data=history_csv,
            file_name="processing_history.csv",
            mime="text/csv",
            use_container_width=True
        )

        st.caption(
            "Processing history is maintained for the "
            "current Streamlit session. It resets when "
            "the session is restarted."
        )


# ==========================================================
# FOOTER
# ==========================================================

st.markdown("---")

st.markdown(
    '<div class="footer">'
    'Bulk Customer Data Upsert Platform '
    '| Developed using Python, Streamlit and MySQL'
    '</div>',
    unsafe_allow_html=True
)
