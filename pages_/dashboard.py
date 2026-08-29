from __future__ import annotations

from datetime import datetime

import pandas as pd
import streamlit as st

from pages_.common import (
    STATUS_CANCELLED,
    STATUS_COMPLETED_PAID,
    STATUS_COMPLETED_UNPAID,
    STATUS_IN_PROGRESS,
    esc,
    save_jobs,
)


def _set_status(
    jobs_df: pd.DataFrame,
    job_id: int,
    status: str,
    string_choice: str,
    tension: int,
) -> pd.DataFrame:
    """Update string, tension, and status for a job, and stamp completed_at."""
    jobs_df.loc[
        jobs_df["job_id"] == job_id,
        ["string_type", "tension_lbs", "status"],
    ] = [string_choice, tension, status]

    if status.startswith("Completed"):
        jobs_df.loc[jobs_df["job_id"] == job_id, "completed_at"] = (
            datetime.now().isoformat()
        )

    save_jobs(jobs_df)
    return jobs_df


def page_dashboard(jobs_df: pd.DataFrame, strings_df: pd.DataFrame) -> pd.DataFrame:
    st.title("Dashboard")
    col_a, col_b = st.columns(2, gap="large")

    string_options = strings_df["string_type"].tolist()

    # ---------------- In Progress ----------------
    with col_a:
        in_progress = jobs_df[jobs_df["status"] == STATUS_IN_PROGRESS]
        st.subheader(f"In Progress Jobs ({len(in_progress)})")

        if in_progress.empty:
            st.info("No jobs in progress right now. 🎉")
        else:
            for _, row in in_progress.iterrows():
                job_id = int(row["job_id"])

                with st.expander(f"Job #{job_id} – {esc(row['customer_name'])}"):
                    string_choice = st.selectbox(
                        "String",
                        string_options,
                        index=string_options.index(row["string_type"])
                        if row["string_type"] in string_options else 0,
                        key=f"string_{job_id}",
                    )

                    tension = st.slider(
                        "Tension (lbs)", 18, 34, int(row["tension_lbs"]), 1,
                        key=f"tension_{job_id}",
                    )

                    # Save details (string/tension only, no status change)
                    if st.button(
                        "💾 Save changes",
                        key=f"save_{job_id}",
                        use_container_width=True,
                    ):
                        jobs_df.loc[
                            jobs_df["job_id"] == job_id,
                            ["string_type", "tension_lbs"],
                        ] = [string_choice, tension]
                        save_jobs(jobs_df)
                        st.success("Changes saved.")
                        st.rerun()

                    st.caption("Update status")
                    b1, b2, b3 = st.columns(3)

                    with b1:
                        if st.button(
                            "✅ Complete",
                            key=f"complete_{job_id}",
                            use_container_width=True,
                        ):
                            jobs_df = _set_status(
                                jobs_df, job_id, STATUS_COMPLETED_UNPAID,
                                string_choice, tension,
                            )
                            st.rerun()

                    with b2:
                        if st.button(
                            "💰 Mark Paid",
                            key=f"paid_inprog_{job_id}",
                            use_container_width=True,
                        ):
                            jobs_df = _set_status(
                                jobs_df, job_id, STATUS_COMPLETED_PAID,
                                string_choice, tension,
                            )
                            st.rerun()

                    with b3:
                        if st.button(
                            "🚫 Cancel",
                            key=f"cancel_{job_id}",
                            use_container_width=True,
                        ):
                            st.session_state[f"cancel_confirm_{job_id}"] = True
                            st.rerun()

                    # Confirmation rendered outside the columns block to avoid
                    # Streamlit's one-level nesting limit.
                    if st.session_state.get(f"cancel_confirm_{job_id}"):
                        st.warning("Cancel this job — are you sure?")
                        yes, no = st.columns(2)
                        with yes:
                            if st.button(
                                "Yes, cancel it",
                                key=f"cancel_yes_{job_id}",
                                use_container_width=True,
                            ):
                                jobs_df = _set_status(
                                    jobs_df, job_id, STATUS_CANCELLED,
                                    string_choice, tension,
                                )
                                st.session_state.pop(f"cancel_confirm_{job_id}", None)
                                st.rerun()
                        with no:
                            if st.button(
                                "No, keep it",
                                key=f"cancel_no_{job_id}",
                                use_container_width=True,
                            ):
                                st.session_state.pop(f"cancel_confirm_{job_id}", None)
                                st.rerun()

    # ---------------- Completed – Unpaid ----------------
    with col_b:
        unpaid = jobs_df[jobs_df["status"] == STATUS_COMPLETED_UNPAID]
        st.subheader(f"Completed – Unpaid ({len(unpaid)})")

        if unpaid.empty:
            st.info("No unpaid jobs. All clear! ✅")
        else:
            for _, row in unpaid.iterrows():
                job_id = int(row["job_id"])

                st.markdown(
                    "<hr style='margin:6px 0; opacity:0.25;'>",
                    unsafe_allow_html=True,
                )

                left, right = st.columns([4, 1])

                with left:
                    st.markdown(
                        f"""
                        <div style="line-height:1.4;">
                            <strong>🏸 Job #{job_id} – {esc(row['customer_name'])}</strong><br>
                            {esc(row['string_type'])} @ {row['tension_lbs']} lbs
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                with right:
                    if st.button("💰 Mark Paid", key=f"paid_{job_id}"):
                        jobs_df.loc[
                            jobs_df["job_id"] == job_id, "status"
                        ] = STATUS_COMPLETED_PAID
                        save_jobs(jobs_df)
                        st.rerun()

    return jobs_df