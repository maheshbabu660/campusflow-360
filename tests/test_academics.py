"""Tests for copy-based academic migrations and academic record operations."""

import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path

from database import (
    add_student,
    create_course,
    create_department,
    create_examination,
    create_first_admin,
    create_semester,
    create_student_enrollment,
    create_subject,
    get_student,
    initialize_database,
    list_academic_departments,
    list_enrollments_for_exam,
    list_examinations,
    list_semesters,
    list_student_enrollments,
    list_student_marks,
    list_subjects,
    record_attendance,
    record_fee_payment,
    record_student_mark,
    academic_schema_ready,
)
from migrations import migrate_database_copy


class AcademicMigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp_dir.name)
        self.source = self.folder / "phase1.sqlite3"
        self.target = self.folder / "phase2.sqlite3"
        initialize_database(self.source)
        self.student = {
            "student_id": "S-100", "name": "Avery Chen", "email": "avery@example.edu",
            "department": "Physics", "marks": 88.5, "fee_due": 250,
        }
        add_student(self.student, self.source)
        create_first_admin("Test Admin", "admin@example.edu", "test-hash", self.source)
        record_attendance("S-100", "2026-12-01", "Present", self.source)
        record_fee_payment("S-100", 50, "receipt-1", self.source)

    def tearDown(self):
        self.temp_dir.cleanup()

    def _migrate(self):
        return migrate_database_copy(self.source, self.target)

    def _sha256(self, path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def test_migration_copies_and_preserves_phase1_data_without_inventing_academic_rows(self):
        source_hash = self._sha256(self.source)
        result = self._migrate()
        self.assertEqual(self._sha256(self.source), source_hash)
        self.assertEqual(result["preserved_row_counts"], {
            "students": 1, "attendance": 1, "fee_payments": 1, "users": 1, "activities": 4,
        })
        self.assertEqual(result["academic_row_counts"], {
            "departments": 1, "courses": 0, "semesters": 0, "subjects": 0,
            "student_enrollments": 0, "examinations": 0, "student_marks": 0,
        })
        self.assertEqual(result["integrity_check"], "ok")
        self.assertEqual(result["foreign_key_violations"], 0)
        self.assertFalse(academic_schema_ready(self.source))
        self.assertTrue(academic_schema_ready(self.target))
        self.assertEqual(get_student("S-100", self.target)["department"], "Physics")

    def test_migration_refuses_same_or_existing_target(self):
        with self.assertRaises(ValueError):
            migrate_database_copy(self.source, self.source)
        self.target.touch()
        with self.assertRaises(FileExistsError):
            migrate_database_copy(self.source, self.target)

    def test_academic_crud_and_student_department_link(self):
        self._migrate()
        departments = list_academic_departments(self.target)
        self.assertEqual(departments[0]["name"], "Physics")
        department_id = departments[0]["department_id"]
        course_id = create_course(department_id, "PHY-BSC", "BSc Physics", 6, self.target)
        semester_id = create_semester("2026-2027", 1, "Semester 1", "2026-08-01", "2026-12-31", self.target)
        subject_id = create_subject(course_id, "PHY101", "Classical Mechanics", 4, self.target)
        enrollment_id = create_student_enrollment("S-100", course_id, semester_id, "2026-08-01", db_path=self.target)
        exam_id = create_examination(
            course_id, subject_id, semester_id, "Midterm", "Midterm 1", "2026-10-15", 80, 40, self.target
        )
        self.assertEqual(len(list_subjects(course_id, self.target)), 1)
        self.assertEqual(len(list_semesters(self.target)), 1)
        self.assertEqual(len(list_student_enrollments(self.target)), 1)
        self.assertEqual(len(list_examinations(self.target)), 1)
        self.assertEqual(list_enrollments_for_exam(exam_id, self.target)[0]["enrollment_id"], enrollment_id)

        record_student_mark(enrollment_id, exam_id, 72, db_path=self.target)
        self.assertEqual(list_student_marks(self.target)[0]["percentage"], 90)
        self.assertEqual(list_student_marks(self.target)[0]["result"], "Pass")
        record_student_mark(enrollment_id, exam_id, 70, db_path=self.target)
        self.assertEqual(len(list_student_marks(self.target)), 1)
        self.assertEqual(list_student_marks(self.target)[0]["marks_obtained"], 70)

        new_student = {
            "student_id": "S-101", "name": "Jordan Lee", "email": "jordan@example.edu",
            "department": " Physics ", "marks": 0,
        }
        add_student(new_student, self.target)
        self.assertEqual(get_student("S-101", self.target)["department_id"], department_id)

    def test_marks_reject_mismatched_enrollment_and_scores_outside_exam_range(self):
        self._migrate()
        department_id = list_academic_departments(self.target)[0]["department_id"]
        course_one = create_course(department_id, "PHY-A", "Physics A", 4, self.target)
        course_two = create_course(department_id, "PHY-B", "Physics B", 4, self.target)
        semester_id = create_semester("2026-2027", 1, "Semester 1", "2026-08-01", "2026-12-31", self.target)
        subject_one = create_subject(course_one, "PHY101", "Mechanics", 3, self.target)
        subject_two = create_subject(course_two, "PHY101", "Mechanics", 3, self.target)
        enrollment = create_student_enrollment("S-100", course_one, semester_id, "2026-08-01", db_path=self.target)
        exam_one = create_examination(course_one, subject_one, semester_id, "Final", "Final", None, 100, db_path=self.target)
        exam_two = create_examination(course_two, subject_two, semester_id, "Final", "Final", None, 100, db_path=self.target)
        with self.assertRaisesRegex(ValueError, "do not match"):
            record_student_mark(enrollment, exam_two, 50, db_path=self.target)
        with self.assertRaisesRegex(ValueError, "cannot exceed"):
            record_student_mark(enrollment, exam_one, 101, db_path=self.target)

    def test_database_enforces_same_course_and_semester_in_marks_foreign_keys(self):
        self._migrate()
        department_id = list_academic_departments(self.target)[0]["department_id"]
        course_id = create_course(department_id, "PHY-A", "Physics A", 4, self.target)
        semester_one = create_semester("2026-2027", 1, "Semester 1", "2026-08-01", "2026-12-31", self.target)
        semester_two = create_semester("2026-2027", 2, "Semester 2", "2027-01-01", "2027-05-31", self.target)
        subject_id = create_subject(course_id, "PHY101", "Mechanics", 3, self.target)
        enrollment_id = create_student_enrollment("S-100", course_id, semester_one, "2026-08-01", db_path=self.target)
        exam_id = create_examination(course_id, subject_id, semester_two, "Final", "Final", None, 100, db_path=self.target)
        connection = sqlite3.connect(self.target)
        connection.execute("PRAGMA foreign_keys=ON")
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    "INSERT INTO student_marks (enrollment_id, exam_id, course_id, semester_id, marks_obtained) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (enrollment_id, exam_id, course_id, semester_one, 50),
                )
        finally:
            connection.close()


if __name__ == "__main__":
    unittest.main()
