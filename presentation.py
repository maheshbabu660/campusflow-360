"""Safe HTML presentation helpers for the Streamlit interface."""

from collections.abc import Mapping, Sequence
from html import escape
from typing import Any


TABLE_COLUMNS = (
    ("student_id", "Student ID"),
    ("name", "Name"),
    ("email", "Email"),
    ("department", "Department"),
    ("marks", "Marks"),
    ("status", "Status"),
)


def student_table_html(students: Sequence[Mapping[str, Any]]) -> str:
    """Build an escaped HTML table without Streamlit's Arrow serializer."""
    headings = "".join(f"<th scope=\"col\">{escape(label)}</th>" for _, label in TABLE_COLUMNS)
    rows: list[str] = []
    for student in students:
        cells: list[str] = []
        for key, _ in TABLE_COLUMNS:
            value = student.get(key, "Active" if key == "status" else "")
            if key == "marks":
                value = f"{float(value):g} / 100"
            cells.append(f"<td>{escape(str(value))}</td>")
        rows.append(f"<tr>{''.join(cells)}</tr>")
    body = "".join(rows)
    return (
        '<div class="student-table-wrap"><table class="student-table">'
        f"<thead><tr>{headings}</tr></thead><tbody>{body}</tbody>"
        "</table></div>"
    )
