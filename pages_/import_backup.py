from __future__ import annotations

import os
import zipfile
import zlib

import pandas as pd
import streamlit as st

from pages_.common import (
    MAX_TENSION_LBS,
    MIN_TENSION_LBS,
    import_jobs,
    parse_import_rows,
    restore_backup,
)
from pages_.db import DB_PATH
from pages_.ui import flash

# Increasing these gives Streamlit fresh (empty) upload widgets.
IMPORT_VERSION_KEY = "import_version"
RESTORE_VERSION_KEY = "restore_version"


def page_import_old_jobs(jobs_df: pd.DataFrame) -> None:
    st.title("Import / Backup Tools")
    _import_section()
    st.markdown("---")
    st.subheader("Backup / Restore")
    _backup_section(db_is_empty=jobs_df.empty)
    _restore_section()


def _import_section() -> None:
    version = st.session_state.setdefault(IMPORT_VERSION_KEY, 0)

    st.write("Upload a CSV with columns: Customer_Name, String_Type, Tension.")
    st.write(
        f"Tension must be a whole number from {MIN_TENSION_LBS} to "
        f"{MAX_TENSION_LBS} lbs."
    )
    st.write("Imported jobs are marked **Completed – Paid** with date **2024‑01‑01**.")

    import_mode = st.radio(
        "Import mode",
        ["Add to existing data", "Replace all data (fresh start)"],
        horizontal=True,
        help=(
            "Add to existing data: new rows are appended alongside your current "
            "jobs/customers/strings.\n\n"
            "Replace all data: deletes ALL existing jobs, customers, and string "
            "types first, then imports only what's in this CSV."
        ),
    )
    is_replace_mode = import_mode == "Replace all data (fresh start)"

    confirm_replace = False
    if is_replace_mode:
        st.warning(
            "⚠️ This will permanently delete all current jobs, customers, "
            "and string types before importing. Consider downloading a "
            "backup ZIP first (further down this page)."
        )
        confirm_replace = st.checkbox(
            "I understand this will erase all existing data.",
            key=f"confirm_replace_{version}",
        )

    uploaded = st.file_uploader(
        "Upload CSV", type=["csv"], key=f"import_csv_{version}"
    )
    if uploaded is None:
        return

    try:
        # Read everything as text so each value can be validated as written.
        df_old = pd.read_csv(uploaded, dtype=str, keep_default_na=False)
    except Exception as exc:
        st.error(f"Could not read CSV: {exc}")
        return

    required_cols = {"Customer_Name", "String_Type", "Tension"}
    if not required_cols.issubset(df_old.columns):
        st.error("CSV must contain: Customer_Name, String_Type, Tension")
        return

    import_disabled = is_replace_mode and not confirm_replace
    button_label = "Replace All Data" if is_replace_mode else "Import Jobs"

    if not st.button(button_label, disabled=import_disabled):
        return

    rows, skipped = parse_import_rows(df_old)
    skipped_message = (
        "Skipped rows with missing/invalid data "
        f"(CSV line numbers): {', '.join(map(str, skipped))}"
    )

    if not rows:
        # Never wipe existing data for a file with nothing usable in it.
        st.error("No valid rows found, so nothing was changed.")
        if skipped:
            st.warning(skipped_message)
        return

    import_jobs(rows, replace=is_replace_mode)

    verb = "Replaced data with" if is_replace_mode else "Imported"
    flash(f"{verb} {len(rows)} jobs successfully.")
    if skipped:
        flash(skipped_message, "warning")

    # Clearing the upload also prevents importing the same file twice.
    st.session_state[IMPORT_VERSION_KEY] = version + 1
    st.rerun()


def _backup_section(db_is_empty: bool) -> None:
    if db_is_empty:
        st.warning("Nothing to back up — no jobs in the database yet.")

    if st.button("Download Backup ZIP", disabled=db_is_empty):
        backup_path = os.path.join(os.path.dirname(DB_PATH), "backup.zip")
        with zipfile.ZipFile(backup_path, "w") as z:
            if os.path.exists(DB_PATH):
                z.write(DB_PATH, arcname=os.path.basename(DB_PATH))

        with open(backup_path, "rb") as f:
            st.download_button(
                "Download backup.zip",
                f,
                file_name="backup.zip",
                mime="application/zip",
            )


def _restore_section() -> None:
    version = st.session_state.setdefault(RESTORE_VERSION_KEY, 0)

    uploaded_zip = st.file_uploader(
        "Restore from ZIP", type=["zip"], key=f"restore_zip_{version}"
    )
    if uploaded_zip is None:
        return

    st.warning("⚠️ Restoring replaces all current data with the backup.")
    confirmed = st.checkbox(
        "I understand this will replace all current data.",
        key=f"confirm_restore_{version}",
    )

    if not st.button(
        "Restore Backup", disabled=not confirmed, key=f"restore_{version}"
    ):
        return

    try:
        restore_backup(uploaded_zip)
    except zipfile.BadZipFile:
        st.error("Restore aborted — not a valid ZIP file.")
    except (ValueError, OSError, RuntimeError, zlib.error) as exc:
        st.error(f"Restore aborted — {exc}")
    else:
        flash("Backup restored successfully.")
        st.session_state[RESTORE_VERSION_KEY] = version + 1
        st.rerun()
