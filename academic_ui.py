"""Streamlit screens for academic setup, enrollment, examinations, and marks."""

from __future__ import annotations

import sqlite3
from datetime import date

import streamlit as st

from database import (
    create_course,
    create_department,
    create_examination,
    create_semester,
    create_student_enrollment,
    create_subject,
    list_academic_departments,
    list_courses,
    list_examinations,
    list_semesters,
    list_student_enrollments,
    list_student_marks,
    list_enrollments_for_exam,
    list_students,
    list_subjects,
    record_student_mark,
)


def _show_db_error(error: Exception, action: str) -> None:
    if isinstance(error, sqlite3.IntegrityError):
        st.error(f"Could not {action}: a duplicate or related record prevents this change.")
    elif isinstance(error, sqlite3.Error):
        st.error(f"Could not {action}: database error: {error}")
    else:
        st.error(f"Could not {action}: {error}")


def render_academic_setup(can_write: bool) -> None:
    st.title("Academic setup", icon=":material/account_tree:", anchor=False)
    st.caption("Manage department, course, subject, and semester reference records.")

    tabs = st.tabs(["Departments", "Courses and subjects", "Semesters"])
    with tabs[0]:
        departments = list_academic_departments()
        if can_write:
            with st.form("academic_department_form", clear_on_submit=True):
                name = st.text_input("Department name", max_chars=120)
                code = st.text_input("Department code", max_chars=24, help="Optional short code, such as CS.")
                submitted = st.form_submit_button("Add department", type="primary")
            if submitted:
                try:
                    create_department(name, code)
                    st.success("Department added.")
                    st.rerun()
                except (ValueError, sqlite3.Error) as error:
                    _show_db_error(error, "add department")
        if departments:
            st.dataframe(
                departments,
                hide_index=True,
                width="stretch",
                alt="Configured academic departments and their active status",
            )
        else:
            st.info("No departments are configured yet.")

    with tabs[1]:
        departments = list_academic_departments(active_only=True)
        courses = list_courses()
        if can_write and departments:
            department_by_label = {f"{item['name']} ({item['department_code'] or 'no code'})": item for item in departments}
            with st.form("academic_course_form", clear_on_submit=True):
                department_label = st.selectbox("Department", list(department_by_label))
                code_col, name_col = st.columns(2)
                course_code = code_col.text_input("Course code", max_chars=32)
                course_name = name_col.text_input("Course name", max_chars=120)
                duration = st.number_input("Duration in semesters", min_value=1, max_value=30, value=6, step=1)
                submitted = st.form_submit_button("Add course", type="primary")
            if submitted:
                try:
                    create_course(department_by_label[department_label]["department_id"], course_code, course_name, int(duration))
                    st.success("Course added.")
                    st.rerun()
                except (ValueError, sqlite3.Error) as error:
                    _show_db_error(error, "add course")
        elif can_write:
            st.info("Add a department before adding courses.")
        if courses:
            st.dataframe(courses, hide_index=True, width="stretch", alt="Courses grouped by their department")
        else:
            st.caption("No courses are configured yet.")

        courses = list_courses(active_only=True)
        if can_write and courses:
            course_by_label = {f"{item['course_code']} · {item['name']}": item for item in courses}
            with st.form("academic_subject_form", clear_on_submit=True):
                course_label = st.selectbox("Course for subject", list(course_by_label))
                code_col, name_col = st.columns(2)
                subject_code = code_col.text_input("Subject code", max_chars=32)
                subject_name = name_col.text_input("Subject name", max_chars=120)
                credits = st.number_input("Credits", min_value=0.5, max_value=100.0, value=3.0, step=0.5)
                submitted = st.form_submit_button("Add subject", type="primary")
            if submitted:
                try:
                    create_subject(course_by_label[course_label]["course_id"], subject_code, subject_name, credits)
                    st.success("Subject added.")
                    st.rerun()
                except (ValueError, sqlite3.Error) as error:
                    _show_db_error(error, "add subject")
        elif can_write:
            st.info("Add a course before adding subjects.")
        subjects = list_subjects()
        if subjects:
            st.dataframe(subjects, hide_index=True, width="stretch", alt="Subjects assigned to courses")
        else:
            st.caption("No subjects are configured yet.")

    with tabs[2]:
        semesters = list_semesters()
        if can_write:
            with st.form("academic_semester_form", clear_on_submit=True):
                year_col, term_col, label_col = st.columns([2, 1, 2])
                academic_year = year_col.text_input("Academic year", placeholder="2026-2027", max_chars=20)
                term_number = term_col.number_input("Term number", min_value=1, max_value=20, value=1, step=1)
                label = label_col.text_input("Semester label", placeholder="Semester 1", max_chars=60)
                start_col, end_col = st.columns(2)
                start_date = start_col.date_input("Start date", value=date.today(), key="semester_start_date")
                end_date = end_col.date_input("End date", value=date.today(), key="semester_end_date")
                submitted = st.form_submit_button("Add semester", type="primary")
            if submitted:
                try:
                    create_semester(academic_year, int(term_number), label, start_date.isoformat(), end_date.isoformat())
                    st.success("Semester added.")
                    st.rerun()
                except (ValueError, sqlite3.Error) as error:
                    _show_db_error(error, "add semester")
        if semesters:
            st.dataframe(semesters, hide_index=True, width="stretch", alt="Academic semesters and their date ranges")
        else:
            st.info("No semesters are configured yet.")


def render_enrollments_and_results(can_write: bool, user_id: int) -> None:
    st.title("Enrollments and results", icon=":material/assignment:", anchor=False)
    st.caption("Create verified course enrollments, schedule examinations, and record examination marks.")

    enrollments = list_student_enrollments()
    exams = list_examinations()
    marks = list_student_marks()
    enrollment_tab, exam_tab, marks_tab = st.tabs(["Enrollments", "Examinations", "Marks"])

    with enrollment_tab:
        students = list_students(status="Active")
        courses = list_courses(active_only=True)
        semesters = list_semesters()
        if can_write and students and courses and semesters:
            student_by_label = {f"{item['name']} · {item['student_id']}": item for item in students}
            course_by_label = {f"{item['course_code']} · {item['name']}": item for item in courses}
            semester_by_label = {f"{item['academic_year']} · {item['label']}": item for item in semesters}
            with st.form("student_enrollment_form", clear_on_submit=True):
                student_label = st.selectbox("Student", list(student_by_label))
                course_label = st.selectbox("Course", list(course_by_label))
                semester_label = st.selectbox("Semester", list(semester_by_label))
                enrolled_on = st.date_input("Enrollment date", value=date.today())
                submitted = st.form_submit_button("Enroll student", type="primary")
            if submitted:
                try:
                    create_student_enrollment(
                        student_by_label[student_label]["student_id"],
                        course_by_label[course_label]["course_id"],
                        semester_by_label[semester_label]["semester_id"],
                        enrolled_on.isoformat(),
                    )
                    st.success("Student enrolled.")
                    st.rerun()
                except (ValueError, sqlite3.Error) as error:
                    _show_db_error(error, "enroll student")
        elif can_write:
            st.info("Configure at least one student, course, and semester before enrolling students.")
        if enrollments:
            st.dataframe(enrollments, hide_index=True, width="stretch", alt="Student course and semester enrollments")
        else:
            st.caption("No course enrollments have been recorded.")

    with exam_tab:
        courses = list_courses(active_only=True)
        semesters = list_semesters()
        if can_write and courses and semesters:
            course_by_label = {f"{item['course_code']} · {item['name']}": item for item in courses}
            course_label = st.selectbox("Course for examination", list(course_by_label), key="exam_course_filter")
            selected_course_id = course_by_label[course_label]["course_id"]
            subjects = list_subjects(course_id=selected_course_id, active_only=True)
            if subjects:
                subject_by_label = {f"{item['subject_code']} · {item['name']}": item for item in subjects}
                semester_by_label = {f"{item['academic_year']} · {item['label']}": item for item in semesters}
                with st.form("examination_form", clear_on_submit=True):
                    subject_label = st.selectbox("Subject", list(subject_by_label))
                    semester_label = st.selectbox("Semester", list(semester_by_label))
                    type_col, name_col = st.columns(2)
                    exam_type = type_col.selectbox("Examination type", ["Quiz", "Midterm", "Final", "Practical", "Other"])
                    exam_name = name_col.text_input("Examination name", max_chars=100)
                    exam_date = st.date_input("Examination date", value=date.today())
                    max_marks = st.number_input("Maximum marks", min_value=0.5, value=100.0, step=1.0)
                    weight = st.number_input("Weight percentage (optional; enter 0 if unweighted)", min_value=0.0, max_value=100.0, value=0.0, step=5.0)
                    submitted = st.form_submit_button("Schedule examination", type="primary")
                if submitted:
                    try:
                        create_examination(
                            selected_course_id,
                            subject_by_label[subject_label]["subject_id"],
                            semester_by_label[semester_label]["semester_id"],
                            exam_type,
                            exam_name,
                            exam_date.isoformat(),
                            max_marks,
                            weight if weight else None,
                        )
                        st.success("Examination scheduled.")
                        st.rerun()
                    except (ValueError, sqlite3.Error) as error:
                        _show_db_error(error, "schedule examination")
            else:
                st.info("Add a subject to this course before scheduling an examination.")
        elif can_write:
            st.info("Configure a course and semester before scheduling examinations.")
        if exams:
            st.dataframe(exams, hide_index=True, width="stretch", alt="Scheduled examinations by course, subject, and semester")
        else:
            st.caption("No examinations have been scheduled.")

    with marks_tab:
        if can_write and exams:
            exam_by_label = {
                f"{item['course_code']} · {item['subject_code']} · {item['semester_label']} · {item['name']}": item
                for item in exams
            }
            exam_label = st.selectbox("Examination", list(exam_by_label), key="marks_exam")
            exam = exam_by_label[exam_label]
            eligible = list_enrollments_for_exam(exam["exam_id"])
            if eligible:
                enrollment_by_label = {
                    f"{item['name']} · {item['student_id']}": item for item in eligible
                }
                existing_by_key = {
                    (item["student_id"], item["course_code"], item["semester_label"], item["examination"]): item
                    for item in marks
                }
                with st.form("student_mark_form"):
                    enrollment_label = st.selectbox("Enrolled student", list(enrollment_by_label))
                    enrollment = enrollment_by_label[enrollment_label]
                    previous = existing_by_key.get((
                        enrollment["student_id"], exam["course_code"], exam["semester_label"], exam["name"]
                    ))
                    score = st.number_input(
                        "Marks obtained",
                        min_value=0.0,
                        max_value=float(exam["max_marks"]),
                        value=min(float(previous["marks_obtained"]), float(exam["max_marks"])) if previous else 0.0,
                        step=0.5,
                    )
                    submitted = st.form_submit_button("Save mark", type="primary")
                if submitted:
                    try:
                        record_student_mark(enrollment["enrollment_id"], exam["exam_id"], score, user_id)
                        st.success("Examination mark saved.")
                        st.rerun()
                    except (ValueError, sqlite3.Error) as error:
                        _show_db_error(error, "save mark")
                st.caption("Pass/fail display uses the Phase 1 dashboard threshold of 50% of examination maximum; no letter-grade policy is assumed.")
            else:
                st.info("No enrolled students match this examination’s course and semester.")
        elif can_write:
            st.info("Schedule an examination before recording marks.")
        if marks:
            st.dataframe(marks, hide_index=True, width="stretch", alt="Recorded student examination marks and percentages")
            passed = sum(item["result"] == "Pass" for item in marks)
            st.metric("Recorded exam attempts at or above 50%", f"{passed:,} / {len(marks):,}", border=True)
        else:
            st.caption("No examination marks have been recorded. The migration does not create marks from legacy student scores.")
