from __future__ import annotations

import os

import pandas as pd
import streamlit as st

from pages_.common import (
    LOGO_PATH,
    STATUS_COMPLETED_UNPAID,
    STATUS_IN_PROGRESS,
    save_strings,
)


def sidebar_navigation(jobs_df: pd.DataFrame) -> str:
    if os.path.exists(LOGO_PATH):
        st.sidebar.image(image=LOGO_PATH, use_container_width=True)
    st.sidebar.title("Navigation")

    in_progress_count = int((jobs_df["status"] == STATUS_IN_PROGRESS).sum())
    unpaid_count = int((jobs_df["status"] == STATUS_COMPLETED_UNPAID).sum())

    def badge(n: int) -> str:
        return f" ({n})" if n > 0 else ""

    return st.sidebar.radio(
        "Navigation",
        (
            f"🏠 Dashboard{badge(in_progress_count + unpaid_count)}",
            "➕ New Job",
            "📦 Finished & Paid Jobs",
            "👤 Customers",
            "📊 Analytics Dashboard",
            "📥 Import / Backup",
        ),
        label_visibility="hidden",
    )


def sidebar_string_catalogue(
    strings_df: pd.DataFrame, jobs_df: pd.DataFrame
) -> pd.DataFrame:
    with st.sidebar.expander("String Catalogue", expanded=False):

        st.write("Manage available string types.")

        with st.form("add_string_form", clear_on_submit=True):
            new_string = st.text_input("New string type")
            if st.form_submit_button("Add") and new_string.strip():
                if new_string not in strings_df["string_type"].values:
                    strings_df.loc[len(strings_df)] = [new_string.strip()]
                    save_strings(strings_df)
                    st.success("Added.")
                else:
                    st.warning("Already exists.")

        delete_choice = st.multiselect(
            "Delete strings",
            strings_df["string_type"].tolist()
        )
        if st.button("Delete selected"):
            in_use = set(jobs_df["string_type"].dropna().unique())
            blocked = [s for s in delete_choice if s in in_use]
            removable = [s for s in delete_choice if s not in in_use]

            if removable:
                strings_df = strings_df[
                    ~strings_df["string_type"].isin(removable)
                ].reset_index(drop=True)
                save_strings(strings_df)
                st.success(f"Deleted: {', '.join(removable)}")

            if blocked:
                st.warning(
                    "Skipped (still used by existing jobs): "
                    f"{', '.join(blocked)}"
                )

    return strings_df