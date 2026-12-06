"""Explicit, additive SQLite migrations for CampusFlow 360.

The Phase 2 migration always builds a new database copy. It never writes to
the source database and refuses to replace an existing destination.
"""

from __future__ import annotations

import sqlite3
import unicodedata
from pathlib import Path
from typing import Any


ACADEMIC_SCHEMA_VERSION = "20261207_01_academic_core"
PRESERVED_TABLES = ("students", "attendance", "fee_payments", "users", "activities")


def _normalize_department(value: str) -> str:
    return unicodedata.normalize("NFKC", value).strip().casefold()


def _table_exists(connection: sqlite3.Connection, table: str) -> bool:
    return connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
    ).fetchone() is not None


def _row_counts(connection: sqlite3.Connection) -> dict[str, int]:
    return {
        table: int(connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])
        for table in PRESERVED_TABLES
    }


def _apply_academic_schema(connection: sqlite3.Connection) -> None:
    """Apply the initial academic schema inside the caller's transaction."""
    connection.execute(
        """CREATE TABLE IF NOT EXISTS schema_migrations (
               version TEXT PRIMARY KEY,
               applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
           )"""
    )
    if connection.execute(
        "SELECT 1 FROM schema_migrations WHERE version=?", (ACADEMIC_SCHEMA_VERSION,)
    ).fetchone():
        return

    statements = (
        """CREATE TABLE departments (
               department_id INTEGER PRIMARY KEY AUTOINCREMENT,
               department_code TEXT COLLATE NOCASE UNIQUE,
               name TEXT NOT NULL COLLATE NOCASE UNIQUE,
               normalized_name TEXT NOT NULL UNIQUE,
               is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
               created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
           )""",
        """CREATE TABLE courses (
               course_id INTEGER PRIMARY KEY AUTOINCREMENT,
               department_id INTEGER NOT NULL REFERENCES departments(department_id) ON DELETE RESTRICT,
               course_code TEXT NOT NULL COLLATE NOCASE,
               name TEXT NOT NULL,
               duration_semesters INTEGER CHECK (duration_semesters IS NULL OR duration_semesters > 0),
               is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
               created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
               UNIQUE (department_id, course_code)
           )""",
        """CREATE TABLE semesters (
               semester_id INTEGER PRIMARY KEY AUTOINCREMENT,
               academic_year TEXT NOT NULL,
               term_number INTEGER NOT NULL CHECK (term_number > 0),
               label TEXT NOT NULL,
               start_date TEXT NOT NULL,
               end_date TEXT NOT NULL,
               created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
               CHECK (date(start_date) IS NOT NULL AND date(end_date) IS NOT NULL),
               CHECK (date(end_date) >= date(start_date)),
               UNIQUE (academic_year, term_number)
           )""",
        """CREATE TABLE subjects (
               subject_id INTEGER PRIMARY KEY AUTOINCREMENT,
               course_id INTEGER NOT NULL REFERENCES courses(course_id) ON DELETE RESTRICT,
               subject_code TEXT NOT NULL COLLATE NOCASE,
               name TEXT NOT NULL COLLATE NOCASE,
               credits REAL NOT NULL CHECK (credits > 0),
               is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
               created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
               UNIQUE (course_id, subject_code),
               UNIQUE (subject_id, course_id)
           )""",
        """CREATE TABLE student_enrollments (
               enrollment_id INTEGER PRIMARY KEY AUTOINCREMENT,
               student_id TEXT NOT NULL REFERENCES students(student_id) ON DELETE RESTRICT,
               course_id INTEGER NOT NULL REFERENCES courses(course_id) ON DELETE RESTRICT,
               semester_id INTEGER NOT NULL REFERENCES semesters(semester_id) ON DELETE RESTRICT,
               enrolled_on TEXT NOT NULL,
               status TEXT NOT NULL DEFAULT 'Enrolled'
                   CHECK (status IN ('Enrolled', 'Completed', 'Withdrawn')),
               created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
               UNIQUE (student_id, course_id, semester_id),
               UNIQUE (enrollment_id, course_id, semester_id)
           )""",
        """CREATE TABLE examinations (
               exam_id INTEGER PRIMARY KEY AUTOINCREMENT,
               course_id INTEGER NOT NULL REFERENCES courses(course_id) ON DELETE RESTRICT,
               subject_id INTEGER NOT NULL,
               semester_id INTEGER NOT NULL REFERENCES semesters(semester_id) ON DELETE RESTRICT,
               exam_type TEXT NOT NULL,
               name TEXT NOT NULL COLLATE NOCASE,
               exam_date TEXT,
               max_marks REAL NOT NULL CHECK (max_marks > 0),
               weight_percent REAL CHECK (weight_percent IS NULL OR weight_percent BETWEEN 0 AND 100),
               created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
               FOREIGN KEY (subject_id, course_id)
                   REFERENCES subjects(subject_id, course_id) ON DELETE RESTRICT,
               UNIQUE (course_id, subject_id, semester_id, name),
               UNIQUE (exam_id, course_id, semester_id),
               CHECK (exam_date IS NULL OR date(exam_date) IS NOT NULL)
           )""",
        """CREATE TABLE student_marks (
               mark_id INTEGER PRIMARY KEY AUTOINCREMENT,
               enrollment_id INTEGER NOT NULL,
               exam_id INTEGER NOT NULL,
               course_id INTEGER NOT NULL,
               semester_id INTEGER NOT NULL,
               marks_obtained REAL NOT NULL CHECK (marks_obtained >= 0),
               entered_by_user_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
               updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
               FOREIGN KEY (enrollment_id, course_id, semester_id)
                   REFERENCES student_enrollments(enrollment_id, course_id, semester_id) ON DELETE RESTRICT,
               FOREIGN KEY (exam_id, course_id, semester_id)
                   REFERENCES examinations(exam_id, course_id, semester_id) ON DELETE RESTRICT,
               UNIQUE (enrollment_id, exam_id)
           )""",
        "CREATE INDEX idx_students_department_id ON students(department_id)",
        "CREATE INDEX idx_courses_department_id ON courses(department_id)",
        "CREATE INDEX idx_subjects_course_id ON subjects(course_id)",
        "CREATE INDEX idx_enrollments_student_semester ON student_enrollments(student_id, semester_id)",
        "CREATE INDEX idx_enrollments_course_semester ON student_enrollments(course_id, semester_id)",
        "CREATE INDEX idx_examinations_course_semester ON examinations(course_id, semester_id)",
        "CREATE INDEX idx_examinations_subject ON examinations(subject_id)",
        "CREATE INDEX idx_marks_enrollment ON student_marks(enrollment_id)",
        "CREATE INDEX idx_marks_exam ON student_marks(exam_id)",
    )

    for statement in statements[:7]:
        connection.execute(statement)

    student_columns = {
        row["name"] for row in connection.execute("PRAGMA table_info(students)")
    }
    if "department_id" not in student_columns:
        connection.execute(
            "ALTER TABLE students ADD COLUMN department_id INTEGER "
            "REFERENCES departments(department_id) ON DELETE SET NULL"
        )

    # Merge only exact normalized labels. No course, enrollment, exam, or mark
    # is inferred from the legacy student fields.
    legacy_students = connection.execute(
        "SELECT student_id, department FROM students ORDER BY student_id"
    ).fetchall()
    for student in legacy_students:
        display_name = (student["department"] or "").strip()
        normalized = _normalize_department(display_name)
        if not normalized:
            continue
        connection.execute(
            "INSERT INTO departments (name, normalized_name) VALUES (?, ?) "
            "ON CONFLICT(normalized_name) DO NOTHING",
            (display_name, normalized),
        )
        department_id = connection.execute(
            "SELECT department_id FROM departments WHERE normalized_name=?", (normalized,)
        ).fetchone()[0]
        connection.execute(
            "UPDATE students SET department_id=? WHERE student_id=?",
            (department_id, student["student_id"]),
        )

    for statement in statements[7:]:
        connection.execute(statement)
    connection.execute(
        "INSERT INTO schema_migrations (version) VALUES (?)", (ACADEMIC_SCHEMA_VERSION,)
    )


def migrate_database_copy(source_path: str | Path, target_path: str | Path) -> dict[str, Any]:
    """Copy a source database read-only, migrate only the new copy, and verify it."""
    source = Path(source_path).expanduser().resolve()
    target = Path(target_path).expanduser().resolve()
    if source == target:
        raise ValueError("Source and target must be different paths; the source is never migrated in place.")
    if not source.is_file():
        raise FileNotFoundError(f"Source database was not found: {source}")
    if target.exists():
        raise FileExistsError(f"Target already exists; refusing to overwrite it: {target}")

    target.parent.mkdir(parents=True, exist_ok=True)
    source_connection = sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)
    source_connection.row_factory = sqlite3.Row
    target_connection = sqlite3.connect(target)
    try:
        tables = {
            row["name"]
            for row in source_connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        if not set(PRESERVED_TABLES).issubset(tables):
            raise ValueError("Source is missing one or more required Phase 1 tables.")
        before_counts = _row_counts(source_connection)
        source_connection.backup(target_connection)
        target_connection.commit()
    finally:
        target_connection.close()
        source_connection.close()

    migration_connection = sqlite3.connect(target)
    migration_connection.row_factory = sqlite3.Row
    migration_connection.execute("PRAGMA foreign_keys = ON")
    try:
        migration_connection.execute("BEGIN IMMEDIATE")
        _apply_academic_schema(migration_connection)
        migration_connection.commit()
    except Exception:
        migration_connection.rollback()
        migration_connection.close()
        raise
    migration_connection.close()

    verification = sqlite3.connect(target.as_uri() + "?mode=ro", uri=True)
    verification.row_factory = sqlite3.Row
    try:
        after_counts = _row_counts(verification)
        integrity = verification.execute("PRAGMA integrity_check").fetchone()[0]
        foreign_key_violations = [
            tuple(row) for row in verification.execute("PRAGMA foreign_key_check")
        ]
        academic_counts = {
            table: int(verification.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])
            for table in ("departments", "courses", "semesters", "subjects",
                          "student_enrollments", "examinations", "student_marks")
        }
        applied = verification.execute(
            "SELECT COUNT(*) FROM schema_migrations WHERE version=?",
            (ACADEMIC_SCHEMA_VERSION,),
        ).fetchone()[0]
    finally:
        verification.close()

    if before_counts != after_counts:
        raise RuntimeError("Preserved Phase 1 table counts changed during migration.")
    if integrity != "ok" or foreign_key_violations:
        raise RuntimeError("Migrated copy failed SQLite integrity or foreign-key validation.")
    if not applied or any(academic_counts[table] for table in (
        "courses", "semesters", "subjects", "student_enrollments", "examinations", "student_marks"
    )):
        raise RuntimeError("Migration marker missing or unexpected academic records were created.")

    return {
        "source_path": str(source),
        "target_path": str(target),
        "preserved_row_counts": after_counts,
        "academic_row_counts": academic_counts,
        "integrity_check": integrity,
        "foreign_key_violations": len(foreign_key_violations),
        "migration_applied": bool(applied),
    }
