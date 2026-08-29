from __future__ import annotations

import pandas as pd
import streamlit as st

from pages_.common import JOB_STATUSES, STATUS_IN_PROGRESS, esc, safe_index, save_jobs


def page_finished_paid(jobs_df: pd.DataFrame) -> pd.DataFrame:
    st.title("Finished & Paid Jobs")

    finished = jobs_df[jobs_df["status"] != STATUS_IN_PROGRESS].copy()

    if finished.empty:
        st.info("No finished jobs yet.")
        return jobs_df

    finished["created_at_dt"] = pd.to_datetime(finished["created_at"], errors="coerce")
    finished["completed_at_dt"] = pd.to_datetime(finished["completed_at"], errors="coerce")
    finished = finished.sort_values("created_at_dt", ascending=False, na_position="last")

    name_filter = st.text_input("Filter by name")
    if name_filter:
        finished = finished[
            finished["customer_name"].str.contains(name_filter, case=False)
        ]

    st.subheader(f"Jobs ({len(finished)})")

    for _, row in finished.iterrows():
        job_id = int(row["job_id"])

        # Turnaround time
        if pd.notna(row["created_at_dt"]) and pd.notna(row["completed_at_dt"]):
            days = (row["completed_at_dt"] - row["created_at_dt"]).days
            turnaround = f"{days}d turnaround" if days > 0 else "same day"
        else:
            turnaround = ""

        st.markdown(
            f"""
            <div style="padding:10px 0; border-bottom:1px solid #ddd;">
                <strong>Job #{job_id} – {esc(row['customer_name'])}</strong><br>
                {esc(row['string_type'])} @ {row['tension_lbs']} lbs<br>
                Created: {esc(row['created_at'])}<br>
                Completed: {esc(row['completed_at'])}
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
                    jobs_df.loc[jobs_df["job_id"] == job_id, "status"] = status
                    save_jobs(jobs_df)
                    st.success("Updated.")
                    st.rerun()

            with col2:
                if st.button("Delete", key=f"del_{job_id}"):
                    st.session_state[f"delete_confirm_{job_id}"] = True
                    st.rerun()

            if st.session_state.get(f"delete_confirm_{job_id}"):
                st.warning("Permanently delete this job — are you sure?")
                yes, no = st.columns(2)
                with yes:
                    if st.button("Yes, delete it", key=f"del_yes_{job_id}", use_container_width=True):
                        jobs_df = jobs_df[jobs_df["job_id"] != job_id]
                        save_jobs(jobs_df)
                        st.session_state.pop(f"delete_confirm_{job_id}", None)
                        st.rerun()
                with no:
                    if st.button("No, keep it", key=f"del_no_{job_id}", use_container_width=True):
                        st.session_state.pop(f"delete_confirm_{job_id}", None)
                        st.rerun()

    return jobs_df