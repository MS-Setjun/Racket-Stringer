from __future__ import annotations

import html
import os
import sqlite3
import tempfile
import zipfile
from contextlib import contextmanager
from datetime import datetime

import pandas as pd

from pages_.db import DB_PATH, JOBS_COLUMNS, get_connection, init_db

# ---------------------------------------------------------------------
# Configuration & constants
# ---------------------------------------------------------------------

APP_DIR = os.path.dirname(DB_PATH)

LOGO_PATH = os.path.join(APP_DIR, "logo.png")
FAVICON_PATH = os.path.join(APP_DIR, "favicon.png")

STATUS_IN_PROGRESS = "In Progress"
STATUS_COMPLETED_UNPAID = "Completed – Unpaid"
STATUS_COMPLETED_PAID = "Completed – Paid"
STATUS_CANCELLED = "Cancelled"

JOB_STATUSES = [
    STATUS_IN_PROGRESS,
    STATUS_COMPLETED_UNPAID,
    STATUS_COMPLETED_PAID,
    STATUS_CANCELLED,
]

DEFAULT_STRING = "Yonex BG80"
DEFAULT_TENSION_LBS = 26
MIN_TENSION_LBS = 18
MAX_TENSION_LBS = 34

COMPLETED_STATUSES = (STATUS_COMPLETED_UNPAID, STATUS_COMPLETED_PAID)
IMPORT_DATE = "2024-01-01T00:00:00"

# Used by the backup/restore page — only the DB file is included now.
ALLOWED_BACKUP_FILES = {os.path.basename(DB_PATH)}

# ---------------------------------------------------------------------
# Data loading (SQLite-backed)
# ---------------------------------------------------------------------

def load_or_init_jobs() -> pd.DataFrame:
    """Load all jobs from the database as a DataFrame with consistent dtypes."""
    init_db()
    conn = get_connection()
    try:
        df = pd.read_sql_query(
            f"SELECT {', '.join(JOBS_COLUMNS)} FROM jobs ORDER BY job_id", conn
        )
    finally:
        conn.close()

    if df.empty:
        df = pd.DataFrame({col: pd.Series(dtype="object") for col in JOBS_COLUMNS})

    df["job_id"] = df["job_id"].astype("Int64")
    df["tension_lbs"] = df["tension_lbs"].astype("Int64")
    for col in ("customer_name", "string_type", "status", "created_at", "completed_at"):
        df[col] = df[col].astype("string")

    return df


def load_or_init_customers() -> pd.DataFrame:
    init_db()
    conn = get_connection()
    try:
        df = pd.read_sql_query(
            "SELECT customer_name FROM customers ORDER BY customer_name", conn
        )
    finally:
        conn.close()

    if df.empty:
        df = pd.DataFrame({"customer_name": pd.Series(dtype="object")})
    df["customer_name"] = df["customer_name"].astype("string")
    return df


def load_or_init_strings() -> pd.DataFrame:
    init_db()
    conn = get_connection()
    try:
        df = pd.read_sql_query(
            "SELECT string_type FROM strings ORDER BY string_type", conn
        )
    finally:
        conn.close()

    if df.empty:
        df = pd.DataFrame({"string_type": pd.Series(dtype="object")})
    df["string_type"] = df["string_type"].astype("string")
    return df


# ---------------------------------------------------------------------
# Database writes: each one changes only the rows it needs to
# ---------------------------------------------------------------------

@contextmanager
def transaction():
    """Commit if the block succeeds, roll back if it fails, always close."""
    conn = get_connection()
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def _add_customer(conn: sqlite3.Connection, name: str) -> None:
    conn.execute("INSERT OR IGNORE INTO customers (customer_name) VALUES (?)", (name,))


def _insert_job(
    conn: sqlite3.Connection,
    customer_name: str,
    string_type: str,
    tension: int,
    status: str,
    created_at: str,
    completed_at: str | None = None,
) -> int:
    """Insert one job. The database assigns the job number."""
    cursor = conn.execute(
        "INSERT INTO jobs (customer_name, string_type, tension_lbs, status, "
        "created_at, completed_at) VALUES (?, ?, ?, ?, ?, ?)",
        (customer_name, string_type, int(tension), status, created_at, completed_at),
    )
    return cursor.lastrowid


def create_jobs(
    customer_name: str, string_type: str, tension: int, quantity: int
) -> list[int]:
    """Create one In Progress job per racket and return the job numbers."""
    now = datetime.now().isoformat()
    with transaction() as conn:
        _add_customer(conn, customer_name)
        return [
            _insert_job(
                conn, customer_name, string_type, tension, STATUS_IN_PROGRESS, now
            )
            for _ in range(quantity)
        ]


def update_job_specs(job_id: int, string_type: str, tension: int) -> None:
    with transaction() as conn:
        conn.execute(
            "UPDATE jobs SET string_type = ?, tension_lbs = ? WHERE job_id = ?",
            (string_type, int(tension), int(job_id)),
        )


def set_job_status(
    job_id: int,
    status: str,
    string_type: str | None = None,
    tension: int | None = None,
) -> None:
    """Change a job's status (and optionally its specs).

    Completing a job records the completion date. Moving between the two
    completed statuses keeps the original date. Reopening a job clears it.
    """
    assignments = [
        "status = ?",
        "string_type = COALESCE(?, string_type)",
        "tension_lbs = COALESCE(?, tension_lbs)",
    ]
    params: list = [status, string_type, None if tension is None else int(tension)]

    if status in COMPLETED_STATUSES:
        # SQLite evaluates this against the row as it was before the update.
        assignments.append(
            "completed_at = CASE WHEN status IN (?, ?) "
            "AND COALESCE(completed_at, '') <> '' THEN completed_at ELSE ? END"
        )
        params += [*COMPLETED_STATUSES, datetime.now().isoformat()]
    elif status == STATUS_IN_PROGRESS:
        assignments.append("completed_at = NULL")

    with transaction() as conn:
        conn.execute(
            f"UPDATE jobs SET {', '.join(assignments)} WHERE job_id = ?",
            (*params, int(job_id)),
        )


def delete_job(job_id: int) -> None:
    with transaction() as conn:
        conn.execute("DELETE FROM jobs WHERE job_id = ?", (int(job_id),))


def rename_customer(old_name: str, new_name: str) -> bool:
    """Rename a customer and their jobs. False if the new name is taken."""
    try:
        with transaction() as conn:
            conn.execute(
                "UPDATE customers SET customer_name = ? WHERE customer_name = ?",
                (new_name, old_name),
            )
            conn.execute(
                "UPDATE jobs SET customer_name = ? WHERE customer_name = ?",
                (new_name, old_name),
            )
    except sqlite3.IntegrityError:
        return False
    return True


def add_string(string_type: str) -> bool:
    """Add a string type. False if it already exists."""
    with transaction() as conn:
        cursor = conn.execute(
            "INSERT OR IGNORE INTO strings (string_type) VALUES (?)", (string_type,)
        )
        return cursor.rowcount == 1


def delete_strings(names: list[str]) -> tuple[list[str], list[str]]:
    """Delete unused string types. Returns (removed, blocked_because_in_use)."""
    removed, blocked = [], []
    with transaction() as conn:
        for name in names:
            in_use = conn.execute(
                "SELECT 1 FROM jobs WHERE string_type = ? LIMIT 1", (name,)
            ).fetchone()
            if in_use:
                blocked.append(name)
            else:
                conn.execute("DELETE FROM strings WHERE string_type = ?", (name,))
                removed.append(name)
    return removed, blocked


# ---------------------------------------------------------------------
# CSV import
# ---------------------------------------------------------------------

def parse_import_rows(
    df: pd.DataFrame,
) -> tuple[list[tuple[str, str, int]], list[int]]:
    """Validate CSV rows (read with every value as text).

    Returns (valid rows, CSV line numbers of the rows that were rejected).
    """
    valid, skipped = [], []
    columns = df[["Customer_Name", "String_Type", "Tension"]]

    # Line numbers start at 2: header row + 1-indexing.
    for line, (customer, string_type, tension) in enumerate(
        columns.itertuples(index=False, name=None), start=2
    ):
        customer = "" if pd.isna(customer) else str(customer).strip()
        string_type = "" if pd.isna(string_type) else str(string_type).strip()
        try:
            number = float(tension)
        except (ValueError, TypeError):
            number = float("nan")

        # NaN and infinity both fail these checks.
        tension_ok = (
            MIN_TENSION_LBS <= number <= MAX_TENSION_LBS and number.is_integer()
        )

        if customer and string_type and tension_ok:
            valid.append((customer, string_type, int(number)))
        else:
            skipped.append(line)

    return valid, skipped


def import_jobs(rows: list[tuple[str, str, int]], replace: bool) -> None:
    """Import jobs as Completed – Paid, all in one transaction."""
    with transaction() as conn:
        if replace:
            for table in ("jobs", "customers", "strings"):
                conn.execute(f"DELETE FROM {table}")

        for customer, string_type, tension in rows:
            _add_customer(conn, customer)
            conn.execute(
                "INSERT OR IGNORE INTO strings (string_type) VALUES (?)",
                (string_type,),
            )
            _insert_job(
                conn, customer, string_type, tension, STATUS_COMPLETED_PAID,
                IMPORT_DATE, IMPORT_DATE,
            )


# ---------------------------------------------------------------------
# Restore
# ---------------------------------------------------------------------

def _validate_database(path: str) -> None:
    """Raise ValueError unless `path` is a healthy database for this app."""
    required = {
        "jobs": set(JOBS_COLUMNS),
        "customers": {"customer_name"},
        "strings": {"string_type"},
    }
    conn = sqlite3.connect(path)
    try:
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("the database in the backup is damaged.")
        for table, columns in required.items():
            found = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
            if not columns <= found:
                raise ValueError(f"the database has no valid '{table}' table.")
    except sqlite3.DatabaseError as exc:
        raise ValueError("the file in the backup is not a valid database.") from exc
    finally:
        conn.close()


def restore_backup(zip_source) -> None:
    """Replace the live database with the one in a backup ZIP.

    The live database is only touched after the new one passes validation.
    """
    with zipfile.ZipFile(zip_source, "r") as z:
        names = z.namelist()
        if not names:
            raise ValueError("the backup ZIP is empty.")

        # Only our known file is accepted, and it is never extracted by path.
        unexpected = [n for n in names if n not in ALLOWED_BACKUP_FILES]
        if unexpected:
            raise ValueError(
                f"the backup contains unexpected entries: {', '.join(unexpected)}"
            )
        data = z.read(os.path.basename(DB_PATH))

    handle, temp_path = tempfile.mkstemp(suffix=".db", dir=APP_DIR)
    try:
        with os.fdopen(handle, "wb") as f:
            f.write(data)
        _validate_database(temp_path)
        os.chmod(temp_path, 0o644)
        os.replace(temp_path, DB_PATH)
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


def get_latest_job_for_customer(
    jobs_df: pd.DataFrame, customer_name: str
) -> pd.Series | None:
    customer_jobs = jobs_df[jobs_df["customer_name"] == customer_name]
    if customer_jobs.empty:
        return None
    customer_jobs = customer_jobs.sort_values("created_at", ascending=False)
    return customer_jobs.iloc[0]


def safe_index(options: list, value, default: int = 0) -> int:
    """Return options.index(value), or `default` if value isn't present.

    Prevents crashes when a job references a string type (or status) that
    has since been removed/renamed elsewhere in the app.
    """
    try:
        return options.index(value)
    except (ValueError, TypeError):
        return default


def esc(value) -> str:
    """HTML-escape a value before interpolating it into unsafe_allow_html
    markup, to prevent stored XSS via customer names / string types."""
    return html.escape(str(value))


def lbs_to_kg(lbs: float) -> float:
    return round(lbs * 0.45359237, 2)
