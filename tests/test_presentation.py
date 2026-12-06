"""Tests for safe student directory HTML rendering."""

import unittest

from presentation import student_table_html


class StudentTableTests(unittest.TestCase):
    def test_table_contains_columns_and_formatted_marks(self):
        html = student_table_html([{
            "student_id": "S-1", "name": "Avery Chen", "email": "avery@example.edu",
            "department": "Physics", "marks": 88.5,
        }])
        self.assertIn("Student ID", html)
        self.assertIn("Avery Chen", html)
        self.assertIn("88.5 / 100", html)

    def test_student_content_is_html_escaped(self):
        html = student_table_html([{
            "student_id": "S-1", "name": "<script>alert(1)</script>",
            "email": "a&b@example.edu", "department": "Physics", "marks": 90,
        }])
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("a&amp;b@example.edu", html)


if __name__ == "__main__":
    unittest.main()
