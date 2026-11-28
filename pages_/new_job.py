from __future__ import annotations

import pandas as pd
import streamlit as st

from pages_.common import (
    DEFAULT_STRING,
    DEFAULT_TENSION_LBS,
    MAX_TENSION_LBS,
    MIN_TENSION_LBS,
    create_jobs,
    get_latest_job_for_customer,
    lbs_to_kg,
    safe_index,
)
from pages_.ui import flash

# Session state key
FORM_VERSION_KEY = "new_job_form_version"

MAX_RACKETS = 20


def page_new_job(
    jobs_df: pd.DataFrame,
    customers_df: pd.DataFrame,
    strings_df: pd.DataFrame,
) -> None:
    st.title("New Job")

    # Every widget key includes this number. Increasing it gives Streamlit
    # a fresh set of widgets, which resets the whole page.
    version = st.session_state.setdefault(FORM_VERSION_KEY, 0)

    mode = st.radio(
        "Customer",
        ["Existing", "New"],
        horizontal=True,
        key=f"mode_{version}",
    )

    latest_job = None
    customer_name = ""

    if mode == "Existing" and not customers_df.empty:
        # Prepend a blank placeholder so the selectbox starts empty,
        # preventing the first alphabetical customer from being silently
        # pre-selected when nothing has been chosen yet.
        options = [""] + customers_df["customer_name"].tolist()
        selected = st.selectbox(
            "Customer name",
            options,
            format_func=lambda x: "— select a customer —" if x == "" else x,
            key=f"customer_select_{version}",
            label_visibility="collapsed",
        )
        customer_name = selected or ""
        if customer_name:
            latest_job = get_latest_job_for_customer(jobs_df, customer_name)
    else:
        customer_name = st.text_input(
            "Customer name", key=f"customer_input_{version}"
        ).strip()

    string_options = strings_df["string_type"].tolist()

    default_string = (
        latest_job["string_type"] if latest_job is not None else DEFAULT_STRING
    )
    default_tension = (
        int(latest_job["tension_lbs"])
        if latest_job is not None
        else DEFAULT_TENSION_LBS
    )

    # String and tension keys also change with the customer's history, so
    # their previous specs are filled in when you select them.
    defaults_for = customer_name if latest_job is not None else ""
    spec_key = f"{version}_{defaults_for}"

    # No st.form here, so the kg conversion updates as the slider moves.
    string_type = st.selectbox(
        "String type",
        string_options,
        index=safe_index(string_options, default_string),
        key=f"string_type_{spec_key}",
    )

    tension = st.slider(
        "Tension (lbs)",
        MIN_TENSION_LBS,
        MAX_TENSION_LBS,
        default_tension,
        1,
        key=f"tension_{spec_key}",
    )

    quantity = st.number_input(
        "Number of rackets",
        min_value=1,
        max_value=MAX_RACKETS,
        value=1,
        step=1,
        key=f"quantity_{version}",
    )

    with st.expander("Convert lbs to kg"):
        st.write(f"{tension} lbs ≈ {lbs_to_kg(tension)} kg")

    if st.button("Create Job", key=f"create_{version}"):
        if not customer_name:
            st.error("Please select or enter a customer name.")
            return

        # One job per racket, so each can be tracked and completed separately.
        job_ids = create_jobs(customer_name, string_type, tension, int(quantity))

        id_list = ", ".join(f"#{job_id}" for job_id in job_ids)
        label = "Job" if len(job_ids) == 1 else f"{len(job_ids)} jobs:"
        flash(f"{label} {id_list} created for {customer_name}.")

        # Reset the page and redraw it.
        st.session_state[FORM_VERSION_KEY] = version + 1
        st.rerun()
