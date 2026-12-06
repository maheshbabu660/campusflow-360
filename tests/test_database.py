"""Tests for SQLite persistence and student input validation."""

import math
import sqlite3
import tempfile
import unittest
from pathlib import Path

from database import (
    add_student,
    add_students_if_missing,
    create_first_admin,
    create_user,
    delete_student,
    get_dashboard_stats,
    academic_performance_distribution,
    department_distribution,
    get_user_by_id,
    get_operational_stats,
    attendance_trend,
    fee_trend,
    get_student,
    initialize_database,
    list_departments,
    list_attendance,
    list_students,
    list_users,
    record_attendance,
    record_attendance_batch,
    record_fee_payment,
    student_fee_balances,
    top_performing_students,
    set_user_active,
    set_user_role,
    update_student,
    update_user_password,
)
from validation import validate_student


class StudentManagementTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db = Path(self.temp_dir.name) / "test.sqlite3"
        initialize_database(self.db)
        self.student = {
            "student_id": "S-1", "name": "Avery Chen", "email": "avery@example.edu",
            "department": "Physics", "marks": 88.5,
        }

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_add_search_filter_update_and_delete(self):
        add_student(self.student, self.db)
        self.assertEqual(get_student("S-1", self.db)["name"], "Avery Chen")
        self.assertEqual(len(list_students(self.db, search="physics")), 1)
        self.assertEqual(len(list_students(self.db, department="Physics")), 1)
        self.assertEqual(list_departments(self.db), ["Physics"])
        changed = {**self.student, "name": "Avery C.", "marks": 91}
        update_student("S-1", changed, self.db)
        self.assertEqual(get_student("S-1", self.db)["marks"], 91)
        self.assertTrue(delete_student("S-1", self.db))
        self.assertFalse(delete_student("S-1", self.db))

    def test_dashboard_aggregates_and_empty_database(self):
        self.assertEqual(get_dashboard_stats(self.db), {"total_students": 0, "average_marks": 0})
        add_student(self.student, self.db)
        add_student({**self.student, "student_id": "S-2", "email": "sam@example.edu", "marks": 71.5}, self.db)
        self.assertEqual(get_dashboard_stats(self.db), {"total_students": 2, "average_marks": 80.0})

    def test_duplicate_id_and_email_are_rejected_case_insensitively(self):
        add_student(self.student, self.db)
        with self.assertRaises(sqlite3.IntegrityError):
            add_student({**self.student, "email": "other@example.edu"}, self.db)
        with self.assertRaises(sqlite3.IntegrityError):
            add_student({**self.student, "student_id": "S-2", "email": "AVERY@example.edu"}, self.db)

    def test_database_rejects_out_of_range_marks(self):
        with self.assertRaises(sqlite3.IntegrityError):
            add_student({**self.student, "marks": 101}, self.db)

    def test_update_missing_student_raises(self):
        with self.assertRaisesRegex(ValueError, "was not found"):
            update_student("missing", self.student, self.db)

    def test_demo_seed_is_idempotent_and_preserves_existing(self):
        add_student(self.student, self.db)
        demo = [self.student, {**self.student, "student_id": "S-2", "email": "sam@example.edu"}]
        self.assertEqual(add_students_if_missing(demo, self.db), 1)
        self.assertEqual(add_students_if_missing(demo, self.db), 0)
        self.assertEqual(get_student("S-1", self.db)["name"], "Avery Chen")
        self.assertEqual(get_dashboard_stats(self.db)["total_students"], 2)

    def test_analytics_are_empty_until_attendance_and_fees_are_recorded(self):
        stats = get_operational_stats(self.db)
        self.assertIsNone(stats["attendance_percentage"])
        self.assertIsNone(stats["fee_collection_percentage"])
        add_student({**self.student, "fee_due": 200}, self.db)
        record_attendance("S-1", "2026-12-01", "Present", self.db)
        record_fee_payment("S-1", 100, db_path=self.db)
        stats = get_operational_stats(self.db)
        self.assertEqual(stats["attendance_percentage"], 100)
        self.assertEqual(stats["fee_collection_percentage"], 50)
        self.assertEqual(attendance_trend(self.db)[0]["percentage"], 100)
        self.assertEqual(fee_trend(self.db)[0]["amount"], 100)
        self.assertEqual(student_fee_balances(self.db)[0]["balance"], 100)

    def test_dashboard_metrics_and_breakdowns_use_recorded_values(self):
        first = {**self.student, "fee_due": 200, "marks": 84}
        second = {**self.student, "student_id": "S-2", "email": "sam@example.edu", "name": "Sam", "department": "Math", "fee_due": 100, "marks": 40}
        third = {**self.student, "student_id": "S-3", "email": "lee@example.edu", "name": "Lee", "fee_due": 50, "marks": 98}
        add_student(first, self.db)
        add_student(second, self.db)
        add_student(third, self.db)
        record_fee_payment("S-1", 125, db_path=self.db)
        record_fee_payment("S-3", 75, db_path=self.db)
        record_attendance("S-1", "2026-12-01", "Present", self.db)
        record_attendance("S-2", "2026-12-01", "Absent", self.db)
        record_attendance("S-2", "2026-12-02", "Present", self.db)

        stats = get_operational_stats(self.db)
        self.assertEqual(stats["total_fees_due"], 350)
        self.assertEqual(stats["total_fees_paid"], 200)
        self.assertEqual(stats["outstanding_fees"], 175)
        self.assertAlmostEqual(stats["pass_percentage"], 200 / 3)
        self.assertEqual(stats["students_at_risk"], 1)
        self.assertEqual(department_distribution(self.db), [
            {"department": "Physics", "total": 2}, {"department": "Math", "total": 1},
        ])
        self.assertEqual([row["student_id"] for row in top_performing_students(2, self.db)], ["S-3", "S-1"])
        distribution = {row["band"]: row["total"] for row in academic_performance_distribution(self.db)}
        self.assertEqual(distribution["Below 50"], 1)
        self.assertEqual(distribution["80–89"], 1)
        self.assertEqual(distribution["90–100"], 1)

    def test_attendance_upsert_and_invalid_status(self):
        add_student(self.student, self.db)
        record_attendance("S-1", "2026-12-01", "Absent", self.db)
        record_attendance("S-1", "2026-12-01", "Present", self.db)
        self.assertEqual(get_operational_stats(self.db)["attendance_records"], 1)
        self.assertEqual(get_operational_stats(self.db)["attendance_percentage"], 100)
        with self.assertRaises(ValueError):
            record_attendance("S-1", "2026-12-01", "Late", self.db)

    def test_batch_attendance_saves_register_and_preserves_unmarked_rows(self):
        add_student(self.student, self.db)
        add_student({**self.student, "student_id": "S-2", "email": "sam@example.edu", "name": "Sam"}, self.db)
        self.assertEqual(record_attendance_batch("2026-12-02", {
            "S-1": "Present", "S-2": "Absent",
        }, self.db), 2)
        self.assertEqual(record_attendance_batch("2026-12-02", {
            "S-1": "Unmarked", "S-2": "Present",
        }, self.db), 1)
        attendance = {row["student_id"]: row["status"] for row in list_attendance("2026-12-02", self.db)}
        self.assertEqual(attendance, {"S-1": "Present", "S-2": "Present"})
        with self.assertRaises(ValueError):
            record_attendance_batch("2026-12-02", {"S-1": "Late"}, self.db)

    def test_initialization_migrates_legacy_records_without_deleting_them(self):
        legacy_db = Path(self.temp_dir.name) / "legacy.sqlite3"
        connection = sqlite3.connect(legacy_db)
        try:
            connection.execute("""CREATE TABLE students (
                student_id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
                department TEXT NOT NULL, marks REAL NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")
            connection.execute("INSERT INTO students (student_id, name, email, department, marks) VALUES (?, ?, ?, ?, ?)",
                               ("OLD-1", "Legacy Student", "legacy@example.edu", "History", 75))
            connection.commit()
        finally:
            connection.close()
        initialize_database(legacy_db)
        migrated = get_student("OLD-1", legacy_db)
        self.assertEqual(migrated["name"], "Legacy Student")
        self.assertEqual(migrated["status"], "Active")
        self.assertEqual(migrated["fee_due"], 0)

    def test_operational_student_fields_are_validated(self):
        with self.assertRaisesRegex(ValueError, "status"):
            add_student({**self.student, "status": "Pending"}, self.db)
        with self.assertRaisesRegex(ValueError, "Fee due"):
            add_student({**self.student, "fee_due": -1}, self.db)

    def test_user_admin_bootstrap_roles_and_last_admin_protection(self):
        first = create_first_admin("Workspace Admin", "admin@example.edu", "stored-hash", self.db)
        with self.assertRaises(ValueError):
            create_first_admin("Second Admin", "second@example.edu", "stored-hash", self.db)
        staff = create_user("Office Staff", "staff@example.edu", "stored-hash", "Staff", self.db)
        self.assertEqual(len(list_users(self.db)), 2)
        with self.assertRaisesRegex(ValueError, "last active administrator"):
            set_user_active(first, False, self.db)
        with self.assertRaisesRegex(ValueError, "last active administrator"):
            set_user_role(first, "Viewer", self.db)
        set_user_role(staff, "Viewer", self.db)
        set_user_active(staff, False, self.db)
        rows = {user["user_id"]: user for user in list_users(self.db)}
        self.assertEqual(rows[staff]["role"], "Viewer")
        self.assertEqual(rows[staff]["is_active"], 0)
        version_before = get_user_by_id(first, self.db)["auth_version"]
        update_user_password(first, "new-stored-hash", self.db)
        self.assertEqual(get_user_by_id(first, self.db)["auth_version"], version_before + 1)


class StudentValidationTests(unittest.TestCase):
    def test_valid_input_is_trimmed_and_email_normalized(self):
        student, error = validate_student(" S-2 ", " Sam ", "SAM@EXAMPLE.EDU", " Math ", 80)
        self.assertIsNone(error)
        self.assertEqual(student, {
            "student_id": "S-2", "name": "Sam", "email": "sam@example.edu",
            "department": "Math", "marks": 80.0,
        })

    def test_required_fields_and_text_types(self):
        for values in [("", "Sam", "s@example.edu", "Math", 80),
                       ("S-1", "Sam", "s@example.edu", " ", 80),
                       ("S-1", None, "s@example.edu", "Math", 80)]:
            with self.subTest(values=values):
                student, error = validate_student(*values)
                self.assertIsNone(student)
                self.assertIsNotNone(error)

    def test_email_format_and_length(self):
        for email in ("bad-email", "missing@domain", "two@@example.edu", "x" * 250 + "@e.co"):
            with self.subTest(email=email):
                self.assertIsNotNone(validate_student("S-1", "Sam", email, "Math", 80)[1])

    def test_marks_accept_boundaries_and_reject_invalid_numbers(self):
        for score in (0, 100):
            self.assertIsNone(validate_student("S-1", "Sam", "s@example.edu", "Math", score)[1])
        for score in (-0.1, 100.1, "not a number", math.inf, -math.inf, math.nan):
            with self.subTest(score=score):
                student, error = validate_student("S-1", "Sam", "s@example.edu", "Math", score)
                self.assertIsNone(student)
                self.assertIsNotNone(error)

    def test_text_length_limits(self):
        too_long_cases = (
            ("S" * 33, "Sam", "s@example.edu", "Math", 80),
            ("S-1", "N" * 101, "s@example.edu", "Math", 80),
            ("S-1", "Sam", "s@example.edu", "D" * 81, 80),
        )
        for values in too_long_cases:
            with self.subTest(values=values):
                self.assertIsNotNone(validate_student(*values)[1])


if __name__ == "__main__":
    unittest.main()
