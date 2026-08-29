from __future__ import annotations

from typing import Tuple

import pandas as pd
import streamlit as st

from pages_.common import JOB_STATUSES, save_customers, save_jobs


def page_customers(
    customers_df: pd.DataFrame, jobs_df: pd.DataFrame
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    st.title("Customers")

    name_filter = st.text_input("Search")

    filtered = customers_df.copy()
    if name_filter:
        filtered = filtered[
            filtered["customer_name"].str.contains(name_filter, case=False)
        ]

    st.caption(f"{len(filtered)} customer(s)")

    for _, row in filtered.iterrows():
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
                    history["created_at"], errors="coerce"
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
                elif (
                    new_name != customer
                    and new_name in customers_df["customer_name"].values
                ):
                    st.error(f"A customer named '{new_name}' already exists.")
                else:
                    customers_df.loc[
                        customers_df["customer_name"] == customer, "customer_name"
                    ] = new_name
                    jobs_df.loc[
                        jobs_df["customer_name"] == customer, "customer_name"
                    ] = new_name
                    save_customers(customers_df)
                    save_jobs(jobs_df)
                    st.success("Updated.")
                    st.rerun()

    return customers_df, jobs_df