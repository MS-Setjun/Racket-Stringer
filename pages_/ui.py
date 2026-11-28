from __future__ import annotations

import math

import pandas as pd
import streamlit as st

FLASH_KEY = "flash_messages"
PAGE_SIZE = 25


def flash(message: str, level: str = "success") -> None:
    """Queue a message so that it survives st.rerun()."""
    st.session_state.setdefault(FLASH_KEY, []).append((level, message))


def show_flash() -> None:
    """Show queued messages once. `level` is "success", "warning", etc."""
    for level, message in st.session_state.pop(FLASH_KEY, []):
        getattr(st, level)(message)


def paginate(df: pd.DataFrame, key: str) -> pd.DataFrame:
    """Return one page of rows, with a page picker if there is more than one."""
    total_pages = max(1, math.ceil(len(df) / PAGE_SIZE))
    if total_pages == 1:
        return df

    page = st.number_input(
        f"Page (of {total_pages})",
        min_value=1,
        max_value=total_pages,
        value=1,
        step=1,
        # A new page count gets a new widget, so the page is never out of range.
        key=f"{key}_{total_pages}",
    )
    start = (int(page) - 1) * PAGE_SIZE
    end = min(start + PAGE_SIZE, len(df))
    st.caption(f"Showing {start + 1}–{end} of {len(df)}")
    return df.iloc[start:end]
