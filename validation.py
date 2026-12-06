"""Input validation shared by the UI and tests."""

from __future__ import annotations

import math
import re
from typing import Any


EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def validate_student(
    student_id: str,
    name: str,
    email: str,
    department: str,
    marks: Any,
) -> tuple[dict[str, Any] | None, str | None]:
    if not all(isinstance(value, str) for value in (student_id, name, email, department)):
        return None, "Text fields must contain text."
    clean_id = student_id.strip()
    clean_name = name.strip()
    clean_email = email.strip().lower()
    clean_department = department.strip()
    if not all((clean_id, clean_name, clean_email, clean_department)):
        return None, "Please complete every field."
    if len(clean_id) > 32:
        return None, "Student ID must be 32 characters or fewer."
    if len(clean_name) > 100 or len(clean_department) > 80:
        return None, "Name must be 100 characters or fewer and department 80 characters or fewer."
    if len(clean_email) > 254:
        return None, "Email address must be 254 characters or fewer."
    if not EMAIL_PATTERN.fullmatch(clean_email):
        return None, "Enter a valid email address."
    try:
        score = float(marks)
    except (TypeError, ValueError):
        return None, "Marks must be a number between 0 and 100."
    if not math.isfinite(score) or not 0 <= score <= 100:
        return None, "Marks must be between 0 and 100."
    return {
        "student_id": clean_id,
        "name": clean_name,
        "email": clean_email,
        "department": clean_department,
        "marks": score,
    }, None
