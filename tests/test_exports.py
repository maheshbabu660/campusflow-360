"""Tests for standard-library report exports."""

import csv
import io
import unittest

from exports import students_csv


class StudentExportTests(unittest.TestCase):
    def test_csv_contains_student_records_and_headers(self):
        content = students_csv([{
            "student_id": "S-1", "name": "Avery Chen", "email": "avery@example.edu",
            "department": "Physics", "marks": 88.5, "status": "Active", "fee_due": 250,
        }]).decode("utf-8-sig")
        rows = list(csv.DictReader(io.StringIO(content)))
        self.assertEqual(rows[0]["student_id"], "S-1")
        self.assertEqual(rows[0]["name"], "Avery Chen")
        self.assertEqual(rows[0]["status"], "Active")

    def test_csv_has_headers_for_empty_register(self):
        content = students_csv([]).decode("utf-8-sig")
        self.assertIn("student_id,name,email", content)
        self.assertEqual(len(content.splitlines()), 1)

    def test_csv_prefixes_formula_like_student_text(self):
        content = students_csv([{"student_id": "S-1", "name": "=1+1"}]).decode("utf-8-sig")
        row = next(csv.DictReader(io.StringIO(content)))
        self.assertEqual(row["name"], "'=1+1")


if __name__ == "__main__":
    unittest.main()
