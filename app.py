from __future__ import annotations

import os

import streamlit as st

from pages_.analytics import page_analytics
from pages_.common import (
    FAVICON_PATH,
    load_or_init_customers,
    load_or_init_jobs,
    load_or_init_strings,
)
from pages_.customers import page_customers
from pages_.dashboard import page_dashboard
from pages_.finished_paid import page_finished_paid
from pages_.import_backup import page_import_old_jobs
from pages_.new_job import page_new_job
from pages_.sidebar import sidebar_navigation, sidebar_string_catalogue
from pages_.ui import show_flash


def main() -> None:
    """Entry point for the Streamlit app."""

    page_icon = FAVICON_PATH if os.path.exists(FAVICON_PATH) else "🏸"
    st.set_page_config(page_title="Racket Stringing",
                       layout="wide",
                       page_icon=page_icon,
                       initial_sidebar_state="expanded",
                       )


    st.markdown(
        """
        <style>
            .block-container {
                padding-top: 1rem;
                padding-bottom: 1rem;
                max-width: 100% !important;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )

    jobs_df = load_or_init_jobs()
    customers_df = load_or_init_customers()
    strings_df = load_or_init_strings()

    page = sidebar_navigation(jobs_df)
    strings_df = sidebar_string_catalogue(strings_df)

    show_flash()

    # Each page saves its own changes to the database as they happen.
    if page.startswith("🏠"):
        page_dashboard(jobs_df, strings_df)

    elif page.startswith("➕"):
        page_new_job(jobs_df, customers_df, strings_df)

    elif page.startswith("📦"):
        page_finished_paid(jobs_df)

    elif page.startswith("👤"):
        page_customers(customers_df, jobs_df)

    elif page.startswith("📥"):
        page_import_old_jobs(jobs_df)

    elif page.startswith("📊"):
        page_analytics(jobs_df)

    else:
        st.error("Unknown page selected.")


if __name__ == "__main__":
    main()