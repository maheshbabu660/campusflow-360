"""SQLite persistence and analytics for the Student Management System."""

from __future__ import annotations

import os
import math
import sqlite3
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Any, Iterator


DEFAULT_DB_PATH = Path(__file__).resolve().parent / "students.db"


def get_database_path() -> Path:
    """Return the active database path without opening or modifying it."""
    return Path(os.environ.get("STUDENT_DB_PATH", DEFAULT_DB_PATH)).expanduser().resolve()


@contextmanager
def _connect(db_path: str | Path | None = None) -> Iterator[sqlite3.Connection]:
    path = Path(db_path or os.environ.get("STUDENT_DB_PATH", DEFAULT_DB_PATH))
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database(db_path: str | Path | None = None) -> None:
    """Create new tables and add compatible columns to existing databases."""
    with _connect(db_path) as connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS students (
                student_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT NOT NULL COLLATE NOCASE UNIQUE,
                department TEXT NOT NULL,
                marks REAL NOT NULL CHECK (marks >= 0 AND marks <= 100),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        columns = {row[1] for row in connection.execute("PRAGMA table_info(students)")}
        if "status" not in columns:
            connection.execute("ALTER TABLE students ADD COLUMN status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Inactive'))")
        if "fee_due" not in columns:
            connection.execute("ALTER TABLE students ADD COLUMN fee_due REAL NOT NULL DEFAULT 0 CHECK (fee_due >= 0)")
        connection.executescript(
            """CREATE TABLE IF NOT EXISTS attendance (
                   attendance_id INTEGER PRIMARY KEY AUTOINCREMENT,
                   student_id TEXT NOT NULL REFERENCES students(student_id) ON DELETE CASCADE,
                   attendance_date TEXT NOT NULL,
                   status TEXT NOT NULL CHECK (status IN ('Present', 'Absent')),
                   UNIQUE(student_id, attendance_date)
               );
               CREATE TABLE IF NOT EXISTS fee_payments (
                   payment_id INTEGER PRIMARY KEY AUTOINCREMENT,
                   student_id TEXT NOT NULL REFERENCES students(student_id) ON DELETE CASCADE,
                   amount REAL NOT NULL CHECK (amount > 0),
                   paid_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                   note TEXT NOT NULL DEFAULT ''
               );
               CREATE TABLE IF NOT EXISTS activities (
                   activity_id INTEGER PRIMARY KEY AUTOINCREMENT,
                   event TEXT NOT NULL,
                   details TEXT NOT NULL,
                   created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
               );
               CREATE TABLE IF NOT EXISTS users (
                   user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                   name TEXT NOT NULL,
                   email TEXT NOT NULL COLLATE NOCASE UNIQUE,
                   password_hash TEXT NOT NULL,
                   role TEXT NOT NULL CHECK (role IN ('Admin', 'Staff', 'Viewer')),
                   is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
                   auth_version INTEGER NOT NULL DEFAULT 0,
                   created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
               );"""
        )
        user_columns = {row[1] for row in connection.execute("PRAGMA table_info(users)")}
        if "auth_version" not in user_columns:
            connection.execute("ALTER TABLE users ADD COLUMN auth_version INTEGER NOT NULL DEFAULT 0")


def _log_activity(connection: sqlite3.Connection, event: str, details: str) -> None:
    connection.execute("INSERT INTO activities (event, details) VALUES (?, ?)", (event, details))


def user_count(db_path: str | Path | None = None) -> int:
    with _connect(db_path) as connection:
        return connection.execute("SELECT COUNT(*) FROM users").fetchone()[0]


def create_first_admin(name: str, email: str, password_hash: str, db_path: str | Path | None = None) -> int:
    """Create the initial administrator only while the account table is empty."""
    with _connect(db_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        if connection.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
            raise ValueError("Initial administrator setup has already been completed.")
        cursor = connection.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'Admin')",
            (name.strip(), email.strip().lower(), password_hash),
        )
        _log_activity(connection, "Administrator created", f"{name.strip()} completed the initial workspace setup")
        return int(cursor.lastrowid)


def create_user(name: str, email: str, password_hash: str, role: str, db_path: str | Path | None = None) -> int:
    if role not in {"Admin", "Staff", "Viewer"}:
        raise ValueError("Role must be Admin, Staff, or Viewer.")
    with _connect(db_path) as connection:
        cursor = connection.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
            (name.strip(), email.strip().lower(), password_hash, role),
        )
        _log_activity(connection, "User created", f"{name.strip()} was added as {role}")
        return int(cursor.lastrowid)


def list_users(db_path: str | Path | None = None) -> list[dict[str, Any]]:
    with _connect(db_path) as connection:
        rows = connection.execute(
            "SELECT user_id, name, email, role, is_active, created_at FROM users ORDER BY name COLLATE NOCASE"
        ).fetchall()
    return [dict(row) for row in rows]


def get_user_for_auth(email: str, db_path: str | Path | None = None) -> dict[str, Any] | None:
    with _connect(db_path) as connection:
        row = connection.execute(
            "SELECT user_id, name, email, password_hash, role, is_active FROM users WHERE email = ? COLLATE NOCASE",
            (email.strip(),),
        ).fetchone()
    return dict(row) if row else None


def get_user_by_id(user_id: int, db_path: str | Path | None = None) -> dict[str, Any] | None:
    with _connect(db_path) as connection:
        row = connection.execute(
            "SELECT user_id, name, email, role, is_active, auth_version FROM users WHERE user_id = ?", (user_id,)
        ).fetchone()
    return dict(row) if row else None


def set_user_active(user_id: int, is_active: bool, db_path: str | Path | None = None) -> None:
    with _connect(db_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        user = connection.execute("SELECT name, role, is_active FROM users WHERE user_id=?", (user_id,)).fetchone()
        if user is None:
            raise ValueError("User was not found.")
        if not is_active and user["role"] == "Admin" and user["is_active"]:
            admins = connection.execute("SELECT COUNT(*) FROM users WHERE role='Admin' AND is_active=1").fetchone()[0]
            if admins <= 1:
                raise ValueError("The last active administrator cannot be deactivated.")
        connection.execute("UPDATE users SET is_active=? WHERE user_id=?", (int(is_active), user_id))
        action = "activated" if is_active else "deactivated"
        _log_activity(connection, "User access changed", f"{user['name']} was {action}")


def set_user_role(user_id: int, role: str, db_path: str | Path | None = None) -> None:
    if role not in {"Admin", "Staff", "Viewer"}:
        raise ValueError("Role must be Admin, Staff, or Viewer.")
    with _connect(db_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        user = connection.execute("SELECT name, role, is_active FROM users WHERE user_id=?", (user_id,)).fetchone()
        if user is None:
            raise ValueError("User was not found.")
        if user["role"] == "Admin" and user["is_active"] and role != "Admin":
            admins = connection.execute("SELECT COUNT(*) FROM users WHERE role='Admin' AND is_active=1").fetchone()[0]
            if admins <= 1:
                raise ValueError("The last active administrator cannot lose administrator access.")
        connection.execute("UPDATE users SET role=? WHERE user_id=?", (role, user_id))
        _log_activity(connection, "User role changed", f"{user['name']}'s role changed from {user['role']} to {role}")


def update_user_password(user_id: int, password_hash: str, db_path: str | Path | None = None) -> None:
    with _connect(db_path) as connection:
        user = connection.execute("SELECT name FROM users WHERE user_id=?", (user_id,)).fetchone()
        if user is None:
            raise ValueError("User was not found.")
        connection.execute("UPDATE users SET password_hash=?, auth_version=auth_version+1 WHERE user_id=?", (password_hash, user_id))
        _log_activity(connection, "User password reset", f"Password was reset for {user['name']}")


def _student_operational_fields(student: dict[str, Any]) -> tuple[str, float]:
    status = student.get("status", "Active")
    if status not in {"Active", "Inactive"}:
        raise ValueError("Student status must be Active or Inactive.")
    try:
        fee_due = float(student.get("fee_due", 0))
    except (TypeError, ValueError):
        raise ValueError("Fee due must be a non-negative number.") from None
    if not math.isfinite(fee_due) or fee_due < 0:
        raise ValueError("Fee due must be a non-negative number.")
    return status, fee_due


def list_students(
    db_path: str | Path | None = None,
    search: str = "",
    department: str | None = None,
    status: str | None = None,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    parameters: list[str] = []
    if search.strip():
        pattern = f"%{search.strip()}%"
        clauses.append("(student_id LIKE ? OR name LIKE ? OR email LIKE ? OR department LIKE ?)")
        parameters.extend([pattern] * 4)
    if department and department != "All departments":
        clauses.append("department = ?")
        parameters.append(department)
    if status and status != "All statuses":
        clauses.append("status = ?")
        parameters.append(status)
    where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    with _connect(db_path) as connection:
        rows = connection.execute(
            "SELECT student_id, name, email, department, marks, status, fee_due, created_at FROM students"
            + where + " ORDER BY name COLLATE NOCASE, student_id", parameters,
        ).fetchall()
    return [dict(row) for row in rows]


def get_student(student_id: str, db_path: str | Path | None = None) -> dict[str, Any] | None:
    with _connect(db_path) as connection:
        row = connection.execute("SELECT * FROM students WHERE student_id = ?", (student_id,)).fetchone()
    return dict(row) if row else None


def add_student(student: dict[str, Any], db_path: str | Path | None = None) -> None:
    status, fee_due = _student_operational_fields(student)
    with _connect(db_path) as connection:
        connection.execute(
            "INSERT INTO students (student_id, name, email, department, marks, status, fee_due) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (student["student_id"], student["name"], student["email"], student["department"],
             student["marks"], status, fee_due),
        )
        _log_activity(connection, "Student added", f"{student['name']} ({student['student_id']}) was registered")


def add_students_if_missing(students: list[dict[str, Any]], db_path: str | Path | None = None) -> int:
    """Insert sample records only when neither their ID nor email already exists."""
    inserted = 0
    with _connect(db_path) as connection:
        for student in students:
            cursor = connection.execute(
                """INSERT INTO students (student_id, name, email, department, marks)
                   VALUES (?, ?, ?, ?, ?) ON CONFLICT DO NOTHING""",
                (student["student_id"], student["name"], student["email"], student["department"], student["marks"]),
            )
            inserted += cursor.rowcount
            if cursor.rowcount:
                _log_activity(connection, "Student added", f"{student['name']} ({student['student_id']}) was registered")
    return inserted


def update_student(student_id: str, student: dict[str, Any], db_path: str | Path | None = None) -> None:
    status, fee_due = _student_operational_fields(student)
    with _connect(db_path) as connection:
        cursor = connection.execute(
            "UPDATE students SET name=?, email=?, department=?, marks=?, status=?, fee_due=? WHERE student_id=?",
            (student["name"], student["email"], student["department"], student["marks"],
             status, fee_due, student_id),
        )
        if cursor.rowcount == 0:
            raise ValueError(f"Student {student_id} was not found.")
        _log_activity(connection, "Student updated", f"{student['name']} ({student_id}) details were updated")


def delete_student(student_id: str, db_path: str | Path | None = None) -> bool:
    with _connect(db_path) as connection:
        row = connection.execute("SELECT name FROM students WHERE student_id=?", (student_id,)).fetchone()
        cursor = connection.execute("DELETE FROM students WHERE student_id=?", (student_id,))
        if cursor.rowcount and row:
            _log_activity(connection, "Student removed", f"{row['name']} ({student_id}) was removed")
    return cursor.rowcount > 0


def get_operational_stats(db_path: str | Path | None = None) -> dict[str, float | int | None]:
    with _connect(db_path) as connection:
        row = connection.execute(
            """SELECT COUNT(*) AS total_students,
                      SUM(CASE WHEN status='Active' THEN 1 ELSE 0 END) AS active_students,
                      SUM(CASE WHEN status='Inactive' THEN 1 ELSE 0 END) AS inactive_students,
                      COALESCE(AVG(marks), 0) AS average_marks,
                      SUM(fee_due) AS total_fees_due,
                      (SELECT COALESCE(SUM(amount), 0) FROM fee_payments) AS total_fees_paid,
                      (SELECT COALESCE(SUM(MAX(0, s.fee_due - COALESCE(p.paid, 0))), 0)
                         FROM students s LEFT JOIN (
                             SELECT student_id, SUM(amount) AS paid FROM fee_payments GROUP BY student_id
                         ) p USING(student_id)) AS outstanding_fees,
                      (SELECT 100.0 * SUM(CASE WHEN marks >= 50 THEN 1 ELSE 0 END) / COUNT(*)
                         FROM students) AS pass_percentage,
                      (SELECT COUNT(*) FROM (
                           SELECT a.student_id
                           FROM attendance a
                           GROUP BY a.student_id
                           HAVING 100.0 * SUM(CASE WHEN a.status='Present' THEN 1 ELSE 0 END) / COUNT(*) < 75
                       )) AS students_at_risk,
                      (SELECT COUNT(*) FROM attendance) AS attendance_records,
                      (SELECT SUM(CASE WHEN status='Present' THEN 1 ELSE 0 END) FROM attendance) AS present_records
               FROM students"""
        ).fetchone()
    total_due = row["total_fees_due"] or 0
    attendance_count = row["attendance_records"] or 0
    return {
        "total_students": row["total_students"], "active_students": row["active_students"] or 0,
        "inactive_students": row["inactive_students"] or 0, "average_marks": row["average_marks"],
        "attendance_percentage": (100 * (row["present_records"] or 0) / attendance_count) if attendance_count else None,
        "fee_collection_percentage": min(100, 100 * row["total_fees_paid"] / total_due) if total_due else None,
        "total_fees_due": total_due, "total_fees_paid": row["total_fees_paid"],
        "outstanding_fees": row["outstanding_fees"] or 0,
        "pass_percentage": row["pass_percentage"],
        "students_at_risk": row["students_at_risk"] or 0,
        "attendance_records": attendance_count,
    }


def get_dashboard_stats(db_path: str | Path | None = None) -> dict[str, float | int]:
    """Keep the original dashboard contract for callers using its two metrics."""
    stats = get_operational_stats(db_path)
    return {"total_students": stats["total_students"], "average_marks": stats["average_marks"]}


def list_departments(db_path: str | Path | None = None) -> list[str]:
    with _connect(db_path) as connection:
        rows = connection.execute("SELECT DISTINCT department FROM students ORDER BY department COLLATE NOCASE").fetchall()
    return [row[0] for row in rows]


def department_distribution(db_path: str | Path | None = None) -> list[dict[str, Any]]:
    """Return current student counts by department for dashboard reporting."""
    with _connect(db_path) as connection:
        rows = connection.execute(
            "SELECT department, COUNT(*) AS total FROM students "
            "GROUP BY department ORDER BY total DESC, department COLLATE NOCASE"
        ).fetchall()
    return [dict(row) for row in rows]


def academic_performance_distribution(db_path: str | Path | None = None) -> list[dict[str, Any]]:
    """Bucket the currently stored student marks into documented score bands."""
    bands = (("Below 50", 0), ("50–59", 50), ("60–69", 60), ("70–79", 70), ("80–89", 80), ("90–100", 90))
    with _connect(db_path) as connection:
        counts = connection.execute(
            "SELECT CASE WHEN marks < 50 THEN 'Below 50' WHEN marks < 60 THEN '50–59' "
            "WHEN marks < 70 THEN '60–69' WHEN marks < 80 THEN '70–79' "
            "WHEN marks < 90 THEN '80–89' ELSE '90–100' END AS band, COUNT(*) AS total "
            "FROM students GROUP BY band"
        ).fetchall()
    count_by_band = {row["band"]: row["total"] for row in counts}
    return [{"band": band, "total": count_by_band.get(band, 0)} for band, _ in bands]


def top_performing_students(limit: int = 10, db_path: str | Path | None = None) -> list[dict[str, Any]]:
    """Return students ranked by their current overall marks value."""
    with _connect(db_path) as connection:
        rows = connection.execute(
            "SELECT student_id, name, department, marks FROM students "
            "ORDER BY marks DESC, name COLLATE NOCASE, student_id LIMIT ?", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]


def enrollment_trend(db_path: str | Path | None = None) -> list[dict[str, Any]]:
    with _connect(db_path) as connection:
        rows = connection.execute(
            "SELECT strftime('%Y-%m', created_at) AS month, COUNT(*) AS total FROM students GROUP BY month ORDER BY month"
        ).fetchall()
    return [dict(row) for row in rows]


def attendance_trend(db_path: str | Path | None = None) -> list[dict[str, Any]]:
    with _connect(db_path) as connection:
        rows = connection.execute(
            """SELECT strftime('%Y-%m', attendance_date) AS month,
                      ROUND(100.0 * SUM(CASE WHEN status='Present' THEN 1 ELSE 0 END) / COUNT(*), 1) AS percentage
               FROM attendance GROUP BY month ORDER BY month"""
        ).fetchall()
    return [dict(row) for row in rows]


def fee_trend(db_path: str | Path | None = None) -> list[dict[str, Any]]:
    with _connect(db_path) as connection:
        rows = connection.execute(
            """SELECT strftime('%Y-%m', paid_at) AS month, ROUND(SUM(amount), 2) AS amount
               FROM fee_payments GROUP BY month ORDER BY month"""
        ).fetchall()
    return [dict(row) for row in rows]


def recent_activities(limit: int = 8, db_path: str | Path | None = None) -> list[dict[str, Any]]:
    with _connect(db_path) as connection:
        rows = connection.execute(
            "SELECT event, details, created_at FROM activities ORDER BY activity_id DESC LIMIT ?", (limit,)
        ).fetchall()
        if not rows:
            rows = connection.execute(
                "SELECT 'Student registered' AS event, name || ' (' || student_id || ') joined' AS details, created_at "
                "FROM students ORDER BY created_at DESC LIMIT ?", (limit,),
            ).fetchall()
    return [dict(row) for row in rows]


def record_attendance(student_id: str, attendance_date: str, status: str, db_path: str | Path | None = None) -> None:
    if status not in {"Present", "Absent"}:
        raise ValueError("Attendance status must be Present or Absent.")
    date.fromisoformat(attendance_date)
    with _connect(db_path) as connection:
        connection.execute(
            "INSERT INTO attendance (student_id, attendance_date, status) VALUES (?, ?, ?) "
            "ON CONFLICT(student_id, attendance_date) DO UPDATE SET status=excluded.status",
            (student_id, attendance_date, status),
        )
        _log_activity(connection, "Attendance recorded", f"Attendance for {student_id} on {attendance_date}: {status}")


def record_attendance_batch(attendance_date: str, attendance: dict[str, str], db_path: str | Path | None = None) -> int:
    """Upsert a daily class register atomically; Unmarked entries are left untouched."""
    date.fromisoformat(attendance_date)
    entries = [(student_id, status) for student_id, status in attendance.items() if status != "Unmarked"]
    if any(status not in {"Present", "Absent"} for _, status in entries):
        raise ValueError("Attendance status must be Present, Absent, or Unmarked.")
    if not entries:
        return 0
    with _connect(db_path) as connection:
        connection.executemany(
            "INSERT INTO attendance (student_id, attendance_date, status) VALUES (?, ?, ?) "
            "ON CONFLICT(student_id, attendance_date) DO UPDATE SET status=excluded.status",
            [(student_id, attendance_date, status) for student_id, status in entries],
        )
        present = sum(status == "Present" for _, status in entries)
        absent = len(entries) - present
        _log_activity(connection, "Daily attendance saved", f"{attendance_date}: {present} present, {absent} absent")
    return len(entries)


def record_fee_payment(student_id: str, amount: float, note: str = "", db_path: str | Path | None = None) -> None:
    try:
        amount = float(amount)
    except (TypeError, ValueError):
        raise ValueError("Payment amount must be greater than zero.") from None
    if not math.isfinite(amount) or amount <= 0:
        raise ValueError("Payment amount must be greater than zero.")
    with _connect(db_path) as connection:
        connection.execute("INSERT INTO fee_payments (student_id, amount, note) VALUES (?, ?, ?)", (student_id, amount, note.strip()))
        _log_activity(connection, "Fee payment recorded", f"{student_id} paid {amount:.2f}")


def recent_payments(limit: int = 20, db_path: str | Path | None = None) -> list[dict[str, Any]]:
    with _connect(db_path) as connection:
        rows = connection.execute(
            """SELECT p.payment_id, p.student_id, s.name, p.amount, p.paid_at, p.note
               FROM fee_payments p JOIN students s USING(student_id)
               ORDER BY p.paid_at DESC, p.payment_id DESC LIMIT ?""", (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def student_fee_balances(db_path: str | Path | None = None) -> list[dict[str, Any]]:
    with _connect(db_path) as connection:
        rows = connection.execute(
            """SELECT s.student_id, s.name, s.fee_due AS amount_due,
                      COALESCE(SUM(p.amount), 0) AS amount_paid,
                      MAX(0, s.fee_due - COALESCE(SUM(p.amount), 0)) AS balance
               FROM students s LEFT JOIN fee_payments p USING(student_id)
               GROUP BY s.student_id ORDER BY s.name COLLATE NOCASE"""
        ).fetchall()
    return [dict(row) for row in rows]


def list_attendance(attendance_date: str, db_path: str | Path | None = None) -> list[dict[str, Any]]:
    with _connect(db_path) as connection:
        rows = connection.execute(
            """SELECT s.student_id, s.name, s.department, a.status FROM students s
               LEFT JOIN attendance a ON a.student_id=s.student_id AND a.attendance_date=?
               WHERE s.status='Active' ORDER BY s.name COLLATE NOCASE""", (attendance_date,),
        ).fetchall()
    return [dict(row) for row in rows]

