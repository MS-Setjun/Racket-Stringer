from __future__ import annotations

import pandas as pd
import streamlit as st

from pages_.common import (
    JOB_STATUSES,
    STATUS_IN_PROGRESS,
    delete_job,
    esc,
    safe_index,
    set_job_status,
)
from pages_.ui import flash, paginate


def page_finished_paid(jobs_df: pd.DataFrame) -> None:
    st.title("Finished & Paid Jobs")

    finished = jobs_df[jobs_df["status"] != STATUS_IN_PROGRESS].copy()

    if finished.empty:
        st.info("No finished jobs yet.")
        return

    for column in ("created_at", "completed_at"):
        finished[f"{column}_dt"] = pd.to_datetime(
            finished[column], format="ISO8601", errors="coerce"
        )
    finished = finished.sort_values(
        ["created_at_dt", "job_id"], ascending=False, na_position="last"
    )

    name_filter = st.text_input("Filter by name")
    if name_filter:
        finished = finished[
            finished["customer_name"].str.contains(
                name_filter, case=False, regex=False
            )
        ]

    st.subheader(f"Jobs ({len(finished)})")

    # The key includes the filter, so a new search starts on page 1.
    page_rows = paginate(finished, key=f"finished_page_{name_filter}")

    for _, row in page_rows.iterrows():
        job_id = int(row["job_id"])

        # Turnaround time
        if pd.notna(row["created_at_dt"]) and pd.notna(row["completed_at_dt"]):
            days = (row["completed_at_dt"] - row["created_at_dt"]).days
            turnaround = f"{days}d turnaround" if days > 0 else "same day"
        else:
            turnaround = ""

        completed = row["completed_at"]
        completed = "—" if pd.isna(completed) or completed == "" else completed

        st.markdown(
            f"""
            <div style="padding:10px 0; border-bottom:1px solid #ddd;">
                <strong>Job #{job_id} – {esc(row['customer_name'])}</strong><br>
                {esc(row['string_type'])} @ {row['tension_lbs']} lbs<br>
                Created: {esc(row['created_at'])}<br>
                Completed: {esc(completed)}
                {"&nbsp;&nbsp;·&nbsp;&nbsp;<em>" + turnaround + "</em>" if turnaround else ""}
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.expander(f"Edit Job #{job_id}"):
            status = st.selectbox(
                "Status",
                JOB_STATUSES,
                index=safe_index(JOB_STATUSES, row["status"]),
                key=f"status_fin_{job_id}",
            )

            col1, col2 = st.columns(2)

            with col1:
                if st.button("Save", key=f"save_fin_{job_id}"):
                    set_job_status(job_id, status)
                    flash(f"Job #{job_id} updated.")
                    st.rerun()

            with col2:
                if st.button("Delete", key=f"del_{job_id}"):
                    st.session_state[f"delete_confirm_{job_id}"] = True
                    st.rerun()

            if st.session_state.get(f"delete_confirm_{job_id}"):
                st.warning("Permanently delete this job — are you sure?")
                yes, no = st.columns(2)
                with yes:
                    if st.button("Yes, delete it", key=f"del_yes_{job_id}", width="stretch"):
                        delete_job(job_id)
                        st.session_state.pop(f"delete_confirm_{job_id}", None)
                        st.rerun()
                with no:
                    if st.button("No, keep it", key=f"del_no_{job_id}", width="stretch"):
                        st.session_state.pop(f"delete_confirm_{job_id}", None)
                        st.rerun()