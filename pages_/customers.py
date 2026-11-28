from __future__ import annotations

import pandas as pd
import streamlit as st

from pages_.common import rename_customer
from pages_.ui import flash, paginate


def page_customers(
    customers_df: pd.DataFrame, jobs_df: pd.DataFrame
) -> None:
    st.title("Customers")

    name_filter = st.text_input("Search")

    filtered = customers_df.copy()
    if name_filter:
        filtered = filtered[
            filtered["customer_name"].str.contains(
                name_filter, case=False, regex=False
            )
        ]

    st.caption(f"{len(filtered)} customer(s)")

    page_rows = paginate(filtered, key=f"customer_page_{name_filter}")

    for _, row in page_rows.iterrows():
        customer = row["customer_name"]
        customer_jobs = jobs_df[jobs_df["customer_name"] == customer]
        job_count = len(customer_jobs)

        with st.expander(f"{customer}  ·  {job_count} job{'s' if job_count != 1 else ''}"):

            # ---- Job history ----
            if customer_jobs.empty:
                st.caption("No jobs yet.")
            else:
                history = customer_jobs.copy()
                history["created_at_dt"] = pd.to_datetime(
                    history["created_at"], format="ISO8601", errors="coerce"
                )
                history = history.sort_values("created_at_dt", ascending=False)

                st.caption("Job history")
                for _, job in history.iterrows():
                    status_emoji = {
                        "In Progress": "🔄",
                        "Completed – Unpaid": "✅",
                        "Completed – Paid": "💰",
                        "Cancelled": "🚫",
                    }.get(str(job["status"]), "•")

                    st.markdown(
                        f"{status_emoji} **#{int(job['job_id'])}** — "
                        f"{job['string_type']} @ {job['tension_lbs']} lbs — "
                        f"{str(job['status'])} — "
                        f"_{str(job['created_at'])[:10]}_"
                    )

            st.divider()

            # ---- Rename ----
            new_name = st.text_input(
                "Rename customer",
                value=customer,
                key=f"cust_{customer}",
            )

            if st.button("Save", key=f"cust_save_{customer}"):
                new_name = new_name.strip()

                if not new_name:
                    st.error("Name cannot be empty.")
                elif not rename_customer(customer, new_name):
                    st.error(f"A customer named '{new_name}' already exists.")
                else:
                    flash(f"Customer updated to '{new_name}'.")
                    st.rerun()
