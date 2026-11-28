from __future__ import annotations

import os

import pandas as pd
import streamlit as st

from pages_.common import (
    LOGO_PATH,
    STATUS_COMPLETED_UNPAID,
    STATUS_IN_PROGRESS,
    add_string,
    delete_strings,
    load_or_init_strings,
)


def sidebar_navigation(jobs_df: pd.DataFrame) -> str:
    if os.path.exists(LOGO_PATH):
        st.sidebar.image(image=LOGO_PATH, width="stretch")
    st.sidebar.title("Navigation")

    in_progress_count = int((jobs_df["status"] == STATUS_IN_PROGRESS).sum())
    unpaid_count = int((jobs_df["status"] == STATUS_COMPLETED_UNPAID).sum())

    # The menu labels must never change. If they do (for example, a job count
    # in the label), Streamlit treats this as a new widget and jumps back to
    # the first page.
    page = st.sidebar.radio(
        "Navigation",
        (
            "🏠 Dashboard",
            "➕ New Job",
            "📦 Finished & Paid Jobs",
            "👤 Customers",
            "📊 Analytics Dashboard",
            "📥 Import / Backup",
        ),
        label_visibility="hidden",
        key="navigation_page",
    )

    open_count = in_progress_count + unpaid_count
    if open_count > 0:
        st.sidebar.caption(f"🏠 Dashboard: {open_count} open")

    return page


def sidebar_string_catalogue(strings_df: pd.DataFrame) -> pd.DataFrame:
    with st.sidebar.expander("String Catalogue", expanded=False):

        st.write("Manage available string types.")

        with st.form("add_string_form", clear_on_submit=True):
            new_string = st.text_input("New string type")
            if st.form_submit_button("Add") and new_string.strip():
                if add_string(new_string.strip()):
                    strings_df = load_or_init_strings()
                    st.success("Added.")
                else:
                    st.warning("Already exists.")

        delete_choice = st.multiselect(
            "Delete strings",
            strings_df["string_type"].tolist()
        )
        if st.button("Delete selected"):
            removed, blocked = delete_strings(delete_choice)

            if removed:
                strings_df = load_or_init_strings()
                st.success(f"Deleted: {', '.join(removed)}")

            if blocked:
                st.warning(
                    "Skipped (still used by existing jobs): "
                    f"{', '.join(blocked)}"
                )

    return strings_df
