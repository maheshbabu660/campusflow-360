"""Student report exports with safe handling for spreadsheet and PDF formats."""

from __future__ import annotations

import csv
import io
from html import escape as escape_html
from typing import Any


EXPORT_COLUMNS = ("student_id", "name", "email", "department", "marks", "status", "fee_due", "created_at")


def students_csv(students: list[dict[str, Any]]) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=EXPORT_COLUMNS, extrasaction="ignore")
    writer.writeheader()
    for student in students:
        safe_student = dict(student)
        for key in ("student_id", "name", "email", "department", "status"):
            value = str(safe_student.get(key, ""))
            if value.startswith(("=", "+", "-", "@", "\t", "\r")):
                value = "'" + value
            safe_student[key] = value
        writer.writerow(safe_student)
    return output.getvalue().encode("utf-8-sig")


def students_excel(students: list[dict[str, Any]]) -> bytes | None:
    try:
        from openpyxl import Workbook
    except ImportError:
        return None
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Students"
    sheet.append([name.replace("_", " ").title() for name in EXPORT_COLUMNS])
    for student in students:
        sheet.append([student.get(name) for name in EXPORT_COLUMNS])
        row_number = sheet.max_row
        for column_number, name in enumerate(EXPORT_COLUMNS, start=1):
            cell = sheet.cell(row=row_number, column=column_number)
            if name not in {"marks", "fee_due"}:
                cell.data_type = "s"
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def students_pdf(students: list[dict[str, Any]]) -> bytes | None:
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import landscape, letter
        from reportlab.platypus import SimpleDocTemplate, Spacer, Table, TableStyle, Paragraph
        from reportlab.lib.styles import getSampleStyleSheet
    except ImportError:
        return None
    output = io.BytesIO()
    document = SimpleDocTemplate(output, pagesize=landscape(letter), title="Student report")
    styles = getSampleStyleSheet()
    rows = [[Paragraph(escape_html(name.replace("_", " ").title()), styles["Heading5"]) for name in EXPORT_COLUMNS[:-1]]]
    rows.extend([
        [Paragraph(escape_html(str(student.get(key, ""))), styles["BodyText"]) for key in EXPORT_COLUMNS[:-1]]
        for student in students
    ])
    table = Table(rows, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#102a43")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#d9e2ec")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f7fb")]),
        ("FONTSIZE", (0, 0), (-1, -1), 8), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    document.build([Paragraph("Student directory report", styles["Title"]), Spacer(1, 12), table])
    return output.getvalue()
