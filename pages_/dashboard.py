from __future__ import annotations

import pandas as pd
import streamlit as st

from pages_.common import (
    STATUS_CANCELLED,
    STATUS_COMPLETED_PAID,
    STATUS_COMPLETED_UNPAID,
    STATUS_IN_PROGRESS,
    MAX_TENSION_LBS,
    MIN_TENSION_LBS,
    esc,
    safe_index,
    set_job_status,
    update_job_specs,
)
from pages_.ui import flash


def page_dashboard(jobs_df: pd.DataFrame, strings_df: pd.DataFrame) -> None:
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
                        index=safe_index(string_options, row["string_type"]),
                        key=f"string_{job_id}",
                    )

                    tension = st.slider(
                        "Tension (lbs)", MIN_TENSION_LBS, MAX_TENSION_LBS,
                        int(row["tension_lbs"]), 1,
                        key=f"tension_{job_id}",
                    )

                    # Save details (string/tension only, no status change)
                    if st.button(
                        "💾 Save changes",
                        key=f"save_{job_id}",
                        width="stretch",
                    ):
                        update_job_specs(job_id, string_choice, tension)
                        flash("Changes saved.")
                        st.rerun()

                    st.caption("Update status")
                    b1, b2, b3 = st.columns(3)

                    with b1:
                        if st.button(
                            "✅ Complete",
                            key=f"complete_{job_id}",
                            width="stretch",
                        ):
                            set_job_status(
                                job_id, STATUS_COMPLETED_UNPAID,
                                string_choice, tension,
                            )
                            st.rerun()

                    with b2:
                        if st.button(
                            "💰 Mark Paid",
                            key=f"paid_inprog_{job_id}",
                            width="stretch",
                        ):
                            set_job_status(
                                job_id, STATUS_COMPLETED_PAID,
                                string_choice, tension,
                            )
                            st.rerun()

                    with b3:
                        if st.button(
                            "🚫 Cancel",
                            key=f"cancel_{job_id}",
                            width="stretch",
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
                                width="stretch",
                            ):
                                set_job_status(
                                    job_id, STATUS_CANCELLED,
                                    string_choice, tension,
                                )
                                st.session_state.pop(f"cancel_confirm_{job_id}", None)
                                st.rerun()
                        with no:
                            if st.button(
                                "No, keep it",
                                key=f"cancel_no_{job_id}",
                                width="stretch",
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
                        set_job_status(job_id, STATUS_COMPLETED_PAID)
                        st.rerun()